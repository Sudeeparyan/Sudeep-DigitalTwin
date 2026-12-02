#!/usr/bin/env python3
"""Procedural 5 Hero AI Robot glTF 2.0 (.glb) rig builder (SDT-BLD-001).

Builds 5 distinct, stylized, non-human Hero AI Robot rigs (`AGENTS.md` R14 & R15)
as clean, watertight, UV-mapped, normal-computed, skinned glTF 2.0 binary (.glb)
assets with embedded baked PBR albedo + emissive atlases (1 PBR material = 1 draw
call per robot), 6 articulated joint sub-nodes (`body`, `head_visor`, `left_arm`,
`right_arm`, `beacon`, `hover_ring`), and 5 embedded telemetry state animations
(`idle`, `working`, `review`, `done`, `paused`):

  1. jarvis-prime.glb — Floating sleek orbital core + twin halo rings + glowing cyan optic eye
  2. opus-01.glb      — Heavy bipedal architect mech + broad armored chassis + violet visor bar
  3. gemini-scout.glb — Tri-wing aerial research drone + dual scanner lenses + amber thruster
  4. sonnet-unit.glb  — Agile wheeled/legged courier bot + emerald visor + dispatch antenna
  5. librarian-l5.glb — Tall floating archive obelisk-droid + indigo holo-rings + scroll projectors

Runs standalone with zero external dependencies (Python stdlib struct + json +
math + zlib), and also exposes an optional Blender `bpy` export entrypoint
(`--use-bpy` / `export_with_bpy`) when executed inside Blender.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

# ---------------------------------------------------------------------------
# Constants (glTF 2.0 binary specification & repository budgets)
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

ATLAS_SIZE = 128
ATLAS_MARGIN = 2.0 / ATLAS_SIZE  # 2 px inset margin prevents mipmap bleed

TASK_ID = "SDT-BLD-001"
GENERATOR_TAG = "Sudeep-DigitalTwin build_robots.py (SDT-BLD-001)"
SOURCE_REL_PATH = "apps/world/tools/blender/robots/build_robots.py"
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[3] / "public" / "models" / "robots"

# Canonical articulated sub-node / joint slots (all 6 present on every hero robot)
JOINT_NAMES: tuple[str, ...] = (
    "body",
    "head_visor",
    "left_arm",
    "right_arm",
    "beacon",
    "hover_ring",
)
JOINT_BODY = 0
JOINT_HEAD_VISOR = 1
JOINT_LEFT_ARM = 2
JOINT_RIGHT_ARM = 3
JOINT_BEACON = 4
JOINT_HOVER_RING = 5

ANIMATION_STATES: tuple[str, ...] = (
    "idle",
    "working",
    "review",
    "done",
    "paused",
)

# Atlas tile coordinates (col, row) in a 2x2 tile grid
TILE_HULL = (0, 0)    # Primary chassis armor / ceramic shell (non-emissive)
TILE_TRIM = (1, 0)    # Secondary metallic frame / joints (non-emissive)
TILE_GLOW_A = (0, 1)  # Primary optic / visor / holo emissive
TILE_GLOW_B = (1, 1)  # Secondary thruster / beacon / accent emissive

Vec3 = tuple[float, float, float]
Vec2 = tuple[float, float]
Quat = tuple[float, float, float, float]
RGBA = tuple[int, int, int, int]


# ---------------------------------------------------------------------------
# Vector, quaternion & Euler transform math helpers
# ---------------------------------------------------------------------------

def _v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(v: Vec3) -> Vec3:
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-12:
        return (0.0, 1.0, 0.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def _rotate_xyz(v: Vec3, rx: float, ry: float, rz: float) -> Vec3:
    x, y, z = v
    if rx != 0.0:
        cx, sx = math.cos(rx), math.sin(rx)
        y, z = y * cx - z * sx, y * sx + z * cx
    if ry != 0.0:
        cy, sy = math.cos(ry), math.sin(ry)
        x, z = x * cy + z * sy, -x * sy + z * cy
    if rz != 0.0:
        cz, sz = math.cos(rz), math.sin(rz)
        x, y = x * cz - y * sz, x * sz + y * cz
    return (x, y, z)


def _xform_point(p: Vec3, offset: Vec3, rx: float, ry: float, rz: float) -> Vec3:
    rp = _rotate_xyz(p, rx, ry, rz)
    return (rp[0] + offset[0], rp[1] + offset[1], rp[2] + offset[2])


def _euler_to_quat(rx: float, ry: float, rz: float) -> Quat:
    """Convert XYZ intrinsic Euler radians to a normalized glTF quaternion (x, y, z, w)."""
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)
    qx = sx * cy * cz - cx * sy * sz
    qy = cx * sy * cz + sx * cy * sz
    qz = cx * cy * sz - sx * sy * cz
    qw = cx * cy * cz + sx * sy * sz
    mag = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if mag < 1e-12:
        return (0.0, 0.0, 0.0, 1.0)
    return (qx / mag, qy / mag, qz / mag, qw / mag)


def _atlas_uv(tile: tuple[int, int], u: float, v: float) -> Vec2:
    col, row = tile
    u0 = col * 0.5 + ATLAS_MARGIN
    u1 = (col + 1) * 0.5 - ATLAS_MARGIN
    v0 = row * 0.5 + ATLAS_MARGIN
    v1 = (row + 1) * 0.5 - ATLAS_MARGIN
    uc = min(1.0, max(0.0, u))
    vc = min(1.0, max(0.0, v))
    return (u0 + (u1 - u0) * uc, v0 + (v1 - v0) * vc)


# ---------------------------------------------------------------------------
# Procedural baked PNG atlas encoder (stdlib zlib + struct only)
# ---------------------------------------------------------------------------

def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(data, crc) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def encode_rgba_png(width: int, height: int, pixels: Sequence[RGBA]) -> bytes:
    """Encode an 8-bit RGBA PNG deterministically using stdlib zlib + struct."""
    assert len(pixels) == width * height
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # PNG filter type 0 (None)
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


def _clamp_byte(v: float) -> int:
    return max(0, min(255, int(round(v))))


def _tint(rgb: tuple[int, int, int], factor: float) -> RGBA:
    return (
        _clamp_byte(rgb[0] * factor),
        _clamp_byte(rgb[1] * factor),
        _clamp_byte(rgb[2] * factor),
        255,
    )


@dataclass(frozen=True)
class RobotPalette:
    hull: tuple[int, int, int]
    trim: tuple[int, int, int]
    glow_a: tuple[int, int, int]
    glow_b: tuple[int, int, int]
    emissive_a_scale: float = 0.84
    emissive_b_scale: float = 0.78


def build_baked_atlases(palette: RobotPalette, size: int = ATLAS_SIZE) -> tuple[bytes, bytes]:
    """Generate deterministic 2x2 baked albedo and emissive RGBA PNG atlases."""
    half = size // 2
    albedo: list[RGBA] = [(0, 0, 0, 255)] * (size * size)
    emissive: list[RGBA] = [(0, 0, 0, 255)] * (size * size)

    for y in range(size):
        tile_row = 0 if y < half else 1
        ly = y % half
        for x in range(size):
            tile_col = 0 if x < half else 1
            lx = x % half
            idx = y * size + x
            border = min(lx, ly, half - 1 - lx, half - 1 - ly)

            if (tile_col, tile_row) == TILE_HULL:
                # Brushed armored chassis plate with crisp panel seams and edge bevel
                f = 1.0
                if border < 3:
                    f = 0.78
                elif ly in (half // 2 - 1, half // 2):
                    f = 0.86
                elif (lx + ly) % 16 == 0:
                    f = 1.05
                albedo[idx] = _tint(palette.hull, f)
                emissive[idx] = (0, 0, 0, 255)

            elif (tile_col, tile_row) == TILE_TRIM:
                # Mechanical frame alloy with subtle directional sheen
                sheen = 0.94 + 0.12 * math.sin((lx / max(1, half - 1)) * math.pi)
                if border < 2:
                    sheen *= 0.80
                elif lx % 8 == 0:
                    sheen *= 0.92
                albedo[idx] = _tint(palette.trim, sheen)
                emissive[idx] = (0, 0, 0, 255)

            elif (tile_col, tile_row) == TILE_GLOW_A:
                # Primary optic / visor / holo-ring luminous band with fine scanlines
                scan = 0.92 if (ly % 4 == 0) else 1.05
                if border < 2:
                    scan *= 0.84
                albedo[idx] = _tint(palette.glow_a, scan)
                emissive[idx] = _tint(palette.glow_a, scan * palette.emissive_a_scale)

            else:
                # Secondary thruster / beacon / scroll projector telemetry glow
                grid = 0.90 if (lx % 8 == 0 or ly % 8 == 0) else 1.05
                if border < 2:
                    grid *= 0.82
                albedo[idx] = _tint(palette.glow_b, grid)
                emissive[idx] = _tint(palette.glow_b, grid * palette.emissive_b_scale)

    return encode_rgba_png(size, size, albedo), encode_rgba_png(size, size, emissive)


# ---------------------------------------------------------------------------
# Watertight skinned 3D robot mesh builder
# ---------------------------------------------------------------------------

class RobotMeshBuilder:
    """Accumulates watertight closed-manifold robotic parts bound to articulated joints."""

    def __init__(self) -> None:
        self.positions: list[Vec3] = []
        self.normals: list[Vec3] = []
        self.uvs: list[Vec2] = []
        self.joints: list[int] = []
        self.indices: list[int] = []

    def _push_vertex(self, pos: Vec3, normal: Vec3, uv: Vec2, joint: int) -> int:
        assert 0 <= joint < len(JOINT_NAMES)
        idx = len(self.positions)
        self.positions.append(pos)
        self.normals.append(normal)
        self.uvs.append(uv)
        self.joints.append(joint)
        return idx

    def add_polygon(
        self,
        pts: Sequence[Vec3],
        tile: tuple[int, int],
        joint: int,
        uvs: Sequence[Vec2] | None = None,
        normals: Sequence[Vec3] | None = None,
    ) -> None:
        """Add a convex CCW polygon face bound to `joint` with unit normals."""
        n_pts = len(pts)
        assert n_pts >= 3
        if normals is None:
            e1 = _v_sub(pts[1], pts[0])
            e2 = _v_sub(pts[2], pts[0])
            face_n = _v_norm(_v_cross(e1, e2))
            v_normals = [face_n] * n_pts
        else:
            v_normals = [_v_norm(n) for n in normals]

        if uvs is None:
            if n_pts == 4:
                raw_uvs: list[Vec2] = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
            elif n_pts == 3:
                raw_uvs = [(0.0, 1.0), (1.0, 1.0), (0.5, 0.0)]
            else:
                raw_uvs = [
                    (
                        0.5 + 0.45 * math.cos(2.0 * math.pi * i / n_pts),
                        0.5 + 0.45 * math.sin(2.0 * math.pi * i / n_pts),
                    )
                    for i in range(n_pts)
                ]
        else:
            raw_uvs = list(uvs)

        base = len(self.positions)
        for p, n, (u, v) in zip(pts, v_normals, raw_uvs):
            self._push_vertex(p, n, _atlas_uv(tile, u, v), joint)

        for i in range(1, n_pts - 1):
            self.indices.extend((base, base + i, base + i + 1))

    def add_box(
        self,
        cx: float,
        cy: float,
        cz: float,
        sx: float,
        sy: float,
        sz: float,
        tile: tuple[int, int],
        joint: int,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
    ) -> None:
        """Add a watertight box centered at (cx, cy, cz) bound to `joint`."""
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        offset = (cx, cy, cz)
        local = [
            (-hx, -hy, hz),   # 0: front-bottom-left
            (hx, -hy, hz),    # 1: front-bottom-right
            (hx, hy, hz),     # 2: front-top-right
            (-hx, hy, hz),    # 3: front-top-left
            (-hx, -hy, -hz),  # 4: back-bottom-left
            (hx, -hy, -hz),   # 5: back-bottom-right
            (hx, hy, -hz),    # 6: back-top-right
            (-hx, hy, -hz),   # 7: back-top-left
        ]
        c = [_xform_point(p, offset, rx, ry, rz) for p in local]
        faces = (
            (c[0], c[1], c[2], c[3]),  # +Z
            (c[5], c[4], c[7], c[6]),  # -Z
            (c[1], c[5], c[6], c[2]),  # +X
            (c[4], c[0], c[3], c[7]),  # -X
            (c[3], c[2], c[6], c[7]),  # +Y
            (c[4], c[5], c[1], c[0]),  # -Y
        )
        for face in faces:
            self.add_polygon(face, tile, joint)

    def add_frustum(
        self,
        cx: float,
        y0: float,
        cz: float,
        r_bottom: float,
        r_top: float,
        height: float,
        sides: int,
        tile: tuple[int, int],
        joint: int,
        angle_offset: float = 0.0,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
        smooth_sides: bool = False,
        scale_z: float = 1.0,
    ) -> None:
        """Add a watertight regular frustum, prism, cylinder, or pyramid."""
        assert sides >= 3
        assert height > 0.0
        assert r_bottom > 0.0 or r_top > 0.0

        mid_y = y0 + height * 0.5
        offset = (cx, mid_y, cz)
        hy = height * 0.5

        def ring(r: float, y_local: float) -> list[Vec3]:
            pts: list[Vec3] = []
            for i in range(sides):
                ang = angle_offset + 2.0 * math.pi * i / sides
                p = (r * math.cos(ang), y_local, -r * math.sin(ang) * scale_z)
                pts.append(_xform_point(p, offset, rx, ry, rz))
            return pts

        def ring_normals() -> list[Vec3]:
            dr = r_bottom - r_top
            out: list[Vec3] = []
            for i in range(sides):
                ang = angle_offset + 2.0 * math.pi * i / sides
                nx = math.cos(ang) * height
                nz = (-math.sin(ang) / max(1e-6, scale_z)) * height
                ny = dr
                out.append(_v_norm(_rotate_xyz((nx, ny, nz), rx, ry, rz)))
            return out

        bottom_apex = _xform_point((0.0, -hy, 0.0), offset, rx, ry, rz)
        top_apex = _xform_point((0.0, hy, 0.0), offset, rx, ry, rz)
        b_ring = ring(r_bottom, -hy) if r_bottom > 0.0 else []
        t_ring = ring(r_top, hy) if r_top > 0.0 else []
        s_norms = ring_normals() if smooth_sides else []

        if r_bottom > 0.0 and r_top > 0.0:
            for i in range(sides):
                j = (i + 1) % sides
                u0 = i / sides
                u1 = (i + 1) / sides
                quad = (b_ring[i], b_ring[j], t_ring[j], t_ring[i])
                uvs = ((u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0))
                ns = (s_norms[i], s_norms[j], s_norms[j], s_norms[i]) if smooth_sides else None
                self.add_polygon(quad, tile, joint, uvs=uvs, normals=ns)
            self.add_polygon(t_ring, tile, joint)
            self.add_polygon(list(reversed(b_ring)), tile, joint)
        elif r_bottom > 0.0:
            for i in range(sides):
                j = (i + 1) % sides
                self.add_polygon(
                    (b_ring[i], b_ring[j], top_apex),
                    tile,
                    joint,
                    uvs=((i / sides, 1.0), ((i + 1) / sides, 1.0), ((i + 0.5) / sides, 0.0)),
                )
            self.add_polygon(list(reversed(b_ring)), tile, joint)
        else:
            for i in range(sides):
                j = (i + 1) % sides
                self.add_polygon(
                    (bottom_apex, t_ring[j], t_ring[i]),
                    tile,
                    joint,
                    uvs=(((i + 0.5) / sides, 1.0), ((i + 1) / sides, 0.0), (i / sides, 0.0)),
                )
            self.add_polygon(t_ring, tile, joint)

    def add_ellipsoid(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx_rad: float,
        ry_rad: float,
        rz_rad: float,
        lat_seg: int,
        lon_seg: int,
        tile: tuple[int, int],
        joint: int,
        rot_x: float = 0.0,
        rot_y: float = 0.0,
        rot_z: float = 0.0,
        smooth: bool = True,
    ) -> None:
        """Add a watertight UV ellipsoid / sphere centered at (cx, cy, cz)."""
        assert lat_seg >= 3 and lon_seg >= 4
        offset = (cx, cy, cz)
        top_p = _xform_point((0.0, ry_rad, 0.0), offset, rot_x, rot_y, rot_z)
        top_n = _v_norm(_rotate_xyz((0.0, 1.0, 0.0), rot_x, rot_y, rot_z))
        bot_p = _xform_point((0.0, -ry_rad, 0.0), offset, rot_x, rot_y, rot_z)
        bot_n = _v_norm(_rotate_xyz((0.0, -1.0, 0.0), rot_x, rot_y, rot_z))

        rings_p: list[list[Vec3]] = []
        rings_n: list[list[Vec3]] = []
        for r in range(1, lat_seg):
            phi = math.pi * r / lat_seg
            sp, cp = math.sin(phi), math.cos(phi)
            rp: list[Vec3] = []
            rn: list[Vec3] = []
            for j in range(lon_seg):
                ang = 2.0 * math.pi * j / lon_seg
                ca, sa = math.cos(ang), math.sin(ang)
                local_p = (rx_rad * sp * ca, ry_rad * cp, -rz_rad * sp * sa)
                local_n = (
                    (sp * ca) / max(1e-6, rx_rad),
                    cp / max(1e-6, ry_rad),
                    (-sp * sa) / max(1e-6, rz_rad),
                )
                rp.append(_xform_point(local_p, offset, rot_x, rot_y, rot_z))
                rn.append(_v_norm(_rotate_xyz(local_n, rot_x, rot_y, rot_z)))
            rings_p.append(rp)
            rings_n.append(rn)

        # Top pole cap
        v_top = 1.0 / lat_seg
        for j in range(lon_seg):
            nj = (j + 1) % lon_seg
            u0, u1 = j / lon_seg, (j + 1) / lon_seg
            ns = (rings_n[0][j], rings_n[0][nj], top_n) if smooth else None
            self.add_polygon(
                (rings_p[0][j], rings_p[0][nj], top_p),
                tile,
                joint,
                uvs=((u0, v_top), (u1, v_top), ((u0 + u1) * 0.5, 0.0)),
                normals=ns,
            )

        # Middle latitude bands
        for r in range(len(rings_p) - 1):
            v0 = (r + 1) / lat_seg
            v1 = (r + 2) / lat_seg
            for j in range(lon_seg):
                nj = (j + 1) % lon_seg
                u0, u1 = j / lon_seg, (j + 1) / lon_seg
                quad = (rings_p[r + 1][j], rings_p[r + 1][nj], rings_p[r][nj], rings_p[r][j])
                ns = (
                    (rings_n[r + 1][j], rings_n[r + 1][nj], rings_n[r][nj], rings_n[r][j])
                    if smooth
                    else None
                )
                self.add_polygon(quad, tile, joint, uvs=((u0, v1), (u1, v1), (u1, v0), (u0, v0)), normals=ns)

        # Bottom pole cap
        v_bot = (lat_seg - 1) / lat_seg
        last_p = rings_p[-1]
        last_n = rings_n[-1]
        for j in range(lon_seg):
            nj = (j + 1) % lon_seg
            u0, u1 = j / lon_seg, (j + 1) / lon_seg
            ns = (bot_n, last_n[nj], last_n[j]) if smooth else None
            self.add_polygon(
                (bot_p, last_p[nj], last_p[j]),
                tile,
                joint,
                uvs=(((u0 + u1) * 0.5, 1.0), (u1, v_bot), (u0, v_bot)),
                normals=ns,
            )

    def add_torus(
        self,
        cx: float,
        cy: float,
        cz: float,
        major_r: float,
        minor_r: float,
        major_seg: int,
        minor_seg: int,
        tile: tuple[int, int],
        joint: int,
        plane: str = "xz",
        minor_scale_depth: float = 1.0,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
        smooth: bool = True,
    ) -> None:
        """Add a watertight closed torus ring with optional Euler orientation."""
        assert major_seg >= 6 and minor_seg >= 4
        assert plane in ("xy", "xz")
        offset = (cx, cy, cz)

        def sample(u: float, v: float) -> tuple[Vec3, Vec3]:
            cu, su = math.cos(u), math.sin(u)
            cv, sv = math.cos(v), math.sin(v)
            r_tot = major_r + minor_r * cv
            d_off = minor_r * minor_scale_depth * sv
            if plane == "xy":
                local_p = (r_tot * cu, r_tot * su, d_off)
                local_n = (cv * cu, cv * su, sv / max(1e-6, minor_scale_depth))
            else:
                local_p = (r_tot * cu, d_off, -r_tot * su)
                local_n = (cv * cu, sv / max(1e-6, minor_scale_depth), -cv * su)
            return (
                _xform_point(local_p, offset, rx, ry, rz),
                _v_norm(_rotate_xyz(local_n, rx, ry, rz)),
            )

        grid_p: list[list[Vec3]] = []
        grid_n: list[list[Vec3]] = []
        for i in range(major_seg):
            u = 2.0 * math.pi * i / major_seg
            row_p: list[Vec3] = []
            row_n: list[Vec3] = []
            for j in range(minor_seg):
                v = 2.0 * math.pi * j / minor_seg
                p, n = sample(u, v)
                row_p.append(p)
                row_n.append(n)
            grid_p.append(row_p)
            grid_n.append(row_n)

        for i in range(major_seg):
            ni = (i + 1) % major_seg
            u0, u1 = i / major_seg, (i + 1) / major_seg
            for j in range(minor_seg):
                nj = (j + 1) % minor_seg
                v0, v1 = j / minor_seg, (j + 1) / minor_seg
                if plane == "xy":
                    quad = (grid_p[i][j], grid_p[ni][j], grid_p[ni][nj], grid_p[i][nj])
                    ns = (grid_n[i][j], grid_n[ni][j], grid_n[ni][nj], grid_n[i][nj]) if smooth else None
                else:
                    quad = (grid_p[i][nj], grid_p[ni][nj], grid_p[ni][j], grid_p[i][j])
                    ns = (grid_n[i][nj], grid_n[ni][nj], grid_n[ni][j], grid_n[i][j]) if smooth else None
                uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
                self.add_polygon(quad, tile, joint, uvs=uvs, normals=ns)

    def bounds(self) -> tuple[Vec3, Vec3]:
        assert self.positions, "mesh has no vertices"
        xs = [p[0] for p in self.positions]
        ys = [p[1] for p in self.positions]
        zs = [p[2] for p in self.positions]
        return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


# ---------------------------------------------------------------------------
# Five distinct non-human Hero AI Robot builders
# ---------------------------------------------------------------------------

def _build_jarvis_prime() -> RobotMeshBuilder:
    """Jarvis-Prime: floating sleek orbital core + twin halo rings + glowing cyan optic eye.

    Art-bible targets: standing_height=1.88, body_height=1.76, width=0.68, hover_clearance=0.12.
    """
    m = RobotMeshBuilder()

    # BODY (joint 0): sleek floating obsidian orbital steward torso + repulsor keel
    # Tapered lower magnetic repulsor spire resting at y_min = 0.12
    m.add_frustum(0.0, 0.12, 0.0, 0.00, 0.11, 0.34, 8, TILE_TRIM, JOINT_BODY, angle_offset=math.pi / 8)
    m.add_frustum(0.0, 0.30, 0.0, 0.085, 0.10, 0.06, 8, TILE_GLOW_A, JOINT_BODY, angle_offset=math.pi / 8)
    m.add_frustum(0.0, 0.46, 0.0, 0.11, 0.17, 0.40, 8, TILE_HULL, JOINT_BODY, angle_offset=math.pi / 8)
    # Sleek central orbital chest core + glowing arc-core chest medallion
    m.add_ellipsoid(0.0, 1.12, 0.0, 0.21, 0.28, 0.18, 8, 12, TILE_HULL, JOINT_BODY)
    m.add_frustum(0.0, 1.09, 0.17, 0.095, 0.08, 0.06, 8, TILE_TRIM, JOINT_BODY, rx=math.pi * 0.5)
    m.add_ellipsoid(0.0, 1.12, 0.20, 0.055, 0.055, 0.035, 6, 10, TILE_GLOW_A, JOINT_BODY)
    # Armored clavicle yoke & neck column
    m.add_box(0.0, 1.38, 0.0, 0.42, 0.10, 0.20, TILE_TRIM, JOINT_BODY)
    m.add_frustum(0.0, 1.43, 0.0, 0.075, 0.065, 0.12, 8, TILE_TRIM, JOINT_BODY)

    # HEAD_VISOR (joint 1): featureless obsidian cranial shell + glowing cyan optic eye + halo crest
    m.add_ellipsoid(0.0, 1.69, 0.0, 0.145, 0.18, 0.16, 8, 12, TILE_HULL, JOINT_HEAD_VISOR)
    # Top sleek telemetry ridge hitting exact standing_height = 1.88
    m.add_box(0.0, 1.84, -0.01, 0.05, 0.08, 0.22, TILE_TRIM, JOINT_HEAD_VISOR)
    # Glowing cyan optic eye lens & recessed visor strip facing +Z
    m.add_box(0.0, 1.70, 0.145, 0.20, 0.045, 0.04, TILE_GLOW_A, JOINT_HEAD_VISOR)
    m.add_ellipsoid(0.0, 1.70, 0.165, 0.048, 0.048, 0.025, 6, 10, TILE_GLOW_A, JOINT_HEAD_VISOR)

    # LEFT_ARM & RIGHT_ARM (joints 2, 3): detached floating titanium manipulators + cyan conduits
    for sx, j_arm in ((-1.0, JOINT_LEFT_ARM), (1.0, JOINT_RIGHT_ARM)):
        # Floating detached shoulder guard
        m.add_box(sx * 0.25, 1.34, 0.0, 0.10, 0.16, 0.16, TILE_HULL, j_arm, rz=sx * math.radians(-12.0))
        # Upper and lower articulated manipulator segments
        m.add_frustum(sx * 0.26, 1.00, 0.02, 0.045, 0.055, 0.28, 6, TILE_TRIM, j_arm)
        m.add_box(sx * 0.26, 0.88, 0.06, 0.08, 0.22, 0.09, TILE_HULL, j_arm, rx=math.radians(14.0))
        m.add_box(sx * 0.26, 0.88, 0.105, 0.03, 0.16, 0.025, TILE_GLOW_A, j_arm, rx=math.radians(14.0))

    # BEACON (joint 4): twin angled dorsal repulsor thruster vanes
    for sx in (-1.0, 1.0):
        m.add_box(sx * 0.12, 1.36, -0.18, 0.06, 0.42, 0.12, TILE_TRIM, JOINT_BEACON, rx=math.radians(-14.0), rz=sx * math.radians(-10.0))
        m.add_box(sx * 0.14, 1.54, -0.22, 0.035, 0.16, 0.04, TILE_GLOW_B, JOINT_BEACON, rx=math.radians(-14.0), rz=sx * math.radians(-10.0))

    # HOVER_RING (joint 5): twin counter-angled orbital halo rings spanning exact width 0.68m
    # Primary horizontal orbital halo ring (major_r=0.318 + minor_r=0.022 = 0.340 -> 0.680m wide)
    m.add_torus(0.0, 1.04, 0.0, 0.318, 0.022, 24, 6, TILE_GLOW_B, JOINT_HOVER_RING, plane="xz", rx=math.radians(16.0))
    # Secondary counter-tilted orbital halo ring
    m.add_torus(0.0, 1.04, 0.0, 0.295, 0.020, 24, 6, TILE_GLOW_A, JOINT_HOVER_RING, plane="xz", rx=math.radians(-24.0), rz=math.radians(14.0))
    return m


def _build_opus_01() -> RobotMeshBuilder:
    """Opus-01: heavy bipedal architect mech + broad armored chassis + violet visor bar.

    Art-bible targets: standing_height=2.15, body_height=2.15, width=1.28, hover_clearance=0.00.
    """
    m = RobotMeshBuilder()

    # BODY (joint 0): grounded heavy bipedal architect legs + broad chamfered mech chassis
    for sx in (-1.0, 1.0):
        # Heavy armored footpad resting cleanly at y_min = 0.00
        m.add_box(sx * 0.27, 0.08, 0.04, 0.26, 0.16, 0.40, TILE_HULL, JOINT_BODY)
        m.add_box(sx * 0.27, 0.17, 0.18, 0.18, 0.06, 0.12, TILE_TRIM, JOINT_BODY)
        # Lower hydraulic shin & piston column
        m.add_box(sx * 0.27, 0.39, -0.02, 0.20, 0.46, 0.24, TILE_TRIM, JOINT_BODY)
        m.add_box(sx * 0.27, 0.39, 0.11, 0.08, 0.38, 0.05, TILE_GLOW_B, JOINT_BODY)
        # Articulated knee guard & upper armored thigh
        m.add_box(sx * 0.27, 0.65, 0.06, 0.24, 0.14, 0.28, TILE_HULL, JOINT_BODY)
        m.add_box(sx * 0.26, 0.86, 0.0, 0.22, 0.32, 0.26, TILE_HULL, JOINT_BODY)

    # Armored hip pelvis + waist turret
    m.add_box(0.0, 1.04, 0.0, 0.68, 0.18, 0.36, TILE_TRIM, JOINT_BODY)
    # Broad chamfered trapezoidal armored mech torso (y: 1.13..1.78)
    m.add_frustum(0.0, 1.13, 0.0, 0.34, 0.48, 0.65, 6, TILE_HULL, JOINT_BODY, scale_z=0.68)
    # Heavy front chest blast plates & brushed-gold architect reactor core
    m.add_box(0.0, 1.48, 0.24, 0.64, 0.38, 0.14, TILE_HULL, JOINT_BODY)
    m.add_box(0.0, 1.48, 0.32, 0.32, 0.14, 0.04, TILE_GLOW_B, JOINT_BODY)
    m.add_box(0.0, 1.72, 0.0, 0.84, 0.14, 0.44, TILE_TRIM, JOINT_BODY)

    # HEAD_VISOR (joint 1): angular brow cowl + vivid violet visor bar
    m.add_box(0.0, 1.88, 0.02, 0.40, 0.24, 0.34, TILE_HULL, JOINT_HEAD_VISOR)
    m.add_box(0.0, 1.98, 0.05, 0.44, 0.08, 0.38, TILE_TRIM, JOINT_HEAD_VISOR)
    # Recessed horizontal violet scanner visor bar (prompt spec)
    m.add_box(0.0, 1.88, 0.19, 0.34, 0.08, 0.04, TILE_GLOW_A, JOINT_HEAD_VISOR)

    # LEFT_ARM & RIGHT_ARM (joints 2, 3): broad armored pauldrons spanning exact width 1.28m + manipulators
    for sx, j_arm in ((-1.0, JOINT_LEFT_ARM), (1.0, JOINT_RIGHT_ARM)):
        # Broad chamfered armored pauldron reaching x = +/- 0.64 (total width = 1.28m)
        m.add_box(sx * 0.51, 1.62, 0.0, 0.26, 0.28, 0.42, TILE_HULL, j_arm)
        m.add_box(sx * 0.56, 1.74, 0.0, 0.16, 0.06, 0.36, TILE_GLOW_B, j_arm)
        # Upper hydraulic arm & heavy architect forearm gauntlet
        m.add_box(sx * 0.52, 1.32, 0.0, 0.16, 0.34, 0.20, TILE_TRIM, j_arm)
        m.add_box(sx * 0.52, 1.00, 0.06, 0.20, 0.34, 0.24, TILE_HULL, j_arm)
        m.add_box(sx * 0.52, 1.00, 0.185, 0.06, 0.24, 0.03, TILE_GLOW_A, j_arm)
        # Twin articulated gripper pincers
        m.add_box(sx * 0.47, 0.78, 0.08, 0.05, 0.14, 0.10, TILE_TRIM, j_arm)
        m.add_box(sx * 0.57, 0.78, 0.08, 0.05, 0.14, 0.10, TILE_TRIM, j_arm)

    # BEACON (joint 4): dual shoulder blueprint projector pylons hitting exact standing_height = 2.15 + heatsink
    for sx in (-1.0, 1.0):
        m.add_box(sx * 0.34, 1.94, -0.16, 0.10, 0.32, 0.14, TILE_TRIM, JOINT_BEACON)
        m.add_frustum(sx * 0.34, 2.09, -0.16, 0.055, 0.04, 0.06, 6, TILE_GLOW_B, JOINT_BEACON)
    # Dorsal thermal heatsink fins
    for i in (-1, 0, 1):
        m.add_box(i * 0.14, 1.54, -0.28, 0.06, 0.42, 0.16, TILE_TRIM, JOINT_BEACON)

    # HOVER_RING (joint 5): waist architectural telemetry calibration ring
    m.add_torus(0.0, 1.12, 0.0, 0.42, 0.024, 20, 6, TILE_GLOW_A, JOINT_HOVER_RING, plane="xz")
    return m


def _build_gemini_scout() -> RobotMeshBuilder:
    """Gemini-Scout: tri-wing aerial research drone + dual scanner lenses + amber thruster.

    Art-bible targets: standing_height=1.93, body_height=0.98, width=0.94, hover_clearance=0.95.
    """
    m = RobotMeshBuilder()

    # BODY (joint 0): pearlescent streamlined spherical aerial research core
    m.add_ellipsoid(0.0, 1.38, 0.0, 0.23, 0.21, 0.27, 8, 12, TILE_HULL, JOINT_BODY)
    # Dark carbon armored collar bands
    m.add_torus(0.0, 1.38, 0.0, 0.235, 0.025, 16, 6, TILE_TRIM, JOINT_BODY, plane="xz")
    m.add_box(0.0, 1.38, -0.18, 0.22, 0.18, 0.18, TILE_TRIM, JOINT_BODY)

    # HEAD_VISOR (joint 1): forward dual optical scanner lenses
    m.add_box(0.0, 1.40, 0.22, 0.28, 0.14, 0.10, TILE_TRIM, JOINT_HEAD_VISOR)
    for sx in (-1.0, 1.0):
        # Twin shuttered scanner barrels + glowing cobalt optical glass discs
        m.add_frustum(sx * 0.085, 1.355, 0.27, 0.062, 0.056, 0.09, 10, TILE_HULL, JOINT_HEAD_VISOR, rx=math.pi * 0.5)
        m.add_frustum(sx * 0.085, 1.385, 0.315, 0.046, 0.042, 0.03, 10, TILE_GLOW_A, JOINT_HEAD_VISOR, rx=math.pi * 0.5)

    # LEFT_ARM & RIGHT_ARM (joints 2, 3): swept left & right tri-wing blades spanning exact width 0.94m
    for sx, j_wing in ((-1.0, JOINT_LEFT_ARM), (1.0, JOINT_RIGHT_ARM)):
        # Wing root strut
        m.add_box(sx * 0.27, 1.35, -0.02, 0.14, 0.06, 0.18, TILE_TRIM, j_wing)
        # Main aerodynamic swept wing blade reaching x = +/- 0.45
        m.add_box(sx * 0.36, 1.29, -0.04, 0.22, 0.045, 0.24, TILE_HULL, j_wing, rz=sx * math.radians(-18.0))
        # Wingtip sensor pod reaching exact x = +/- 0.47 (total width = 0.94m)
        m.add_box(sx * 0.455, 1.24, -0.04, 0.03, 0.07, 0.20, TILE_GLOW_A, j_wing)

    # BEACON (joint 4): third dorsal vertical tri-wing fin reaching exact standing_height = 1.93
    m.add_box(0.0, 1.66, -0.06, 0.055, 0.34, 0.22, TILE_HULL, JOINT_BEACON, rx=math.radians(-10.0))
    m.add_box(0.0, 1.85, -0.10, 0.04, 0.16, 0.12, TILE_TRIM, JOINT_BEACON)
    m.add_frustum(0.0, 1.85, -0.10, 0.032, 0.015, 0.08, 6, TILE_GLOW_A, JOINT_BEACON)

    # HOVER_RING (joint 5): ventral amber vector thruster + gyroscopic stabilizer ring at y_min = 0.95
    m.add_frustum(0.0, 1.07, 0.0, 0.11, 0.15, 0.12, 10, TILE_TRIM, JOINT_HOVER_RING)
    # Glowing amber thruster plume cone reaching exact hover_clearance = 0.95
    m.add_frustum(0.0, 0.95, 0.0, 0.00, 0.09, 0.12, 10, TILE_GLOW_B, JOINT_HOVER_RING)
    # Horizontal gyroscopic thruster stabilization ring
    m.add_torus(0.0, 1.13, 0.0, 0.29, 0.022, 20, 6, TILE_GLOW_B, JOINT_HOVER_RING, plane="xz")
    return m


def _build_sonnet_unit() -> RobotMeshBuilder:
    """Sonnet-Unit: agile wheeled/legged courier bot + emerald visor + dispatch antenna.

    Art-bible targets: standing_height=1.42, body_height=1.42, width=0.62, hover_clearance=0.00.
    """
    m = RobotMeshBuilder()

    # BODY (joint 0): agile reverse-joint runner legs + sleek tapered silver courier frame
    for sx in (-1.0, 1.0):
        # Reverse-joint lower shin & upper thigh linking wheel hubs (y=0.14) to hip (y=0.58)
        m.add_box(sx * 0.15, 0.28, -0.03, 0.07, 0.24, 0.09, TILE_TRIM, JOINT_BODY, rx=math.radians(-14.0))
        m.add_box(sx * 0.14, 0.47, 0.02, 0.08, 0.22, 0.10, TILE_HULL, JOINT_BODY, rx=math.radians(16.0))
    # Hip bridge + forward-canting tapered alloy torso
    m.add_box(0.0, 0.58, 0.0, 0.32, 0.10, 0.18, TILE_TRIM, JOINT_BODY)
    m.add_frustum(0.0, 0.62, 0.0, 0.15, 0.19, 0.34, 6, TILE_HULL, JOINT_BODY, scale_z=0.72)
    # Chest emerald status bar & compact dorsal sprint micro-thrusters
    m.add_box(0.0, 0.80, 0.14, 0.16, 0.05, 0.03, TILE_GLOW_A, JOINT_BODY)
    for sx in (-1.0, 1.0):
        m.add_frustum(sx * 0.09, 0.70, -0.14, 0.04, 0.05, 0.18, 8, TILE_TRIM, JOINT_BODY, rx=math.radians(18.0))

    # HEAD_VISOR (joint 1): chamfered monitor head + crisp glowing emerald visor
    m.add_frustum(0.0, 0.96, 0.0, 0.055, 0.05, 0.07, 8, TILE_TRIM, JOINT_HEAD_VISOR)
    m.add_box(0.0, 1.12, 0.01, 0.28, 0.22, 0.24, TILE_HULL, JOINT_HEAD_VISOR)
    m.add_box(0.0, 1.12, 0.125, 0.24, 0.14, 0.03, TILE_TRIM, JOINT_HEAD_VISOR)
    # Crisp glowing emerald LED faceplate visor
    m.add_box(0.0, 1.12, 0.145, 0.20, 0.10, 0.025, TILE_GLOW_A, JOINT_HEAD_VISOR)

    # LEFT_ARM & RIGHT_ARM (joints 2, 3): agile courier forearms spanning exact width 0.62m
    for sx, j_arm in ((-1.0, JOINT_LEFT_ARM), (1.0, JOINT_RIGHT_ARM)):
        m.add_box(sx * 0.23, 0.88, 0.0, 0.09, 0.11, 0.12, TILE_TRIM, j_arm)
        m.add_box(sx * 0.26, 0.72, 0.04, 0.075, 0.24, 0.085, TILE_HULL, j_arm, rx=math.radians(18.0))
        # Outer scan-emitter cuff reaching exact x = +/- 0.31 (total width = 0.62m)
        m.add_box(sx * 0.295, 0.64, 0.09, 0.03, 0.09, 0.07, TILE_GLOW_B, j_arm)

    # BEACON (joint 4): twin swept-back dispatch antennas reaching exact standing_height = 1.42
    for sx in (-1.0, 1.0):
        m.add_box(sx * 0.11, 1.30, -0.05, 0.028, 0.20, 0.035, TILE_TRIM, JOINT_BEACON, rx=math.radians(-16.0))
        m.add_ellipsoid(sx * 0.11, 1.395, -0.08, 0.024, 0.025, 0.024, 6, 8, TILE_GLOW_B, JOINT_BEACON)

    # HOVER_RING (joint 5): agile twin kinetic drive wheels resting at exact y_min = 0.00 + axle
    m.add_frustum(0.0, -0.03, 0.0, 0.03, 0.03, 0.34, 8, TILE_TRIM, JOINT_HOVER_RING, rz=math.pi * 0.5)
    for sx in (-1.0, 1.0):
        # Circular wheel tire resting at y = 0.14 - 0.14 = 0.00
        m.add_torus(sx * 0.18, 0.14, 0.0, 0.105, 0.035, 16, 6, TILE_TRIM, JOINT_HOVER_RING, plane="xy", ry=math.pi * 0.5)
        m.add_ellipsoid(sx * 0.18, 0.14, 0.0, 0.04, 0.07, 0.07, 6, 8, TILE_GLOW_A, JOINT_HOVER_RING)
    return m


def _build_librarian_l5() -> RobotMeshBuilder:
    """Librarian-L5: tall floating archive obelisk-droid + indigo holo-rings + scroll projectors.

    Art-bible targets: standing_height=1.62, body_height=0.94, width=0.98, hover_clearance=0.68.
    """
    m = RobotMeshBuilder()

    # BODY (joint 0): tall faceted burnished-brass floating archive obelisk-droid spire
    # Sharp lower obelisk keel hovering at exact y_min = 0.68
    m.add_frustum(0.0, 0.68, 0.0, 0.00, 0.15, 0.24, 4, TILE_TRIM, JOINT_BODY, angle_offset=math.pi / 4)
    # Main tall faceted archive obelisk monolith (y: 0.92..1.42)
    m.add_frustum(0.0, 0.92, 0.0, 0.16, 0.13, 0.50, 4, TILE_HULL, JOINT_BODY, angle_offset=math.pi / 4)
    # Vertical recessed indigo data inlays on obelisk flanks
    for sx in (-1.0, 1.0):
        m.add_box(sx * 0.12, 1.16, 0.0, 0.025, 0.38, 0.05, TILE_GLOW_A, JOINT_BODY)

    # HEAD_VISOR (joint 1): brass-bezel mono-ocular archive aperture lens on upper obelisk face
    m.add_frustum(0.0, 1.265, 0.125, 0.075, 0.068, 0.05, 10, TILE_TRIM, JOINT_HEAD_VISOR, rx=math.pi * 0.5)
    m.add_ellipsoid(0.0, 1.29, 0.15, 0.048, 0.048, 0.025, 6, 10, TILE_GLOW_B, JOINT_HEAD_VISOR)

    # LEFT_ARM & RIGHT_ARM (joints 2, 3): twin orbiting scroll projectors with luminous holo-tablets
    for sx, j_proj in ((-1.0, JOINT_LEFT_ARM), (1.0, JOINT_RIGHT_ARM)):
        # Brass scroll projector spindle housing
        m.add_frustum(sx * 0.34, 1.00, 0.04, 0.045, 0.045, 0.26, 6, TILE_TRIM, j_proj)
        # Projected luminous holographic archive scroll slab
        m.add_box(sx * 0.34, 1.13, 0.12, 0.14, 0.20, 0.025, TILE_GLOW_B, j_proj, ry=sx * math.radians(-22.0))

    # BEACON (joint 4): obelisk pyramid crown + floating archive finial spire hitting exact y_max = 1.62
    m.add_frustum(0.0, 1.42, 0.0, 0.13, 0.00, 0.14, 4, TILE_HULL, JOINT_BEACON, angle_offset=math.pi / 4)
    m.add_frustum(0.0, 1.54, 0.0, 0.032, 0.00, 0.08, 4, TILE_GLOW_A, JOINT_BEACON, angle_offset=math.pi / 4)

    # HOVER_RING (joint 5): twin indigo holo-rings spanning exact width 0.98m
    # Primary wide equatorial indigo holo-ring (major_r=0.465 + minor_r=0.025 = 0.490 -> 0.980m wide)
    m.add_torus(0.0, 1.12, 0.0, 0.465, 0.025, 24, 6, TILE_GLOW_A, JOINT_HOVER_RING, plane="xz")
    # Secondary canted orbital astrolabe indigo holo-ring
    m.add_torus(0.0, 1.14, 0.0, 0.35, 0.020, 20, 6, TILE_GLOW_A, JOINT_HOVER_RING, plane="xz", rx=math.radians(28.0), rz=math.radians(-16.0))
    return m


# ---------------------------------------------------------------------------
# Hero Robot registry (aligned with art-bible.json & 02-AVATAR-AND-AI-ROBOT-CREW.md)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RobotSpec:
    robot_id: str
    agent_id: str
    display_name: str
    filename: str
    archetype: str
    description: str
    zone_station: str
    locomotion: str
    metallic: float
    roughness: float
    palette: RobotPalette
    joint_pivots: tuple[Vec3, Vec3, Vec3, Vec3, Vec3, Vec3]
    builder: Callable[[], RobotMeshBuilder]


ROBOT_SPECS: tuple[RobotSpec, ...] = (
    RobotSpec(
        robot_id="jarvis-prime",
        agent_id="jarvis-prime",
        display_name="Jarvis Prime",
        filename="jarvis-prime.glb",
        archetype="Obsidian Titanium Orbital Steward",
        description="Floating sleek orbital core with twin cyan halo rings, detached manipulators, and glowing cyan optic eye.",
        zone_station="Command Nexus Center & Companion Orbit",
        locomotion="hover",
        metallic=0.78,
        roughness=0.30,
        palette=RobotPalette(
            hull=(15, 23, 42),
            trim=(30, 41, 59),
            glow_a=(0, 229, 255),
            glow_b=(56, 189, 248),
        ),
        joint_pivots=(
            (0.0, 1.00, 0.0),    # body
            (0.0, 1.69, 0.0),    # head_visor
            (-0.26, 1.24, 0.0),  # left_arm
            (0.26, 1.24, 0.0),   # right_arm
            (0.0, 1.38, -0.18),  # beacon
            (0.0, 1.04, 0.0),    # hover_ring
        ),
        builder=_build_jarvis_prime,
    ),
    RobotSpec(
        robot_id="opus-01",
        agent_id="claude",
        display_name="Opus-01",
        filename="opus-01.glb",
        archetype="Heavy Bipedal Architect Mech",
        description="Broad armored charcoal chassis with grounded hydraulic legs, violet visor bar, and twin gold blueprint pylons.",
        zone_station="Command Nexus Builder Deck & Construction Pads",
        locomotion="stride",
        metallic=0.82,
        roughness=0.38,
        palette=RobotPalette(
            hull=(42, 45, 52),
            trim=(86, 94, 112),
            glow_a=(168, 85, 247),
            glow_b=(245, 158, 11),
        ),
        joint_pivots=(
            (0.0, 1.15, 0.0),    # body
            (0.0, 1.88, 0.02),   # head_visor
            (-0.52, 1.56, 0.0),  # left_arm
            (0.52, 1.56, 0.0),   # right_arm
            (0.0, 1.94, -0.16),  # beacon
            (0.0, 1.12, 0.0),    # hover_ring
        ),
        builder=_build_opus_01,
    ),
    RobotSpec(
        robot_id="gemini-scout",
        agent_id="gemini",
        display_name="Gemini-Scout",
        filename="gemini-scout.glb",
        archetype="Tri-Wing Aerial Research Drone",
        description="Pearlescent aerial research core with swept tri-wing blades, dual cobalt scanner lenses, and amber vector thruster.",
        zone_station="Floating GitHub Archipelago & Research Desk",
        locomotion="hover",
        metallic=0.36,
        roughness=0.26,
        palette=RobotPalette(
            hull=(241, 245, 249),
            trim=(30, 41, 59),
            glow_a=(59, 130, 246),
            glow_b=(245, 158, 11),
        ),
        joint_pivots=(
            (0.0, 1.38, 0.0),    # body
            (0.0, 1.40, 0.24),   # head_visor
            (-0.26, 1.34, -0.02),# left_arm
            (0.26, 1.34, -0.02), # right_arm
            (0.0, 1.66, -0.06),  # beacon
            (0.0, 1.12, 0.0),    # hover_ring
        ),
        builder=_build_gemini_scout,
    ),
    RobotSpec(
        robot_id="sonnet-unit",
        agent_id="sonnet",
        display_name="Sonnet-Unit",
        filename="sonnet-unit.glb",
        archetype="Agile Wheeled-Legged Courier Bot",
        description="Compact brushed-silver courier frame with kinetic drive wheels, emerald LED visor, and twin dispatch antennas.",
        zone_station="Shrines, Portals & Vault Door Patrol",
        locomotion="stride",
        metallic=0.74,
        roughness=0.32,
        palette=RobotPalette(
            hull=(203, 213, 225),
            trim=(51, 65, 85),
            glow_a=(16, 185, 129),
            glow_b=(52, 211, 153),
        ),
        joint_pivots=(
            (0.0, 0.72, 0.0),    # body
            (0.0, 1.12, 0.01),   # head_visor
            (-0.24, 0.86, 0.0),  # left_arm
            (0.24, 0.86, 0.0),   # right_arm
            (0.0, 1.30, -0.05),  # beacon
            (0.0, 0.14, 0.0),    # hover_ring
        ),
        builder=_build_sonnet_unit,
    ),
    RobotSpec(
        robot_id="librarian-l5",
        agent_id="librarian",
        display_name="Librarian-L5",
        filename="librarian-l5.glb",
        archetype="Floating Archive Obelisk-Droid",
        description="Burnished-brass floating obelisk monolith encircled by twin indigo holo-rings and orbiting gold scroll projectors.",
        zone_station="Skill Forge, Knowledge Graph Chamber & Vault",
        locomotion="hover",
        metallic=0.82,
        roughness=0.34,
        palette=RobotPalette(
            hull=(120, 86, 42),
            trim=(41, 37, 36),
            glow_a=(99, 102, 241),
            glow_b=(253, 224, 71),
        ),
        joint_pivots=(
            (0.0, 1.15, 0.0),    # body
            (0.0, 1.29, 0.13),   # head_visor
            (-0.34, 1.13, 0.06), # left_arm
            (0.34, 1.13, 0.06),  # right_arm
            (0.0, 1.48, 0.0),    # beacon
            (0.0, 1.12, 0.0),    # hover_ring
        ),
        builder=_build_librarian_l5,
    ),
)


# ---------------------------------------------------------------------------
# Telemetry state animation track generator
# ---------------------------------------------------------------------------

def _build_state_tracks(spec: RobotSpec) -> list[tuple[str, list[float], list[tuple[int, str, list[tuple[float, ...]]]]]]:
    """Return 5 looping state animations targeting the 6 articulated robot joint nodes.

    Node indices for joints in glTF are `2 + joint_idx` (since node 0 = root, node 1 = skinned mesh).
    """
    body_rest = spec.joint_pivots[JOINT_BODY]
    beacon_rest_rel = _v_sub(spec.joint_pivots[JOINT_BEACON], body_rest)
    is_hover = spec.locomotion == "hover"
    is_wheeled = spec.robot_id == "sonnet-unit"

    # 5 keyframes across a 2.0s cycle (0.0, 0.5, 1.0, 1.5, 2.0) for smooth seamless loops
    times_2s = [0.0, 0.5, 1.0, 1.5, 2.0]
    times_1_6s = [0.0, 0.4, 0.8, 1.2, 1.6]
    times_2_4s = [0.0, 0.6, 1.2, 1.8, 2.4]

    def body_bob(amp: float, offset_y: float = 0.0) -> list[tuple[float, ...]]:
        bx, by, bz = body_rest
        return [
            (bx, by + offset_y, bz),
            (bx, by + offset_y + amp, bz),
            (bx, by + offset_y, bz),
            (bx, by + offset_y - amp, bz),
            (bx, by + offset_y, bz),
        ]

    def beacon_bob(amp: float, offset_y: float = 0.0) -> list[tuple[float, ...]]:
        bx, by, bz = beacon_rest_rel
        return [
            (bx, by + offset_y, bz),
            (bx, by + offset_y + amp, bz),
            (bx, by + offset_y, bz),
            (bx, by + offset_y + amp * 0.5, bz),
            (bx, by + offset_y, bz),
        ]

    def spin_quats(axis: str, turns: float = 1.0) -> list[tuple[float, ...]]:
        angles = [0.0, 0.25, 0.5, 0.75, 1.0]
        out: list[tuple[float, ...]] = []
        for frac in angles:
            ang = 2.0 * math.pi * turns * frac
            if axis == "x":
                out.append(_euler_to_quat(ang, 0.0, 0.0))
            elif axis == "y":
                out.append(_euler_to_quat(0.0, ang, 0.0))
            else:
                out.append(_euler_to_quat(0.0, 0.0, ang))
        return out

    ring_axis = "x" if is_wheeled else "y"
    bob_scale = 0.045 if is_hover else 0.014

    clips: list[tuple[str, list[float], list[tuple[int, str, list[tuple[float, ...]]]]]] = [
        # 1. idle (waiting): gentle breathing bob + subtle head scan + calm ring rotation
        (
            "idle",
            times_2s,
            [
                (JOINT_BODY, "translation", body_bob(bob_scale)),
                (
                    JOINT_HEAD_VISOR,
                    "rotation",
                    [
                        _euler_to_quat(0.0, 0.0, 0.0),
                        _euler_to_quat(0.0, 0.14, 0.0),
                        _euler_to_quat(0.0, 0.0, 0.0),
                        _euler_to_quat(0.0, -0.14, 0.0),
                        _euler_to_quat(0.0, 0.0, 0.0),
                    ],
                ),
                (JOINT_HOVER_RING, "rotation", spin_quats(ring_axis, 0.5 if not is_wheeled else 0.0)),
            ],
        ),
        # 2. working (in_progress): brisk active arm articulation + fast ring spin + active beacon
        (
            "working",
            times_1_6s,
            [
                (JOINT_BODY, "translation", body_bob(bob_scale * 1.4)),
                (
                    JOINT_HEAD_VISOR,
                    "rotation",
                    [
                        _euler_to_quat(0.05, 0.0, 0.0),
                        _euler_to_quat(-0.06, 0.12, 0.0),
                        _euler_to_quat(0.05, 0.0, 0.0),
                        _euler_to_quat(-0.06, -0.12, 0.0),
                        _euler_to_quat(0.05, 0.0, 0.0),
                    ],
                ),
                (
                    JOINT_LEFT_ARM,
                    "rotation",
                    [
                        _euler_to_quat(-0.18, 0.0, 0.0),
                        _euler_to_quat(-0.42, 0.0, 0.08),
                        _euler_to_quat(-0.18, 0.0, 0.0),
                        _euler_to_quat(-0.34, 0.0, -0.06),
                        _euler_to_quat(-0.18, 0.0, 0.0),
                    ],
                ),
                (
                    JOINT_RIGHT_ARM,
                    "rotation",
                    [
                        _euler_to_quat(-0.34, 0.0, 0.0),
                        _euler_to_quat(-0.18, 0.0, -0.08),
                        _euler_to_quat(-0.34, 0.0, 0.0),
                        _euler_to_quat(-0.44, 0.0, 0.06),
                        _euler_to_quat(-0.34, 0.0, 0.0),
                    ],
                ),
                (JOINT_BEACON, "translation", beacon_bob(0.022)),
                (JOINT_HOVER_RING, "rotation", spin_quats(ring_axis, 1.0)),
            ],
        ),
        # 3. review: wide analytical visor sweep + inspection arm pose + steady ring rotation
        (
            "review",
            times_2s,
            [
                (JOINT_BODY, "translation", body_bob(bob_scale * 0.9)),
                (
                    JOINT_HEAD_VISOR,
                    "rotation",
                    [
                        _euler_to_quat(0.0, -0.32, 0.0),
                        _euler_to_quat(0.04, 0.0, 0.0),
                        _euler_to_quat(0.0, 0.32, 0.0),
                        _euler_to_quat(-0.04, 0.0, 0.0),
                        _euler_to_quat(0.0, -0.32, 0.0),
                    ],
                ),
                (
                    JOINT_RIGHT_ARM,
                    "rotation",
                    [
                        _euler_to_quat(-0.28, 0.0, 0.0),
                        _euler_to_quat(-0.36, -0.10, 0.0),
                        _euler_to_quat(-0.28, 0.0, 0.0),
                        _euler_to_quat(-0.36, 0.10, 0.0),
                        _euler_to_quat(-0.28, 0.0, 0.0),
                    ],
                ),
                (JOINT_HOVER_RING, "rotation", spin_quats(ring_axis, 1.0)),
            ],
        ),
        # 4. done: celebratory dual-arm uplift + elevated beacon pulse
        (
            "done",
            times_1_6s,
            [
                (JOINT_BODY, "translation", body_bob(bob_scale * 1.5, offset_y=0.02 if is_hover else 0.0)),
                (
                    JOINT_LEFT_ARM,
                    "rotation",
                    [
                        _euler_to_quat(0.0, 0.0, 0.0),
                        _euler_to_quat(-0.55, 0.0, 0.16),
                        _euler_to_quat(-0.45, 0.0, 0.12),
                        _euler_to_quat(-0.55, 0.0, 0.16),
                        _euler_to_quat(0.0, 0.0, 0.0),
                    ],
                ),
                (
                    JOINT_RIGHT_ARM,
                    "rotation",
                    [
                        _euler_to_quat(0.0, 0.0, 0.0),
                        _euler_to_quat(-0.55, 0.0, -0.16),
                        _euler_to_quat(-0.45, 0.0, -0.12),
                        _euler_to_quat(-0.55, 0.0, -0.16),
                        _euler_to_quat(0.0, 0.0, 0.0),
                    ],
                ),
                (JOINT_BEACON, "translation", beacon_bob(0.035, offset_y=0.015)),
                (JOINT_HOVER_RING, "rotation", spin_quats(ring_axis, 1.0)),
            ],
        ),
        # 5. paused: low-power lowered hover / downward visor tuck
        (
            "paused",
            times_2_4s,
            [
                (JOINT_BODY, "translation", body_bob(bob_scale * 0.35, offset_y=-0.03 if is_hover else 0.0)),
                (
                    JOINT_HEAD_VISOR,
                    "rotation",
                    [
                        _euler_to_quat(0.22, 0.0, 0.0),
                        _euler_to_quat(0.26, 0.0, 0.0),
                        _euler_to_quat(0.22, 0.0, 0.0),
                        _euler_to_quat(0.26, 0.0, 0.0),
                        _euler_to_quat(0.22, 0.0, 0.0),
                    ],
                ),
            ],
        ),
    ]
    return clips


# ---------------------------------------------------------------------------
# Pure-Python glTF 2.0 binary (.glb) encoder with skinning & state animations
# ---------------------------------------------------------------------------

def _pad4(data: bytearray | bytes, pad_byte: bytes = b"\x00") -> bytes:
    rem = len(data) % 4
    if rem == 0:
        return bytes(data)
    return bytes(data) + pad_byte * (4 - rem)


def encode_robot_glb(spec: RobotSpec, mesh: RobotMeshBuilder) -> bytes:
    """Encode a RobotMeshBuilder + baked PBR atlases + 6-bone rig + 5 clips to glTF 2.0 .glb."""
    assert mesh.positions and mesh.normals and mesh.uvs and mesh.joints and mesh.indices
    assert len(mesh.positions) == len(mesh.normals) == len(mesh.uvs) == len(mesh.joints)
    assert len(mesh.indices) % 3 == 0

    pos_bytes = bytearray()
    for x, y, z in mesh.positions:
        pos_bytes.extend(struct.pack("<fff", x, y, z))

    nrm_bytes = bytearray()
    for nx, ny, nz in mesh.normals:
        nrm_bytes.extend(struct.pack("<fff", nx, ny, nz))

    uv_bytes = bytearray()
    for u, v in mesh.uvs:
        uv_bytes.extend(struct.pack("<ff", u, v))

    # Rigid single-joint skinning: JOINTS_0 (VEC4 UNSIGNED_BYTE) + WEIGHTS_0 (VEC4 FLOAT)
    joints_bytes = bytearray()
    weights_bytes = bytearray()
    for j_idx in mesh.joints:
        joints_bytes.extend(struct.pack("<BBBB", j_idx, 0, 0, 0))
        weights_bytes.extend(struct.pack("<ffff", 1.0, 0.0, 0.0, 0.0))

    use_uint32 = len(mesh.positions) >= 65535
    idx_comp_type = COMP_UNSIGNED_INT if use_uint32 else COMP_UNSIGNED_SHORT
    idx_fmt = "<I" if use_uint32 else "<H"
    idx_bytes = bytearray()
    for idx in mesh.indices:
        idx_bytes.extend(struct.pack(idx_fmt, idx))

    # Inverse Bind Matrices (column-major MAT4 per joint: pure translation -pivot)
    ibm_bytes = bytearray()
    for px, py, pz in spec.joint_pivots:
        mat4 = (
            1.0, 0.0, 0.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
            0.0, 0.0, 1.0, 0.0,
            -px, -py, -pz, 1.0,
        )
        ibm_bytes.extend(struct.pack("<16f", *mat4))

    albedo_png, emissive_png = build_baked_atlases(spec.palette, ATLAS_SIZE)

    bin_buf = bytearray()
    buffer_views: list[dict[str, int]] = []
    accessors: list[dict[str, object]] = []

    def append_view(raw: bytes | bytearray, target: int | None) -> int:
        rem = len(bin_buf) % 4
        if rem:
            bin_buf.extend(b"\x00" * (4 - rem))
        offset = len(bin_buf)
        bin_buf.extend(raw)
        view: dict[str, int] = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
        }
        if target is not None:
            view["target"] = target
        bv_idx = len(buffer_views)
        buffer_views.append(view)
        return bv_idx

    def append_accessor(entry: dict[str, object]) -> int:
        idx = len(accessors)
        accessors.append(entry)
        return idx

    bv_pos = append_view(pos_bytes, TARGET_ARRAY_BUFFER)
    bv_nrm = append_view(nrm_bytes, TARGET_ARRAY_BUFFER)
    bv_uv = append_view(uv_bytes, TARGET_ARRAY_BUFFER)
    bv_joints = append_view(joints_bytes, TARGET_ARRAY_BUFFER)
    bv_weights = append_view(weights_bytes, TARGET_ARRAY_BUFFER)
    bv_idx = append_view(idx_bytes, TARGET_ELEMENT_ARRAY_BUFFER)
    bv_ibm = append_view(ibm_bytes, None)
    bv_albedo = append_view(albedo_png, None)
    bv_emissive = append_view(emissive_png, None)

    bmin, bmax = mesh.bounds()
    acc_pos = append_accessor(
        {
            "bufferView": bv_pos,
            "componentType": COMP_FLOAT,
            "count": len(mesh.positions),
            "type": "VEC3",
            "min": [round(bmin[0], 6), round(bmin[1], 6), round(bmin[2], 6)],
            "max": [round(bmax[0], 6), round(bmax[1], 6), round(bmax[2], 6)],
        }
    )
    acc_nrm = append_accessor(
        {
            "bufferView": bv_nrm,
            "componentType": COMP_FLOAT,
            "count": len(mesh.normals),
            "type": "VEC3",
        }
    )
    acc_uv = append_accessor(
        {
            "bufferView": bv_uv,
            "componentType": COMP_FLOAT,
            "count": len(mesh.uvs),
            "type": "VEC2",
        }
    )
    acc_joints = append_accessor(
        {
            "bufferView": bv_joints,
            "componentType": COMP_UNSIGNED_BYTE,
            "count": len(mesh.joints),
            "type": "VEC4",
        }
    )
    acc_weights = append_accessor(
        {
            "bufferView": bv_weights,
            "componentType": COMP_FLOAT,
            "count": len(mesh.joints),
            "type": "VEC4",
        }
    )
    acc_idx = append_accessor(
        {
            "bufferView": bv_idx,
            "componentType": idx_comp_type,
            "count": len(mesh.indices),
            "type": "SCALAR",
            "min": [0],
            "max": [len(mesh.positions) - 1],
        }
    )
    acc_ibm = append_accessor(
        {
            "bufferView": bv_ibm,
            "componentType": COMP_FLOAT,
            "count": len(JOINT_NAMES),
            "type": "MAT4",
        }
    )

    # Encode 5 state animation clips into binary buffer
    animations_json: list[dict[str, object]] = []
    for clip_name, times, tracks in _build_state_tracks(spec):
        time_bytes = bytearray()
        for t in times:
            time_bytes.extend(struct.pack("<f", t))
        bv_t = append_view(time_bytes, None)
        acc_t = append_accessor(
            {
                "bufferView": bv_t,
                "componentType": COMP_FLOAT,
                "count": len(times),
                "type": "SCALAR",
                "min": [round(min(times), 6)],
                "max": [round(max(times), 6)],
            }
        )

        samplers: list[dict[str, object]] = []
        channels: list[dict[str, object]] = []
        for joint_idx, path_prop, values in tracks:
            assert len(values) == len(times)
            val_bytes = bytearray()
            if path_prop == "translation":
                acc_type = "VEC3"
                for vx, vy, vz in values:
                    val_bytes.extend(struct.pack("<fff", vx, vy, vz))
            else:
                acc_type = "VEC4"
                for qx, qy, qz, qw in values:
                    val_bytes.extend(struct.pack("<ffff", qx, qy, qz, qw))
            bv_v = append_view(val_bytes, None)
            acc_v = append_accessor(
                {
                    "bufferView": bv_v,
                    "componentType": COMP_FLOAT,
                    "count": len(values),
                    "type": acc_type,
                }
            )
            sampler_idx = len(samplers)
            samplers.append({"input": acc_t, "interpolation": "LINEAR", "output": acc_v})
            channels.append(
                {
                    "sampler": sampler_idx,
                    "target": {"node": 2 + joint_idx, "path": path_prop},
                }
            )
        animations_json.append({"name": clip_name, "channels": channels, "samplers": samplers})

    bin_padded = _pad4(bin_buf, b"\x00")

    # Build glTF node hierarchy:
    #   0: <robot_id> (root -> children [1, 2])
    #   1: <robot_id>_mesh (mesh=0, skin=0)
    #   2: body (root joint -> children [3, 4, 5, 6, 7])
    #   3..7: head_visor, left_arm, right_arm, beacon, hover_ring
    body_pivot = spec.joint_pivots[JOINT_BODY]
    nodes: list[dict[str, object]] = [
        {"name": spec.robot_id, "children": [1, 2]},
        {"name": f"{spec.robot_id}_mesh", "mesh": 0, "skin": 0},
        {
            "name": JOINT_NAMES[JOINT_BODY],
            "translation": [round(body_pivot[0], 6), round(body_pivot[1], 6), round(body_pivot[2], 6)],
            "children": [3, 4, 5, 6, 7],
        },
    ]
    for j_idx in range(1, len(JOINT_NAMES)):
        rel = _v_sub(spec.joint_pivots[j_idx], body_pivot)
        nodes.append(
            {
                "name": JOINT_NAMES[j_idx],
                "translation": [round(rel[0], 6), round(rel[1], 6), round(rel[2], 6)],
            }
        )

    gltf: dict[str, object] = {
        "asset": {
            "version": "2.0",
            "generator": GENERATOR_TAG,
            "copyright": "Owner-authored (MIT OR CC0-1.0) - Sudeep-DigitalTwin",
            "extras": {
                "schema": "sdt.hero-robot/1",
                "task": TASK_ID,
                "robot_id": spec.robot_id,
                "agent_id": spec.agent_id,
                "entity_class": "stylized-ai-robot",
                "r15_robotic_only": True,
                "draw_calls": 1,
                "articulated_nodes": list(JOINT_NAMES),
                "animation_states": list(ANIMATION_STATES),
                "source_script": SOURCE_REL_PATH,
            },
        },
        "scene": 0,
        "scenes": [{"name": spec.robot_id, "nodes": [0]}],
        "nodes": nodes,
        "skins": [
            {
                "name": f"{spec.robot_id}_rig",
                "inverseBindMatrices": acc_ibm,
                "skeleton": 2,
                "joints": [2, 3, 4, 5, 6, 7],
            }
        ],
        "materials": [
            {
                "name": f"{spec.robot_id}-pbr-atlas",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": spec.metallic,
                    "roughnessFactor": spec.roughness,
                },
                "emissiveFactor": [1.0, 1.0, 1.0],
                "emissiveTexture": {"index": 1},
                "doubleSided": False,
            }
        ],
        "samplers": [
            {
                "magFilter": FILTER_LINEAR,
                "minFilter": FILTER_LINEAR_MIPMAP_LINEAR,
                "wrapS": WRAP_CLAMP_TO_EDGE,
                "wrapT": WRAP_CLAMP_TO_EDGE,
            }
        ],
        "images": [
            {"name": f"{spec.robot_id}-albedo-atlas", "mimeType": "image/png", "bufferView": bv_albedo},
            {"name": f"{spec.robot_id}-emissive-atlas", "mimeType": "image/png", "bufferView": bv_emissive},
        ],
        "textures": [
            {"sampler": 0, "source": 0},
            {"sampler": 0, "source": 1},
        ],
        "meshes": [
            {
                "name": f"{spec.robot_id}-chassis",
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": acc_pos,
                            "NORMAL": acc_nrm,
                            "TEXCOORD_0": acc_uv,
                            "JOINTS_0": acc_joints,
                            "WEIGHTS_0": acc_weights,
                        },
                        "indices": acc_idx,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "animations": animations_json,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_padded)}],
    }

    json_raw = json.dumps(gltf, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    json_padded = _pad4(json_raw, b" ")

    total_length = 12 + 8 + len(json_padded) + 8 + len(bin_padded)
    header = struct.pack("<III", GLB_MAGIC, GLB_VERSION, total_length)
    json_hdr = struct.pack("<II", len(json_padded), CHUNK_JSON)
    bin_hdr = struct.pack("<II", len(bin_padded), CHUNK_BIN)
    return header + json_hdr + json_padded + bin_hdr + bin_padded


# ---------------------------------------------------------------------------
# Optional Blender `bpy` export entrypoint (used when running inside Blender)
# ---------------------------------------------------------------------------

def export_with_bpy(spec: RobotSpec, out_path: Path) -> Path:
    """Construct the hero robot rig inside Blender (`bpy`) and export as binary glTF 2.0 (.glb).

    Requires a Blender Python runtime (`blender --background --python build_robots.py -- --use-bpy`).
    """
    import tempfile
    import bpy  # type: ignore[import-not-found]

    mesh_src = spec.builder()
    albedo_png, emissive_png = build_baked_atlases(spec.palette, ATLAS_SIZE)

    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Convert glTF right-handed Y-up (x, y, z) to Blender Z-up (x, -z, y)
    verts_bl = [(x, -z, y) for (x, y, z) in mesh_src.positions]
    faces_bl = [
        (mesh_src.indices[i], mesh_src.indices[i + 1], mesh_src.indices[i + 2])
        for i in range(0, len(mesh_src.indices), 3)
    ]

    bl_mesh = bpy.data.meshes.new(f"{spec.robot_id}-chassis")
    bl_mesh.from_pydata(verts_bl, [], faces_bl)
    bl_mesh.update()

    uv_layer = bl_mesh.uv_layers.new(name="UVMap")
    for poly in bl_mesh.polygons:
        for loop_idx in poly.loop_indices:
            v_idx = bl_mesh.loops[loop_idx].vertex_index
            u, v = mesh_src.uvs[v_idx]
            uv_layer.data[loop_idx].uv = (u, 1.0 - v)

    mat = bpy.data.materials.new(name=f"{spec.robot_id}-pbr-atlas")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Metallic"].default_value = spec.metallic
        bsdf.inputs["Roughness"].default_value = spec.roughness

    with tempfile.TemporaryDirectory() as tmpdir:
        albedo_file = Path(tmpdir) / f"{spec.robot_id}-albedo.png"
        emissive_file = Path(tmpdir) / f"{spec.robot_id}-emissive.png"
        albedo_file.write_bytes(albedo_png)
        emissive_file.write_bytes(emissive_png)

        img_a = bpy.data.images.load(str(albedo_file))
        img_a.pack()
        tex_a = nt.nodes.new("ShaderNodeTexImage")
        tex_a.image = img_a

        img_e = bpy.data.images.load(str(emissive_file))
        img_e.pack()
        tex_e = nt.nodes.new("ShaderNodeTexImage")
        tex_e.image = img_e

        if bsdf is not None:
            nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])
            if "Emission Color" in bsdf.inputs:
                nt.links.new(tex_e.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = 1.0
            elif "Emission" in bsdf.inputs:
                nt.links.new(tex_e.outputs["Color"], bsdf.inputs["Emission"])

    bl_mesh.materials.append(mat)
    mesh_obj = bpy.data.objects.new(f"{spec.robot_id}_mesh", bl_mesh)
    bpy.context.collection.objects.link(mesh_obj)

    # Create articulated armature with the 6 canonical joint bones
    arm_data = bpy.data.armatures.new(f"{spec.robot_id}_rig")
    arm_obj = bpy.data.objects.new(spec.robot_id, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = arm_data.edit_bones
    created: dict[str, object] = {}
    for j_idx, j_name in enumerate(JOINT_NAMES):
        px, py, pz = spec.joint_pivots[j_idx]
        eb = edit_bones.new(j_name)
        eb.head = (px, -pz, py)
        eb.tail = (px, -pz, py + 0.12)
        if j_idx > 0:
            eb.parent = created[JOINT_NAMES[JOINT_BODY]]
        created[j_name] = eb
    bpy.ops.object.mode_set(mode="OBJECT")

    # Assign vertex groups matching joint bindings
    for j_idx, j_name in enumerate(JOINT_NAMES):
        vg = mesh_obj.vertex_groups.new(name=j_name)
        verts_for_joint = [vi for vi, ji in enumerate(mesh_src.joints) if ji == j_idx]
        if verts_for_joint:
            vg.add(verts_for_joint, 1.0, "REPLACE")

    arm_mod = mesh_obj.modifiers.new(name="Rig", type="ARMATURE")
    arm_mod.object = arm_obj
    mesh_obj.parent = arm_obj

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_skins=True,
        export_animations=True,
        export_copyright="Owner-authored (MIT OR CC0-1.0) - Sudeep-DigitalTwin",
    )
    return out_path


# ---------------------------------------------------------------------------
# Watertightness check helper
# ---------------------------------------------------------------------------

def is_mesh_watertight(mesh: RobotMeshBuilder) -> bool:
    """Verify every undirected quantized position-edge is paired with opposite half-edges."""
    quant = [(round(p[0], 5), round(p[1], 5), round(p[2], 5)) for p in mesh.positions]
    half_edges: dict[tuple[Vec3, Vec3], int] = {}
    for i in range(0, len(mesh.indices), 3):
        a, b, c = quant[mesh.indices[i]], quant[mesh.indices[i + 1]], quant[mesh.indices[i + 2]]
        for u, v in ((a, b), (b, c), (c, a)):
            if u == v:
                return False
            half_edges[(u, v)] = half_edges.get((u, v), 0) + 1
    for (u, v), count in half_edges.items():
        if half_edges.get((v, u), 0) != count:
            return False
    return True


# ---------------------------------------------------------------------------
# Full build pipeline (5 GLBs + manifest.json + licences.json)
# ---------------------------------------------------------------------------

def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    path.write_bytes(text.encode("utf-8"))


def build_all_robots(out_dir: Path = DEFAULT_OUT_DIR, use_bpy: bool = False) -> dict[str, object]:
    """Generate all 5 Hero AI Robot .glb rigs, manifest.json, and licences.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    robot_entries: list[dict[str, object]] = []
    licence_entries: list[dict[str, object]] = []
    total_tris = 0
    total_verts = 0
    total_glb_bytes = 0

    for spec in ROBOT_SPECS:
        mesh = spec.builder()
        out_path = out_dir / spec.filename
        if use_bpy:
            export_with_bpy(spec, out_path)
            glb_bytes = out_path.read_bytes()
        else:
            glb_bytes = encode_robot_glb(spec, mesh)
            out_path.write_bytes(glb_bytes)

        digest = _sha256_hex(glb_bytes)
        tris = len(mesh.indices) // 3
        verts = len(mesh.positions)
        bmin, bmax = mesh.bounds()
        watertight = is_mesh_watertight(mesh)

        standing_height = round(bmax[1], 4)
        hover_clearance = round(bmin[1], 4)
        body_height = round(bmax[1] - bmin[1], 4)
        width = round(bmax[0] - bmin[0], 4)
        depth = round(bmax[2] - bmin[2], 4)
        body_hw_ratio = round(body_height / max(1e-6, width), 4)

        joint_vert_counts = {
            JOINT_NAMES[j]: sum(1 for v_j in mesh.joints if v_j == j)
            for j in range(len(JOINT_NAMES))
        }

        total_tris += tris
        total_verts += verts
        total_glb_bytes += len(glb_bytes)

        robot_entries.append(
            {
                "id": spec.robot_id,
                "agent_id": spec.agent_id,
                "display_name": spec.display_name,
                "file": spec.filename,
                "path": f"models/robots/{spec.filename}",
                "archetype": spec.archetype,
                "description": spec.description,
                "zone_station": spec.zone_station,
                "locomotion": spec.locomotion,
                "entity_class": "stylized-ai-robot",
                "r15_robotic_only": True,
                "triangles": tris,
                "vertices": verts,
                "materials": 1,
                "draw_calls": 1,
                "watertight": watertight,
                "atlas_resolution": [ATLAS_SIZE, ATLAS_SIZE],
                "articulated_nodes": list(JOINT_NAMES),
                "joint_vertex_counts": joint_vert_counts,
                "animations": list(ANIMATION_STATES),
                "bounds": {
                    "min": [round(bmin[0], 4), round(bmin[1], 4), round(bmin[2], 4)],
                    "max": [round(bmax[0], 4), round(bmax[1], 4), round(bmax[2], 4)],
                },
                "proportions": {
                    "standing_height_m": standing_height,
                    "body_height_m": body_height,
                    "width_m": width,
                    "depth_m": depth,
                    "hover_clearance_m": hover_clearance,
                    "body_hw_ratio": body_hw_ratio,
                },
                "bytes": len(glb_bytes),
                "sha256": digest,
            }
        )

        licence_entries.append(
            {
                "path": f"models/robots/{spec.filename}",
                "title": f"{spec.display_name} — {spec.archetype}",
                "author": "G. Sudeep Aryan (Owner-authored)",
                "licence": "MIT OR CC0-1.0",
                "source_url": SOURCE_REL_PATH,
                "licence_evidence": (
                    f"Owner-authored procedural 3D stylized AI robot rig generated deterministically from "
                    f"{SOURCE_REL_PATH} ({TASK_ID}); dual-licensed under MIT and CC0-1.0."
                ),
                "modifications": "None (generated directly from repository source).",
                "bytes": len(glb_bytes),
                "sha256": digest,
            }
        )

    manifest: dict[str, object] = {
        "schema": "sdt.hero-robots-manifest/1",
        "task": TASK_ID,
        "generator": SOURCE_REL_PATH,
        "budgets": {
            "max_materials_per_robot": 2,
            "max_triangles_per_robot": 4000,
            "max_folder_bytes": 2 * 1024 * 1024,
            "target_draw_calls_per_robot": 1,
        },
        "summary": {
            "robot_count": len(robot_entries),
            "total_triangles": total_tris,
            "total_vertices": total_verts,
            "total_glb_bytes": total_glb_bytes,
        },
        "robots": robot_entries,
    }

    _write_json(out_dir / "manifest.json", manifest)
    _write_json(out_dir / "licences.json", licence_entries)
    return manifest


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build 5 Hero AI Robot glTF 2.0 (.glb) rigs.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory for generated .glb files, manifest.json, and licences.json.",
    )
    parser.add_argument(
        "--use-bpy",
        action="store_true",
        help="Export using Blender's bpy runtime instead of the standalone stdlib GLB encoder.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        import sys
        raw = sys.argv[1:]
        if "--" in raw:
            raw = raw[raw.index("--") + 1:]
        args = parse_args(raw)
    else:
        args = parse_args(argv)

    manifest = build_all_robots(out_dir=args.out_dir, use_bpy=args.use_bpy)
    summary = manifest["summary"]
    assert isinstance(summary, dict)
    print(
        f"build_robots: generated {summary['robot_count']} hero robots "
        f"({summary['total_triangles']} tris, {summary['total_vertices']} verts, "
        f"{summary['total_glb_bytes']} bytes GLB)"
    )
    for rob in manifest["robots"]:  # type: ignore[union-attr]
        props = rob["proportions"]
        print(
            f"  - {rob['file']:<18} {rob['triangles']:>4} tris  {rob['vertices']:>4} verts  "
            f"{rob['materials']} mat  H={props['standing_height_m']:.2f}m  W={props['width_m']:.2f}m  "
            f"hover={props['hover_clearance_m']:.2f}m  H/W={props['body_hw_ratio']:.2f}  "
            f"{rob['bytes']:>6} B  watertight={rob['watertight']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
