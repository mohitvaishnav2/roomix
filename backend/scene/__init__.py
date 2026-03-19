"""
RoomIX Scene Generation — unified room-scene spec and generation pipelines.

All input paths (single-image, multi-image, chat description) converge into
a single RoomScene specification that drives VR rendering on iOS.
"""

from .schemas import RoomScene, SceneObject, WallData, FloorData, SceneSourceType
from .generator import generate_scene_from_analysis, generate_scene_from_multi_analysis, generate_scene_from_description

__all__ = [
    "RoomScene", "SceneObject", "WallData", "FloorData", "SceneSourceType",
    "generate_scene_from_analysis",
    "generate_scene_from_multi_analysis",
    "generate_scene_from_description",
]
