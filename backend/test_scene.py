"""Quick test for all three scene generation pipelines."""
from scene import generate_scene_from_analysis, generate_scene_from_multi_analysis, generate_scene_from_description

# Pipeline 1: Single image
s1 = generate_scene_from_analysis({
    "dimensions": "4m x 5m",
    "currentStyle": "Scandinavian",
    "furniture": ["Sofa", "Coffee table", "Floor lamp", "Bookshelf"],
    "lighting": "warm overhead",
    "composition": "Living Room",
}, culture="Japanese", theme="Minimal")
print(f"Single: {s1.source_type.value} / {len(s1.objects)} objects / {len(s1.walls)} walls")
for o in s1.objects:
    print(f"  {o.category}: {o.label} @ {o.zone} pos={o.position}")

# Pipeline 2: Multi-image
analyses = [
    {"dimensions": "4m x 5m", "currentStyle": "Modern", "furniture": ["Sofa"], "lighting": "bright", "composition": "Living Room"},
    {"dimensions": "4m x 5m", "currentStyle": "Modern", "furniture": ["Bookshelf"], "lighting": "dim", "composition": "side wall"},
    {"dimensions": "", "currentStyle": "Modern", "furniture": ["TV", "Cabinet"], "lighting": "warm", "composition": "back area"},
]
s2 = generate_scene_from_multi_analysis(analyses, ["front", "left", "back"])
print(f"\nMulti: {s2.source_type.value} / {len(s2.objects)} objects / {len(s2.walls)} walls / conf={s2.confidence}")
for o in s2.objects:
    print(f"  {o.category}: {o.label} @ {o.zone}")

# Pipeline 3: Chat description
s3 = generate_scene_from_description("Create a royal Arabic lounge with blue and gold accents, velvet sofa, brass table, 2 chairs and a wardrobe")
print(f"\nChat: {s3.source_type.value} / {len(s3.objects)} objects / style={s3.style}")
for o in s3.objects:
    print(f"  {o.category}: {o.label} @ {o.zone} color={o.color_hex}")

print("\n=== ALL SCENE PIPELINES OK ===")
