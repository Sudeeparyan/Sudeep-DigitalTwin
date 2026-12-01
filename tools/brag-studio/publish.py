#!/usr/bin/env python3
"""Brag Studio GitHub Release asset publisher (SDT-GEN-004, AGENTS.md R25, doc 14 §5.5).

Defaults to `--dry-run` (no network calls). Refuses to publish — even in dry-run — unless:
  1. All 4 mandatory gates (authorship, privacy, fact, self-watch) pass live re-verification,
  2. `self-watch-report.json` has `owner_approved: true`, AND
  3. `--owner-approved` (`owner_approved=True`) is explicitly passed by the owner.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from gates import MAX_POSTER_BYTES, run_all_gates, validate_credits  # noqa: E402

DEFAULT_TARGET_REPO = "Sudeeparyan/Sudeep-DigitalTwin"
_TAG_RE = re.compile(r"^trailers-[0-9]{4}\.[0-9]{2}$")


class PublishRefusedError(RuntimeError):
    """Raised whenever R25 safety gates or owner approval checks fail."""


def default_release_tag(today: dt.date | None = None) -> str:
    d = today or dt.date.today()
    return f"trailers-{d.year:04d}.{d.month:02d}"


def build_manifest_entry(
    *,
    repo: str,
    title: str,
    poster_bytes: int,
    tag: str,
    duration_s: float,
    fmt: str,
    credits: list[dict[str, Any]],
    approved_on: str | None = None,
) -> dict[str, Any]:
    """Construct an entry conforming to packages/world-data/schema/trailer-manifest.schema.json."""
    date_str = approved_on or dt.date.today().isoformat()
    video_url = (
        f"https://github.com/{DEFAULT_TARGET_REPO}/releases/download/{tag}/{repo}.mp4"
    )
    return {
        "repo": repo,
        "title": title[:120],
        "poster": f"trailers/{repo}.webp",
        "poster_bytes": int(poster_bytes),
        "video_url": video_url,
        "duration_s": round(float(duration_s), 3),
        "format": fmt,
        "credits": credits,
        "approved_on": date_str,
        "gates": {
            "privacy_scan": True,
            "self_watch": True,
            "file_checks": True,
            "licences": True,
            "owner_approved": True,
        },
    }


def verify_publish_readiness(
    out_dir: Path | str,
    *,
    repo_name: str | None = None,
    tag: str | None = None,
    owner_approved: bool = False,
    repos_json: Path | None = None,
    expected_owner: str | None = None,
) -> dict[str, Any]:
    """Strictly verify all 4 gates AND dual owner approval before any publish action."""
    target_dir = Path(out_dir)
    reasons: list[str] = []

    if not target_dir.is_dir():
        raise PublishRefusedError(f"Render directory does not exist: {target_dir.name}")

    # 1. Explicit CLI/caller --owner-approved flag is mandatory (R25)
    if not owner_approved:
        reasons.append(
            "Refused (R25): explicit --owner-approved flag is required before publishing."
        )

    # 2. self-watch-report.json must exist and carry owner_approved: true
    report_path = target_dir / "self-watch-report.json"
    report_data: dict[str, Any] = {}
    if not report_path.is_file():
        reasons.append("Refused: self-watch-report.json is missing; run check-gates first.")
    else:
        report_data = json.loads(report_path.read_text(encoding="utf-8"))
        if report_data.get("owner_approved") is not True:
            reasons.append(
                "Refused (R25): self-watch-report.json has owner_approved != true. "
                "Owner must review keyframes and set owner_approved: true before publishing."
            )

    metadata_path = target_dir / "metadata.json"
    metadata = (
        json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata_path.is_file()
        else {}
    )
    resolved_repo = repo_name or str(metadata.get("repo") or report_data.get("repo") or "").strip()
    if not resolved_repo:
        reasons.append("Refused: could not determine repository name from metadata or arguments.")

    release_tag = tag or default_release_tag()
    if not _TAG_RE.match(release_tag):
        reasons.append(
            f"Refused: release tag '{release_tag}' must match trailers-YYYY.MM (trailer-manifest.schema.json)."
        )

    # 3. Live re-verification of all 4 gates (never trust stale/tampered reports)
    gate_report: dict[str, Any] | None = None
    if resolved_repo:
        gate_report = run_all_gates(
            resolved_repo,
            target_dir,
            repos_json=repos_json,
            expected_owner=expected_owner,
            preserve_owner_approval=True,
        )
        if not gate_report["ok"]:
            for gname, gres in gate_report["gates"].items():
                if not gres["passed"]:
                    detail = "; ".join(gres.get("reasons") or ["failed"])
                    reasons.append(f"Refused: {gname} failed ({detail})")

    # 4. Verify required binary deliverables and credits
    video_file = target_dir / str(metadata.get("video_file") or "brag.mp4")
    poster_file = target_dir / str(metadata.get("poster_file") or "poster.webp")
    if not video_file.is_file() or video_file.stat().st_size == 0:
        reasons.append("Refused: rendered MP4 file is missing or empty.")
    if not poster_file.is_file() or poster_file.stat().st_size == 0:
        reasons.append("Refused: WebP poster file is missing or empty.")
    elif poster_file.stat().st_size > MAX_POSTER_BYTES:
        reasons.append(
            f"Refused: WebP poster ({poster_file.stat().st_size} bytes) exceeds 120 KB cap."
        )

    credits_path = target_dir / "credits.json"
    credits = (
        json.loads(credits_path.read_text(encoding="utf-8"))
        if credits_path.is_file()
        else []
    )
    credit_errors = validate_credits(credits)
    for err in credit_errors:
        reasons.append(f"Refused: {err}")

    if reasons:
        raise PublishRefusedError("\n".join(reasons))

    assert gate_report is not None
    sw_details = gate_report["gates"]["self_watch_gate"]["details"]
    manifest_entry = build_manifest_entry(
        repo=resolved_repo,
        title=str(metadata.get("title") or resolved_repo),
        poster_bytes=poster_file.stat().st_size,
        tag=release_tag,
        duration_s=float(sw_details["duration_s"]),
        fmt=str(metadata.get("format") or "landscape"),
        credits=credits,
    )

    return {
        "repo": resolved_repo,
        "tag": release_tag,
        "video_file": video_file,
        "poster_file": poster_file,
        "gates": gate_report["gates"],
        "manifest_entry": manifest_entry,
    }


def publish_release(
    out_dir: Path | str,
    *,
    repo_name: str | None = None,
    tag: str | None = None,
    dry_run: bool = True,
    owner_approved: bool = False,
    repos_json: Path | None = None,
    expected_owner: str | None = None,
    target_repo: str = DEFAULT_TARGET_REPO,
) -> dict[str, Any]:
    """Upload an approved Brag Studio MP4 to GitHub Releases (dry-run by default)."""
    ready = verify_publish_readiness(
        out_dir,
        repo_name=repo_name,
        tag=tag,
        owner_approved=owner_approved,
        repos_json=repos_json,
        expected_owner=expected_owner,
    )

    repo = ready["repo"]
    release_tag = ready["tag"]
    video_file: Path = ready["video_file"]
    asset_spec = f"{video_file.name}#{repo}.mp4"

    commands = [
        ["gh", "release", "view", release_tag, "--repo", target_repo],
        [
            "gh",
            "release",
            "create",
            release_tag,
            "--repo",
            target_repo,
            "--title",
            f"Brag Studio Trailers ({release_tag})",
            "--notes",
            "Owner-approved public original repository trailers (doc 14 §5.5).",
        ],
        [
            "gh",
            "release",
            "upload",
            release_tag,
            asset_spec,
            "--clobber",
            "--repo",
            target_repo,
        ],
    ]

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "published": False,
            "repo": repo,
            "tag": release_tag,
            "target_repo": target_repo,
            "video_url": ready["manifest_entry"]["video_url"],
            "commands": commands,
            "manifest_entry": ready["manifest_entry"],
        }

    gh_bin = shutil.which("gh")
    if not gh_bin:
        raise PublishRefusedError("GitHub CLI (gh) not found on PATH; cannot execute live upload.")

    # Ensure release tag exists
    view_proc = subprocess.run(
        [gh_bin, "release", "view", release_tag, "--repo", target_repo],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if view_proc.returncode != 0:
        create_proc = subprocess.run(
            [
                gh_bin,
                "release",
                "create",
                release_tag,
                "--repo",
                target_repo,
                "--title",
                f"Brag Studio Trailers ({release_tag})",
                "--notes",
                "Owner-approved public original repository trailers (doc 14 §5.5).",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if create_proc.returncode != 0:
            raise PublishRefusedError(
                f"gh release create failed: {create_proc.stderr.strip()[:240]}"
            )

    upload_proc = subprocess.run(
        [
            gh_bin,
            "release",
            "upload",
            release_tag,
            f"{video_file.resolve()}#{repo}.mp4",
            "--clobber",
            "--repo",
            target_repo,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if upload_proc.returncode != 0:
        raise PublishRefusedError(
            f"gh release upload failed: {upload_proc.stderr.strip()[:240]}"
        )

    return {
        "ok": True,
        "dry_run": False,
        "published": True,
        "repo": repo,
        "tag": release_tag,
        "target_repo": target_repo,
        "video_url": ready["manifest_entry"]["video_url"],
        "manifest_entry": ready["manifest_entry"],
    }
