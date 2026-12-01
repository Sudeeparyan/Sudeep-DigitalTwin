#!/usr/bin/env python3
"""Unified Brag Studio CLI (SDT-GEN-004, AGENTS.md R25).

Usage:
  python tools/brag-studio/cli.py render --repo <name> --out <dir> [--fast] [--format landscape|vertical|square]
  python tools/brag-studio/cli.py check-gates --repo <name> --dir <dir>
  python tools/brag-studio/cli.py publish --dir <dir> [--repo <name>] [--tag trailers-YYYY.MM] [--dry-run] [--owner-approved]
  python tools/brag-studio/cli.py list-eligible [--flagship-only]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from gates import authorship_gate, load_repos_catalog, run_all_gates  # noqa: E402
from publish import PublishRefusedError, publish_release  # noqa: E402
from render import AuthorshipRefusedError, RenderError, render_trailer  # noqa: E402


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brag-studio",
        description="Brag Studio launch-video pipeline (public non-fork repos only, 4-gate safety).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # render
    p_render = sub.add_parser("render", help="Render 20s MP4 trailer + <=120 KB WebP poster.")
    p_render.add_argument("--repo", required=True, help="Public original repo name in repos.json.")
    p_render.add_argument("--out", required=True, help="Output directory for trailer deliverables.")
    p_render.add_argument("--fast", action="store_true", help="Use fast 720p/ultrafast preset (CI).")
    p_render.add_argument(
        "--format",
        default="landscape",
        choices=["landscape", "vertical", "square"],
        help="Video aspect format (default: landscape).",
    )
    p_render.add_argument("--duration", type=float, default=20.0, help="Target duration in seconds (default: 20.0).")
    p_render.add_argument("--repos-json", default=None, help="Optional override path to repos.json.")
    p_render.add_argument("--skip-gates", action="store_true", help="Skip Gates 2-4 after rendering.")

    # check-gates
    p_gates = sub.add_parser("check-gates", help="Run all 4 Brag Studio gates on a render directory.")
    p_gates.add_argument("--repo", required=True, help="Repository name in repos.json.")
    p_gates.add_argument("--dir", required=True, help="Directory containing rendered trailer artifacts.")
    p_gates.add_argument("--repos-json", default=None, help="Optional override path to repos.json.")

    # publish
    p_pub = sub.add_parser("publish", help="Publish an owner-approved trailer to GitHub Releases.")
    p_pub.add_argument("--dir", required=True, help="Directory containing rendered & verified trailer artifacts.")
    p_pub.add_argument("--repo", default=None, help="Optional repo name (defaults to metadata.json).")
    p_pub.add_argument("--tag", default=None, help="Release tag matching trailers-YYYY.MM.")
    p_pub.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        default=True,
        help="Validate and print release plan without uploading (default).",
    )
    p_pub.add_argument(
        "--execute",
        dest="dry_run",
        action="store_false",
        help="Execute actual GitHub Release upload (requires all 4 gates + owner approval).",
    )
    p_pub.add_argument(
        "--owner-approved",
        action="store_true",
        default=False,
        help="Explicit owner approval flag required by R25.",
    )
    p_pub.add_argument("--repos-json", default=None, help="Optional override path to repos.json.")

    # list-eligible
    p_list = sub.add_parser("list-eligible", help="List repos passing Gate 1 (authorship_gate).")
    p_list.add_argument("--flagship-only", action="store_true", help="Only include flagship repos.")
    p_list.add_argument("--repos-json", default=None, help="Optional override path to repos.json.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    repos_json = Path(args.repos_json) if getattr(args, "repos_json", None) else None

    if args.command == "render":
        try:
            res = render_trailer(
                args.repo,
                Path(args.out),
                fast=bool(args.fast),
                fmt=args.format,
                duration_s=float(args.duration),
                repos_json=repos_json,
                run_gates=not bool(args.skip_gates),
            )
        except (AuthorshipRefusedError, RenderError, ValueError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
            return 1
        print(json.dumps(res, indent=2))
        return 0 if res.get("ok") else 1

    if args.command == "check-gates":
        res = run_all_gates(args.repo, Path(args.dir), repos_json=repos_json)
        print(json.dumps(res, indent=2))
        return 0 if res.get("ok") else 1

    if args.command == "publish":
        try:
            res = publish_release(
                Path(args.dir),
                repo_name=args.repo,
                tag=args.tag,
                dry_run=bool(args.dry_run),
                owner_approved=bool(args.owner_approved),
                repos_json=repos_json,
            )
        except PublishRefusedError as exc:
            print(json.dumps({"ok": False, "refused": True, "error": str(exc)}, indent=2))
            return 1
        print(json.dumps(res, indent=2))
        return 0

    if args.command == "list-eligible":
        catalog = load_repos_catalog(repos_json)
        cat_owner = catalog.get("owner")
        eligible = []
        for entry in catalog["repos"]:
            if args.flagship_only and not entry.get("flagship"):
                continue
            g1 = authorship_gate(entry, catalog_owner=cat_owner)
            if g1.passed:
                eligible.append(
                    {
                        "name": entry["name"],
                        "language": entry.get("language"),
                        "flagship": bool(entry.get("flagship")),
                        "stars": entry.get("stars", 0),
                    }
                )
        print(json.dumps({"count": len(eligible), "repos": eligible}, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
