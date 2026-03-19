"""
RoomIX Agent — main orchestrator.

Flow per user turn:
  1. Hydrate session memory from request context
  2. Classify intent
  3. Select tools based on intent + entities
  4. Execute tools
  5. Assemble grounded response via response formatter
  6. Track conversation summary
  7. Log decisions for observability
"""

import logging
import time

from .schemas import AgentContext, Intent, ToolResult
from .intent import classify_intent
from .tools import (
    get_room_analysis_tool,
    generate_recommendations_tool,
    explain_recommendation_tool,
    compare_design_options_tool,
    save_user_preference_tool,
    load_user_memory_tool,
    general_design_advice_tool,
    search_furniture_catalog_tool,
    search_design_knowledge_tool,
    get_conversation_context_tool,
    generate_room_scene_tool,
)
from .response import format_response
from .memory import get_session_memory

logger = logging.getLogger("roomix.agent")


class RoomIXAgent:
    """Central agent orchestrator — one instance, stateless per request."""

    def __init__(self):
        self._mem = get_session_memory()
        # Pre-warm knowledge base and catalog singletons
        from .knowledge_base import get_knowledge_base
        from .catalog import get_catalog
        self._kb = get_knowledge_base()
        self._catalog = get_catalog()
        logger.info(
            "RoomIX Agent initialized — KB: %d docs, Catalog: %d products",
            self._kb.document_count, self._catalog.product_count,
        )

    # ── Public entry point ──────────────────────────────────────────

    def process(self, context: AgentContext) -> dict:
        """Process a user turn and return structured result."""
        start = time.time()
        sid = context.session_id or "anonymous"
        uid = context.user_id

        # 1  Hydrate session
        self._hydrate_session(sid, context)

        # 2  Classify intent
        ir = classify_intent(context.message, context.history)
        logger.info(
            "[%s…] intent=%s conf=%.2f entities=%s",
            sid[:8], ir.intent.value, ir.confidence,
            ir.entities.model_dump(),
        )

        # 3 + 4  Select & execute tools (with per-tool error isolation)
        tool_results = self._run_tools(ir.intent, ir.entities, sid, uid, context)
        tools_used = [r.tool_name for r in tool_results]
        logger.info("[%s…] tools=%s", sid[:8], tools_used)

        # Periodic session cleanup (cheap; only scans when > 200 sessions)
        if len(self._mem._sessions) > 200:
            self._mem.cleanup_old()

        # 5  Assemble response
        response_text = format_response(
            ir.intent,
            tool_results,
            {
                "message": context.message,
                "session_id": sid,
                "entities": ir.entities.model_dump(),
            },
        )

        # 6  Track conversation
        self._mem.increment_turns(sid)
        self._mem.add_summary_entry(sid, "user", context.message, ir.intent.value)
        self._mem.add_summary_entry(sid, "assistant", response_text[:200], ir.intent.value)
        self._mem.set(sid, "last_intent", ir.intent.value)
        self._mem.set(sid, "last_tools", tools_used)

        # Persist conversation summary to long-term memory every 5 turns
        turns = self._mem.get(sid, "conversation_turns") or 0
        if uid and turns > 0 and turns % 5 == 0:
            from .memory import get_persistent_memory
            summary_entries = self._mem.get_conversation_summary(sid)
            summary_text = " | ".join(
                f"{e['role']}: {e['content']}" for e in summary_entries[-5:]
            )
            get_persistent_memory().add_chat_summary(uid, sid, summary_text)

        # 7  Timing
        elapsed = round(time.time() - start, 3)
        logger.info("[%s…] done in %ss", sid[:8], elapsed)

        return {
            "response": response_text,
            "intent_detected": ir.intent.value,
            "tools_used": tools_used,
            "has_room_context": self._mem.get(sid, "room_analysis") is not None,
            "has_recommendations": self._mem.get(sid, "recommendations") is not None,
        }

    # ── Session hydration ───────────────────────────────────────────

    def _hydrate_session(self, sid: str, ctx: AgentContext):
        """Push any client-provided context into session memory.

        Always overwrites room_analysis / recommendations when the client sends
        fresh data (e.g. after re-uploading a room image).
        """
        if ctx.room_analysis:
            self._mem.set(sid, "room_analysis", ctx.room_analysis)
        if ctx.recommendations:
            self._mem.set(sid, "recommendations", ctx.recommendations)
        if ctx.current_culture:
            self._mem.set(sid, "culture", ctx.current_culture)
        if ctx.current_theme:
            self._mem.set(sid, "theme", ctx.current_theme)

    # ── Tool dispatch ───────────────────────────────────────────────

    def _safe_call(self, func, **kwargs) -> ToolResult:
        """Call a tool with error isolation — never lets one tool crash the pipeline."""
        try:
            return func(**kwargs)
        except Exception as e:
            name = getattr(func, "__name__", "unknown_tool")
            logger.exception("Tool %s raised: %s", name, e)
            return ToolResult(tool_name=name, success=False, error=str(e))

    def _run_tools(self, intent, entities, sid, uid, ctx) -> list[ToolResult]:
        common = {"session_id": sid, "user_id": uid}
        results: list[ToolResult] = []

        if intent == Intent.GREETING:
            results.append(self._safe_call(load_user_memory_tool, **common))

        elif intent == Intent.GENERAL_ADVICE:
            results.append(self._safe_call(general_design_advice_tool,
                **common, query=ctx.message,
                topics=entities.topics or None,
            ))
            if entities.furniture_items:
                results.append(self._safe_call(search_furniture_catalog_tool,
                    **common, query=ctx.message,
                    category=entities.furniture_items[0] if entities.furniture_items else None,
                ))

        elif intent == Intent.EXPLAIN_RECOMMENDATION:
            results.append(self._safe_call(explain_recommendation_tool,
                **common, query=ctx.message,
            ))

        elif intent == Intent.GENERATE_RECOMMENDATIONS:
            culture = entities.cultures[0] if entities.cultures else None
            theme = entities.themes[0] if entities.themes else None
            results.append(self._safe_call(generate_recommendations_tool,
                **common, culture=culture, theme=theme,
            ))

        elif intent == Intent.COMPARE_DESIGNS:
            results.append(self._safe_call(compare_design_options_tool,
                **common,
                cultures=entities.cultures or None,
                themes=entities.themes or None,
            ))

        elif intent == Intent.CATALOG_SEARCH:
            query_parts = []
            if entities.materials:
                query_parts.extend(entities.materials)
            if entities.colors:
                query_parts.extend(entities.colors)
            if entities.furniture_items:
                query_parts.extend(entities.furniture_items)
            search_query = " ".join(query_parts) if query_parts else ctx.message

            category = entities.furniture_items[0] if entities.furniture_items else None
            results.append(self._safe_call(search_furniture_catalog_tool,
                **common, query=search_query, category=category,
            ))
            if entities.topics or entities.cultures or entities.themes:
                results.append(self._safe_call(search_design_knowledge_tool,
                    **common, query=ctx.message,
                ))

        elif intent == Intent.ROOM_CONTEXT_QUESTION:
            results.append(self._safe_call(get_room_analysis_tool, **common))
            if entities.topics:
                results.append(self._safe_call(general_design_advice_tool,
                    **common, query=ctx.message,
                    topics=entities.topics,
                ))

        elif intent == Intent.GENERATE_SCENE:
            culture = entities.cultures[0] if entities.cultures else None
            theme = entities.themes[0] if entities.themes else None
            results.append(self._safe_call(generate_room_scene_tool,
                **common, description=ctx.message,
                culture=culture, theme=theme,
            ))

        elif intent == Intent.SIMPLIFY_RECOMMENDATION:
            if self._mem.get(sid, "recommendations"):
                culture = self._mem.get(sid, "culture") or "Western Modern"
                results.append(self._safe_call(generate_recommendations_tool,
                    **common, culture=culture, theme="Minimal",
                ))
            else:
                results.append(self._safe_call(explain_recommendation_tool,
                    **common, query=ctx.message,
                ))

        elif intent == Intent.SAVE_PREFERENCE:
            results.append(self._safe_call(save_user_preference_tool,
                **common,
                preferences=entities.preferences or None,
                raw_message=ctx.message,
            ))

        elif intent == Intent.RECALL_MEMORY:
            results.append(self._safe_call(load_user_memory_tool, **common))

        else:
            results.append(self._safe_call(general_design_advice_tool,
                **common, query=ctx.message,
                topics=entities.topics or None,
            ))

        return results


# ─── Singleton ───────────────────────────────────────────────────────

_agent: RoomIXAgent | None = None


def get_agent() -> RoomIXAgent:
    global _agent
    if _agent is None:
        _agent = RoomIXAgent()
    return _agent
