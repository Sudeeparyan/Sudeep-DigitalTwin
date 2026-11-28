#!/usr/bin/env python3
"""Check the project-scoped Claude Code skills against tools/skills/MANIFEST.json (stdlib only).

  python tools/skills/check.py

Fails (exit 1) when:
- a file listed as unchanged no longer matches its upstream SHA-256,
- an adapted or added file has no `SDT:` marker,
- a skill folder holds a file the manifest does not list, or misses its LICENSE,
- any skill contains a hooks/ folder, a hooks.json, or plugin manifests (no hooks: ADR-015, R25).

Hashes are taken over the text with CRLF turned into LF, so a Windows checkout with
core.autocrlf and a Linux CI checkout give the same answer.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).resolve().parent / "MANIFEST.json"
SKILLS_ROOT = REPO_ROOT / ".claude" / "skills"
FORBIDDEN_DIRS = {"hooks", ".claude-plugin", ".codex-plugin"}
FORBIDDEN_FILES = {"hooks.json", "plugin.json", "marketplace.json"}
IGNORED_PARTS = {"__pycache__"}


def norm_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check() -> list[str]:
    errors: list[str] = []
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    listed_dirs = set()

    for skill in manifest["skills"]:
        base = REPO_ROOT / skill["dir"]
        listed_dirs.add(base.resolve())
        name = skill["name"]
        if not base.is_dir():
            errors.append(f"{name}: folder {skill['dir']} is missing")
            continue
        listed = set()
        for rel, entry in skill.get("unchanged", {}).items():
            listed.add(rel)
            p = base / rel
            if not p.is_file():
                errors.append(f"{name}: unchanged file missing: {rel}")
            elif norm_sha256(p) != entry["sha256"]:
                errors.append(f"{name}: {rel} differs from upstream; record it as adapted (with SDT: markers) or restore it")
        for kind in ("adapted", "added"):
            for rel in skill.get(kind, {}):
                listed.add(rel)
                p = base / rel
                if not p.is_file():
                    errors.append(f"{name}: {kind} file missing: {rel}")
                elif "SDT:" not in p.read_text(encoding="utf-8", errors="replace"):
                    errors.append(f"{name}: {kind} file has no 'SDT:' marker: {rel}")
        if "LICENSE" not in listed or not (base / "LICENSE").is_file():
            errors.append(f"{name}: LICENSE must be copied and listed")
        for p in sorted(base.rglob("*")):
            parts = set(p.relative_to(base).parts)
            if parts & IGNORED_PARTS:
                continue
            rel = p.relative_to(base).as_posix()
            if p.is_dir():
                if p.name in FORBIDDEN_DIRS:
                    errors.append(f"{name}: forbidden folder {rel} (no hooks or plugin manifests)")
                continue
            if p.name in FORBIDDEN_FILES:
                errors.append(f"{name}: forbidden file {rel} (no hooks or plugin manifests)")
            if rel not in listed:
                errors.append(f"{name}: {rel} is not in MANIFEST.json")

    if SKILLS_ROOT.is_dir():
        for d in sorted(SKILLS_ROOT.iterdir()):
            if d.is_dir() and d.resolve() not in listed_dirs:
                errors.append(f".claude/skills/{d.name} is not in MANIFEST.json")
        for p in SKILLS_ROOT.rglob("*"):
            if p.is_dir() and p.name in FORBIDDEN_DIRS and not (set(p.parts) & IGNORED_PARTS):
                errors.append(f"forbidden folder {p.relative_to(REPO_ROOT).as_posix()}")
    return errors


def main() -> int:
    errors = check()
    if errors:
        for e in errors:
            print(f"FAIL {e}")
        return 1
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    counts = ", ".join(
        f"{s['name']}: {len(s.get('unchanged', {}))} unchanged, {len(s.get('adapted', {}))} adapted, "
        f"{len(s.get('added', {}))} added" for s in m["skills"]
    )
    print(f"ok: {counts}; no hooks or plugin manifests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
