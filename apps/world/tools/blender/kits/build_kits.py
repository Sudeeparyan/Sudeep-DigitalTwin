#!/usr/bin/env python3
"""Procedural modular 3D zone architectural kit builder (SDT-BLD-002).

Builds 6 clean, watertight, UV-mapped, normal-computed glTF 2.0 binary (.glb)
architectural kits with embedded baked PBR albedo + emissive atlases (single
PBR material & single draw call per kit for optimal GPU instancing):

  1. nexus-terminal.glb      — Command Nexus holographic console & base plinth
  2. career-arch.glb         — Career Odyssey milestone portal arch + plaque
  3. repo-island-pad.glb     — Repo Archipelago hexagonal landing pad + beacon pylon
  4. skill-monolith.glb      — Skill Forge crystal monolith + pedestal
  5. vault-airlock-door.glb  — Privacy Vault heavy circular biometric blast door frame
  6. chrono-mirror-frame.glb — Chrono Mirror Chamber twin-timeline portal ring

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
from typing import Callable, Iterable, Sequence

# ---------------------------------------------------------------------------
# Constants (glTF 2.0 binary specification & repository budgets)
# ---------------------------------------------------------------------------

GLB_MAGIC = 0x46546C67  # b"glTF"
GLB_VERSION = 2
CHUNK_JSON = 0x4E4F534A  # b"JSON"
CHUNK_BIN = 0x004E4942   # b"BIN\0"

TARGET_ARRAY_BUFFER = 34962
TARGET_ELEMENT_ARRAY_BUFFER = 34963

COMP_UNSIGNED_SHORT = 5123
COMP_UNSIGNED_INT = 5125
COMP_FLOAT = 5126

FILTER_LINEAR = 9729
FILTER_LINEAR_MIPMAP_LINEAR = 9987
WRAP_CLAMP_TO_EDGE = 33071

ATLAS_SIZE = 128
ATLAS_MARGIN = 2.0 / ATLAS_SIZE  # 2 px inset margin prevents mipmap bleed

TASK_ID = "SDT-BLD-002"
GENERATOR_TAG = "Sudeep-DigitalTwin build_kits.py (SDT-BLD-002)"
SOURCE_REL_PATH = "apps/world/tools/blender/kits/build_kits.py"
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[3] / "public" / "models" / "kits"

# Atlas tile coordinates (col, row) in a 2x2 tile grid
TILE_HULL = (0, 0)       # Primary dark structural hull (non-emissive)
TILE_TRIM = (1, 0)       # Secondary brushed metallic trim (non-emissive)
TILE_GLOW_A = (0, 1)     # Primary luminous accent / holo / crystal (emissive)
TILE_GLOW_B = (1, 1)     # Secondary luminous accent / beacon / split glow (emissive)

Vec3 = tuple[float, float, float]
Vec2 = tuple[float, float]
RGBA = tuple[int, int, int, int]


# ---------------------------------------------------------------------------
# Vector & Euler transform math helpers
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
# Procedural baked PNG atlas writer (stdlib zlib + struct only)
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
        rows.append(0)  # filter type 0 (None)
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
class KitPalette:
    hull: tuple[int, int, int]
    trim: tuple[int, int, int]
    glow_a: tuple[int, int, int]
    glow_b: tuple[int, int, int]
    emissive_a_scale: float = 0.72
    emissive_b_scale: float = 0.65


def build_baked_atlases(palette: KitPalette, size: int = ATLAS_SIZE) -> tuple[bytes, bytes]:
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
                # Dark structural hull with beveled border and crisp panel seam
                f = 1.0
                if border < 3:
                    f = 0.76
                elif ly in (half // 2 - 1, half // 2):
                    f = 0.84
                elif (lx + ly) % 16 == 0:
                    f = 1.06
                albedo[idx] = _tint(palette.hull, f)
                emissive[idx] = (0, 0, 0, 255)

            elif (tile_col, tile_row) == TILE_TRIM:
                # Brushed metallic trim with subtle linear sheen and seam frame
                sheen = 0.94 + 0.12 * math.sin((lx / max(1, half - 1)) * math.pi)
                if border < 2:
                    sheen *= 0.78
                elif lx % 8 == 0:
                    sheen *= 0.92
                albedo[idx] = _tint(palette.trim, sheen)
                emissive[idx] = (0, 0, 0, 255)

            elif (tile_col, tile_row) == TILE_GLOW_A:
                # Primary luminous accent with crisp holographic scanlines
                scan = 0.90 if (ly % 4 == 0) else 1.04
                if border < 2:
                    scan *= 0.82
                albedo[idx] = _tint(palette.glow_a, scan)
                emissive[idx] = _tint(palette.glow_a, scan * palette.emissive_a_scale)

            else:
                # Secondary accent / beacon / dual-timeline grid glow
                grid = 0.88 if (lx % 8 == 0 or ly % 8 == 0) else 1.05
                if border < 2:
                    grid *= 0.80
                albedo[idx] = _tint(palette.glow_b, grid)
                emissive[idx] = _tint(palette.glow_b, grid * palette.emissive_b_scale)

    return encode_rgba_png(size, size, albedo), encode_rgba_png(size, size, emissive)


# ---------------------------------------------------------------------------
# Watertight 3D mesh builder
# ---------------------------------------------------------------------------

class MeshBuilder:
    """Accumulates watertight closed-manifold architectural parts into one mesh."""

    def __init__(self) -> None:
        self.positions: list[Vec3] = []
        self.normals: list[Vec3] = []
        self.uvs: list[Vec2] = []
        self.indices: list[int] = []

    def _push_vertex(self, pos: Vec3, normal: Vec3, uv: Vec2) -> int:
        idx = len(self.positions)
        self.positions.append(pos)
        self.normals.append(normal)
        self.uvs.append(uv)
        return idx

    def add_polygon(
        self,
        pts: Sequence[Vec3],
        tile: tuple[int, int],
        uvs: Sequence[Vec2] | None = None,
        normals: Sequence[Vec3] | None = None,
    ) -> None:
        """Add a convex CCW polygon face with computed or explicit unit normals."""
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
            self._push_vertex(p, n, _atlas_uv(tile, u, v))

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
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
    ) -> None:
        """Add a watertight axis-aligned or Euler-rotated box centered at (cx, cy, cz)."""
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
            self.add_polygon(face, tile)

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
        angle_offset: float = 0.0,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
        smooth_sides: bool = False,
        scale_z: float = 1.0,
    ) -> None:
        """Add a watertight regular polygon frustum, prism, cylinder, or pyramid."""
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
                self.add_polygon(quad, tile, uvs=uvs, normals=ns)
            self.add_polygon(t_ring, tile)
            self.add_polygon(list(reversed(b_ring)), tile)
        elif r_bottom > 0.0:
            # Pyramid / cone pointing +Y
            for i in range(sides):
                j = (i + 1) % sides
                self.add_polygon(
                    (b_ring[i], b_ring[j], top_apex),
                    tile,
                    uvs=((i / sides, 1.0), ((i + 1) / sides, 1.0), ((i + 0.5) / sides, 0.0)),
                )
            self.add_polygon(list(reversed(b_ring)), tile)
        else:
            # Inverted pyramid / cone pointing -Y
            for i in range(sides):
                j = (i + 1) % sides
                self.add_polygon(
                    (bottom_apex, t_ring[j], t_ring[i]),
                    tile,
                    uvs=(((i + 0.5) / sides, 1.0), ((i + 1) / sides, 0.0), (i / sides, 0.0)),
                )
            self.add_polygon(t_ring, tile)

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
        plane: str = "xy",
        minor_scale_depth: float = 1.0,
        smooth: bool = True,
    ) -> None:
        """Add a watertight closed torus ring in 'xy' (vertical portal) or 'xz' (horizontal halo)."""
        assert major_seg >= 6 and minor_seg >= 4
        assert plane in ("xy", "xz")

        def sample(u: float, v: float) -> tuple[Vec3, Vec3]:
            cu, su = math.cos(u), math.sin(u)
            cv, sv = math.cos(v), math.sin(v)
            r_tot = major_r + minor_r * cv
            d_off = minor_r * minor_scale_depth * sv
            if plane == "xy":
                pos = (cx + r_tot * cu, cy + r_tot * su, cz + d_off)
                nrm = _v_norm((cv * cu, cv * su, sv / max(1e-6, minor_scale_depth)))
            else:
                # XZ plane: u CCW around +Y uses (cos u, 0, -sin u) so outward winding matches
                pos = (cx + r_tot * cu, cy + d_off, cz - r_tot * su)
                nrm = _v_norm((cv * cu, sv / max(1e-6, minor_scale_depth), -cv * su))
            return pos, nrm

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
                    # Flip minor loop order for XZ plane so outward normal matches CCW
                    quad = (grid_p[i][nj], grid_p[ni][nj], grid_p[ni][j], grid_p[i][j])
                    ns = (grid_n[i][nj], grid_n[ni][nj], grid_n[ni][j], grid_n[i][j]) if smooth else None
                uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
                self.add_polygon(quad, tile, uvs=uvs, normals=ns)

    def add_arc_tube(
        self,
        cx: float,
        cy: float,
        cz: float,
        major_r: float,
        minor_r: float,
        start_deg: float,
        end_deg: float,
        major_seg: int,
        minor_seg: int,
        tile: tuple[int, int],
        minor_scale_z: float = 1.0,
        smooth: bool = False,
    ) -> None:
        """Add a watertight capped tubular arch segment in the XY plane."""
        assert major_seg >= 2 and minor_seg >= 4
        start_rad = math.radians(start_deg)
        end_rad = math.radians(end_deg)
        assert end_rad > start_rad

        rings_p: list[list[Vec3]] = []
        rings_n: list[list[Vec3]] = []
        for i in range(major_seg + 1):
            t = i / major_seg
            u = start_rad + (end_rad - start_rad) * t
            cu, su = math.cos(u), math.sin(u)
            rp: list[Vec3] = []
            rn: list[Vec3] = []
            for j in range(minor_seg):
                v = 2.0 * math.pi * j / minor_seg
                cv, sv = math.cos(v), math.sin(v)
                r_tot = major_r + minor_r * cv
                rp.append((cx + r_tot * cu, cy + r_tot * su, cz + minor_r * minor_scale_z * sv))
                rn.append(_v_norm((cv * cu, cv * su, sv / max(1e-6, minor_scale_z))))
            rings_p.append(rp)
            rings_n.append(rn)

        for i in range(major_seg):
            u0, u1 = i / major_seg, (i + 1) / major_seg
            for j in range(minor_seg):
                nj = (j + 1) % minor_seg
                v0, v1 = j / minor_seg, (j + 1) / minor_seg
                quad = (rings_p[i][j], rings_p[i + 1][j], rings_p[i + 1][nj], rings_p[i][nj])
                ns = (rings_n[i][j], rings_n[i + 1][j], rings_n[i + 1][nj], rings_n[i][nj]) if smooth else None
                self.add_polygon(quad, tile, uvs=((u0, v0), (u1, v0), (u1, v1), (u0, v1)), normals=ns)

        # Watertight end caps paired oppositely with the first and last ring edges
        self.add_polygon(rings_p[0], tile)
        self.add_polygon(list(reversed(rings_p[-1])), tile)

    def bounds(self) -> tuple[Vec3, Vec3]:
        assert self.positions, "mesh has no vertices"
        xs = [p[0] for p in self.positions]
        ys = [p[1] for p in self.positions]
        zs = [p[2] for p in self.positions]
        return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


# ---------------------------------------------------------------------------
# Six modular architectural zone kit builders
# ---------------------------------------------------------------------------

def _build_nexus_terminal() -> MeshBuilder:
    """Zone 1: Command Nexus holographic console & base plinth."""
    m = MeshBuilder()
    # Stepped octagonal base plinth resting at y=0
    m.add_frustum(0.0, 0.00, 0.0, 1.05, 0.98, 0.16, 8, TILE_HULL, angle_offset=math.pi / 8)
    m.add_frustum(0.0, 0.16, 0.0, 0.88, 0.82, 0.12, 8, TILE_TRIM, angle_offset=math.pi / 8)
    # Glowing base perimeter collar ring
    m.add_frustum(0.0, 0.28, 0.0, 0.72, 0.70, 0.05, 8, TILE_GLOW_B, angle_offset=math.pi / 8)
    # Central fluted pedestal column
    m.add_frustum(0.0, 0.33, 0.0, 0.42, 0.36, 0.67, 8, TILE_HULL, angle_offset=math.pi / 8)
    # Four radial structural buttress fins
    for i in range(4):
        ang = i * (math.pi * 0.5) + math.pi * 0.25
        fx = math.cos(ang) * 0.48
        fz = math.sin(ang) * 0.48
        m.add_box(fx, 0.64, fz, 0.12, 0.58, 0.28, TILE_TRIM, ry=-ang + math.pi * 0.5)
    # Angled ergonomic console desk hull + glowing keypad strip
    m.add_box(0.0, 1.06, 0.12, 1.48, 0.16, 0.78, TILE_HULL, rx=math.radians(12.0))
    m.add_box(0.0, 1.15, 0.18, 1.24, 0.04, 0.42, TILE_GLOW_B, rx=math.radians(12.0))
    # Twin side emitter pylons framing the holographic screen
    for sx in (-0.72, 0.72):
        m.add_box(sx, 1.56, -0.14, 0.12, 1.08, 0.18, TILE_TRIM)
        m.add_box(sx, 1.56, -0.04, 0.05, 0.88, 0.04, TILE_GLOW_A)
    # Holographic display bezel & backlit holo-screen slab
    m.add_box(0.0, 1.72, -0.18, 1.38, 0.82, 0.08, TILE_HULL, rx=math.radians(-6.0))
    m.add_box(0.0, 1.72, -0.12, 1.24, 0.68, 0.04, TILE_GLOW_A, rx=math.radians(-6.0))
    # Overhead sensor bridge & telemetry crown
    m.add_box(0.0, 2.16, -0.14, 1.56, 0.10, 0.20, TILE_TRIM)
    m.add_box(0.0, 2.24, -0.14, 0.54, 0.06, 0.10, TILE_GLOW_A)
    return m


def _build_career_arch() -> MeshBuilder:
    """Zone 2: Career Odyssey milestone portal arch + plaque."""
    m = MeshBuilder()
    # Twin stepped foundation piers at x = +/- 1.75
    for sx in (-1.75, 1.75):
        m.add_box(sx, 0.14, 0.0, 0.92, 0.28, 0.92, TILE_HULL)
        m.add_box(sx, 0.34, 0.0, 0.76, 0.12, 0.76, TILE_TRIM)
        # Tapered fluted main column shaft
        m.add_frustum(sx, 0.40, 0.0, 0.36, 0.30, 2.15, 8, TILE_HULL, angle_offset=math.pi / 8)
        # Glowing milestone inlay strip on inner & front column faces
        m.add_box(sx, 1.48, 0.30, 0.10, 1.85, 0.06, TILE_GLOW_A)
        # Capital collar block supporting the arch springline
        m.add_box(sx, 2.63, 0.0, 0.78, 0.16, 0.78, TILE_TRIM)

    # Primary triumphal portal arch bridging the two piers (center y=2.70, radius=1.75)
    m.add_arc_tube(0.0, 2.70, 0.0, 1.75, 0.26, 0.0, 180.0, 14, 8, TILE_HULL, minor_scale_z=1.35)
    # Luminous inner arch rib trim
    m.add_arc_tube(0.0, 2.70, 0.0, 1.46, 0.07, 6.0, 174.0, 12, 6, TILE_GLOW_A, minor_scale_z=1.15)
    # Sculpted keystone crown at arch apex
    m.add_box(0.0, 4.48, 0.0, 0.54, 0.46, 0.86, TILE_TRIM)
    m.add_box(0.0, 4.48, 0.44, 0.30, 0.24, 0.06, TILE_GLOW_B)

    # Dedicated milestone plaque podium mounted beside right pier
    px, pz = 1.75, 0.86
    m.add_box(px, 0.09, pz, 0.68, 0.18, 0.54, TILE_HULL)
    m.add_box(px, 0.60, pz, 0.28, 0.84, 0.24, TILE_TRIM)
    m.add_box(px, 1.08, pz + 0.04, 0.74, 0.10, 0.52, TILE_HULL, rx=math.radians(32.0))
    m.add_box(px, 1.13, pz + 0.06, 0.60, 0.04, 0.38, TILE_GLOW_B, rx=math.radians(32.0))
    return m


def _build_repo_island_pad() -> MeshBuilder:
    """Zone 3: Repo Archipelago hexagonal landing pad + beacon pylon."""
    m = MeshBuilder()
    # Faceted anti-gravity underside keel (y = 0.0 .. 0.80)
    m.add_frustum(0.0, 0.00, 0.0, 0.00, 0.85, 0.35, 6, TILE_GLOW_B)
    m.add_frustum(0.0, 0.35, 0.0, 0.85, 1.95, 0.45, 6, TILE_HULL)
    # Hexagonal beveled landing deck (y = 0.80 .. 1.10)
    m.add_frustum(0.0, 0.80, 0.0, 2.25, 2.12, 0.24, 6, TILE_TRIM)
    m.add_frustum(0.0, 1.04, 0.0, 1.88, 1.82, 0.06, 6, TILE_HULL)
    # Inlaid glowing hexagonal warp-ring edge bars on landing deck
    for i in range(6):
        a0 = 2.0 * math.pi * i / 6.0
        a1 = 2.0 * math.pi * ((i + 1) % 6) / 6.0
        r_ring = 1.48
        mx = r_ring * 0.5 * (math.cos(a0) + math.cos(a1))
        mz = -r_ring * 0.5 * (math.sin(a0) + math.sin(a1))
        edge_len = 2.0 * r_ring * math.sin(math.pi / 6.0) * 0.82
        mid_ang = (a0 + a1) * 0.5
        m.add_box(mx, 1.11, mz, 0.10, 0.04, edge_len, TILE_GLOW_A, ry=mid_ang)

    # Six perimeter docking bumper bollards at hex vertices
    for i in range(6):
        ang = 2.0 * math.pi * i / 6.0
        bx = 2.02 * math.cos(ang)
        bz = -2.02 * math.sin(ang)
        m.add_frustum(bx, 1.04, bz, 0.15, 0.11, 0.34, 6, TILE_TRIM)
        m.add_frustum(bx, 1.38, bz, 0.10, 0.07, 0.08, 6, TILE_GLOW_A)

    # Cantilevered telemetry beacon pylon on rear hex edge (-Z)
    m.add_box(0.0, 1.42, -1.58, 0.52, 0.64, 0.42, TILE_HULL)
    m.add_box(0.0, 2.22, -1.48, 0.24, 1.24, 0.24, TILE_TRIM, rx=math.radians(8.0))
    m.add_box(0.0, 2.22, -1.34, 0.08, 0.96, 0.05, TILE_GLOW_B, rx=math.radians(8.0))
    # Beacon cradle + luminous diamond crystal core at apex
    m.add_frustum(0.0, 2.82, -1.38, 0.26, 0.18, 0.14, 6, TILE_TRIM)
    m.add_frustum(0.0, 2.96, -1.38, 0.00, 0.24, 0.26, 6, TILE_GLOW_A)
    m.add_frustum(0.0, 3.22, -1.38, 0.24, 0.00, 0.28, 6, TILE_GLOW_A)
    return m


def _build_skill_monolith() -> MeshBuilder:
    """Zone 4: Skill Forge crystal monolith + pedestal."""
    m = MeshBuilder()
    # Two-tier octagonal forged pedestal resting at y=0
    m.add_frustum(0.0, 0.00, 0.0, 1.38, 1.26, 0.26, 8, TILE_HULL, angle_offset=math.pi / 8)
    m.add_frustum(0.0, 0.26, 0.0, 1.10, 0.98, 0.22, 8, TILE_TRIM, angle_offset=math.pi / 8)
    m.add_frustum(0.0, 0.48, 0.0, 0.86, 0.82, 0.08, 8, TILE_GLOW_B, angle_offset=math.pi / 8)

    # Four angled metallic containment claws gripping the monolith base
    for i in range(4):
        ang = i * (math.pi * 0.5) + math.pi * 0.25
        cx = 0.72 * math.cos(ang)
        cz = -0.72 * math.sin(ang)
        m.add_box(cx, 0.98, cz, 0.16, 0.98, 0.22, TILE_TRIM, ry=ang + math.pi * 0.5, rx=math.radians(-16.0))

    # Central faceted hexagonal crystal monolith spire (y = 0.56 .. 3.86)
    m.add_frustum(0.0, 0.56, 0.0, 0.58, 0.48, 1.60, 6, TILE_GLOW_A)
    m.add_frustum(0.0, 2.16, 0.0, 0.48, 0.34, 1.04, 6, TILE_GLOW_A)
    m.add_frustum(0.0, 3.20, 0.0, 0.34, 0.00, 0.66, 6, TILE_GLOW_B)

    # Two flanking satellite crystal shards anchored to the pedestal
    for sx, sz, h, tilt in ((-0.78, 0.36, 1.10, 14.0), (0.76, -0.38, 0.92, -13.0)):
        m.add_frustum(sx, 0.48, sz, 0.20, 0.14, h * 0.65, 6, TILE_GLOW_B, rz=math.radians(tilt))
        tip_x = sx - math.sin(math.radians(tilt)) * (h * 0.52)
        tip_y = 0.48 + math.cos(math.radians(tilt)) * (h * 0.62)
        m.add_frustum(tip_x, tip_y, sz, 0.14, 0.00, h * 0.35, 6, TILE_GLOW_A, rz=math.radians(tilt))

    # Horizontal floating forged halo collar ring encircling monolith waist
    m.add_torus(0.0, 2.28, 0.0, 0.94, 0.075, 16, 6, TILE_TRIM, plane="xz", smooth=True)
    return m


def _build_vault_airlock_door() -> MeshBuilder:
    """Zone 6: Privacy Vault heavy circular biometric blast door frame."""
    m = MeshBuilder()
    # Heavy threshold plinth & twin armored bulkhead side buttresses
    m.add_box(0.0, 0.18, 0.0, 4.60, 0.36, 1.12, TILE_HULL)
    for sx in (-2.02, 2.02):
        m.add_box(sx, 2.06, 0.0, 0.58, 3.40, 0.98, TILE_HULL)
        m.add_box(sx, 2.06, 0.50, 0.18, 2.80, 0.06, TILE_TRIM)
    # Armored lintel beam crowning the airlock bulkhead
    m.add_box(0.0, 4.02, 0.0, 4.64, 0.56, 1.06, TILE_TRIM)
    m.add_box(0.0, 4.02, 0.55, 1.60, 0.14, 0.05, TILE_GLOW_A)

    # Massive circular reinforced airlock ring centered at (0, 2.12, 0)
    m.add_torus(0.0, 2.12, 0.0, 1.68, 0.30, 24, 8, TILE_TRIM, plane="xy", minor_scale_depth=1.45, smooth=True)
    # Glowing biometric perimeter status ring on front face
    m.add_torus(0.0, 2.12, 0.42, 1.54, 0.055, 24, 6, TILE_GLOW_A, plane="xy", smooth=True)

    # Eight radial hydraulic locking clamps spaced every 45 degrees
    for i in range(8):
        ang = i * (math.pi * 0.25)
        bx = 1.68 * math.cos(ang)
        by = 2.12 + 1.68 * math.sin(ang)
        m.add_box(bx, by, 0.0, 0.34, 0.20, 1.02, TILE_HULL, rz=ang)

    # Sealed circular armored blast door leaf recessed inside the frame
    m.add_frustum(0.0, 1.90, 0.0, 1.44, 1.44, 0.44, 16, TILE_HULL, rx=math.pi * 0.5)
    # Concentric locking wheel hub & 6 radial locking spokes on door face
    m.add_frustum(0.0, 1.97, 0.24, 0.42, 0.34, 0.30, 12, TILE_TRIM, rx=math.pi * 0.5)
    m.add_frustum(0.0, 2.04, 0.38, 0.18, 0.14, 0.16, 12, TILE_GLOW_B, rx=math.pi * 0.5)
    for i in range(6):
        ang = i * (math.pi / 3.0)
        rx_pos = 0.78 * math.cos(ang)
        ry_pos = 2.12 + 0.78 * math.sin(ang)
        m.add_box(rx_pos, ry_pos, 0.28, 0.88, 0.12, 0.12, TILE_TRIM, rz=ang)

    # Biometric passkey scanner pedestal outside right bulkhead
    sx, sz = 2.22, 0.74
    m.add_box(sx, 0.58, sz, 0.34, 1.16, 0.34, TILE_HULL)
    m.add_box(sx, 1.24, sz + 0.03, 0.40, 0.14, 0.36, TILE_TRIM, rx=math.radians(24.0))
    m.add_box(sx, 1.30, sz + 0.06, 0.26, 0.04, 0.24, TILE_GLOW_B, rx=math.radians(24.0))
    return m


def _build_chrono_mirror_frame() -> MeshBuilder:
    """Zone 5 / Chrono Mirror Chamber: twin-timeline portal ring."""
    m = MeshBuilder()
    # Sculpted wide dodecagonal dais resting at y=0
    m.add_frustum(0.0, 0.00, 0.0, 2.48, 2.34, 0.18, 12, TILE_HULL, scale_z=0.58)
    m.add_frustum(0.0, 0.18, 0.0, 2.14, 2.02, 0.14, 12, TILE_TRIM, scale_z=0.56)
    # Stepped front approach ramp slab
    m.add_box(0.0, 0.09, 1.34, 2.00, 0.18, 0.48, TILE_HULL)
    m.add_box(0.0, 0.20, 1.18, 1.60, 0.04, 0.10, TILE_GLOW_B)

    # Twin counter-tilted stabilizer stanchions supporting the portal ring
    for sx, tilt in ((-2.06, -12.0), (2.06, 12.0)):
        m.add_box(sx, 1.26, 0.0, 0.30, 1.96, 0.44, TILE_HULL, rz=math.radians(tilt))
        m.add_box(sx * 0.94, 1.26, 0.24, 0.08, 1.56, 0.05, TILE_TRIM, rz=math.radians(tilt))

    # Outer primary circular chrono ring (center y=2.36, radius=2.04)
    m.add_torus(0.0, 2.36, 0.0, 2.04, 0.19, 28, 8, TILE_HULL, plane="xy", minor_scale_depth=1.55, smooth=True)
    # Metallic bezel rail riding along outer rim
    m.add_torus(0.0, 2.36, 0.0, 2.22, 0.065, 28, 6, TILE_TRIM, plane="xy", smooth=True)

    # Twin-timeline split inner arcs:
    # Past timeline arc (left-upper hemisphere, offset -Z, indigo glow A)
    m.add_arc_tube(0.0, 2.36, -0.14, 1.74, 0.085, 96.0, 264.0, 14, 6, TILE_GLOW_A, smooth=True)
    # Future timeline arc (right hemisphere, offset +Z, teal glow B)
    m.add_arc_tube(0.0, 2.36, 0.14, 1.74, 0.085, -84.0, 84.0, 14, 6, TILE_GLOW_B, smooth=True)

    # Four cardinal chrono-calibrator diamond nodes at 12, 3, 6, 9 o'clock
    for ang_deg, tile in ((90.0, TILE_GLOW_A), (0.0, TILE_GLOW_B), (270.0, TILE_GLOW_B), (180.0, TILE_GLOW_A)):
        rad = math.radians(ang_deg)
        nx = 2.04 * math.cos(rad)
        ny = 2.36 + 2.04 * math.sin(rad)
        m.add_box(nx, ny, 0.0, 0.34, 0.34, 0.64, TILE_TRIM, rz=math.radians(45.0))
        m.add_box(nx, ny, 0.33, 0.16, 0.16, 0.06, tile, rz=math.radians(45.0))
    return m


# ---------------------------------------------------------------------------
# Kit registry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class KitSpec:
    kit_id: str
    filename: str
    zone: str
    zone_label: str
    title: str
    description: str
    metallic: float
    roughness: float
    palette: KitPalette
    builder: Callable[[], MeshBuilder]
    extra_meta: dict[str, float | str | bool]


KIT_SPECS: tuple[KitSpec, ...] = (
    KitSpec(
        kit_id="nexus-terminal",
        filename="nexus-terminal.glb",
        zone="command-nexus",
        zone_label="Zone 1: The Command Nexus",
        title="Command Nexus Holographic Console & Base Plinth",
        description="Modular octagonal plinth and backlit holographic mission console for robot and owner desks.",
        metallic=0.45,
        roughness=0.42,
        palette=KitPalette(hull=(30, 41, 59), trim=(71, 85, 105), glow_a=(56, 189, 248), glow_b=(94, 234, 212)),
        builder=_build_nexus_terminal,
        extra_meta={"console_height_m": 1.15},
    ),
    KitSpec(
        kit_id="career-arch",
        filename="career-arch.glb",
        zone="career-odyssey",
        zone_label="Zone 2: Life & Career Odyssey",
        title="Career Odyssey Milestone Portal Arch + Plaque",
        description="Walk-through architectural milestone arch with stepped piers, keystone crown, and bronze-lit plaque podium.",
        metallic=0.52,
        roughness=0.46,
        palette=KitPalette(hull=(31, 36, 51), trim=(148, 120, 74), glow_a=(245, 158, 11), glow_b=(251, 191, 36)),
        builder=_build_career_arch,
        extra_meta={"clearance_width_m": 2.74, "clearance_height_m": 4.10},
    ),
    KitSpec(
        kit_id="repo-island-pad",
        filename="repo-island-pad.glb",
        zone="repo-archipelago",
        zone_label="Zone 3: Floating GitHub Sky-Archipelago",
        title="Repo Archipelago Hexagonal Landing Pad + Beacon Pylon",
        description="Anti-gravity hexagonal docking pad with faceted thruster keel, six perimeter bollards, and telemetry crystal beacon.",
        metallic=0.48,
        roughness=0.48,
        palette=KitPalette(hull=(27, 37, 56), trim=(59, 74, 102), glow_a=(56, 189, 248), glow_b=(52, 211, 153)),
        builder=_build_repo_island_pad,
        extra_meta={"deck_height_m": 1.10, "pad_radius_m": 2.12},
    ),
    KitSpec(
        kit_id="skill-monolith",
        filename="skill-monolith.glb",
        zone="skill-forge",
        zone_label="Zone 4: The Skill Forge",
        title="Skill Forge Crystal Monolith + Pedestal",
        description="Two-tier octagonal forged pedestal with containment claws, hexagonal XP crystal obelisk, satellite shards, and halo ring.",
        metallic=0.55,
        roughness=0.35,
        palette=KitPalette(hull=(30, 27, 75), trim=(71, 85, 105), glow_a=(167, 139, 250), glow_b=(56, 189, 248)),
        builder=_build_skill_monolith,
        extra_meta={"pedestal_height_m": 0.56},
    ),
    KitSpec(
        kit_id="vault-airlock-door",
        filename="vault-airlock-door.glb",
        zone="privacy-vault",
        zone_label="Zone 6: Privacy World",
        title="Privacy Vault Heavy Circular Biometric Blast Door Frame",
        description="Armored bulkhead surround, heavy circular airlock ring, eight hydraulic clamps, sealed blast door wheel, and passkey scanner pedestal.",
        metallic=0.68,
        roughness=0.38,
        palette=KitPalette(hull=(24, 28, 36), trim=(64, 77, 96), glow_a=(244, 63, 94), glow_b=(34, 211, 238)),
        builder=_build_vault_airlock_door,
        extra_meta={"aperture_radius_m": 1.44, "sealed_by_default": True},
    ),
    KitSpec(
        kit_id="chrono-mirror-frame",
        filename="chrono-mirror-frame.glb",
        zone="chrono-mirror",
        zone_label="Zone 5: Chrono-Mirror Chamber",
        title="Chrono Mirror Chamber Twin-Timeline Portal Ring",
        description="Sculpted dodecagonal dais supporting a primary portal ring with offset twin-timeline indigo/teal inner arcs and cardinal calibrator nodes.",
        metallic=0.62,
        roughness=0.32,
        palette=KitPalette(hull=(20, 25, 38), trim=(100, 116, 139), glow_a=(129, 140, 248), glow_b=(45, 212, 191)),
        builder=_build_chrono_mirror_frame,
        extra_meta={"ring_center_y_m": 2.36, "ring_radius_m": 2.04},
    ),
)


# ---------------------------------------------------------------------------
# Pure-Python glTF 2.0 binary (.glb) encoder
# ---------------------------------------------------------------------------

def _pad4(data: bytearray | bytes, pad_byte: bytes = b"\x00") -> bytes:
    rem = len(data) % 4
    if rem == 0:
        return bytes(data)
    return bytes(data) + pad_byte * (4 - rem)


def encode_kit_glb(spec: KitSpec, mesh: MeshBuilder) -> bytes:
    """Encode a MeshBuilder + baked PBR atlases into a valid glTF 2.0 .glb binary."""
    assert mesh.positions and mesh.normals and mesh.uvs and mesh.indices
    assert len(mesh.positions) == len(mesh.normals) == len(mesh.uvs)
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

    use_uint32 = len(mesh.positions) >= 65535
    idx_comp_type = COMP_UNSIGNED_INT if use_uint32 else COMP_UNSIGNED_SHORT
    idx_fmt = "<I" if use_uint32 else "<H"
    idx_bytes = bytearray()
    for idx in mesh.indices:
        idx_bytes.extend(struct.pack(idx_fmt, idx))

    albedo_png, emissive_png = build_baked_atlases(spec.palette, ATLAS_SIZE)

    # Assemble 4-byte-aligned binary buffer
    bin_buf = bytearray()
    buffer_views: list[dict[str, int]] = []

    def append_view(raw: bytes | bytearray, target: int | None) -> int:
        # Ensure 4-byte alignment before each view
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

    bv_pos = append_view(pos_bytes, TARGET_ARRAY_BUFFER)
    bv_nrm = append_view(nrm_bytes, TARGET_ARRAY_BUFFER)
    bv_uv = append_view(uv_bytes, TARGET_ARRAY_BUFFER)
    bv_idx = append_view(idx_bytes, TARGET_ELEMENT_ARRAY_BUFFER)
    bv_albedo = append_view(albedo_png, None)
    bv_emissive = append_view(emissive_png, None)

    bin_padded = _pad4(bin_buf, b"\x00")
    bmin, bmax = mesh.bounds()

    gltf = {
        "asset": {
            "version": "2.0",
            "generator": GENERATOR_TAG,
            "copyright": "Owner-authored (MIT OR CC0-1.0) - Sudeep-DigitalTwin",
            "extras": {
                "schema": "sdt.zone-kit/1",
                "task": TASK_ID,
                "kit_id": spec.kit_id,
                "zone": spec.zone,
                "draw_calls": 1,
                "instancing_ready": True,
                "source_script": SOURCE_REL_PATH,
            },
        },
        "scene": 0,
        "scenes": [{"name": spec.kit_id, "nodes": [0]}],
        "nodes": [{"name": spec.kit_id, "mesh": 0}],
        "materials": [
            {
                "name": f"{spec.kit_id}-pbr-atlas",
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
            {"name": f"{spec.kit_id}-albedo-atlas", "mimeType": "image/png", "bufferView": bv_albedo},
            {"name": f"{spec.kit_id}-emissive-atlas", "mimeType": "image/png", "bufferView": bv_emissive},
        ],
        "textures": [
            {"sampler": 0, "source": 0},
            {"sampler": 0, "source": 1},
        ],
        "meshes": [
            {
                "name": spec.kit_id,
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": 0,
                            "NORMAL": 1,
                            "TEXCOORD_0": 2,
                        },
                        "indices": 3,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "accessors": [
            {
                "bufferView": bv_pos,
                "componentType": COMP_FLOAT,
                "count": len(mesh.positions),
                "type": "VEC3",
                "min": [round(bmin[0], 6), round(bmin[1], 6), round(bmin[2], 6)],
                "max": [round(bmax[0], 6), round(bmax[1], 6), round(bmax[2], 6)],
            },
            {
                "bufferView": bv_nrm,
                "componentType": COMP_FLOAT,
                "count": len(mesh.normals),
                "type": "VEC3",
            },
            {
                "bufferView": bv_uv,
                "componentType": COMP_FLOAT,
                "count": len(mesh.uvs),
                "type": "VEC2",
            },
            {
                "bufferView": bv_idx,
                "componentType": idx_comp_type,
                "count": len(mesh.indices),
                "type": "SCALAR",
                "min": [0],
                "max": [len(mesh.positions) - 1],
            },
        ],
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

def export_with_bpy(spec: KitSpec, out_path: Path) -> Path:
    """Construct the kit inside Blender (`bpy`) and export as binary glTF 2.0 (.glb).

    Requires a Blender Python runtime (`blender --background --python build_kits.py -- --use-bpy`).
    """
    import tempfile
    import bpy  # type: ignore[import-not-found]

    mesh_data_src = spec.builder()
    albedo_png, emissive_png = build_baked_atlases(spec.palette, ATLAS_SIZE)

    # Clear default scene
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Convert glTF right-handed Y-up (x, y, z) to Blender Z-up (x, -z, y) so export_yup=True restores exact coords
    verts_bl = [(x, -z, y) for (x, y, z) in mesh_data_src.positions]
    faces_bl = [
        (mesh_data_src.indices[i], mesh_data_src.indices[i + 1], mesh_data_src.indices[i + 2])
        for i in range(0, len(mesh_data_src.indices), 3)
    ]

    bl_mesh = bpy.data.meshes.new(spec.kit_id)
    bl_mesh.from_pydata(verts_bl, [], faces_bl)
    bl_mesh.update()

    # Assign UV map (flip V for Blender's bottom-left UV origin)
    uv_layer = bl_mesh.uv_layers.new(name="UVMap")
    for poly in bl_mesh.polygons:
        for loop_idx in poly.loop_indices:
            v_idx = bl_mesh.loops[loop_idx].vertex_index
            u, v = mesh_data_src.uvs[v_idx]
            uv_layer.data[loop_idx].uv = (u, 1.0 - v)

    # Create single Principled BSDF material with packed baked atlas PNGs
    mat = bpy.data.materials.new(name=f"{spec.kit_id}-pbr-atlas")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Metallic"].default_value = spec.metallic
        bsdf.inputs["Roughness"].default_value = spec.roughness

    with tempfile.TemporaryDirectory() as tmpdir:
        albedo_file = Path(tmpdir) / f"{spec.kit_id}-albedo.png"
        emissive_file = Path(tmpdir) / f"{spec.kit_id}-emissive.png"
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
    obj = bpy.data.objects.new(spec.kit_id, bl_mesh)
    bpy.context.collection.objects.link(obj)
    obj.select_set(True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_copyright="Owner-authored (MIT OR CC0-1.0) - Sudeep-DigitalTwin",
    )
    return out_path


# ---------------------------------------------------------------------------
# Watertightness check helper (used for manifest verification)
# ---------------------------------------------------------------------------

def is_mesh_watertight(mesh: MeshBuilder) -> bool:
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
# Full build pipeline (GLBs + manifest.json + licences.json)
# ---------------------------------------------------------------------------

def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    path.write_bytes(text.encode("utf-8"))


def build_all_kits(out_dir: Path = DEFAULT_OUT_DIR, use_bpy: bool = False) -> dict[str, object]:
    """Generate all 6 modular zone kit .glb assets, manifest.json, and licences.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    kit_entries: list[dict[str, object]] = []
    licence_entries: list[dict[str, object]] = []
    total_tris = 0
    total_verts = 0
    total_glb_bytes = 0

    for spec in KIT_SPECS:
        mesh = spec.builder()
        out_path = out_dir / spec.filename
        if use_bpy:
            export_with_bpy(spec, out_path)
            glb_bytes = out_path.read_bytes()
        else:
            glb_bytes = encode_kit_glb(spec, mesh)
            out_path.write_bytes(glb_bytes)

        digest = _sha256_hex(glb_bytes)
        tris = len(mesh.indices) // 3
        verts = len(mesh.positions)
        bmin, bmax = mesh.bounds()
        watertight = is_mesh_watertight(mesh)

        total_tris += tris
        total_verts += verts
        total_glb_bytes += len(glb_bytes)

        kit_entries.append(
            {
                "id": spec.kit_id,
                "file": spec.filename,
                "path": f"models/kits/{spec.filename}",
                "zone": spec.zone,
                "zone_label": spec.zone_label,
                "title": spec.title,
                "description": spec.description,
                "triangles": tris,
                "vertices": verts,
                "materials": 1,
                "draw_calls": 1,
                "instancing_ready": True,
                "watertight": watertight,
                "atlas_resolution": [ATLAS_SIZE, ATLAS_SIZE],
                "bounds": {
                    "min": [round(bmin[0], 4), round(bmin[1], 4), round(bmin[2], 4)],
                    "max": [round(bmax[0], 4), round(bmax[1], 4), round(bmax[2], 4)],
                },
                "metrics": spec.extra_meta,
                "bytes": len(glb_bytes),
                "sha256": digest,
            }
        )

        licence_entries.append(
            {
                "path": f"models/kits/{spec.filename}",
                "title": spec.title,
                "author": "G. Sudeep Aryan (Owner-authored)",
                "licence": "MIT OR CC0-1.0",
                "source_url": SOURCE_REL_PATH,
                "licence_evidence": (
                    f"Owner-authored procedural 3D architectural kit generated deterministically from "
                    f"{SOURCE_REL_PATH} ({TASK_ID}); dual-licensed under MIT and CC0-1.0."
                ),
                "modifications": "None (generated directly from repository source).",
                "bytes": len(glb_bytes),
                "sha256": digest,
            }
        )

    manifest: dict[str, object] = {
        "schema": "sdt.zone-kits-manifest/1",
        "task": TASK_ID,
        "generator": SOURCE_REL_PATH,
        "budgets": {
            "max_materials_per_kit": 2,
            "max_triangles_per_kit": 4000,
            "max_folder_bytes": 2 * 1024 * 1024,
            "target_draw_calls_per_kit": 1,
        },
        "summary": {
            "kit_count": len(kit_entries),
            "total_triangles": total_tris,
            "total_vertices": total_verts,
            "total_glb_bytes": total_glb_bytes,
        },
        "kits": kit_entries,
    }

    _write_json(out_dir / "manifest.json", manifest)
    _write_json(out_dir / "licences.json", licence_entries)
    return manifest


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build modular 3D zone architectural kits (.glb).")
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
    # Handle Blender's `--` argument separator if invoked via `blender --python build_kits.py -- ...`
    if argv is None:
        import sys
        raw = sys.argv[1:]
        if "--" in raw:
            raw = raw[raw.index("--") + 1:]
        args = parse_args(raw)
    else:
        args = parse_args(argv)

    manifest = build_all_kits(out_dir=args.out_dir, use_bpy=args.use_bpy)
    summary = manifest["summary"]
    assert isinstance(summary, dict)
    print(
        f"build_kits: generated {summary['kit_count']} kits "
        f"({summary['total_triangles']} tris, {summary['total_vertices']} verts, "
        f"{summary['total_glb_bytes']} bytes GLB)"
    )
    for kit in manifest["kits"]:  # type: ignore[union-attr]
        print(
            f"  - {kit['file']:<24} {kit['triangles']:>4} tris  {kit['vertices']:>4} verts  "
            f"{kit['materials']} mat  {kit['bytes']:>6} B  watertight={kit['watertight']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
