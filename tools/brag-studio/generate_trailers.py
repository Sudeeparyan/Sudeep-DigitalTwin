#!/usr/bin/env python3
"""Generate the first 13 Brag Studio trailer posters & catalog (SDT-GEN-005, R19/R25).

Reads the 12 flagship original public repositories plus the `SDT-M1` `Sudeep-DigitalTwin`
world brag entry from `packages/world-data/repos/repos.json`, verifies Gates 1-3
(`authorship_gate`, `privacy_gate`, `fact_gate`) on every entry, renders 13 crisp
high-contrast `640x360` WebP posters (`<= 120 KB`, non-blank verified) into
`apps/world/public/trailers/posters/<slug>.webp`, and writes:
  - `apps/world/public/trailers/trailers.json`
  - `apps/world/public/trailers/licences.json`

Binary MP4 trailers are NOT committed to git; each catalog entry carries its Q18
GitHub Release asset URL (`trailers-YYYY.MM`) and `approval_status: "pending_owner_release"`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from gates import (  # noqa: E402
    DEFAULT_OWNER,
    MAX_POSTER_BYTES,
    MIN_KEYFRAME_ENTROPY_BITS,
    MIN_KEYFRAME_LUMA_STD,
    REPO_ROOT,
    _analyze_png_luma,
    _ffprobe_json,
    authorship_gate,
    fact_gate,
    load_repos_catalog,
    privacy_gate,
)
from publish import DEFAULT_TARGET_REPO  # noqa: E402
from render import (  # noqa: E402
    DEFAULT_DURATION_S,
    RenderError,
    _clean_text,
    _escape_ffmpeg_path,
    _find_font_file,
    _language_breakdown,
    build_storyboard,
    build_text_deliverables,
)

DEFAULT_OUT_DIR = REPO_ROOT / "apps" / "world" / "public" / "trailers"
DEFAULT_RELEASE_TAG = "trailers-2026.12"
POSTER_WIDTH = 640
POSTER_HEIGHT = 360
RENDER_SUPERSAMPLE_W = 1280
RENDER_SUPERSAMPLE_H = 720

WORLD_BRAG_REPO = "Sudeep-DigitalTwin"
WORLD_BRAG_SLUG = "sdt-m1-world-brag"
WORLD_BRAG_MILESTONE = "SDT-M1"
EXPECTED_FLAGSHIP_COUNT = 12
EXPECTED_TOTAL_COUNT = 13

# High-contrast per-group studio palettes (all WCAG AAA contrast for primary text on dark card)
GROUP_PALETTES: dict[str, dict[str, Any]] = {
    "A": {
        "bg": "0x060c18",
        "card": "0x0d172a",
        "border": "0x1e3a5f",
        "accent": "0x00e5ff",
        "badge_bg": "0x083344",
        "badge_fg": "0x67e8f9",
        "sub_fg": "0xe2e8f0",
        "muted_fg": "0x94a3b8",
        "bars": ["0x00e5ff", "0x38bdf8", "0x818cf8", "0x10b981"],
    },
    "B": {
        "bg": "0x070a19",
        "card": "0x101730",
        "border": "0x273566",
        "accent": "0x38bdf8",
        "badge_bg": "0x172554",
        "badge_fg": "0x7dd3fc",
        "sub_fg": "0xe2e8f0",
        "muted_fg": "0x94a3b8",
        "bars": ["0x38bdf8", "0x6366f1", "0x22d3ee", "0xa78bfa"],
    },
    "C": {
        "bg": "0x061311",
        "card": "0x0c211e",
        "border": "0x1b4d44",
        "accent": "0x10b981",
        "badge_bg": "0x064e3b",
        "badge_fg": "0x6ee7b7",
        "sub_fg": "0xecfdf5",
        "muted_fg": "0x99f6e4",
        "bars": ["0x10b981", "0x14b8a6", "0x34d399", "0x38bdf8"],
    },
    "D": {
        "bg": "0x0d0819",
        "card": "0x17102b",
        "border": "0x3b2466",
        "accent": "0xa855f7",
        "badge_bg": "0x3b0764",
        "badge_fg": "0xd8b4fe",
        "sub_fg": "0xf3e8ff",
        "muted_fg": "0xc4b5fd",
        "bars": ["0xa855f7", "0xec4899", "0x6366f1", "0x38bdf8"],
    },
    "G": {
        "bg": "0x140d06",
        "card": "0x22160c",
        "border": "0x593718",
        "accent": "0xf59e0b",
        "badge_bg": "0x451a03",
        "badge_fg": "0xfcd34d",
        "sub_fg": "0xfef3c7",
        "muted_fg": "0xfdba74",
        "bars": ["0xf59e0b", "0xfb7185", "0x38bdf8", "0x10b981"],
    },
    "MILESTONE": {
        "bg": "0x070b16",
        "card": "0x0f172a",
        "border": "0x92400e",
        "accent": "0xf59e0b",
        "badge_bg": "0x451a03",
        "badge_fg": "0xfde68a",
        "sub_fg": "0xf8fafc",
        "muted_fg": "0x7dd3fc",
        "bars": ["0xf59e0b", "0x00e5ff", "0x6366f1", "0x10b981"],
    },
}


class TrailerCatalogError(RuntimeError):
    """Raised when catalog selection, gates, or poster verification fails."""


def slugify_repo(name: str) -> str:
    """Convert a GitHub repository name into a lowercase POSIX-safe URL slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not slug:
        raise TrailerCatalogError(f"Cannot derive slug from repo name: {name!r}")
    return slug


def ascii_display(text: str, max_len: int = 120) -> str:
    """Normalize display strings to crisp printable ASCII for ffmpeg drawtext & JSON."""
    s = text.replace("\u2192", "->").replace("\u2190", "<-")
    s = _clean_text(s, max_len=max_len * 2)
    # Strip emoji / non-ASCII glyphs that render as missing-glyph tofu boxes in TTF fonts
    s = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_len:
        cut = s[: max_len - 3].rsplit(" ", 1)[0].rstrip(".,;:- ")
        s = (cut if cut else s[: max_len - 3]) + "..."
    return s


def wrap_lines(text: str, max_chars: int = 48, max_lines: int = 2) -> list[str]:
    """Word-wrap text deterministically into at most `max_lines` crisp lines."""
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) == max_lines - 1:
                break
    remaining_idx = sum(len(ln.split()) for ln in lines) + len(current.split())
    tail_words = words[remaining_idx:]
    if tail_words:
        current = f"{current} {' '.join(tail_words)}"
    if len(current) > max_chars:
        cut = current[: max_chars - 3].rsplit(" ", 1)[0].rstrip(".,;:- ")
        current = (cut if cut else current[: max_chars - 3]) + "..."
    lines.append(current)
    return lines[:max_lines]


def sha256_file(path: Path) -> str:
    """Return lowercase 64-char SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def release_mp4_url(
    repo: str,
    *,
    tag: str = DEFAULT_RELEASE_TAG,
    target_repo: str = DEFAULT_TARGET_REPO,
) -> str:
    """Build Q18 GitHub Release asset URL (`trailers-YYYY.MM/<repo>.mp4`)."""
    if not re.match(r"^trailers-[0-9]{4}\.[0-9]{2}$", tag):
        raise TrailerCatalogError(f"Release tag '{tag}' must match trailers-YYYY.MM.")
    return f"https://github.com/{target_repo}/releases/download/{tag}/{repo}.mp4"


def select_first_13_entries(
    repos_json: Path | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Select the 12 flagship public original repos + SDT-M1 Sudeep-DigitalTwin world brag."""
    catalog = load_repos_catalog(repos_json)
    catalog_owner = str(catalog.get("owner") or DEFAULT_OWNER)
    repos = catalog["repos"]

    flagships = [r for r in repos if isinstance(r, dict) and r.get("flagship") is True]
    if len(flagships) != EXPECTED_FLAGSHIP_COUNT:
        raise TrailerCatalogError(
            f"Expected {EXPECTED_FLAGSHIP_COUNT} flagship repos in repos.json, found {len(flagships)}."
        )

    world_entry = next(
        (
            r
            for r in repos
            if isinstance(r, dict) and str(r.get("name") or "") == WORLD_BRAG_REPO
        ),
        None,
    )
    if world_entry is None:
        raise TrailerCatalogError(
            f"World brag repository '{WORLD_BRAG_REPO}' not found in repos.json."
        )

    selected: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()

    for entry in flagships:
        repo_name = str(entry["name"])
        slug = slugify_repo(repo_name)
        if slug in seen_slugs:
            raise TrailerCatalogError(f"Duplicate trailer slug '{slug}' for repo '{repo_name}'.")
        seen_slugs.add(slug)
        selected.append(
            {
                "id": slug,
                "slug": slug,
                "repo": repo_name,
                "trailer_kind": "flagship",
                "milestone": None,
                "entry": entry,
            }
        )

    selected.append(
        {
            "id": WORLD_BRAG_SLUG,
            "slug": WORLD_BRAG_SLUG,
            "repo": WORLD_BRAG_REPO,
            "trailer_kind": "world_milestone",
            "milestone": WORLD_BRAG_MILESTONE,
            "entry": world_entry,
        }
    )

    if len(selected) != EXPECTED_TOTAL_COUNT:
        raise TrailerCatalogError(
            f"Expected {EXPECTED_TOTAL_COUNT} total trailer entries, built {len(selected)}."
        )
    return selected, catalog_owner


def derive_title_and_tagline(
    entry: dict[str, Any],
    *,
    is_world_brag: bool = False,
) -> tuple[str, str]:
    """Derive a concise, strictly repos.json-grounded (title, tagline) pair."""
    repo_name = str(entry["name"])
    primary_lang = str(entry.get("language") or "Multi-language")
    lang_map = entry.get("languages") if isinstance(entry.get("languages"), dict) else {}
    tree = entry.get("tree") if isinstance(entry.get("tree"), dict) else {}
    dirs = [str(d) for d in (tree.get("dirs") or [])]
    key_files = [str(f) for f in (tree.get("key_files") or [])]

    if is_world_brag:
        title = "Sudeep's Digital World (SDT-M1)"
        tagline = (
            "Mobile-first playable 3D Cognitive Digital Twin, Second Brain & "
            "Floating GitHub Repositories Universe."
        )
        return ascii_display(title, 96), ascii_display(tagline, 120)

    excerpt = entry.get("readme_excerpt")
    desc = entry.get("description")

    if isinstance(excerpt, str) and excerpt.strip():
        segments = [ascii_display(seg, 220) for seg in excerpt.split("\u00b7")]
        segments = [seg for seg in segments if seg]
        heading = segments[0] if segments else repo_name
        # Keep title crisp and anchored to the repo name
        if heading.lower().startswith(repo_name.lower()):
            title = heading
        else:
            title = f"{repo_name} - {heading}"

        # Rejoin wrapped README prose segments separated by middots before sentence splitting
        body_segments = [
            seg
            for seg in segments[1:]
            if not seg.lower().startswith(("table of contents", "status:", "features"))
        ]
        joined_body = " ".join(body_segments)
        tagline = ""
        if joined_body:
            first_sentence = re.split(r"(?<=[.!?])\s+", joined_body)[0].strip()
            if len(first_sentence) >= 20:
                tagline = first_sentence
        if not tagline:
            tagline = heading
        return ascii_display(title, 96), ascii_display(tagline, 118)

    if isinstance(desc, str) and desc.strip():
        clean_desc = ascii_display(desc, 118)
        return ascii_display(f"{repo_name} - {clean_desc}", 96), clean_desc

    # Strictly grounded fallback derived from real repos.json tree & language telemetry
    lang_count = len(lang_map)
    lang_label = f"{lang_count} language" + ("" if lang_count == 1 else "s")
    if dirs:
        chosen_dirs: list[str] = []
        for d in dirs[:3]:
            candidate = ", ".join([*chosen_dirs, d])
            if len(candidate) <= 42 or not chosen_dirs:
                chosen_dirs.append(d)
        dir_preview = ", ".join(chosen_dirs)
        tagline = f"Public original {primary_lang} flagship lab ({dir_preview}) spanning {lang_label}."
    elif key_files:
        file_preview = ", ".join(key_files[:2])
        tagline = f"Public original {primary_lang} flagship lab ({file_preview}) spanning {lang_label}."
    else:
        tagline = f"Public original {primary_lang} flagship lab by {DEFAULT_OWNER} ({lang_label})."

    title = f"{repo_name} - {primary_lang} Flagship Lab"
    return ascii_display(title, 96), ascii_display(tagline, 118)


def verify_entry_gates(
    item: dict[str, Any],
    *,
    catalog_owner: str,
    title: str,
    tagline: str,
    mp4_url: str,
) -> dict[str, Any]:
    """Run Gates 1-3 (authorship_gate, privacy_gate, fact_gate) on a trailer entry."""
    entry = item["entry"]
    repo_name = item["repo"]

    # Gate 1: Authorship & Visibility (public, non-fork, Sudeeparyan-authored)
    g1 = authorship_gate(entry, catalog_owner=catalog_owner)
    if not g1.passed:
        raise TrailerCatalogError(
            f"Gate 1 (authorship_gate) failed for '{repo_name}': {'; '.join(g1.reasons)}"
        )

    # Build grounded storyboard & text deliverables via tools/brag-studio/render.py
    storyboard = build_storyboard(entry, duration_s=DEFAULT_DURATION_S, fmt="landscape", fast=False)
    deliverables = build_text_deliverables(entry, storyboard)

    # Gate 2: Privacy Scan via scripts/privacy-scan.mjs on all generated text + catalog preview
    work_dir = Path(tempfile.mkdtemp(prefix="sdt_trailer_gate2_"))
    try:
        preview = {
            "id": item["id"],
            "repo": repo_name,
            "title": title,
            "tagline": tagline,
            "poster": f"trailers/posters/{item['slug']}.webp",
            "release_mp4_url": mp4_url,
            "duration_s": DEFAULT_DURATION_S,
            "approval_status": "pending_owner_release",
        }
        targets = [
            ("storyboard.json", json.dumps(storyboard, indent=2) + "\n"),
            ("brag-plan.md", deliverables["brag_plan_md"]),
            ("narration.txt", deliverables["narration_txt"]),
            ("captions.srt", deliverables["captions_srt"]),
            ("share-copy.txt", deliverables["share_copy_txt"]),
            ("credits.json", json.dumps(deliverables["credits"], indent=2) + "\n"),
            ("catalog-preview.json", json.dumps(preview, indent=2) + "\n"),
        ]
        target_paths: list[Path] = []
        for fname, content in targets:
            fpath = work_dir / fname
            fpath.write_text(content, encoding="utf-8")
            target_paths.append(fpath)

        g2 = privacy_gate(target_paths)
        if not g2.passed:
            raise TrailerCatalogError(
                f"Gate 2 (privacy_gate) failed for '{repo_name}': {'; '.join(g2.reasons)}"
            )
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    # Gate 3: Fact-Grounding against repos.json (checks storyboard, copy, AND catalog title/tagline)
    combined_share_copy = f"{deliverables['share_copy_txt']}\n{title}\n{tagline}\n"
    g3 = fact_gate(
        entry,
        storyboard=storyboard,
        narration=deliverables["narration_txt"],
        captions=deliverables["captions_srt"],
        share_copy=combined_share_copy,
        metadata={"repo": repo_name, "claims": storyboard["claims"]},
        credits=deliverables["credits"],
    )
    if not g3.passed:
        raise TrailerCatalogError(
            f"Gate 3 (fact_gate) failed for '{repo_name}': {'; '.join(g3.reasons)}"
        )

    return {
        "authorship_gate": g1.to_dict(),
        "privacy_gate": g2.to_dict(),
        "fact_gate": g3.to_dict(),
        "storyboard": storyboard,
        "deliverables": deliverables,
    }


def _build_poster_filtergraph(
    *,
    entry: dict[str, Any],
    repo_name: str,
    title: str,
    tagline: str,
    is_world_brag: bool,
    work_dir: Path,
) -> str:
    """Build a crisp, high-contrast 1280x720 -> 640x360 poster filtergraph for ffmpeg."""
    w = RENDER_SUPERSAMPLE_W
    h = RENDER_SUPERSAMPLE_H

    group = str(entry.get("group") or "B")
    palette_key = "MILESTONE" if is_world_brag else (group if group in GROUP_PALETTES else "B")
    pal = GROUP_PALETTES[palette_key]

    sans_font = _find_font_file(mono=False)
    mono_font = _find_font_file(mono=True)
    sans_opt = (
        f"expansion=none:fontfile={_escape_ffmpeg_path(sans_font)}:"
        if sans_font
        else "expansion=none:"
    )
    mono_opt = (
        f"expansion=none:fontfile={_escape_ffmpeg_path(mono_font)}:"
        if mono_font
        else sans_opt
    )

    txt_counter = 0

    def _txt(content: str) -> str:
        nonlocal txt_counter
        name = f"p_{txt_counter:03d}.txt"
        txt_counter += 1
        (work_dir / name).write_text(ascii_display(content, 160), encoding="utf-8")
        return name

    primary_lang = str(entry.get("language") or "Multi-language")
    lang_rows = _language_breakdown(entry, limit=4)
    lang_count = len(entry.get("languages") or {})
    tree = entry.get("tree") if isinstance(entry.get("tree"), dict) else {}
    dirs = [str(d) for d in (tree.get("dirs") or [])]
    key_files = [str(f) for f in (tree.get("key_files") or [])]
    stars = int(entry.get("stars", 0))
    forks = int(entry.get("forks", 0))

    # Hero title sizing so even 26-char repo names never clip horizontally
    hero_text = "SUDEEP'S DIGITAL WORLD" if is_world_brag else repo_name
    hero_len = len(hero_text)
    if hero_len <= 12:
        hero_fs = 82
    elif hero_len <= 18:
        hero_fs = 68
    elif hero_len <= 24:
        hero_fs = 56
    else:
        hero_fs = 48

    badge_text = (
        f"{WORLD_BRAG_MILESTONE} MILESTONE  |  WORLD BRAG  |  {primary_lang.upper()}"
        if is_world_brag
        else f"FLAGSHIP LAB  |  GROUP {group}  |  {primary_lang.upper()}"
    )
    play_badge = "20s TRAILER  |  16:9 HD"

    tagline_lines = wrap_lines(tagline, max_chars=54, max_lines=2)

    filters: list[str] = []

    # Outer edge top accent ribbon + deep framed card
    filters.append(f"drawbox=x=0:y=0:w={w}:h=10:color={pal['accent']}@0.98:t=fill")
    filters.append(f"drawbox=x=44:y=42:w={w - 88}:h={h - 84}:color={pal['card']}@0.96:t=fill")
    filters.append(f"drawbox=x=44:y=42:w={w - 88}:h={h - 84}:color={pal['border']}@0.95:t=3")
    # Glowing left architectural spine
    filters.append(f"drawbox=x=44:y=42:w=14:h={h - 84}:color={pal['accent']}@0.95:t=fill")
    # Decorative corner accent geometry (top-right subtle glow strip)
    filters.append(f"drawbox=x={w - 350}:y=42:w=306:h=6:color={pal['accent']}@0.85:t=fill")

    # Top-left pill badge
    filters.append(f"drawbox=x=92:y=78:w=590:h=46:color={pal['badge_bg']}@0.95:t=fill")
    filters.append(f"drawbox=x=92:y=78:w=590:h=46:color={pal['accent']}@0.90:t=2")
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(badge_text)}:fontcolor={pal['badge_fg']}"
        f":fontsize=21:x=112:y=91"
    )

    # Top-right trailer play pill
    filters.append(f"drawbox=x={w - 356}:y=78:w=276:h=46:color=0x090f1d@0.95:t=fill")
    filters.append(f"drawbox=x={w - 356}:y=78:w=276:h=46:color={pal['accent']}@0.75:t=2")
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(play_badge)}:fontcolor=0xffffff"
        f":fontsize=20:x={w - 336}:y=91"
    )

    # Hero Title
    filters.append(
        f"drawtext={sans_opt}textfile={_txt(hero_text)}:fontcolor=0xffffff"
        f":fontsize={hero_fs}:x=92:y=168"
    )

    # Subtitle / Display Title (when informative & distinct from raw repo name)
    subtitle_y = 266
    if not is_world_brag and title.lower() != repo_name.lower():
        sub_label = title
        if sub_label.lower().startswith(repo_name.lower() + " - "):
            sub_label = sub_label[len(repo_name) + 3 :]
        filters.append(
            f"drawtext={mono_opt}textfile={_txt(sub_label)}:fontcolor={pal['badge_fg']}"
            f":fontsize=24:x=92:y={subtitle_y}"
        )
        divider_y = 308
        tagline_y = 334
    elif is_world_brag:
        filters.append(
            f"drawtext={mono_opt}textfile={_txt('Sudeep-DigitalTwin  |  First Milestone Showcase')}"
            f":fontcolor={pal['badge_fg']}:fontsize=24:x=92:y={subtitle_y}"
        )
        divider_y = 308
        tagline_y = 334
    else:
        divider_y = 278
        tagline_y = 306

    # Glowing horizontal divider
    filters.append(f"drawbox=x=92:y={divider_y}:w=280:h=6:color={pal['accent']}@0.95:t=fill")
    filters.append(f"drawbox=x=382:y={divider_y + 2}:w=780:h=2:color={pal['border']}@0.90:t=fill")

    # 2-line wrapped crisp high-contrast tagline
    for idx, line in enumerate(tagline_lines):
        filters.append(
            f"drawtext={sans_opt}textfile={_txt(line)}:fontcolor={pal['sub_fg']}"
            f":fontsize=30:x=92:y={tagline_y + idx * 42}"
        )

    # Stacked proportional language breakdown bar (100% real repos.json byte shares)
    bar_x = 92
    bar_y = 468
    bar_total_w = w - 184
    bar_h = 22
    filters.append(f"drawbox=x={bar_x}:y={bar_y}:w={bar_total_w}:h={bar_h}:color=0x1e293b@0.95:t=fill")

    cursor_x = bar_x
    bar_colors = pal["bars"]
    if lang_rows:
        for i, row in enumerate(lang_rows):
            seg_w = max(14, int(round(bar_total_w * (float(row["pct"]) / 100.0))))
            if cursor_x + seg_w > bar_x + bar_total_w:
                seg_w = max(0, bar_x + bar_total_w - cursor_x)
            if seg_w > 0:
                col = bar_colors[i % len(bar_colors)]
                filters.append(
                    f"drawbox=x={cursor_x}:y={bar_y}:w={seg_w}:h={bar_h}:color={col}@0.96:t=fill"
                )
                cursor_x += seg_w
        legend_str = "   |   ".join(f"{r['name']} {r['pct']:.0f}%" for r in lang_rows[:4])
    else:
        filters.append(
            f"drawbox=x={bar_x}:y={bar_y}:w={bar_total_w}:h={bar_h}:color={pal['accent']}@0.96:t=fill"
        )
        legend_str = f"{primary_lang} 100%"

    filters.append(
        f"drawtext={mono_opt}textfile={_txt(legend_str)}:fontcolor={pal['muted_fg']}"
        f":fontsize=21:x=92:y=504"
    )

    # Bottom grounded telemetry strip
    filters.append(f"drawbox=x=92:y=564:w={w - 184}:h=72:color=0x060b16@0.95:t=fill")
    filters.append(f"drawbox=x=92:y=564:w={w - 184}:h=72:color={pal['border']}@0.85:t=2")

    repo_url_short = f"github.com/{DEFAULT_OWNER}/{repo_name}"
    url_fs = 19 if len(repo_url_short) > 40 else (21 if len(repo_url_short) > 34 else 23)
    url_y = 590 if url_fs <= 20 else 588
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(repo_url_short)}:fontcolor={pal['accent']}"
        f":fontsize={url_fs}:x=116:y={url_y}"
    )

    stats_str = (
        f"{len(dirs)} dirs  |  {len(key_files)} key files  |  {lang_count} langs"
        + (f"  |  {stars} stars" if stars > 0 else "")
        + (f"  |  {forks} forks" if forks > 0 else "")
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(stats_str)}:fontcolor=0xcbd5e1"
        f":fontsize=19:x={w - 116}-text_w:y=590"
    )

    # Supersample downscale to crisp 640x360
    filters.append(f"scale={POSTER_WIDTH}:{POSTER_HEIGHT}:flags=lanczos")
    return ",".join(filters)


def verify_poster_webp(poster_path: Path) -> dict[str, Any]:
    """Verify WebP poster dimensions (640x360), size (<= 120 KB), and non-blank contrast."""
    if not poster_path.is_file():
        raise TrailerCatalogError(f"Poster file not found: {poster_path.name}")
    size = poster_path.stat().st_size
    if size <= 0 or size > MAX_POSTER_BYTES:
        raise TrailerCatalogError(
            f"Poster {poster_path.name} size {size} bytes outside valid range (1..{MAX_POSTER_BYTES})."
        )

    probe = _ffprobe_json(poster_path)
    streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
    if not streams:
        raise TrailerCatalogError(f"Poster {poster_path.name} has no image stream.")
    width = int(streams[0].get("width", 0))
    height = int(streams[0].get("height", 0))
    codec = str(streams[0].get("codec_name") or "")
    if width != POSTER_WIDTH or height != POSTER_HEIGHT:
        raise TrailerCatalogError(
            f"Poster {poster_path.name} dimensions {width}x{height} != {POSTER_WIDTH}x{POSTER_HEIGHT}."
        )
    if codec.lower() != "webp":
        raise TrailerCatalogError(f"Poster {poster_path.name} codec '{codec}' is not webp.")

    luma = _analyze_png_luma(poster_path)
    non_blank = (
        luma["luma_std"] >= MIN_KEYFRAME_LUMA_STD
        and luma["entropy_bits"] >= MIN_KEYFRAME_ENTROPY_BITS
    )
    if not non_blank:
        raise TrailerCatalogError(
            f"Poster {poster_path.name} failed non-blank check "
            f"(luma_std={luma['luma_std']}, entropy_bits={luma['entropy_bits']})."
        )

    return {
        "width": width,
        "height": height,
        "codec": codec,
        "bytes": size,
        "sha256": sha256_file(poster_path),
        "mean_luma": luma["mean_luma"],
        "luma_std": luma["luma_std"],
        "entropy_bits": luma["entropy_bits"],
        "non_blank": True,
    }


def render_poster_webp(
    *,
    entry: dict[str, Any],
    repo_name: str,
    title: str,
    tagline: str,
    is_world_brag: bool,
    poster_path: Path,
) -> dict[str, Any]:
    """Render a crisp 640x360 WebP poster via ffmpeg and enforce <= 120 KB + non-blank checks."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg not found on PATH.")

    poster_path.parent.mkdir(parents=True, exist_ok=True)
    group = str(entry.get("group") or "B")
    palette_key = "MILESTONE" if is_world_brag else (group if group in GROUP_PALETTES else "B")
    bg_color = GROUP_PALETTES[palette_key]["bg"]

    work_dir = Path(tempfile.mkdtemp(prefix="sdt_poster_work_"))
    try:
        filter_graph = _build_poster_filtergraph(
            entry=entry,
            repo_name=repo_name,
            title=title,
            tagline=tagline,
            is_world_brag=is_world_brag,
            work_dir=work_dir,
        )

        last_err = ""
        for quality in (88, 80, 72, 62, 50, 38):
            cmd = [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"color=c={bg_color}:s={RENDER_SUPERSAMPLE_W}x{RENDER_SUPERSAMPLE_H}:d=0.1",
                "-frames:v",
                "1",
                "-vf",
                filter_graph,
                "-c:v",
                "libwebp",
                "-quality",
                str(quality),
                "-compression_level",
                "6",
                str(poster_path.resolve()),
            ]
            proc = subprocess.run(
                cmd,
                cwd=str(work_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0 or not poster_path.is_file():
                last_err = proc.stderr.strip()[:260]
                raise RenderError(f"ffmpeg poster render failed for {repo_name}: {last_err}")
            if 0 < poster_path.stat().st_size <= MAX_POSTER_BYTES:
                return verify_poster_webp(poster_path)

        raise RenderError(
            f"Poster for {repo_name} exceeded {MAX_POSTER_BYTES} byte cap even at min quality."
        )
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def generate_all_trailers(
    *,
    out_dir: Path | str = DEFAULT_OUT_DIR,
    repos_json: Path | None = None,
    release_tag: str = DEFAULT_RELEASE_TAG,
) -> dict[str, Any]:
    """Generate all 13 trailer posters, trailers.json, and licences.json with Gates 1-3."""
    target_dir = Path(out_dir)
    posters_dir = target_dir / "posters"
    posters_dir.mkdir(parents=True, exist_ok=True)

    selected, catalog_owner = select_first_13_entries(repos_json=repos_json)

    trailer_records: list[dict[str, Any]] = []
    licence_records: list[dict[str, Any]] = []
    rendered_poster_paths: list[Path] = []

    for item in selected:
        entry = item["entry"]
        repo_name = item["repo"]
        slug = item["slug"]
        is_world_brag = item["trailer_kind"] == "world_milestone"

        title, tagline = derive_title_and_tagline(entry, is_world_brag=is_world_brag)
        mp4_url = release_mp4_url(repo_name, tag=release_tag)

        # Gates 1-3 mandatory before writing public poster
        verify_entry_gates(
            item,
            catalog_owner=catalog_owner,
            title=title,
            tagline=tagline,
            mp4_url=mp4_url,
        )

        poster_rel = f"trailers/posters/{slug}.webp"
        poster_abs = posters_dir / f"{slug}.webp"
        poster_metrics = render_poster_webp(
            entry=entry,
            repo_name=repo_name,
            title=title,
            tagline=tagline,
            is_world_brag=is_world_brag,
            poster_path=poster_abs,
        )
        rendered_poster_paths.append(poster_abs)

        trailer_records.append(
            {
                "id": item["id"],
                "slug": slug,
                "repo": repo_name,
                "kind": item["trailer_kind"],
                "milestone": item["milestone"],
                "title": title,
                "tagline": tagline,
                "poster": poster_rel,
                "release_mp4_url": mp4_url,
                "duration_s": DEFAULT_DURATION_S,
                "format": "landscape",
                "poster_width": poster_metrics["width"],
                "poster_height": poster_metrics["height"],
                "poster_bytes": poster_metrics["bytes"],
                "poster_sha256": poster_metrics["sha256"],
                "poster_luma_std": poster_metrics["luma_std"],
                "poster_entropy_bits": poster_metrics["entropy_bits"],
                "gates_passed": {
                    "authorship_gate": True,
                    "privacy_gate": True,
                    "fact_gate": True,
                    "poster_non_blank": True,
                },
                "approval_status": "pending_owner_release",
                "language": entry.get("language"),
                "group": entry.get("group"),
                "repo_url": entry.get("url"),
            }
        )

        licence_records.append(
            {
                "id": item["id"],
                "path": poster_rel,
                "repo": repo_name,
                "title": f"{title} - Trailer Poster (640x360 WebP)",
                "author": "G. Sudeep Aryan (Owner-authored)",
                "licence": "CC0-1.0 OR MIT",
                "source_url": "tools/brag-studio/generate_trailers.py",
                "licence_evidence": (
                    "Owner-authored procedural 640x360 WebP trailer poster rendered deterministically "
                    "via tools/brag-studio/generate_trailers.py and ffmpeg from verified public original "
                    "repository metadata in packages/world-data/repos/repos.json (SDT-GEN-005, R19, R25); "
                    "dual-licensed under CC0-1.0 and MIT."
                ),
                "modifications": "None (generated directly from repository source).",
                "bytes": poster_metrics["bytes"],
                "sha256": poster_metrics["sha256"],
            }
        )

    trailers_doc = {
        "schema": "sdt.trailer-catalog/1",
        "owner": catalog_owner,
        "release_tag": release_tag,
        "count": len(trailer_records),
        "trailers": trailer_records,
    }

    trailers_json_path = target_dir / "trailers.json"
    licences_json_path = target_dir / "licences.json"
    trailers_json_path.write_text(
        json.dumps(trailers_doc, indent=2) + "\n", encoding="utf-8"
    )
    licences_json_path.write_text(
        json.dumps(licence_records, indent=2) + "\n", encoding="utf-8"
    )

    # Final Gate 2 privacy scan over all written public outputs
    final_privacy = privacy_gate(
        [trailers_json_path, licences_json_path, *rendered_poster_paths]
    )
    if not final_privacy.passed:
        raise TrailerCatalogError(
            f"Final privacy_gate failed on public trailers output: {'; '.join(final_privacy.reasons)}"
        )

    total_bytes = sum(rec["poster_bytes"] for rec in trailer_records)
    max_bytes = max(rec["poster_bytes"] for rec in trailer_records)
    min_bytes = min(rec["poster_bytes"] for rec in trailer_records)

    return {
        "ok": True,
        "count": len(trailer_records),
        "flagship_count": sum(1 for r in trailer_records if r["kind"] == "flagship"),
        "milestone_count": sum(1 for r in trailer_records if r["kind"] == "world_milestone"),
        "release_tag": release_tag,
        "total_poster_bytes": total_bytes,
        "min_poster_bytes": min_bytes,
        "max_poster_bytes": max_bytes,
        "privacy_scan_passed": final_privacy.passed,
        "trailers": [
            {
                "id": r["id"],
                "repo": r["repo"],
                "poster": r["poster"],
                "poster_bytes": r["poster_bytes"],
                "poster_sha256": r["poster_sha256"][:16] + "...",
                "approval_status": r["approval_status"],
            }
            for r in trailer_records
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="generate_trailers",
        description="Generate the first 13 Brag Studio trailer posters, trailers.json, and licences.json.",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT_DIR),
        help="Output directory (default: apps/world/public/trailers).",
    )
    parser.add_argument(
        "--repos-json",
        default=None,
        help="Optional override path to packages/world-data/repos/repos.json.",
    )
    parser.add_argument(
        "--tag",
        default=DEFAULT_RELEASE_TAG,
        help="GitHub Release tag matching trailers-YYYY.MM (default: trailers-2026.12).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass

    args = build_parser().parse_args(argv)
    repos_json = Path(args.repos_json) if args.repos_json else None
    summary = generate_all_trailers(
        out_dir=Path(args.out),
        repos_json=repos_json,
        release_tag=args.tag,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
