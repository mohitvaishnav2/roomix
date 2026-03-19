#!/usr/bin/env python3
"""Quick smoke test for all RoomIX API endpoints."""
import base64, json, io, sys
import requests
from PIL import Image

BASE = "http://localhost:8000"

# Create a small test image
img = Image.new("RGB", (224, 224), color=(180, 160, 140))
buf = io.BytesIO()
img.save(buf, format="JPEG")
b64 = base64.b64encode(buf.getvalue()).decode()

# 1. Health
print("--- /health ---")
r = requests.get(f"{BASE}/health")
print(f"  Status: {r.status_code}")
print(f"  Body: {r.json()}")

# 2. Analyze room
print("\n--- /api/analyze-room ---")
r = requests.post(f"{BASE}/api/analyze-room", json={"image_base64": b64})
print(f"  Status: {r.status_code}")
analysis = r.json()["analysis"]
print(f"  Room type: {analysis['composition']}")
print(f"  Style: {analysis['currentStyle']}")
print(f"  Furniture: {analysis['furniture']}")

# 3. Recommendations
print("\n--- /api/recommendations ---")
r2 = requests.post(f"{BASE}/api/recommendations", json={
    "analysis": analysis,
    "culture": "Japanese",
    "theme": "Minimal"
})
print(f"  Status: {r2.status_code}")
recs = r2.json()["recommendations"]
print(f"  Furniture: {len(recs['furniture'])} items")
print(f"  Colors: {len(recs['colors'])} items")
print(f"  Lighting: {len(recs['lighting'])} items")
print(f"  Layout: {len(recs['layout'])} tips")
if recs["furniture"]:
    print(f"  First: {recs['furniture'][0]['name']}")

# 4. Chat
print("\n--- /api/chat ---")
r3 = requests.post(f"{BASE}/api/chat", json={
    "message": "What colors work for a minimalist bedroom?",
    "history": []
})
print(f"  Status: {r3.status_code}")
print(f"  Response: {r3.json()['response'][:200]}")

print("\n=== ALL ENDPOINTS OK ===")
