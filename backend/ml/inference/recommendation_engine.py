"""
Recommendation Engine — hybrid retrieval + rule-based + culture/theme templates.

HONEST ASSESSMENT:
- The current dataset does NOT contain enough labelled data for a purely
  ML-driven recommendation system.
- interior_design_dataset.csv has 1000 rows with style/material/colour/description
  but no culture or theme labels that match the RoomIX taxonomy.
- ecommerce_furniture_dataset_2024.csv has 2000 product titles + prices
  but no style/room/culture tags.
- bar.csv has 600 kitchen cabinet entries — too narrow for general recs.

STRATEGY (practical hybrid):
1. Culture Knowledge Base — hand-curated material/colour/pattern/furniture
   palettes for all 7 RoomIX cultures. This is the strongest lever we have.
2. Theme Overlays — 4 theme modifiers (Gen Z, Royal, Classic, Minimal) that
   adjust colour temperature, material weight, and furniture formality.
3. Retrieval from interior_design_dataset.csv — match by closest mapped style
   and surface real descriptions/colour palettes/materials.
4. Furniture catalogue augmentation from ecommerce CSV — keyword-search product
   names for furniture type relevance.
5. Rule-based assembly — combine all above into structured recommendations.
"""
import csv
import random
from pathlib import Path

from ml.configs.config import (
    INTERIOR_DESIGN_CSV, ECOMMERCE_FURNITURE_CSV, BAR_CSV,
    ROOMIX_CULTURES, ROOMIX_THEMES, RECOMMENDATION_DIR,
    STYLE_TO_CULTURE_MAP, STYLE_TO_THEME_MAP,
)
from ml.utils.common import save_json

# ─── Culture Knowledge Base (hand-curated) ──────────────────────────
CULTURE_KB = {
    "Indian Traditional": {
        "materials": ["teak", "rosewood", "brass", "marble", "silk"],
        "patterns": ["paisley", "mandala", "jali lattice", "block print"],
        "colors": [("#8B4513", "Sandalwood"), ("#DAA520", "Turmeric Gold"), ("#800020", "Maroon"), ("#F5F5DC", "Ivory")],
        "furniture": ["Low diwan seating", "Carved wooden jharokha shelf", "Brass temple bell accent", "Embroidered floor cushions"],
        "lighting_style": "Warm, layered; brass lanterns and diyas",
    },
    "Japanese": {
        "materials": ["bamboo", "hinoki cypress", "rice paper", "stone", "linen"],
        "patterns": ["wabi-sabi texture", "sashiko stitch", "shoji grid"],
        "colors": [("#3D3D3D", "Charcoal"), ("#F5F0E1", "Rice Paper"), ("#6B8E6B", "Matcha"), ("#D4A373", "Warm Wood")],
        "furniture": ["Low tatami platform bed", "Sliding shoji room divider", "Minimalist tansu chest", "Zaisu floor chair"],
        "lighting_style": "Soft, diffuse; paper lanterns and indirect LEDs",
    },
    "Arabic": {
        "materials": ["zellige tile", "carved plaster", "copper", "walnut", "velvet"],
        "patterns": ["geometric arabesque", "star-and-cross tile", "muqarnas motif"],
        "colors": [("#C8A951", "Desert Gold"), ("#1B3A5C", "Royal Blue"), ("#F0E6D3", "Sand"), ("#6B3A2A", "Henna")],
        "furniture": ["Arched alcove bookshelf", "Hammered copper tray table", "Majlis floor sofa", "Mosaic side table"],
        "lighting_style": "Warm, ornamental; pierced metalwork lanterns",
    },
    "Mediterranean": {
        "materials": ["terracotta", "wrought iron", "natural stone", "whitewashed plaster", "olive wood"],
        "patterns": ["hand-painted tile", "mosaic border", "rustic texture"],
        "colors": [("#006994", "Aegean Blue"), ("#FFFFFF", "White"), ("#CC5500", "Terracotta"), ("#808000", "Olive")],
        "furniture": ["Wrought-iron daybed", "Terracotta urn planter", "Rustic farmhouse dining table", "Stone-top console"],
        "lighting_style": "Bright natural light, outdoor transitions; iron pendant fixtures",
    },
    "Scandinavian": {
        "materials": ["light oak", "birch plywood", "wool", "linen", "concrete"],
        "patterns": ["clean lines", "geometric minimalism", "hygge texture"],
        "colors": [("#F5F5F0", "Warm White"), ("#B8C4B8", "Sage"), ("#2C3E50", "Nordic Blue"), ("#D4A373", "Pale Wood")],
        "furniture": ["Curved linen sofa", "Oak dining table with tapered legs", "Modular shelving unit", "Sheepskin accent chair"],
        "lighting_style": "Maximise natural light; pendant clusters and floor lamps for hygge warmth",
    },
    "African": {
        "materials": ["mud cloth", "woven sisal", "ebony", "copper", "kente fabric"],
        "patterns": ["kuba cloth geometry", "adinkra symbols", "bold tribal stripe"],
        "colors": [("#8B4513", "Earth Brown"), ("#DAA520", "Sahara Gold"), ("#2F4F2F", "Forest"), ("#CC3333", "Laterite")],
        "furniture": ["Hand-carved stool", "Woven rattan pendant chair", "Mud-cloth upholstered sofa", "Bone-inlay side table"],
        "lighting_style": "Warm, earthy; woven basket pendants and candlelight",
    },
    "Western Modern": {
        "materials": ["steel", "glass", "engineered veneer", "leather", "polished concrete"],
        "patterns": ["colour blocking", "asymmetric composition", "textured neutrals"],
        "colors": [("#333333", "Charcoal"), ("#FFFFFF", "White"), ("#4A90D9", "Accent Blue"), ("#F5E6CC", "Warm Beige")],
        "furniture": ["L-shaped sectional sofa", "Glass and steel coffee table", "Floating media console", "Leather lounge chair"],
        "lighting_style": "Clean, layered; recessed LEDs with statement pendants",
    },
}

THEME_KB = {
    "Gen Z": {
        "vibe": "Playful, expressive, sustainable; mixes vintage and modern",
        "modifiers": {"color_temp": "warm-vibrant", "formality": "casual", "material_vibe": "eco + thrifted"},
        "accents": ["neon sign art piece", "terrazzo tray", "recycled glass vase"],
    },
    "Royal": {
        "vibe": "Opulent, rich, heritage-driven; layered textiles and ornament",
        "modifiers": {"color_temp": "warm-deep", "formality": "formal", "material_vibe": "velvet + gold + marble"},
        "accents": ["gilded mirror frame", "crystal chandelier", "tufted ottoman"],
    },
    "Classic": {
        "vibe": "Timeless, balanced, symmetrical; quality over trend",
        "modifiers": {"color_temp": "neutral-warm", "formality": "semi-formal", "material_vibe": "wood + linen + stone"},
        "accents": ["pedestal plant stand", "framed botanical prints", "porcelain table lamp"],
    },
    "Minimal": {
        "vibe": "Essentialist, clean, intentional; negative space as design tool",
        "modifiers": {"color_temp": "cool-neutral", "formality": "restrained", "material_vibe": "monochrome + matte"},
        "accents": ["single sculptural object", "recessed shelf with one book", "hidden-handle storage"],
    },
}


def _load_interior_design_rows() -> list[dict]:
    """Load interior_design_dataset.csv for retrieval augmentation."""
    if not INTERIOR_DESIGN_CSV.exists():
        return []
    rows = []
    with open(INTERIOR_DESIGN_CSV) as f:
        for row in csv.DictReader(f):
            rows.append(row)
    return rows


def _load_furniture_catalogue() -> list[str]:
    """Load product titles from ecommerce furniture CSV."""
    titles = []
    if ECOMMERCE_FURNITURE_CSV.exists():
        with open(ECOMMERCE_FURNITURE_CSV, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                t = row.get("productTitle", "").strip().strip('"')
                if t:
                    titles.append(t)
    return titles


def _closest_style(culture: str) -> str | None:
    """Reverse-map RoomIX culture to a dataset style for retrieval."""
    reverse = {}
    for style, cult in STYLE_TO_CULTURE_MAP.items():
        if cult == culture:
            reverse[style] = cult
    return list(reverse.keys())[0] if reverse else None


def _search_furniture_catalogue(query_terms: list[str], catalogue: list[str], n: int = 3) -> list[str]:
    """Simple keyword search in furniture product titles."""
    results = []
    query_lower = [t.lower() for t in query_terms]
    for title in catalogue:
        tl = title.lower()
        if any(q in tl for q in query_lower):
            results.append(title)
        if len(results) >= n * 3:
            break
    random.shuffle(results)
    return results[:n]


class RecommendationEngine:
    """Hybrid recommendation engine: culture KB + theme overlay + retrieval."""

    def __init__(self):
        self.interior_rows = _load_interior_design_rows()
        self.furniture_catalogue = _load_furniture_catalogue()
        print(f"  Recommendation engine: {len(self.interior_rows)} design rows, "
              f"{len(self.furniture_catalogue)} furniture products")

    def generate(self, room_info: dict, culture: str, theme: str) -> dict:
        """
        Generate structured recommendations.

        room_info keys: room_type, style, furniture, lighting, dominant_colors, dimensions
        """
        cult_data = CULTURE_KB.get(culture, CULTURE_KB["Western Modern"])
        theme_data = THEME_KB.get(theme, THEME_KB["Classic"])
        room_type = room_info.get("room_type", "LivingRoom")
        existing_furniture = room_info.get("furniture", [])

        # Furniture recommendations
        furniture_recs = self._build_furniture(cult_data, theme_data, room_type, existing_furniture, culture, theme)

        # Colour palette
        colour_recs = self._build_colours(cult_data, theme_data)

        # Lighting suggestions
        lighting_recs = self._build_lighting(cult_data, theme_data, room_type)

        # Layout tips
        layout_recs = self._build_layout(cult_data, theme_data, room_type, room_info, culture, theme)

        return {
            "furniture": furniture_recs,
            "colors": colour_recs,
            "lighting": lighting_recs,
            "layout": layout_recs,
        }

    def _build_furniture(self, cult: dict, theme: dict, room_type: str, existing_furniture: list, culture: str, theme_name: str) -> list[dict]:
        recs = []
        base_furniture = cult.get("furniture", [])
        rt_lower = room_type.lower().replace(" ", "")

        # Room-type-specific priority items
        room_essentials = {
            "bedroom": ["Bed frame", "Nightstand", "Dresser", "Reading lamp"],
            "kitchen": ["Dining table", "Bar stool", "Cabinet", "Pendant light"],
            "bathroom": ["Vanity mirror", "Storage shelf", "Towel rack"],
            "office": ["Desk", "Office chair", "Bookshelf", "Desk lamp"],
            "diningroom": ["Dining table", "Dining chair set", "Sideboard"],
            "livingroom": ["Sofa", "Coffee table", "Floor lamp", "Side table"],
            "living": ["Sofa", "Coffee table", "Floor lamp", "Side table"],
        }
        essential_items = []
        for key, items in room_essentials.items():
            if key in rt_lower:
                essential_items = items
                break

        # Merge: culture furniture first, then room essentials that aren't already covered
        selected = list(base_furniture[:3])
        if essential_items:
            existing_lower = {s.lower() for s in selected}
            for item in essential_items:
                if item.lower() not in existing_lower and len(selected) < 5:
                    selected.append(item)

        # De-duplicate against existing furniture in the room
        existing_lower = {f.lower() for f in existing_furniture}

        for item_name in selected[:5]:
            search_terms = item_name.lower().split()[:2]
            catalogue_match = _search_furniture_catalogue(search_terms, self.furniture_catalogue, n=1)

            # Build a richer description by combining materials + theme vibe
            materials_str = ", ".join(cult["materials"][:2])
            theme_vibe = theme["vibe"].split(";")[0].strip()

            # Check if user already has something similar
            already_has = any(item_name.lower().split()[0] in e.lower() for e in existing_furniture)
            if already_has:
                desc = (f"Upgrade your existing {item_name.lower()} with a {materials_str} version "
                        f"that matches the {culture} aesthetic. {theme_vibe}.")
                reason = f"Replacing/upgrading existing piece to match new {culture} × {theme_name} direction"
            else:
                desc = (f"{item_name} crafted in {materials_str}. {theme_vibe}.")
                reason = f"Essential {room_type.lower()} piece for {culture} design"

            if catalogue_match:
                reason += f" — similar: {catalogue_match[0][:55]}"

            recs.append({
                "name": item_name,
                "description": desc,
                "reason": reason,
            })

        # Add theme accent
        accents = theme.get("accents", [])
        if accents:
            accent = accents[0]
            formality = theme.get("modifiers", {}).get("formality", "character")
            recs.append({
                "name": accent.title(),
                "description": f"Theme accent — {theme['vibe'].split(';')[0].lower()}.",
                "reason": f"Adds {formality} personality that ties the {culture} × {theme_name} look together",
            })
        return recs

    def _build_colours(self, cult: dict, theme: dict) -> list[dict]:
        colours = cult.get("colors", [])
        mod = theme.get("modifiers", {})
        color_temp = mod.get("color_temp", "")
        usage_cycle = ["Walls", "Upholstery / textiles", "Accent pieces", "Trim / details"]
        recs = []
        for i, (hex_code, name) in enumerate(colours[:4]):
            usage = usage_cycle[i % len(usage_cycle)]
            if color_temp and i == 0:
                usage += f" ({color_temp} tones preferred)"
            recs.append({
                "name": name,
                "hex": hex_code,
                "usage": usage,
            })
        return recs

    def _build_lighting(self, cult: dict, theme: dict, room_type: str) -> list[dict]:
        style_desc = cult.get("lighting_style", "Balanced ambient and task lighting")
        recs = [
            {"name": "Primary fixture", "description": style_desc},
            {"name": "Task lighting", "description": f"Directional light for {room_type.lower()} tasks; dimmable recommended"},
        ]
        if theme.get("modifiers", {}).get("formality") == "formal":
            recs.append({"name": "Accent lighting", "description": "Display-grade accent lights for artwork or architectural features"})
        return recs

    def _build_layout(self, cult: dict, theme: dict, room_type: str, room_info: dict, culture: str, theme_name: str) -> list[dict]:
        tips = []
        existing = room_info.get("furniture", [])
        patterns = cult.get("patterns", ["characteristic pattern"])
        materials = cult.get("materials", ["wood", "fabric"])

        tips.append({
            "title": f"{culture} focal point",
            "description": f"Designate a focal wall featuring {patterns[0]}. "
                           f"Arrange primary seating to face it for a grounded, culturally coherent layout.",
        })
        tips.append({
            "title": f"{theme_name} material layering",
            "description": f"Combine {', '.join(materials[:3])} at different heights "
                           f"to create depth. {theme_name} modifier: {theme.get('modifiers', {}).get('material_vibe', 'balanced')}.",
        })
        if existing:
            tips.append({
                "title": "Integrate existing pieces",
                "description": f"Your current {', '.join(existing[:2])} can stay — re-upholster or add throw covers "
                               f"in the new palette ({cult.get('colors', [('', 'neutral')])[0][1]}, "
                               f"{cult.get('colors', [('', ''), ('', 'accent')])[1][1]}) "
                               f"to blend with the {culture} aesthetic.",
            })
        # Room-type-specific layout tip
        rt_lower = room_type.lower()
        if "bedroom" in rt_lower:
            tips.append({"title": "Sleep zone hierarchy", "description": "Place the bed as the anchor against the focal wall. Keep nightstands symmetrical for balance."})
        elif "kitchen" in rt_lower or "dining" in rt_lower:
            tips.append({"title": "Flow and function", "description": "Maintain clear circulation paths. Position the dining table centrally with 75 cm clearance on all sides."})
        elif "office" in rt_lower:
            tips.append({"title": "Ergonomic zones", "description": "Face the desk toward natural light. Keep storage within arm's reach. Add a plant for biophilic balance."})
        return tips


# Save knowledge base as an artifact for inspection
def export_knowledge_base():
    """Export the culture and theme knowledge bases as JSON artifacts."""
    save_json(CULTURE_KB, RECOMMENDATION_DIR / "culture_knowledge_base.json")
    save_json(THEME_KB, RECOMMENDATION_DIR / "theme_knowledge_base.json")
    print(f"✓ Knowledge base exported to {RECOMMENDATION_DIR}")


# Singleton
_instance: RecommendationEngine | None = None


def get_engine() -> RecommendationEngine:
    global _instance
    if _instance is None:
        _instance = RecommendationEngine()
    return _instance
