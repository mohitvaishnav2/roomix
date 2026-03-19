"""
RoomIX Backend — FastAPI server with self-hosted ML models + agent layer.

Endpoints:
  POST /api/analyze-room            — Analyze a room image (MobileNetV3 classifiers)
  POST /api/recommendations         — Get design recommendations (retrieval + rules)
  POST /api/chat                    — RoomIX agent (intent routing, tool use, memory)
  POST /api/generate-room-scene     — Single-image → unified RoomScene
  POST /api/generate-room-scene-multi — Multi-image → unified RoomScene
  POST /api/generate-room-scene-chat  — Chat description → unified RoomScene
  GET  /api/room-scene/{id}         — Retrieve saved scene by ID
  POST /api/furniture/generate-3d   — Furniture-to-3D generation pipeline
  GET  /api/furniture/model/{id}    — Download generated 3D model
  GET  /api/furniture/status/{id}   — Check generation status
  GET  /health                    — Health check

NO external AI APIs. All inference runs locally.
"""

import base64
import io
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from PIL import Image

from ml.inference.room_analyzer import get_analyzer
from ml.inference.recommendation_engine import get_engine as get_rec_engine
from agent import get_agent
from agent.tools import set_rec_engine
from agent.schemas import AgentContext
from agent.memory import get_session_memory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)-28s %(levelname)-5s %(message)s",
    datefmt="%H:%M:%S",
)

# Singletons initialised at startup
analyzer = None
rec_engine = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global analyzer, rec_engine
    print("🚀 Loading ML models …")
    analyzer = get_analyzer()
    rec_engine = get_rec_engine()
    # Wire recommendation engine into the agent tool layer
    set_rec_engine(rec_engine)
    # Initialise the agent singleton
    _agent = get_agent()
    print("✅ All models ready — RoomIX agent online")
    yield
    analyzer = None
    rec_engine = None


app = FastAPI(title="RoomIX API", version="5.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Pydantic Models ───────────────────────────────────────────────

class RoomAnalysis(BaseModel):
    dimensions: str
    currentStyle: str
    furniture: list[str]
    lighting: str
    composition: str


class AnalyzeRoomRequest(BaseModel):
    image_base64: str


class AnalyzeRoomResponse(BaseModel):
    analysis: RoomAnalysis


class RecommendationsRequest(BaseModel):
    analysis: RoomAnalysis
    culture: str
    theme: str


class FurnitureRecommendation(BaseModel):
    name: str
    description: str
    reason: str


class ColorRecommendation(BaseModel):
    name: str
    hex: str
    usage: str


class LightingSuggestion(BaseModel):
    name: str
    description: str


class LayoutTip(BaseModel):
    title: str
    description: str


class AIRecommendations(BaseModel):
    furniture: list[FurnitureRecommendation]
    colors: list[ColorRecommendation]
    lighting: list[LightingSuggestion]
    layout: list[LayoutTip]


class RecommendationsResponse(BaseModel):
    recommendations: AIRecommendations


class ChatMessageDTO(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    """Backward-compatible chat request. New optional fields enable richer agent context."""
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatMessageDTO] = Field(default_factory=list, max_length=50)
    # ── New optional context fields (ignored by old iOS clients) ──
    session_id: str | None = None
    user_id: str | None = None
    room_analysis: dict[str, Any] | None = None
    recommendations: dict[str, Any] | None = None
    current_culture: str | None = None
    current_theme: str | None = None


class ChatResponse(BaseModel):
    """Backward-compatible chat response. New optional fields carry agent metadata."""
    response: str
    # ── New optional metadata (ignored by old iOS clients) ──
    intent_detected: str | None = None
    tools_used: list[str] | None = None
    has_room_context: bool = False
    has_recommendations: bool = False
    generated_scene: dict[str, Any] | None = None


# ─── Endpoints ─────────────────────────────────────────────────────

@app.post("/api/analyze-room", response_model=AnalyzeRoomResponse)
async def analyze_room(req: AnalyzeRoomRequest):
    # Decode image
    try:
        img_bytes = base64.b64decode(req.image_base64)
        image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 image data.")

    # Run analysis in thread pool to avoid blocking the event loop
    result = await asyncio.to_thread(analyzer.analyze, image)

    analysis = RoomAnalysis(
        dimensions=result["dimensions"],
        currentStyle=result["style"],
        furniture=result["furniture"],
        lighting=result["lighting"],
        composition=f'{result["room_type"]} — dominant colours: {", ".join(result["dominant_colors"][:3])}',
    )
    return AnalyzeRoomResponse(analysis=analysis)


@app.post("/api/recommendations", response_model=RecommendationsResponse)
async def get_recommendations(req: RecommendationsRequest):
    room_info = {
        "dimensions": req.analysis.dimensions,
        "style": req.analysis.currentStyle,
        "furniture": req.analysis.furniture,
        "lighting": req.analysis.lighting,
        "room_type": req.analysis.composition.split("—")[0].strip() if "—" in req.analysis.composition else "Living Room",
    }

    result = await asyncio.to_thread(
        rec_engine.generate, room_info, req.culture, req.theme
    )

    furniture = [
        FurnitureRecommendation(name=f["name"], description=f["description"], reason=f["reason"])
        for f in result.get("furniture", [])
    ]
    colors = [
        ColorRecommendation(name=c["name"], hex=c["hex"], usage=c["usage"])
        for c in result.get("colors", [])
    ]
    lighting = [
        LightingSuggestion(name=l["name"], description=l["description"])
        for l in result.get("lighting", [])
    ]
    layout = [
        LayoutTip(title=t["title"], description=t["description"])
        for t in result.get("layout", [])
    ]

    recs = AIRecommendations(
        furniture=furniture, colors=colors, lighting=lighting, layout=layout
    )
    return RecommendationsResponse(recommendations=recs)


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """RoomIX agent endpoint — intent routing, tool use, grounded responses."""
    history = [{"role": m.role, "content": m.content} for m in req.history]

    context = AgentContext(
        message=req.message,
        history=history,
        session_id=req.session_id,
        user_id=req.user_id,
        room_analysis=req.room_analysis,
        recommendations=req.recommendations,
        current_culture=req.current_culture,
        current_theme=req.current_theme,
    )

    agent = get_agent()
    result = await asyncio.to_thread(agent.process, context)

    # Check if a scene was generated (stored in session memory by the tool)
    generated_scene = None
    if result.get("intent_detected") == "generate_scene":
        sid = req.session_id or "anonymous"
        generated_scene = get_session_memory().get(sid, "generated_scene")
        if generated_scene:
            # Also store in the scene store for later retrieval
            scene_id = generated_scene.get("scene_id", "")
            if scene_id:
                _scene_store[scene_id] = generated_scene

    return ChatResponse(
        response=result["response"],
        intent_detected=result.get("intent_detected"),
        tools_used=result.get("tools_used"),
        has_room_context=result.get("has_room_context", False),
        has_recommendations=result.get("has_recommendations", False),
        generated_scene=generated_scene,
    )


class SessionContextRequest(BaseModel):
    session_id: str
    room_analysis: dict[str, Any] | None = None
    recommendations: dict[str, Any] | None = None
    culture: str | None = None
    theme: str | None = None


@app.post("/api/session/context")
async def push_session_context(req: SessionContextRequest):
    """Push context into agent session memory (called after analyze/recommend)."""
    mem = get_session_memory()
    if req.room_analysis:
        mem.set(req.session_id, "room_analysis", req.room_analysis)
    if req.recommendations:
        mem.set(req.session_id, "recommendations", req.recommendations)
    if req.culture:
        mem.set(req.session_id, "culture", req.culture)
    if req.theme:
        mem.set(req.session_id, "theme", req.theme)
    return {"status": "ok", "session_id": req.session_id}


# ─── Scene Generation Endpoints ────────────────────────────────────

from scene import (
    generate_scene_from_analysis,
    generate_scene_from_multi_analysis,
    generate_scene_from_description,
    RoomScene,
)

# In-memory scene store (production would use a DB)
_scene_store: dict[str, dict] = {}


class GenerateSceneRequest(BaseModel):
    """Single-image scene generation: reuses existing room analysis."""
    analysis: RoomAnalysis
    culture: str = ""
    theme: str = ""
    recommendations: dict[str, Any] | None = None


class GenerateSceneMultiRequest(BaseModel):
    """Multi-image scene generation: list of per-wall analyses."""
    analyses: list[RoomAnalysis]
    wall_labels: list[str] = Field(default_factory=lambda: ["front", "left", "right", "back"])
    culture: str = ""
    theme: str = ""


class GenerateSceneChatRequest(BaseModel):
    """Chat description to scene generation."""
    description: str = Field(..., min_length=3, max_length=2000)
    culture: str = ""
    theme: str = ""


@app.post("/api/generate-room-scene")
async def generate_room_scene(req: GenerateSceneRequest):
    """Generate a unified RoomScene from a single room image analysis."""
    analysis_dict = {
        "dimensions": req.analysis.dimensions,
        "currentStyle": req.analysis.currentStyle,
        "furniture": req.analysis.furniture,
        "lighting": req.analysis.lighting,
        "composition": req.analysis.composition,
    }
    scene = await asyncio.to_thread(
        generate_scene_from_analysis,
        analysis_dict, req.culture, req.theme, req.recommendations,
    )
    _scene_store[scene.scene_id] = scene.model_dump()
    return scene.model_dump()


@app.post("/api/generate-room-scene-multi")
async def generate_room_scene_multi(req: GenerateSceneMultiRequest):
    """Generate a unified RoomScene from multiple wall-by-wall analyses."""
    analyses = [
        {
            "dimensions": a.dimensions,
            "currentStyle": a.currentStyle,
            "furniture": a.furniture,
            "lighting": a.lighting,
            "composition": a.composition,
        }
        for a in req.analyses
    ]
    scene = await asyncio.to_thread(
        generate_scene_from_multi_analysis,
        analyses, req.wall_labels, req.culture, req.theme,
    )
    _scene_store[scene.scene_id] = scene.model_dump()
    return scene.model_dump()


@app.post("/api/generate-room-scene-chat")
async def generate_room_scene_chat(req: GenerateSceneChatRequest):
    """Generate a unified RoomScene from a natural-language description."""
    scene = await asyncio.to_thread(
        generate_scene_from_description,
        req.description, req.culture, req.theme,
    )
    _scene_store[scene.scene_id] = scene.model_dump()
    return scene.model_dump()


@app.get("/api/room-scene/{scene_id}")
async def get_room_scene(scene_id: str):
    """Retrieve a previously generated scene by ID."""
    if not scene_id.isalnum():
        raise HTTPException(status_code=400, detail="Invalid scene ID")
    scene = _scene_store.get(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    return scene


# ─── Furniture-to-3D Endpoints ─────────────────────────────────────

class Furniture3DRequest(BaseModel):
    """Request payload for 3D furniture generation."""
    furniture_name: str = ""
    furniture_type: str = ""
    prompt: str
    style: str = ""
    material: str = ""
    color: str = ""
    dimensions: dict[str, float] | None = None  # {width, depth, height} in cm
    reference_image_base64: str | None = None
    room_context: dict[str, Any] | None = None
    desired_output_format: str = "glb"
    user_id: str | None = None


@app.post("/api/furniture/generate-3d")
async def generate_furniture_3d(req: Furniture3DRequest):
    """Generate a 3D furniture model from a text prompt + optional reference image.
    
    Returns the generation result including model paths and metadata.
    The actual 3D generation uses procedural/parametric synthesis —
    NOT AI-generated meshes. Models are structurally correct,
    material-aware, and exported as GLB + USDZ for AR/VR use.
    """
    from furniture3d import FurnitureRequest, get_furniture_agent
    from furniture3d.schemas import Dimensions, OutputFormat

    dims = None
    if req.dimensions:
        dims = Dimensions(
            width=req.dimensions.get("width", 60),
            depth=req.dimensions.get("depth", 60),
            height=req.dimensions.get("height", 60),
        )

    fmt_map = {"glb": OutputFormat.GLB, "usdz": OutputFormat.USDZ, "obj": OutputFormat.OBJ}
    output_fmt = fmt_map.get(req.desired_output_format.lower(), OutputFormat.GLB)

    furniture_req = FurnitureRequest(
        user_id=req.user_id,
        furniture_name=req.furniture_name,
        furniture_type=req.furniture_type,
        prompt=req.prompt,
        style=req.style,
        material=req.material,
        color=req.color,
        dimensions=dims,
        reference_image_base64=req.reference_image_base64,
        room_context=req.room_context,
        desired_output_format=output_fmt,
    )

    agent = get_furniture_agent()
    result = await asyncio.to_thread(agent.generate, furniture_req)

    return {
        "request_id": result.request_id,
        "status": result.status.value,
        "confidence": result.confidence,
        "fallback_used": result.fallback_used,
        "generation_notes": result.generation_notes,
        "processing_time_ms": result.processing_time_ms,
        "artifacts": [
            {"format": a.format.value, "file_path": a.file_path, "size_bytes": a.file_size_bytes}
            for a in result.artifacts
        ],
        "thumbnail_path": result.thumbnail_path,
        "normalized_spec": {
            "category": result.normalized_spec.category.value,
            "subcategory": result.normalized_spec.subcategory,
            "style": result.normalized_spec.style.value,
            "dimensions_cm": {
                "width": result.normalized_spec.dimensions.width,
                "depth": result.normalized_spec.dimensions.depth,
                "height": result.normalized_spec.dimensions.height,
            },
            "materials": [
                {"part": m.part_name, "type": m.material_type.value, "color": m.color_name, "color_hex": m.color_hex}
                for m in result.normalized_spec.materials
            ],
            "leg_style": result.normalized_spec.leg_style,
            "arm_style": result.normalized_spec.arm_style,
            "back_style": result.normalized_spec.back_style,
            "cushion_count": result.normalized_spec.cushion_count,
        } if result.normalized_spec else None,
        "download_urls": {
            a.format.value: f"/api/furniture/model/{result.request_id}?format={a.format.value}"
            for a in result.artifacts
        },
    }


@app.get("/api/furniture/model/{request_id}")
async def get_furniture_model(request_id: str, format: str = "glb"):
    """Download a generated 3D model file."""
    from pathlib import Path

    # Validate request_id to prevent path traversal
    if not request_id.isalnum():
        raise HTTPException(status_code=400, detail="Invalid request ID")

    asset_dir = Path(__file__).parent / "generated_assets" / "furniture" / request_id
    if not asset_dir.exists():
        raise HTTPException(status_code=404, detail="Model not found")

    ext_map = {"glb": "model.glb", "usdz": "model.usdz", "obj": "model.obj"}
    filename = ext_map.get(format.lower())
    if not filename:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {format}")

    file_path = asset_dir / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"Format {format} not available for this model")

    media_map = {
        "glb": "model/gltf-binary",
        "usdz": "model/vnd.usdz+zip",
        "obj": "text/plain",
    }
    return FileResponse(
        path=str(file_path),
        media_type=media_map.get(format.lower(), "application/octet-stream"),
        filename=filename,
    )


@app.get("/api/furniture/thumbnail/{request_id}")
async def get_furniture_thumbnail(request_id: str):
    """Download thumbnail for a generated model."""
    from pathlib import Path

    if not request_id.isalnum():
        raise HTTPException(status_code=400, detail="Invalid request ID")

    thumb_path = Path(__file__).parent / "generated_assets" / "furniture" / request_id / "thumbnail.png"
    if not thumb_path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail not found")

    return FileResponse(path=str(thumb_path), media_type="image/png")


@app.get("/api/furniture/status/{request_id}")
async def get_furniture_status(request_id: str):
    """Check generation status for a request."""
    if not request_id.isalnum():
        raise HTTPException(status_code=400, detail="Invalid request ID")

    from furniture3d import get_furniture_agent
    agent = get_furniture_agent()
    return agent.get_status(request_id)


@app.get("/health")
async def health():
    from agent.knowledge_base import get_knowledge_base
    from agent.catalog import get_catalog
    from pathlib import Path

    kb = get_knowledge_base()
    catalog = get_catalog()

    # Count generated furniture assets
    asset_dir = Path(__file__).parent / "generated_assets" / "furniture"
    n_models = len(list(asset_dir.iterdir())) if asset_dir.exists() else 0

    return {
        "status": "ok",
        "version": "5.0.0",
        "analyzer_loaded": analyzer is not None,
        "recommendation_engine_loaded": rec_engine is not None,
        "agent_loaded": get_agent() is not None,
        "knowledge_base_documents": kb.document_count,
        "catalog_products": catalog.product_count,
        "furniture_3d_agent": True,
        "generated_models": n_models,
    }
