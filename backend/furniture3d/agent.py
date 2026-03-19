"""
Furniture-to-3D Agent — orchestrates the full generation pipeline.

Flow:
  1. parse_request       → extract design spec from prompt + image
  2. generate_geometry   → build 3D mesh from spec
  3. export_model        → GLB + USDZ + OBJ + thumbnail
  4. save_metadata       → persist spec + artifacts

Each step is a tool the agent calls in sequence.
Errors at any step produce a clear status + fallback path.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from .schemas import (
    DesignSpec,
    FurnitureCategory,
    FurnitureRequest,
    FurnitureResponse,
    GenerationArtifact,
    GenerationStatus,
    OutputFormat,
)
from .extractor import extract_design_spec
from .geometry import generate_geometry
from .exporter import export_all, save_metadata, save_design_spec

logger = logging.getLogger("furniture3d.agent")

# Singleton
_agent: Furniture3DAgent | None = None


def get_furniture_agent() -> Furniture3DAgent:
    global _agent
    if _agent is None:
        _agent = Furniture3DAgent()
    return _agent


class Furniture3DAgent:
    """Orchestrates the Furniture-to-3D pipeline.
    
    Technical honesty:
      - Generates procedural/parametric geometry, NOT AI-generated meshes
      - Produces structurally correct, material-aware, AR-compatible models
      - Supports 10 furniture categories with modular part assembly
      - Exports GLB (primary), USDZ (Apple AR), OBJ (fallback)
      - No fake "AI generated" claims — this is parametric synthesis
    """

    def __init__(self):
        logger.info("Furniture3DAgent initialized")

    def generate(self, request: FurnitureRequest) -> FurnitureResponse:
        """Run the full generation pipeline synchronously."""
        start = time.time()
        request_id = request.request_id

        logger.info(
            "Starting generation: id=%s prompt=%r type=%s",
            request_id, request.prompt[:80], request.furniture_type,
        )

        # ── Step 1: Extract design spec ──
        try:
            spec = extract_design_spec(request)
        except Exception as e:
            logger.error("Spec extraction failed: %s", e)
            return self._error_response(
                request_id, f"Failed to parse furniture request: {e}", start,
            )

        # Save debug spec
        try:
            save_design_spec(spec, request_id)
        except Exception:
            pass

        # ── Step 2: Generate geometry ──
        try:
            scene = generate_geometry(spec)
        except Exception as e:
            logger.error("Geometry generation failed: %s", e)
            return self._error_response(
                request_id, f"3D geometry generation failed: {e}", start,
                spec=spec,
            )

        # ── Step 3: Export ──
        formats = [OutputFormat.GLB, OutputFormat.USDZ]
        if request.desired_output_format == OutputFormat.OBJ:
            formats.append(OutputFormat.OBJ)

        try:
            artifacts, thumb_path = export_all(scene, spec, request_id, formats)
        except Exception as e:
            logger.error("Export failed: %s", e)
            # Try OBJ as last resort
            try:
                from .exporter import export_obj
                obj_art = export_obj(scene, request_id)
                artifacts = [obj_art]
                thumb_path = None
            except Exception:
                return self._error_response(
                    request_id, f"All export formats failed: {e}", start,
                    spec=spec,
                )

        # ── Step 4: Build response ──
        elapsed_ms = int((time.time() - start) * 1000)
        fallback = spec.category == FurnitureCategory.UNKNOWN

        notes_parts = [
            f"Procedural {spec.category.value} generated",
            f"with {spec.style.value} style",
        ]
        if spec.materials:
            mat_desc = ", ".join(f"{m.color_name} {m.material_type.value}" for m in spec.materials)
            notes_parts.append(f"materials: {mat_desc}")
        if spec.reference_image_used:
            notes_parts.append("reference image analyzed for style cues")
        if fallback:
            notes_parts.append("FALLBACK: category unrecognized, used generic box")

        response = FurnitureResponse(
            request_id=request_id,
            status=GenerationStatus.COMPLETED,
            normalized_spec=spec,
            artifacts=artifacts,
            thumbnail_path=thumb_path,
            generation_notes=" | ".join(notes_parts),
            confidence=spec.confidence,
            fallback_used=fallback,
            processing_time_ms=elapsed_ms,
        )

        # Save metadata
        try:
            save_metadata(spec, response, request_id)
        except Exception as e:
            logger.warning("Metadata save failed: %s", e)

        logger.info(
            "Generation complete: id=%s category=%s artifacts=%d time=%dms",
            request_id, spec.category.value, len(artifacts), elapsed_ms,
        )
        return response

    def _error_response(
        self,
        request_id: str,
        error: str,
        start: float,
        spec: DesignSpec | None = None,
    ) -> FurnitureResponse:
        return FurnitureResponse(
            request_id=request_id,
            status=GenerationStatus.FAILED,
            normalized_spec=spec,
            generation_notes=f"ERROR: {error}",
            confidence=0.0,
            fallback_used=True,
            processing_time_ms=int((time.time() - start) * 1000),
        )

    def get_status(self, request_id: str) -> dict[str, Any]:
        """Check if generated assets exist for a request."""
        from pathlib import Path
        asset_dir = Path(__file__).parent.parent / "generated_assets" / "furniture" / request_id

        if not asset_dir.exists():
            return {"request_id": request_id, "status": "not_found"}

        files = list(asset_dir.iterdir())
        return {
            "request_id": request_id,
            "status": "completed" if any(f.suffix in (".glb", ".usdz") for f in files) else "partial",
            "files": [f.name for f in files],
        }
