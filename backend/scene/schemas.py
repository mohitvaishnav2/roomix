"""
RoomScene Schemas — the single unified scene specification for RoomIX.

Every input path (image, multi-image, chat) produces a RoomScene.
The iOS VR renderer consumes exactly this schema.
"""

from __future__ import annotations
import uuid
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class SceneSourceType(str, Enum):
    IMAGE = "image"
    MULTI_IMAGE = "multi_image"
    CHAT = "chat"
    DEMO = "demo"


class SceneObject(BaseModel):
    """A single furniture / object in the room scene."""
    object_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    category: str                   # sofa, chair, table, wardrobe, lamp, bed, ...
    label: str                      # Human-readable name (e.g. "Oak dining table")
    asset_type: str = "procedural"  # procedural | usdz | glb
    asset_id: Optional[str] = None  # ID for generated 3D assets
    material: str = ""              # wood, leather, fabric, metal, ...
    color: str = ""                 # primary color name or hex
    color_hex: str = "#8B7355"      # hex for VR tinting
    style: str = ""                 # modern, classic, minimal, ...
    count: int = 1
    position: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])  # x, y, z
    rotation: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])  # euler degrees
    scale: list[float] = Field(default_factory=lambda: [1.0, 1.0, 1.0])
    zone: str = ""                  # center, left_wall, right_wall, back_wall, corner
    source_confidence: float = 0.5  # how confident is the placement
    editable: bool = True


class WallData(BaseModel):
    """Per-wall visual data."""
    wall_id: str                # front, back, left, right
    color_hex: str = "#E8E0D8"
    material: str = "paint"     # paint, wallpaper, brick, stone, tile, wood
    texture_hint: str = ""      # e.g. "matte finish", "textured plaster"
    has_window: bool = False
    has_door: bool = False


class FloorData(BaseModel):
    """Floor visual data."""
    color_hex: str = "#C4B6A6"
    material: str = "wood"      # wood, tile, carpet, marble, concrete
    texture_hint: str = ""


class RoomScene(BaseModel):
    """
    The unified room-scene specification.
    
    All input pipelines (single-image, multi-image, chat)
    produce this exact structure. The iOS VR renderer
    expects this and only this.
    """
    scene_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    source_type: SceneSourceType
    room_type: str = "living room"
    style: str = "modern"
    theme: str = ""
    culture: str = ""
    dimensions_estimate: str = "4m × 5m"
    room_width: float = 5.0     # metres
    room_depth: float = 4.0     # metres
    room_height: float = 2.8    # metres

    # Visual data
    walls: list[WallData] = Field(default_factory=list)
    floor: FloorData = Field(default_factory=FloorData)
    palette: list[str] = Field(default_factory=list)  # hex colours for accents

    # Objects
    objects: list[SceneObject] = Field(default_factory=list)

    # Metadata
    notes: str = ""
    confidence: float = 0.5
    fallback_used: bool = False
    generation_method: str = "rule_based"
