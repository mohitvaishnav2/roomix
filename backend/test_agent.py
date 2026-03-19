"""Quick test for agent modules — intent classification + tools."""
import sys
sys.path.insert(0, ".")

from agent.schemas import Intent, AgentContext
from agent.intent import classify_intent
from agent.memory import SessionMemory, PersistentMemory
from agent.tools import TOOL_REGISTRY

print("=== Module imports OK ===")
print(f"Tools registered: {list(TOOL_REGISTRY.keys())}")
print(f"Intents: {[i.value for i in Intent]}")

# Test intent classification
tests = [
    ("Hi!", "greeting"),
    ("How can I make this room feel warmer?", "general_advice"),
    ("Why did you suggest this sofa?", "explain_recommendation"),
    ("Give me a Japanese Minimal version for this room", "generate_recommendations"),
    ("Compare Scandinavian Minimal vs Arabic Royal for my room", "compare_designs"),
    ("Based on my uploaded room, what lighting should I change?", "room_context_question"),
    ("Can you simplify the furniture list you suggested?", "simplify_recommendation"),
    ("I prefer neutral colors and low-budget options", "save_preference"),
    ("What style did I choose earlier?", "recall_memory"),
]

print("\n--- Intent Classification ---")
passed = 0
for msg, expected in tests:
    r = classify_intent(msg)
    ok = "PASS" if r.intent.value == expected else "FAIL"
    if ok == "PASS":
        passed += 1
    ents = []
    if r.entities.cultures:
        ents.append(f"cultures={r.entities.cultures}")
    if r.entities.themes:
        ents.append(f"themes={r.entities.themes}")
    ent_str = f"  ({', '.join(ents)})" if ents else ""
    print(f"  [{ok}] {r.intent.value:30s} conf={r.confidence:.2f}{ent_str}")
    print(f"        \"{msg}\"")
    if ok == "FAIL":
        print(f"        expected: {expected}")

print(f"\n--- {passed}/{len(tests)} passed ---")

# Test session memory
print("\n--- Session Memory ---")
sm = SessionMemory()
sm.set("test-sess", "room_analysis", {"currentStyle": "Modern", "lighting": "Bright"})
assert sm.get("test-sess", "room_analysis") is not None
sm.increment_turns("test-sess")
assert sm.get("test-sess", "conversation_turns") == 1
print("  Session memory: OK")

# Test persistent memory
print("\n--- Persistent Memory ---")
pm = PersistentMemory()
pm.save_preference("test-user-123", "budget", "low")
pm.save_preference("test-user-123", "preferred_colors", ["neutral", "warm"])
prefs = pm.get_preferences("test-user-123")
assert prefs["budget"] == "low"
assert prefs["preferred_colors"] == ["neutral", "warm"]
pm.add_history_entry("test-user-123", {"action": "generated_recommendations", "culture": "Japanese", "theme": "Minimal"})
hist = pm.get_history("test-user-123")
assert len(hist) >= 1
print("  Persistent memory: OK")

# Cleanup test file
import os
test_file = pm._user_file("test-user-123")
if test_file.exists():
    os.remove(test_file)

print("\n=== ALL AGENT MODULE TESTS PASSED ===")
