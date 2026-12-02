"""Pytest suite for SDT-BLD-001 Hero Robot .glb assets."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
ROBOTS_DIR = ROOT / "apps" / "world" / "public" / "models" / "robots"


def _load(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_hero_robots_validate_cleanly() -> None:
    validator = _load("validate_robots", HERE / "validate_robots.py")
    res = validator.validate_all(ROBOTS_DIR)
    assert res["ok"], f"Validation errors: {res['errors']}"
    assert res["robots"] == 5
    assert res["total_bytes"] <= 2 * 1024 * 1024


def test_hero_robots_articulated_nodes_and_r15() -> None:
    manifest = json.loads((ROBOTS_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["summary"]["robot_count"] == 5
    for robot in manifest["robots"]:
        assert robot["r15_robotic_only"] is True
        assert robot["materials"] == 1
        assert robot["draw_calls"] == 1
        assert robot["triangles"] <= 4000
        assert len(robot["articulated_nodes"]) >= 5


def test_hero_robots_deterministic_rebuild(tmp_path: Path) -> None:
    builder = _load("build_robots", HERE / "build_robots.py")
    builder.build_all_robots(out_dir=tmp_path)
    for name in ("jarvis-prime.glb", "opus-01.glb", "gemini-scout.glb", "sonnet-unit.glb", "librarian-l5.glb"):
        committed = hashlib.sha256((ROBOTS_DIR / name).read_bytes()).hexdigest()
        rebuilt = hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
        assert rebuilt == committed, f"{name} is not byte-identical on rebuild"
