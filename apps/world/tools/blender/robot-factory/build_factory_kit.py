#!/usr/bin/env python3
"""Procedural Modular Robot Factory glTF 2.0 (.glb) kit builder (SDT-BLD-003).

Builds 15 swappable non-human modular robot parts plus a combined single-file
`robot-factory-kit.glb` sharing 1 baked PBR material atlas (`albedo` +
`metallicRoughness` + `emissive`) so `SDT-AVT-003` can assemble all 13+
roster robots and 6,912+ deterministic hash-recipe robots at <= 1 draw call per
instanced slot and <= 4,000 triangles per assembled robot on Mobile (AGENTS.md
R14 & R15, ADR-013, 13 §3.2):

  Chassis (4):
    - chassis-orb.glb        — Spherical astrolabe / dual-gyro drone core
    - chassis-hex.glb        — Hexagonal armored crawler carapace
    - chassis-monolith.glb   — Heavy chamfered bastion / obsidian titanium torso
    - chassis-biped.glb      — Agile tapered alloy biped chassis

  Head / Optic (4):
    - head-visor.glb         — Angular mechanical cowl with luminous scanner visor
    - head-lens.glb          — Concentric multi-element optical aperture lens
    - head-radar.glb         — Faceted parabolic radar dish turret
    - head-crown.glb         — Stepped geometric sensor antenna-crown

  Locomotion / Base (3):
    - loco-hover.glb         — Magnetic levitation / ion repulsor hover ring
    - loco-treads.glb        — Armored omni-wheel / crawler tread undercarriage
    - loco-biped.glb         — Reverse-joint articulated mechanical biped legs

  Accessory / Back Module (4):
    - acc-antenna.glb        — Segmented dorsal broadcast antenna mast
    - acc-wings.glb          — Twin swept dorsal repulsor thruster wings
    - acc-camera.glb         — Broadcast cinema camera yoke / courier pack
    - acc-shield.glb         — Twin bastion blast-shields + manipulator tool-arm

  Combined Single-File Kit (1):
    - robot-factory-kit.glb  — All 15 modular sub-meshes on 1 shared PBR atlas

Runs standalone with zero external dependencies (Python stdlib struct + json +
math + zlib), and also exposes optional Blender `bpy` export entrypoints
(`--use-bpy` / `export_part_with_bpy` / `export_combined_with_bpy`).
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
from typing import Any, Callable, Sequence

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

TASK_ID = "SDT-BLD-003"
GENERATOR_TAG = "Sudeep-DigitalTwin build_factory_kit.py (SDT-BLD-003)"
SOURCE_REL_PATH = "apps/world/tools/blender/robot-factory/build_factory_kit.py"
SHARED_MATERIAL_NAME = "robot-factory-pbr-atlas"
COMBINED_FILENAME = "robot-factory-kit.glb"

REPO_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[3] / "public" / "models" / "robot-factory"
ART_BIBLE_PATH = Path(__file__).resolve().parents[2] / "art-direction" / "art-bible.json"
RECIPE_SCHEMA_PATH = REPO_ROOT / "packages" / "world-data" / "schema" / "agent-recipe.schema.json"

# Shared 2x2 PBR Atlas tile coordinates (col, row)
TILE_CHASSIS = (0, 0)  # Armored dark titanium chassis (metallic 0.80, roughness 0.38)
TILE_TRIM = (1, 0)     # Machined alloy trim & pistons (metallic 0.72, roughness 0.30)
TILE_OPTIC = (0, 1)    # Glossy luminous optic visor / lens (emissive cyan-white)
TILE_ACCENT = (1, 1)   # Telemetry beacon / thruster emitter grid (emissive sky-cyan)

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
# Procedural Shared PBR Atlas PNG encoder (stdlib zlib + struct only)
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


def build_shared_pbr_atlases(size: int = ATLAS_SIZE) -> tuple[bytes, bytes, bytes]:
    """Generate deterministic shared 2x2 PBR PNG atlases (albedo, metallicRoughness, emissive).

    In glTF 2.0 `metallicRoughnessTexture`, G stores roughness and B stores metallic.
    Values align with `apps/world/tools/art-direction/art-bible.json` robot PBR ranges.
    """
    half = size // 2
    albedo: list[RGBA] = [(0, 0, 0, 255)] * (size * size)
    mr: list[RGBA] = [(0, 0, 0, 255)] * (size * size)
    emissive: list[RGBA] = [(0, 0, 0, 255)] * (size * size)

    chassis_rgb = (44, 52, 66)     # Neutral dark titanium-graphite (instance-tint friendly)
    trim_rgb = (156, 168, 186)     # Machined brushed alloy
    optic_rgb = (56, 226, 255)     # Crisp cyan-white optic emitter
    accent_rgb = (148, 214, 255)   # Secondary telemetry grid accent

    for y in range(size):
        tile_row = 0 if y < half else 1
        ly = y % half
        for x in range(size):
            tile_col = 0 if x < half else 1
            lx = x % half
            idx = y * size + x
            border = min(lx, ly, half - 1 - lx, half - 1 - ly)

            if (tile_col, tile_row) == TILE_CHASSIS:
                # Armored chassis with beveled seam frame & mechanical panel lines
                f = 1.0
                rough = 0.38
                metal = 0.80
                if border < 3:
                    f = 0.74
                    rough = 0.48
                elif ly in (half // 2 - 1, half // 2) or lx in (half // 2 - 1, half // 2):
                    f = 0.82
                    rough = 0.45
                elif (lx + ly) % 16 == 0:
                    f = 1.08
                    rough = 0.32
                albedo[idx] = _tint(chassis_rgb, f)
                mr[idx] = (0, _clamp_byte(rough * 255.0), _clamp_byte(metal * 255.0), 255)
                emissive[idx] = (0, 0, 0, 255)

            elif (tile_col, tile_row) == TILE_TRIM:
                # Brushed metallic trim & actuator housing
                sheen = 0.94 + 0.10 * math.sin((lx / max(1, half - 1)) * math.pi)
                rough = 0.30
                metal = 0.74
                if border < 2:
                    sheen *= 0.78
                    rough = 0.38
                elif lx % 8 == 0:
                    sheen *= 0.90
                albedo[idx] = _tint(trim_rgb, sheen)
                mr[idx] = (0, _clamp_byte(rough * 255.0), _clamp_byte(metal * 255.0), 255)
                emissive[idx] = (0, 0, 0, 255)

            elif (tile_col, tile_row) == TILE_OPTIC:
                # Glossy optic visor / aperture lens with micro scanlines
                scan = 0.90 if (ly % 4 == 0) else 1.04
                if border < 2:
                    scan *= 0.78
                albedo[idx] = _tint(optic_rgb, scan)
                mr[idx] = (0, _clamp_byte(0.12 * 255.0), _clamp_byte(0.22 * 255.0), 255)
                emissive[idx] = _tint(optic_rgb, scan * 0.88)

            else:
                # Secondary telemetry emitter grid / thruster core
                grid = 0.86 if (lx % 8 == 0 or ly % 8 == 0) else 1.05
                if border < 2:
                    grid *= 0.76
                albedo[idx] = _tint(accent_rgb, grid)
                mr[idx] = (0, _clamp_byte(0.16 * 255.0), _clamp_byte(0.30 * 255.0), 255)
                emissive[idx] = _tint(accent_rgb, grid * 0.72)

    return (
        encode_rgba_png(size, size, albedo),
        encode_rgba_png(size, size, mr),
        encode_rgba_png(size, size, emissive),
    )


# ---------------------------------------------------------------------------
# Watertight 3D modular mesh builder
# ---------------------------------------------------------------------------

class MeshBuilder:
    """Accumulates watertight closed-manifold mechanical parts into one mesh."""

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
        self.add_tapered_box(
            cx=cx,
            cy=cy,
            cz=cz,
            bx=sx,
            bz=sz,
            tx=sx,
            tz=sz,
            sy=sy,
            tile=tile,
            rx=rx,
            ry=ry,
            rz=rz,
        )

    def add_tapered_box(
        self,
        cx: float,
        cy: float,
        cz: float,
        bx: float,
        bz: float,
        tx: float,
        tz: float,
        sy: float,
        tile: tuple[int, int],
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
        z_shift_top: float = 0.0,
    ) -> None:
        """Add a watertight trapezoidal armored prism centered at (cx, cy, cz)."""
        hbx, hbz = bx * 0.5, bz * 0.5
        htx, htz = tx * 0.5, tz * 0.5
        hy = sy * 0.5
        offset = (cx, cy, cz)
        local = [
            (-hbx, -hy, hbz),                    # 0: front-bottom-left
            (hbx, -hy, hbz),                     # 1: front-bottom-right
            (htx, hy, htz + z_shift_top),        # 2: front-top-right
            (-htx, hy, htz + z_shift_top),       # 3: front-top-left
            (-hbx, -hy, -hbz),                   # 4: back-bottom-left
            (hbx, -hy, -hbz),                    # 5: back-bottom-right
            (htx, hy, -htz + z_shift_top),       # 6: back-top-right
            (-htx, hy, -htz + z_shift_top),      # 7: back-top-left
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
        """Add a watertight regular polygon frustum, prism, cylinder, or cone."""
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
            for i in range(sides):
                j = (i + 1) % sides
                self.add_polygon(
                    (b_ring[i], b_ring[j], top_apex),
                    tile,
                    uvs=((i / sides, 1.0), ((i + 1) / sides, 1.0), ((i + 0.5) / sides, 0.0)),
                )
            self.add_polygon(list(reversed(b_ring)), tile)
        else:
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
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
    ) -> None:
        """Add a watertight closed torus ring in 'xy' or 'xz', with optional Euler tilt."""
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
                local_n = _v_norm((cv * cu, cv * su, sv / max(1e-6, minor_scale_depth)))
            else:
                local_p = (r_tot * cu, d_off, -r_tot * su)
                local_n = _v_norm((cv * cu, sv / max(1e-6, minor_scale_depth), -cv * su))
            return _xform_point(local_p, offset, rx, ry, rz), _v_norm(_rotate_xyz(local_n, rx, ry, rz))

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
                self.add_polygon(quad, tile, uvs=((u0, v0), (u1, v0), (u1, v1), (u0, v1)), normals=ns)

    def add_orb(
        self,
        cx: float,
        cy: float,
        cz: float,
        rad_x: float,
        rad_y: float,
        rad_z: float,
        slices: int,
        stacks: int,
        tile: tuple[int, int],
        smooth: bool = False,
    ) -> None:
        """Add a watertight faceted or smooth robotic sphere/ellipsoid core."""
        assert slices >= 6 and stacks >= 3
        top_p = (cx, cy + rad_y, cz)
        bot_p = (cx, cy - rad_y, cz)
        top_n = (0.0, 1.0, 0.0)
        bot_n = (0.0, -1.0, 0.0)

        rings_p: list[list[Vec3]] = []
        rings_n: list[list[Vec3]] = []
        for s in range(1, stacks):
            phi = math.pi * s / stacks
            sp, cp = math.sin(phi), math.cos(phi)
            rp: list[Vec3] = []
            rn: list[Vec3] = []
            for i in range(slices):
                theta = 2.0 * math.pi * i / slices
                ct, st = math.cos(theta), math.sin(theta)
                px = cx + rad_x * sp * ct
                py = cy + rad_y * cp
                pz = cz - rad_z * sp * st
                nx = (sp * ct) / max(1e-6, rad_x)
                ny = cp / max(1e-6, rad_y)
                nz = (-sp * st) / max(1e-6, rad_z)
                rp.append((px, py, pz))
                rn.append(_v_norm((nx, ny, nz)))
            rings_p.append(rp)
            rings_n.append(rn)

        # Top cap
        for i in range(slices):
            j = (i + 1) % slices
            ns = (rings_n[0][i], rings_n[0][j], top_n) if smooth else None
            self.add_polygon(
                (rings_p[0][i], rings_p[0][j], top_p),
                tile,
                uvs=((i / slices, 1.0 / stacks), ((i + 1) / slices, 1.0 / stacks), ((i + 0.5) / slices, 0.0)),
                normals=ns,
            )

        # Middle bands
        for r in range(len(rings_p) - 1):
            v0 = (r + 1) / stacks
            v1 = (r + 2) / stacks
            for i in range(slices):
                j = (i + 1) % slices
                u0, u1 = i / slices, (i + 1) / slices
                quad = (rings_p[r + 1][i], rings_p[r + 1][j], rings_p[r][j], rings_p[r][i])
                ns = (
                    (rings_n[r + 1][i], rings_n[r + 1][j], rings_n[r][j], rings_n[r][i])
                    if smooth
                    else None
                )
                self.add_polygon(quad, tile, uvs=((u0, v1), (u1, v1), (u1, v0), (u0, v0)), normals=ns)

        # Bottom cap
        last = len(rings_p) - 1
        for i in range(slices):
            j = (i + 1) % slices
            ns = (bot_n, rings_n[last][j], rings_n[last][i]) if smooth else None
            self.add_polygon(
                (bot_p, rings_p[last][j], rings_p[last][i]),
                tile,
                uvs=(((i + 0.5) / slices, 1.0), ((i + 1) / slices, last / stacks), (i / slices, last / stacks)),
                normals=ns,
            )

    def bounds(self) -> tuple[Vec3, Vec3]:
        assert self.positions, "mesh has no vertices"
        xs = [p[0] for p in self.positions]
        ys = [p[1] for p in self.positions]
        zs = [p[2] for p in self.positions]
        return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


# ---------------------------------------------------------------------------
# 15 Modular Non-Human Robot Part Builders (R15 compliant)
# ---------------------------------------------------------------------------

# --- Chassis (4) — local origin y = 0.0 at locomotion socket mount ---------

def _build_chassis_orb() -> MeshBuilder:
    """Spherical astrolabe / dual-gyro levitating drone core (`hover-sphere`, `drone`)."""
    m = MeshBuilder()
    # Lower mounting base collar resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.14, 0.18, 0.08, 8, TILE_TRIM)
    # Central faceted armored spherical core (center y = 0.34, radius = 0.27)
    m.add_orb(0.0, 0.34, 0.0, 0.27, 0.26, 0.27, slices=10, stacks=5, tile=TILE_CHASSIS, smooth=False)
    # Luminous equatorial telemetry core band
    m.add_frustum(0.0, 0.31, 0.0, 0.285, 0.285, 0.06, 10, TILE_OPTIC)
    # Twin orthogonal tilted gyroscopic orbital rings
    m.add_torus(0.0, 0.34, 0.0, 0.37, 0.026, 12, 4, TILE_TRIM, plane="xz", rx=math.radians(24.0), smooth=False)
    m.add_torus(0.0, 0.34, 0.0, 0.42, 0.022, 12, 4, TILE_ACCENT, plane="xy", ry=math.radians(32.0), smooth=False)
    # Four radial stabilizer sensor fins
    for i in range(4):
        ang = i * (math.pi * 0.5) + math.pi * 0.25
        fx = 0.30 * math.cos(ang)
        fz = -0.30 * math.sin(ang)
        m.add_box(fx, 0.34, fz, 0.05, 0.16, 0.12, TILE_TRIM, ry=ang)
    # Upper head socket collar (top y = 0.66)
    m.add_frustum(0.0, 0.58, 0.0, 0.16, 0.13, 0.08, 8, TILE_TRIM)
    return m


def _build_chassis_hex() -> MeshBuilder:
    """Low-profile hexagonal armored crawler carapace (`crawler`)."""
    m = MeshBuilder()
    # Hexagonal armored lower pan resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.34, 0.42, 0.14, 6, TILE_CHASSIS)
    # Beveled hexagonal upper maintenance carapace shell
    m.add_frustum(0.0, 0.14, 0.0, 0.44, 0.30, 0.22, 6, TILE_CHASSIS)
    m.add_frustum(0.0, 0.36, 0.0, 0.26, 0.20, 0.08, 6, TILE_TRIM)
    # Six radial mechanical leg-knuckle socket pods
    for i in range(6):
        ang = i * (math.pi / 3.0) + math.pi / 6.0
        kx = 0.41 * math.cos(ang)
        kz = -0.41 * math.sin(ang)
        m.add_box(kx, 0.14, kz, 0.12, 0.11, 0.10, TILE_TRIM, ry=ang)
    # Recessed front tri-optic status slit bar (+Z)
    m.add_box(0.0, 0.22, 0.37, 0.28, 0.06, 0.06, TILE_OPTIC)
    # Rear cooling heatsink louvers (-Z)
    for sx in (-0.11, 0.0, 0.11):
        m.add_box(sx, 0.24, -0.35, 0.05, 0.12, 0.08, TILE_ACCENT)
    # Dorsal head turret ring (top y = 0.48)
    m.add_frustum(0.0, 0.44, 0.0, 0.15, 0.14, 0.04, 6, TILE_OPTIC)
    return m


def _build_chassis_monolith() -> MeshBuilder:
    """Heavy chamfered bastion / obsidian titanium torso (`mech`, `android`)."""
    m = MeshBuilder()
    # Armored waist actuator column resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.18, 0.21, 0.18, 8, TILE_TRIM)
    # Broad chamfered trapezoidal heavy torso block
    m.add_tapered_box(0.0, 0.44, 0.0, 0.42, 0.30, 0.56, 0.36, 0.52, TILE_CHASSIS)
    # Recessed luminous hexagonal chest arc-core (+Z)
    m.add_frustum(0.0, 0.44, 0.19, 0.11, 0.10, 0.05, 6, TILE_TRIM, rx=math.pi * 0.5)
    m.add_frustum(0.0, 0.44, 0.21, 0.075, 0.065, 0.04, 6, TILE_OPTIC, rx=math.pi * 0.5)
    # Twin heavy angular shoulder pauldrons & glowing trim inlays
    for sx, tilt in ((-0.37, 14.0), (0.37, -14.0)):
        m.add_tapered_box(sx, 0.58, 0.0, 0.18, 0.28, 0.24, 0.32, 0.22, TILE_CHASSIS, rz=math.radians(tilt))
        m.add_box(sx, 0.69, 0.0, 0.18, 0.04, 0.24, TILE_ACCENT, rz=math.radians(tilt))
        # Articulated mechanical piston arm strut & industrial clamp pod (strictly non-human)
        m.add_frustum(sx * 1.05, 0.24, 0.02, 0.055, 0.070, 0.24, 6, TILE_TRIM)
        m.add_box(sx * 1.05, 0.18, 0.04, 0.11, 0.12, 0.13, TILE_CHASSIS)
    # Dorsal spine stabilizer plate (-Z)
    m.add_box(0.0, 0.46, -0.19, 0.24, 0.36, 0.06, TILE_TRIM)
    # Armored neck collar (top y = 0.78)
    m.add_frustum(0.0, 0.70, 0.0, 0.16, 0.13, 0.08, 8, TILE_TRIM)
    return m


def _build_chassis_biped() -> MeshBuilder:
    """Agile tapered alloy biped frame (`biped`)."""
    m = MeshBuilder()
    # Compact articulated waist gimbal resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.13, 0.15, 0.14, 8, TILE_TRIM)
    # Lean V-tapered aerodynamic chassis core
    m.add_tapered_box(0.0, 0.38, 0.02, 0.26, 0.20, 0.40, 0.26, 0.48, TILE_CHASSIS, z_shift_top=0.03)
    # Forward-swept luminous chest telemetry bar (+Z)
    m.add_box(0.0, 0.44, 0.16, 0.22, 0.07, 0.05, TILE_OPTIC, rx=math.radians(-10.0))
    # Compact swept shoulder aero-baffles & mechanical actuator arms
    for sx, tilt in ((-0.26, 18.0), (0.26, -18.0)):
        m.add_tapered_box(sx, 0.52, 0.0, 0.11, 0.18, 0.16, 0.20, 0.15, TILE_TRIM, rz=math.radians(tilt))
        m.add_frustum(sx * 1.06, 0.22, 0.0, 0.042, 0.050, 0.24, 6, TILE_CHASSIS)
        m.add_box(sx * 1.06, 0.18, 0.02, 0.075, 0.08, 0.09, TILE_ACCENT)
    # Dorsal aero-ridge (-Z)
    m.add_box(0.0, 0.42, -0.14, 0.12, 0.30, 0.08, TILE_TRIM)
    # Elevated neck gimbal ring (top y = 0.68)
    m.add_frustum(0.0, 0.62, 0.02, 0.11, 0.09, 0.06, 8, TILE_TRIM)
    return m


# --- Head / Optic (4) — local origin y = 0.0 at neck socket ----------------

def _build_head_visor() -> MeshBuilder:
    """Featureless mechanical cowl with luminous scanner visor (`visor`, `face-screen`)."""
    m = MeshBuilder()
    # Neck gimbal post resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.075, 0.068, 0.08, 8, TILE_TRIM)
    # Faceted angular cranial armor shell (strictly non-human featureless wedge)
    m.add_tapered_box(0.0, 0.20, 0.0, 0.22, 0.24, 0.26, 0.28, 0.24, TILE_CHASSIS, z_shift_top=0.02)
    # Angular mechanical brow cowl overhanging visor
    m.add_box(0.0, 0.31, 0.05, 0.28, 0.05, 0.26, TILE_TRIM, rx=math.radians(6.0))
    # Recessed luminous horizontal scanner visor (+Z)
    m.add_box(0.0, 0.22, 0.15, 0.23, 0.09, 0.04, TILE_OPTIC)
    # Twin swept lateral telemetry ear-fins
    for sx in (-0.15, 0.15):
        m.add_box(sx, 0.24, -0.02, 0.04, 0.14, 0.12, TILE_ACCENT, rx=math.radians(-18.0))
    return m


def _build_head_lens() -> MeshBuilder:
    """Multi-element concentric optical aperture lens assembly (`lens`)."""
    m = MeshBuilder()
    # Neck gimbal pedestal resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.08, 0.07, 0.08, 8, TILE_TRIM)
    # Cylindrical armored optical housing
    m.add_frustum(0.0, 0.08, -0.02, 0.14, 0.14, 0.24, 10, TILE_CHASSIS)
    # Protruding concentric metallic lens barrel (+Z)
    m.add_frustum(0.0, 0.20, 0.11, 0.11, 0.095, 0.14, 10, TILE_TRIM, rx=math.pi * 0.5)
    # Luminous multi-element optical lens core (+Z)
    m.add_frustum(0.0, 0.20, 0.18, 0.072, 0.068, 0.04, 10, TILE_OPTIC, rx=math.pi * 0.5)
    # Top rangefinder fin & glowing status tally bar
    m.add_box(0.0, 0.35, 0.0, 0.06, 0.07, 0.18, TILE_TRIM)
    m.add_box(0.0, 0.39, 0.04, 0.04, 0.03, 0.09, TILE_ACCENT)
    return m


def _build_head_radar() -> MeshBuilder:
    """Concave parabolic radar dish head (`dish`)."""
    m = MeshBuilder()
    # Azimuth rotator turret base resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.09, 0.08, 0.10, 8, TILE_TRIM)
    # Support yoke housing
    m.add_box(0.0, 0.18, -0.05, 0.16, 0.16, 0.14, TILE_CHASSIS)
    # Stepped 8-sided parabolic radar reflector dish facing +Z
    m.add_frustum(0.0, 0.24, 0.03, 0.11, 0.23, 0.09, 8, TILE_CHASSIS, rx=math.pi * 0.5)
    m.add_frustum(0.0, 0.24, 0.09, 0.23, 0.25, 0.04, 8, TILE_TRIM, rx=math.pi * 0.5)
    # Forward focal feedhorn spire & glowing transceiver tip
    m.add_frustum(0.0, 0.24, 0.14, 0.04, 0.02, 0.14, 6, TILE_TRIM, rx=math.pi * 0.5)
    m.add_frustum(0.0, 0.24, 0.21, 0.038, 0.028, 0.04, 6, TILE_OPTIC, rx=math.pi * 0.5)
    # Twin directional owl-crest telemetry antennae
    for sx, tilt in ((-0.12, 18.0), (0.12, -18.0)):
        m.add_box(sx, 0.38, -0.02, 0.035, 0.16, 0.04, TILE_ACCENT, rz=math.radians(tilt))
    return m


def _build_head_crown() -> MeshBuilder:
    """Stepped geometric sensor antenna-crown head (`antenna-crown`)."""
    m = MeshBuilder()
    # Neck pedestal resting at y = 0.0
    m.add_frustum(0.0, 0.00, 0.0, 0.08, 0.08, 0.07, 8, TILE_TRIM)
    # Octagonal porcelain/armored council sensor plinth
    m.add_frustum(0.0, 0.07, 0.0, 0.14, 0.12, 0.20, 8, TILE_CHASSIS)
    # Minimal vertical luminous council vote-slit (+Z)
    m.add_box(0.0, 0.17, 0.13, 0.045, 0.13, 0.03, TILE_OPTIC)
    # Floating geometric sensor crown ring
    m.add_torus(0.0, 0.31, 0.0, 0.16, 0.022, 10, 4, TILE_TRIM, plane="xz", smooth=False)
    # Three stepped vertical spire sensor prongs
    for ang_deg, h in ((90.0, 0.14), (210.0, 0.11), (330.0, 0.11)):
        rad = math.radians(ang_deg)
        px = 0.14 * math.cos(rad)
        pz = -0.14 * math.sin(rad)
        m.add_frustum(px, 0.27, pz, 0.022, 0.012, h, 6, TILE_TRIM)
        m.add_frustum(px, 0.27 + h, pz, 0.024, 0.00, 0.04, 6, TILE_ACCENT)
    return m


# --- Locomotion / Base (3) — local origin y = 0.0 at ground plane ----------

def _build_loco_hover() -> MeshBuilder:
    """Magnetic levitation / ion repulsor hover ring (`hover`)."""
    m = MeshBuilder()
    # Downward vector ion-plume emitter cone (hovers at y = 0.12 clearance)
    m.add_frustum(0.0, 0.12, 0.0, 0.08, 0.18, 0.10, 8, TILE_ACCENT)
    # Concentric armored levitation shroud torus
    m.add_torus(0.0, 0.26, 0.0, 0.32, 0.055, 12, 6, TILE_CHASSIS, plane="xz", smooth=False)
    # Glowing inner magnetic repulsor ring
    m.add_torus(0.0, 0.24, 0.0, 0.23, 0.026, 12, 4, TILE_OPTIC, plane="xz", smooth=False)
    # Four radial thruster stabilizer vanes linking ring to central pylon
    for i in range(4):
        ang = i * (math.pi * 0.5)
        vx = 0.22 * math.cos(ang)
        vz = -0.22 * math.sin(ang)
        m.add_box(vx, 0.29, vz, 0.22, 0.06, 0.07, TILE_TRIM, ry=ang)
    # Central chassis socket pylon up to y = 0.48
    m.add_frustum(0.0, 0.22, 0.0, 0.16, 0.15, 0.26, 8, TILE_TRIM)
    return m


def _build_loco_treads() -> MeshBuilder:
    """Armored omni-wheel / crawler tread undercarriage (`wheels`, `six-legs`)."""
    m = MeshBuilder()
    # Twin heavy armored tread sponsons resting flush at y = 0.0
    for sx in (-0.30, 0.30):
        m.add_tapered_box(sx, 0.14, 0.0, 0.16, 0.58, 0.18, 0.46, 0.28, TILE_CHASSIS)
        # Front & rear omni-drive wheel hubs
        for sz in (-0.19, 0.19):
            m.add_frustum(sx, 0.12, sz, 0.10, 0.10, 0.21, 8, TILE_TRIM, rz=math.pi * 0.5)
        # Glowing track status bar
        m.add_box(sx, 0.15, 0.0, 0.20, 0.04, 0.26, TILE_ACCENT)
    # Central armored suspension bridge & magnetic floor-clamp bumpers
    m.add_box(0.0, 0.22, 0.0, 0.46, 0.14, 0.38, TILE_TRIM)
    for sz in (-0.23, 0.23):
        m.add_box(0.0, 0.18, sz, 0.34, 0.08, 0.08, TILE_CHASSIS)
    # Four angled crawler stabilizer outrigger struts
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            m.add_box(
                sx * 0.42,
                0.12,
                sz * 0.24,
                0.16,
                0.08,
                0.08,
                TILE_TRIM,
                rz=math.radians(-sx * 24.0),
            )
    # Central chassis turret pedestal up to y = 0.42
    m.add_frustum(0.0, 0.29, 0.0, 0.20, 0.18, 0.13, 8, TILE_TRIM)
    return m


def _build_loco_biped() -> MeshBuilder:
    """Reverse-joint articulated mechanical biped legs (`stride`)."""
    m = MeshBuilder()
    # Armored hip yoke crossbar (top socket at y = 0.62)
    m.add_box(0.0, 0.57, 0.0, 0.40, 0.10, 0.18, TILE_TRIM)
    for sx in (-0.18, 0.18):
        # Upper mechanical thigh strut (angled slightly forward)
        m.add_box(sx, 0.43, 0.03, 0.11, 0.24, 0.12, TILE_CHASSIS, rx=math.radians(-12.0))
        # Hydraulic piston knee drum
        m.add_frustum(sx, 0.31, 0.05, 0.065, 0.065, 0.14, 8, TILE_TRIM, rz=math.pi * 0.5)
        # Reverse-joint lower shin blade
        m.add_tapered_box(sx, 0.18, -0.01, 0.08, 0.09, 0.11, 0.11, 0.24, TILE_CHASSIS, rx=math.radians(14.0))
        # Luminous ankle damper collar
        m.add_box(sx, 0.09, 0.00, 0.10, 0.04, 0.11, TILE_ACCENT)
        # Grounded armored dual-pad stabilizer foot flush at y = 0.0
        m.add_tapered_box(sx, 0.035, 0.04, 0.14, 0.28, 0.11, 0.20, 0.07, TILE_TRIM)
    return m


# --- Accessory / Back Module (4) — local origin (0, 0, 0) at dorsal socket -

def _build_acc_antenna() -> MeshBuilder:
    """Segmented dorsal telemetry broadcast antenna mast (`antenna-mast`)."""
    m = MeshBuilder()
    # Armored dorsal transceiver housing mounted against z = 0.0
    m.add_box(0.0, 0.04, -0.09, 0.20, 0.24, 0.14, TILE_CHASSIS)
    m.add_box(0.0, 0.04, -0.17, 0.12, 0.14, 0.04, TILE_ACCENT)
    # Stepped telescopic broadcast mast rising +Y
    m.add_frustum(0.0, 0.16, -0.10, 0.036, 0.026, 0.34, 6, TILE_TRIM)
    m.add_frustum(0.0, 0.50, -0.10, 0.022, 0.014, 0.26, 6, TILE_TRIM)
    # Twin horizontal phased-array telemetry crossbars
    m.add_box(0.0, 0.42, -0.10, 0.28, 0.03, 0.04, TILE_TRIM)
    m.add_box(0.0, 0.60, -0.10, 0.18, 0.025, 0.035, TILE_TRIM)
    # Glowing beacon crystal apex
    m.add_frustum(0.0, 0.76, -0.10, 0.036, 0.00, 0.09, 6, TILE_OPTIC)
    return m


def _build_acc_wings() -> MeshBuilder:
    """Twin swept dorsal repulsor thruster vanes / cyber-wings (`thrusters`)."""
    m = MeshBuilder()
    # Central dorsal repulsor manifold
    m.add_tapered_box(0.0, 0.02, -0.09, 0.18, 0.14, 0.24, 0.16, 0.26, TILE_CHASSIS)
    for sx, yaw in ((-1.0, 18.0), (1.0, -18.0)):
        # Upper swept metallic wing pylon
        m.add_box(
            sx * 0.28,
            0.14,
            -0.16,
            0.38,
            0.09,
            0.06,
            TILE_TRIM,
            ry=math.radians(yaw),
            rz=math.radians(sx * 24.0),
        )
        # Luminous plasma wing blade
        m.add_box(
            sx * 0.36,
            0.18,
            -0.20,
            0.44,
            0.05,
            0.03,
            TILE_OPTIC,
            ry=math.radians(yaw),
            rz=math.radians(sx * 24.0),
        )
        # Lower angled repulsor nozzle pod
        m.add_frustum(sx * 0.13, -0.16, -0.13, 0.055, 0.038, 0.14, 6, TILE_TRIM, rx=math.radians(-14.0))
        m.add_frustum(sx * 0.13, -0.20, -0.15, 0.044, 0.030, 0.05, 6, TILE_ACCENT, rx=math.radians(-14.0))
    return m


def _build_acc_camera() -> MeshBuilder:
    """Broadcast cinema camera yoke / hard-shell courier pack (`camera`, `satchel`)."""
    m = MeshBuilder()
    # Hard-shell armored document satchel / recorder pack
    m.add_tapered_box(0.0, 0.00, -0.11, 0.26, 0.16, 0.28, 0.18, 0.28, TILE_CHASSIS)
    # Metallic retention straps & courier latch
    for sx in (-0.08, 0.08):
        m.add_box(sx, 0.00, -0.20, 0.035, 0.26, 0.03, TILE_TRIM)
    m.add_box(0.0, 0.06, -0.21, 0.14, 0.04, 0.03, TILE_ACCENT)
    # Articulated shoulder boom-arm carrying broadcast cinema camera pod
    m.add_box(0.18, 0.18, -0.10, 0.05, 0.24, 0.05, TILE_TRIM, rz=math.radians(-18.0))
    m.add_box(0.24, 0.32, -0.02, 0.14, 0.12, 0.18, TILE_CHASSIS)
    # Trapezoidal matte-box hood & luminous cinema lens (+Z)
    m.add_tapered_box(0.24, 0.32, 0.11, 0.10, 0.09, 0.14, 0.12, 0.09, TILE_TRIM, rx=math.pi * 0.5)
    m.add_frustum(0.24, 0.32, 0.10, 0.045, 0.040, 0.04, 8, TILE_OPTIC, rx=math.pi * 0.5)
    # Top REC tally light bar
    m.add_box(0.24, 0.40, 0.00, 0.09, 0.03, 0.05, TILE_ACCENT)
    return m


def _build_acc_shield() -> MeshBuilder:
    """Twin bastion tower blast-shields & articulated manipulator tool-arm (`tool-arm`)."""
    m = MeshBuilder()
    # Heavy dorsal servo pack
    m.add_box(0.0, 0.04, -0.10, 0.24, 0.28, 0.16, TILE_CHASSIS)
    # Twin flanking hexagonal armored tower blast-shield mounts
    for sx, yaw in ((-0.32, -22.0), (0.32, 22.0)):
        m.add_box(sx * 0.62, 0.06, -0.10, 0.16, 0.06, 0.06, TILE_TRIM)
        m.add_tapered_box(sx, 0.06, -0.04, 0.14, 0.06, 0.18, 0.06, 0.42, TILE_CHASSIS, ry=math.radians(yaw))
        m.add_box(sx, 0.06, -0.01, 0.05, 0.32, 0.03, TILE_ACCENT, ry=math.radians(yaw))
    # Overhead articulated multi-axis manipulator tool-arm
    m.add_box(0.0, 0.24, -0.14, 0.07, 0.22, 0.07, TILE_TRIM, rx=math.radians(24.0))
    m.add_box(0.0, 0.38, -0.06, 0.06, 0.06, 0.24, TILE_TRIM, rx=math.radians(-16.0))
    # Precision optical/welding emitter tip
    m.add_frustum(0.0, 0.39, 0.08, 0.042, 0.022, 0.09, 6, TILE_OPTIC, rx=math.pi * 0.5)
    return m


# ---------------------------------------------------------------------------
# Part Registry & Schema Mapping (`agent-recipe.schema.json` + `art-bible.json`)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PartSpec:
    part_id: str
    filename: str
    category: str  # "chassis" | "head" | "locomotion" | "accessory"
    title: str
    description: str
    schema_enums: tuple[str, ...]
    sockets: dict[str, list[float]]
    builder: Callable[[], MeshBuilder]


PART_SPECS: tuple[PartSpec, ...] = (
    # Chassis (4)
    PartSpec(
        part_id="chassis-orb",
        filename="chassis-orb.glb",
        category="chassis",
        title="Orbital Astrolabe & Dual-Gyro Drone Chassis",
        description="Faceted spherical mechanical core with counter-tilted gyroscopic rings and luminous equatorial arc-band.",
        schema_enums=("hover-sphere", "drone"),
        sockets={
            "locomotion": [0.0, 0.0, 0.0],
            "head": [0.0, 0.66, 0.0],
            "back": [0.0, 0.36, -0.28],
            "trim": [0.0, 0.34, 0.29],
        },
        builder=_build_chassis_orb,
    ),
    PartSpec(
        part_id="chassis-hex",
        filename="chassis-hex.glb",
        category="chassis",
        title="Hexagonal Armored Crawler Carapace Chassis",
        description="Low-profile hexagonal maintenance carapace with six radial leg-knuckle pods and recessed front optic bar.",
        schema_enums=("crawler",),
        sockets={
            "locomotion": [0.0, 0.0, 0.0],
            "head": [0.0, 0.48, 0.0],
            "back": [0.0, 0.26, -0.36],
            "trim": [0.0, 0.22, 0.40],
        },
        builder=_build_chassis_hex,
    ),
    PartSpec(
        part_id="chassis-monolith",
        filename="chassis-monolith.glb",
        category="chassis",
        title="Heavy Chamfered Bastion & Titanium Mech Chassis",
        description="Armored trapezoidal heavy torso with hexagonal chest arc-core, angular shoulder pauldrons, and mechanical piston pods.",
        schema_enums=("mech", "android"),
        sockets={
            "locomotion": [0.0, 0.0, 0.0],
            "head": [0.0, 0.78, 0.0],
            "back": [0.0, 0.48, -0.22],
            "trim": [0.0, 0.44, 0.24],
        },
        builder=_build_chassis_monolith,
    ),
    PartSpec(
        part_id="chassis-biped",
        filename="chassis-biped.glb",
        category="chassis",
        title="Agile Tapered Alloy Biped Chassis",
        description="Aerodynamic V-tapered mechanical frame with forward chest fairing, compact shoulder baffles, and telemetry bar.",
        schema_enums=("biped",),
        sockets={
            "locomotion": [0.0, 0.0, 0.0],
            "head": [0.0, 0.68, 0.02],
            "back": [0.0, 0.42, -0.18],
            "trim": [0.0, 0.44, 0.19],
        },
        builder=_build_chassis_biped,
    ),
    # Head / Optic (4)
    PartSpec(
        part_id="head-visor",
        filename="head-visor.glb",
        category="head",
        title="Angular Mechanical Scanner Visor Head",
        description="Featureless industrial armor cowl with recessed luminous scanner visor bar and swept lateral telemetry fins.",
        schema_enums=("visor", "face-screen"),
        sockets={"mount": [0.0, 0.0, 0.0], "optic_center": [0.0, 0.22, 0.17]},
        builder=_build_head_visor,
    ),
    PartSpec(
        part_id="head-lens",
        filename="head-lens.glb",
        category="head",
        title="Concentric Optical Aperture Lens Head",
        description="Cylindrical armored sensor turret with protruding stepped lens barrel, glowing optical aperture, and top rangefinder.",
        schema_enums=("lens",),
        sockets={"mount": [0.0, 0.0, 0.0], "optic_center": [0.0, 0.20, 0.20]},
        builder=_build_head_lens,
    ),
    PartSpec(
        part_id="head-radar",
        filename="head-radar.glb",
        category="head",
        title="Parabolic Radar Dish Turret Head",
        description="Azimuth-mounted faceted parabolic reflector dish with focal feedhorn emitter and twin directional crest antennae.",
        schema_enums=("dish",),
        sockets={"mount": [0.0, 0.0, 0.0], "optic_center": [0.0, 0.24, 0.23]},
        builder=_build_head_radar,
    ),
    PartSpec(
        part_id="head-crown",
        filename="head-crown.glb",
        category="head",
        title="Geometric Sensor Antenna-Crown Head",
        description="Octagonal armored sensor plinth with vertical council status slit, floating crown halo, and triple sensor spires.",
        schema_enums=("antenna-crown",),
        sockets={"mount": [0.0, 0.0, 0.0], "optic_center": [0.0, 0.17, 0.15]},
        builder=_build_head_crown,
    ),
    # Locomotion / Base (3)
    PartSpec(
        part_id="loco-hover",
        filename="loco-hover.glb",
        category="locomotion",
        title="Magnetic Levitation Ion-Repulsor Base",
        description="Concentric armored hover shroud torus, glowing magnetic repulsor ring, downward ion plume cone, and stabilizer vanes.",
        schema_enums=("hover",),
        sockets={"ground": [0.0, 0.0, 0.0], "chassis": [0.0, 0.48, 0.0]},
        builder=_build_loco_hover,
    ),
    PartSpec(
        part_id="loco-treads",
        filename="loco-treads.glb",
        category="locomotion",
        title="Armored Omni-Wheel & Crawler Tread Base",
        description="Twin heavy track sponsons with omni-drive hubs, magnetic floor clamps, and four crawler stabilizer outriggers.",
        schema_enums=("wheels", "six-legs"),
        sockets={"ground": [0.0, 0.0, 0.0], "chassis": [0.0, 0.42, 0.0]},
        builder=_build_loco_treads,
    ),
    PartSpec(
        part_id="loco-biped",
        filename="loco-biped.glb",
        category="locomotion",
        title="Reverse-Joint Mechanical Biped Legs",
        description="Articulated reverse-joint robotic legs with hydraulic knee drums, glowing ankle dampers, and wide stabilizer feet.",
        schema_enums=("stride",),
        sockets={"ground": [0.0, 0.0, 0.0], "chassis": [0.0, 0.62, 0.0]},
        builder=_build_loco_biped,
    ),
    # Accessory / Back Module (4)
    PartSpec(
        part_id="acc-antenna",
        filename="acc-antenna.glb",
        category="accessory",
        title="Segmented Dorsal Broadcast Antenna Mast",
        description="Armored transceiver pack with stepped telescopic spire, dual phased-array crossbars, and luminous beacon crystal.",
        schema_enums=("antenna-mast",),
        sockets={"mount": [0.0, 0.0, 0.0], "beacon_tip": [0.0, 0.85, -0.10]},
        builder=_build_acc_antenna,
    ),
    PartSpec(
        part_id="acc-wings",
        filename="acc-wings.glb",
        category="accessory",
        title="Twin Swept Dorsal Repulsor Thruster Wings",
        description="Central dorsal repulsor manifold with symmetric swept metallic pylons, glowing plasma vanes, and exhaust nozzles.",
        schema_enums=("thrusters",),
        sockets={"mount": [0.0, 0.0, 0.0]},
        builder=_build_acc_wings,
    ),
    PartSpec(
        part_id="acc-camera",
        filename="acc-camera.glb",
        category="accessory",
        title="Broadcast Cinema Camera Yoke & Courier Pack",
        description="Hard-shell modular courier satchel pack with articulated boom-mounted broadcast cinema camera and matte-box hood.",
        schema_enums=("camera", "satchel"),
        sockets={"mount": [0.0, 0.0, 0.0], "lens_tip": [0.24, 0.32, 0.14]},
        builder=_build_acc_camera,
    ),
    PartSpec(
        part_id="acc-shield",
        filename="acc-shield.glb",
        category="accessory",
        title="Twin Bastion Blast-Shields & Manipulator Tool-Arm",
        description="Heavy dorsal servo pack flanked by angled tower blast-shields and an overhead precision manipulator tool-arm.",
        schema_enums=("tool-arm",),
        sockets={"mount": [0.0, 0.0, 0.0], "emitter_tip": [0.0, 0.39, 0.13]},
        builder=_build_acc_shield,
    ),
)

# Canonical 12 emissive palettes matching `agent-recipe.schema.json` + `art-bible.json`
PALETTE_TABLE: dict[str, dict[str, Any]] = {
    "cyan": {"primary": "#0F172A", "secondary": "#1E293B", "accent": "#00E5FF", "emissive_intensity": 2.10},
    "gold": {"primary": "#2A2D34", "secondary": "#434956", "accent": "#F59E0B", "emissive_intensity": 1.85},
    "blue": {"primary": "#F1F5F9", "secondary": "#1E293B", "accent": "#3B82F6", "emissive_intensity": 2.00},
    "emerald": {"primary": "#CBD5E1", "secondary": "#334155", "accent": "#10B981", "emissive_intensity": 1.90},
    "amber": {"primary": "#27272A", "secondary": "#52525B", "accent": "#F97316", "emissive_intensity": 1.80},
    "teal": {"primary": "#1E293B", "secondary": "#334155", "accent": "#14B8A6", "emissive_intensity": 1.85},
    "magenta": {"primary": "#18181B", "secondary": "#3F3F46", "accent": "#EC4899", "emissive_intensity": 1.95},
    "white-gold": {"primary": "#F8FAFC", "secondary": "#C8A24A", "accent": "#FEF08A", "emissive_intensity": 1.65},
    "leaf": {"primary": "#1F2D24", "secondary": "#374151", "accent": "#22C55E", "emissive_intensity": 1.85},
    "crimson": {"primary": "#111114", "secondary": "#27272A", "accent": "#EF4444", "emissive_intensity": 2.20},
    "coral": {"primary": "#1F2937", "secondary": "#4B5563", "accent": "#FB7185", "emissive_intensity": 1.80},
    "violet": {"primary": "#1E1B2E", "secondary": "#312E81", "accent": "#A855F7", "emissive_intensity": 2.05},
}

# Full `agent-recipe.schema.json` (6 chassis x 6 heads x 4 locomotions x 4 backs) mapping
SCHEMA_SLOTS: dict[str, dict[str, dict[str, Any]]] = {
    "chassis": {
        "android": {"part_id": "chassis-monolith", "scale": [0.84, 1.00, 0.86], "skeleton": "skel-chassis-monolith"},
        "mech": {"part_id": "chassis-monolith", "scale": [1.14, 1.08, 1.12], "skeleton": "skel-chassis-monolith"},
        "drone": {"part_id": "chassis-orb", "scale": [0.96, 0.86, 0.96], "skeleton": "skel-chassis-orb"},
        "biped": {"part_id": "chassis-biped", "scale": [1.00, 1.00, 1.00], "skeleton": "skel-chassis-biped"},
        "hover-sphere": {"part_id": "chassis-orb", "scale": [1.04, 1.04, 1.04], "skeleton": "skel-chassis-orb"},
        "crawler": {"part_id": "chassis-hex", "scale": [1.06, 1.00, 1.06], "skeleton": "skel-chassis-hex"},
    },
    "head": {
        "visor": {"part_id": "head-visor", "scale": [1.00, 1.00, 1.00]},
        "lens": {"part_id": "head-lens", "scale": [1.00, 1.00, 1.00]},
        "dish": {"part_id": "head-radar", "scale": [1.00, 1.00, 1.00]},
        "face-screen": {"part_id": "head-visor", "scale": [0.94, 1.14, 0.94]},
        "antenna-crown": {"part_id": "head-crown", "scale": [1.00, 1.00, 1.00]},
        "camera": {"part_id": "head-lens", "scale": [1.08, 0.96, 1.18]},
    },
    "locomotion": {
        "stride": {"part_id": "loco-biped", "scale": [1.00, 1.00, 1.00], "hover_clearance_m": 0.0},
        "hover": {"part_id": "loco-hover", "scale": [1.00, 1.00, 1.00], "hover_clearance_m": 0.12},
        "wheels": {"part_id": "loco-treads", "scale": [1.00, 1.00, 1.00], "hover_clearance_m": 0.0},
        "six-legs": {"part_id": "loco-treads", "scale": [1.14, 0.92, 1.08], "hover_clearance_m": 0.0},
    },
    "back": {
        "satchel": {"part_id": "acc-camera", "scale": [0.94, 0.96, 0.94]},
        "thrusters": {"part_id": "acc-wings", "scale": [1.00, 1.00, 1.00]},
        "antenna-mast": {"part_id": "acc-antenna", "scale": [1.00, 1.00, 1.00]},
        "tool-arm": {"part_id": "acc-shield", "scale": [1.00, 1.00, 1.00]},
    },
}


# ---------------------------------------------------------------------------
# Pure-Python glTF 2.0 binary (.glb) encoders (single part & combined kit)
# ---------------------------------------------------------------------------

def _pad4(data: bytearray | bytes, pad_byte: bytes = b"\x00") -> bytes:
    rem = len(data) % 4
    if rem == 0:
        return bytes(data)
    return bytes(data) + pad_byte * (4 - rem)


def _pack_mesh_buffers(mesh: MeshBuilder) -> tuple[bytes, bytes, bytes, bytes, int]:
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

    return bytes(pos_bytes), bytes(nrm_bytes), bytes(uv_bytes), bytes(idx_bytes), idx_comp_type


def _shared_material_json(bv_albedo: int, bv_mr: int, bv_emissive: int) -> dict[str, Any]:
    return {
        "materials": [
            {
                "name": SHARED_MATERIAL_NAME,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 1.0,
                    "roughnessFactor": 1.0,
                    "metallicRoughnessTexture": {"index": 1},
                },
                "emissiveFactor": [1.0, 1.0, 1.0],
                "emissiveTexture": {"index": 2},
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
            {"name": "robot-factory-albedo-atlas", "mimeType": "image/png", "bufferView": bv_albedo},
            {"name": "robot-factory-mr-atlas", "mimeType": "image/png", "bufferView": bv_mr},
            {"name": "robot-factory-emissive-atlas", "mimeType": "image/png", "bufferView": bv_emissive},
        ],
        "textures": [
            {"sampler": 0, "source": 0},
            {"sampler": 0, "source": 1},
            {"sampler": 0, "source": 2},
        ],
    }


def _pack_glb_container(gltf: dict[str, Any], bin_padded: bytes) -> bytes:
    json_raw = json.dumps(gltf, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    json_padded = _pad4(json_raw, b" ")
    total_length = 12 + 8 + len(json_padded) + 8 + len(bin_padded)
    header = struct.pack("<III", GLB_MAGIC, GLB_VERSION, total_length)
    json_hdr = struct.pack("<II", len(json_padded), CHUNK_JSON)
    bin_hdr = struct.pack("<II", len(bin_padded), CHUNK_BIN)
    return header + json_hdr + json_padded + bin_hdr + bin_padded


def encode_part_glb(
    spec: PartSpec,
    mesh: MeshBuilder,
    atlases: tuple[bytes, bytes, bytes],
) -> bytes:
    """Encode a single modular robot part + shared PBR atlas into a glTF 2.0 .glb binary."""
    pos_bytes, nrm_bytes, uv_bytes, idx_bytes, idx_comp_type = _pack_mesh_buffers(mesh)
    albedo_png, mr_png, emissive_png = atlases

    bin_buf = bytearray()
    buffer_views: list[dict[str, int]] = []

    def append_view(raw: bytes, target: int | None) -> int:
        rem = len(bin_buf) % 4
        if rem:
            bin_buf.extend(b"\x00" * (4 - rem))
        offset = len(bin_buf)
        bin_buf.extend(raw)
        view: dict[str, int] = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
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
    bv_mr = append_view(mr_png, None)
    bv_emissive = append_view(emissive_png, None)

    bin_padded = _pad4(bin_buf, b"\x00")
    bmin, bmax = mesh.bounds()

    gltf: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": GENERATOR_TAG,
            "copyright": "Owner-authored (MIT OR CC0-1.0) - Sudeep-DigitalTwin",
            "extras": {
                "schema": "sdt.robot-factory-part/1",
                "task": TASK_ID,
                "part_id": spec.part_id,
                "category": spec.category,
                "schema_enums": list(spec.schema_enums),
                "r15_non_human": True,
                "draw_calls": 1,
                "instancing_ready": True,
                "shared_material": SHARED_MATERIAL_NAME,
                "sockets": spec.sockets,
                "source_script": SOURCE_REL_PATH,
            },
        },
        "scene": 0,
        "scenes": [{"name": spec.part_id, "nodes": [0]}],
        "nodes": [
            {
                "name": spec.part_id,
                "mesh": 0,
                "extras": {
                    "category": spec.category,
                    "schema_enums": list(spec.schema_enums),
                    "sockets": spec.sockets,
                    "r15_non_human": True,
                },
            }
        ],
        **_shared_material_json(bv_albedo, bv_mr, bv_emissive),
        "meshes": [
            {
                "name": spec.part_id,
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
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
    return _pack_glb_container(gltf, bin_padded)


def encode_combined_kit_glb(
    part_meshes: Sequence[tuple[PartSpec, MeshBuilder]],
    atlases: tuple[bytes, bytes, bytes],
) -> bytes:
    """Encode all 15 modular robot sub-meshes into `robot-factory-kit.glb` on 1 shared PBR atlas."""
    albedo_png, mr_png, emissive_png = atlases

    bin_buf = bytearray()
    buffer_views: list[dict[str, int]] = []
    accessors: list[dict[str, Any]] = []
    meshes_json: list[dict[str, Any]] = []
    nodes_json: list[dict[str, Any]] = [
        {
            "name": "robot-factory-kit",
            "children": list(range(1, len(part_meshes) + 1)),
            "extras": {"r15_non_human": True, "shared_material": SHARED_MATERIAL_NAME},
        }
    ]

    def append_view(raw: bytes, target: int | None) -> int:
        rem = len(bin_buf) % 4
        if rem:
            bin_buf.extend(b"\x00" * (4 - rem))
        offset = len(bin_buf)
        bin_buf.extend(raw)
        view: dict[str, int] = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target is not None:
            view["target"] = target
        bv_idx = len(buffer_views)
        buffer_views.append(view)
        return bv_idx

    for mesh_idx, (spec, mesh) in enumerate(part_meshes):
        pos_bytes, nrm_bytes, uv_bytes, idx_bytes, idx_comp_type = _pack_mesh_buffers(mesh)
        bv_pos = append_view(pos_bytes, TARGET_ARRAY_BUFFER)
        bv_nrm = append_view(nrm_bytes, TARGET_ARRAY_BUFFER)
        bv_uv = append_view(uv_bytes, TARGET_ARRAY_BUFFER)
        bv_idx = append_view(idx_bytes, TARGET_ELEMENT_ARRAY_BUFFER)
        bmin, bmax = mesh.bounds()

        acc_base = len(accessors)
        accessors.extend(
            [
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
            ]
        )

        meshes_json.append(
            {
                "name": spec.part_id,
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": acc_base,
                            "NORMAL": acc_base + 1,
                            "TEXCOORD_0": acc_base + 2,
                        },
                        "indices": acc_base + 3,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        )
        nodes_json.append(
            {
                "name": spec.part_id,
                "mesh": mesh_idx,
                "extras": {
                    "category": spec.category,
                    "schema_enums": list(spec.schema_enums),
                    "sockets": spec.sockets,
                    "r15_non_human": True,
                },
            }
        )

    bv_albedo = append_view(albedo_png, None)
    bv_mr = append_view(mr_png, None)
    bv_emissive = append_view(emissive_png, None)

    bin_padded = _pad4(bin_buf, b"\x00")

    gltf: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": GENERATOR_TAG,
            "copyright": "Owner-authored (MIT OR CC0-1.0) - Sudeep-DigitalTwin",
            "extras": {
                "schema": "sdt.robot-factory-kit/1",
                "task": TASK_ID,
                "part_count": len(part_meshes),
                "parts": [spec.part_id for spec, _ in part_meshes],
                "r15_non_human": True,
                "shared_material": SHARED_MATERIAL_NAME,
                "instancing_ready": True,
                "source_script": SOURCE_REL_PATH,
            },
        },
        "scene": 0,
        "scenes": [{"name": "robot-factory-kit", "nodes": [0]}],
        "nodes": nodes_json,
        **_shared_material_json(bv_albedo, bv_mr, bv_emissive),
        "meshes": meshes_json,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_padded)}],
    }
    return _pack_glb_container(gltf, bin_padded)


# ---------------------------------------------------------------------------
# Optional Blender `bpy` export entrypoints (used when running inside Blender)
# ---------------------------------------------------------------------------

def _create_bpy_shared_material(atlases: tuple[bytes, bytes, bytes]):
    """Build the single shared Principled BSDF material inside Blender (`bpy`)."""
    import tempfile
    import bpy  # type: ignore[import-not-found]

    albedo_png, mr_png, emissive_png = atlases
    mat = bpy.data.materials.new(name=SHARED_MATERIAL_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    with tempfile.TemporaryDirectory() as tmpdir:
        albedo_file = Path(tmpdir) / "robot-factory-albedo.png"
        mr_file = Path(tmpdir) / "robot-factory-mr.png"
        emissive_file = Path(tmpdir) / "robot-factory-emissive.png"
        albedo_file.write_bytes(albedo_png)
        mr_file.write_bytes(mr_png)
        emissive_file.write_bytes(emissive_png)

        img_a = bpy.data.images.load(str(albedo_file))
        img_a.pack()
        tex_a = nt.nodes.new("ShaderNodeTexImage")
        tex_a.image = img_a

        img_mr = bpy.data.images.load(str(mr_file))
        img_mr.colorspace_settings.name = "Non-Color"
        img_mr.pack()
        tex_mr = nt.nodes.new("ShaderNodeTexImage")
        tex_mr.image = img_mr

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_mr.outputs["Color"], sep.inputs["Color"])

        img_e = bpy.data.images.load(str(emissive_file))
        img_e.pack()
        tex_e = nt.nodes.new("ShaderNodeTexImage")
        tex_e.image = img_e

        if bsdf is not None:
            nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
            if "Emission Color" in bsdf.inputs:
                nt.links.new(tex_e.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = 1.0
            elif "Emission" in bsdf.inputs:
                nt.links.new(tex_e.outputs["Color"], bsdf.inputs["Emission"])
    return mat


def _link_bpy_mesh_object(name: str, mesh_data_src: MeshBuilder, mat):
    import bpy  # type: ignore[import-not-found]

    verts_bl = [(x, -z, y) for (x, y, z) in mesh_data_src.positions]
    faces_bl = [
        (mesh_data_src.indices[i], mesh_data_src.indices[i + 1], mesh_data_src.indices[i + 2])
        for i in range(0, len(mesh_data_src.indices), 3)
    ]
    bl_mesh = bpy.data.meshes.new(name)
    bl_mesh.from_pydata(verts_bl, [], faces_bl)
    bl_mesh.update()

    uv_layer = bl_mesh.uv_layers.new(name="UVMap")
    for poly in bl_mesh.polygons:
        for loop_idx in poly.loop_indices:
            v_idx = bl_mesh.loops[loop_idx].vertex_index
            u, v = mesh_data_src.uvs[v_idx]
            uv_layer.data[loop_idx].uv = (u, 1.0 - v)

    bl_mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, bl_mesh)
    bpy.context.collection.objects.link(obj)
    obj.select_set(True)
    return obj


def export_part_with_bpy(spec: PartSpec, out_path: Path, atlases: tuple[bytes, bytes, bytes]) -> Path:
    """Export one modular robot part via Blender (`bpy`) as binary glTF 2.0 (.glb)."""
    import bpy  # type: ignore[import-not-found]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = _create_bpy_shared_material(atlases)
    _link_bpy_mesh_object(spec.part_id, spec.builder(), mat)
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


def export_combined_with_bpy(
    part_meshes: Sequence[tuple[PartSpec, MeshBuilder]],
    out_path: Path,
    atlases: tuple[bytes, bytes, bytes],
) -> Path:
    """Export the combined 15-part `robot-factory-kit.glb` via Blender (`bpy`)."""
    import bpy  # type: ignore[import-not-found]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = _create_bpy_shared_material(atlases)
    for spec, mesh in part_meshes:
        _link_bpy_mesh_object(spec.part_id, mesh, mat)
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
# Watertightness & Roster Assembly Verification Helpers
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


def _load_roster_from_art_bible() -> list[dict[str, Any]]:
    if not ART_BIBLE_PATH.is_file():
        return []
    doc = json.loads(ART_BIBLE_PATH.read_text(encoding="utf-8"))
    robots = doc.get("robots", [])
    return robots if isinstance(robots, list) else []


def _assemble_roster_manifest(part_tris: dict[str, int]) -> list[dict[str, Any]]:
    """Compute assembly recipes & Mobile triangle totals for all 13 roster robots."""
    assemblies: list[dict[str, Any]] = []
    for bot in _load_roster_from_art_bible():
        recipe = bot.get("factory_recipe", {})
        c_key = recipe["chassis"]
        h_key = recipe["head"]
        l_key = recipe["locomotion"]
        b_key = recipe["back"]
        p_key = recipe["palette"]

        c_part = SCHEMA_SLOTS["chassis"][c_key]["part_id"]
        h_part = SCHEMA_SLOTS["head"][h_key]["part_id"]
        l_part = SCHEMA_SLOTS["locomotion"][l_key]["part_id"]
        b_part = SCHEMA_SLOTS["back"][b_key]["part_id"]

        assembled_tris = (
            part_tris[c_part] + part_tris[h_part] + part_tris[l_part] + part_tris[b_part]
        )
        assemblies.append(
            {
                "id": bot["id"],
                "agent_id": bot["agent_id"],
                "display_name": bot["display_name"],
                "workforce": bot["workforce"],
                "is_human": False,
                "recipe": {
                    "chassis": c_key,
                    "head": h_key,
                    "locomotion": l_key,
                    "back": b_key,
                    "palette": p_key,
                },
                "resolved_parts": {
                    "chassis": c_part,
                    "head": h_part,
                    "locomotion": l_part,
                    "accessory": b_part,
                },
                "assembled_triangles": assembled_tris,
                "instanced_draw_calls_per_slot": 1,
                "mobile_budget_ok": assembled_tris <= 4000,
            }
        )
    return assemblies


# ---------------------------------------------------------------------------
# Full Build Pipeline (15 part GLBs + combined GLB + manifest.json + licences.json)
# ---------------------------------------------------------------------------

def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    path.write_bytes(text.encode("utf-8"))


def build_factory_kit(out_dir: Path = DEFAULT_OUT_DIR, use_bpy: bool = False) -> dict[str, Any]:
    """Generate all 15 modular robot part GLBs, `robot-factory-kit.glb`, manifest.json, and licences.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    atlases = build_shared_pbr_atlases(ATLAS_SIZE)

    part_meshes: list[tuple[PartSpec, MeshBuilder]] = []
    part_entries: list[dict[str, Any]] = []
    licence_entries: list[dict[str, Any]] = []
    part_tris: dict[str, int] = {}

    total_part_tris = 0
    total_part_verts = 0
    total_part_bytes = 0

    for spec in PART_SPECS:
        mesh = spec.builder()
        part_meshes.append((spec, mesh))
        out_path = out_dir / spec.filename
        if use_bpy:
            export_part_with_bpy(spec, out_path, atlases)
            glb_bytes = out_path.read_bytes()
        else:
            glb_bytes = encode_part_glb(spec, mesh, atlases)
            out_path.write_bytes(glb_bytes)

        digest = _sha256_hex(glb_bytes)
        tris = len(mesh.indices) // 3
        verts = len(mesh.positions)
        bmin, bmax = mesh.bounds()
        watertight = is_mesh_watertight(mesh)

        part_tris[spec.part_id] = tris
        total_part_tris += tris
        total_part_verts += verts
        total_part_bytes += len(glb_bytes)

        part_entries.append(
            {
                "id": spec.part_id,
                "file": spec.filename,
                "path": f"models/robot-factory/{spec.filename}",
                "mesh_name": spec.part_id,
                "category": spec.category,
                "schema_enums": list(spec.schema_enums),
                "title": spec.title,
                "description": spec.description,
                "non_human": True,
                "triangles": tris,
                "vertices": verts,
                "materials": 1,
                "draw_calls": 1,
                "instancing_ready": True,
                "watertight": watertight,
                "shared_material": SHARED_MATERIAL_NAME,
                "atlas_resolution": [ATLAS_SIZE, ATLAS_SIZE],
                "sockets": spec.sockets,
                "bounds": {
                    "min": [round(bmin[0], 4), round(bmin[1], 4), round(bmin[2], 4)],
                    "max": [round(bmax[0], 4), round(bmax[1], 4), round(bmax[2], 4)],
                },
                "bytes": len(glb_bytes),
                "sha256": digest,
            }
        )

        licence_entries.append(
            {
                "path": f"models/robot-factory/{spec.filename}",
                "title": spec.title,
                "author": "G. Sudeep Aryan (Owner-authored)",
                "licence": "MIT OR CC0-1.0",
                "source_url": SOURCE_REL_PATH,
                "licence_evidence": (
                    f"Owner-authored procedural non-human robot factory part generated deterministically "
                    f"from {SOURCE_REL_PATH} ({TASK_ID}); dual-licensed under MIT and CC0-1.0."
                ),
                "modifications": "None (generated directly from repository source).",
                "bytes": len(glb_bytes),
                "sha256": digest,
            }
        )

    # Combined single-file `robot-factory-kit.glb`
    combined_path = out_dir / COMBINED_FILENAME
    if use_bpy:
        export_combined_with_bpy(part_meshes, combined_path, atlases)
        combined_bytes = combined_path.read_bytes()
    else:
        combined_bytes = encode_combined_kit_glb(part_meshes, atlases)
        combined_path.write_bytes(combined_bytes)

    combined_digest = _sha256_hex(combined_bytes)
    licence_entries.append(
        {
            "path": f"models/robot-factory/{COMBINED_FILENAME}",
            "title": "Combined Modular Robot Factory Kit (15 Sub-Meshes, 1 Shared PBR Atlas)",
            "author": "G. Sudeep Aryan (Owner-authored)",
            "licence": "MIT OR CC0-1.0",
            "source_url": SOURCE_REL_PATH,
            "licence_evidence": (
                f"Owner-authored combined procedural non-human robot factory kit generated deterministically "
                f"from {SOURCE_REL_PATH} ({TASK_ID}); dual-licensed under MIT and CC0-1.0."
            ),
            "modifications": "None (generated directly from repository source).",
            "bytes": len(combined_bytes),
            "sha256": combined_digest,
        }
    )

    # Compute worst-case assembled 4-part robot triangle count across all 6x6x4x4 combos
    max_chassis_tris = max(part_tris[v["part_id"]] for v in SCHEMA_SLOTS["chassis"].values())
    max_head_tris = max(part_tris[v["part_id"]] for v in SCHEMA_SLOTS["head"].values())
    max_loco_tris = max(part_tris[v["part_id"]] for v in SCHEMA_SLOTS["locomotion"].values())
    max_back_tris = max(part_tris[v["part_id"]] for v in SCHEMA_SLOTS["back"].values())
    max_assembled_tris = max_chassis_tris + max_head_tris + max_loco_tris + max_back_tris

    roster_assemblies = _assemble_roster_manifest(part_tris)

    skeletons = {
        f"skel-{spec.part_id}": {
            "chassis_part": spec.part_id,
            "bones": ["root", "locomotion_base", "chassis_core", "head_turret", "back_mount", "trim_badge"],
            "sockets": spec.sockets,
        }
        for spec in PART_SPECS
        if spec.category == "chassis"
    }

    manifest: dict[str, Any] = {
        "schema": "sdt.robot-factory-manifest/1",
        "recipe_schema": "sdt.agent-recipe/1",
        "task": TASK_ID,
        "generator": SOURCE_REL_PATH,
        "r15_non_human_verified": True,
        "shared_material": {
            "name": SHARED_MATERIAL_NAME,
            "atlas_resolution": [ATLAS_SIZE, ATLAS_SIZE],
            "textures": ["albedo", "metallicRoughness", "emissive"],
            "tiles": {
                "chassis": list(TILE_CHASSIS),
                "trim": list(TILE_TRIM),
                "optic": list(TILE_OPTIC),
                "accent": list(TILE_ACCENT),
            },
        },
        "budgets": {
            "max_triangles_per_part": 4000,
            "max_triangles_per_assembled_mobile_robot": 4000,
            "max_materials_per_part": 1,
            "max_draw_calls_per_instanced_slot": 1,
            "max_folder_bytes": 2 * 1024 * 1024,
        },
        "combinations": {
            "chassis": len(SCHEMA_SLOTS["chassis"]),
            "head": len(SCHEMA_SLOTS["head"]),
            "locomotion": len(SCHEMA_SLOTS["locomotion"]),
            "back": len(SCHEMA_SLOTS["back"]),
            "palettes": len(PALETTE_TABLE),
            "total": (
                len(SCHEMA_SLOTS["chassis"])
                * len(SCHEMA_SLOTS["head"])
                * len(SCHEMA_SLOTS["locomotion"])
                * len(SCHEMA_SLOTS["back"])
                * len(PALETTE_TABLE)
            ),
        },
        "summary": {
            "part_count": len(part_entries),
            "glb_file_count": len(part_entries) + 1,
            "total_part_triangles": total_part_tris,
            "total_part_vertices": total_part_verts,
            "max_assembled_robot_triangles": max_assembled_tris,
            "roster_robot_count": len(roster_assemblies),
            "total_glb_bytes": total_part_bytes + len(combined_bytes),
        },
        "combined_kit": {
            "id": "robot-factory-kit",
            "file": COMBINED_FILENAME,
            "path": f"models/robot-factory/{COMBINED_FILENAME}",
            "sub_meshes": [spec.part_id for spec in PART_SPECS],
            "triangles": total_part_tris,
            "vertices": total_part_verts,
            "materials": 1,
            "shared_material": SHARED_MATERIAL_NAME,
            "non_human": True,
            "bytes": len(combined_bytes),
            "sha256": combined_digest,
        },
        "parts": part_entries,
        "schema_slots": SCHEMA_SLOTS,
        "palettes": PALETTE_TABLE,
        "skeletons": skeletons,
        "roster_assemblies": roster_assemblies,
    }

    _write_json(out_dir / "manifest.json", manifest)
    _write_json(out_dir / "licences.json", licence_entries)
    return manifest


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Modular Robot Factory .glb kit (SDT-BLD-003).")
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

    manifest = build_factory_kit(out_dir=args.out_dir, use_bpy=args.use_bpy)
    summary = manifest["summary"]
    combos = manifest["combinations"]
    print(
        f"build_factory_kit: generated {summary['part_count']} modular parts + {COMBINED_FILENAME} "
        f"({summary['total_part_triangles']} tris total, max assembled={summary['max_assembled_robot_triangles']} tris, "
        f"{combos['total']} recipes, {summary['total_glb_bytes']} bytes GLB)"
    )
    for part in manifest["parts"]:
        print(
            f"  - {part['file']:<24} [{part['category']:<10}] "
            f"{part['triangles']:>4} tris  {part['vertices']:>4} verts  "
            f"{part['materials']} mat  {part['bytes']:>6} B  watertight={part['watertight']}"
        )
    ck = manifest["combined_kit"]
    print(
        f"  - {ck['file']:<24} [combined  ] "
        f"{ck['triangles']:>4} tris  {ck['vertices']:>4} verts  "
        f"{ck['materials']} mat  {ck['bytes']:>6} B  sub_meshes={len(ck['sub_meshes'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
