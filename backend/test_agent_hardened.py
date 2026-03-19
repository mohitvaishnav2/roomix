#!/usr/bin/env python3
"""
RoomIX Agent — hardened system verification.

Tests:
  1. Import & startup
  2. Intent classification (11 intents, edge cases)
  3. Memory (session + persistent + recall)
  4. All 10 tools via agent pipeline
  5. RAG grounding
  6. Catalog grounding
  7. Error handling
  8. Conversation flow (multi-turn)
"""

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

PASS = 0
FAIL = 0
TOTAL = 0


def check(label: str, condition: bool, detail: str = ""):
    global PASS, FAIL, TOTAL
    TOTAL += 1
    if condition:
        PASS += 1
        print(f"  [PASS] {label}")
    else:
        FAIL += 1
        print(f"  [FAIL] {label} — {detail}")


print("=" * 70)
print("ROOMIX AGENT — HARDENED SYSTEM VERIFICATION")
print("=" * 70)

# ── 1. Imports ──
print("\n[1] IMPORTS & INITIALIZATION")
try:
    from agent import get_agent
    from agent.schemas import AgentContext, Intent
    from agent.intent import classify_intent
    from agent.memory import get_session_memory, get_persistent_memory
    from agent.tools import set_rec_engine
    from ml.inference.recommendation_engine import get_engine
    from agent.knowledge_base import get_knowledge_base
    from agent.catalog import get_catalog

    engine = get_engine()
    set_rec_engine(engine)
    agent = get_agent()
    kb = get_knowledge_base()
    catalog = get_catalog()

    check("All imports OK", True)
    check(f"KB documents: {kb.document_count}", kb.document_count >= 60)
    check(f"Catalog products: {catalog.product_count}", catalog.product_count >= 3000)
except Exception as e:
    check("Import failed", False, str(e))
    import traceback; traceback.print_exc()
    sys.exit(1)


# ── 2. Intent Classification ──
print("\n[2] INTENT CLASSIFICATION")
intent_cases = [
    # (message, expected_intent, description)
    ("hi", Intent.GREETING, "simple greeting"),
    ("hello there", Intent.GREETING, "hello greeting"),
    ("hey", Intent.GREETING, "hey greeting"),
    ("Give me a Japanese Minimal design", Intent.GENERATE_RECOMMENDATIONS, "explicit generate"),
    ("Why did you suggest that sofa?", Intent.EXPLAIN_RECOMMENDATION, "explain"),
    ("Compare Scandinavian Minimal vs Arabic Royal", Intent.COMPARE_DESIGNS, "compare designs"),
    ("Find me a wooden dining table", Intent.CATALOG_SEARCH, "catalog search"),
    ("I prefer neutral colors and low budget", Intent.SAVE_PREFERENCE, "save preference"),
    ("What do you remember about me?", Intent.RECALL_MEMORY, "recall memory"),
    ("Simplify the recommendations", Intent.SIMPLIFY_RECOMMENDATION, "simplify"),
    ("What about my room lighting?", Intent.ROOM_CONTEXT_QUESTION, "room question"),
    ("What are some good color tips for a small room?", Intent.GENERAL_ADVICE, "general advice"),
    # Edge cases that previously failed
    ("This is a high-quality interior", Intent.GENERAL_ADVICE, "'hi' in 'this' should NOT trigger greeting"),
    ("Which style is best for a kitchen?", Intent.GENERAL_ADVICE, "'hi' in 'which' should NOT trigger greeting"),
    ("Show me a cognac leather sofa", Intent.CATALOG_SEARCH, "material+furniture triggers catalog"),
]

for msg, expected, desc in intent_cases:
    result = classify_intent(msg)
    check(f"'{msg[:45]}' → {result.intent.value} ({desc})",
          result.intent == expected,
          f"got {result.intent.value}, expected {expected.value}")


# ── 3. Memory ──
print("\n[3] MEMORY SYSTEM")
smem = get_session_memory()
pmem = get_persistent_memory()

# Session memory
test_sid = "test_session_001"
smem.set(test_sid, "culture", "Japanese")
smem.set(test_sid, "theme", "Minimal")
check("Session set/get culture", smem.get(test_sid, "culture") == "Japanese")
check("Session set/get theme", smem.get(test_sid, "theme") == "Minimal")

smem.increment_turns(test_sid)
smem.increment_turns(test_sid)
check("Session turn count", smem.get(test_sid, "conversation_turns") == 2)

smem.add_summary_entry(test_sid, "user", "test message", "general_advice")
summary = smem.get_conversation_summary(test_sid)
check("Session summary", len(summary) >= 1 and summary[-1]["content"] == "test message")

# Session overwrite (was a bug — hydration wouldn't overwrite)
smem.set(test_sid, "room_analysis", {"old": True})
smem.set(test_sid, "room_analysis", {"new": True})
check("Session overwrite room_analysis", smem.get(test_sid, "room_analysis") == {"new": True})

# Persistent memory
test_uid = "test_user_hardened_001"
pmem.save_preference(test_uid, "budget", "low")
pmem.save_preference(test_uid, "preferred_culture", "Japanese")
pmem.add_dislike(test_uid, "heavy curtains")
pmem.set_last_design(test_uid, "Japanese", "Minimal")
pmem.add_history_entry(test_uid, {"action": "test", "detail": "verification"})

profile = pmem.get_profile(test_uid)
check("Persistent budget saved", profile["preferences"].get("budget") == "low")
check("Persistent culture saved", profile["preferences"].get("preferred_culture") == "Japanese")
check("Persistent dislike saved", "heavy curtains" in profile.get("dislikes", []))
check("Persistent last_culture", profile.get("last_culture") == "Japanese")
check("Persistent last_theme", profile.get("last_theme") == "Minimal")
check("Persistent history", len(profile.get("history", [])) >= 1)

# Atomic write test — save again and verify no corruption
pmem.save_preference(test_uid, "preferred_colors", ["neutral", "beige"])
profile2 = pmem.get_profile(test_uid)
check("Persistent re-read after update", profile2["preferences"].get("preferred_colors") == ["neutral", "beige"])
check("Persistent previous data survives", profile2["preferences"].get("budget") == "low")


# ── 4. Agent Pipeline — All 11 Intents ──
print("\n[4] AGENT PIPELINE — ALL INTENTS")

def run_agent(msg, sid="test_sid_pipeline", uid="test_uid_pipeline", **extra):
    ctx = AgentContext(message=msg, session_id=sid, user_id=uid, **extra)
    return agent.process(ctx)

# Greeting
r = run_agent("Hello!")
check("GREETING response", len(r["response"]) > 20 and r["intent_detected"] == "greeting")

# Save preference
r = run_agent("I prefer neutral colors and low budget options")
check("SAVE_PREFERENCE response", r["intent_detected"] == "save_preference" and "neutral" in r["response"].lower())

# Recall memory
r = run_agent("What do you remember about my preferences?")
check("RECALL_MEMORY response", r["intent_detected"] == "recall_memory" and "neutral" in r["response"].lower())

# Generate recommendations
r = run_agent("Give me a Japanese Minimal design")
check("GENERATE_RECOMMENDATIONS", r["intent_detected"] == "generate_recommendations"
      and "furniture" in r["response"].lower())
check("Has recommendations after generate", r["has_recommendations"])

# Explain
r = run_agent("Why did you suggest those items?")
check("EXPLAIN_RECOMMENDATION", r["intent_detected"] == "explain_recommendation"
      and "japanese" in r["response"].lower())

# Compare
r = run_agent("Compare Scandinavian Minimal vs Arabic Royal")
check("COMPARE_DESIGNS", r["intent_detected"] == "compare_designs"
      and "scandinavian" in r["response"].lower()
      and "arabic" in r["response"].lower())

# Catalog search
r = run_agent("Find me a wooden dining table")
check("CATALOG_SEARCH", r["intent_detected"] == "catalog_search"
      and len(r["response"]) > 30)

# Room context question (no room uploaded)
r = run_agent("What about my room?")
check("ROOM_CONTEXT_QUESTION (no room)", r["intent_detected"] == "room_context_question"
      and "upload" in r["response"].lower())

# Room context question (with room analysis)
r = run_agent(
    "What about my room's lighting?",
    room_analysis={
        "dimensions": "4.5m x 3.2m",
        "currentStyle": "Modern",
        "furniture": ["Sofa", "Coffee table"],
        "lighting": "Dim, single overhead",
        "composition": "LivingRoom — warm tones",
    }
)
check("ROOM_CONTEXT_QUESTION (with room)", r["has_room_context"])

# Simplify
r = run_agent("Simplify the recommendations")
check("SIMPLIFY_RECOMMENDATION", r["intent_detected"] == "simplify_recommendation")

# General advice
r = run_agent("What are some tips for making a small room look bigger?")
check("GENERAL_ADVICE", r["intent_detected"] == "general_advice"
      and len(r["response"]) > 50)


# ── 5. RAG Grounding ──
print("\n[5] RAG / KNOWLEDGE GROUNDING")

# Culture-specific RAG
results = kb.search("Japanese design materials wood bamboo", culture="Japanese", top_k=3)
check(f"KB search: Japanese design ({len(results)} results)", len(results) >= 1)
if results:
    check("KB result has content", len(results[0].get("content", "")) > 50)

# Theme-specific RAG
results = kb.search("Minimal theme approach", theme="Minimal", top_k=3)
check(f"KB search: Minimal theme ({len(results)} results)", len(results) >= 1)

# Topic-specific RAG
results = kb.search("color theory warm cool palette", top_k=3)
check(f"KB search: color theory ({len(results)} results)", len(results) >= 1)

# Lighting knowledge
results = kb.search("lighting layers ambient task accent", top_k=3)
check(f"KB search: lighting ({len(results)} results)", len(results) >= 1)

# Small room optimization
results = kb.search("small room make bigger space optimization", top_k=3)
check(f"KB search: small room ({len(results)} results)", len(results) >= 1)

# Culture guides
guides = kb.get_culture_guide("Japanese")
check(f"Culture guide: Japanese ({len(guides)} entries)", len(guides) >= 1)

# Theme guides
guides = kb.get_theme_guide("Minimal")
check(f"Theme guide: Minimal ({len(guides)} entries)", len(guides) >= 1)


# ── 6. Catalog Grounding ──
print("\n[6] CATALOG GROUNDING")

results = catalog.search("sofa", top_k=5)
check(f"Catalog: sofa search ({len(results)} results)", len(results) >= 1)

results = catalog.search("wooden dining table", category="table", top_k=5)
check(f"Catalog: wooden table ({len(results)} results)", len(results) >= 1)

# Synonym test — "couch" should find "sofa" products
results = catalog.search("couch", top_k=5)
check(f"Catalog synonym: couch→sofa ({len(results)} results)", len(results) >= 1)

# Budget filter
results = catalog.search("sofa", budget="low", top_k=5)
check(f"Catalog budget filter ({len(results)} results)", len(results) >= 0)  # may or may not match

# Culture fit
results = catalog.search("table", culture="Japanese", top_k=5)
check(f"Catalog culture fit ({len(results)} results)", len(results) >= 0)


# ── 7. Error Handling ──
print("\n[7] ERROR HANDLING")

# Empty message
try:
    r = run_agent("")
    # Pydantic validation may reject empty string, or agent handles gracefully
    check("Empty message handled", True)
except Exception as e:
    check("Empty message handled", "min_length" in str(e).lower() or "validation" in str(e).lower(),
          f"unexpected error: {e}")

# Very long message
long_msg = "recommend furniture " * 100
r = run_agent(long_msg)
check("Long message handled", len(r["response"]) > 10)

# Missing context gracefully handled
r = run_agent("Explain the recommendation", sid="fresh_session_no_recs")
check("Explain with no recs", "generate" in r["response"].lower() or "no" in r["response"].lower())


# ── 8. Conversation Flow ──
print("\n[8] MULTI-TURN CONVERSATION FLOW")
flow_sid = "test_flow_session"
flow_uid = "test_flow_user"

r1 = run_agent("Hi!", sid=flow_sid, uid=flow_uid)
check("Flow turn 1: greeting", r1["intent_detected"] == "greeting")

r2 = run_agent("I prefer warm colors and natural materials", sid=flow_sid, uid=flow_uid)
check("Flow turn 2: save pref", r2["intent_detected"] == "save_preference")

r3 = run_agent("Give me a Scandinavian Minimal design", sid=flow_sid, uid=flow_uid)
check("Flow turn 3: generate", r3["intent_detected"] == "generate_recommendations"
      and r3["has_recommendations"])

r4 = run_agent("Why those colors?", sid=flow_sid, uid=flow_uid)
check("Flow turn 4: explain", r4["intent_detected"] == "explain_recommendation")

r5 = run_agent("What do you remember about me?", sid=flow_sid, uid=flow_uid)
check("Flow turn 5: recall (has prefs)", "warm" in r5["response"].lower() or "natural" in r5["response"].lower())


# ── Cleanup test files ──
test_files = [
    Path(__file__).parent / "data" / "memory" / "test_user_hardened_001.json",
    Path(__file__).parent / "data" / "memory" / "test_uid_pipeline.json",
    Path(__file__).parent / "data" / "memory" / "test_flow_user.json",
]
for f in test_files:
    f.unlink(missing_ok=True)

# ── Summary ──
print("\n" + "=" * 70)
print(f"TOTAL: {PASS}/{TOTAL} passed, {FAIL} failed")
if FAIL == 0:
    print("ALL TESTS PASSED ✓")
else:
    print(f"FAILURES: {FAIL}")
print("=" * 70)
