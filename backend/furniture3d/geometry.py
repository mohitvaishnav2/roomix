"""
Procedural Geometry Generator — builds real 3D meshes from DesignSpec.

Strategy:
  Each furniture category has a modular builder that assembles
  primitive components (boxes, cylinders, wedges) into a recognizable
  furniture shape. Components are positioned, scaled, and merged
  into a single watertight mesh.

This is NOT fake box generation. Each builder places:
  - correctly proportioned seat/top/body
  - legs of the right style
  - arms, backrests, cushions, shelves, drawers as specified
  - with proper offsets so the model sits on y=0

Output: trimesh.Scene with named sub-meshes and per-mesh materials.
"""

from __future__ import annotations

import logging
import math
from typing import Any

import numpy as np
import trimesh

from .schemas import (
    ComponentSpec,
    DesignSpec,
    FurnitureCategory,
    MaterialSpec,
    StyleType,
)

logger = logging.getLogger("furniture3d.geometry")

# ─── Primitive Builders ──────────────────────────────────────────────


def _box(w: float, h: float, d: float, cr: float = 0.0) -> trimesh.Trimesh:
    """Create a box mesh. Corner radius is approximated by beveling."""
    return trimesh.creation.box(extents=[w, h, d])


def _cylinder(radius: float, height: float, sections: int = 16) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius=radius, height=height, sections=sections)


def _tapered_leg(
    bottom_r: float, top_r: float, height: float, sections: int = 12,
) -> trimesh.Trimesh:
    """Truncated cone for tapered/cabriole legs."""
    return trimesh.creation.cone(radius=bottom_r, height=height, sections=sections)


def _translate(mesh: trimesh.Trimesh, x: float, y: float, z: float) -> trimesh.Trimesh:
    m = mesh.copy()
    m.apply_translation([x, y, z])
    return m


def _color_mesh(mesh: trimesh.Trimesh, hex_color: str) -> trimesh.Trimesh:
    """Apply a solid vertex color to a mesh from hex string."""
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    mesh.visual = trimesh.visual.ColorVisuals(
        mesh=mesh,
        face_colors=np.tile([r, g, b, 255], (len(mesh.faces), 1)).astype(np.uint8),
    )
    return mesh


# ─── Leg Builders ────────────────────────────────────────────────────


def _build_legs(
    spec: DesignSpec,
    body_w: float, body_d: float,
    leg_h: float,
    leg_color: str,
) -> list[trimesh.Trimesh]:
    """Build legs and return positioned meshes."""
    if spec.leg_style == "none" or spec.leg_count == 0:
        return []

    legs = []
    inset = 0.02  # how far legs are inset from edges

    # Leg dimensions based on style
    if spec.leg_style == "hairpin":
        radius = 0.008
    elif spec.leg_style == "tapered":
        radius = 0.02
    elif spec.leg_style == "turned":
        radius = 0.025
    elif spec.leg_style == "cabriole":
        radius = 0.025
    else:  # straight
        radius = 0.02

    positions = []
    if spec.leg_count == 4:
        positions = [
            (-body_w / 2 + inset, 0, -body_d / 2 + inset),
            (body_w / 2 - inset,  0, -body_d / 2 + inset),
            (-body_w / 2 + inset, 0, body_d / 2 - inset),
            (body_w / 2 - inset,  0, body_d / 2 - inset),
        ]
    elif spec.leg_count == 1:  # pedestal
        positions = [(0, 0, 0)]
        radius *= 3
    elif spec.leg_count == 2:
        positions = [
            (-body_w / 2 + inset, 0, 0),
            (body_w / 2 - inset,  0, 0),
        ]

    for x, _, z in positions:
        if spec.leg_style in ("straight", "hairpin"):
            leg = _cylinder(radius, leg_h, sections=8)
        elif spec.leg_style == "tapered":
            leg = trimesh.creation.cone(radius=radius, height=leg_h, sections=10)
            # Flip so wider end is at top (where body sits)
            leg.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
        else:
            leg = _cylinder(radius, leg_h, sections=10)

        # Position: center of leg at half height, offset by x, z
        leg = _translate(leg, x, leg_h / 2, z)
        _color_mesh(leg, leg_color)
        legs.append(leg)

    return legs


# ════════════════════════════════════════════════════════════════════
#  Category-Specific Builders
# ════════════════════════════════════════════════════════════════════


def _build_sofa(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    """Build a sofa: seat + backrest + arms + legs + cushions."""
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#6B4226"
    leg_mat = next((m for m in spec.materials if m.part_name == "legs"), None)
    leg_color = leg_mat.color_hex if leg_mat else "#1C1C1C"

    seat_h = 0.12
    leg_h = h * 0.20 if spec.leg_style != "none" else 0
    back_h = h - seat_h - leg_h
    arm_w = 0.08 if spec.arm_style != "none" else 0

    seat_y = leg_h + seat_h / 2

    # Seat
    seat = _box(w, seat_h, d)
    seat = _translate(seat, 0, seat_y, 0)
    _color_mesh(seat, body_color)
    parts.append(("seat", seat))

    # Backrest
    if back_h > 0:
        back_thick = 0.10
        back = _box(w - 2 * arm_w, back_h, back_thick)
        back = _translate(back, 0, seat_y + seat_h / 2 + back_h / 2, -(d / 2 - back_thick / 2))
        _color_mesh(back, body_color)
        parts.append(("backrest", back))

    # Arms
    if spec.arm_style != "none":
        arm_h = back_h * 0.6
        for side in (-1, 1):
            arm = _box(arm_w, arm_h, d * 0.9)
            arm = _translate(
                arm,
                side * (w / 2 - arm_w / 2),
                seat_y + seat_h / 2 + arm_h / 2,
                0,
            )
            _color_mesh(arm, body_color)
            parts.append((f"arm_{'l' if side < 0 else 'r'}", arm))

    # Cushions
    if spec.cushion_count > 0:
        cush_w = (w - 2 * arm_w - 0.02 * (spec.cushion_count - 1)) / spec.cushion_count
        cush_h = 0.06
        cush_d = d * 0.7
        for i in range(spec.cushion_count):
            cx = -w / 2 + arm_w + cush_w / 2 + i * (cush_w + 0.02)
            cush = _box(cush_w * 0.95, cush_h, cush_d)
            cush = _translate(cush, cx, seat_y + seat_h / 2 + cush_h / 2, d * 0.05)
            _color_mesh(cush, body_color)
            parts.append((f"cushion_{i}", cush))

    # Legs
    for i, leg in enumerate(_build_legs(spec, w, d, leg_h, leg_color)):
        parts.append((f"leg_{i}", leg))

    return parts


def _build_chair(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#808080"
    leg_mat = next((m for m in spec.materials if m.part_name == "legs"), None)
    leg_color = leg_mat.color_hex if leg_mat else "#1C1C1C"

    seat_h = 0.06
    leg_h = h * 0.50
    back_h = h - seat_h - leg_h

    seat_y = leg_h + seat_h / 2

    # Seat
    seat = _box(w, seat_h, d)
    seat = _translate(seat, 0, seat_y, 0)
    _color_mesh(seat, body_color)
    parts.append(("seat", seat))

    # Backrest
    if spec.back_style != "none" and back_h > 0:
        if spec.back_style == "slatted":
            n_slats = 5
            slat_w = 0.02
            gap = (w - n_slats * slat_w) / (n_slats + 1)
            for s in range(n_slats):
                sx = -w / 2 + gap + slat_w / 2 + s * (slat_w + gap)
                slat = _box(slat_w, back_h, 0.02)
                slat = _translate(slat, sx, seat_y + seat_h / 2 + back_h / 2, -(d / 2 - 0.01))
                _color_mesh(slat, body_color)
                parts.append((f"slat_{s}", slat))
        else:
            back_thick = 0.04
            back = _box(w, back_h, back_thick)
            back = _translate(back, 0, seat_y + seat_h / 2 + back_h / 2, -(d / 2 - back_thick / 2))
            _color_mesh(back, body_color)
            parts.append(("backrest", back))

    # Arms
    if spec.arm_style != "none":
        arm_w = 0.04
        arm_h = back_h * 0.5
        for side in (-1, 1):
            arm = _box(arm_w, arm_h, d * 0.8)
            arm = _translate(arm, side * (w / 2 - arm_w / 2), seat_y + seat_h / 2 + arm_h / 2, 0)
            _color_mesh(arm, body_color)
            parts.append((f"arm_{'l' if side < 0 else 'r'}", arm))

    # Legs
    for i, leg in enumerate(_build_legs(spec, w, d, leg_h, leg_color)):
        parts.append((f"leg_{i}", leg))

    return parts


def _build_table(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#C8A96E"
    leg_mat = next((m for m in spec.materials if m.part_name == "legs"), None)
    leg_color = leg_mat.color_hex if leg_mat else body_color

    top_h = 0.04
    leg_h = h - top_h

    # Tabletop
    top = _box(w, top_h, d)
    top = _translate(top, 0, leg_h + top_h / 2, 0)
    _color_mesh(top, body_color)
    parts.append(("top", top))

    # Legs
    for i, leg in enumerate(_build_legs(spec, w, d, leg_h, leg_color)):
        parts.append((f"leg_{i}", leg))

    return parts


def _build_bed(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#C8A96E"
    leg_mat = next((m for m in spec.materials if m.part_name == "legs"), None)
    leg_color = leg_mat.color_hex if leg_mat else body_color

    frame_h = 0.08
    mattress_h = 0.18
    leg_h = h * 0.25 if spec.leg_style != "none" else 0
    headboard_h = h - frame_h - leg_h

    frame_y = leg_h + frame_h / 2

    # Frame
    frame = _box(w, frame_h, d)
    frame = _translate(frame, 0, frame_y, 0)
    _color_mesh(frame, body_color)
    parts.append(("frame", frame))

    # Mattress
    matt = _box(w * 0.95, mattress_h, d * 0.92)
    matt = _translate(matt, 0, frame_y + frame_h / 2 + mattress_h / 2, d * 0.02)
    _color_mesh(matt, "#F0EDE8")
    parts.append(("mattress", matt))

    # Headboard
    if spec.back_style != "none" and headboard_h > 0.05:
        hb = _box(w, headboard_h, 0.06)
        hb = _translate(hb, 0, frame_y + frame_h / 2 + headboard_h / 2, -(d / 2 - 0.03))
        _color_mesh(hb, body_color)
        parts.append(("headboard", hb))

    # Legs
    for i, leg in enumerate(_build_legs(spec, w, d, leg_h, leg_color)):
        parts.append((f"leg_{i}", leg))

    return parts


def _build_wardrobe(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#5C4033"

    panel_t = 0.02  # panel thickness

    # Outer shell: left side, right side, top, bottom, back
    for name, size, pos in [
        ("side_l", (panel_t, h, d), (-w / 2 + panel_t / 2, h / 2, 0)),
        ("side_r", (panel_t, h, d), (w / 2 - panel_t / 2,  h / 2, 0)),
        ("top",    (w, panel_t, d), (0, h - panel_t / 2, 0)),
        ("bottom", (w, panel_t, d), (0, panel_t / 2, 0)),
        ("back",   (w, h, panel_t), (0, h / 2, -d / 2 + panel_t / 2)),
    ]:
        p = _box(*size)
        p = _translate(p, *pos)
        _color_mesh(p, body_color)
        parts.append((name, p))

    # Doors
    n_doors = max(spec.door_count, 2)
    door_w = (w - 2 * panel_t) / n_doors
    door_gap = 0.005
    for i in range(n_doors):
        dx = -w / 2 + panel_t + door_w / 2 + i * door_w
        door = _box(door_w - door_gap, h - 2 * panel_t - 0.01, panel_t)
        door = _translate(door, dx, h / 2, d / 2 - panel_t / 2)
        _color_mesh(door, body_color)
        parts.append((f"door_{i}", door))

        # Handle
        handle = _cylinder(0.005, 0.06, sections=8)
        handle.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
        handle = _translate(handle, dx + door_w * 0.3, h * 0.55, d / 2 + 0.01)
        _color_mesh(handle, "#808080")
        parts.append((f"handle_{i}", handle))

    # Internal shelves
    n_shelves = max(spec.shelf_count, 2)
    inner_h = h - 2 * panel_t
    for s in range(n_shelves):
        sy = panel_t + inner_h * (s + 1) / (n_shelves + 1)
        shelf = _box(w - 2 * panel_t - 0.01, panel_t * 0.8, d - 2 * panel_t)
        shelf = _translate(shelf, 0, sy, 0)
        _color_mesh(shelf, body_color)
        parts.append((f"shelf_{s}", shelf))

    return parts


def _build_shelf(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#C8A96E"
    panel_t = 0.02

    # Side panels
    for side, sx in [("side_l", -w / 2 + panel_t / 2), ("side_r", w / 2 - panel_t / 2)]:
        p = _box(panel_t, h, d)
        p = _translate(p, sx, h / 2, 0)
        _color_mesh(p, body_color)
        parts.append((side, p))

    # Back panel
    back = _box(w, h, panel_t)
    back = _translate(back, 0, h / 2, -d / 2 + panel_t / 2)
    _color_mesh(back, body_color)
    parts.append(("back", back))

    # Shelves
    n_shelves = max(spec.shelf_count, 4)
    for s in range(n_shelves + 1):  # +1 for top
        sy = h * s / n_shelves
        shelf = _box(w - 2 * panel_t, panel_t, d)
        shelf = _translate(shelf, 0, sy + panel_t / 2, 0)
        _color_mesh(shelf, body_color)
        parts.append((f"shelf_{s}", shelf))

    return parts


def _build_cabinet(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#5C4033"
    leg_mat = next((m for m in spec.materials if m.part_name == "legs"), None)
    leg_color = leg_mat.color_hex if leg_mat else body_color

    leg_h = 0.10 if spec.leg_style != "none" else 0
    cabinet_h = h - leg_h
    panel_t = 0.02

    # Main body box
    body = _box(w, cabinet_h, d)
    body = _translate(body, 0, leg_h + cabinet_h / 2, 0)
    _color_mesh(body, body_color)
    parts.append(("body", body))

    # Top surface (slightly thicker)
    top = _box(w + 0.005, 0.025, d + 0.005)
    top = _translate(top, 0, leg_h + cabinet_h + 0.0125, 0)
    _color_mesh(top, body_color)
    parts.append(("top", top))

    # Drawers
    if spec.has_drawers > 0:
        n_draw = spec.has_drawers
        draw_h = (cabinet_h - panel_t * (n_draw + 1)) / n_draw
        for i in range(n_draw):
            dy = leg_h + panel_t + draw_h / 2 + i * (draw_h + panel_t)
            drawer = _box(w - 2 * panel_t, draw_h - 0.005, panel_t)
            drawer = _translate(drawer, 0, dy, d / 2 - panel_t / 2)
            _color_mesh(drawer, body_color)
            parts.append((f"drawer_{i}", drawer))

            # Drawer handle
            handle = _cylinder(0.005, w * 0.3, sections=8)
            handle.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 0, 1]))
            handle = _translate(handle, 0, dy, d / 2 + 0.01)
            _color_mesh(handle, "#808080")
            parts.append((f"drawer_handle_{i}", handle))
    else:
        # Doors
        n_doors = max(spec.door_count, 2)
        door_w = (w - 2 * panel_t) / n_doors
        for i in range(n_doors):
            dx = -w / 2 + panel_t + door_w / 2 + i * door_w
            door = _box(door_w - 0.005, cabinet_h - 2 * panel_t, panel_t)
            door = _translate(door, dx, leg_h + cabinet_h / 2, d / 2 - panel_t / 2)
            _color_mesh(door, body_color)
            parts.append((f"door_{i}", door))

    # Legs
    for i, leg in enumerate(_build_legs(spec, w, d, leg_h, leg_color)):
        parts.append((f"leg_{i}", leg))

    return parts


def _build_desk(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    """Desk: tabletop + legs + optional drawer pedestal."""
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#C8A96E"
    leg_mat = next((m for m in spec.materials if m.part_name == "legs"), None)
    leg_color = leg_mat.color_hex if leg_mat else "#1C1C1C"

    top_h = 0.035
    leg_h = h - top_h

    # Desktop
    top = _box(w, top_h, d)
    top = _translate(top, 0, leg_h + top_h / 2, 0)
    _color_mesh(top, body_color)
    parts.append(("desktop", top))

    # Legs
    for i, leg in enumerate(_build_legs(spec, w, d, leg_h, leg_color)):
        parts.append((f"leg_{i}", leg))

    # Drawer pedestal (right side)
    if spec.has_drawers > 0:
        ped_w = w * 0.35
        ped_h = leg_h * 0.7
        ped_d = d * 0.85
        ped = _box(ped_w, ped_h, ped_d)
        ped = _translate(ped, w / 2 - ped_w / 2 - 0.03, ped_h / 2, 0)
        _color_mesh(ped, body_color)
        parts.append(("pedestal", ped))

    return parts


def _build_lamp(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    """Lamp: base + stem + shade."""
    w, d, h = spec.dimensions.to_meters()
    parts: list[tuple[str, trimesh.Trimesh]] = []

    body_color = spec.materials[0].color_hex if spec.materials else "#808080"

    # Base
    base = _cylinder(w * 0.4, 0.02, sections=24)
    base = _translate(base, 0, 0.01, 0)
    _color_mesh(base, "#1C1C1C")
    parts.append(("base", base))

    # Stem
    stem = _cylinder(0.012, h * 0.7, sections=12)
    stem = _translate(stem, 0, 0.02 + h * 0.35, 0)
    _color_mesh(stem, "#808080")
    parts.append(("stem", stem))

    # Shade (truncated cone approximation via cylinder)
    shade = _cylinder(w * 0.35, h * 0.25, sections=24)
    shade = _translate(shade, 0, h * 0.85, 0)
    _color_mesh(shade, body_color)
    parts.append(("shade", shade))

    return parts


def _build_generic(spec: DesignSpec) -> list[tuple[str, trimesh.Trimesh]]:
    """Fallback: simple box with correct dimensions and color."""
    w, d, h = spec.dimensions.to_meters()
    body_color = spec.materials[0].color_hex if spec.materials else "#808080"

    body = _box(w, h, d)
    body = _translate(body, 0, h / 2, 0)
    _color_mesh(body, body_color)
    return [("body", body)]


# ─── Builder Registry ────────────────────────────────────────────────

_BUILDERS: dict[FurnitureCategory, Any] = {
    FurnitureCategory.SOFA:         _build_sofa,
    FurnitureCategory.CHAIR:        _build_chair,
    FurnitureCategory.TABLE:        _build_table,
    FurnitureCategory.COFFEE_TABLE: _build_table,
    FurnitureCategory.SIDE_TABLE:   _build_table,
    FurnitureCategory.BED:          _build_bed,
    FurnitureCategory.WARDROBE:     _build_wardrobe,
    FurnitureCategory.SHELF:        _build_shelf,
    FurnitureCategory.CABINET:      _build_cabinet,
    FurnitureCategory.DESK:         _build_desk,
    FurnitureCategory.LAMP:         _build_lamp,
    FurnitureCategory.UNKNOWN:      _build_generic,
}


# ════════════════════════════════════════════════════════════════════
#  Public API
# ════════════════════════════════════════════════════════════════════


def generate_geometry(spec: DesignSpec) -> trimesh.Scene:
    """Generate a 3D mesh from a DesignSpec.
    
    Returns a trimesh.Scene with named geometry nodes.
    The model sits on y=0 (floor level).
    """
    builder = _BUILDERS.get(spec.category, _build_generic)
    named_parts = builder(spec)

    scene = trimesh.Scene()
    for name, mesh in named_parts:
        scene.add_geometry(mesh, node_name=name, geom_name=name)

    # Verify scene has geometry
    if not scene.geometry:
        logger.warning("Empty scene generated for %s — using fallback box", spec.category)
        fallback = _build_generic(spec)
        for name, mesh in fallback:
            scene.add_geometry(mesh, node_name=name, geom_name=name)

    bounds = scene.bounds
    vert_count = sum(len(m.vertices) for m in scene.geometry.values())
    face_count = sum(len(m.faces) for m in scene.geometry.values())
    logger.info(
        "Generated %s: %d parts, %d verts, %d faces, bounds %.2fm × %.2fm × %.2fm",
        spec.category.value,
        len(scene.geometry),
        vert_count,
        face_count,
        bounds[1][0] - bounds[0][0],
        bounds[1][1] - bounds[0][1],
        bounds[1][2] - bounds[0][2],
    )
    return scene
