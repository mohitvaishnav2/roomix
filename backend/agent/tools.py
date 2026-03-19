"""
Agent Tools — modular, registered tool implementations.

Each tool:
  - Has a single responsibility
  - Receives session_id + relevant params
  - Returns a ToolResult with structured data
  - Handles missing context gracefully (never crashes)

Tools:
  1. get_room_analysis       — Retrieve room analysis from session
  2. generate_recommendations — Generate design recommendations
  3. explain_recommendation   — Explain why items were recommended
  4. compare_design_options   — Compare two culture/theme combos
  5. save_user_preference     — Parse + store user preferences
  6. load_user_memory         — Load session + persistent user memory
  7. general_design_advice    — Grounded advice from KB + room context
  8. search_furniture_catalog — Search real product catalog
  9. search_design_knowledge  — Search design knowledge base (RAG)
  10. get_conversation_context — Get session conversation summary
"""

import logging
import re
from typing import Any

from .schemas import ToolResult
from .memory import get_session_memory, get_persistent_memory, get_firestore_adapter
from .knowledge_base import get_knowledge_base
from .catalog import get_catalog

logger = logging.getLogger("roomix.agent.tools")

# ─── Recommendation engine reference (set at startup from main.py) ──
_rec_engine = None


def set_rec_engine(engine):
    global _rec_engine
    _rec_engine = engine


# ─── Tool Registry ──────────────────────────────────────────────────

TOOL_REGISTRY: dict[str, callable] = {}


def register_tool(name: str):
    def decorator(func):
        TOOL_REGISTRY[name] = func
        return func
    return decorator


# ════════════════════════════════════════════════════════════════════
#  TOOL 1 — Get Room Analysis
# ════════════════════════════════════════════════════════════════════

@register_tool("get_room_analysis")
def get_room_analysis_tool(session_id: str, **kwargs) -> ToolResult:
    """Retrieve the latest room analysis from session memory."""
    analysis = get_session_memory().get(session_id, "room_analysis")
    if analysis:
        return ToolResult(tool_name="get_room_analysis", success=True,
                          data={"analysis": analysis})
    return ToolResult(
        tool_name="get_room_analysis", success=False,
        error="No room analysis available. Upload a room image first via the Upload tab.",
    )


# ════════════════════════════════════════════════════════════════════
#  TOOL 2 — Generate Recommendations
# ════════════════════════════════════════════════════════════════════

@register_tool("generate_recommendations")
def generate_recommendations_tool(
    session_id: str,
    culture: str | None = None,
    theme: str | None = None,
    **kwargs,
) -> ToolResult:
    """Generate design recommendations using the recommendation engine."""
    if _rec_engine is None:
        return ToolResult(tool_name="generate_recommendations", success=False,
                          error="Recommendation engine not loaded.")

    mem = get_session_memory()
    analysis = mem.get(session_id, "room_analysis")

    culture = culture or mem.get(session_id, "culture") or "Western Modern"
    theme = theme or mem.get(session_id, "theme") or "Classic"

    room_info = _analysis_to_room_info(analysis)

    try:
        result = _rec_engine.generate(room_info, culture, theme)

        # Persist in session
        mem.set(session_id, "recommendations", result)
        mem.set(session_id, "culture", culture)
        mem.set(session_id, "theme", theme)

        # Persist to user profile if available
        user_id = kwargs.get("user_id")
        if user_id:
            pmem = get_persistent_memory()
            pmem.set_last_design(user_id, culture, theme)
            pmem.add_history_entry(user_id, {
                "action": "generated_recommendations",
                "culture": culture, "theme": theme,
                "furniture_count": len(result.get("furniture", [])),
            })
            # Firestore sync
            fa = get_firestore_adapter()
            if fa.available:
                fa.sync_history_entry(user_id, {
                    "action": "generated_recommendations",
                    "culture": culture, "theme": theme,
                })

        return ToolResult(
            tool_name="generate_recommendations", success=True,
            data={"recommendations": result, "culture": culture,
                  "theme": theme, "has_room_context": analysis is not None},
        )
    except Exception as e:
        logger.exception("Recommendation generation failed")
        return ToolResult(tool_name="generate_recommendations",
                          success=False, error=str(e))


# ════════════════════════════════════════════════════════════════════
#  TOOL 3 — Explain Recommendation
# ════════════════════════════════════════════════════════════════════

@register_tool("explain_recommendation")
def explain_recommendation_tool(
    session_id: str, query: str = "", **kwargs,
) -> ToolResult:
    """Explain why specific items were recommended, grounded in KB data."""
    from ml.inference.recommendation_engine import CULTURE_KB, THEME_KB

    mem = get_session_memory()
    recs = mem.get(session_id, "recommendations")
    culture = mem.get(session_id, "culture") or "Western Modern"
    theme = mem.get(session_id, "theme") or "Classic"
    analysis = mem.get(session_id, "room_analysis")

    if not recs:
        return ToolResult(
            tool_name="explain_recommendation", success=False,
            error="No recommendations to explain yet. Generate recommendations first.",
        )

    cult_data = CULTURE_KB.get(culture, {})
    theme_data = THEME_KB.get(theme, {})

    # Also fetch deeper knowledge from KB
    kb = get_knowledge_base()
    kb_results = kb.search(query or f"{culture} {theme} design", top_k=2, culture=culture, theme=theme)

    query_lower = query.lower()
    explained: list[dict] = []

    for category in ("furniture", "colors", "lighting", "layout"):
        for item in recs.get(category, []):
            name = item.get("name", item.get("title", "")).lower()
            if name and (name in query_lower or any(w in query_lower for w in name.split() if len(w) > 3)):
                explained.append({
                    "category": category, "item": item,
                    "culture_context": {
                        "materials": cult_data.get("materials", []),
                        "patterns": cult_data.get("patterns", []),
                        "lighting_style": cult_data.get("lighting_style", ""),
                    },
                    "theme_context": {
                        "vibe": theme_data.get("vibe", ""),
                        "formality": theme_data.get("modifiers", {}).get("formality", ""),
                    },
                })

    # No specific item matched → explain overall approach
    if not explained:
        explained = [{
            "category": "overall",
            "item": {"name": "all recommendations"},
            "culture_context": {
                "name": culture,
                "materials": cult_data.get("materials", []),
                "patterns": cult_data.get("patterns", []),
                "lighting_style": cult_data.get("lighting_style", ""),
            },
            "theme_context": {
                "name": theme,
                "vibe": theme_data.get("vibe", ""),
                "formality": theme_data.get("modifiers", {}).get("formality", ""),
            },
        }]

    return ToolResult(
        tool_name="explain_recommendation", success=True,
        data={
            "explained_items": explained,
            "culture": culture, "theme": theme,
            "room_context": analysis,
            "knowledge_context": kb_results[:2],
            "total_recommendations": {
                cat: len(recs.get(cat, [])) for cat in ("furniture", "colors", "lighting", "layout")
            },
        },
    )


# ════════════════════════════════════════════════════════════════════
#  TOOL 4 — Compare Design Options
# ════════════════════════════════════════════════════════════════════

@register_tool("compare_design_options")
def compare_design_options_tool(
    session_id: str,
    cultures: list[str] | None = None,
    themes: list[str] | None = None,
    **kwargs,
) -> ToolResult:
    """Generate recommendations for two culture/theme combos and compare."""
    if _rec_engine is None:
        return ToolResult(tool_name="compare_design_options", success=False,
                          error="Recommendation engine not loaded.")

    from ml.inference.recommendation_engine import CULTURE_KB, THEME_KB

    mem = get_session_memory()
    analysis = mem.get(session_id, "room_analysis")
    room_info = _analysis_to_room_info(analysis)

    # Build two combos
    cultures = cultures or []
    themes = themes or []

    if len(cultures) >= 2:
        combo_a = {"culture": cultures[0], "theme": themes[0] if themes else "Classic"}
        combo_b = {"culture": cultures[1], "theme": themes[1] if len(themes) > 1 else (themes[0] if themes else "Classic")}
    elif len(cultures) == 1 and len(themes) >= 2:
        combo_a = {"culture": cultures[0], "theme": themes[0]}
        combo_b = {"culture": cultures[0], "theme": themes[1]}
    elif len(themes) >= 2:
        fallback_culture = mem.get(session_id, "culture") or "Western Modern"
        combo_a = {"culture": fallback_culture, "theme": themes[0]}
        combo_b = {"culture": fallback_culture, "theme": themes[1]}
    else:
        return ToolResult(
            tool_name="compare_design_options", success=False,
            error="Please specify two design directions to compare (e.g., 'Compare Japanese Minimal vs Arabic Royal').",
        )

    try:
        recs_a = _rec_engine.generate(room_info, combo_a["culture"], combo_a["theme"])
        recs_b = _rec_engine.generate(room_info, combo_b["culture"], combo_b["theme"])

        return ToolResult(
            tool_name="compare_design_options", success=True,
            data={
                "option_a": {
                    "label": f"{combo_a['culture']} + {combo_a['theme']}",
                    "culture_data": CULTURE_KB.get(combo_a["culture"], {}),
                    "theme_data": THEME_KB.get(combo_a["theme"], {}),
                    "recommendations": recs_a,
                },
                "option_b": {
                    "label": f"{combo_b['culture']} + {combo_b['theme']}",
                    "culture_data": CULTURE_KB.get(combo_b["culture"], {}),
                    "theme_data": THEME_KB.get(combo_b["theme"], {}),
                    "recommendations": recs_b,
                },
                "has_room_context": analysis is not None,
            },
        )
    except Exception as e:
        logger.exception("Comparison generation failed")
        return ToolResult(tool_name="compare_design_options",
                          success=False, error=str(e))


# ════════════════════════════════════════════════════════════════════
#  TOOL 5 — Save User Preference
# ════════════════════════════════════════════════════════════════════

@register_tool("save_user_preference")
def save_user_preference_tool(
    session_id: str,
    user_id: str | None = None,
    preferences: list[str] | None = None,
    raw_message: str = "",
    **kwargs,
) -> ToolResult:
    """Parse and save user preferences from natural language."""
    mem = get_session_memory()
    parsed = _parse_preferences(raw_message)

    if preferences:
        for p in preferences:
            if p not in parsed["raw_preferences"]:
                parsed["raw_preferences"].append(p)

    # Session storage
    existing = mem.get(session_id, "preferences") or []
    combined_preferences = existing + parsed.get("raw_preferences", [])
    # Preserve order while avoiding repeated echoing of the same stated preference.
    deduped_preferences = list(dict.fromkeys(
        p.strip() for p in combined_preferences if isinstance(p, str) and p.strip()
    ))
    mem.set(session_id, "preferences", deduped_preferences)

    # Persistent storage
    if user_id:
        pmem = get_persistent_memory()
        for key, value in parsed.items():
            if key != "raw_preferences" and key != "dislikes" and value:
                pmem.save_preference(user_id, key, value)
        if parsed["raw_preferences"]:
            prev = pmem.get_preferences(user_id).get("stated_preferences") or []
            pmem.save_preference(
                user_id, "stated_preferences",
                prev + parsed["raw_preferences"],
            )
        # Save dislikes separately
        for dislike in parsed.get("dislikes", []):
            pmem.add_dislike(user_id, dislike)

        # Firestore sync
        fa = get_firestore_adapter()
        if fa.available:
            fa.sync_preferences(user_id, pmem.get_preferences(user_id))

    return ToolResult(
        tool_name="save_user_preference", success=True,
        data={"saved_preferences": parsed, "persistent": user_id is not None},
    )


# ════════════════════════════════════════════════════════════════════
#  TOOL 6 — Load User Memory
# ════════════════════════════════════════════════════════════════════

@register_tool("load_user_memory")
def load_user_memory_tool(session_id: str, user_id: str | None = None, **kwargs) -> ToolResult:
    """Load session + persistent user memory/preferences."""
    mem = get_session_memory()
    session_preferences = mem.get(session_id, "preferences") or []

    result: dict[str, Any] = {
        "session_preferences": session_preferences,
        "session_culture": mem.get(session_id, "culture"),
        "session_theme": mem.get(session_id, "theme"),
        "has_room_analysis": mem.get(session_id, "room_analysis") is not None,
        "has_recommendations": mem.get(session_id, "recommendations") is not None,
        "conversation_turns": mem.get(session_id, "conversation_turns") or 0,
    }

    if user_id:
        pmem = get_persistent_memory()
        profile = pmem.get_profile(user_id)
        result["persistent_preferences"] = profile.get("preferences", {})
        result["dislikes"] = profile.get("dislikes", [])
        result["history"] = profile.get("history", [])[-5:]
        result["chat_summaries"] = profile.get("chat_summaries", [])[-3:]
        result["last_culture"] = profile.get("last_culture")
        result["last_theme"] = profile.get("last_theme")

        # Try Firestore for latest preferences if available
        fa = get_firestore_adapter()
        if fa.available:
            fs_prefs = fa.load_preferences(user_id)
            if fs_prefs:
                result["firestore_preferences"] = fs_prefs

    effective_preferences = dict(result.get("persistent_preferences", {}))
    if session_preferences:
        effective_preferences["session_stated_preferences"] = session_preferences
    result["effective_preferences"] = effective_preferences

    return ToolResult(tool_name="load_user_memory", success=True, data=result)


# ════════════════════════════════════════════════════════════════════
#  TOOL 7 — General Design Advice (KB-grounded)
# ════════════════════════════════════════════════════════════════════

@register_tool("general_design_advice")
def general_design_advice_tool(
    session_id: str, query: str = "", topics: list[str] | None = None, **kwargs,
) -> ToolResult:
    """Provide grounded design advice using knowledge base retrieval + room context."""
    mem = get_session_memory()
    analysis = mem.get(session_id, "room_analysis")
    culture = mem.get(session_id, "culture")
    theme = mem.get(session_id, "theme")

    kb = get_knowledge_base()
    advice_context: dict[str, Any] = {}

    # Knowledge base retrieval (the real RAG part)
    topic_tags = topics if topics else None
    kb_results = kb.search(
        query, top_k=3, culture=culture, theme=theme, tags=topic_tags,
    )
    if kb_results:
        advice_context["knowledge_results"] = kb_results

    # Room grounding
    if analysis:
        advice_context["room_grounding"] = {
            "style": analysis.get("currentStyle", "Unknown"),
            "lighting": analysis.get("lighting", "Unknown"),
            "furniture": analysis.get("furniture", []),
            "composition": analysis.get("composition", ""),
            "dimensions": analysis.get("dimensions", ""),
        }

    # Culture grounding from KB
    if culture:
        culture_guides = kb.get_culture_guide(culture)
        if culture_guides:
            advice_context["culture_grounding"] = {
                "name": culture,
                "guides": culture_guides[:2],
            }

    # Theme grounding from KB
    if theme:
        theme_guides = kb.get_theme_guide(theme)
        if theme_guides:
            advice_context["theme_grounding"] = {
                "name": theme,
                "guides": theme_guides[:1],
            }

    return ToolResult(
        tool_name="general_design_advice", success=True,
        data={
            "advice_context": advice_context,
            "topics": topics or [],
            "has_room_context": analysis is not None,
            "query": query,
        },
    )


# ════════════════════════════════════════════════════════════════════
#  TOOL 8 — Search Furniture Catalog
# ════════════════════════════════════════════════════════════════════

@register_tool("search_furniture_catalog")
def search_furniture_catalog_tool(
    session_id: str,
    query: str = "",
    category: str | None = None,
    **kwargs,
) -> ToolResult:
    """Search the furniture catalog using real product data."""
    mem = get_session_memory()
    culture = kwargs.get("culture") or mem.get(session_id, "culture")
    theme = kwargs.get("theme") or mem.get(session_id, "theme")

    # Budget from user preferences
    preferences = mem.get(session_id, "preferences") or []
    budget = None
    for pref in preferences:
        if isinstance(pref, str):
            if any(w in pref.lower() for w in ("budget", "cheap", "affordable")):
                budget = "low"
            elif any(w in pref.lower() for w in ("luxury", "premium", "expensive")):
                budget = "high"

    catalog = get_catalog()
    results = catalog.search(
        query=query,
        category=category,
        culture=culture,
        theme=theme,
        budget=budget,
        top_k=5,
    )

    if not results:
        # Broaden search without filters
        results = catalog.search(query=query, top_k=5)

    return ToolResult(
        tool_name="search_furniture_catalog", success=True,
        data={
            "products": results,
            "query": query,
            "filters_applied": {
                "category": category,
                "culture": culture,
                "theme": theme,
                "budget": budget,
            },
            "total_catalog_size": catalog.product_count,
            "result_count": len(results),
            "note": (
                "Products are from our catalog database. "
                "Availability and pricing may vary."
                if results else
                "No exact matches found in our current catalog. "
                "Try a broader search term or different category."
            ),
        },
    )


# ════════════════════════════════════════════════════════════════════
#  TOOL 9 — Search Design Knowledge Base
# ════════════════════════════════════════════════════════════════════

@register_tool("search_design_knowledge")
def search_design_knowledge_tool(
    session_id: str,
    query: str = "",
    category: str | None = None,
    **kwargs,
) -> ToolResult:
    """Search the design knowledge base for grounded answers."""
    mem = get_session_memory()
    culture = mem.get(session_id, "culture")
    theme = mem.get(session_id, "theme")

    kb = get_knowledge_base()
    results = kb.search(
        query, top_k=3, category=category, culture=culture, theme=theme,
    )

    return ToolResult(
        tool_name="search_design_knowledge", success=True,
        data={
            "results": results,
            "query": query,
            "total_documents": kb.document_count,
            "result_count": len(results),
        },
    )


# ════════════════════════════════════════════════════════════════════
#  TOOL 10 — Get Conversation Context
# ════════════════════════════════════════════════════════════════════

@register_tool("get_conversation_context")
def get_conversation_context_tool(session_id: str, **kwargs) -> ToolResult:
    """Get current session context and conversation summary."""
    mem = get_session_memory()
    session_data = mem.get_all(session_id)

    return ToolResult(
        tool_name="get_conversation_context", success=True,
        data={
            "conversation_turns": session_data.get("conversation_turns", 0),
            "conversation_summary": mem.get_conversation_summary(session_id),
            "has_room_analysis": session_data.get("room_analysis") is not None,
            "has_recommendations": session_data.get("recommendations") is not None,
            "current_culture": session_data.get("culture"),
            "current_theme": session_data.get("theme"),
            "preferences": session_data.get("preferences", []),
            "last_intent": session_data.get("last_intent"),
        },
    )


# ─── Helpers ─────────────────────────────────────────────────────────

def _analysis_to_room_info(analysis: dict | None) -> dict:
    """Convert stored analysis dict to the format recommendation engine expects."""
    if not analysis:
        return {
            "dimensions": "Unknown",
            "style": "Modern",
            "furniture": [],
            "lighting": "Moderate",
            "room_type": "LivingRoom",
        }
    comp = analysis.get("composition", "LivingRoom")
    return {
        "dimensions": analysis.get("dimensions", "Unknown"),
        "style": analysis.get("currentStyle", "Modern"),
        "furniture": analysis.get("furniture", []),
        "lighting": analysis.get("lighting", "Moderate"),
        "room_type": comp.split("—")[0].strip() if "—" in comp else "LivingRoom",
    }


def _word_match(word: str, text: str) -> bool:
    """Word-boundary match to prevent substring false positives."""
    return bool(re.search(rf"\b{re.escape(word)}\b", text))


def _parse_preferences(message: str) -> dict:
    """Extract structured preferences from natural language."""
    lower = message.lower()
    prefs: dict[str, Any] = {"raw_preferences": [], "dislikes": []}

    # Budget
    if any(_word_match(w, lower) for w in ("budget", "cheap", "affordable", "low-cost", "inexpensive", "budget-friendly")):
        prefs["budget"] = "low"
    elif any(_word_match(w, lower) for w in ("medium budget", "moderate")):
        prefs["budget"] = "medium"
    elif any(_word_match(w, lower) for w in ("luxury", "premium", "high-end", "expensive")):
        prefs["budget"] = "high"

    # Color preferences
    color_words = [
        "neutral", "warm", "cool", "dark", "light", "bright", "pastel", "earthy",
        "white", "black", "blue", "green", "red", "beige", "gray", "brown",
        "navy", "sage", "olive", "terracotta", "gold", "cream", "ivory",
    ]
    found = [c for c in color_words if _word_match(c, lower)]
    if found:
        prefs["preferred_colors"] = found

    # Material preferences
    material_words = [
        "wood", "metal", "leather", "fabric", "glass", "marble", "stone",
        "bamboo", "rattan", "velvet", "linen", "concrete", "brass", "copper",
    ]
    found_mats = [m for m in material_words if _word_match(m, lower)]
    if found_mats:
        prefs["preferred_materials"] = found_mats

    # Culture inclination
    from .intent import CULTURE_MAP
    for key, val in CULTURE_MAP.items():
        if key in lower:
            prefs["preferred_culture"] = val
            break

    # Theme inclination
    from .intent import THEME_MAP
    for key, val in THEME_MAP.items():
        if key in lower:
            prefs["preferred_theme"] = val
            break

    # Dislikes
    dislike_patterns = [
        r"(?:i don't like|i hate|i dislike|not a fan of|no |avoid ) (.+?)(?:\.|$|,|and )",
    ]
    for pat in dislike_patterns:
        matches = re.findall(pat, lower)
        for m in matches:
            cleaned = m.strip().rstrip(".")
            if cleaned and len(cleaned) > 2:
                prefs["dislikes"].append(cleaned)

    # Raw preference statements
    for pat in (
        r"(?:i prefer|i like|i love|i enjoy|i want) .+?(?:\.|$|,)",
        r"(?:i don't like|i hate|i dislike|not a fan of) .+?(?:\.|$|,)",
    ):
        m = re.search(pat, lower)
        if m:
            prefs["raw_preferences"].append(m.group(0).strip().rstrip("."))

    return prefs


# ════════════════════════════════════════════════════════════════════
#  TOOL 11 — Generate Room Scene from Description
# ════════════════════════════════════════════════════════════════════

@register_tool("generate_room_scene")
def generate_room_scene_tool(
    session_id: str,
    description: str = "",
    culture: str | None = None,
    theme: str | None = None,
    **kwargs,
) -> ToolResult:
    """Generate a unified RoomScene from a chat description."""
    from scene import generate_scene_from_description

    mem = get_session_memory()

    # Resolve culture/theme from session if not provided
    if not culture:
        culture = mem.get(session_id, "culture") or ""
    if not theme:
        theme = mem.get(session_id, "theme") or ""

    if not description:
        return ToolResult(
            tool_name="generate_room_scene",
            success=False,
            error="No room description provided. Please describe the room you want to create.",
        )

    try:
        scene = generate_scene_from_description(description, culture, theme)
        scene_dict = scene.model_dump()

        # Store the generated scene in session memory for VR access
        mem.set(session_id, "generated_scene", scene_dict)

        return ToolResult(
            tool_name="generate_room_scene",
            success=True,
            data={
                "scene": scene_dict,
                "scene_id": scene.scene_id,
                "object_count": len(scene.objects),
                "room_type": scene.room_type,
                "style": scene.style,
            },
        )
    except Exception as e:
        logger.error(f"Scene generation failed: {e}")
        return ToolResult(
            tool_name="generate_room_scene",
            success=False,
            error=f"Scene generation failed: {str(e)}",
        )
