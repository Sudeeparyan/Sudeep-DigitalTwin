"""Pytest suite for SDT-BLD-003 Modular Robot Factory .glb kit."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
KIT_DIR = ROOT / "apps" / "world" / "public" / "models" / "robot-factory"


def _load(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_factory_kit_validates_cleanly() -> None:
    validator = _load("validate_factory_kit", HERE / "validate_factory_kit.py")
    res = validator.validate_all(KIT_DIR)
    assert res["ok"], f"Validation errors: {res['errors']}"
    assert res["glb_count"] == 16
    assert res["total_bytes"] <= 2 * 1024 * 1024


def test_factory_kit_manifest_and_r15() -> None:
    manifest = json.loads((KIT_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["r15_non_human_verified"] is True
    assert manifest["summary"]["part_count"] == 15
    assert manifest["summary"]["max_assembled_robot_triangles"] <= 4000
    assert manifest["combined_kit"]["materials"] == 1


def test_factory_kit_deterministic_rebuild(tmp_path: Path) -> None:
    builder = _load("build_factory_kit", HERE / "build_factory_kit.py")
    builder.build_factory_kit(out_dir=tmp_path)
    for glb in sorted(KIT_DIR.glob("*.glb")):
        committed = hashlib.sha256(glb.read_bytes()).hexdigest()
        rebuilt = hashlib.sha256((tmp_path / glb.name).read_bytes()).hexdigest()
        assert rebuilt == committed, f"{glb.name} is not byte-identical on rebuild"
