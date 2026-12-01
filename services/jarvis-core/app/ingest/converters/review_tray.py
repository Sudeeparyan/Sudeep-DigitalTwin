"""Owner review tray for low-confidence document conversions (SDT-JRV-006; F-03, R16).

Any file whose conversion confidence falls below ``REVIEW_THRESHOLD`` (0.65) is
staged atomically under ``<vault_root>/review_tray/`` with a Markdown preview and
a JSON manifest so the owner can inspect, fix, or approve it before it enters
compiled knowledge. Stored manifests use only basenames and vault-relative POSIX
paths (never local OS paths).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ...memory.vault import clean_title, slugify
from .models import ConversionResult

REVIEW_TRAY_DIR = "review_tray"


def _atomic_write_new(folder: Path, stem: str, suffix: str, data: bytes) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for n in range(1, 1000):
        candidate = folder / (f"{stem}{suffix}" if n == 1 else f"{stem}-{n}{suffix}")
        if candidate.exists():
            continue
        tmp = folder / f".{candidate.name}.tmp"
        tmp.write_bytes(data)
        try:
            os.link(tmp, candidate)
        except FileExistsError:
            continue
        except OSError:
            if candidate.exists():
                continue
            os.replace(tmp, candidate)
            return candidate
        finally:
            if tmp.exists():
                tmp.unlink()
        return candidate
    raise OSError(f"could not allocate free filename for {stem}{suffix} in {folder.name}")


def _atomic_write_replace(target: Path, data: bytes) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.parent / f".{target.name}.tmp"
    tmp.write_bytes(data)
    os.replace(tmp, target)
    return target


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def stage_to_review_tray(
    result: ConversionResult,
    source_path: Path,
    vault_root: Path | str,
    *,
    tray_dir: str = REVIEW_TRAY_DIR,
    now: datetime | None = None,
) -> Path:
    """Stage a low-confidence conversion into ``<vault_root>/review_tray/``.

    Writes both ``<stem>.md`` (frontmatter + extracted Markdown) and
    ``<stem>.review.json`` (structured review metadata). Updates ``result.review_path``
    with the vault-relative POSIX path to the staged Markdown file.
    """
    root = Path(vault_root)
    tray = root / tray_dir
    ts = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    date_str = ts[:10]

    stem = slugify(source_path.stem or result.title or "review-item")
    title = clean_title(result.title or source_path.stem or source_path.name)
    sha256 = _file_sha256(source_path) if source_path.is_file() else hashlib.sha256(result.markdown.encode("utf-8")).hexdigest()

    warnings_yaml = ", ".join(result.warnings)
    frontmatter = "\n".join(
        [
            "---",
            f"title: {title}",
            "type: review",
            "status: needs_review",
            f"source_name: {clean_title(source_path.name, 120)}",
            f"source_type: {result.source_type}",
            f"confidence: {result.confidence:.4f}",
            f"converter: {clean_title(result.converter or 'unknown', 80)}",
            f"warnings: [{warnings_yaml}]",
            f"sha256: {sha256}",
            f"staged_at: {ts}",
            f"created: {date_str}",
            f"updated: {date_str}",
            "---",
            "",
        ]
    )
    body = result.markdown.strip() or f"# {title}\n\n_No extractable content._"
    md_path = _atomic_write_new(tray, stem, ".md", (frontmatter + body + "\n").encode("utf-8"))
    rel_md = md_path.relative_to(root).as_posix()
    result.review_path = rel_md

    manifest: dict[str, Any] = {
        **result.to_dict(),
        "source_name": source_path.name,
        "sha256": sha256,
        "staged_at": ts,
        "markdown_rel": rel_md,
        "status": "needs_review",
    }
    manifest_path = md_path.with_suffix(".review.json")
    _atomic_write_replace(manifest_path, (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return md_path


def list_review_tray(vault_root: Path | str, *, tray_dir: str = REVIEW_TRAY_DIR) -> list[dict[str, Any]]:
    """Return all staged review manifests currently waiting in ``review_tray/``."""
    tray = Path(vault_root) / tray_dir
    if not tray.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for manifest_file in sorted(tray.glob("*.review.json")):
        try:
            data = json.loads(manifest_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                items.append(data)
        except (OSError, json.JSONDecodeError):
            continue
    return items


def approve_review_item(
    vault_root: Path | str,
    stem: str,
    *,
    dest_folder: str = "03-resources/ingested",
    tray_dir: str = REVIEW_TRAY_DIR,
) -> Path:
    """Promote an approved review-tray note into the vault and clear its pending manifest."""
    root = Path(vault_root)
    tray = root / tray_dir
    clean_stem = Path(stem).stem
    md_path = tray / f"{clean_stem}.md"
    if not md_path.is_file():
        raise FileNotFoundError(f"review item not found: {tray_dir}/{clean_stem}.md")

    raw = md_path.read_text(encoding="utf-8")
    promoted = re.sub(r"(?m)^status:\s*needs_review\s*$", "status: active\nreviewed: true", raw, count=1)
    promoted = re.sub(r"(?m)^type:\s*review\s*$", "type: resource", promoted, count=1)

    target = _atomic_write_new(root / dest_folder, clean_stem, ".md", promoted.encode("utf-8"))
    md_path.unlink(missing_ok=True)
    md_path.with_suffix(".review.json").unlink(missing_ok=True)
    return target
