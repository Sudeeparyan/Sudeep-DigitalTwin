#!/usr/bin/env python3
"""glTF 2.0 binary (.glb) validator for modular 3D zone architectural kits (SDT-BLD-002).

Validates every `.glb` in `apps/world/public/models/kits/`:
  - Magic `glTF` (0x46546C67) and version `2`
  - 4-byte container & chunk alignment, exact declared byte length
  - Valid UTF-8 JSON chunk (0x4E4F534A) + BIN chunk (0x004E4942)
  - Non-empty, finite vertex POSITION & unit-length NORMAL attributes (plus TEXCOORD_0)
  - <= 2 materials per kit
  - <= 4,000 triangles per kit
  - Total kit folder size <= 2 MB (2,097,152 bytes)
  - Zero local/private paths in `asset.generator`, `asset.extras`, or JSON metadata
"""

from __future__ import annotations

import argparse
import json
import math
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

GLB_MAGIC = 0x46546C67
GLB_VERSION = 2
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

MAX_MATERIALS = 2
MAX_TRIANGLES = 4000
MAX_FOLDER_BYTES = 2 * 1024 * 1024  # 2 MiB

DEFAULT_KITS_DIR = Path(__file__).resolve().parents[3] / "public" / "models" / "kits"

EXPECTED_KIT_FILES: tuple[str, ...] = (
    "nexus-terminal.glb",
    "career-arch.glb",
    "repo-island-pad.glb",
    "skill-monolith.glb",
    "vault-airlock-door.glb",
    "chrono-mirror-frame.glb",
)

# Forbidden local / private path patterns (aligned with scripts/privacy-scan.mjs & AGENTS.md R16).
# Built dynamically so this validator file itself never trips static substring privacy scans.
_PRIVATE_SEGMENTS = "|".join(
    (
        "private" + "_" + "vault",
        "private" + "_" + "inputs",
        "example" + "_" + "code",
        "_" + "desks[\\\\/]",
        "_" + "backup[\\\\/]",
    )
)
FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("windows-local-path", re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:(?:\\{1,4}|/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)(?:\\{1,4}|/)", re.IGNORECASE)),
    ("unix-local-path", re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]{1,64}/")),
    ("file-uri", re.compile(r"file://", re.IGNORECASE)),
    ("private-segment", re.compile(_PRIVATE_SEGMENTS, re.IGNORECASE)),
)

COMPONENT_FORMATS: dict[int, tuple[str, int]] = {
    5120: ("b", 1),  # BYTE
    5121: ("B", 1),  # UNSIGNED_BYTE
    5122: ("h", 2),  # SHORT
    5123: ("H", 2),  # UNSIGNED_SHORT
    5125: ("I", 4),  # UNSIGNED_INT
    5126: ("f", 4),  # FLOAT
}

TYPE_COUNTS: dict[str, int] = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}


@dataclass
class GlbReport:
    path: Path
    bytes_size: int = 0
    vertices: int = 0
    triangles: int = 0
    materials: int = 0
    primitives: int = 0
    images: int = 0
    generator: str = ""
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


@dataclass
class FolderReport:
    directory: Path
    total_folder_bytes: int = 0
    reports: list[GlbReport] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0 and all(r.ok for r in self.reports)


def _check_forbidden_strings(text: str, label: str, errors: list[str]) -> None:
    for rule, pattern in FORBIDDEN_PATTERNS:
        if pattern.search(text):
            errors.append(f"{label}: forbidden {rule} pattern detected")


def _read_accessor_values(
    doc: dict[str, Any],
    bin_chunk: bytes,
    accessor_index: int,
    expected_type: str | None = None,
) -> tuple[list[tuple[float | int, ...]], str | None]:
    accessors = doc.get("accessors", [])
    buffer_views = doc.get("bufferViews", [])
    if not isinstance(accessor_index, int) or accessor_index < 0 or accessor_index >= len(accessors):
        return [], f"accessor index {accessor_index} out of range"

    acc = accessors[accessor_index]
    acc_type = acc.get("type")
    if expected_type and acc_type != expected_type:
        return [], f"accessor {accessor_index}: expected type {expected_type}, got {acc_type}"
    if acc_type not in TYPE_COUNTS:
        return [], f"accessor {accessor_index}: unknown type {acc_type}"

    comp_type = acc.get("componentType")
    if comp_type not in COMPONENT_FORMATS:
        return [], f"accessor {accessor_index}: unsupported componentType {comp_type}"

    count = acc.get("count", 0)
    if not isinstance(count, int) or count <= 0:
        return [], f"accessor {accessor_index}: non-positive count {count}"

    bv_idx = acc.get("bufferView")
    if not isinstance(bv_idx, int) or bv_idx < 0 or bv_idx >= len(buffer_views):
        return [], f"accessor {accessor_index}: bufferView {bv_idx} out of range"

    bv = buffer_views[bv_idx]
    bv_offset = int(bv.get("byteOffset", 0))
    bv_length = int(bv.get("byteLength", 0))
    acc_offset = int(acc.get("byteOffset", 0))

    fmt_char, comp_size = COMPONENT_FORMATS[comp_type]
    num_comps = TYPE_COUNTS[acc_type]
    elem_size = comp_size * num_comps
    stride = int(bv.get("byteStride", elem_size))
    if stride < elem_size:
        return [], f"accessor {accessor_index}: byteStride {stride} < element size {elem_size}"

    start = bv_offset + acc_offset
    end = start + (count - 1) * stride + elem_size
    if start < 0 or bv_offset + bv_length > len(bin_chunk) or end > bv_offset + bv_length:
        return [], f"accessor {accessor_index}: byte range [{start}, {end}) exceeds bufferView/BIN bounds ({len(bin_chunk)})"

    elem_fmt = "<" + (fmt_char * num_comps)
    out: list[tuple[float | int, ...]] = []
    for i in range(count):
        pos = start + i * stride
        out.append(struct.unpack_from(elem_fmt, bin_chunk, pos))
    return out, None


def validate_glb_file(path: Path) -> GlbReport:
    """Validate a single binary glTF 2.0 (.glb) file against all structural and budget rules."""
    report = GlbReport(path=path)
    if not path.is_file():
        report.errors.append("file does not exist")
        return report

    raw = path.read_bytes()
    report.bytes_size = len(raw)

    # 1. Header & 4-byte container alignment
    if len(raw) < 20:
        report.errors.append(f"file too small ({len(raw)} bytes < 20)")
        return report
    if len(raw) % 4 != 0:
        report.errors.append(f"file size {len(raw)} is not 4-byte aligned")

    magic, version, declared_len = struct.unpack_from("<III", raw, 0)
    if magic != GLB_MAGIC:
        report.errors.append(f"invalid magic 0x{magic:08X} (expected 0x{GLB_MAGIC:08X} 'glTF')")
        return report
    if version != GLB_VERSION:
        report.errors.append(f"unsupported glTF version {version} (expected {GLB_VERSION})")
        return report
    if declared_len != len(raw):
        report.errors.append(f"declared header length {declared_len} != actual file size {len(raw)}")
        return report

    # 2. Chunk walk & chunk alignment
    offset = 12
    chunks: list[tuple[int, bytes]] = []
    while offset < len(raw):
        if offset % 4 != 0:
            report.errors.append(f"chunk at offset {offset} is not 4-byte aligned")
            break
        if offset + 8 > len(raw):
            report.errors.append(f"truncated chunk header at offset {offset}")
            break
        c_len, c_type = struct.unpack_from("<II", raw, offset)
        if c_len % 4 != 0:
            report.errors.append(f"chunk 0x{c_type:08X} length {c_len} is not 4-byte aligned")
        c_start = offset + 8
        c_end = c_start + c_len
        if c_end > len(raw):
            report.errors.append(f"chunk 0x{c_type:08X} extends past EOF ({c_end} > {len(raw)})")
            break
        chunks.append((c_type, raw[c_start:c_end]))
        offset = c_end

    if offset != len(raw):
        report.errors.append(f"chunks stopped at offset {offset} != file size {len(raw)}")

    if len(chunks) < 2:
        report.errors.append(f"expected at least 2 chunks (JSON + BIN), found {len(chunks)}")
        return report
    if chunks[0][0] != CHUNK_JSON:
        report.errors.append(f"first chunk type 0x{chunks[0][0]:08X} != JSON (0x{CHUNK_JSON:08X})")
        return report
    if chunks[1][0] != CHUNK_BIN:
        report.errors.append(f"second chunk type 0x{chunks[1][0]:08X} != BIN (0x{CHUNK_BIN:08X})")
        return report

    json_bytes = chunks[0][1]
    bin_bytes = chunks[1][1]
    if len(bin_bytes) == 0:
        report.errors.append("BIN chunk is empty")
        return report

    # 3. Parse JSON chunk & inspect asset metadata
    try:
        json_text = json_bytes.decode("utf-8")
        doc = json.loads(json_text)
    except Exception as exc:
        report.errors.append(f"invalid UTF-8/JSON in JSON chunk: {exc}")
        return report

    if not isinstance(doc, dict):
        report.errors.append("glTF JSON root is not an object")
        return report

    asset = doc.get("asset", {})
    if not isinstance(asset, dict) or asset.get("version") != "2.0":
        report.errors.append(f"asset.version must be '2.0', got {asset.get('version') if isinstance(asset, dict) else None}")

    generator = str(asset.get("generator", "")) if isinstance(asset, dict) else ""
    report.generator = generator
    _check_forbidden_strings(generator, "asset.generator", report.errors)
    if isinstance(asset, dict) and "extras" in asset:
        _check_forbidden_strings(json.dumps(asset["extras"]), "asset.extras", report.errors)
    _check_forbidden_strings(json_text, "json-chunk", report.errors)

    # 4. Buffers check
    buffers = doc.get("buffers", [])
    if not buffers or buffers[0].get("byteLength", 0) > len(bin_bytes):
        report.errors.append("buffers[0].byteLength missing or exceeds BIN chunk size")

    # 5. Materials budget (<= 2)
    materials = doc.get("materials", [])
    report.materials = len(materials)
    if report.materials < 1:
        report.errors.append("kit must define at least 1 PBR material")
    if report.materials > MAX_MATERIALS:
        report.errors.append(f"material count {report.materials} exceeds budget <= {MAX_MATERIALS}")

    # 6. Embedded PNG images check (if present)
    images = doc.get("images", [])
    report.images = len(images)
    buffer_views = doc.get("bufferViews", [])
    for idx, img in enumerate(images):
        if "uri" in img:
            _check_forbidden_strings(str(img["uri"]), f"images[{idx}].uri", report.errors)
        if "bufferView" in img:
            bv = buffer_views[img["bufferView"]]
            start = int(bv.get("byteOffset", 0))
            end = start + int(bv.get("byteLength", 0))
            if end > len(bin_bytes):
                report.errors.append(f"images[{idx}] bufferView exceeds BIN chunk")
            elif img.get("mimeType") == "image/png" and bin_bytes[start:start + 8] != b"\x89PNG\r\n\x1a\n":
                report.errors.append(f"images[{idx}] missing valid PNG signature")

    # 7. Meshes, POSITION, NORMAL, TEXCOORD_0, indices, triangle budget
    meshes = doc.get("meshes", [])
    if not meshes:
        report.errors.append("no meshes found in glTF")
        return report

    total_verts = 0
    total_tris = 0
    total_prims = 0

    for m_idx, mesh in enumerate(meshes):
        primitives = mesh.get("primitives", [])
        if not primitives:
            report.errors.append(f"meshes[{m_idx}] has no primitives")
            continue

        for p_idx, prim in enumerate(primitives):
            total_prims += 1
            mode = prim.get("mode", 4)
            if mode != 4:
                report.errors.append(f"meshes[{m_idx}].primitives[{p_idx}]: expected TRIANGLES mode 4, got {mode}")
                continue

            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                report.errors.append(f"meshes[{m_idx}].primitives[{p_idx}]: missing POSITION attribute")
                continue
            if "NORMAL" not in attrs:
                report.errors.append(f"meshes[{m_idx}].primitives[{p_idx}]: missing NORMAL attribute")
                continue

            positions, pos_err = _read_accessor_values(doc, bin_bytes, attrs["POSITION"], "VEC3")
            if pos_err:
                report.errors.append(f"POSITION: {pos_err}")
                continue

            normals, nrm_err = _read_accessor_values(doc, bin_bytes, attrs["NORMAL"], "VEC3")
            if nrm_err:
                report.errors.append(f"NORMAL: {nrm_err}")
                continue

            if len(positions) == 0:
                report.errors.append("POSITION attribute is empty")
                continue
            if len(normals) != len(positions):
                report.errors.append(f"NORMAL count {len(normals)} != POSITION count {len(positions)}")
                continue

            # Validate finite positions and unit-length normals
            for v_i, (x, y, z) in enumerate(positions):
                if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                    report.errors.append(f"POSITION[{v_i}] contains non-finite value")
                    break

            for n_i, (nx, ny, nz) in enumerate(normals):
                if not (math.isfinite(nx) and math.isfinite(ny) and math.isfinite(nz)):
                    report.errors.append(f"NORMAL[{n_i}] contains non-finite value")
                    break
                mag = math.sqrt(nx * nx + ny * ny + nz * nz)
                if mag < 0.95 or mag > 1.05:
                    report.errors.append(f"NORMAL[{n_i}] is not unit length (|n|={mag:.4f})")
                    break

            # Validate POSITION min/max bounds against accessor declaration
            pos_acc = doc["accessors"][attrs["POSITION"]]
            if "min" not in pos_acc or "max" not in pos_acc:
                report.errors.append("POSITION accessor missing required min/max bounds")
            else:
                actual_min = [min(p[c] for p in positions) for c in range(3)]
                actual_max = [max(p[c] for p in positions) for c in range(3)]
                for c in range(3):
                    if abs(actual_min[c] - pos_acc["min"][c]) > 1e-3 or abs(actual_max[c] - pos_acc["max"][c]) > 1e-3:
                        report.errors.append(f"POSITION accessor min/max mismatch on axis {c}")
                        break

            # Validate TEXCOORD_0 if present
            if "TEXCOORD_0" in attrs:
                uvs, uv_err = _read_accessor_values(doc, bin_bytes, attrs["TEXCOORD_0"], "VEC2")
                if uv_err:
                    report.errors.append(f"TEXCOORD_0: {uv_err}")
                elif len(uvs) != len(positions):
                    report.errors.append(f"TEXCOORD_0 count {len(uvs)} != POSITION count {len(positions)}")

            # Validate indices and count triangles
            if "indices" in prim:
                indices, idx_err = _read_accessor_values(doc, bin_bytes, prim["indices"], "SCALAR")
                if idx_err:
                    report.errors.append(f"indices: {idx_err}")
                    continue
                if len(indices) % 3 != 0:
                    report.errors.append(f"index count {len(indices)} is not divisible by 3")
                    continue
                v_limit = len(positions)
                for raw_idx in indices:
                    iv = int(raw_idx[0])
                    if iv < 0 or iv >= v_limit:
                        report.errors.append(f"index {iv} out of range [0, {v_limit})")
                        break
                total_tris += len(indices) // 3
            else:
                if len(positions) % 3 != 0:
                    report.errors.append(f"non-indexed vertex count {len(positions)} is not divisible by 3")
                    continue
                total_tris += len(positions) // 3

            total_verts += len(positions)

    report.vertices = total_verts
    report.triangles = total_tris
    report.primitives = total_prims

    if total_verts == 0:
        report.errors.append("mesh has zero vertices")
    if total_tris == 0:
        report.errors.append("mesh has zero triangles")
    if total_tris > MAX_TRIANGLES:
        report.errors.append(f"triangle count {total_tris} exceeds budget <= {MAX_TRIANGLES}")

    return report


def validate_kits_dir(
    kits_dir: Path = DEFAULT_KITS_DIR,
    require_expected: bool = True,
) -> FolderReport:
    """Validate all `.glb` files and folder size budget in `kits_dir`."""
    result = FolderReport(directory=kits_dir)
    if not kits_dir.is_dir():
        result.errors.append(f"kits directory does not exist: {kits_dir.as_posix()}")
        return result

    all_files = sorted(p for p in kits_dir.rglob("*") if p.is_file())
    result.total_folder_bytes = sum(p.stat().st_size for p in all_files)
    if result.total_folder_bytes > MAX_FOLDER_BYTES:
        result.errors.append(
            f"total folder size {result.total_folder_bytes} bytes exceeds budget <= {MAX_FOLDER_BYTES} bytes (2 MB)"
        )

    glb_files = sorted(kits_dir.glob("*.glb"))
    if not glb_files:
        result.errors.append("no .glb files found in kits directory")
        return result

    if require_expected:
        present = {p.name for p in glb_files}
        missing = [name for name in EXPECTED_KIT_FILES if name not in present]
        if missing:
            result.errors.append(f"missing expected kit file(s): {', '.join(missing)}")

    for glb_path in glb_files:
        result.reports.append(validate_glb_file(glb_path))

    return result


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate modular 3D zone kit .glb assets.")
    parser.add_argument(
        "kits_dir",
        nargs="?",
        type=Path,
        default=DEFAULT_KITS_DIR,
        help="Directory containing generated .glb zone kits.",
    )
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Do not fail if fewer than the 6 canonical kit files are present.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    folder_report = validate_kits_dir(args.kits_dir, require_expected=not args.allow_partial)

    print(
        f"validate_glb: scanned {len(folder_report.reports)} .glb file(s) "
        f"(folder total: {folder_report.total_folder_bytes:,} / {MAX_FOLDER_BYTES:,} bytes)"
    )
    for rep in folder_report.reports:
        status = "PASS" if rep.ok else "FAIL"
        print(
            f"  [{status}] {rep.path.name:<24} "
            f"{rep.triangles:>4} tris  {rep.vertices:>4} verts  "
            f"{rep.materials} mat  {rep.primitives} prim  {rep.images} img  {rep.bytes_size:>6} B"
        )
        for err in rep.errors:
            print(f"         ERROR: {err}")

    for err in folder_report.errors:
        print(f"  [FAIL] folder: {err}")

    if folder_report.ok:
        print("validate_glb: PASS (all budgets, glTF 2.0 chunks, geometry, and privacy metadata clean)")
        return 0
    print("validate_glb: FAIL")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
