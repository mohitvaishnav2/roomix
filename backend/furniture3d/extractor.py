"""
Design Spec Extractor — parses a natural-language furniture request
into a normalized DesignSpec.

This is Tool 1 in the pipeline:
  user prompt → DesignSpec

Uses keyword/pattern extraction (no external LLM dependency).
If a reference image is provided, uses the existing MobileNetV3
style classifier for visual cues.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from .schemas import (
    ComponentSpec,
    DEFAULT_DIMENSIONS,
    Dimensions,
    DesignSpec,
    FurnitureCategory,
    FurnitureRequest,
    MATERIAL_PRESETS,
    MaterialSpec,
    MaterialType,
    StyleType,
)

logger = logging.getLogger("furniture3d.extractor")

# ─── Category Detection ──────────────────────────────────────────────

_CATEGORY_PATTERNS: dict[FurnitureCategory, list[str]] = {
    FurnitureCategory.SOFA: [
        "sofa", "couch", "loveseat", "settee", "sectional", "futon", "divan",
    ],
    FurnitureCategory.CHAIR: [
        "chair", "armchair", "accent chair", "lounge chair", "recliner",
        "rocking chair", "dining chair", "stool", "bar stool",
    ],
    FurnitureCategory.TABLE: [
        "dining table", "kitchen table",
    ],
    FurnitureCategory.COFFEE_TABLE: [
        "coffee table", "center table",
    ],
    FurnitureCategory.SIDE_TABLE: [
        "side table", "end table", "nightstand", "bedside table",
    ],
    FurnitureCategory.BED: [
        "bed", "daybed", "bunk bed", "platform bed",
    ],
    FurnitureCategory.WARDROBE: [
        "wardrobe", "closet", "armoire", "almirah",
    ],
    FurnitureCategory.SHELF: [
        "shelf", "bookshelf", "bookcase", "shelving unit", "rack",
    ],
    FurnitureCategory.CABINET: [
        "cabinet", "dresser", "chest", "drawer", "sideboard", "credenza",
        "console table", "buffet",
    ],
    FurnitureCategory.DESK: [
        "desk", "writing desk", "study table", "work table", "computer desk",
    ],
    FurnitureCategory.LAMP: [
        "lamp", "floor lamp", "table lamp", "reading lamp",
    ],
}

# ─── Material Detection ─────────────────────────────────────────────

_MATERIAL_PATTERNS: dict[MaterialType, list[str]] = {
    MaterialType.LEATHER: [
        "leather", "faux leather", "pu leather", "vegan leather",
        "italian grain", "full grain", "top grain", "suede", "nubuck", "hide",
    ],
    MaterialType.FABRIC: [
        "fabric", "upholstered", "linen", "cotton", "boucle",
        "polyester", "tweed", "herringbone",
    ],
    MaterialType.VELVET: ["velvet", "crushed velvet"],
    MaterialType.WOOD: [
        "wood", "wooden", "timber", "hardwood",
        "walnut", "oak", "teak", "bamboo", "pine", "maple", "cherry",
        "birch", "mahogany", "rosewood", "hinoki", "cypress",
        "plywood", "engineered wood",
    ],
    MaterialType.METAL: [
        "metal", "steel", "iron", "aluminum", "aluminium",
        "brass", "copper", "chrome", "stainless", "wrought iron",
        "hairpin legs", "gold legs",
    ],
    MaterialType.GLASS: ["glass", "tempered glass", "mirrored"],
    MaterialType.MARBLE: ["marble", "granite", "stone", "quartz", "terrazzo"],
    MaterialType.ENGINEERED_BOARD: ["mdf", "particle board", "laminate", "melamine"],
    MaterialType.RATTAN: ["rattan", "wicker", "woven", "cane", "seagrass"],
    MaterialType.PLASTIC: ["plastic", "acrylic", "resin", "polycarbonate"],
}

# ─── Style Detection ────────────────────────────────────────────────

_STYLE_PATTERNS: dict[StyleType, list[str]] = {
    StyleType.MINIMAL: ["minimal", "minimalist", "essentialist", "zen"],
    StyleType.MODERN: ["modern", "contemporary"],
    StyleType.ROYAL: ["royal", "opulent", "luxury", "luxurious", "palatial", "regal"],
    StyleType.CLASSIC: ["classic", "traditional", "timeless", "antique", "vintage"],
    StyleType.JAPANESE: ["japanese", "japandi", "wabi-sabi", "tatami"],
    StyleType.SCANDINAVIAN: ["scandinavian", "scandi", "nordic", "hygge"],
    StyleType.INDUSTRIAL: ["industrial", "loft", "raw", "exposed"],
    StyleType.MEDITERRANEAN: ["mediterranean", "tuscan", "moroccan"],
    StyleType.ART_DECO: ["art deco", "deco", "gatsby"],
    StyleType.MID_CENTURY: ["mid-century", "mid century", "mcm", "retro"],
}

# ─── Color Detection ────────────────────────────────────────────────

_COLOR_MAP: dict[str, str] = {
    "black": "#1A1A1A", "white": "#FFFFFF", "cream": "#F5F0E1",
    "beige": "#D4C4A8", "grey": "#808080", "gray": "#808080",
    "brown": "#6B4226", "cognac": "#C07040", "tan": "#C19A6B",
    "caramel": "#A0704E", "chocolate": "#3C1414",
    "navy": "#1B2A4A", "blue": "#3A5BA0", "teal": "#2E6B6B",
    "green": "#2E5339", "sage": "#87AE73", "olive": "#556B2F",
    "red": "#8B0000", "burgundy": "#800020", "terracotta": "#C04000",
    "orange": "#CC6600", "yellow": "#DAA520", "gold": "#D4AF37",
    "pink": "#C08080", "ivory": "#FFFFF0", "charcoal": "#36454F",
    "natural": "#C8A96E", "light": "#D4B896", "dark": "#3C2415",
}

# ─── Dimensions Extraction ──────────────────────────────────────────

_DIM_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:x|×|by)\s*(\d+(?:\.\d+)?)"
    r"(?:\s*(?:x|×|by)\s*(\d+(?:\.\d+)?))?"
    r"\s*(cm|m|mm|in|inch|inches|ft|feet)?",
    re.IGNORECASE,
)

_SINGLE_DIM = re.compile(
    r"(?:width|wide|w)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(cm|m|mm)?|"
    r"(?:depth|deep|d)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(cm|m|mm)?|"
    r"(?:height|tall|h)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(cm|m|mm)?",
    re.IGNORECASE,
)


def _to_cm(value: float, unit: str | None) -> float:
    if not unit:
        return value  # assume cm
    unit = unit.lower()
    if unit in ("m",):
        return value * 100
    if unit in ("mm",):
        return value / 10
    if unit in ("in", "inch", "inches"):
        return value * 2.54
    if unit in ("ft", "feet"):
        return value * 30.48
    return value


# ─── Leg Style Detection ────────────────────────────────────────────

_LEG_PATTERNS = {
    "hairpin": ["hairpin"],
    "tapered": ["tapered", "angled"],
    "turned": ["turned", "lathe", "spindle"],
    "cabriole": ["cabriole", "curved leg"],
    "straight": ["straight", "square legs"],
    "none": ["no legs", "floor level", "platform", "tatami"],
}


# ════════════════════════════════════════════════════════════════════
#  Main Extractor
# ════════════════════════════════════════════════════════════════════

def extract_design_spec(request: FurnitureRequest) -> DesignSpec:
    """Parse a FurnitureRequest into a normalized DesignSpec."""
    text = f"{request.prompt} {request.furniture_name} {request.furniture_type} {request.style} {request.material} {request.color}".lower()
    confidence = 0.5

    # 1. Category
    category = _detect_category(text, request)
    if category != FurnitureCategory.UNKNOWN:
        confidence += 0.15

    # 2. Style
    style = _detect_style(text, request)
    if style != StyleType.MODERN:
        confidence += 0.1

    # 3. Dimensions
    dims = request.dimensions or _extract_dimensions(text, category)
    if request.dimensions:
        confidence += 0.1

    # 4. Materials + colors
    materials = _extract_materials(text, request, category, style)
    if materials:
        confidence += 0.1

    # 5. Subcategory + structural features
    subcategory = _detect_subcategory(text, category)
    leg_style, leg_count = _detect_legs(text, category, style)
    arm_style = _detect_arms(text, category)
    back_style = _detect_back(text, category)
    cushion_count = _detect_cushions(text, category)
    has_storage = any(w in text for w in ("storage", "drawer", "door", "cabinet"))
    n_drawers = _count_feature(text, "drawer")
    n_shelves = _count_feature(text, "shelf", "shelves")
    n_doors = _count_feature(text, "door")

    # 6. Reference image analysis
    ref_used = False
    if request.reference_image_base64:
        img_cues = _analyze_reference_image(request.reference_image_base64)
        if img_cues:
            ref_used = True
            confidence += 0.05
            if img_cues.get("style") and style == StyleType.MODERN:
                style = img_cues["style"]
            if img_cues.get("category") and category == FurnitureCategory.UNKNOWN:
                category = img_cues["category"]

    # Build design notes
    notes_parts = [f"Parsed from: \"{request.prompt}\""]
    if ref_used:
        notes_parts.append("Reference image analyzed for style/category cues.")
    if category == FurnitureCategory.UNKNOWN:
        notes_parts.append("Category could not be determined — using generic box.")

    spec = DesignSpec(
        category=category,
        subcategory=subcategory,
        style=style,
        dimensions=dims,
        materials=materials,
        leg_style=leg_style,
        leg_count=leg_count,
        arm_style=arm_style,
        back_style=back_style,
        cushion_count=cushion_count,
        has_storage=has_storage,
        has_drawers=n_drawers,
        shelf_count=n_shelves,
        door_count=n_doors,
        design_notes=" | ".join(notes_parts),
        confidence=min(confidence, 0.95),
        reference_image_used=ref_used,
    )

    logger.info(
        "Extracted spec: %s %s %s (%.0f%% confidence)",
        category.value, style.value, dims, confidence * 100,
    )
    return spec


# ─── Detection Helpers ───────────────────────────────────────────────

def _detect_category(text: str, req: FurnitureRequest) -> FurnitureCategory:
    # Check explicit type field first
    if req.furniture_type:
        for cat, patterns in _CATEGORY_PATTERNS.items():
            if req.furniture_type.lower() in patterns:
                return cat

    # Multi-word patterns first (dining table before table)
    for cat, patterns in sorted(
        _CATEGORY_PATTERNS.items(), key=lambda x: -max(len(p) for p in x[1])
    ):
        for pat in sorted(patterns, key=len, reverse=True):
            if pat in text:
                return cat

    return FurnitureCategory.UNKNOWN


def _detect_style(text: str, req: FurnitureRequest) -> StyleType:
    if req.style:
        for sty, patterns in _STYLE_PATTERNS.items():
            if any(p in req.style.lower() for p in patterns):
                return sty

    for sty, patterns in _STYLE_PATTERNS.items():
        if any(p in text for p in patterns):
            return sty

    return StyleType.MODERN


def _extract_dimensions(text: str, category: FurnitureCategory) -> Dimensions:
    # Try WxDxH pattern
    m = _DIM_PATTERN.search(text)
    if m:
        unit = m.group(4)
        w = _to_cm(float(m.group(1)), unit)
        d = _to_cm(float(m.group(2)), unit)
        h = _to_cm(float(m.group(3)), unit) if m.group(3) else None
        defaults = DEFAULT_DIMENSIONS.get(category, DEFAULT_DIMENSIONS[FurnitureCategory.UNKNOWN])
        return Dimensions(width=w, depth=d, height=h or defaults.height)

    # Try individual dimensions
    w = d = h = None
    for match in _SINGLE_DIM.finditer(text):
        if match.group(1):
            w = _to_cm(float(match.group(1)), match.group(2))
        if match.group(3):
            d = _to_cm(float(match.group(3)), match.group(4))
        if match.group(5):
            h = _to_cm(float(match.group(5)), match.group(6))

    defaults = DEFAULT_DIMENSIONS.get(category, DEFAULT_DIMENSIONS[FurnitureCategory.UNKNOWN])
    return Dimensions(
        width=w or defaults.width,
        depth=d or defaults.depth,
        height=h or defaults.height,
    )


def _extract_materials(
    text: str, req: FurnitureRequest,
    category: FurnitureCategory, style: StyleType,
) -> list[MaterialSpec]:
    materials: list[MaterialSpec] = []
    detected_types: list[MaterialType] = []

    for mat_type, patterns in _MATERIAL_PATTERNS.items():
        for pat in sorted(patterns, key=len, reverse=True):
            if pat in text:
                detected_types.append(mat_type)
                break

    # Detect color
    color_name = ""
    color_hex = "#808080"
    if req.color:
        color_name = req.color.lower()
        color_hex = _COLOR_MAP.get(color_name, "#808080")
    else:
        for cname, chex in _COLOR_MAP.items():
            if cname in text:
                color_name = cname
                color_hex = chex
                break

    # Try to match a known preset
    preset_key = _find_preset(color_name, detected_types)

    if detected_types:
        primary = detected_types[0]
        preset = MATERIAL_PRESETS.get(preset_key, {})
        materials.append(MaterialSpec(
            material_type=primary,
            color_name=preset.get("color_name", color_name or primary.value),
            color_hex=preset.get("color_hex", color_hex),
            roughness=preset.get("roughness", 0.5),
            metallic=preset.get("metallic", 0.0),
            part_name="body",
        ))

        # If there's a second material (e.g., "walnut wood and brass legs")
        if len(detected_types) > 1:
            secondary = detected_types[1]
            sec_preset_key = _find_preset("", [secondary])
            sec_preset = MATERIAL_PRESETS.get(sec_preset_key, {})
            materials.append(MaterialSpec(
                material_type=secondary,
                color_name=sec_preset.get("color_name", secondary.value),
                color_hex=sec_preset.get("color_hex", "#808080"),
                roughness=sec_preset.get("roughness", 0.5),
                metallic=sec_preset.get("metallic", 0.0),
                part_name="legs",
            ))
    else:
        # Default material based on style/category
        defaults = _default_material(category, style)
        materials.append(defaults)

    return materials


def _find_preset(color: str, types: list[MaterialType]) -> str:
    """Find the best matching material preset key."""
    for key in MATERIAL_PRESETS:
        for mat_type in types:
            if mat_type.value in key and (not color or color in key):
                return key
        for mat_type in types:
            if mat_type.value in key:
                return key
    return ""


def _default_material(category: FurnitureCategory, style: StyleType) -> MaterialSpec:
    """Sensible default material when none specified."""
    style_defaults = {
        StyleType.MINIMAL:        ("oak_wood", MaterialType.WOOD),
        StyleType.MODERN:         ("oak_wood", MaterialType.WOOD),
        StyleType.CLASSIC:        ("walnut_wood", MaterialType.WOOD),
        StyleType.ROYAL:          ("mahogany_wood", MaterialType.WOOD),
        StyleType.JAPANESE:       ("light_oak_wood", MaterialType.WOOD),
        StyleType.SCANDINAVIAN:   ("light_oak_wood", MaterialType.WOOD),
        StyleType.INDUSTRIAL:     ("black_metal", MaterialType.METAL),
        StyleType.MEDITERRANEAN:  ("teak_wood", MaterialType.WOOD),
        StyleType.ART_DECO:       ("walnut_wood", MaterialType.WOOD),
        StyleType.MID_CENTURY:    ("walnut_wood", MaterialType.WOOD),
    }
    preset_key, mat_type = style_defaults.get(style, ("oak_wood", MaterialType.WOOD))
    # Sofas/chairs default to fabric unless overridden
    if category in (FurnitureCategory.SOFA, FurnitureCategory.CHAIR) and mat_type == MaterialType.WOOD:
        preset_key = "grey_fabric"
        mat_type = MaterialType.FABRIC

    preset = MATERIAL_PRESETS.get(preset_key, {})
    return MaterialSpec(
        material_type=mat_type,
        color_name=preset.get("color_name", "natural"),
        color_hex=preset.get("color_hex", "#808080"),
        roughness=preset.get("roughness", 0.5),
        metallic=preset.get("metallic", 0.0),
        part_name="body",
    )


def _detect_subcategory(text: str, category: FurnitureCategory) -> str:
    subs = {
        FurnitureCategory.SOFA: {
            "sectional": ["sectional", "l-shape", "l shape"],
            "loveseat": ["loveseat", "love seat", "two-seater"],
            "3-seater": ["3-seater", "three-seater", "3 seater"],
            "chesterfield": ["chesterfield"],
        },
        FurnitureCategory.CHAIR: {
            "armchair": ["armchair", "arm chair"],
            "dining": ["dining chair"],
            "accent": ["accent chair"],
            "lounge": ["lounge chair", "lounge"],
            "bar stool": ["bar stool", "stool"],
        },
        FurnitureCategory.TABLE: {
            "dining": ["dining"],
            "extendable": ["extendable", "expandable"],
            "round": ["round"],
        },
        FurnitureCategory.BED: {
            "platform": ["platform", "low"],
            "king": ["king"],
            "queen": ["queen"],
            "single": ["single", "twin"],
            "canopy": ["canopy", "four-poster"],
        },
    }
    for sub_name, patterns in subs.get(category, {}).items():
        if any(p in text for p in patterns):
            return sub_name
    return ""


def _detect_legs(text: str, cat: FurnitureCategory, style: StyleType) -> tuple[str, int]:
    for leg_name, patterns in _LEG_PATTERNS.items():
        if any(p in text for p in patterns):
            count = 4 if leg_name != "none" else 0
            return leg_name, count

    # Style defaults
    if cat == FurnitureCategory.BED and style == StyleType.JAPANESE:
        return "none", 0
    if style == StyleType.INDUSTRIAL:
        return "hairpin", 4
    if style == StyleType.MID_CENTURY:
        return "tapered", 4
    if style == StyleType.ROYAL:
        return "cabriole", 4
    return "straight", 4


def _detect_arms(text: str, category: FurnitureCategory) -> str:
    if category not in (FurnitureCategory.SOFA, FurnitureCategory.CHAIR):
        return "none"
    if "no arm" in text or "armless" in text:
        return "none"
    if "rolled arm" in text:
        return "rolled"
    if "square arm" in text:
        return "square"
    if "rounded arm" in text or "curved arm" in text:
        return "rounded"
    if category == FurnitureCategory.SOFA:
        return "square"
    return "none"


def _detect_back(text: str, category: FurnitureCategory) -> str:
    if category not in (FurnitureCategory.SOFA, FurnitureCategory.CHAIR, FurnitureCategory.BED):
        return "none"
    if "tufted" in text:
        return "tufted"
    if "low back" in text:
        return "low"
    if "high back" in text:
        return "high"
    if "slatted" in text or "spindle" in text:
        return "slatted"
    if category == FurnitureCategory.SOFA:
        return "low"
    if category == FurnitureCategory.BED:
        return "high"
    return "none"


def _detect_cushions(text: str, category: FurnitureCategory) -> int:
    m = re.search(r"(\d+)\s*cushion", text)
    if m:
        return int(m.group(1))
    if category == FurnitureCategory.SOFA:
        return 3
    return 0


def _count_feature(text: str, *keywords: str) -> int:
    for kw in keywords:
        m = re.search(rf"(\d+)\s*{kw}", text)
        if m:
            return int(m.group(1))
        if kw in text:
            return 1
    return 0


def _analyze_reference_image(image_b64: str) -> dict[str, Any]:
    """Analyze a reference image for style/category cues using existing ML."""
    try:
        import base64
        import io
        from PIL import Image
        from ml.inference.room_analyzer import get_analyzer

        img_bytes = base64.b64decode(image_b64)
        image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        analyzer = get_analyzer()
        result = analyzer.analyze(image)

        cues: dict[str, Any] = {}
        style_name = result.get("style", "").lower()
        for sty, patterns in _STYLE_PATTERNS.items():
            if any(p in style_name for p in patterns):
                cues["style"] = sty
                break

        return cues
    except Exception as e:
        logger.warning("Reference image analysis failed: %s", e)
        return {}
