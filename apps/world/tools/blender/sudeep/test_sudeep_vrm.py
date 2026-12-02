"""Pytest suite for SDT-AVT-001 Sudeep VRM 1.0 protagonist avatar."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
VRM_PATH = ROOT / "apps" / "world" / "public" / "avatars" / "sudeep.vrm"


def _load(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_sudeep_vrm_validates_all_budgets() -> None:
    validator = _load("validate_vrm", HERE / "validate_vrm.py")
    res = validator.validate_vrm(VRM_PATH, HERE / "licences.json")
    assert res["ok"], f"VRM validation errors: {res['errors']}"
    assert res["bones"] >= 22
    assert res["expressions"] >= 18
    assert res["materials"] <= 2
    assert res["triangles"] <= 18000
    assert res["bytes"] <= int(2.5 * 1024 * 1024)


def test_fit_photos_defaults_without_private_photos(tmp_path: Path) -> None:
    fitter = _load("fit_photos", HERE / "fit_photos.py")
    fn = getattr(fitter, "fit_likeness", None) or getattr(fitter, "fit_from_directory", None)
    if fn is not None:
        result = fn(tmp_path)
        assert isinstance(result, dict)
