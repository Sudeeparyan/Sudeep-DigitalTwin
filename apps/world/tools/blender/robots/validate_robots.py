"""Validator for SDT-BLD-001 Hero Robot .glb assets (AGENTS.md R14, R15, R16, R19)."""
from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
ROBOTS_DIR = ROOT / "apps" / "world" / "public" / "models" / "robots"
ART_BIBLE = ROOT / "apps" / "world" / "tools" / "art-direction" / "art-bible.json"
EXPECTED_ROBOTS = ("jarvis-prime", "opus-01", "gemini-scout", "sonnet-unit", "librarian-l5")
FORBIDDEN_HUMAN_RE = re.compile(r"\b(human_face|skin_tone|flesh|human_head|eyelash|lip_color)\b", re.I)
LOCAL_PATH_RE = re.compile(r"([A-Za-z]:\\Users\\|/Users/|/home/)")


def parse_glb(path: Path) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"{path.name}: too short ({len(raw)} bytes)")
    magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"{path.name}: invalid glTF header ({magic!r}, v{version})")
    if total_len != len(raw):
        raise ValueError(f"{path.name}: length mismatch ({total_len} != {len(raw)})")
    json_len, json_type = struct.unpack_from("<II", raw, 12)
    if json_type != 0x4E4F534A:
        raise ValueError(f"{path.name}: first chunk is not JSON")
    json_bytes = raw[20 : 20 + json_len]
    doc = json.loads(json_bytes.decode("utf-8"))
    bin_off = 20 + json_len
    if bin_off + 8 > len(raw):
        raise ValueError(f"{path.name}: missing BIN chunk")
    bin_len, bin_type = struct.unpack_from("<II", raw, bin_off)
    if bin_type != 0x004E4942:
        raise ValueError(f"{path.name}: second chunk is not BIN")
    bin_bytes = raw[bin_off + 8 : bin_off + 8 + bin_len]
    return doc, bin_bytes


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


def validate_all(robots_dir: Path = ROBOTS_DIR) -> dict:
    manifest = json.loads((robots_dir / "manifest.json").read_text(encoding="utf-8"))
    licences = json.loads((robots_dir / "licences.json").read_text(encoding="utf-8"))
    lic_by_path = {row["path"]: row for row in licences}
    errors: list[str] = []
    total_bytes = 0
    ratios: dict[str, float] = {}

    for robot_id in EXPECTED_ROBOTS:
        glb_path = robots_dir / f"{robot_id}.glb"
        if not glb_path.is_file():
            errors.append(f"missing {glb_path.name}")
            continue
        size = glb_path.stat().st_size
        total_bytes += size
        doc, _ = parse_glb(glb_path)
        doc_str = json.dumps(doc)
        if LOCAL_PATH_RE.search(doc_str):
            errors.append(f"{glb_path.name}: local path leaked in glTF JSON")
        if FORBIDDEN_HUMAN_RE.search(doc_str):
            errors.append(f"{glb_path.name}: forbidden human/skin token found (R15)")
        mats = len(doc.get("materials", []))
        if mats == 0 or mats > 2:
            errors.append(f"{glb_path.name}: materials={mats} outside 1..2")
        tris = count_triangles(doc)
        if tris <= 0 or tris > 4000:
            errors.append(f"{glb_path.name}: triangles={tris} outside 1..4000")
        has_pos = any("POSITION" in p.get("attributes", {}) for m in doc.get("meshes", []) for p in m.get("primitives", []))
        has_norm = any("NORMAL" in p.get("attributes", {}) for m in doc.get("meshes", []) for p in m.get("primitives", []))
        if not (has_pos and has_norm):
            errors.append(f"{glb_path.name}: missing POSITION or NORMAL attributes")
        rel = f"models/robots/{robot_id}.glb"
        lic = lic_by_path.get(rel)
        digest = hashlib.sha256(glb_path.read_bytes()).hexdigest()
        if not lic or lic.get("sha256") != digest:
            errors.append(f"{glb_path.name}: licences.json SHA-256 mismatch")

    if total_bytes > 2 * 1024 * 1024:
        errors.append(f"total robot glb bytes {total_bytes} exceeds 2 MiB")

    for entry in manifest.get("robots", []):
        ratios[entry["id"]] = round(float(entry["proportions"]["body_hw_ratio"]), 4)
    if len(set(ratios.values())) < 5:
        errors.append(f"robot silhouettes not distinct: {ratios}")

    if ART_BIBLE.is_file():
        bible = json.loads(ART_BIBLE.read_text(encoding="utf-8"))
        bible_ids = {r["id"] for r in bible.get("robots", [])}
        missing = [rid for rid in EXPECTED_ROBOTS if rid not in bible_ids]
        if missing:
            errors.append(f"art-bible missing hero robots: {missing}")

    return {"ok": not errors, "errors": errors, "total_bytes": total_bytes, "robots": len(EXPECTED_ROBOTS)}


if __name__ == "__main__":
    res = validate_all()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)
