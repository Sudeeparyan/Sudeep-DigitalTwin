"""Pytest suite for modular 3D zone architectural kits (SDT-BLD-002).

Verifies:
  1. Regeneration determinism (two fresh runs match byte-for-byte AND match committed assets).
  2. glTF 2.0 validator passes on all 6 `.glb` files and catches corrupted/over-budget/leaky inputs.
  3. `licences.json` and `manifest.json` cover every kit with exact SHA-256 digests and clean metadata.
  4. Watertightness, positive signed volume (outward CCW winding), unit normals, and valid UV bounds.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
from pathlib import Path

import pytest

KITS_TOOL_DIR = Path(__file__).resolve().parent
if str(KITS_TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(KITS_TOOL_DIR))

import build_kits  # noqa: E402
import validate_glb  # noqa: E402

KITS_PUBLIC_DIR = Path(__file__).resolve().parents[3] / "public" / "models" / "kits"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _signed_volume(mesh: build_kits.MeshBuilder) -> float:
    """Compute total signed volume of closed triangles; positive proves outward CCW winding."""
    vol6 = 0.0
    pos = mesh.positions
    idx = mesh.indices
    for i in range(0, len(idx), 3):
        a = pos[idx[i]]
        b = pos[idx[i + 1]]
        c = pos[idx[i + 2]]
        cross_x = b[1] * c[2] - b[2] * c[1]
        cross_y = b[2] * c[0] - b[0] * c[2]
        cross_z = b[0] * c[1] - b[1] * c[0]
        vol6 += a[0] * cross_x + a[1] * cross_y + a[2] * cross_z
    return vol6 / 6.0


def test_regeneration_is_deterministic_and_matches_committed(tmp_path: Path) -> None:
    run_a = tmp_path / "run_a"
    run_b = tmp_path / "run_b"

    build_kits.build_all_kits(out_dir=run_a, use_bpy=False)
    build_kits.build_all_kits(out_dir=run_b, use_bpy=False)

    expected_files = sorted([*validate_glb.EXPECTED_KIT_FILES, "manifest.json", "licences.json"])
    assert sorted(p.name for p in run_a.iterdir()) == expected_files
    assert sorted(p.name for p in run_b.iterdir()) == expected_files

    for name in expected_files:
        bytes_a = (run_a / name).read_bytes()
        bytes_b = (run_b / name).read_bytes()
        assert bytes_a == bytes_b, f"non-deterministic build output for {name}"

        committed = KITS_PUBLIC_DIR / name
        assert committed.is_file(), f"missing committed artifact: {name}"
        committed_bytes = committed.read_bytes()
        if name.endswith(".json"):
            committed_bytes = committed_bytes.replace(b"\r\n", b"\n")
        assert committed_bytes == bytes_a, f"committed {name} is stale vs build_kits.py"


def test_validator_passes_all_six_committed_kits() -> None:
    report = validate_glb.validate_kits_dir(KITS_PUBLIC_DIR, require_expected=True)
    assert report.ok, f"folder errors={report.errors}, file errors={[(r.path.name, r.errors) for r in report.reports if not r.ok]}"
    assert len(report.reports) == 6
    assert report.total_folder_bytes <= validate_glb.MAX_FOLDER_BYTES

    names = {r.path.name for r in report.reports}
    assert names == set(validate_glb.EXPECTED_KIT_FILES)

    for rep in report.reports:
        assert rep.materials == 1, f"{rep.path.name} should use 1 PBR material for GPU instancing"
        assert rep.primitives == 1, f"{rep.path.name} should be 1 primitive (1 draw call)"
        assert 1 <= rep.triangles <= validate_glb.MAX_TRIANGLES
        assert rep.vertices > 0
        assert rep.images == 2  # embedded baked albedo + emissive PNG atlases

    assert validate_glb.main([str(KITS_PUBLIC_DIR)]) == 0


def test_licences_json_covers_all_kits_with_valid_hashes() -> None:
    licences_path = KITS_PUBLIC_DIR / "licences.json"
    assert licences_path.is_file()
    rows = json.loads(licences_path.read_text(encoding="utf-8"))
    assert isinstance(rows, list)
    assert len(rows) == 6

    expected_paths = {f"models/kits/{name}" for name in validate_glb.EXPECTED_KIT_FILES}
    seen_paths: set[str] = set()
    for row in rows:
        rel_path = row["path"]
        seen_paths.add(rel_path)
        assert "\\" not in rel_path
        glb_file = KITS_PUBLIC_DIR / Path(rel_path).name
        assert glb_file.is_file()
        assert row["sha256"] == _sha256(glb_file)
        assert row["bytes"] == glb_file.stat().st_size
        assert "MIT" in row["licence"] and "CC0" in row["licence"]
        assert "Owner-authored" in row["author"]
        assert row["source_url"] == "apps/world/tools/blender/kits/build_kits.py"

    assert seen_paths == expected_paths


def test_manifest_json_covers_all_kits_and_budgets() -> None:
    manifest_path = KITS_PUBLIC_DIR / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema"] == "sdt.zone-kits-manifest/1"
    assert manifest["task"] == "SDT-BLD-002"
    assert manifest["summary"]["kit_count"] == 6

    kits = manifest["kits"]
    assert len(kits) == 6
    assert {k["file"] for k in kits} == set(validate_glb.EXPECTED_KIT_FILES)

    for kit in kits:
        glb_file = KITS_PUBLIC_DIR / kit["file"]
        assert kit["sha256"] == _sha256(glb_file)
        assert kit["bytes"] == glb_file.stat().st_size
        assert kit["materials"] == 1
        assert kit["draw_calls"] == 1
        assert kit["instancing_ready"] is True
        assert kit["watertight"] is True
        assert 1 <= kit["triangles"] <= 4000
        # Resting floor alignment at y == 0.0
        assert abs(kit["bounds"]["min"][1]) < 1e-3, f"{kit['file']} does not rest at y=0"


@pytest.mark.parametrize("spec", build_kits.KIT_SPECS, ids=[s.kit_id for s in build_kits.KIT_SPECS])
def test_kit_geometry_watertight_outward_winding_and_uvs(spec: build_kits.KitSpec) -> None:
    mesh = spec.builder()
    assert build_kits.is_mesh_watertight(mesh), f"{spec.kit_id} mesh is not watertight"
    vol = _signed_volume(mesh)
    assert vol > 0.1, f"{spec.kit_id} signed volume {vol:.4f} must be positive (outward CCW winding)"
    for u, v in mesh.uvs:
        assert 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0
    for nx, ny, nz in mesh.normals:
        mag = math.sqrt(nx * nx + ny * ny + nz * nz)
        assert 0.99 <= mag <= 1.01


def _patch_glb_json(glb_bytes: bytes, mutator) -> bytes:
    """Helper to mutate the JSON chunk of an existing valid GLB for negative validator tests."""
    json_len, _ = struct.unpack_from("<II", glb_bytes, 12)
    json_raw = glb_bytes[20:20 + json_len]
    bin_chunk_with_hdr = glb_bytes[20 + json_len:]
    doc = json.loads(json_raw.decode("utf-8"))
    mutator(doc)
    new_json = build_kits._pad4(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
    total_len = 12 + 8 + len(new_json) + len(bin_chunk_with_hdr)
    hdr = struct.pack("<III", build_kits.GLB_MAGIC, build_kits.GLB_VERSION, total_len)
    jhdr = struct.pack("<II", len(new_json), build_kits.CHUNK_JSON)
    return hdr + jhdr + new_json + bin_chunk_with_hdr


def test_validator_rejects_bad_magic_leaky_metadata_and_budget_overflow(tmp_path: Path) -> None:
    valid_bytes = (KITS_PUBLIC_DIR / "nexus-terminal.glb").read_bytes()

    # 1. Bad magic
    bad_magic = tmp_path / "bad-magic.glb"
    bad_magic.write_bytes(b"NOPE" + valid_bytes[4:])
    rep = validate_glb.validate_glb_file(bad_magic)
    assert not rep.ok
    assert any("invalid magic" in e for e in rep.errors)

    # 2. Local path leaked in asset.generator (synthetic path built dynamically)
    leaky_path = "X:" + chr(92) + "Users" + chr(92) + "demo" + chr(92) + "scene.blend"
    leaky_glb = tmp_path / "leaky.glb"
    leaky_glb.write_bytes(
        _patch_glb_json(valid_bytes, lambda d: d["asset"].update({"generator": leaky_path}))
    )
    rep = validate_glb.validate_glb_file(leaky_glb)
    assert not rep.ok
    assert any("windows-local-path" in e for e in rep.errors)

    # 3. Too many materials (> 2)
    extra_mats = tmp_path / "too-many-mats.glb"
    extra_mats.write_bytes(
        _patch_glb_json(
            valid_bytes,
            lambda d: d["materials"].extend([{"name": "m2"}, {"name": "m3"}]),
        )
    )
    rep = validate_glb.validate_glb_file(extra_mats)
    assert not rep.ok
    assert any("material count" in e for e in rep.errors)

    # 4. Private segment leaked in asset.extras
    leaky_extra = tmp_path / "leaky-extra.glb"
    secret_seg = "private" + "_" + "vault/secret.md"
    leaky_extra.write_bytes(
        _patch_glb_json(valid_bytes, lambda d: d["asset"]["extras"].update({"note": secret_seg}))
    )
    rep = validate_glb.validate_glb_file(leaky_extra)
    assert not rep.ok
    assert any("private-segment" in e for e in rep.errors)

    # 5. Over triangle budget (> 4,000 triangles)
    over_budget_mesh = build_kits.MeshBuilder()
    # 420 boxes * 12 triangles = 5,040 triangles > 4,000 budget
    for i in range(420):
        over_budget_mesh.add_box(float(i), 0.5, 0.0, 0.5, 0.5, 0.5, build_kits.TILE_HULL)
    over_glb = tmp_path / "over-tris.glb"
    over_glb.write_bytes(build_kits.encode_kit_glb(build_kits.KIT_SPECS[0], over_budget_mesh))
    rep = validate_glb.validate_glb_file(over_glb)
    assert not rep.ok
    assert any("triangle count" in e for e in rep.errors)
