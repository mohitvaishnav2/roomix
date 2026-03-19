#!/usr/bin/env python3
"""
Furniture-to-3D Agent — comprehensive test suite.

Tests:
  1. Schema validation
  2. Design spec extraction (5 sample prompts)
  3. Geometry generation (all 10 categories)
  4. GLB + USDZ export
  5. Thumbnail generation
  6. Full pipeline E2E (5 use cases)
  7. Error handling
"""

import json
import os
import sys
import time
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 70)
print("FURNITURE-TO-3D AGENT — TEST SUITE")
print("=" * 70)

# ── 1. Imports ──
print("\n[1] IMPORTS")
try:
    from furniture3d.schemas import (
        FurnitureRequest, FurnitureResponse, DesignSpec,
        FurnitureCategory, MaterialType, StyleType, Dimensions,
        OutputFormat, GenerationStatus,
        DEFAULT_DIMENSIONS, MATERIAL_PRESETS,
    )
    from furniture3d.extractor import extract_design_spec
    from furniture3d.geometry import generate_geometry
    from furniture3d.exporter import export_all, export_glb, export_usdz, save_metadata
    from furniture3d.agent import Furniture3DAgent, get_furniture_agent
    print("  All imports OK")
except Exception as e:
    print(f"  IMPORT FAILED: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)

# ── 2. Schema Validation ──
print("\n[2] SCHEMA VALIDATION")
print(f"  Categories:   {len(FurnitureCategory)} ({', '.join(c.value for c in FurnitureCategory)})")
print(f"  Materials:    {len(MaterialType)}")
print(f"  Styles:       {len(StyleType)}")
print(f"  Presets:      {len(MATERIAL_PRESETS)}")
print(f"  Defaults:     {len(DEFAULT_DIMENSIONS)} categories with default dimensions")

# ── 3. Design Spec Extraction ──
print("\n[3] DESIGN SPEC EXTRACTION")
test_prompts = [
    ("Create a cognac leather sofa",
     FurnitureCategory.SOFA, MaterialType.LEATHER, StyleType.MODERN),
    ("Make a walnut wood coffee table, minimal style, 120x60 cm",
     FurnitureCategory.COFFEE_TABLE, MaterialType.WOOD, StyleType.MINIMAL),
    ("Create a Japanese-style low bed in light oak",
     FurnitureCategory.BED, MaterialType.WOOD, StyleType.JAPANESE),
    ("Make a royal classic chair with velvet and gold legs",
     FurnitureCategory.CHAIR, MaterialType.VELVET, StyleType.ROYAL),
    ("Black Italian grain wardrobe with 3 doors",
     FurnitureCategory.WARDROBE, MaterialType.LEATHER, StyleType.MODERN),
]
spec_pass = 0
for prompt, exp_cat, exp_mat, exp_style in test_prompts:
    req = FurnitureRequest(prompt=prompt)
    spec = extract_design_spec(req)
    cat_ok = spec.category == exp_cat
    mat_ok = any(m.material_type == exp_mat for m in spec.materials)
    sty_ok = spec.style == exp_style
    all_ok = cat_ok and mat_ok and sty_ok
    status = "PASS" if all_ok else "FAIL"
    if all_ok:
        spec_pass += 1
    detail = f"cat={spec.category.value}{'✓' if cat_ok else '✗'} mat={spec.materials[0].material_type.value if spec.materials else '?'}{'✓' if mat_ok else '✗'} sty={spec.style.value}{'✓' if sty_ok else '✗'}"
    print(f"  [{status}] \"{prompt[:50]}\" → {detail}")
print(f"  Passed: {spec_pass}/{len(test_prompts)}")

# ── 4. Geometry Generation (all categories) ──
print("\n[4] GEOMETRY GENERATION — ALL CATEGORIES")
geo_pass = 0
for cat in FurnitureCategory:
    dims = DEFAULT_DIMENSIONS.get(cat, DEFAULT_DIMENSIONS[FurnitureCategory.UNKNOWN])
    spec = DesignSpec(
        category=cat,
        style=StyleType.MODERN,
        dimensions=dims,
        materials=[],
        leg_style="straight" if cat not in (FurnitureCategory.WARDROBE, FurnitureCategory.SHELF) else "none",
        leg_count=4 if cat not in (FurnitureCategory.WARDROBE, FurnitureCategory.SHELF, FurnitureCategory.LAMP) else 0,
    )
    try:
        scene = generate_geometry(spec)
        n_parts = len(scene.geometry)
        n_verts = sum(len(m.vertices) for m in scene.geometry.values())
        n_faces = sum(len(m.faces) for m in scene.geometry.values())
        print(f"  [PASS] {cat.value:15s} → {n_parts:2d} parts, {n_verts:5d} verts, {n_faces:5d} faces")
        geo_pass += 1
    except Exception as e:
        print(f"  [FAIL] {cat.value:15s} → {e}")
print(f"  Passed: {geo_pass}/{len(FurnitureCategory)}")

# ── 5. Export Tests ──
print("\n[5] EXPORT TESTS")
test_req = FurnitureRequest(prompt="Test sofa for export")
test_spec = extract_design_spec(test_req)
test_scene = generate_geometry(test_spec)
test_rid = "test_export_001"

# GLB
try:
    glb_art = export_glb(test_scene, test_rid)
    glb_exists = Path(glb_art.file_path).exists()
    glb_size = glb_art.file_size_bytes
    print(f"  [{'PASS' if glb_exists else 'FAIL'}] GLB export: {glb_size:,} bytes")
except Exception as e:
    print(f"  [FAIL] GLB export: {e}")

# USDZ
try:
    usdz_art = export_usdz(test_scene, test_spec, test_rid)
    usdz_exists = Path(usdz_art.file_path).exists()
    usdz_size = usdz_art.file_size_bytes
    print(f"  [{'PASS' if usdz_exists else 'FAIL'}] USDZ export: {usdz_size:,} bytes")
except Exception as e:
    print(f"  [FAIL] USDZ export: {e}")

# Thumbnail
try:
    from furniture3d.exporter import generate_thumbnail
    thumb = generate_thumbnail(test_scene, test_rid)
    thumb_exists = thumb and Path(thumb).exists()
    print(f"  [{'PASS' if thumb_exists else 'FAIL'}] Thumbnail: {thumb}")
except Exception as e:
    print(f"  [FAIL] Thumbnail: {e}")

# ── 6. Full E2E Pipeline ──
print("\n[6] FULL E2E PIPELINE — 5 USE CASES")
agent = get_furniture_agent()
e2e_cases = [
    "Create a cognac leather sofa",
    "Make a black Italian grain wardrobe from this poster",
    "Generate a walnut wood coffee table, minimal style, 120x60 cm",
    "Create a Japanese-style low bed in light oak",
    "Make a royal classic chair with velvet and gold legs",
]
e2e_pass = 0
for prompt in e2e_cases:
    req = FurnitureRequest(prompt=prompt)
    t0 = time.time()
    resp = agent.generate(req)
    elapsed = int((time.time() - t0) * 1000)
    ok = resp.status == GenerationStatus.COMPLETED and len(resp.artifacts) > 0
    if ok:
        e2e_pass += 1
    cat = resp.normalized_spec.category.value if resp.normalized_spec else "?"
    n_art = len(resp.artifacts)
    fmts = ", ".join(a.format.value for a in resp.artifacts)
    total_bytes = sum(a.file_size_bytes for a in resp.artifacts)
    print(f"  [{'PASS' if ok else 'FAIL'}] \"{prompt[:50]}\"")
    print(f"         → {cat} | {n_art} artifacts ({fmts}) | {total_bytes:,} bytes | {elapsed}ms | conf={resp.confidence:.0%}")

print(f"  Passed: {e2e_pass}/{len(e2e_cases)}")

# ── 7. Error Handling ──
print("\n[7] ERROR HANDLING")
empty_req = FurnitureRequest(prompt="")
empty_resp = agent.generate(empty_req)
print(f"  Empty prompt: status={empty_resp.status.value}, fallback={empty_resp.fallback_used}")

# ── 8. Asset Directory Check ──
print("\n[8] GENERATED ASSETS")
asset_dir = Path(__file__).parent / "generated_assets" / "furniture"
if asset_dir.exists():
    dirs = sorted(d.name for d in asset_dir.iterdir() if d.is_dir())
    print(f"  {len(dirs)} request directories:")
    for d in dirs[:10]:
        files = list((asset_dir / d).iterdir())
        print(f"    {d}/  → {', '.join(f.name for f in files)}")
else:
    print("  No assets directory yet")

# ── Summary ──
print("\n" + "=" * 70)
total = spec_pass + geo_pass + e2e_pass
total_max = len(test_prompts) + len(FurnitureCategory) + len(e2e_cases)
print(f"TOTAL: {total}/{total_max} tests passed")
print("=" * 70)
