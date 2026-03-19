"""
RoomIX Furniture Catalog — structured product retrieval from real CSV data.

Data sources:
  - ecommerce_furniture_dataset_2024.csv (2000 products: title, price, sold, tagText)
  - bar.csv (600 kitchen cabinets: name, price, details)
  - interior_design_dataset.csv (1000 rows: style, material, colour palette, description)

This module:
  1. Loads and normalizes all available data at startup
  2. Infers category, material, colour from product titles/descriptions
  3. Assigns culture/theme/room suitability tags via heuristic mapping
  4. Provides keyword + filter-based search with relevance scoring
"""

import csv
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger("roomix.agent.catalog")

_DATASET_DIR = Path(__file__).resolve().parent.parent / "dataset"
_ECOMMERCE_CSV = _DATASET_DIR / "ecommerce_furniture_dataset_2024.csv"
_BAR_CSV = _DATASET_DIR / "bar.csv"
_INTERIOR_CSV = _DATASET_DIR / "archive (2)" / "interior_design_dataset.csv"


# ─── Product Schema ─────────────────────────────────────────────────

class CatalogProduct:
    """Normalized product record."""
    __slots__ = (
        "product_id", "name", "category", "styles", "culture_fit",
        "theme_fit", "materials", "colors", "room_suitability",
        "budget_tier", "price_raw", "price_numeric", "description",
        "tags", "source",
    )

    def __init__(self, **kwargs):
        for slot in self.__slots__:
            setattr(self, slot, kwargs.get(slot))

    def to_dict(self) -> dict[str, Any]:
        return {s: getattr(self, s) for s in self.__slots__ if getattr(self, s) is not None}


# ─── Category Inference ──────────────────────────────────────────────

_CATEGORY_PATTERNS: dict[str, list[str]] = {
    "sofa": ["sofa", "couch", "sectional", "loveseat", "futon", "settee"],
    "chair": ["chair", "recliner", "armchair", "accent chair", "lounge chair", "rocking chair", "stool", "bar stool"],
    "table": ["table", "desk", "coffee table", "dining table", "console", "end table", "side table", "nightstand"],
    "bed": ["bed", "headboard", "bed frame", "bunk bed", "daybed", "platform bed", "mattress"],
    "storage": ["dresser", "wardrobe", "cabinet", "shelf", "bookshelf", "bookcase", "drawer", "chest", "closet", "organizer"],
    "lighting": ["lamp", "chandelier", "sconce", "pendant", "floor lamp", "table lamp", "light fixture"],
    "decor": ["mirror", "rug", "carpet", "curtain", "vase", "cushion", "pillow", "throw", "wall art", "frame"],
    "outdoor": ["outdoor", "patio", "garden", "balcony", "deck"],
}

_MATERIAL_KEYWORDS: dict[str, list[str]] = {
    "wood": ["wood", "wooden", "oak", "pine", "walnut", "teak", "bamboo", "hardwood", "timber", "plywood", "birch", "mahogany", "rosewood", "maple", "cherry", "engineered wood"],
    "metal": ["metal", "steel", "iron", "aluminum", "brass", "copper", "chrome", "stainless"],
    "fabric": ["fabric", "upholstered", "velvet", "linen", "cotton", "boucle", "polyester", "microfiber"],
    "leather": ["leather", "faux leather", "pu leather", "vegan leather"],
    "glass": ["glass", "tempered glass", "mirrored"],
    "stone": ["marble", "stone", "granite", "quartz", "concrete", "terrazzo"],
    "rattan": ["rattan", "wicker", "woven", "cane", "seagrass", "sisal"],
    "plastic": ["plastic", "acrylic", "resin", "abs"],
}

_COLOUR_KEYWORDS: dict[str, str] = {
    "white": "white", "black": "black", "brown": "brown", "grey": "grey", "gray": "grey",
    "beige": "beige", "cream": "cream", "ivory": "ivory",
    "blue": "blue", "navy": "navy", "teal": "teal",
    "green": "green", "sage": "sage", "olive": "olive",
    "red": "red", "burgundy": "burgundy", "maroon": "maroon",
    "gold": "gold", "yellow": "yellow",
    "pink": "pink", "orange": "orange", "terracotta": "terracotta",
    "walnut": "brown", "espresso": "brown", "dark": "dark", "light": "light",
    "natural": "natural", "rustic": "brown",
}

_ROOM_KEYWORDS: dict[str, list[str]] = {
    "LivingRoom": ["living room", "lounge", "family room", "den"],
    "Bedroom": ["bedroom", "bed", "nightstand", "dresser", "wardrobe"],
    "Kitchen": ["kitchen", "bar", "counter", "cabinet"],
    "Dining": ["dining", "dinner"],
    "Bathroom": ["bathroom", "bath", "vanity", "shower"],
    "Office": ["office", "desk", "study", "workspace"],
}

# Culture → style keyword affinities
_CULTURE_STYLE_MAP: dict[str, list[str]] = {
    "Indian Traditional": ["indian", "ethnic", "mandala", "paisley", "brass", "teak", "rosewood", "carved", "ornate"],
    "Japanese": ["japanese", "zen", "minimalist", "bamboo", "tatami", "shoji", "wabi"],
    "Arabic": ["arabic", "moroccan", "zellige", "mosaic", "arabesque", "hammered", "copper"],
    "Mediterranean": ["mediterranean", "terracotta", "rustic", "wrought iron", "coastal", "farmhouse"],
    "Scandinavian": ["scandinavian", "nordic", "hygge", "swedish", "danish", "birch", "light oak"],
    "African": ["african", "tribal", "ethnic", "mud cloth", "woven", "hand-carved", "sisal"],
    "Western Modern": ["modern", "contemporary", "industrial", "mid-century", "sleek", "chrome", "glass"],
}

_THEME_STYLE_MAP: dict[str, list[str]] = {
    "Minimal": ["minimal", "minimalist", "clean", "simple", "sleek", "matte", "hidden"],
    "Classic": ["classic", "traditional", "timeless", "elegant", "refined", "wingback"],
    "Royal": ["royal", "luxury", "opulent", "velvet", "gold", "crystal", "tufted", "ornate", "gilded"],
    "Gen Z": ["trendy", "colorful", "eclectic", "sustainable", "vintage", "retro", "boho", "thrift"],
}


def _infer_category(text: str) -> str:
    lower = text.lower()
    for cat, keywords in _CATEGORY_PATTERNS.items():
        if any(kw in lower for kw in keywords):
            return cat
    return "other"


def _infer_materials(text: str) -> list[str]:
    lower = text.lower()
    return [mat for mat, keywords in _MATERIAL_KEYWORDS.items() if any(kw in lower for kw in keywords)]


def _infer_colours(text: str) -> list[str]:
    lower = text.lower()
    found = set()
    for kw, colour in _COLOUR_KEYWORDS.items():
        if kw in lower:
            found.add(colour)
    return list(found)


def _infer_rooms(text: str) -> list[str]:
    lower = text.lower()
    return [room for room, keywords in _ROOM_KEYWORDS.items() if any(kw in lower for kw in keywords)]


def _infer_culture_fit(text: str) -> list[str]:
    lower = text.lower()
    return [c for c, keywords in _CULTURE_STYLE_MAP.items() if any(kw in lower for kw in keywords)]


def _infer_theme_fit(text: str) -> list[str]:
    lower = text.lower()
    return [t for t, keywords in _THEME_STYLE_MAP.items() if any(kw in lower for kw in keywords)]


def _parse_price(price_str: str | None) -> float | None:
    if not price_str:
        return None
    # Handle $46.79, ₹9,926, etc.
    cleaned = re.sub(r"[^\d.]", "", price_str.replace(",", ""))
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def _budget_tier(price: float | None, currency: str = "usd") -> str:
    if price is None:
        return "unknown"
    if currency == "inr":
        if price < 5000:
            return "low"
        elif price < 20000:
            return "medium"
        else:
            return "high"
    # USD
    if price < 100:
        return "low"
    elif price < 500:
        return "medium"
    else:
        return "high"


# ─── Data Loading ────────────────────────────────────────────────────

def _load_ecommerce() -> list[CatalogProduct]:
    """Load ecommerce_furniture_dataset_2024.csv."""
    products = []
    if not _ECOMMERCE_CSV.exists():
        return products

    with open(_ECOMMERCE_CSV, encoding="utf-8-sig") as f:
        for i, row in enumerate(csv.DictReader(f)):
            title = row.get("productTitle", "").strip().strip('"')
            if not title:
                continue

            price_str = row.get("price", "")
            price = _parse_price(price_str)
            sold_str = row.get("sold", "0")
            sold = int(re.sub(r"[^\d]", "", sold_str) or 0) if sold_str else 0

            combined = f"{title} {row.get('tagText', '')}"
            products.append(CatalogProduct(
                product_id=f"ecom_{i}",
                name=title[:120],
                category=_infer_category(combined),
                styles=[],
                culture_fit=_infer_culture_fit(combined),
                theme_fit=_infer_theme_fit(combined),
                materials=_infer_materials(combined),
                colors=_infer_colours(combined),
                room_suitability=_infer_rooms(combined),
                budget_tier=_budget_tier(price, "usd"),
                price_raw=price_str.strip() if price_str else None,
                price_numeric=price,
                description=f"{title}. Sold: {sold}.",
                tags=[row.get("tagText", "").strip()],
                source="ecommerce_2024",
            ))

    return products


def _load_bar() -> list[CatalogProduct]:
    """Load bar.csv (kitchen cabinets)."""
    products = []
    if not _BAR_CSV.exists():
        return products

    with open(_BAR_CSV, encoding="utf-8-sig") as f:
        for i, row in enumerate(csv.DictReader(f)):
            name = row.get("name", "").strip()
            if not name:
                continue

            details = row.get("product_details", "")
            price_str = row.get("discounted_price", "")
            price = _parse_price(price_str)

            combined = f"{name} {details} {row.get('furniture_type', '')}"
            products.append(CatalogProduct(
                product_id=f"bar_{i}",
                name=name[:120],
                category=_infer_category(combined) or "storage",
                styles=[],
                culture_fit=_infer_culture_fit(combined),
                theme_fit=_infer_theme_fit(combined),
                materials=_infer_materials(combined),
                colors=_infer_colours(combined),
                room_suitability=_infer_rooms(combined) or ["Kitchen"],
                budget_tier=_budget_tier(price, "inr"),
                price_raw=price_str.strip() if price_str else None,
                price_numeric=price,
                description=name,
                tags=[row.get("furniture_type", "").strip()],
                source="bar_csv",
            ))

    return products


def _load_interior_design() -> list[CatalogProduct]:
    """Load interior_design_dataset.csv as style reference products."""
    products = []
    if not _INTERIOR_CSV.exists():
        return products

    with open(_INTERIOR_CSV, encoding="utf-8-sig") as f:
        for i, row in enumerate(csv.DictReader(f)):
            desc = row.get("design_description", "").strip()
            if not desc:
                continue

            style = row.get("style_tags", "").strip()
            material = row.get("material_type", "").strip()
            palette = row.get("color_palette", "").strip()
            pref = row.get("user_preference", "").strip()

            combined = f"{desc} {style} {material} {palette} {pref}"
            products.append(CatalogProduct(
                product_id=f"design_{i}",
                name=f"{style.title()} Design Reference — {desc[:60]}",
                category="design_reference",
                styles=[style] if style else [],
                culture_fit=_infer_culture_fit(combined),
                theme_fit=_infer_theme_fit(combined),
                materials=_infer_materials(combined) or ([material] if material else []),
                colors=_infer_colours(combined),
                room_suitability=_infer_rooms(combined),
                budget_tier="unknown",
                price_raw=None,
                price_numeric=None,
                description=f"{desc} Style: {style}. Material: {material}. Palette: {palette}. User preference: {pref}.",
                tags=[style, material],
                source="interior_design_csv",
            ))

    return products


# ─── Catalog Search Engine ───────────────────────────────────────────

class FurnitureCatalog:
    """Searchable furniture catalog built from real repository data."""

    def __init__(self):
        self._products: list[CatalogProduct] = []
        self._load_all()
        logger.info(
            "Furniture catalog loaded: %d products (%d ecommerce, %d bar, %d design refs)",
            len(self._products),
            sum(1 for p in self._products if p.source == "ecommerce_2024"),
            sum(1 for p in self._products if p.source == "bar_csv"),
            sum(1 for p in self._products if p.source == "interior_design_csv"),
        )

    def _load_all(self):
        self._products = _load_ecommerce() + _load_bar() + _load_interior_design()

    def search(
        self,
        query: str = "",
        category: str | None = None,
        culture: str | None = None,
        theme: str | None = None,
        budget: str | None = None,
        material: str | None = None,
        color: str | None = None,
        room: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """
        Search catalog with optional filters and synonym expansion.

        Returns list of product dicts sorted by relevance.
        """
        query_lower = query.lower()
        query_words = set(re.findall(r"[a-z0-9]+", query_lower)) if query_lower else set()

        # Expand query with synonyms for better recall
        synonym_map = {
            "couch": "sofa", "sofa": "couch", "settee": "sofa",
            "cupboard": "cabinet", "cabinet": "cupboard",
            "wardrobe": "closet", "closet": "wardrobe",
            "desk": "table", "nightstand": "bedside",
            "rug": "carpet", "carpet": "rug",
            "drapes": "curtain", "curtain": "drapes",
            "recliner": "armchair", "ottoman": "footstool",
            "bookcase": "bookshelf", "bookshelf": "bookcase",
            "vanity": "dresser",
        }
        expanded = set(query_words)
        for w in query_words:
            if w in synonym_map:
                expanded.add(synonym_map[w])

        scored: list[tuple[CatalogProduct, float]] = []

        for product in self._products:
            score = 0.0

            # Query keyword matching (against name + description)
            if expanded:
                product_text = f"{product.name} {product.description}".lower()
                product_words = set(re.findall(r"[a-z0-9]+", product_text))
                overlap = expanded.intersection(product_words)
                if not overlap:
                    # Partial match (substring)
                    partial = sum(1 for qw in expanded if qw in product_text)
                    if partial == 0:
                        continue
                    score += partial * 0.5
                else:
                    score += len(overlap) * 1.0

            # Filter boosts
            if category and product.category == category:
                score += 2.0
            elif category and product.category != category and category != "any":
                continue  # strict filter

            if culture and culture in (product.culture_fit or []):
                score += 1.5
            if theme and theme in (product.theme_fit or []):
                score += 1.5
            if budget and product.budget_tier == budget:
                score += 1.0
            if material and material in (product.materials or []):
                score += 1.0
            if color and color in (product.colors or []):
                score += 1.0
            if room and room in (product.room_suitability or []):
                score += 1.0

            # Popularity signal (sold count in description)
            if product.source == "ecommerce_2024" and product.description:
                sold_match = re.search(r"Sold: (\d+)", product.description)
                if sold_match:
                    sold = int(sold_match.group(1))
                    if sold > 100:
                        score += 0.5
                    if sold > 500:
                        score += 0.5

            if score > 0:
                scored.append((product, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [p.to_dict() for p, _ in scored[:top_k]]

    def get_categories(self) -> dict[str, int]:
        """Return available categories and counts."""
        cats: dict[str, int] = {}
        for p in self._products:
            cat = p.category or "other"
            cats[cat] = cats.get(cat, 0) + 1
        return dict(sorted(cats.items(), key=lambda x: x[1], reverse=True))

    @property
    def product_count(self) -> int:
        return len(self._products)


# ─── Singleton ───────────────────────────────────────────────────────

_catalog: FurnitureCatalog | None = None


def get_catalog() -> FurnitureCatalog:
    global _catalog
    if _catalog is None:
        _catalog = FurnitureCatalog()
    return _catalog
