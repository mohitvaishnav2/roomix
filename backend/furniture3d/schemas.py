"""
Furniture-to-3D Schemas — data models for the entire generation pipeline.

Covers: request intake, design spec, generation result, material definitions.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ─── Enums ───────────────────────────────────────────────────────────

class FurnitureCategory(str, Enum):
    SOFA = "sofa"
    CHAIR = "chair"
    TABLE = "table"
    BED = "bed"
    WARDROBE = "wardrobe"
    SHELF = "shelf"
    CABINET = "cabinet"
    DESK = "desk"
    COFFEE_TABLE = "coffee_table"
    SIDE_TABLE = "side_table"
    LAMP = "lamp"
    UNKNOWN = "unknown"


class MaterialType(str, Enum):
    LEATHER = "leather"
    FABRIC = "fabric"
    WOOD = "wood"
    METAL = "metal"
    GLASS = "glass"
    MARBLE = "marble"
    ENGINEERED_BOARD = "engineered_board"
    RATTAN = "rattan"
    VELVET = "velvet"
    PLASTIC = "plastic"


class StyleType(str, Enum):
    MINIMAL = "minimal"
    MODERN = "modern"
    CLASSIC = "classic"
    ROYAL = "royal"
    JAPANESE = "japanese"
    SCANDINAVIAN = "scandinavian"
    INDUSTRIAL = "industrial"
    MEDITERRANEAN = "mediterranean"
    ART_DECO = "art_deco"
    MID_CENTURY = "mid_century"


class GenerationStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class OutputFormat(str, Enum):
    GLB = "glb"
    USDZ = "usdz"
    OBJ = "obj"


# ─── Dimensions ──────────────────────────────────────────────────────

class Dimensions(BaseModel):
    """Dimensions in centimeters."""
    width: float = Field(..., description="Width in cm")
    depth: float = Field(..., description="Depth in cm")
    height: float = Field(..., description="Height in cm")

    def to_meters(self) -> tuple[float, float, float]:
        return self.width / 100.0, self.depth / 100.0, self.height / 100.0


# ─── Material Spec ───────────────────────────────────────────────────

class MaterialSpec(BaseModel):
    """Material assignment for a furniture part."""
    material_type: MaterialType
    color_name: str = "natural"
    color_hex: str = "#8B7355"
    roughness: float = Field(0.5, ge=0.0, le=1.0)
    metallic: float = Field(0.0, ge=0.0, le=1.0)
    part_name: str = "body"  # which part this applies to


# ─── Component Parts ────────────────────────────────────────────────

class ComponentSpec(BaseModel):
    """Specification for one modular component of the furniture."""
    part_name: str                  # e.g., "seat", "backrest", "leg_fl"
    shape: str = "box"              # box, cylinder, sphere, wedge
    position: tuple[float, float, float] = (0.0, 0.0, 0.0)  # meters
    size: tuple[float, float, float] = (0.1, 0.1, 0.1)       # meters (w, h, d)
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0)   # radians
    corner_radius: float = 0.005
    material_name: str = "body"     # reference to a MaterialSpec.part_name


# ─── Design Spec ─────────────────────────────────────────────────────

class DesignSpec(BaseModel):
    """Normalized, complete furniture design specification.
    
    This is the central data structure — the bridge between the
    natural-language request and the geometry generator.
    """
    category: FurnitureCategory
    subcategory: str = ""           # e.g., "sectional", "armchair", "dining"
    style: StyleType = StyleType.MODERN
    dimensions: Dimensions
    materials: list[MaterialSpec] = Field(default_factory=list)
    components: list[ComponentSpec] = Field(default_factory=list)

    # Design features
    leg_style: str = "straight"     # straight, tapered, hairpin, turned, none
    leg_count: int = 4
    arm_style: str = "none"         # none, square, rounded, rolled
    back_style: str = "none"        # none, low, high, tufted, slatted
    cushion_count: int = 0
    has_storage: bool = False
    has_drawers: int = 0
    shelf_count: int = 0
    door_count: int = 0

    # Metadata
    design_notes: str = ""
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    reference_image_used: bool = False


# ─── Request / Response ──────────────────────────────────────────────

class FurnitureRequest(BaseModel):
    """Incoming request to generate a 3D furniture model."""
    request_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    user_id: str | None = None
    furniture_name: str = ""
    furniture_type: str = ""        # user-specified type hint
    prompt: str                     # the full natural-language request
    style: str = ""
    material: str = ""
    color: str = ""
    dimensions: Dimensions | None = None
    reference_image_base64: str | None = None
    room_context: dict[str, Any] | None = None
    desired_output_format: OutputFormat = OutputFormat.GLB


class GenerationArtifact(BaseModel):
    """One generated output file."""
    format: OutputFormat
    file_path: str
    file_size_bytes: int = 0


class FurnitureResponse(BaseModel):
    """Complete response from the generation pipeline."""
    request_id: str
    status: GenerationStatus
    normalized_spec: DesignSpec | None = None
    artifacts: list[GenerationArtifact] = Field(default_factory=list)
    thumbnail_path: str | None = None
    generation_notes: str = ""
    confidence: float = 0.0
    fallback_used: bool = False
    processing_time_ms: int = 0
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    @property
    def model_path(self) -> str | None:
        if self.artifacts:
            return self.artifacts[0].file_path
        return None


# ─── Material Presets ────────────────────────────────────────────────

MATERIAL_PRESETS: dict[str, dict[str, Any]] = {
    "cognac_leather": {"color_name": "cognac", "color_hex": "#C07040", "roughness": 0.35, "metallic": 0.0},
    "black_leather":  {"color_name": "black", "color_hex": "#1A1A1A", "roughness": 0.30, "metallic": 0.05},
    "brown_leather":  {"color_name": "brown", "color_hex": "#6B4226", "roughness": 0.35, "metallic": 0.0},
    "white_leather":  {"color_name": "white", "color_hex": "#F0EDE8", "roughness": 0.30, "metallic": 0.0},
    "cream_fabric":   {"color_name": "cream", "color_hex": "#F5F0E1", "roughness": 0.8, "metallic": 0.0},
    "grey_fabric":    {"color_name": "grey", "color_hex": "#808080", "roughness": 0.8, "metallic": 0.0},
    "navy_fabric":    {"color_name": "navy", "color_hex": "#1B2A4A", "roughness": 0.8, "metallic": 0.0},
    "blue_velvet":    {"color_name": "blue velvet", "color_hex": "#1A3A6A", "roughness": 0.65, "metallic": 0.02},
    "red_velvet":     {"color_name": "red velvet", "color_hex": "#8B0000", "roughness": 0.65, "metallic": 0.02},
    "green_velvet":   {"color_name": "green velvet", "color_hex": "#2E5339", "roughness": 0.65, "metallic": 0.02},
    "walnut_wood":    {"color_name": "walnut", "color_hex": "#5C4033", "roughness": 0.55, "metallic": 0.0},
    "oak_wood":       {"color_name": "oak", "color_hex": "#C8A96E", "roughness": 0.55, "metallic": 0.0},
    "light_oak_wood": {"color_name": "light oak", "color_hex": "#D4B896", "roughness": 0.55, "metallic": 0.0},
    "teak_wood":      {"color_name": "teak", "color_hex": "#6B4A2E", "roughness": 0.50, "metallic": 0.0},
    "bamboo_wood":    {"color_name": "bamboo", "color_hex": "#D4C464", "roughness": 0.50, "metallic": 0.0},
    "pine_wood":      {"color_name": "pine", "color_hex": "#C5A85A", "roughness": 0.60, "metallic": 0.0},
    "mahogany_wood":  {"color_name": "mahogany", "color_hex": "#4E2728", "roughness": 0.45, "metallic": 0.0},
    "black_metal":    {"color_name": "black metal", "color_hex": "#1C1C1C", "roughness": 0.25, "metallic": 0.85},
    "chrome_metal":   {"color_name": "chrome", "color_hex": "#C0C0C0", "roughness": 0.10, "metallic": 0.95},
    "brass_metal":    {"color_name": "brass", "color_hex": "#B5A642", "roughness": 0.20, "metallic": 0.80},
    "gold_metal":     {"color_name": "gold", "color_hex": "#D4AF37", "roughness": 0.15, "metallic": 0.90},
    "copper_metal":   {"color_name": "copper", "color_hex": "#B87333", "roughness": 0.25, "metallic": 0.80},
    "wrought_iron":   {"color_name": "iron", "color_hex": "#3D3D3D", "roughness": 0.50, "metallic": 0.70},
    "clear_glass":    {"color_name": "clear glass", "color_hex": "#E8EFF5", "roughness": 0.05, "metallic": 0.10},
    "white_marble":   {"color_name": "white marble", "color_hex": "#F0EDE5", "roughness": 0.20, "metallic": 0.05},
    "black_marble":   {"color_name": "black marble", "color_hex": "#1A1A2E", "roughness": 0.20, "metallic": 0.05},
    "rattan_natural": {"color_name": "natural rattan", "color_hex": "#C4A35A", "roughness": 0.70, "metallic": 0.0},
    "white_mdf":      {"color_name": "white MDF", "color_hex": "#F0F0F0", "roughness": 0.40, "metallic": 0.0},
    "engineered_oak": {"color_name": "engineered oak", "color_hex": "#C8A96E", "roughness": 0.50, "metallic": 0.0},
}


# ─── Default Dimensions per Category ────────────────────────────────

DEFAULT_DIMENSIONS: dict[FurnitureCategory, Dimensions] = {
    FurnitureCategory.SOFA:         Dimensions(width=200, depth=85, height=82),
    FurnitureCategory.CHAIR:        Dimensions(width=60, depth=60, height=85),
    FurnitureCategory.TABLE:        Dimensions(width=140, depth=80, height=75),
    FurnitureCategory.BED:          Dimensions(width=180, depth=210, height=45),
    FurnitureCategory.WARDROBE:     Dimensions(width=120, depth=60, height=200),
    FurnitureCategory.SHELF:        Dimensions(width=80, depth=30, height=180),
    FurnitureCategory.CABINET:      Dimensions(width=100, depth=45, height=90),
    FurnitureCategory.DESK:         Dimensions(width=120, depth=60, height=75),
    FurnitureCategory.COFFEE_TABLE: Dimensions(width=120, depth=60, height=42),
    FurnitureCategory.SIDE_TABLE:   Dimensions(width=45, depth=45, height=55),
    FurnitureCategory.LAMP:         Dimensions(width=30, depth=30, height=60),
    FurnitureCategory.UNKNOWN:      Dimensions(width=60, depth=60, height=60),
}
