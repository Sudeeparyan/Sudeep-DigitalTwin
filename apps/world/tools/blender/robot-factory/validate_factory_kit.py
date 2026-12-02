"""Validator for SDT-BLD-003 Modular Robot Factory .glb kit (AGENTS.md R14, R15, R16, R19)."""
from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
KIT_DIR = ROOT / "apps" / "world" / "public" / "models" / "robot-factory"
FORBIDDEN_HUMAN_RE = re.compile(r"\b(human_face|skin_tone|flesh|human_head|eyelash|lip_color)\b", re.I)
LOCAL_PATH_RE = re.compile(r"([A-Za-z]:\\Users\\|/Users/|/home/)")


def parse_glb(path: Path) -> dict:
    raw = path.read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2 or total_len != len(raw):
        raise ValueError(f"{path.name}: invalid glTF 2.0 header")
    json_len, json_type = struct.unpack_from("<II", raw, 12)
    if json_type != 0x4E4F534A:
        raise ValueError(f"{path.name}: missing JSON chunk")
    return json.loads(raw[20 : 20 + json_len].decode("utf-8"))


def count_triangles(doc: dict) -> int:
    accessors = doc.get("accessors", [])
    total = 0
    for mesh in doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if "indices" in prim:
                total += accessors[prim["indices"]]["count"] // 3
            elif "POSITION" in prim.get("attributes", {}):
                total += accessors[prim["attributes"]["POSITION"]]["count"] // 3
    return total


def validate_all(kit_dir: Path = KIT_DIR) -> dict:
    manifest = json.loads((kit_dir / "manifest.json").read_text(encoding="utf-8"))
    licences = json.loads((kit_dir / "licences.json").read_text(encoding="utf-8"))
    lic_by_path = {row["path"]: row for row in licences}
    errors: list[str] = []
    glb_files = sorted(kit_dir.glob("*.glb"))
    if len(glb_files) < 16:
        errors.append(f"expected >= 16 glb files (15 parts + combined kit), found {len(glb_files)}")
    total_bytes = 0
    for glb in glb_files:
        total_bytes += glb.stat().st_size
        doc = parse_glb(glb)
        doc_str = json.dumps(doc)
        if LOCAL_PATH_RE.search(doc_str):
            errors.append(f"{glb.name}: local path leaked")
        if FORBIDDEN_HUMAN_RE.search(doc_str):
            errors.append(f"{glb.name}: forbidden human/skin token (R15)")
        mats = len(doc.get("materials", []))
        if mats != 1:
            errors.append(f"{glb.name}: expected 1 shared material, got {mats}")
        tris = count_triangles(doc)
        if tris <= 0 or tris > 4000:
            errors.append(f"{glb.name}: triangles={tris} outside 1..4000")
        has_attrs = all(
            "POSITION" in p.get("attributes", {}) and "NORMAL" in p.get("attributes", {}) and "TEXCOORD_0" in p.get("attributes", {})
            for m in doc.get("meshes", [])
            for p in m.get("primitives", [])
        )
        if not has_attrs:
            errors.append(f"{glb.name}: missing POSITION/NORMAL/TEXCOORD_0")
        rel = f"models/robot-factory/{glb.name}"
        lic = lic_by_path.get(rel)
        digest = hashlib.sha256(glb.read_bytes()).hexdigest()
        if not lic or lic.get("sha256") != digest:
            errors.append(f"{glb.name}: licences.json SHA-256 mismatch")

    if total_bytes > 2 * 1024 * 1024:
        errors.append(f"total folder bytes {total_bytes} exceeds 2 MiB")
    if manifest["summary"]["max_assembled_robot_triangles"] > 4000:
        errors.append("assembled robot triangles exceed 4000")

    return {"ok": not errors, "errors": errors, "glb_count": len(glb_files), "total_bytes": total_bytes}


if __name__ == "__main__":
    res = validate_all()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)
