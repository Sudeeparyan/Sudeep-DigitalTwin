#!/usr/bin/env python3
"""Vendor the must-have repos as filtered snapshots (SDT-OPS-002, ADR-002 as amended 2026-11-28).

Each entry in vendor/MANIFEST.json names a repo, a branch and a pinned commit. This script exports exactly the files
git tracks at that commit (git archive), skips the `exclude` path prefixes (prebuilt binaries, benchmark artefacts),
writes them to vendor/<name>/, and records file count, bytes and a content hash in the manifest.

    python vendor/sync.py                 # re-create every vendor/<name>/ from its pinned commit
    python vendor/sync.py --verify        # check vendor/ still matches the manifest hashes (no writes)
    python vendor/sync.py --bump NAME     # move NAME to the latest commit of its branch, then re-create it

Sources: a local clone under example_code/core/<name> is used when it is at the pinned commit; otherwise the repo is
fetched into a temporary folder. Downloaded code is never executed here. Standard library only (Python 3.12).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

VENDOR = Path(__file__).resolve().parent
ROOT = VENDOR.parent
MANIFEST = VENDOR / "MANIFEST.json"
LOCAL = ROOT / "example_code" / "core"


def git(*args: str, cwd: Path | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout.decode(errors="replace").strip()


def source_for(entry: dict, tmp: Path) -> Path:
    local = LOCAL / entry.get("local", entry["name"])
    if (local / ".git").exists():
        try:
            if git("rev-parse", "HEAD", cwd=local) == entry["commit"]:
                return local
        except SystemExit:
            pass
    dest = tmp / entry["name"]
    git("init", "-q", str(dest))
    git("fetch", "-q", "--depth", "1", entry["url"], entry["commit"], cwd=dest)
    git("checkout", "-q", "FETCH_HEAD", cwd=dest)
    return dest


def excluded(path: str, prefixes: list[str]) -> bool:
    return any(path == p.rstrip("/") or path.startswith(p.rstrip("/") + "/") for p in prefixes)


def content_hash(files: dict[str, bytes]) -> str:
    h = hashlib.sha256()
    for path in sorted(files):
        h.update(path.encode() + b"\0" + hashlib.sha256(files[path]).hexdigest().encode() + b"\n")
    return h.hexdigest()


def export(entry: dict, src: Path) -> dict[str, bytes]:
    data = subprocess.run(["git", "archive", "--format=tar", entry["commit"]], cwd=src, capture_output=True, check=True)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data.stdout)) as tar:
        for m in tar.getmembers():
            if m.isfile() and not excluded(m.name, entry.get("exclude", [])):
                files[m.name] = tar.extractfile(m).read()
    return files


def on_disk(entry: dict) -> dict[str, bytes]:
    base = VENDOR / entry["name"]
    return {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob("*") if p.is_file()}


def write(entry: dict, files: dict[str, bytes]) -> None:
    base = VENDOR / entry["name"]
    if base.exists():
        shutil.rmtree(base)
    for path, blob in files.items():
        target = base / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--bump")
    a = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures = 0
    with tempfile.TemporaryDirectory() as t:
        for entry in manifest["repos"]:
            if a.verify:
                ok = (VENDOR / entry["name"]).exists() and content_hash(on_disk(entry)) == entry.get("content_sha256")
                print(f"{'ok  ' if ok else 'DIFF'} vendor/{entry['name']} @ {entry['commit'][:12]}")
                failures += not ok
                continue
            if a.bump == entry["name"]:
                entry["commit"] = git("ls-remote", entry["url"], f"refs/heads/{entry['branch']}").split()[0]
            files = export(entry, source_for(entry, Path(t)))
            write(entry, files)
            entry.update(file_count=len(files), bytes=sum(map(len, files.values())), content_sha256=content_hash(files))
            print(f"vendor/{entry['name']}: {len(files)} files, {entry['bytes'] / 1048576:.1f} MB @ {entry['commit'][:12]}")
    if not a.verify:
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
