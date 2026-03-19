#!/usr/bin/env python3
"""RoomIX Agent v4.0 — comprehensive test suite."""

import sys
import traceback

# 1. Import test
print("=" * 60)
print("IMPORT TESTS")
print("=" * 60)
try:
    from agent import get_agent, RoomIXAgent
    from agent.schemas import Intent, AgentContext, ToolResult, ExtractedEntities
    from agent.intent import classify_intent
    from agent.knowledge_base import get_knowledge_base
    from agent.catalog import get_catalog
    from agent.response import format_response, _FORMATTERS
    from agent.memory import get_session_memory, get_persistent_memory
    from agent.tools import TOOL_REGISTRY
    print("All imports successful")
except Exception as e:
    print(f"Import error: {e}")
    traceback.print_exc()
    sys.exit(1)

# 2. Component counts
print()
kb = get_knowledge_base()
cat = get_catalog()
print(f"KB documents:     {kb.document_count}")
print(f"Catalog products: {cat.product_count}")
print(f"Tools registered: {len(TOOL_REGISTRY)}")
print(f"Intents:          {len(list(Intent))}")
print(f"Formatters:       {len(_FORMATTERS)}")

# 3. Intent classification tests
print()
print("=" * 60)
print("INTENT CLASSIFICATION")
print("=" * 60)
tests = [
    ("Hello", Intent.GREETING),
    ("Tell me about Japanese interior design", Intent.GENERAL_ADVICE),
    ("Why did you suggest that sofa?", Intent.EXPLAIN_RECOMMENDATION),
    ("Give me Scandinavian Minimal recommendations", Intent.GENERATE_RECOMMENDATIONS),
    ("Compare Japanese Minimal vs Arabic Royal", Intent.COMPARE_DESIGNS),
    ("What about my room lighting?", Intent.ROOM_CONTEXT_QUESTION),
    ("Simplify these recommendations", Intent.SIMPLIFY_RECOMMENDATION),
    ("I prefer neutral colors", Intent.SAVE_PREFERENCE),
    ("What do you remember about me?", Intent.RECALL_MEMORY),
    ("Find me a wooden dining table", Intent.CATALOG_SEARCH),
    ("Search for a blue sofa under budget", Intent.CATALOG_SEARCH),
]
passed = 0
for msg, expected in tests:
    result = classify_intent(msg)
    ok = result.intent == expected
    status = "PASS" if ok else "FAIL"
    if ok:
        passed += 1
    print(f"  [{status}] \"{msg}\" -> {result.intent.name} (expected {expected.name})")

print(f"\nPassed: {passed}/{len(tests)}")

# 4. KB search test
print()
print("=" * 60)
print("KB SEARCH TEST")
print("=" * 60)
results = kb.search("Japanese wood and bamboo materials", top_k=3)
for r in results:
    print(f"  [{r['score']}] {r['title']} ({r['category']})")

# 5. Catalog search test
print()
print("=" * 60)
print("CATALOG SEARCH TEST")
print("=" * 60)
products = cat.search(query="wooden dining table", category="table", top_k=3)
print(f"Found {len(products)} products:")
for p in products:
    print(f"  - {p['name']} ({p.get('category','?')}) {p.get('price_raw','')}")

# 6. Entity extraction test
print()
print("=" * 60)
print("ENTITY EXTRACTION")
print("=" * 60)
r = classify_intent("Find me a blue velvet sofa for my Japanese living room")
print(f"Intent: {r.intent.name}")
print(f"Furniture: {r.entities.furniture_items}")
print(f"Cultures: {r.entities.cultures}")
print(f"Materials: {r.entities.materials}")
print(f"Colors: {r.entities.colors}")

# 7. End-to-end agent test (greeting + catalog search)
print()
print("=" * 60)
print("E2E AGENT TEST")
print("=" * 60)

from ml.inference.recommendation_engine import get_engine
from agent.tools import set_rec_engine
set_rec_engine(get_engine())

agent = get_agent()

# Test greeting
ctx = AgentContext(message="Hello!", history=[])
result = agent.process(ctx)
print(f"Greeting response (first 100 chars): {result['response'][:100]}...")
print(f"Intent: {result.get('intent_detected')}")
print(f"Tools:  {result.get('tools_used')}")

# Test catalog search
ctx2 = AgentContext(message="Find me a wooden dining table", history=[])
result2 = agent.process(ctx2)
print()
print(f"Catalog search response (first 200 chars): {result2['response'][:200]}...")
print(f"Intent: {result2.get('intent_detected')}")
print(f"Tools:  {result2.get('tools_used')}")

# Test general advice (should use KB)
ctx3 = AgentContext(message="Tell me about color theory in interior design", history=[])
result3 = agent.process(ctx3)
print()
print(f"General advice response (first 200 chars): {result3['response'][:200]}...")
print(f"Intent: {result3.get('intent_detected')}")
print(f"Tools:  {result3.get('tools_used')}")

# Test recommendations
ctx4 = AgentContext(
    message="Give me Japanese Minimal recommendations",
    history=[],
    current_culture="Japanese",
    current_theme="Minimal",
)
result4 = agent.process(ctx4)
print()
print(f"Recommendations response (first 200 chars): {result4['response'][:200]}...")
print(f"Intent: {result4.get('intent_detected')}")
print(f"Tools:  {result4.get('tools_used')}")

print()
print("=" * 60)
print("ALL TESTS COMPLETE")
print("=" * 60)
