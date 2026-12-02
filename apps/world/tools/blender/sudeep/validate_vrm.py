"""Validator for SDT-AVT-001 Sudeep VRM 1.0 protagonist avatar (AGENTS.md R14, R15, R16, R19)."""
from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
VRM_PATH = ROOT / "apps" / "world" / "public" / "avatars" / "sudeep.vrm"
LICENCES_PATH = Path(__file__).resolve().parent / "licences.json"
LOCAL_PATH_RE = re.compile(r"([A-Za-z]:\\Users\\|/Users/|/home/)")

REQUIRED_BONES = (
    "hips", "spine", "chest", "upperChest", "neck", "head",
    "leftShoulder", "leftUpperArm", "leftLowerArm", "leftHand",
    "rightShoulder", "rightUpperArm", "rightLowerArm", "rightHand",
    "leftUpperLeg", "leftLowerLeg", "leftFoot", "leftToes",
    "rightUpperLeg", "rightLowerLeg", "rightFoot", "rightToes",
)

REQUIRED_EXPRESSIONS = (
    "happy", "angry", "sad", "relaxed", "surprised",
    "aa", "ih", "ou", "ee", "oh",
    "blink", "blinkLeft", "blinkRight",
    "lookUp", "lookDown", "lookLeft", "lookRight",
    "neutral",
)


def parse_vrm(path: Path) -> dict:
    raw = path.read_bytes()
    if len(raw) < 20:
        raise ValueError("VRM too short")
    magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2 or total_len != len(raw):
        raise ValueError(f"invalid glTF 2.0 header ({magic!r}, v{version}, {total_len} != {len(raw)})")
    json_len, json_type = struct.unpack_from("<II", raw, 12)
    if json_type != 0x4E4F534A:
        raise ValueError("missing JSON chunk")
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


def validate_vrm(vrm_path: Path = VRM_PATH, licences_path: Path = LICENCES_PATH) -> dict:
    errors: list[str] = []
    size = vrm_path.stat().st_size
    if size > int(2.5 * 1024 * 1024):
        errors.append(f"sudeep.vrm size {size} exceeds 2.5 MiB budget")
    doc = parse_vrm(vrm_path)
    doc_str = json.dumps(doc)
    if LOCAL_PATH_RE.search(doc_str):
        errors.append("local user path leaked in VRM JSON")

    vrmc = doc.get("extensions", {}).get("VRMC_vrm")
    if not isinstance(vrmc, dict):
        errors.append("missing VRMC_vrm extension")
        return {"ok": False, "errors": errors, "bytes": size}
    if vrmc.get("specVersion") != "1.0":
        errors.append(f"expected VRMC_vrm specVersion 1.0, got {vrmc.get('specVersion')!r}")

    bones = vrmc.get("humanoid", {}).get("humanBones", {})
    missing_bones = [b for b in REQUIRED_BONES if b not in bones]
    if missing_bones:
        errors.append(f"missing VRM humanoid bones: {missing_bones}")

    nodes = doc.get("nodes", [])
    hips_idx = bones.get("hips", {}).get("node")
    hips_y = None
    if isinstance(hips_idx, int) and 0 <= hips_idx < len(nodes):
        trans = nodes[hips_idx].get("translation", [0, 0, 0])
        hips_y = float(trans[1])
        if not (0.75 <= hips_y <= 1.10):
            errors.append(f"hips.y={hips_y:.3f} outside [0.75, 1.10]m")
    else:
        errors.append("hips node index invalid")

    presets = vrmc.get("expressions", {}).get("preset", {})
    missing_expr = [e for e in REQUIRED_EXPRESSIONS if e not in presets]
    if missing_expr:
        errors.append(f"missing VRM preset expressions: {missing_expr}")

    mats = len(doc.get("materials", []))
    if mats == 0 or mats > 2:
        errors.append(f"materials={mats} exceeds LOD0 budget (<= 2)")
    tris = count_triangles(doc)
    if tris <= 0 or tris > 18000:
        errors.append(f"triangles={tris} exceeds 18000 budget")
    if not doc.get("skins"):
        errors.append("missing glTF skin binding")

    if licences_path.is_file():
        rows = json.loads(licences_path.read_text(encoding="utf-8"))
        digest = hashlib.sha256(vrm_path.read_bytes()).hexdigest()
        matched = [r for r in rows if r.get("path") == "avatars/sudeep.vrm" and r.get("sha256") == digest]
        if not matched:
            errors.append("licences.json missing matching SHA-256 entry for avatars/sudeep.vrm")

    return {
        "ok": not errors,
        "errors": errors,
        "bytes": size,
        "triangles": tris,
        "materials": mats,
        "bones": len(bones),
        "expressions": len(presets),
        "hips_y": hips_y,
    }


if __name__ == "__main__":
    res = validate_vrm()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)
