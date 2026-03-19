"""Furniture-to-3D generation pipeline for RoomIX."""

from .schemas import FurnitureRequest, FurnitureResponse, DesignSpec
from .agent import Furniture3DAgent, get_furniture_agent

__all__ = [
    "FurnitureRequest", "FurnitureResponse", "DesignSpec",
    "Furniture3DAgent", "get_furniture_agent",
]
