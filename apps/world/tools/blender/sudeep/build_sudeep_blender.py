#!/usr/bin/env python3
"""Blender bpy + standalone VRM 1.0 compiler for Sudeep's protagonist avatar (SDT-AVT-001).

Builds `apps/world/public/avatars/sudeep.vrm` — a valid glTF 2.0 + `VRMC_vrm` 1.0
binary avatar following Pipeline B+E (docs/plans/02-AVATAR-AND-AI-ROBOT-CREW.md,
docs/research/RES-005-avatar-likeness.md, apps/world/tools/art-direction/art-bible.json):

  - Stylized GTA-realism human protagonist (1.78m tall, athletic build, matte
    slate tech bomber jacket with cyan telemetry trim & dorsal LightWings dock,
    dark tailored joggers, minimalist sneakers, sculpted human head with hair,
    brows, eyes, eyelids, lips, and slim cyan smart-visor rim accent; R15).
  - Complete 22-bone VRM 1.0 `humanoid.humanBones` skeleton (`hips` at y=0.92m)
    with valid `skin`, `inverseBindMatrices`, `JOINTS_0`, `WEIGHTS_0` ready for
    `@pixiv/three-vrm` and `apps/world/public/avatars/motion.json`.
  - All 18 VRM 1.0 preset expressions (`happy`, `angry`, `sad`, `relaxed`,
    `surprised`, `aa`, `ih`, `ou`, `ee`, `oh`, `blink`, `blinkLeft`,
    `blinkRight`, `lookUp`, `lookDown`, `lookLeft`, `lookRight`, `neutral`)
    registered in `VRMC_vrm.expressions.preset` with real facial morph targets.
  - Strict budgets: <= 2 materials (LOD0), <= 18,000 triangles, <= 2.5 MB,
    zero local or private paths in metadata.

Runs standalone with Python 3 stdlib only (no Blender installation required),
and also exposes a full Blender `bpy` build entrypoint (`--use-bpy` /
`build_with_bpy`) for interactive sculpting and MPFB2 fitting inside Blender.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

# Ensure sibling imports work whether executed as script or pytest module
_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from fit_photos import LikenessParams, default_likeness_params, fit_from_photos  # noqa: E402

# ---------------------------------------------------------------------------
# Constants: glTF 2.0, VRM 1.0, and Repository Budgets
# ---------------------------------------------------------------------------

GLB_MAGIC = 0x46546C67  # b"glTF"
GLB_VERSION = 2
CHUNK_JSON = 0x4E4F534A  # b"JSON"
CHUNK_BIN = 0x004E4942   # b"BIN\0"

TARGET_ARRAY_BUFFER = 34962
TARGET_ELEMENT_ARRAY_BUFFER = 34963

COMP_UNSIGNED_BYTE = 5121
COMP_UNSIGNED_SHORT = 5123
COMP_UNSIGNED_INT = 5125
COMP_FLOAT = 5126

FILTER_LINEAR = 9729
FILTER_LINEAR_MIPMAP_LINEAR = 9987
WRAP_CLAMP_TO_EDGE = 33071

TASK_ID = "SDT-AVT-001"
GENERATOR_TAG = "Sudeep-DigitalTwin build_sudeep_blender.py (SDT-AVT-001)"
SOURCE_REL_PATH = "apps/world/tools/blender/sudeep/build_sudeep_blender.py"

WORLD_DIR = _THIS_DIR.parents[2]
DEFAULT_OUT_VRM = WORLD_DIR / "public" / "avatars" / "sudeep.vrm"
DEFAULT_LICENCES_PATH = _THIS_DIR / "licences.json"

ATLAS_W = 256
ATLAS_H = 128
ATLAS_COLS = 4
ATLAS_ROWS = 2
ATLAS_MARGIN_U = 2.0 / ATLAS_W
ATLAS_MARGIN_V = 2.0 / ATLAS_H

Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]
RGBA = tuple[int, int, int, int]

# Complete 22-bone VRM 1.0 humanoid skeleton specification:
# (vrm_bone_name, parent_bone_name_or_None, world_xyz_in_meters)
# Canonical VRM 1.0 T-pose: +Y up, +Z forward, +X character's left.
HUMANOID_BONES_22: tuple[tuple[str, str | None, Vec3], ...] = (
    ("hips", None, (0.000, 0.920, 0.000)),
    ("spine", "hips", (0.000, 1.040, 0.000)),
    ("chest", "spine", (0.000, 1.210, 0.000)),
    ("upperChest", "chest", (0.000, 1.380, 0.000)),
    ("neck", "upperChest", (0.000, 1.490, 0.000)),
    ("head", "neck", (0.000, 1.565, 0.005)),
    ("leftShoulder", "upperChest", (0.075, 1.445, 0.000)),
    ("leftUpperArm", "leftShoulder", (0.195, 1.440, 0.000)),
    ("leftLowerArm", "leftUpperArm", (0.475, 1.440, 0.000)),
    ("leftHand", "leftLowerArm", (0.735, 1.440, 0.000)),
    ("rightShoulder", "upperChest", (-0.075, 1.445, 0.000)),
    ("rightUpperArm", "rightShoulder", (-0.195, 1.440, 0.000)),
    ("rightLowerArm", "rightUpperArm", (-0.475, 1.440, 0.000)),
    ("rightHand", "rightLowerArm", (-0.735, 1.440, 0.000)),
    ("leftUpperLeg", "hips", (0.095, 0.895, 0.000)),
    ("leftLowerLeg", "leftUpperLeg", (0.095, 0.495, 0.005)),
    ("leftFoot", "leftLowerLeg", (0.095, 0.095, -0.010)),
    ("leftToes", "leftFoot", (0.095, 0.025, 0.125)),
    ("rightUpperLeg", "hips", (-0.095, 0.895, 0.000)),
    ("rightLowerLeg", "rightUpperLeg", (-0.095, 0.495, 0.005)),
    ("rightFoot", "rightLowerLeg", (-0.095, 0.095, -0.010)),
    ("rightToes", "rightFoot", (-0.095, 0.025, 0.125)),
)

BONE_INDEX: dict[str, int] = {
    name: idx for idx, (name, _parent, _pos) in enumerate(HUMANOID_BONES_22)
}

# All 18 VRM 1.0 preset expressions in canonical order
VRM_PRESET_EXPRESSIONS_18: tuple[str, ...] = (
    "happy",
    "angry",
    "sad",
    "relaxed",
    "surprised",
    "aa",
    "ih",
    "ou",
    "ee",
    "oh",
    "blink",
    "blinkLeft",
    "blinkRight",
    "lookUp",
    "lookDown",
    "lookLeft",
    "lookRight",
    "neutral",
)

# Body atlas tiles (4x2 grid)
BODY_TILE_JACKET = (0, 0)
BODY_TILE_INNER = (1, 0)
BODY_TILE_CYAN = (2, 0)
BODY_TILE_JOGGERS = (3, 0)
BODY_TILE_SNEAKER_UPPER = (0, 1)
BODY_TILE_SNEAKER_SOLE = (1, 1)
BODY_TILE_SKIN = (2, 1)
BODY_TILE_HARDWARE = (3, 1)

# Head atlas tiles (4x2 grid)
HEAD_TILE_SKIN = (0, 0)
HEAD_TILE_HAIR = (1, 0)
HEAD_TILE_BROW = (2, 0)
HEAD_TILE_SCLERA = (3, 0)
HEAD_TILE_IRIS = (0, 1)
HEAD_TILE_LIPS = (1, 1)
HEAD_TILE_VISOR = (2, 1)
HEAD_TILE_MOUTH_INSIDE = (3, 1)


# ---------------------------------------------------------------------------
# Vector, color, and PNG encoding helpers (stdlib only)
# ---------------------------------------------------------------------------


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _clamp_u8(v: float) -> int:
    return max(0, min(255, int(round(v))))


def _v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(v: Vec3) -> Vec3:
    mag = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if mag < 1e-12:
        return (0.0, 1.0, 0.0)
    return (v[0] / mag, v[1] / mag, v[2] / mag)


def _tile_uv(tile: tuple[int, int], u: float, v: float) -> Vec2:
    col, row = tile
    u0 = col / ATLAS_COLS + ATLAS_MARGIN_U
    u1 = (col + 1) / ATLAS_COLS - ATLAS_MARGIN_U
    v0 = row / ATLAS_ROWS + ATLAS_MARGIN_V
    v1 = (row + 1) / ATLAS_ROWS - ATLAS_MARGIN_V
    uc = min(1.0, max(0.0, u))
    vc = min(1.0, max(0.0, v))
    return (u0 + (u1 - u0) * uc, v0 + (v1 - v0) * vc)


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(data, crc) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def encode_rgba_png(width: int, height: int, pixels: Sequence[RGBA]) -> bytes:
    """Encode an 8-bit RGBA PNG deterministically using stdlib zlib + struct."""
    assert len(pixels) == width * height
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        base = y * width
        for x in range(width):
            r, g, b, a = pixels[base + x]
            rows.extend((r, g, b, a))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def _build_atlas_png(
    tile_colors: dict[tuple[int, int], tuple[int, int, int]],
    shading_mode: str = "albedo",
) -> bytes:
    """Bake a crisp 4x2 tile 256x128 RGBA PNG atlas with subtle PBR micro-variation."""
    tw = ATLAS_W // ATLAS_COLS
    th = ATLAS_H // ATLAS_ROWS
    pixels: list[RGBA] = [(0, 0, 0, 255)] * (ATLAS_W * ATLAS_H)

    for (col, row), rgb in tile_colors.items():
        r0, g0, b0 = rgb
        x_start = col * tw
        y_start = row * th
        for ly in range(th):
            fy = ly / max(1, th - 1)
            for lx in range(tw):
                fx = lx / max(1, tw - 1)
                if shading_mode == "emissive":
                    # Clean uniform glow with soft center highlight
                    if r0 == 0 and g0 == 0 and b0 == 0:
                        rgba = (0, 0, 0, 255)
                    else:
                        boost = 0.88 + 0.12 * math.sin(fx * math.pi) * math.sin(fy * math.pi)
                        rgba = (_clamp_u8(r0 * boost), _clamp_u8(g0 * boost), _clamp_u8(b0 * boost), 255)
                else:
                    # Subtle directional weave/contour tone for GTA-style crisp readability
                    wave = 0.96 + 0.04 * math.sin(fx * math.pi * 4.0) * math.cos(fy * math.pi * 4.0)
                    grad = 0.95 + 0.07 * (1.0 - fy)
                    factor = wave * grad
                    rgba = (
                        _clamp_u8(r0 * factor),
                        _clamp_u8(g0 * factor),
                        _clamp_u8(b0 * factor),
                        255,
                    )
                pixels[(y_start + ly) * ATLAS_W + (x_start + lx)] = rgba

    return encode_rgba_png(ATLAS_W, ATLAS_H, pixels)


# ---------------------------------------------------------------------------
# Mesh accumulator with smooth bone skinning & semantic facial feature tags
# ---------------------------------------------------------------------------


@dataclass
class SkinnedMeshBuilder:
    """Accumulates triangles, normals, UVs, bone skinning, and semantic tags."""

    positions: list[Vec3] = field(default_factory=list)
    normals: list[Vec3] = field(default_factory=list)
    uvs: list[Vec2] = field(default_factory=list)
    joints: list[tuple[int, int, int, int]] = field(default_factory=list)
    weights: list[tuple[float, float, float, float]] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    indices: list[int] = field(default_factory=list)

    def _normalize_skin(
        self, skin: Sequence[tuple[int, float]]
    ) -> tuple[tuple[int, int, int, int], tuple[float, float, float, float]]:
        filtered = [(int(j), float(w)) for j, w in skin if w > 1e-6]
        if not filtered:
            return ((0, 0, 0, 0), (1.0, 0.0, 0.0, 0.0))
        filtered.sort(key=lambda item: item[1], reverse=True)
        filtered = filtered[:4]
        total = sum(w for _, w in filtered)
        j_list = [0, 0, 0, 0]
        w_list = [0.0, 0.0, 0.0, 0.0]
        for idx, (j, w) in enumerate(filtered):
            j_list[idx] = j
            w_list[idx] = w / total
        # Guarantee exact sum to 1.0 in float32
        w_list[0] = max(0.0, 1.0 - (w_list[1] + w_list[2] + w_list[3]))
        return (
            (j_list[0], j_list[1], j_list[2], j_list[3]),
            (w_list[0], w_list[1], w_list[2], w_list[3]),
        )

    def add_vertex(
        self,
        pos: Vec3,
        normal: Vec3,
        uv: Vec2,
        skin: Sequence[tuple[int, float]],
        tag: str = "body",
    ) -> int:
        idx = len(self.positions)
        self.positions.append(pos)
        self.normals.append(_v_norm(normal))
        self.uvs.append(uv)
        j4, w4 = self._normalize_skin(skin)
        self.joints.append(j4)
        self.weights.append(w4)
        self.tags.append(tag)
        return idx

    def add_tri(self, a: int, b: int, c: int) -> None:
        self.indices.extend((a, b, c))

    def add_quad(self, a: int, b: int, c: int, d: int) -> None:
        self.indices.extend((a, b, c, a, c, d))

    def add_loft(
        self,
        rings: Sequence[tuple[Vec3, float, float, Sequence[tuple[int, float]]]],
        tile: tuple[int, int],
        segments: int = 16,
        cap_bottom: bool = True,
        cap_top: bool = True,
        axis: str = "y",
        tag: str = "body",
        deform_fn: Any = None,
    ) -> None:
        """Build a closed tubular loft along Y or X with elliptical cross-sections.

        Each ring is `(center_xyz, radius_a, radius_b, skin_weights)`:
          - When `axis == "y"`: `radius_a` along X, `radius_b` along Z.
          - When `axis == "x"`: `radius_a` along Y, `radius_b` along Z.
        """
        n_rings = len(rings)
        if n_rings < 2:
            return
        ring_verts: list[list[int]] = []

        for r_idx, (center, ra, rb, skin) in enumerate(rings):
            v_coord = r_idx / max(1, n_rings - 1)
            row: list[int] = []
            for s in range(segments):
                theta = (2.0 * math.pi * s) / segments
                ct, st = math.cos(theta), math.sin(theta)
                if axis == "y":
                    px = center[0] + ra * ct
                    py = center[1]
                    pz = center[2] + rb * st
                    nx, ny, nz = ct / max(1e-4, ra), 0.0, st / max(1e-4, rb)
                else:
                    px = center[0]
                    py = center[1] + ra * ct
                    pz = center[2] + rb * st
                    nx, ny, nz = 0.0, ct / max(1e-4, ra), st / max(1e-4, rb)
                if deform_fn is not None:
                    px, py, pz = deform_fn(r_idx, theta, (px, py, pz))
                u_coord = s / segments
                row.append(
                    self.add_vertex(
                        (px, py, pz),
                        (nx, ny, nz),
                        _tile_uv(tile, u_coord, v_coord),
                        skin,
                        tag=tag,
                    )
                )
            ring_verts.append(row)

        for r_idx in range(n_rings - 1):
            r0 = ring_verts[r_idx]
            r1 = ring_verts[r_idx + 1]
            for s in range(segments):
                sn = (s + 1) % segments
                if axis == "y":
                    self.add_quad(r0[s], r0[sn], r1[sn], r1[s])
                else:
                    # Keep outward-facing CCW winding along +X / -X lofts
                    c0 = rings[r_idx][0][0]
                    c1 = rings[r_idx + 1][0][0]
                    if c1 >= c0:
                        self.add_quad(r0[s], r1[s], r1[sn], r0[sn])
                    else:
                        self.add_quad(r0[s], r0[sn], r1[sn], r1[s])

        if cap_bottom:
            c_pos, _, _, c_skin = rings[0]
            n_dir = (0.0, -1.0, 0.0) if axis == "y" else (-1.0, 0.0, 0.0)
            if axis == "x" and rings[1][0][0] < rings[0][0][0]:
                n_dir = (1.0, 0.0, 0.0)
            c_idx = self.add_vertex(c_pos, n_dir, _tile_uv(tile, 0.5, 0.0), c_skin, tag=tag)
            r0 = ring_verts[0]
            for s in range(segments):
                sn = (s + 1) % segments
                self.add_tri(c_idx, r0[sn], r0[s])

        if cap_top:
            c_pos, _, _, c_skin = rings[-1]
            n_dir = (0.0, 1.0, 0.0) if axis == "y" else (1.0, 0.0, 0.0)
            if axis == "x" and rings[-1][0][0] < rings[-2][0][0]:
                n_dir = (-1.0, 0.0, 0.0)
            c_idx = self.add_vertex(c_pos, n_dir, _tile_uv(tile, 0.5, 1.0), c_skin, tag=tag)
            rl = ring_verts[-1]
            for s in range(segments):
                sn = (s + 1) % segments
                self.add_tri(c_idx, rl[s], rl[sn])

    def add_ellipsoid(
        self,
        center: Vec3,
        radii: Vec3,
        tile: tuple[int, int],
        skin: Sequence[tuple[int, float]],
        stacks: int = 10,
        slices: int = 16,
        tag: str = "body",
        deform_fn: Any = None,
    ) -> None:
        """Build a smooth UV ellipsoid with optional per-vertex sculpting."""
        cx, cy, cz = center
        rx, ry, rz = radii
        grid: list[list[int]] = []
        for i in range(stacks + 1):
            phi = math.pi * i / stacks  # 0 (top +Y) -> pi (bottom -Y)
            sp, cp = math.sin(phi), math.cos(phi)
            v_coord = i / stacks
            row: list[int] = []
            for j in range(slices):
                theta = 2.0 * math.pi * j / slices
                st, ct = math.sin(theta), math.cos(theta)
                nx, ny, nz = sp * ct, cp, sp * st
                px = cx + rx * nx
                py = cy + ry * ny
                pz = cz + rz * nz
                if deform_fn is not None:
                    px, py, pz = deform_fn((nx, ny, nz), (px, py, pz))
                row.append(
                    self.add_vertex(
                        (px, py, pz),
                        (nx / max(1e-4, rx), ny / max(1e-4, ry), nz / max(1e-4, rz)),
                        _tile_uv(tile, j / slices, v_coord),
                        skin,
                        tag=tag,
                    )
                )
            grid.append(row)

        for i in range(stacks):
            for j in range(slices):
                jn = (j + 1) % slices
                a = grid[i][j]
                b = grid[i + 1][j]
                c = grid[i + 1][jn]
                d = grid[i][jn]
                if i > 0:
                    self.add_tri(a, b, d)
                if i < stacks - 1:
                    self.add_tri(b, c, d)

    def add_box(
        self,
        center: Vec3,
        half_extents: Vec3,
        tile: tuple[int, int],
        skin: Sequence[tuple[int, float]],
        tag: str = "body",
    ) -> None:
        """Build a clean 12-triangle axis-aligned box."""
        cx, cy, cz = center
        hx, hy, hz = half_extents
        faces: tuple[tuple[Vec3, tuple[Vec3, Vec3, Vec3, Vec3]], ...] = (
            ((0, 0, 1), ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz))),
            ((0, 0, -1), ((hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz))),
            ((1, 0, 0), ((hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz))),
            ((-1, 0, 0), ((-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz))),
            ((0, 1, 0), ((-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz))),
            ((0, -1, 0), ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz))),
        )
        uvs = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
        for normal, corners in faces:
            idxs = [
                self.add_vertex(
                    (cx + c[0], cy + c[1], cz + c[2]),
                    normal,
                    _tile_uv(tile, uvs[i][0], uvs[i][1]),
                    skin,
                    tag=tag,
                )
                for i, c in enumerate(corners)
            ]
            self.add_quad(idxs[0], idxs[1], idxs[2], idxs[3])

    def recompute_smooth_normals(self) -> None:
        """Ensure every vertex normal is finite and unit length from triangle faces."""
        acc = [[0.0, 0.0, 0.0] for _ in range(len(self.positions))]
        for t in range(0, len(self.indices), 3):
            ia, ib, ic = self.indices[t], self.indices[t + 1], self.indices[t + 2]
            pa, pb, pc = self.positions[ia], self.positions[ib], self.positions[ic]
            n = _v_cross(_v_sub(pb, pa), _v_sub(pc, pa))
            for idx in (ia, ib, ic):
                acc[idx][0] += n[0]
                acc[idx][1] += n[1]
                acc[idx][2] += n[2]
        for idx, n in enumerate(acc):
            mag = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
            if mag > 1e-9:
                self.normals[idx] = (n[0] / mag, n[1] / mag, n[2] / mag)
            else:
                self.normals[idx] = _v_norm(self.normals[idx])


# ---------------------------------------------------------------------------
# Protagonist Geometry Builders (Body + Head + 18 Facial Morph Targets)
# ---------------------------------------------------------------------------


def build_protagonist_body(params: LikenessParams, lod: str = "lod0") -> SkinnedMeshBuilder:
    """Build Sudeep's athletic 1.78m human body in canonical VRM 1.0 T-pose (+Z front)."""
    b = SkinnedMeshBuilder()
    seg_torso = 20 if lod == "lod0" else (16 if lod == "standard" else 12)
    seg_limb = 14 if lod == "lod0" else (12 if lod == "standard" else 10)

    # Bone indices
    HIPS = BONE_INDEX["hips"]
    SPINE = BONE_INDEX["spine"]
    CHEST = BONE_INDEX["chest"]
    UPPER_CHEST = BONE_INDEX["upperChest"]
    NECK = BONE_INDEX["neck"]
    HEAD = BONE_INDEX["head"]

    # 1. Sculpted Torso & Fitted Tech Bomber Jacket (y = 0.86 .. 1.49)
    sh_half = params.shoulder_width_m * 0.48
    waist_half = params.waist_width_m * 0.50
    hip_half = params.hip_width_m * 0.50

    torso_rings = [
        ((0.0, 0.870, 0.000), hip_half * 0.94, 0.105, [(HIPS, 1.0)]),
        ((0.0, 0.940, 0.002), hip_half * 0.98, 0.112, [(HIPS, 0.82), (SPINE, 0.18)]),
        ((0.0, 1.030, 0.004), waist_half * 1.00, 0.104, [(HIPS, 0.25), (SPINE, 0.75)]),
        ((0.0, 1.120, 0.006), waist_half * 1.06, 0.112, [(SPINE, 0.55), (CHEST, 0.45)]),
        ((0.0, 1.230, 0.010), sh_half * 0.92, 0.124, [(CHEST, 0.85), (UPPER_CHEST, 0.15)]),
        ((0.0, 1.350, 0.008), sh_half * 1.00, 0.122, [(CHEST, 0.20), (UPPER_CHEST, 0.80)]),
        ((0.0, 1.445, 0.002), sh_half * 0.96, 0.102, [(UPPER_CHEST, 0.92), (NECK, 0.08)]),
        ((0.0, 1.485, 0.000), 0.082, 0.076, [(UPPER_CHEST, 0.45), (NECK, 0.55)]),
    ]
    b.add_loft(torso_rings, BODY_TILE_JACKET, segments=seg_torso, cap_bottom=True, cap_top=True, axis="y", tag="jacket")

    # 2. Inner technical knit chest V-panel & front center zipper strip
    b.add_box((0.0, 1.310, 0.122), (0.052, 0.155, 0.012), BODY_TILE_INNER, [(CHEST, 0.45), (UPPER_CHEST, 0.55)], tag="inner_knit")
    b.add_box((0.0, 1.175, 0.114), (0.010, 0.235, 0.009), BODY_TILE_HARDWARE, [(SPINE, 0.4), (CHEST, 0.6)], tag="zipper")

    # 3. Structured raised bomber collar + cyan telemetry piping along collar & chest seams
    collar_rings = [
        ((0.0, 1.455, -0.004), 0.086, 0.080, [(UPPER_CHEST, 0.5), (NECK, 0.5)]),
        ((0.0, 1.505, -0.006), 0.078, 0.074, [(UPPER_CHEST, 0.2), (NECK, 0.8)]),
    ]
    b.add_loft(collar_rings, BODY_TILE_JACKET, segments=seg_limb, cap_bottom=False, cap_top=True, axis="y", tag="collar")
    piping_collar = [
        ((0.0, 1.502, -0.006), 0.081, 0.077, [(NECK, 0.8), (UPPER_CHEST, 0.2)]),
        ((0.0, 1.512, -0.006), 0.080, 0.076, [(NECK, 0.8), (UPPER_CHEST, 0.2)]),
    ]
    b.add_loft(piping_collar, BODY_TILE_CYAN, segments=seg_limb, cap_bottom=False, cap_top=False, axis="y", tag="piping")

    # Chest cyan telemetry accent strips (left and right raglan seam accents)
    for side in (1.0, -1.0):
        b.add_box(
            (side * 0.115, 1.355, 0.112),
            (0.008, 0.095, 0.012),
            BODY_TILE_CYAN,
            [(UPPER_CHEST, 0.75), (CHEST, 0.25)],
            tag="piping",
        )

    # Dorsal LightWings holographic dock bay (upper back, z < 0)
    b.add_box((0.0, 1.320, -0.124), (0.076, 0.115, 0.018), BODY_TILE_HARDWARE, [(CHEST, 0.35), (UPPER_CHEST, 0.65)], tag="lightwings_dock")
    for side in (1.0, -1.0):
        b.add_box(
            (side * 0.048, 1.325, -0.140),
            (0.010, 0.085, 0.008),
            BODY_TILE_CYAN,
            [(CHEST, 0.35), (UPPER_CHEST, 0.65)],
            tag="lightwings_glow",
        )

    # 4. Human Neck (skin tone, smoothly linking upperChest -> neck -> head)
    neck_rings = [
        ((0.0, 1.465, 0.002), 0.057, 0.056, [(UPPER_CHEST, 0.3), (NECK, 0.7)]),
        ((0.0, 1.520, 0.004), 0.052, 0.052, [(NECK, 0.65), (HEAD, 0.35)]),
        ((0.0, 1.575, 0.005), 0.050, 0.050, [(NECK, 0.15), (HEAD, 0.85)]),
    ]
    b.add_loft(neck_rings, BODY_TILE_SKIN, segments=seg_limb, cap_bottom=False, cap_top=True, axis="y", tag="neck")

    # 5. Arms & Hands in canonical VRM 1.0 T-pose (left = +X, right = -X)
    for side, prefix in ((1.0, "left"), (-1.0, "right")):
        SH = BONE_INDEX[f"{prefix}Shoulder"]
        UA = BONE_INDEX[f"{prefix}UpperArm"]
        LA = BONE_INDEX[f"{prefix}LowerArm"]
        HD = BONE_INDEX[f"{prefix}Hand"]

        # Deltoid / shoulder cap
        b.add_ellipsoid(
            (side * 0.200, 1.430, 0.000),
            (0.072, 0.068, 0.068),
            BODY_TILE_JACKET,
            [(SH, 0.35), (UA, 0.65)],
            stacks=6,
            slices=seg_limb,
            tag=f"{prefix}_shoulder",
        )

        # Sleeved upper arm + elbow + forearm (x = 0.21 .. 0.71)
        arm_rings = [
            ((side * 0.215, 1.435, 0.000), 0.056, 0.056, [(SH, 0.2), (UA, 0.8)]),
            ((side * 0.345, 1.438, 0.000), 0.050, 0.049, [(UA, 1.0)]),
            ((side * 0.475, 1.440, -0.004), 0.044, 0.044, [(UA, 0.5), (LA, 0.5)]),
            ((side * 0.600, 1.440, 0.000), 0.040, 0.039, [(LA, 1.0)]),
            ((side * 0.700, 1.440, 0.000), 0.035, 0.034, [(LA, 0.85), (HD, 0.15)]),
        ]
        b.add_loft(arm_rings, BODY_TILE_JACKET, segments=seg_limb, cap_bottom=False, cap_top=True, axis="x", tag=f"{prefix}_arm")

        # Cyan telemetry wrist cuff band
        cuff_rings = [
            ((side * 0.696, 1.440, 0.000), 0.037, 0.036, [(LA, 0.8), (HD, 0.2)]),
            ((side * 0.712, 1.440, 0.000), 0.036, 0.035, [(LA, 0.65), (HD, 0.35)]),
        ]
        b.add_loft(cuff_rings, BODY_TILE_CYAN, segments=seg_limb, cap_bottom=False, cap_top=False, axis="x", tag=f"{prefix}_cuff")

        # Human wrist + palm + sculpted finger block + thumb (skin tone)
        b.add_box(
            (side * 0.755, 1.438, 0.002),
            (0.042, 0.017, 0.040),
            BODY_TILE_SKIN,
            [(LA, 0.15), (HD, 0.85)],
            tag=f"{prefix}_palm",
        )
        # Fingers block extending to ~0.87m (total span ~1.74-1.79m)
        b.add_box(
            (side * 0.835, 1.437, 0.004),
            (0.042, 0.012, 0.036),
            BODY_TILE_SKIN,
            [(HD, 1.0)],
            tag=f"{prefix}_fingers",
        )
        # Thumb pointing slightly forward (+Z)
        b.add_box(
            (side * 0.768, 1.434, 0.052),
            (0.022, 0.012, 0.018),
            BODY_TILE_SKIN,
            [(HD, 1.0)],
            tag=f"{prefix}_thumb",
        )

    # 6. Tailored Joggers & Minimalist Sneakers (grounded flush at y = 0.000)
    for side, prefix in ((1.0, "left"), (-1.0, "right")):
        UL = BONE_INDEX[f"{prefix}UpperLeg"]
        LL = BONE_INDEX[f"{prefix}LowerLeg"]
        FT = BONE_INDEX[f"{prefix}Foot"]
        TO = BONE_INDEX[f"{prefix}Toes"]
        lx = side * 0.095

        leg_rings = [
            ((lx, 0.895, 0.000), 0.088, 0.092, [(HIPS, 0.35), (UL, 0.65)]),
            ((lx, 0.720, 0.004), 0.078, 0.082, [(UL, 1.0)]),
            ((lx, 0.520, 0.006), 0.062, 0.066, [(UL, 0.55), (LL, 0.45)]),
            ((lx, 0.360, 0.000), 0.057, 0.062, [(LL, 1.0)]),
            ((lx, 0.165, -0.006), 0.043, 0.045, [(LL, 0.85), (FT, 0.15)]),
            ((lx, 0.100, -0.008), 0.040, 0.042, [(LL, 0.35), (FT, 0.65)]),
        ]
        b.add_loft(leg_rings, BODY_TILE_JOGGERS, segments=seg_limb, cap_bottom=True, cap_top=True, axis="y", tag=f"{prefix}_leg")

        # Sneaker knit upper (heel to toe box)
        b.add_box(
            (lx, 0.062, 0.032),
            (0.048, 0.036, 0.095),
            BODY_TILE_SNEAKER_UPPER,
            [(FT, 0.75), (TO, 0.25)],
            tag=f"{prefix}_sneaker_upper",
        )
        # Toe cap rounded tip
        b.add_box(
            (lx, 0.048, 0.138),
            (0.043, 0.024, 0.032),
            BODY_TILE_SNEAKER_UPPER,
            [(FT, 0.20), (TO, 0.80)],
            tag=f"{prefix}_sneaker_toe",
        )
        # Crisp white/light midsole resting cleanly at y = 0.000 .. 0.026
        b.add_box(
            (lx, 0.013, 0.048),
            (0.051, 0.013, 0.124),
            BODY_TILE_SNEAKER_SOLE,
            [(FT, 0.65), (TO, 0.35)],
            tag=f"{prefix}_sneaker_sole",
        )

    b.recompute_smooth_normals()
    return b


def build_protagonist_head(params: LikenessParams, lod: str = "lod0") -> SkinnedMeshBuilder:
    """Build Sudeep's stylized GTA-realism human head with semantic facial feature tags.

    Height reaches ~1.78m at hair crown, eye level at ~1.65m, facing +Z.
    Semantic vertex tags drive the 18 VRM 1.0 preset morph targets accurately.
    """
    h = SkinnedMeshBuilder()
    HEAD = BONE_INDEX["head"]
    head_skin = [(HEAD, 1.0)]

    stacks = 18 if lod == "lod0" else (14 if lod == "standard" else 10)
    slices = 24 if lod == "lod0" else (20 if lod == "standard" else 14)

    cx, cy, cz = 0.0, 1.658, 0.008
    rx = 0.086 * params.face_width_scale
    ry = 0.114 * params.face_height_scale
    rz = 0.098

    jaw_scale = params.jaw_width_scale
    cheek_scale = params.cheekbone_width_scale
    brow_prom = params.brow_prominence

    def sculpt_cranium(n: Vec3, p: Vec3) -> Vec3:
        nx, ny, nz = n
        px, py, pz = p
        # Taper jawline cleanly below mid-face while keeping strong athletic chin
        if ny < -0.15:
            t = min(1.0, (-ny - 0.15) / 0.85)
            taper = 1.0 - t * (0.28 + (1.0 - jaw_scale) * 0.45)
            px = cx + (px - cx) * taper
            # Slight forward chin definition
            if nz > 0.2:
                pz += 0.008 * nz * math.sin(t * math.pi)
        # Cheekbone contour on front-lateral mid-face
        if -0.25 < ny < 0.25 and nz > 0.15 and abs(nx) > 0.35:
            px = cx + (px - cx) * cheek_scale
        # Brow ridge prominence
        if 0.18 < ny < 0.38 and nz > 0.55:
            pz += 0.007 * brow_prom * nz
        # Subtle eye socket indentation
        if -0.02 < ny < 0.20 and nz > 0.65 and 0.18 < abs(nx) < 0.58:
            pz -= 0.007 * nz
        return (px, py, pz)

    # 1. Sculpted Head / Face Base Mesh
    h.add_ellipsoid(
        (cx, cy, cz),
        (rx, ry, rz),
        HEAD_TILE_SKIN,
        head_skin,
        stacks=stacks,
        slices=slices,
        tag="face_skin",
        deform_fn=sculpt_cranium,
    )

    # Re-tag lower jaw/chin and cheek vertices on the base head for organic emotion/viseme motion
    for idx, (px, py, pz) in enumerate(h.positions):
        if pz > 0.055 and py < 1.608:
            h.tags[idx] = "jaw_skin"
        elif pz > 0.062 and 1.608 <= py <= 1.648 and abs(px) >= 0.032:
            h.tags[idx] = "cheek_left" if px > 0 else "cheek_right"

    # 2. Sculpted Nose Bridge & Tip (+Z)
    nose_len = 0.044 * params.nose_length_scale
    nose_w = 0.015 * params.nose_width_scale
    nose_rings = [
        ((0.0, 1.662, 0.098), nose_w * 0.62, 0.010, head_skin),
        ((0.0, 1.662 - nose_len * 0.55, 0.111), nose_w * 0.85, 0.012, head_skin),
        ((0.0, 1.662 - nose_len, 0.114), nose_w * 1.05, 0.011, head_skin),
        ((0.0, 1.662 - nose_len - 0.006, 0.100), nose_w * 0.72, 0.008, head_skin),
    ]
    h.add_loft(nose_rings, HEAD_TILE_SKIN, segments=8, cap_bottom=True, cap_top=True, axis="y", tag="nose")

    # 3. Sculpted Left & Right Ears
    for side in (1.0, -1.0):
        h.add_ellipsoid(
            (side * (rx + 0.004), 1.652, 0.004),
            (0.012, 0.028, 0.018),
            HEAD_TILE_SKIN,
            head_skin,
            stacks=6,
            slices=10,
            tag="ear",
        )

    # 4. Eyes (sclera + iris/pupil + upper & lower eyelids + expressive brows)
    eye_x = 0.031 * params.eye_spacing_scale
    eye_y = params.eye_level_m  # 1.650m
    eye_z = 0.088

    for side, side_name in ((1.0, "left"), (-1.0, "right")):
        ex = side * eye_x
        # Sclera
        h.add_ellipsoid(
            (ex, eye_y, eye_z),
            (0.014, 0.011, 0.011),
            HEAD_TILE_SCLERA,
            head_skin,
            stacks=6,
            slices=10,
            tag=f"sclera_{side_name}",
        )
        # Iris / Pupil (tagged for lookUp/Down/Left/Right morph targets!)
        h.add_ellipsoid(
            (ex, eye_y, eye_z + 0.008),
            (0.0072, 0.0072, 0.0045),
            HEAD_TILE_IRIS,
            head_skin,
            stacks=6,
            slices=10,
            tag=f"iris_{side_name}",
        )
        # Upper Eyelid (tagged for blink / blinkLeft / blinkRight / relaxed / surprised!)
        h.add_ellipsoid(
            (ex, eye_y + 0.0095, eye_z + 0.0055),
            (0.0155, 0.0052, 0.0095),
            HEAD_TILE_SKIN,
            head_skin,
            stacks=5,
            slices=10,
            tag=f"eyelid_upper_{side_name}",
        )
        # Lower Eyelid (tagged for happy squint)
        h.add_ellipsoid(
            (ex, eye_y - 0.0095, eye_z + 0.0045),
            (0.0145, 0.0038, 0.0080),
            HEAD_TILE_SKIN,
            head_skin,
            stacks=4,
            slices=8,
            tag=f"eyelid_lower_{side_name}",
        )
        # Expressive Eyebrow Ridge (inner + outer halves for angry/sad/surprised!)
        h.add_box(
            (side * (eye_x - 0.007), eye_y + 0.022, eye_z + 0.012),
            (0.009, 0.0035, 0.0045),
            HEAD_TILE_BROW,
            head_skin,
            tag=f"brow_inner_{side_name}",
        )
        h.add_box(
            (side * (eye_x + 0.009), eye_y + 0.021, eye_z + 0.009),
            (0.009, 0.0032, 0.0042),
            HEAD_TILE_BROW,
            head_skin,
            tag=f"brow_outer_{side_name}",
        )

    # 5. Mouth Assembly: Inner Mouth Cavity + Upper Lip + Lower Lip + Corners
    mouth_y = 1.598
    mouth_z = 0.092
    # Dark inner mouth recess (revealed cleanly when visemes aa/ou/oh open the jaw)
    h.add_box(
        (0.0, mouth_y, mouth_z - 0.006),
        (0.022, 0.005, 0.006),
        HEAD_TILE_MOUTH_INSIDE,
        head_skin,
        tag="mouth_inside",
    )
    # Upper lip
    h.add_ellipsoid(
        (0.0, mouth_y + 0.0042, mouth_z + 0.004),
        (0.023, 0.0046, 0.0070),
        HEAD_TILE_LIPS,
        head_skin,
        stacks=5,
        slices=12,
        tag="lip_upper",
    )
    # Lower lip
    h.add_ellipsoid(
        (0.0, mouth_y - 0.0048, mouth_z + 0.0035),
        (0.021, 0.0052, 0.0070),
        HEAD_TILE_LIPS,
        head_skin,
        stacks=5,
        slices=12,
        tag="lip_lower",
    )
    # Left & Right mouth corners (key for happy/sad/ih/ee/ou)
    for side, side_name in ((1.0, "left"), (-1.0, "right")):
        h.add_ellipsoid(
            (side * 0.023, mouth_y, mouth_z + 0.001),
            (0.0055, 0.0045, 0.0055),
            HEAD_TILE_LIPS,
            head_skin,
            stacks=4,
            slices=8,
            tag=f"mouth_corner_{side_name}",
        )

    # 6. Stylized Short Dark Human Hair Volume (crown reaches 1.780m!)
    hair_vol = params.hair_volume_scale

    def sculpt_hair(n: Vec3, p: Vec3) -> Vec3:
        nx, ny, nz = n
        px, py, pz = p
        # Cut away lower face area so hair sits naturally on scalp, temples, and back
        if ny < -0.15 and nz > 0.05:
            py = max(py, 1.688)
            pz = min(pz, 0.045)
        # Swept stylized top/front quiff silhouette
        if ny > 0.35 and nz > 0.10:
            py += 0.012 * hair_vol * ny
            pz += 0.010 * nz
        return (px, py, pz)

    h.add_ellipsoid(
        (0.0, 1.690, -0.002),
        (rx * 1.07, 0.088 * hair_vol, rz * 1.06),
        HEAD_TILE_HAIR,
        head_skin,
        stacks=10 if lod == "lod0" else 8,
        slices=18 if lod == "lod0" else 14,
        tag="hair",
        deform_fn=sculpt_hair,
    )
    # Front stylized textured hair fringe crest (reaches ~1.780m)
    h.add_ellipsoid(
        (0.008, 1.742, 0.044),
        (0.068, 0.036, 0.052),
        HEAD_TILE_HAIR,
        head_skin,
        stacks=6,
        slices=12,
        tag="hair",
    )

    # 7. Optional Slim Cyber-Visor / Smart-Glasses Cyan Rim Accent (Art Bible anchor #4)
    if params.visor_accent:
        # Thin sleek bridge + temple rims above/around eyes (does not obscure human face!)
        h.add_box(
            (0.0, eye_y + 0.004, eye_z + 0.020),
            (0.056, 0.0024, 0.0022),
            HEAD_TILE_VISOR,
            head_skin,
            tag="visor_rim",
        )
        for side in (1.0, -1.0):
            h.add_box(
                (side * 0.058, eye_y + 0.004, 0.056),
                (0.0024, 0.0024, 0.052),
                HEAD_TILE_VISOR,
                head_skin,
                tag="visor_rim",
            )

    h.recompute_smooth_normals()
    return h


def compute_head_morph_targets(head: SkinnedMeshBuilder) -> dict[str, list[Vec3]]:
    """Compute real POSITION delta arrays for all 18 VRM 1.0 preset expressions."""
    n = len(head.positions)
    targets: dict[str, list[Vec3]] = {}

    for preset in VRM_PRESET_EXPRESSIONS_18:
        deltas: list[Vec3] = [(0.0, 0.0, 0.0)] * n
        for idx, (pos, tag) in enumerate(zip(head.positions, head.tags)):
            px, py, _pz = pos
            dx = dy = dz = 0.0

            if preset == "happy":
                if tag in ("mouth_corner_left", "mouth_corner_right"):
                    dx = 0.0045 if px >= 0 else -0.0045
                    dy = 0.0075
                    dz = -0.0025
                elif tag == "lip_upper":
                    dy = 0.0020
                elif tag == "lip_lower":
                    dy = 0.0010
                elif tag in ("cheek_left", "cheek_right"):
                    dy = 0.0045
                    dz = 0.0030
                elif tag in ("eyelid_lower_left", "eyelid_lower_right"):
                    dy = 0.0030

            elif preset == "angry":
                if tag in ("brow_inner_left", "brow_inner_right"):
                    dx = -0.0035 if px >= 0 else 0.0035
                    dy = -0.0060
                    dz = 0.0020
                elif tag in ("brow_outer_left", "brow_outer_right"):
                    dy = 0.0020
                elif tag in ("mouth_corner_left", "mouth_corner_right"):
                    dy = -0.0040
                elif tag == "lip_upper":
                    dy = -0.0018
                    dz = 0.0015
                elif tag == "lip_lower":
                    dy = 0.0018
                    dz = 0.0015

            elif preset == "sad":
                if tag in ("brow_inner_left", "brow_inner_right"):
                    dy = 0.0055
                elif tag in ("brow_outer_left", "brow_outer_right"):
                    dy = -0.0045
                elif tag in ("mouth_corner_left", "mouth_corner_right"):
                    dy = -0.0065
                    dz = -0.0015
                elif tag == "lip_lower":
                    dy = -0.0020

            elif preset == "relaxed":
                if tag in ("mouth_corner_left", "mouth_corner_right"):
                    dx = 0.0025 if px >= 0 else -0.0025
                    dy = 0.0040
                elif tag in ("eyelid_upper_left", "eyelid_upper_right"):
                    dy = -0.0045
                elif tag in ("cheek_left", "cheek_right"):
                    dy = 0.0020

            elif preset == "surprised":
                if tag in ("brow_inner_left", "brow_inner_right", "brow_outer_left", "brow_outer_right"):
                    dy = 0.0080
                elif tag in ("eyelid_upper_left", "eyelid_upper_right"):
                    dy = 0.0040
                elif tag == "lip_lower":
                    dy = -0.0110
                elif tag == "jaw_skin":
                    dy = -0.0075
                elif tag == "lip_upper":
                    dy = 0.0025

            elif preset == "aa":
                if tag == "lip_lower":
                    dy = -0.0160
                    dz = -0.0020
                elif tag == "jaw_skin":
                    dy = -0.0115
                elif tag == "lip_upper":
                    dy = 0.0038
                elif tag in ("mouth_corner_left", "mouth_corner_right"):
                    dy = -0.0035
                elif tag == "mouth_inside":
                    dy = -0.0040

            elif preset == "ih":
                if tag in ("mouth_corner_left", "mouth_corner_right"):
                    dx = 0.0075 if px >= 0 else -0.0075
                    dy = 0.0020
                elif tag == "lip_upper":
                    dy = 0.0030
                elif tag == "lip_lower":
                    dy = -0.0055
                elif tag == "jaw_skin":
                    dy = -0.0035

            elif preset == "ou":
                if tag in ("mouth_corner_left", "mouth_corner_right"):
                    dx = -0.0075 if px >= 0 else 0.0075
                    dz = 0.0065
                elif tag == "lip_upper":
                    dx = -px * 0.28
                    dy = 0.0018
                    dz = 0.0075
                elif tag == "lip_lower":
                    dx = -px * 0.28
                    dy = -0.0075
                    dz = 0.0075
                elif tag == "jaw_skin":
                    dy = -0.0045

            elif preset == "ee":
                if tag in ("mouth_corner_left", "mouth_corner_right"):
                    dx = 0.0090 if px >= 0 else -0.0090
                    dy = 0.0032
                elif tag == "lip_upper":
                    dy = 0.0022
                elif tag == "lip_lower":
                    dy = -0.0042

            elif preset == "oh":
                if tag in ("mouth_corner_left", "mouth_corner_right"):
                    dx = -0.0045 if px >= 0 else 0.0045
                    dy = -0.0020
                    dz = 0.0045
                elif tag == "lip_upper":
                    dy = 0.0028
                    dz = 0.0045
                elif tag == "lip_lower":
                    dy = -0.0120
                    dz = 0.0045
                elif tag == "jaw_skin":
                    dy = -0.0085

            elif preset == "blink":
                if tag in ("eyelid_upper_left", "eyelid_upper_right"):
                    dy = -0.0165
                    dz = 0.0030
                elif tag in ("eyelid_lower_left", "eyelid_lower_right"):
                    dy = 0.0025

            elif preset == "blinkLeft":
                if tag == "eyelid_upper_left":
                    dy = -0.0165
                    dz = 0.0030
                elif tag == "eyelid_lower_left":
                    dy = 0.0025

            elif preset == "blinkRight":
                if tag == "eyelid_upper_right":
                    dy = -0.0165
                    dz = 0.0030
                elif tag == "eyelid_lower_right":
                    dy = 0.0025

            elif preset == "lookUp":
                if tag in ("iris_left", "iris_right"):
                    dy = 0.0045
                    dz = -0.0008

            elif preset == "lookDown":
                if tag in ("iris_left", "iris_right"):
                    dy = -0.0045
                    dz = -0.0008

            elif preset == "lookLeft":
                if tag in ("iris_left", "iris_right"):
                    dx = 0.0052
                    dz = -0.0008

            elif preset == "lookRight":
                if tag in ("iris_left", "iris_right"):
                    dx = -0.0052
                    dz = -0.0008

            elif preset == "neutral":
                # Clean resting calibration target (zero displacement)
                dx = dy = dz = 0.0

            deltas[idx] = (dx, dy, dz)
        targets[preset] = deltas

    return targets


# ---------------------------------------------------------------------------
# glTF 2.0 + VRMC_vrm 1.0 Binary Compiler
# ---------------------------------------------------------------------------


class BinPacker:
    """Packs aligned glTF 2.0 bufferViews and accessors into a single BIN chunk."""

    def __init__(self) -> None:
        self.buf = bytearray()
        self.buffer_views: list[dict[str, Any]] = []
        self.accessors: list[dict[str, Any]] = []

    def _align4(self) -> None:
        rem = len(self.buf) % 4
        if rem:
            self.buf.extend(b"\x00" * (4 - rem))

    def append_bytes(self, data: bytes, target: int | None = None) -> int:
        self._align4()
        offset = len(self.buf)
        self.buf.extend(data)
        bv: dict[str, Any] = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(data),
        }
        if target is not None:
            bv["target"] = target
        idx = len(self.buffer_views)
        self.buffer_views.append(bv)
        return idx

    def append_vec3_f32(
        self,
        values: Sequence[Vec3],
        target: int | None = TARGET_ARRAY_BUFFER,
        include_minmax: bool = True,
    ) -> int:
        raw = bytearray()
        min_v = [math.inf, math.inf, math.inf]
        max_v = [-math.inf, -math.inf, -math.inf]
        for x, y, z in values:
            raw.extend(struct.pack("<fff", x, y, z))
            if x < min_v[0]:
                min_v[0] = x
            if y < min_v[1]:
                min_v[1] = y
            if z < min_v[2]:
                min_v[2] = z
            if x > max_v[0]:
                max_v[0] = x
            if y > max_v[1]:
                max_v[1] = y
            if z > max_v[2]:
                max_v[2] = z
        bv_idx = self.append_bytes(bytes(raw), target=target)
        acc: dict[str, Any] = {
            "bufferView": bv_idx,
            "componentType": COMP_FLOAT,
            "count": len(values),
            "type": "VEC3",
        }
        if include_minmax and values:
            acc["min"] = [round(v, 6) for v in min_v]
            acc["max"] = [round(v, 6) for v in max_v]
        idx = len(self.accessors)
        self.accessors.append(acc)
        return idx

    def append_vec2_f32(
        self, values: Sequence[Vec2], target: int | None = TARGET_ARRAY_BUFFER
    ) -> int:
        raw = bytearray()
        for u, v in values:
            raw.extend(struct.pack("<ff", u, v))
        bv_idx = self.append_bytes(bytes(raw), target=target)
        idx = len(self.accessors)
        self.accessors.append(
            {
                "bufferView": bv_idx,
                "componentType": COMP_FLOAT,
                "count": len(values),
                "type": "VEC2",
            }
        )
        return idx

    def append_vec4_u8(
        self,
        values: Sequence[tuple[int, int, int, int]],
        target: int | None = TARGET_ARRAY_BUFFER,
    ) -> int:
        raw = bytearray()
        for a, b, c, d in values:
            raw.extend(struct.pack("<BBBB", a, b, c, d))
        bv_idx = self.append_bytes(bytes(raw), target=target)
        idx = len(self.accessors)
        self.accessors.append(
            {
                "bufferView": bv_idx,
                "componentType": COMP_UNSIGNED_BYTE,
                "count": len(values),
                "type": "VEC4",
            }
        )
        return idx

    def append_vec4_f32(
        self,
        values: Sequence[tuple[float, float, float, float]],
        target: int | None = TARGET_ARRAY_BUFFER,
    ) -> int:
        raw = bytearray()
        for a, b, c, d in values:
            raw.extend(struct.pack("<ffff", a, b, c, d))
        bv_idx = self.append_bytes(bytes(raw), target=target)
        idx = len(self.accessors)
        self.accessors.append(
            {
                "bufferView": bv_idx,
                "componentType": COMP_FLOAT,
                "count": len(values),
                "type": "VEC4",
            }
        )
        return idx

    def append_indices(self, indices: Sequence[int]) -> int:
        use_u32 = any(i > 65535 for i in indices)
        fmt = "<I" if use_u32 else "<H"
        comp = COMP_UNSIGNED_INT if use_u32 else COMP_UNSIGNED_SHORT
        raw = bytearray()
        for i in indices:
            raw.extend(struct.pack(fmt, i))
        bv_idx = self.append_bytes(bytes(raw), target=TARGET_ELEMENT_ARRAY_BUFFER)
        idx = len(self.accessors)
        self.accessors.append(
            {
                "bufferView": bv_idx,
                "componentType": comp,
                "count": len(indices),
                "type": "SCALAR",
                "min": [min(indices)],
                "max": [max(indices)],
            }
        )
        return idx

    def append_mat4_f32(self, matrices: Sequence[Sequence[float]]) -> int:
        raw = bytearray()
        for m in matrices:
            assert len(m) == 16
            raw.extend(struct.pack("<16f", *m))
        # Per glTF 2.0 spec, inverseBindMatrices bufferView must NOT set target
        bv_idx = self.append_bytes(bytes(raw), target=None)
        idx = len(self.accessors)
        self.accessors.append(
            {
                "bufferView": bv_idx,
                "componentType": COMP_FLOAT,
                "count": len(matrices),
                "type": "MAT4",
            }
        )
        return idx


def compile_sudeep_vrm_bytes(
    params: LikenessParams | None = None,
    lod: str = "lod0",
) -> bytes:
    """Compile a deterministic, spec-valid VRM 1.0 binary (.vrm) in pure Python."""
    cfg = params if params is not None else default_likeness_params()
    body = build_protagonist_body(cfg, lod=lod)
    head = build_protagonist_head(cfg, lod=lod)
    head_morphs = compute_head_morph_targets(head)

    packer = BinPacker()

    # 1. Bake PBR albedo + emissive PNG atlases (2 materials: Body + Head)
    body_albedo_png = _build_atlas_png(
        {
            BODY_TILE_JACKET: _hex_to_rgb(cfg.jacket_hex),
            BODY_TILE_INNER: _hex_to_rgb(cfg.jacket_inner_hex),
            BODY_TILE_CYAN: _hex_to_rgb(cfg.accent_hex),
            BODY_TILE_JOGGERS: _hex_to_rgb(cfg.joggers_hex),
            BODY_TILE_SNEAKER_UPPER: _hex_to_rgb(cfg.sneakers_upper_hex),
            BODY_TILE_SNEAKER_SOLE: _hex_to_rgb(cfg.sneakers_midsole_hex),
            BODY_TILE_SKIN: _hex_to_rgb(cfg.skin_hex),
            BODY_TILE_HARDWARE: (52, 60, 74),
        },
        shading_mode="albedo",
    )
    body_emissive_png = _build_atlas_png(
        {
            BODY_TILE_JACKET: (0, 0, 0),
            BODY_TILE_INNER: (0, 0, 0),
            BODY_TILE_CYAN: _hex_to_rgb(cfg.accent_hex),
            BODY_TILE_JOGGERS: (0, 0, 0),
            BODY_TILE_SNEAKER_UPPER: (0, 0, 0),
            BODY_TILE_SNEAKER_SOLE: (0, 0, 0),
            BODY_TILE_SKIN: (0, 0, 0),
            BODY_TILE_HARDWARE: (0, 0, 0),
        },
        shading_mode="emissive",
    )
    head_albedo_png = _build_atlas_png(
        {
            HEAD_TILE_SKIN: _hex_to_rgb(cfg.skin_hex),
            HEAD_TILE_HAIR: _hex_to_rgb(cfg.hair_hex),
            HEAD_TILE_BROW: (30, 27, 26),
            HEAD_TILE_SCLERA: (242, 245, 250),
            HEAD_TILE_IRIS: (45, 33, 24),
            HEAD_TILE_LIPS: (168, 107, 86),
            HEAD_TILE_VISOR: _hex_to_rgb(cfg.accent_hex),
            HEAD_TILE_MOUTH_INSIDE: (92, 40, 36),
        },
        shading_mode="albedo",
    )
    head_emissive_png = _build_atlas_png(
        {
            HEAD_TILE_SKIN: (0, 0, 0),
            HEAD_TILE_HAIR: (0, 0, 0),
            HEAD_TILE_BROW: (0, 0, 0),
            HEAD_TILE_SCLERA: (0, 0, 0),
            HEAD_TILE_IRIS: (0, 0, 0),
            HEAD_TILE_LIPS: (0, 0, 0),
            HEAD_TILE_VISOR: _hex_to_rgb(cfg.accent_hex),
            HEAD_TILE_MOUTH_INSIDE: (0, 0, 0),
        },
        shading_mode="emissive",
    )

    img_bv_0 = packer.append_bytes(body_albedo_png, target=None)
    img_bv_1 = packer.append_bytes(body_emissive_png, target=None)
    img_bv_2 = packer.append_bytes(head_albedo_png, target=None)
    img_bv_3 = packer.append_bytes(head_emissive_png, target=None)

    images = [
        {"name": "Body_Outfit_Albedo", "mimeType": "image/png", "bufferView": img_bv_0},
        {"name": "Body_Outfit_Emissive", "mimeType": "image/png", "bufferView": img_bv_1},
        {"name": "Head_Hair_Eyes_Albedo", "mimeType": "image/png", "bufferView": img_bv_2},
        {"name": "Head_Hair_Eyes_Emissive", "mimeType": "image/png", "bufferView": img_bv_3},
    ]
    samplers = [
        {
            "magFilter": FILTER_LINEAR,
            "minFilter": FILTER_LINEAR_MIPMAP_LINEAR,
            "wrapS": WRAP_CLAMP_TO_EDGE,
            "wrapT": WRAP_CLAMP_TO_EDGE,
        }
    ]
    textures = [
        {"sampler": 0, "source": 0, "name": "Body_Outfit_Albedo_Tex"},
        {"sampler": 0, "source": 1, "name": "Body_Outfit_Emissive_Tex"},
        {"sampler": 0, "source": 2, "name": "Head_Hair_Eyes_Albedo_Tex"},
        {"sampler": 0, "source": 3, "name": "Head_Hair_Eyes_Emissive_Tex"},
    ]
    materials = [
        {
            "name": "Body_Outfit_PBR",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                "metallicFactor": 0.08,
                "roughnessFactor": 0.74,
            },
            "emissiveTexture": {"index": 1},
            "emissiveFactor": [0.85, 0.95, 1.0],
        },
        {
            "name": "Head_Hair_Eyes_PBR",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 2},
                "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                "metallicFactor": 0.04,
                "roughnessFactor": 0.54,
            },
            "emissiveTexture": {"index": 3},
            "emissiveFactor": [0.65, 0.85, 1.0],
        },
    ]

    # 2. Pack Body Mesh (mesh 0)
    body_prim = {
        "attributes": {
            "POSITION": packer.append_vec3_f32(body.positions, include_minmax=True),
            "NORMAL": packer.append_vec3_f32(body.normals, include_minmax=False),
            "TEXCOORD_0": packer.append_vec2_f32(body.uvs),
            "JOINTS_0": packer.append_vec4_u8(body.joints),
            "WEIGHTS_0": packer.append_vec4_f32(body.weights),
        },
        "indices": packer.append_indices(body.indices),
        "material": 0,
    }

    # 3. Pack Head Mesh (mesh 1) + 18 morph targets
    head_targets: list[dict[str, int]] = []
    for preset in VRM_PRESET_EXPRESSIONS_18:
        delta_acc = packer.append_vec3_f32(head_morphs[preset], include_minmax=True)
        head_targets.append({"POSITION": delta_acc})

    head_prim = {
        "attributes": {
            "POSITION": packer.append_vec3_f32(head.positions, include_minmax=True),
            "NORMAL": packer.append_vec3_f32(head.normals, include_minmax=False),
            "TEXCOORD_0": packer.append_vec2_f32(head.uvs),
            "JOINTS_0": packer.append_vec4_u8(head.joints),
            "WEIGHTS_0": packer.append_vec4_f32(head.weights),
        },
        "indices": packer.append_indices(head.indices),
        "material": 1,
        "targets": head_targets,
    }

    meshes = [
        {"name": "Sudeep_Body", "primitives": [body_prim]},
        {
            "name": "Sudeep_Head",
            "primitives": [head_prim],
            "weights": [0.0] * len(VRM_PRESET_EXPRESSIONS_18),
            "extras": {"targetNames": list(VRM_PRESET_EXPRESSIONS_18)},
        },
    ]

    # 4. Build 22-bone Skeleton Nodes + Inverse Bind Matrices
    # Node 0 = Sudeep_Root; Nodes 1..22 = 22 humanoid bones; Node 23 = Body; Node 24 = Head
    bone_world: dict[str, Vec3] = {}
    bone_node_idx: dict[str, int] = {}
    for idx, (bname, _parent, world_pos) in enumerate(HUMANOID_BONES_22):
        # Apply vertical scale cleanly if params height differs from 1.78
        scale_y = cfg.height_m / 1.78
        if bname == "hips":
            wy = cfg.hips_height_m
        else:
            wy = round(world_pos[1] * scale_y, 6)
        bone_world[bname] = (world_pos[0], wy, world_pos[2])
        bone_node_idx[bname] = idx + 1

    children_map: dict[int, list[int]] = {i: [] for i in range(1 + len(HUMANOID_BONES_22))}
    for bname, parent_name, _ in HUMANOID_BONES_22:
        n_idx = bone_node_idx[bname]
        p_idx = 0 if parent_name is None else bone_node_idx[parent_name]
        children_map[p_idx].append(n_idx)

    body_node_idx = 1 + len(HUMANOID_BONES_22)
    head_node_idx = body_node_idx + 1
    children_map[0].extend([body_node_idx, head_node_idx])

    nodes: list[dict[str, Any]] = [
        {"name": "Sudeep_Root", "children": children_map[0]}
    ]
    ibm_matrices: list[list[float]] = []

    for bname, parent_name, _ in HUMANOID_BONES_22:
        wx, wy, wz = bone_world[bname]
        if parent_name is None:
            tx, ty, tz = wx, wy, wz
        else:
            px, py, pz = bone_world[parent_name]
            tx, ty, tz = wx - px, wy - py, wz - pz
        node_obj: dict[str, Any] = {
            "name": f"Sudeep_Bone_{bname}",
            "translation": [round(tx, 6), round(ty, 6), round(tz, 6)],
        }
        ch = children_map[bone_node_idx[bname]]
        if ch:
            node_obj["children"] = ch
        nodes.append(node_obj)
        # Column-major 4x4 inverse bind matrix = translation(-wx, -wy, -wz)
        ibm_matrices.append(
            [
                1.0, 0.0, 0.0, 0.0,
                0.0, 1.0, 0.0, 0.0,
                0.0, 0.0, 1.0, 0.0,
                -wx, -wy, -wz, 1.0,
            ]
        )

    nodes.append({"name": "Sudeep_Body", "mesh": 0, "skin": 0})
    nodes.append({"name": "Sudeep_Head", "mesh": 1, "skin": 0})

    ibm_acc = packer.append_mat4_f32(ibm_matrices)
    skins = [
        {
            "name": "Sudeep_Humanoid_Skin",
            "skeleton": bone_node_idx["hips"],
            "joints": [bone_node_idx[bname] for bname, _, _ in HUMANOID_BONES_22],
            "inverseBindMatrices": ibm_acc,
        }
    ]

    # 5. Build VRMC_vrm 1.0 Extension (meta, humanoid, firstPerson, lookAt, expressions)
    human_bones_vrm: dict[str, dict[str, int]] = {
        bname: {"node": bone_node_idx[bname]}
        for bname, _, _ in HUMANOID_BONES_22
    }
    preset_expressions: dict[str, dict[str, Any]] = {}
    for morph_idx, preset_name in enumerate(VRM_PRESET_EXPRESSIONS_18):
        preset_expressions[preset_name] = {
            "isBinary": False,
            "overrideBlink": "none",
            "overrideLookAt": "none",
            "overrideMouth": "none",
            "morphTargetBinds": [
                {
                    "node": head_node_idx,
                    "index": morph_idx,
                    "weight": 1.0,
                }
            ],
        }

    vrmc_vrm: dict[str, Any] = {
        "specVersion": "1.0",
        "meta": {
            "name": "Sudeep Protagonist",
            "version": "1.0.0",
            "authors": ["Sudeep"],
            "copyrightInformation": "Owner-authored procedural VRM 1.0 protagonist (SDT-AVT-001)",
            "references": [SOURCE_REL_PATH],
            "licenseUrl": "https://vrm.dev/licenses/1.0/",
            "avatarPermission": "onlyAuthor",
            "allowExcessivelyViolentUsage": False,
            "allowExcessivelySexualUsage": False,
            "commercialUsage": "personalNonProfit",
            "allowPoliticalOrReligiousUsage": False,
            "allowAntisocialOrHateUsage": False,
            "creditNotation": "required",
            "allowRedistribution": False,
            "modification": "prohibited",
        },
        "humanoid": {
            "humanBones": human_bones_vrm,
        },
        "firstPerson": {
            "meshAnnotations": [
                {"node": body_node_idx, "type": "both"},
                {"node": head_node_idx, "type": "thirdPersonOnly"},
            ]
        },
        "lookAt": {
            "offsetFromHeadBone": [0.0, 0.085, 0.02],
            "type": "expression",
            "rangeMapHorizontalInner": {"inputMaxValue": 90.0, "outputScale": 1.0},
            "rangeMapHorizontalOuter": {"inputMaxValue": 90.0, "outputScale": 1.0},
            "rangeMapVerticalDown": {"inputMaxValue": 90.0, "outputScale": 1.0},
            "rangeMapVerticalUp": {"inputMaxValue": 90.0, "outputScale": 1.0},
        },
        "expressions": {
            "preset": preset_expressions,
        },
    }

    packer._align4()
    bin_bytes = bytes(packer.buf)

    gltf_doc: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": GENERATOR_TAG,
            "copyright": "Owner-authored (Sudeep-DigitalTwin SDT-AVT-001)",
            "extras": {
                "taskId": TASK_ID,
                "sourceScript": SOURCE_REL_PATH,
                "pipeline": cfg.pipeline,
                "sourceMode": cfg.source_mode,
                "lod": lod,
                "heightM": cfg.height_m,
                "hipsHeightM": cfg.hips_height_m,
            },
        },
        "scene": 0,
        "scenes": [{"name": "Sudeep_Protagonist_Scene", "nodes": [0]}],
        "nodes": nodes,
        "skins": skins,
        "meshes": meshes,
        "materials": materials,
        "textures": textures,
        "images": images,
        "samplers": samplers,
        "accessors": packer.accessors,
        "bufferViews": packer.buffer_views,
        "buffers": [{"byteLength": len(bin_bytes)}],
        "extensionsUsed": ["VRMC_vrm"],
        "extensions": {
            "VRMC_vrm": vrmc_vrm,
        },
    }

    json_bytes = json.dumps(gltf_doc, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_chunk = json_bytes + (b" " * json_pad)

    total_length = 12 + 8 + len(json_chunk) + 8 + len(bin_bytes)
    header = struct.pack("<III", GLB_MAGIC, GLB_VERSION, total_length)
    chunk0 = struct.pack("<II", len(json_chunk), CHUNK_JSON) + json_chunk
    chunk1 = struct.pack("<II", len(bin_bytes), CHUNK_BIN) + bin_bytes
    return header + chunk0 + chunk1


# ---------------------------------------------------------------------------
# Blender `bpy` Pipeline Entrypoint (runs inside Blender >= 4.2 when available)
# ---------------------------------------------------------------------------


def build_with_bpy(
    out_vrm: Path,
    params: LikenessParams,
    lod: str = "lod0",
) -> Path:
    """Build Sudeep's protagonist rig, materials, and 18 shape keys inside Blender `bpy`.

    When executed inside Blender with the VRM Add-on installed, exports directly
    via `bpy.ops.export_scene.vrm`. Otherwise constructs the full Blender scene
    (22-bone Armature, Body + Head meshes, 2 Principled BSDF materials, 18 shape
    keys) and emits the deterministic VRM 1.0 binary compiler output to `out_vrm`.
    """
    try:
        import bpy  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Blender `bpy` module is unavailable in standalone Python; run without --use-bpy."
        ) from exc

    bpy.ops.wm.read_factory_settings(use_empty=True)
    collection = bpy.context.scene.collection

    # 1. Build 22-bone Blender Armature in canonical VRM 1.0 T-pose
    arm_data = bpy.data.armatures.new("Sudeep_Armature")
    arm_obj = bpy.data.objects.new("Sudeep_Armature", arm_data)
    collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    # Convert glTF (+X left, +Y up, +Z front) -> Blender (+X left, -Y front, +Z up)
    def _to_blender(v: Vec3) -> Vec3:
        return (v[0], -v[2], v[1])

    edit_bones: dict[str, Any] = {}
    for bname, parent_name, world_pos in HUMANOID_BONES_22:
        eb = arm_data.edit_bones.new(bname)
        head_pt = _to_blender(world_pos)
        eb.head = head_pt
        eb.tail = (head_pt[0], head_pt[1], head_pt[2] + 0.08)
        if parent_name and parent_name in edit_bones:
            eb.parent = edit_bones[parent_name]
        edit_bones[bname] = eb

    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Build Body & Head Blender meshes with Principled BSDF materials & 18 shape keys
    body_geo = build_protagonist_body(params, lod=lod)
    head_geo = build_protagonist_head(params, lod=lod)
    head_morphs = compute_head_morph_targets(head_geo)

    for mesh_name, geo, mat_name, base_hex in (
        ("Sudeep_Body", body_geo, "Body_Outfit_PBR", params.jacket_hex),
        ("Sudeep_Head", head_geo, "Head_Hair_Eyes_PBR", params.skin_hex),
    ):
        me = bpy.data.meshes.new(mesh_name)
        verts = [_to_blender(p) for p in geo.positions]
        faces = [
            (geo.indices[i], geo.indices[i + 1], geo.indices[i + 2])
            for i in range(0, len(geo.indices), 3)
        ]
        me.from_pydata(verts, [], faces)
        me.update()

        mat = bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            r, g, b = _hex_to_rgb(base_hex)
            bsdf.inputs["Base Color"].default_value = (r / 255.0, g / 255.0, b / 255.0, 1.0)
        me.materials.append(mat)

        obj = bpy.data.objects.new(mesh_name, me)
        collection.objects.link(obj)
        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", type="ARMATURE")
        mod.object = arm_obj

        # Vertex groups for 22 bones
        vgroups = [obj.vertex_groups.new(name=bn) for bn, _, _ in HUMANOID_BONES_22]
        for v_idx, (j4, w4) in enumerate(zip(geo.joints, geo.weights)):
            for j, w in zip(j4, w4):
                if w > 1e-5:
                    vgroups[j].add([v_idx], float(w), "REPLACE")

        if mesh_name == "Sudeep_Head":
            obj.shape_key_add(name="Basis", from_mix=False)
            for preset in VRM_PRESET_EXPRESSIONS_18:
                sk = obj.shape_key_add(name=preset, from_mix=False)
                deltas = head_morphs[preset]
                for v_idx, (p, d) in enumerate(zip(geo.positions, deltas)):
                    sk.data[v_idx].co = _to_blender((p[0] + d[0], p[1] + d[1], p[2] + d[2]))

    out_vrm.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(bpy.ops.export_scene, "vrm"):
        bpy.ops.export_scene.vrm(filepath=str(out_vrm))
    else:
        out_vrm.write_bytes(compile_sudeep_vrm_bytes(params=params, lod=lod))
    return out_vrm


# ---------------------------------------------------------------------------
# Licence Manifest Writer & CLI
# ---------------------------------------------------------------------------


def write_licence_manifest(vrm_path: Path, manifest_path: Path) -> dict[str, Any]:
    """Write `apps/world/tools/blender/sudeep/licences.json` with exact SHA-256."""
    raw = vrm_path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    entry: dict[str, Any] = {
        "path": "avatars/sudeep.vrm",
        "title": "Sudeep Protagonist Avatar (VRM 1.0, stylized GTA-realism, Pipeline B+E)",
        "author": "Sudeep (procedural VRM 1.0 compiler in Sudeep-DigitalTwin)",
        "licence": "Owner-Authored",
        "source_url": SOURCE_REL_PATH,
        "licence_evidence": (
            "100% owner-authored procedural geometry, baked textures, 22-bone VRM 1.0 humanoid rig, "
            "and 18 facial expression morph targets generated locally by build_sudeep_blender.py "
            "(no third-party copyrighted meshes or cloud-uploaded photos; AGENTS.md R15, R16, R19)."
        ),
        "modifications": (
            "Generated deterministically from art-bible.json defaults (and optional local photo fit); "
            "2 PBR materials, 22 VRM humanoid bones, 18 preset expressions."
        ),
        "sha256": sha256,
        "bytes": len(raw),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps([entry], indent=2) + "\n", encoding="utf-8")
    return entry


def build_sudeep_vrm(
    out_vrm: Path = DEFAULT_OUT_VRM,
    licences_path: Path | None = DEFAULT_LICENCES_PATH,
    params: LikenessParams | None = None,
    lod: str = "lod0",
    use_bpy: bool = False,
) -> tuple[Path, dict[str, Any] | None]:
    """Build `sudeep.vrm` and optionally update `licences.json`."""
    cfg = params if params is not None else fit_from_photos()
    out_vrm.parent.mkdir(parents=True, exist_ok=True)
    if use_bpy:
        build_with_bpy(out_vrm, cfg, lod=lod)
    else:
        data = compile_sudeep_vrm_bytes(params=cfg, lod=lod)
        out_vrm.write_bytes(data)

    manifest_entry = None
    if licences_path is not None:
        manifest_entry = write_licence_manifest(out_vrm, licences_path)
    return out_vrm, manifest_entry


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build Sudeep's VRM 1.0 protagonist avatar (apps/world/public/avatars/sudeep.vrm)."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT_VRM,
        help="Output .vrm binary path (default: apps/world/public/avatars/sudeep.vrm).",
    )
    parser.add_argument(
        "--licences",
        type=Path,
        default=DEFAULT_LICENCES_PATH,
        help="Licence manifest JSON output path (default: apps/world/tools/blender/sudeep/licences.json).",
    )
    parser.add_argument(
        "--params",
        type=Path,
        default=None,
        help="Optional fitted parameters JSON from fit_photos.py.",
    )
    parser.add_argument(
        "--lod",
        choices=("lod0", "standard", "lod1"),
        default="lod0",
        help="Target LOD detail tier (default: lod0).",
    )
    parser.add_argument(
        "--use-bpy",
        action="store_true",
        help="Build scene inside Blender bpy (requires running via Blender Python).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    # Support Blender CLI invocation where script args follow `--`
    raw_argv = list(argv) if argv is not None else sys.argv[1:]
    if "--" in raw_argv:
        raw_argv = raw_argv[raw_argv.index("--") + 1 :]
    args = parse_args(raw_argv)

    params: LikenessParams | None = None
    if args.params is not None:
        loaded = json.loads(args.params.read_text(encoding="utf-8"))
        params = LikenessParams(**{k: v for k, v in loaded.items() if k in LikenessParams.__dataclass_fields__})

    out_path, entry = build_sudeep_vrm(
        out_vrm=args.out,
        licences_path=args.licences,
        params=params,
        lod=args.lod,
        use_bpy=args.use_bpy,
    )
    sha = entry["sha256"][:12] if entry else "n/a"
    print(f"Built {out_path.name}: {out_path.stat().st_size:,} bytes (sha256:{sha}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
