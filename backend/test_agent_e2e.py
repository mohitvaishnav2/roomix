"""End-to-end smoke test for the RoomIX agent backend."""
import json
import requests

BASE = "http://localhost:8000"
SESSION = "test-session-e2e-001"


def post_chat(message, history=None, **kwargs):
    payload = {"message": message, "history": history or [], "session_id": SESSION, **kwargs}
    r = requests.post(f"{BASE}/api/chat", json=payload, timeout=10)
    r.raise_for_status()
    data = r.json()
    print(f"\n{'='*60}")
    print(f"USER: {message}")
    print(f"INTENT: {data.get('intent_detected')}")
    print(f"TOOLS: {data.get('tools_used')}")
    print(f"ROOM CTX: {data.get('has_room_context')}")
    print(f"HAS RECS: {data.get('has_recommendations')}")
    print(f"RESPONSE:\n{data['response'][:500]}")
    return data


# 1. Health
print("--- Health Check ---")
r = requests.get(f"{BASE}/health")
print(f"  {r.json()}")

# 2. Greeting
post_chat("Hi!")

# 3. General advice
post_chat("How can I make this room feel warmer?")

# 4. Save preference
post_chat("I prefer neutral colors and low-budget options")

# 5. Recall preferences
post_chat("What do you remember about my preferences?")

# 6. Generate recommendations (with culture + theme)
post_chat("Give me a Japanese Minimal design for my room")

# 7. Explain recommendation
post_chat("Why did you suggest those furniture items?")

# 8. Compare designs
post_chat("Compare Scandinavian Minimal vs Arabic Royal")

# 9. Room context question (no room uploaded)
post_chat("What does my room analysis say?")

# 10. Simplify
post_chat("Can you simplify the furniture list?")

# 11. Push room context via session, then ask room question
print(f"\n{'='*60}")
print("--- Pushing room context via /api/session/context ---")
ctx_payload = {
    "session_id": SESSION,
    "room_analysis": {
        "dimensions": "4.5m × 3.8m",
        "currentStyle": "Modern casual",
        "furniture": ["Sofa", "Coffee table", "Floor lamp"],
        "lighting": "Moderately lit; balanced natural and ambient light",
        "composition": "LivingRoom — dominant colours: #BFA88A, #8C7B6A, #FFFFFF",
    },
    "culture": "Japanese",
    "theme": "Minimal",
}
r = requests.post(f"{BASE}/api/session/context", json=ctx_payload, timeout=5)
print(f"  Status: {r.status_code} — {r.json()}")

# 12. Room context question (now with room loaded)
post_chat("Based on my room, what lighting should I change?")

# 13. Generate new recommendations with room context
post_chat("Give me a Scandinavian Classic version instead")

# 14. Explain with room context
post_chat("Why those colors?")

print(f"\n{'='*60}")
print("=== ALL E2E TESTS COMPLETED ===")
