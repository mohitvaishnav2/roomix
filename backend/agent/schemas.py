"""
Agent Schemas — Pydantic models for agent internals and API contracts.

Backward-compatible with the existing iOS ChatRequest/ChatResponse.
New optional fields enable richer context passing.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ─── Intent Classification ──────────────────────────────────────────

class Intent(str, Enum):
    GREETING = "greeting"
    GENERAL_ADVICE = "general_advice"
    EXPLAIN_RECOMMENDATION = "explain_recommendation"
    GENERATE_RECOMMENDATIONS = "generate_recommendations"
    GENERATE_SCENE = "generate_scene"
    COMPARE_DESIGNS = "compare_designs"
    ROOM_CONTEXT_QUESTION = "room_context_question"
    SIMPLIFY_RECOMMENDATION = "simplify_recommendation"
    SAVE_PREFERENCE = "save_preference"
    RECALL_MEMORY = "recall_memory"
    CATALOG_SEARCH = "catalog_search"
    UNKNOWN = "unknown"


class ExtractedEntities(BaseModel):
    """Entities extracted from a user message."""
    cultures: list[str] = Field(default_factory=list)
    themes: list[str] = Field(default_factory=list)
    furniture_items: list[str] = Field(default_factory=list)
    preferences: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    colors: list[str] = Field(default_factory=list)


class IntentResult(BaseModel):
    intent: Intent
    confidence: float
    entities: ExtractedEntities = Field(default_factory=ExtractedEntities)


# ─── Tool Results ────────────────────────────────────────────────────

class ToolResult(BaseModel):
    tool_name: str
    success: bool
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


# ─── Agent Context ───────────────────────────────────────────────────

class AgentContext(BaseModel):
    """Full context available to the agent for a single turn."""
    message: str
    history: list[dict[str, str]] = Field(default_factory=list)
    session_id: str | None = None
    user_id: str | None = None
    # Optional context from client or session memory
    room_analysis: dict[str, Any] | None = None
    recommendations: dict[str, Any] | None = None
    current_culture: str | None = None
    current_theme: str | None = None
