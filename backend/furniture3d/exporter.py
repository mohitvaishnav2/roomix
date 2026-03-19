"""
Export Pipeline — converts trimesh.Scene → GLB / USDZ / OBJ files.

GLB: Primary format (binary glTF 2.0). Direct trimesh export.
USDZ: Apple's AR format. We build a minimal USDA then zip to USDZ.
      No external tools needed — pure Python via zipfile + text USDA.
OBJ: Simple fallback via trimesh.
Thumbnail: Rendered via trimesh's built-in offscreen or a minimal
           top-down projection saved as PNG.
"""

from __future__ import annotations

import io
import json
import logging
import os
import struct
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import trimesh

from .schemas import (
    DesignSpec,
    FurnitureResponse,
    GenerationArtifact,
    GenerationStatus,
    OutputFormat,
)

logger = logging.getLogger("furniture3d.exporter")

# ─── Asset Directory ─────────────────────────────────────────────────

ASSET_ROOT = Path(__file__).parent.parent / "generated_assets" / "furniture"


def _ensure_dir(request_id: str) -> Path:
    d = ASSET_ROOT / request_id
    d.mkdir(parents=True, exist_ok=True)
    return d


# ════════════════════════════════════════════════════════════════════
#  GLB Export (primary)
# ════════════════════════════════════════════════════════════════════


def export_glb(scene: trimesh.Scene, request_id: str) -> GenerationArtifact:
    """Export scene to GLB (binary glTF 2.0)."""
    out_dir = _ensure_dir(request_id)
    out_path = out_dir / "model.glb"

    glb_data = scene.export(file_type="glb")
    out_path.write_bytes(glb_data)

    logger.info("Exported GLB: %s (%d bytes)", out_path, len(glb_data))
    return GenerationArtifact(
        format=OutputFormat.GLB,
        file_path=str(out_path),
        file_size_bytes=len(glb_data),
    )


# ════════════════════════════════════════════════════════════════════
#  OBJ Export (fallback)
# ════════════════════════════════════════════════════════════════════


def export_obj(scene: trimesh.Scene, request_id: str) -> GenerationArtifact:
    """Export scene to OBJ + MTL."""
    out_dir = _ensure_dir(request_id)
    out_path = out_dir / "model.obj"

    # Merge all meshes for OBJ
    combined = trimesh.util.concatenate(list(scene.geometry.values()))
    obj_data = combined.export(file_type="obj")
    if isinstance(obj_data, str):
        obj_data = obj_data.encode("utf-8")
    out_path.write_bytes(obj_data)

    logger.info("Exported OBJ: %s (%d bytes)", out_path, len(obj_data))
    return GenerationArtifact(
        format=OutputFormat.OBJ,
        file_path=str(out_path),
        file_size_bytes=len(obj_data),
    )


# ════════════════════════════════════════════════════════════════════
#  USDZ Export (Apple AR)
# ════════════════════════════════════════════════════════════════════


def export_usdz(scene: trimesh.Scene, spec: DesignSpec, request_id: str) -> GenerationArtifact:
    """Export to USDZ via minimal USDA text template + zip packaging.
    
    USDZ is a zip archive containing a .usdc or .usda file.
    We generate a text USDA (ASCII USD) and package it.
    This produces a valid USDZ loadable by iOS RealityKit/SceneKit.
    """
    out_dir = _ensure_dir(request_id)
    out_path = out_dir / "model.usdz"

    usda_content = _build_usda(scene, spec)

    # USDZ is an uncompressed zip with the .usda as the first file
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("model.usda", usda_content)

    file_size = out_path.stat().st_size
    logger.info("Exported USDZ: %s (%d bytes)", out_path, file_size)
    return GenerationArtifact(
        format=OutputFormat.USDZ,
        file_path=str(out_path),
        file_size_bytes=file_size,
    )


def _build_usda(scene: trimesh.Scene, spec: DesignSpec) -> str:
    """Build a minimal USDA (ASCII Universal Scene Description) string."""
    lines = [
        '#usda 1.0',
        '(',
        f'    defaultPrim = "Furniture"',
        '    metersPerUnit = 1',
        '    upAxis = "Y"',
        ')',
        '',
        'def Xform "Furniture" {',
    ]

    for geom_name, mesh in scene.geometry.items():
        safe_name = geom_name.replace(" ", "_").replace("-", "_")
        # Get face colors for material
        hex_color = "#808080"
        if hasattr(mesh.visual, 'face_colors') and mesh.visual.face_colors is not None:
            fc = mesh.visual.face_colors[0]
            hex_color = f"#{fc[0]:02x}{fc[1]:02x}{fc[2]:02x}"

        r = int(hex_color[1:3], 16) / 255.0
        g = int(hex_color[3:5], 16) / 255.0
        b = int(hex_color[5:7], 16) / 255.0

        verts = mesh.vertices
        faces = mesh.faces

        # Format vertices
        vert_strs = [f"({v[0]:.6f}, {v[1]:.6f}, {v[2]:.6f})" for v in verts]
        # Format face vertex counts and indices
        face_counts = [str(len(f)) for f in faces]
        face_indices = []
        for f in faces:
            face_indices.extend(str(i) for i in f)

        # Normals
        if mesh.vertex_normals is not None and len(mesh.vertex_normals) > 0:
            norm_strs = [f"({n[0]:.4f}, {n[1]:.4f}, {n[2]:.4f})" for n in mesh.vertex_normals]
        else:
            norm_strs = [f"(0, 1, 0)"] * len(verts)

        lines.append(f'')
        lines.append(f'    def Mesh "{safe_name}" {{')
        lines.append(f'        point3f[] points = [{", ".join(vert_strs)}]')
        lines.append(f'        int[] faceVertexCounts = [{", ".join(face_counts)}]')
        lines.append(f'        int[] faceVertexIndices = [{", ".join(face_indices)}]')
        lines.append(f'        normal3f[] normals = [{", ".join(norm_strs)}]')
        lines.append(f'        uniform token subdivisionScheme = "none"')
        lines.append(f'')
        lines.append(f'        rel material:binding = </Furniture/{safe_name}/Material>')
        lines.append(f'')
        lines.append(f'        def Material "Material" {{')
        lines.append(f'            token outputs:surface.connect = </Furniture/{safe_name}/Material/Shader.outputs:surface>')
        lines.append(f'            def Shader "Shader" {{')
        lines.append(f'                uniform token info:id = "UsdPreviewSurface"')
        lines.append(f'                color3f inputs:diffuseColor = ({r:.3f}, {g:.3f}, {b:.3f})')
        lines.append(f'                float inputs:roughness = 0.5')
        lines.append(f'                float inputs:metallic = 0.0')
        lines.append(f'                token outputs:surface')
        lines.append(f'            }}')
        lines.append(f'        }}')
        lines.append(f'    }}')

    lines.append('}')
    return '\n'.join(lines)


# ════════════════════════════════════════════════════════════════════
#  Metadata Export
# ════════════════════════════════════════════════════════════════════


def save_metadata(spec: DesignSpec, response: FurnitureResponse, request_id: str) -> str:
    """Save generation metadata as JSON."""
    out_dir = _ensure_dir(request_id)
    meta_path = out_dir / "metadata.json"

    meta = {
        "request_id": request_id,
        "category": spec.category.value,
        "subcategory": spec.subcategory,
        "style": spec.style.value,
        "dimensions_cm": {
            "width": spec.dimensions.width,
            "depth": spec.dimensions.depth,
            "height": spec.dimensions.height,
        },
        "materials": [
            {
                "part": m.part_name,
                "type": m.material_type.value,
                "color": m.color_name,
                "color_hex": m.color_hex,
            }
            for m in spec.materials
        ],
        "features": {
            "leg_style": spec.leg_style,
            "leg_count": spec.leg_count,
            "arm_style": spec.arm_style,
            "back_style": spec.back_style,
            "cushion_count": spec.cushion_count,
            "has_storage": spec.has_storage,
            "drawers": spec.has_drawers,
            "shelves": spec.shelf_count,
            "doors": spec.door_count,
        },
        "artifacts": [
            {"format": a.format.value, "path": a.file_path, "size": a.file_size_bytes}
            for a in response.artifacts
        ],
        "confidence": response.confidence,
        "fallback_used": response.fallback_used,
        "generation_notes": response.generation_notes,
        "created_at": response.created_at,
    }

    meta_path.write_text(json.dumps(meta, indent=2))
    logger.info("Saved metadata: %s", meta_path)
    return str(meta_path)


def save_design_spec(spec: DesignSpec, request_id: str) -> str:
    """Save the raw design spec for debugging."""
    out_dir = _ensure_dir(request_id)
    spec_path = out_dir / "debug_spec.json"
    spec_path.write_text(spec.model_dump_json(indent=2))
    return str(spec_path)


# ════════════════════════════════════════════════════════════════════
#  Thumbnail Generation
# ════════════════════════════════════════════════════════════════════


def generate_thumbnail(scene: trimesh.Scene, request_id: str) -> str | None:
    """Generate a simple top-down orthographic thumbnail PNG.
    
    Uses a minimal projection approach that works without a GPU/display.
    """
    out_dir = _ensure_dir(request_id)
    thumb_path = out_dir / "thumbnail.png"

    try:
        from PIL import Image, ImageDraw

        # Project vertices to 2D (front view: X-right, Y-up)
        all_verts = np.vstack([m.vertices for m in scene.geometry.values()])
        if len(all_verts) == 0:
            return None

        # Front-view projection (use X, Y; ignore Z)
        xs = all_verts[:, 0]
        ys = all_verts[:, 1]

        img_size = 256
        margin = 20

        x_range = xs.max() - xs.min() or 1
        y_range = ys.max() - ys.min() or 1
        scale = min((img_size - 2 * margin) / x_range, (img_size - 2 * margin) / y_range)

        img = Image.new("RGBA", (img_size, img_size), (245, 245, 245, 255))
        draw = ImageDraw.Draw(img)

        # Draw each mesh face as a polygon
        for mesh in scene.geometry.values():
            # Get face color
            fc = (120, 120, 120, 200)
            if hasattr(mesh.visual, 'face_colors') and mesh.visual.face_colors is not None:
                c = mesh.visual.face_colors[0]
                fc = (int(c[0]), int(c[1]), int(c[2]), 200)

            for face in mesh.faces:
                pts = []
                for vi in face:
                    v = mesh.vertices[vi]
                    px = margin + (v[0] - xs.min()) * scale
                    py = img_size - margin - (v[1] - ys.min()) * scale
                    pts.append((px, py))
                if len(pts) >= 3:
                    draw.polygon(pts, fill=fc, outline=(50, 50, 50, 100))

        img.save(str(thumb_path))
        logger.info("Saved thumbnail: %s", thumb_path)
        return str(thumb_path)

    except Exception as e:
        logger.warning("Thumbnail generation failed: %s", e)
        return None


# ════════════════════════════════════════════════════════════════════
#  Master Export Function
# ════════════════════════════════════════════════════════════════════


def export_all(
    scene: trimesh.Scene,
    spec: DesignSpec,
    request_id: str,
    formats: list[OutputFormat] | None = None,
) -> tuple[list[GenerationArtifact], str | None]:
    """Export scene in all requested formats + thumbnail.
    
    Returns (artifacts, thumbnail_path).
    """
    if formats is None:
        formats = [OutputFormat.GLB, OutputFormat.USDZ]

    artifacts: list[GenerationArtifact] = []

    for fmt in formats:
        try:
            if fmt == OutputFormat.GLB:
                artifacts.append(export_glb(scene, request_id))
            elif fmt == OutputFormat.OBJ:
                artifacts.append(export_obj(scene, request_id))
            elif fmt == OutputFormat.USDZ:
                artifacts.append(export_usdz(scene, spec, request_id))
        except Exception as e:
            logger.error("Export %s failed: %s", fmt.value, e)

    thumb = generate_thumbnail(scene, request_id)

    return artifacts, thumb
