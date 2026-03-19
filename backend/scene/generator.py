"""
RoomScene Generator — three input pipelines converging into one RoomScene.

Pipeline 1: Single image → analyze → RoomScene
Pipeline 2: Multi-image (wall-by-wall) → analyze each → merge → RoomScene
Pipeline 3: Chat description → parse → RoomScene
"""

from __future__ import annotations
import re
import logging
from typing import Any, Optional

from .schemas import (
    RoomScene, SceneObject, WallData, FloorData, SceneSourceType,
)

logger = logging.getLogger("roomix.scene.generator")

# ─── Layout presets: category → default (x, y, z) per room zone ──
_LAYOUT_POSITIONS = {
    "center":     (0.0, 0.0, 0.3),
    "left_wall":  (-1.8, 0.0, -0.5),
    "right_wall": (1.8, 0.0, -0.5),
    "back_wall":  (0.0, 0.0, -1.8),
    "front_left": (-1.2, 0.0, 1.2),
    "front_right": (1.2, 0.0, 1.2),
    "corner_bl":  (-1.8, 0.0, -1.8),
    "corner_br":  (1.8, 0.0, -1.8),
}

# Category → typical zone mapping
_CATEGORY_ZONE = {
    "sofa": "center",
    "couch": "center",
    "chair": "front_right",
    "armchair": "front_left",
    "table": "center",
    "coffee table": "center",
    "dining table": "center",
    "desk": "left_wall",
    "wardrobe": "back_wall",
    "cabinet": "back_wall",
    "shelf": "left_wall",
    "bookshelf": "left_wall",
    "lamp": "corner_br",
    "floor lamp": "corner_br",
    "chandelier": "center",
    "bed": "back_wall",
    "plant": "corner_bl",
    "rug": "center",
    "mirror": "right_wall",
    "tv": "back_wall",
    "curtain": "back_wall",
}

# Category → default color hex
_CATEGORY_COLOR = {
    "sofa": "#8B6F5E",
    "couch": "#8B6F5E",
    "chair": "#D4956A",
    "armchair": "#9B7B65",
    "table": "#A0845C",
    "coffee table": "#8B7355",
    "dining table": "#A0845C",
    "desk": "#907050",
    "wardrobe": "#6B5B4F",
    "cabinet": "#7B6B5F",
    "shelf": "#5F8B8F",
    "bookshelf": "#5F8B8F",
    "lamp": "#C0B090",
    "floor lamp": "#C0B090",
    "bed": "#EBE5DD",
    "plant": "#4CAF50",
    "rug": "#A08B7A",
    "mirror": "#C0C0C0",
    "tv": "#333333",
}


def _normalise_category(raw: str) -> str:
    """Map a free-text furniture name to a canonical category."""
    lower = raw.lower().strip()
    # Direct match
    for cat in _CATEGORY_ZONE:
        if cat in lower:
            return cat
    # Synonym expansions
    synonyms = {
        "couch": "sofa", "settee": "sofa", "diwan": "sofa", "divan": "sofa",
        "stool": "chair", "zaisu": "chair", "seat": "chair",
        "console": "table", "side table": "table", "nightstand": "table",
        "cupboard": "wardrobe", "almirah": "wardrobe", "closet": "wardrobe", "almari": "wardrobe",
        "tansu": "cabinet", "chest": "cabinet", "dresser": "cabinet",
        "bookcase": "bookshelf",
        "lantern": "lamp", "light": "lamp", "sconce": "lamp",
        "tatami": "bed", "futon": "bed",
        "vase": "plant", "urn": "plant",
        "carpet": "rug",
    }
    for keyword, cat in synonyms.items():
        if keyword in lower:
            return cat
    return "generic"


def _zone_for_category(cat: str, index: int, total: int) -> str:
    """Get the best zone for a category, avoiding duplicates."""
    if cat in _CATEGORY_ZONE:
        return _CATEGORY_ZONE[cat]
    # Spread generics around
    zones = list(_LAYOUT_POSITIONS.keys())
    return zones[index % len(zones)]


def _position_for_zone(zone: str) -> list[float]:
    coords = _LAYOUT_POSITIONS.get(zone, (0.0, 0.0, 0.0))
    return list(coords)


def _build_walls(
    colors: list[dict] | None = None,
    style: str = "",
    culture: str = "",
) -> list[WallData]:
    """Build wall data from analysis colours or defaults."""
    wall_ids = ["front", "left", "right", "back"]
    
    # Use analysis colours if available
    if colors and len(colors) >= 1:
        primary_hex = colors[0].get("hex", "#E8E0D8")
        secondary_hex = colors[1]["hex"] if len(colors) > 1 else primary_hex
    else:
        primary_hex = "#E8E0D8"
        secondary_hex = "#DDD5CC"

    walls = []
    for i, wid in enumerate(wall_ids):
        # Alternate wall colours slightly
        hex_color = primary_hex if i % 2 == 0 else secondary_hex
        walls.append(WallData(
            wall_id=wid,
            color_hex=hex_color,
            material="paint",
        ))
    return walls


def _build_floor(
    colors: list[dict] | None = None,
    room_type: str = "",
    style: str = "",
) -> FloorData:
    """Build floor data from analysis or defaults."""
    # Use a deeper colour for floor
    if colors and len(colors) >= 3:
        hex_color = colors[2].get("hex", "#C4B6A6")
    elif colors and len(colors) >= 2:
        hex_color = colors[1].get("hex", "#C4B6A6")
    else:
        hex_color = "#C4B6A6"

    material = "wood"
    if "kitchen" in room_type.lower() or "bathroom" in room_type.lower():
        material = "tile"
    
    return FloorData(color_hex=hex_color, material=material)


def _estimate_dimensions(raw: str) -> tuple[float, float, float]:
    """Parse dimension string like '4m × 5m' → (width, depth, height)."""
    numbers = re.findall(r"(\d+(?:\.\d+)?)", raw)
    if len(numbers) >= 2:
        return float(numbers[0]), float(numbers[1]), 2.8
    return 5.0, 4.0, 2.8


def _place_objects(
    furniture_names: list[str],
    style: str = "",
    culture: str = "",
    colors: list[dict] | None = None,
) -> list[SceneObject]:
    """Create SceneObject list from detected/requested furniture names."""
    objects = []
    used_zones: set[str] = set()
    
    for i, name in enumerate(furniture_names):
        cat = _normalise_category(name)
        zone = _zone_for_category(cat, i, len(furniture_names))
        
        # Avoid placing two objects in the exact same zone
        if zone in used_zones:
            alt_zones = [z for z in _LAYOUT_POSITIONS if z not in used_zones]
            if alt_zones:
                zone = alt_zones[0]
        used_zones.add(zone)
        
        pos = _position_for_zone(zone)
        color_hex = _CATEGORY_COLOR.get(cat, "#8B7355")
        
        # Use recommendation colour if available
        if colors and i < len(colors):
            color_hex = colors[i].get("hex", color_hex)
        
        obj = SceneObject(
            category=cat,
            label=name,
            material=_guess_material(cat, style, culture),
            color_hex=color_hex,
            style=style,
            position=pos,
            zone=zone,
            source_confidence=0.6 if cat != "generic" else 0.3,
        )
        objects.append(obj)
    
    return objects


def _guess_material(cat: str, style: str, culture: str) -> str:
    """Guess material based on category, style, culture."""
    # Culture-specific materials
    culture_materials = {
        "japanese": {"sofa": "fabric", "table": "hinoki", "bed": "tatami", "lamp": "rice paper"},
        "scandinavian": {"sofa": "wool", "table": "birch", "shelf": "pine"},
        "arabic": {"sofa": "velvet", "table": "copper", "lamp": "brass"},
        "indian": {"sofa": "silk", "table": "rosewood", "cabinet": "teak"},
        "mediterranean": {"sofa": "linen", "table": "terracotta"},
        "african": {"sofa": "mud cloth", "table": "acacia"},
    }
    culture_lower = culture.lower() if culture else ""
    for culture_key, materials in culture_materials.items():
        if culture_key in culture_lower and cat in materials:
            return materials[cat]

    # Default by category
    defaults = {
        "sofa": "fabric", "chair": "wood", "table": "wood", "wardrobe": "wood",
        "cabinet": "wood", "shelf": "wood", "lamp": "metal", "bed": "fabric",
        "plant": "ceramic", "rug": "wool", "mirror": "glass",
    }
    return defaults.get(cat, "wood")


# ════════════════════════════════════════════════════════════════════
#  PIPELINE 1 — Single Image → RoomScene
# ════════════════════════════════════════════════════════════════════

def generate_scene_from_analysis(
    analysis: dict[str, Any],
    culture: str = "",
    theme: str = "",
    recommendations: dict[str, Any] | None = None,
) -> RoomScene:
    """
    Generate a RoomScene from a room analysis dict.
    
    analysis keys: dimensions, currentStyle, furniture[], lighting, composition
    recommendations keys (optional): furniture[], colors[], lighting[], layout[]
    """
    room_type = _extract_room_type(analysis.get("composition", ""), analysis)
    style = analysis.get("currentStyle", "modern")
    furniture_names = analysis.get("furniture", [])
    
    # If we have recommendations, prefer those furniture names
    rec_colors = []
    if recommendations:
        rec_furniture = recommendations.get("furniture", [])
        if rec_furniture:
            furniture_names = [f["name"] for f in rec_furniture[:6]]
        rec_colors = recommendations.get("colors", [])
    
    w, d, h = _estimate_dimensions(analysis.get("dimensions", "4m × 5m"))
    
    walls = _build_walls(rec_colors, style, culture)
    floor = _build_floor(rec_colors, room_type, style)
    objects = _place_objects(furniture_names, style, culture, rec_colors)
    palette = [c.get("hex", "#888") for c in rec_colors[:5]]
    
    return RoomScene(
        source_type=SceneSourceType.IMAGE,
        room_type=room_type,
        style=style,
        theme=theme,
        culture=culture,
        dimensions_estimate=analysis.get("dimensions", "4m × 5m"),
        room_width=w,
        room_depth=d,
        room_height=h,
        walls=walls,
        floor=floor,
        palette=palette,
        objects=objects,
        notes=f"Generated from single room image analysis. Style: {style}.",
        confidence=0.55,
        fallback_used=False,
        generation_method="image_analysis",
    )


# ════════════════════════════════════════════════════════════════════
#  PIPELINE 2 — Multi-Image → RoomScene
# ════════════════════════════════════════════════════════════════════

def generate_scene_from_multi_analysis(
    analyses: list[dict[str, Any]],
    wall_labels: list[str],
    culture: str = "",
    theme: str = "",
) -> RoomScene:
    """
    Generate a RoomScene from multiple wall-by-wall analyses.
    
    analyses: list of analysis dicts (one per image)
    wall_labels: list of wall identifiers (e.g. ["front", "left", "right", "back"])
    """
    # Merge furniture from all wall analyses (deduplicate)
    all_furniture: list[str] = []
    all_styles: list[str] = []
    all_compositions: list[str] = []
    all_dimensions: list[str] = []
    
    for analysis in analyses:
        for f in analysis.get("furniture", []):
            if f.lower() not in [x.lower() for x in all_furniture]:
                all_furniture.append(f)
        all_styles.append(analysis.get("currentStyle", "modern"))
        all_compositions.append(analysis.get("composition", ""))
        all_dimensions.append(analysis.get("dimensions", ""))
    
    # Merge: majority style wins
    from collections import Counter
    style_counts = Counter(all_styles)
    dominant_style = style_counts.most_common(1)[0][0] if style_counts else "modern"
    
    # Build per-wall data from each analysis
    walls = []
    for i, label in enumerate(wall_labels):
        wall_id = label.lower().replace(" ", "_")
        if wall_id not in ("front", "left", "right", "back"):
            wall_id = ["front", "left", "right", "back"][i % 4]
        
        # Extract dominant colour from this wall's analysis
        analysis = analyses[i] if i < len(analyses) else {}
        comp = analysis.get("composition", "")
        # Try to extract colour hints from composition
        hex_color = _extract_hex_from_text(comp) or "#E8E0D8"
        
        walls.append(WallData(
            wall_id=wall_id,
            color_hex=hex_color,
            material="paint",
        ))
    
    # Fill missing walls
    existing_ids = {w.wall_id for w in walls}
    for wid in ["front", "left", "right", "back"]:
        if wid not in existing_ids:
            walls.append(WallData(wall_id=wid, color_hex="#E8E0D8"))
    
    # Estimate dimensions from all analyses
    best_dim = "4m × 5m"
    for d in all_dimensions:
        if d and "m" in d:
            best_dim = d
            break
    w, depth, h = _estimate_dimensions(best_dim)
    
    room_type = _extract_room_type(
        " ".join(all_compositions), 
        analyses[0] if analyses else {}
    )
    
    objects = _place_objects(all_furniture[:8], dominant_style, culture)
    
    return RoomScene(
        source_type=SceneSourceType.MULTI_IMAGE,
        room_type=room_type,
        style=dominant_style,
        theme=theme,
        culture=culture,
        dimensions_estimate=best_dim,
        room_width=w,
        room_depth=depth,
        room_height=h,
        walls=walls,
        floor=_build_floor(None, room_type, dominant_style),
        objects=objects,
        notes=f"Generated from {len(analyses)} wall images. Merged furniture: {len(all_furniture)} items detected.",
        confidence=min(0.7, 0.5 + 0.05 * len(analyses)),
        fallback_used=False,
        generation_method="multi_image_analysis",
    )


# ════════════════════════════════════════════════════════════════════
#  PIPELINE 3 — Chat Description → RoomScene
# ════════════════════════════════════════════════════════════════════

def generate_scene_from_description(
    description: str,
    culture: str = "",
    theme: str = "",
) -> RoomScene:
    """
    Generate a RoomScene from a natural-language room description.
    
    Parses: room type, furniture items + counts, style, colours, materials.
    """
    lower = description.lower()
    
    # 1. Room type
    room_type = _parse_room_type(lower)
    
    # 2. Style
    style = _parse_style(lower) or "modern"
    
    # 3. Furniture items
    furniture_items = _parse_furniture_from_text(lower)
    
    # 4. Colours
    colour_map = _parse_colours(lower)
    wall_hex = colour_map.get("wall", "#E8E0D8")
    floor_hex = colour_map.get("floor", "#C4B6A6")
    
    # 5. Materials
    materials_found = _parse_materials(lower)
    
    # Build walls with parsed colour
    walls = [
        WallData(wall_id="front", color_hex=wall_hex),
        WallData(wall_id="left", color_hex=wall_hex),
        WallData(wall_id="right", color_hex=wall_hex),
        WallData(wall_id="back", color_hex=wall_hex),
    ]
    
    floor = FloorData(color_hex=floor_hex, material=materials_found.get("floor", "wood"))
    
    # Place furniture with parsed data
    objects = []
    used_zones: set[str] = set()
    for i, (fname, count, mat, col) in enumerate(furniture_items):
        for c in range(count):
            cat = _normalise_category(fname)
            zone = _zone_for_category(cat, i + c, len(furniture_items))
            if zone in used_zones:
                alt = [z for z in _LAYOUT_POSITIONS if z not in used_zones]
                if alt:
                    zone = alt[0]
            used_zones.add(zone)
            
            color_hex = _colour_name_to_hex(col) if col else _CATEGORY_COLOR.get(cat, "#8B7355")
            
            label = fname
            if mat:
                label = f"{mat.title()} {fname}"
            if col:
                label = f"{col.title()} {label}"
            
            objects.append(SceneObject(
                category=cat,
                label=label.strip(),
                material=mat or _guess_material(cat, style, culture),
                color=col,
                color_hex=color_hex,
                style=style,
                position=_position_for_zone(zone),
                zone=zone,
                source_confidence=0.7,
            ))
    
    # If no furniture was parsed, add defaults for the room type
    if not objects:
        defaults = _default_furniture_for_room(room_type)
        objects = _place_objects(defaults, style, culture)
    
    palette_hexes = list({obj.color_hex for obj in objects})[:5]
    
    return RoomScene(
        source_type=SceneSourceType.CHAT,
        room_type=room_type,
        style=style,
        theme=theme,
        culture=culture,
        dimensions_estimate="4m × 5m",
        room_width=5.0,
        room_depth=4.0,
        room_height=2.8,
        walls=walls,
        floor=floor,
        palette=palette_hexes,
        objects=objects,
        notes=f"Generated from chat: \"{description[:80]}\"",
        confidence=0.65,
        fallback_used=False,
        generation_method="chat_description",
    )


# ════════════════════════════════════════════════════════════════════
#  Parsing Helpers
# ════════════════════════════════════════════════════════════════════

def _extract_room_type(composition: str, analysis: dict) -> str:
    """Extract room type from composition or analysis."""
    lower = composition.lower()
    for rt in ["bedroom", "living room", "kitchen", "bathroom", "dining room", "office", "lounge", "studio"]:
        if rt in lower:
            return rt
    # Try from analysis room_type if present
    if "room_type" in analysis:
        return analysis["room_type"]
    return "living room"


def _parse_room_type(text: str) -> str:
    """Parse room type from natural language."""
    room_types = [
        ("bedroom", ["bedroom", "sleeping room"]),
        ("living room", ["living room", "lounge", "sitting room", "family room", "drawing room"]),
        ("dining room", ["dining room", "dining area"]),
        ("kitchen", ["kitchen"]),
        ("bathroom", ["bathroom", "washroom"]),
        ("office", ["office", "study", "workspace", "home office"]),
        ("studio", ["studio"]),
    ]
    for canonical, keywords in room_types:
        for kw in keywords:
            if kw in text:
                return canonical
    return "living room"


def _parse_style(text: str) -> str:
    """Parse design style from text."""
    styles = {
        "modern": ["modern", "contemporary"],
        "minimalist": ["minimal", "minimalist"],
        "scandinavian": ["scandinavian", "scandi", "nordic"],
        "japanese": ["japanese", "japandi", "zen", "wabi-sabi"],
        "arabic": ["arabic", "moroccan", "islamic", "moorish"],
        "indian": ["indian", "rajasthani", "mughal"],
        "mediterranean": ["mediterranean", "tuscan", "greek"],
        "african": ["african", "tribal", "afrocentric"],
        "art deco": ["art deco", "gatsby"],
        "rustic": ["rustic", "farmhouse", "country"],
        "industrial": ["industrial", "loft"],
        "bohemian": ["bohemian", "boho"],
        "classic": ["classic", "traditional", "timeless"],
        "royal": ["royal", "regal", "opulent", "luxurious", "luxury"],
    }
    for canonical, keywords in styles.items():
        for kw in keywords:
            if kw in text:
                return canonical
    return ""


_FURNITURE_PATTERNS = [
    # "2 chairs", "two sofas", etc.
    (r"(\d+)\s+([\w\s]+?)(?:\s+and\s+|\s*,\s*|$)", None),
    # "a grey sofa", "the marble table"
    (r"(?:a|an|the)\s+([\w]+(?:\s+[\w]+)?)\s+(sofa|couch|chair|table|desk|wardrobe|cabinet|shelf|bed|lamp|rug|mirror|plant|bookshelf|bookcase|armchair|stool|bench|dresser|nightstand|curtain|tv)", None),
]

# Known furniture words for simpler extraction
_KNOWN_FURNITURE = [
    "sofa", "couch", "chair", "armchair", "table", "desk", "wardrobe", "cabinet",
    "shelf", "bookshelf", "bookcase", "bed", "lamp", "light", "chandelier",
    "rug", "carpet", "mirror", "plant", "stool", "bench", "dresser",
    "nightstand", "curtain", "tv", "television", "console", "sideboard",
    "ottoman", "futon", "cupboard",
]

_COLOUR_NAMES = {
    "beige": "#D4C5A9", "cream": "#FFFDD0", "white": "#F5F5F5", "ivory": "#FFFFF0",
    "grey": "#9E9E9E", "gray": "#9E9E9E", "charcoal": "#3D3D3D", "black": "#2C2C2C",
    "brown": "#8B6F5E", "walnut": "#5C4033", "oak": "#C8A96E", "teak": "#AB7E4C",
    "mahogany": "#4E2728", "cherry": "#803030", "rosewood": "#653535",
    "red": "#C0392B", "maroon": "#800000", "burgundy": "#800020",
    "blue": "#3498DB", "navy": "#001F3F", "teal": "#008080", "turquoise": "#40E0D0",
    "green": "#27AE60", "olive": "#808000", "sage": "#9CAF88", "forest": "#228B22",
    "gold": "#D4AF37", "brass": "#CDA434", "copper": "#B87333", "bronze": "#CD7F32",
    "orange": "#E67E22", "coral": "#FF7F50", "peach": "#FFDAB9", "salmon": "#FA8072",
    "pink": "#E87CA0", "blush": "#DE5D83", "rose": "#FF007F",
    "purple": "#9B59B6", "lavender": "#E6E6FA", "mauve": "#E0B0FF",
    "yellow": "#F1C40F", "mustard": "#FFDB58", "lemon": "#FFF44F",
    "silver": "#C0C0C0", "platinum": "#E5E4E2",
    "sand": "#C2B280", "tan": "#D2B48C", "camel": "#C19A6B",
    "taupe": "#8B8589", "slate": "#708090", "ash": "#B2BEB5",
}

_MATERIAL_NAMES = [
    "leather", "fabric", "velvet", "silk", "linen", "cotton", "wool",
    "wood", "oak", "walnut", "teak", "birch", "pine", "bamboo", "mahogany", "rosewood",
    "marble", "granite", "stone", "concrete", "terracotta", "ceramic", "tile",
    "metal", "steel", "iron", "brass", "copper", "chrome", "gold",
    "glass", "crystal", "rattan", "wicker", "cane",
]


def _parse_furniture_from_text(text: str) -> list[tuple[str, int, str, str]]:
    """
    Parse furniture items from natural language.
    Returns list of (name, count, material, colour).
    """
    results = []
    
    # Number words
    num_words = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "a": 1, "an": 1, "the": 1,
    }
    
    # Split on commas and "and"
    segments = re.split(r'\s*(?:,|and)\s*', text)
    
    for segment in segments:
        segment = segment.strip()
        if not segment:
            continue
        
        # Find any furniture word in this segment
        found_furniture = None
        for fw in _KNOWN_FURNITURE:
            # Match plural too
            if fw in segment or (fw + "s") in segment or (fw + "es") in segment:
                found_furniture = fw
                break
        
        if not found_furniture:
            continue
        
        # Parse count
        count = 1
        num_match = re.search(r'^(\d+)\s+', segment)
        if num_match:
            count = int(num_match.group(1))
        else:
            for word, n in num_words.items():
                if re.search(rf'\b{word}\b', segment):
                    if word not in ("a", "an", "the"):
                        count = n
                    break
        
        # Parse material
        material = ""
        for mat in _MATERIAL_NAMES:
            if mat in segment:
                material = mat
                break
        
        # Parse colour
        colour = ""
        for cname in _COLOUR_NAMES:
            if cname in segment:
                colour = cname
                break
        
        results.append((found_furniture, count, material, colour))
    
    return results


def _parse_colours(text: str) -> dict[str, str]:
    """Parse wall/floor colours from text. Returns {wall: hex, floor: hex}."""
    result = {}
    
    # Look for "X walls" pattern
    for cname, chex in _COLOUR_NAMES.items():
        if re.search(rf'\b{cname}\s+wall', text):
            result["wall"] = chex
            break
    
    # Look for "X floor" pattern
    for cname, chex in _COLOUR_NAMES.items():
        if re.search(rf'\b{cname}\s+floor', text):
            result["floor"] = chex
            break
    
    # Fallback: use first mentioned colour for walls
    if "wall" not in result:
        for cname, chex in _COLOUR_NAMES.items():
            if cname in text:
                result["wall"] = chex
                break
    
    result.setdefault("wall", "#E8E0D8")
    result.setdefault("floor", "#C4B6A6")
    return result


def _parse_materials(text: str) -> dict[str, str]:
    """Parse any floor/wall material hints."""
    result = {}
    if "marble floor" in text or "marble tile" in text:
        result["floor"] = "marble"
    elif "wood floor" in text or "wooden floor" in text or "hardwood" in text:
        result["floor"] = "wood"
    elif "tile floor" in text or "tiled floor" in text:
        result["floor"] = "tile"
    elif "carpet" in text and "floor" in text:
        result["floor"] = "carpet"
    return result


def _colour_name_to_hex(name: str) -> str:
    """Convert a colour name to hex."""
    return _COLOUR_NAMES.get(name.lower(), "#8B7355")


def _extract_hex_from_text(text: str) -> str | None:
    """Try to find a hex colour or colour name in text."""
    hex_match = re.search(r'#[0-9a-fA-F]{6}', text)
    if hex_match:
        return hex_match.group()
    for cname, chex in _COLOUR_NAMES.items():
        if cname in text.lower():
            return chex
    return None


def _default_furniture_for_room(room_type: str) -> list[str]:
    """Return sensible default furniture for a room type."""
    defaults = {
        "living room": ["Sofa", "Coffee table", "Floor lamp", "Bookshelf"],
        "bedroom": ["Bed", "Nightstand", "Wardrobe", "Lamp"],
        "dining room": ["Dining table", "Chair", "Chair", "Cabinet"],
        "kitchen": ["Table", "Chair", "Cabinet", "Shelf"],
        "office": ["Desk", "Chair", "Bookshelf", "Lamp"],
        "bathroom": ["Cabinet", "Mirror", "Shelf"],
        "lounge": ["Sofa", "Armchair", "Coffee table", "Lamp"],
        "studio": ["Desk", "Chair", "Shelf", "Bed", "Lamp"],
    }
    return defaults.get(room_type, ["Sofa", "Table", "Chair", "Lamp"])
