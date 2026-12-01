#!/usr/bin/env python3
"""Offline-deterministic Brag Studio trailer & WebP poster renderer (SDT-GEN-004, R25).

Reads a verified public original repo entry from `packages/world-data/repos/repos.json`,
generates a grounded 20-second kinetic-typography + architecture-card storyboard, renders
an H.264 + AAC MP4 (`1080p` standard or `720p` with `--fast`), extracts a `<= 120 KB`
WebP poster, and runs all 4 Brag Studio gates.
"""
from __future__ import annotations

import json
import os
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
    authorship_gate,
    find_repo_entry,
    run_all_gates,
)

DEFAULT_DURATION_S = 20.0

FORMAT_PRESETS: dict[str, dict[str, tuple[int, int, int]]] = {
    # format -> {"standard": (w, h, fps), "fast": (w, h, fps), "poster": (pw, ph, 0)}
    "landscape": {
        "standard": (1920, 1080, 30),
        "fast": (1280, 720, 24),
        "poster": (640, 360, 0),
    },
    "vertical": {
        "standard": (1080, 1920, 30),
        "fast": (720, 1280, 24),
        "poster": (360, 640, 0),
    },
    "square": {
        "standard": (1080, 1080, 30),
        "fast": (720, 720, 24),
        "poster": (480, 480, 0),
    },
}


class AuthorshipRefusedError(RuntimeError):
    """Raised when Gate 1 refuses a repo before rendering begins."""


class RenderError(RuntimeError):
    """Raised when ffmpeg rendering or poster extraction fails."""


def _find_font_file(mono: bool = False) -> Path | None:
    """Locate a clean sans-serif or monospace TTF font across Windows/Linux/macOS."""
    candidates: list[Path] = []
    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    if windir:
        fdir = Path(windir) / "Fonts"
        if mono:
            candidates.extend([fdir / "consolab.ttf", fdir / "consola.ttf", fdir / "arialbd.ttf"])
        else:
            candidates.extend([fdir / "segoeuib.ttf", fdir / "arialbd.ttf", fdir / "segoeui.ttf", fdir / "arial.ttf"])
    # Linux / macOS fallbacks
    if mono:
        candidates.extend(
            [
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
                Path("/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"),
                Path("/System/Library/Fonts/Menlo.ttc"),
            ]
        )
    else:
        candidates.extend(
            [
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
                Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            ]
        )
    for path in candidates:
        if path.is_file():
            return path
    return None


def _escape_ffmpeg_path(path: Path) -> str:
    """Escape a filesystem path for ffmpeg filtergraph options (handles Windows drive colons)."""
    posix = path.resolve().as_posix()
    return posix.replace("\\", "/").replace(":", "\\\\:")


def _clean_text(text: str, max_len: int = 120) -> str:
    """Normalize whitespace and non-ASCII punctuation into crisp single-line display text."""
    s = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    s = s.replace("\u00b7", " - ").replace("\u2014", " - ").replace("\u2013", "-")
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2026", "...")
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 3].rsplit(" ", 1)[0].rstrip(".,;:- ") + "..."
    return s


def _extract_grounded_hook(entry: dict[str, Any]) -> str:
    """Derive a concise, strictly grounded 1-line hook from repos.json fields only."""
    desc = entry.get("description")
    if isinstance(desc, str) and desc.strip():
        return _clean_text(desc.strip(), max_len=96)

    excerpt = entry.get("readme_excerpt")
    if isinstance(excerpt, str) and excerpt.strip():
        parts = [p.strip() for p in excerpt.split("\u00b7") if p.strip()]
        for part in parts:
            # Skip bare repo-name echo if a richer next segment exists
            if part.lower() == str(entry.get("name", "")).lower() and len(parts) > 1:
                continue
            sentence = re.split(r"(?<=[.!?])\s+", part)[0]
            if len(sentence) >= 12:
                return _clean_text(sentence, max_len=96)
        return _clean_text(parts[0], max_len=96)

    lang = entry.get("language") or "Software"
    return _clean_text(f"Public original {lang} project by {DEFAULT_OWNER}", max_len=96)


def _language_breakdown(entry: dict[str, Any], limit: int = 5) -> list[dict[str, Any]]:
    lang_map = entry.get("languages") if isinstance(entry.get("languages"), dict) else {}
    pairs = sorted(
        [(str(k), int(v)) for k, v in lang_map.items() if int(v) >= 0],
        key=lambda item: (-item[1], item[0]),
    )
    total = sum(v for _, v in pairs)
    result: list[dict[str, Any]] = []
    for name, byte_count in pairs[:limit]:
        pct = round((byte_count / total) * 100.0, 1) if total > 0 else 0.0
        result.append({"name": name, "bytes": byte_count, "pct": pct})
    return result


def build_storyboard(
    entry: dict[str, Any],
    *,
    duration_s: float = DEFAULT_DURATION_S,
    fmt: str = "landscape",
    fast: bool = False,
) -> dict[str, Any]:
    """Build an offline-deterministic 4-scene storyboard strictly grounded in repos.json."""
    if fmt not in FORMAT_PRESETS:
        raise ValueError(f"Unsupported format '{fmt}'. Expected one of {sorted(FORMAT_PRESETS)}.")

    preset_key = "fast" if fast else "standard"
    width, height, fps = FORMAT_PRESETS[fmt][preset_key]

    repo_name = str(entry["name"])
    primary_lang = entry.get("language") or "Multi-language"
    lang_map = entry.get("languages") if isinstance(entry.get("languages"), dict) else {}
    lang_rows = _language_breakdown(entry, limit=5)
    tree = entry.get("tree") if isinstance(entry.get("tree"), dict) else {}
    dirs = [str(d) for d in (tree.get("dirs") or [])][:6]
    key_files = [str(f) for f in (tree.get("key_files") or [])][:6]
    stars = int(entry.get("stars", 0))
    forks = int(entry.get("forks", 0))
    url = str(entry.get("url") or "")
    homepage = entry.get("homepage")
    group = str(entry.get("group") or "A")
    lab = str(entry.get("lab") or "lite")
    ring = int(entry.get("ring", 0))
    flagship = bool(entry.get("flagship", False))

    hook = _extract_grounded_hook(entry)
    display_url = url.replace("https://", "")

    # Scene durations summing strictly to duration_s (20.0s default)
    s1_end = round(duration_s * 0.225, 3)  # 4.5s
    s2_end = round(duration_s * 0.500, 3)  # 10.0s
    s3_end = round(duration_s * 0.775, 3)  # 15.5s
    s4_end = round(duration_s, 3)          # 20.0s

    arch_lines: list[str] = []
    if dirs:
        arch_lines.append("DIRS: " + "  /  ".join(dirs[:4]))
    else:
        arch_lines.append("DIRS: root layout")
    if key_files:
        arch_lines.append("KEY FILES: " + "  |  ".join(key_files[:4]))
    else:
        arch_lines.append("KEY FILES: source modules")

    lang_lines = [
        f"{row['name']}: {row['pct']:.1f}% ({row['bytes']:,} bytes)"
        for row in lang_rows
    ] or [f"Primary Language: {primary_lang}"]

    metrics_line = (
        f"Stars: {stars}   |   Forks: {forks}   |   "
        f"Languages: {len(lang_map)}   |   Group {group} / Ring {ring}"
    )

    scenes = [
        {
            "id": "scene_01_hook",
            "start_s": 0.0,
            "end_s": s1_end,
            "accent": "0x00e5ff",
            "badge": f"PUBLIC ORIGINAL  -  {DEFAULT_OWNER}",
            "title": repo_name,
            "subtitle": hook,
            "footer": f"Primary Language: {primary_lang}" + ("  |  Flagship Lab" if flagship else f"  |  {lab.title()} Lab"),
            "lines": [repo_name, hook],
        },
        {
            "id": "scene_02_architecture",
            "start_s": s1_end,
            "end_s": s2_end,
            "accent": "0x6366f1",
            "badge": "CODEBASE ARCHITECTURE",
            "title": f"{repo_name} Structure",
            "subtitle": f"{len(tree.get('dirs') or [])} directories  |  {len(tree.get('key_files') or [])} key files",
            "dirs": dirs,
            "key_files": key_files,
            "lines": arch_lines,
        },
        {
            "id": "scene_03_stack",
            "start_s": s2_end,
            "end_s": s3_end,
            "accent": "0x10b981",
            "badge": "VERIFIED TELEMETRY & STACK",
            "title": f"{repo_name} Stack",
            "subtitle": metrics_line,
            "languages": lang_rows,
            "lines": lang_lines,
        },
        {
            "id": "scene_04_outro",
            "start_s": s3_end,
            "end_s": s4_end,
            "accent": "0xf59e0b",
            "badge": "OPEN SOURCE  -  INSPECT THE CODE",
            "title": repo_name,
            "subtitle": display_url,
            "footer": (
                f"Live: {str(homepage).replace('https://', '')}"
                if homepage
                else f"Built by {DEFAULT_OWNER}  -  Sudeep Digital World"
            ),
            "lines": [display_url, f"Stars: {stars} | Forks: {forks}"],
        },
    ]

    claims: dict[str, Any] = {
        "repo": repo_name,
        "owner": DEFAULT_OWNER,
        "visibility": entry.get("visibility"),
        "kind": entry.get("kind"),
        "language": entry.get("language"),
        "languages": dict(lang_map),
        "stars": stars,
        "forks": forks,
        "dirs": list(tree.get("dirs") or []),
        "key_files": list(tree.get("key_files") or []),
        "url": url,
        "homepage": homepage,
        "group": group,
        "lab": lab,
        "ring": ring,
        "flagship": flagship,
    }

    return {
        "schema": "sdt.brag-storyboard/1",
        "repo": repo_name,
        "title": _clean_text(f"{repo_name} - {hook}", max_len=118),
        "format": fmt,
        "fast": fast,
        "width": width,
        "height": height,
        "fps": fps,
        "duration_s": duration_s,
        "poster_time_s": 2.2,
        "claims": claims,
        "scenes": scenes,
    }


def build_text_deliverables(
    entry: dict[str, Any],
    storyboard: dict[str, Any],
) -> dict[str, Any]:
    """Generate grounded brag-plan.md, narration.txt, captions.srt, share-copy.txt, and credits.json."""
    repo_name = str(entry["name"])
    url = str(entry.get("url") or "")
    homepage = entry.get("homepage")
    stars = int(entry.get("stars", 0))
    forks = int(entry.get("forks", 0))
    primary_lang = entry.get("language") or "Multi-language"
    lang_map = entry.get("languages") if isinstance(entry.get("languages"), dict) else {}
    tree = entry.get("tree") if isinstance(entry.get("tree"), dict) else {}
    dirs = [str(d) for d in (tree.get("dirs") or [])]
    key_files = [str(f) for f in (tree.get("key_files") or [])]
    scenes = storyboard["scenes"]
    hook = scenes[0]["subtitle"]

    top_langs = [row["name"] for row in _language_breakdown(entry, limit=3)]
    langs_phrase = ", ".join(top_langs) if top_langs else primary_lang

    narration_lines = [
        f"Meet {repo_name} by {DEFAULT_OWNER}: {hook}.",
        (
            f"Organized across {len(dirs)} directories and {len(key_files)} key files"
            + (f", including {', '.join(dirs[:3])}" if dirs else "")
            + "."
        ),
        (
            f"Built with {langs_phrase} across {len(lang_map)} languages, "
            f"with {stars} stars and {forks} forks on GitHub."
        ),
        f"Explore the public source code at {url}.",
    ]
    narration = "\n".join(narration_lines) + "\n"

    def _srt_ts(sec: float) -> str:
        ms = int(round(sec * 1000))
        h = ms // 3_600_000
        ms %= 3_600_000
        m = ms // 60_000
        ms %= 60_000
        s = ms // 1000
        ms %= 1000
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    srt_blocks: list[str] = []
    for idx, (scene, line) in enumerate(zip(scenes, narration_lines), start=1):
        srt_blocks.append(
            f"{idx}\n{_srt_ts(scene['start_s'])} --> {_srt_ts(scene['end_s'])}\n{line}\n"
        )
    captions_srt = "\n".join(srt_blocks)

    share_parts = [
        f"{repo_name}: {hook}.",
        f"Public original project in {langs_phrase} ({len(dirs)} directories, {len(key_files)} key files).",
        f"Code: {url}" + (f" | Live: {homepage}" if homepage else ""),
    ]
    share_copy = " ".join(share_parts) + "\n"

    plan_lines = [
        f"# Brag Plan — {repo_name}",
        "",
        f"- **Repo:** `{DEFAULT_OWNER}/{repo_name}` ({url})",
        f"- **Format:** `{storyboard['format']}` ({storyboard['width']}x{storyboard['height']} @ {storyboard['fps']} fps, {storyboard['duration_s']}s)",
        f"- **Primary Language:** `{primary_lang}` ({len(lang_map)} languages tracked)",
        f"- **Hook:** {hook}",
        "",
        "## Scenes",
        "",
    ]
    for sc in scenes:
        plan_lines.append(
            f"- **{sc['id']}** ({sc['start_s']}s–{sc['end_s']}s): {sc['title']} — {sc['subtitle']}"
        )
    plan_lines.append("")
    brag_plan_md = "\n".join(plan_lines)

    credits = [
        {
            "what": "Kinetic visuals and architecture cards",
            "author": f"{DEFAULT_OWNER} (Brag Studio renderer)",
            "licence": "own-work",
            "url": url or None,
        },
        {
            "what": "Synthesised ambient soundtrack",
            "author": f"{DEFAULT_OWNER} (Brag Studio ffmpeg synth)",
            "licence": "own-work",
            "url": None,
        },
    ]

    return {
        "brag_plan_md": brag_plan_md,
        "narration_txt": narration,
        "captions_srt": captions_srt,
        "share_copy_txt": share_copy,
        "credits": credits,
    }


def _build_filter_graph(
    storyboard: dict[str, Any],
    work_dir: Path,
) -> str:
    """Write text snippets into work_dir and return the ffmpeg -vf filtergraph string."""
    w = int(storyboard["width"])
    h = int(storyboard["height"])
    dur = float(storyboard["duration_s"])
    scale_x = w / 1920.0
    scale_y = h / 1080.0
    font_scale = min(scale_x, scale_y)

    sans_font = _find_font_file(mono=False)
    mono_font = _find_font_file(mono=True)
    sans_opt = f"expansion=none:fontfile={_escape_ffmpeg_path(sans_font)}:" if sans_font else "expansion=none:"
    mono_opt = f"expansion=none:fontfile={_escape_ffmpeg_path(mono_font)}:" if mono_font else sans_opt

    txt_counter = 0

    def _txt(content: str) -> str:
        nonlocal txt_counter
        name = f"t_{txt_counter:03d}.txt"
        txt_counter += 1
        (work_dir / name).write_text(content, encoding="utf-8")
        return name

    def _sx(val: float) -> int:
        return max(1, int(round(val * scale_x)))

    def _sy(val: float) -> int:
        return max(1, int(round(val * scale_y)))

    def _fs(val: float) -> int:
        return max(14, int(round(val * font_scale)))

    filters: list[str] = []

    # Subtle ambient background structure visible across entire 20s timeline
    filters.append(f"drawbox=x=0:y=0:w={w}:h={_sy(10)}:color=0x00e5ff@0.90:t=fill")
    filters.append(f"drawbox=x={_sx(72)}:y={_sy(72)}:w={w - _sx(144)}:h={h - _sy(156)}:color=0x111a2e@0.92:t=fill")
    filters.append(f"drawbox=x={_sx(72)}:y={_sy(72)}:w={w - _sx(144)}:h={h - _sy(156)}:color=0x233554@0.85:t=3")
    # Decorative vertical grid accent stripe on left edge of card
    filters.append(f"drawbox=x={_sx(72)}:y={_sy(72)}:w={_sx(14)}:h={h - _sy(156)}:color=0x00e5ff@0.80:t=fill")

    # Stepped progress bar at bottom (8 segments across 20s)
    bar_x = _sx(72)
    bar_y = h - _sy(56)
    bar_w = w - _sx(144)
    bar_h = _sy(12)
    filters.append(f"drawbox=x={bar_x}:y={bar_y}:w={bar_w}:h={bar_h}:color=0x1e293b@0.95:t=fill")
    segments = 8
    seg_w = max(4, bar_w // segments)
    for seg in range(segments):
        t_on = round((seg / segments) * dur, 3)
        filters.append(
            f"drawbox=x={bar_x + seg * seg_w}:y={bar_y}:w={seg_w - 2}:h={bar_h}"
            f":color=0x00e5ff@0.90:t=fill:enable='gte(t,{t_on})'"
        )

    scenes = storyboard["scenes"]

    # --- Scene 1: Hook & Hero Title ---
    s1 = scenes[0]
    en1 = f"between(t,{s1['start_s']},{s1['end_s'] - 0.04:.3f})"
    filters.append(
        f"drawbox=x={_sx(130)}:y={_sy(140)}:w={_sx(560)}:h={_sy(54)}:color=0x00e5ff@0.20:t=fill:enable='{en1}'"
    )
    filters.append(
        f"drawbox=x={_sx(130)}:y={_sy(140)}:w={_sx(560)}:h={_sy(54)}:color=0x00e5ff@0.90:t=2:enable='{en1}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s1['badge'])}:fontcolor=0x7dd3fc:fontsize={_fs(26)}"
        f":x={_sx(154)}:y={_sy(154)}:enable='{en1}'"
    )
    filters.append(
        f"drawtext={sans_opt}textfile={_txt(s1['title'])}:fontcolor=0xffffff:fontsize={_fs(96)}"
        f":x={_sx(130)}:y={_sy(290)}:enable='{en1}'"
    )
    filters.append(
        f"drawbox=x={_sx(130)}:y={_sy(425)}:w={_sx(360)}:h={_sy(8)}:color=0x00e5ff@0.95:t=fill:enable='{en1}'"
    )
    filters.append(
        f"drawtext={sans_opt}textfile={_txt(_clean_text(s1['subtitle'], 72))}:fontcolor=0xe2e8f0:fontsize={_fs(40)}"
        f":x={_sx(130)}:y={_sy(485)}:enable='{en1}'"
    )
    filters.append(
        f"drawbox=x={_sx(130)}:y={_sy(640)}:w={w - _sx(260)}:h={_sy(92)}:color=0x0f172a@0.95:t=fill:enable='{en1}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s1['footer'])}:fontcolor=0x38bdf8:fontsize={_fs(30)}"
        f":x={_sx(160)}:y={_sy(670)}:enable='{en1}'"
    )

    # --- Scene 2: Architecture Card (Dirs + Key Files) ---
    s2 = scenes[1]
    en2 = f"between(t,{s2['start_s']},{s2['end_s'] - 0.04:.3f})"
    filters.append(
        f"drawbox=x={_sx(72)}:y={_sy(72)}:w={_sx(14)}:h={h - _sy(156)}:color=0x6366f1@0.95:t=fill:enable='{en2}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s2['badge'])}:fontcolor=0xa5b4fc:fontsize={_fs(28)}"
        f":x={_sx(130)}:y={_sy(132)}:enable='{en2}'"
    )
    filters.append(
        f"drawtext={sans_opt}textfile={_txt(s2['title'])}:fontcolor=0xffffff:fontsize={_fs(64)}"
        f":x={_sx(130)}:y={_sy(185)}:enable='{en2}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s2['subtitle'])}:fontcolor=0x94a3b8:fontsize={_fs(28)}"
        f":x={_sx(130)}:y={_sy(268)}:enable='{en2}'"
    )
    # Left panel: Directories
    panel_w = _sx(780)
    panel_h = _sy(560)
    filters.append(
        f"drawbox=x={_sx(130)}:y={_sy(330)}:w={panel_w}:h={panel_h}:color=0x0f172a@0.95:t=fill:enable='{en2}'"
    )
    filters.append(
        f"drawbox=x={_sx(130)}:y={_sy(330)}:w={panel_w}:h={_sy(54)}:color=0x312e81@0.90:t=fill:enable='{en2}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt('DIRECTORIES')}:fontcolor=0xe0e7ff:fontsize={_fs(28)}"
        f":x={_sx(156)}:y={_sy(344)}:enable='{en2}'"
    )
    dirs_list = s2.get("dirs") or ["(root)"]
    for i, dname in enumerate(dirs_list[:6]):
        t_item = round(s2["start_s"] + 0.15 * i, 3)
        en_i = f"between(t,{t_item},{s2['end_s'] - 0.04:.3f})"
        filters.append(
            f"drawtext={mono_opt}textfile={_txt(f'/{dname}')}:fontcolor=0xc7d2fe:fontsize={_fs(32)}"
            f":x={_sx(165)}:y={_sy(415 + i * 72)}:enable='{en_i}'"
        )

    # Right panel: Key files
    right_x = _sx(970)
    filters.append(
        f"drawbox=x={right_x}:y={_sy(330)}:w={panel_w}:h={panel_h}:color=0x0f172a@0.95:t=fill:enable='{en2}'"
    )
    filters.append(
        f"drawbox=x={right_x}:y={_sy(330)}:w={panel_w}:h={_sy(54)}:color=0x1e3a8a@0.90:t=fill:enable='{en2}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt('KEY FILES')}:fontcolor=0xdbeafe:fontsize={_fs(28)}"
        f":x={right_x + _sx(26)}:y={_sy(344)}:enable='{en2}'"
    )
    files_list = s2.get("key_files") or ["README.md"]
    for i, fname in enumerate(files_list[:6]):
        t_item = round(s2["start_s"] + 0.15 * i, 3)
        en_i = f"between(t,{t_item},{s2['end_s'] - 0.04:.3f})"
        filters.append(
            f"drawtext={mono_opt}textfile={_txt(fname)}:fontcolor=0xbae6fd:fontsize={_fs(30)}"
            f":x={right_x + _sx(34)}:y={_sy(415 + i * 72)}:enable='{en_i}'"
        )

    # --- Scene 3: Language Stack & Verified Telemetry ---
    s3 = scenes[2]
    en3 = f"between(t,{s3['start_s']},{s3['end_s'] - 0.04:.3f})"
    filters.append(
        f"drawbox=x={_sx(72)}:y={_sy(72)}:w={_sx(14)}:h={h - _sy(156)}:color=0x10b981@0.95:t=fill:enable='{en3}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s3['badge'])}:fontcolor=0x6ee7b7:fontsize={_fs(28)}"
        f":x={_sx(130)}:y={_sy(132)}:enable='{en3}'"
    )
    filters.append(
        f"drawtext={sans_opt}textfile={_txt(s3['title'])}:fontcolor=0xffffff:fontsize={_fs(64)}"
        f":x={_sx(130)}:y={_sy(185)}:enable='{en3}'"
    )
    filters.append(
        f"drawbox=x={_sx(130)}:y={_sy(275)}:w={w - _sx(260)}:h={_sy(76)}:color=0x064e3b@0.55:t=fill:enable='{en3}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s3['subtitle'])}:fontcolor=0xd1fae5:fontsize={_fs(30)}"
        f":x={_sx(156)}:y={_sy(298)}:enable='{en3}'"
    )
    bar_colors = ["0x10b981", "0x06b6d4", "0x6366f1", "0xf59e0b", "0xec4899"]
    lang_rows = s3.get("languages") or [{"name": "Source", "bytes": 0, "pct": 100.0}]
    max_bar_w = w - _sx(560)
    for i, row in enumerate(lang_rows[:5]):
        y_row = _sy(400 + i * 96)
        pct = max(2.0, float(row.get("pct", 0.0)))
        fill_w = max(_sx(24), int(round(max_bar_w * (pct / 100.0))))
        col = bar_colors[i % len(bar_colors)]
        filters.append(
            f"drawbox=x={_sx(420)}:y={y_row + _sy(8)}:w={max_bar_w}:h={_sy(42)}:color=0x1e293b@0.95:t=fill:enable='{en3}'"
        )
        filters.append(
            f"drawbox=x={_sx(420)}:y={y_row + _sy(8)}:w={fill_w}:h={_sy(42)}:color={col}@0.92:t=fill:enable='{en3}'"
        )
        filters.append(
            f"drawtext={sans_opt}textfile={_txt(row['name'])}:fontcolor=0xf8fafc:fontsize={_fs(32)}"
            f":x={_sx(130)}:y={y_row + _sy(12)}:enable='{en3}'"
        )
        pct_label = f"{row['pct']:.1f}% ({row['bytes']:,} B)"
        filters.append(
            f"drawtext={mono_opt}textfile={_txt(pct_label)}:fontcolor=0xffffff:fontsize={_fs(24)}"
            f":x={_sx(438)}:y={y_row + _sy(18)}:enable='{en3}'"
        )

    # --- Scene 4: Launch Outro & GitHub CTA ---
    s4 = scenes[3]
    en4 = f"between(t,{s4['start_s']},{s4['end_s']:.3f})"
    filters.append(
        f"drawbox=x={_sx(72)}:y={_sy(72)}:w={_sx(14)}:h={h - _sy(156)}:color=0xf59e0b@0.95:t=fill:enable='{en4}'"
    )
    filters.append(
        f"drawbox=x={_sx(180)}:y={_sy(220)}:w={w - _sx(360)}:h={h - _sy(440)}:color=0x0f172a@0.96:t=fill:enable='{en4}'"
    )
    filters.append(
        f"drawbox=x={_sx(180)}:y={_sy(220)}:w={w - _sx(360)}:h={h - _sy(440)}:color=0xf59e0b@0.85:t=3:enable='{en4}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s4['badge'])}:fontcolor=0xfcd34d:fontsize={_fs(28)}"
        f":x=(w-text_w)/2:y={_sy(285)}:enable='{en4}'"
    )
    filters.append(
        f"drawtext={sans_opt}textfile={_txt(s4['title'])}:fontcolor=0xffffff:fontsize={_fs(92)}"
        f":x=(w-text_w)/2:y={_sy(385)}:enable='{en4}'"
    )
    filters.append(
        f"drawtext={mono_opt}textfile={_txt(s4['subtitle'])}:fontcolor=0x38bdf8:fontsize={_fs(36)}"
        f":x=(w-text_w)/2:y={_sy(540)}:enable='{en4}'"
    )
    filters.append(
        f"drawtext={sans_opt}textfile={_txt(s4['footer'])}:fontcolor=0x94a3b8:fontsize={_fs(30)}"
        f":x=(w-text_w)/2:y={_sy(650)}:enable='{en4}'"
    )

    return ",".join(filters)


def _extract_webp_poster(
    video_path: Path,
    poster_path: Path,
    *,
    poster_time_s: float,
    poster_w: int,
    poster_h: int,
) -> int:
    """Extract a 640x360 (or format-matched) WebP poster strictly <= 120 KB."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg not found on PATH.")

    for quality in (82, 72, 60, 48, 35, 25):
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                f"{poster_time_s:.3f}",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                f"scale={poster_w}:{poster_h}",
                "-c:v",
                "libwebp",
                "-quality",
                str(quality),
                str(poster_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            raise RenderError(f"WebP poster extraction failed: {proc.stderr.strip()[:240]}")
        size = poster_path.stat().st_size
        if 0 < size <= MAX_POSTER_BYTES:
            return size

    raise RenderError(
        f"Poster exceeded {MAX_POSTER_BYTES} byte cap even at minimum quality ({poster_path.stat().st_size} bytes)."
    )


def render_trailer(
    repo_name: str,
    out_dir: Path | str,
    *,
    fast: bool = False,
    fmt: str = "landscape",
    duration_s: float = DEFAULT_DURATION_S,
    repos_json: Path | None = None,
    expected_owner: str | None = None,
    run_gates: bool = True,
) -> dict[str, Any]:
    """Render a 20s MP4 trailer + <=120 KB WebP poster for a verified public original repo."""
    entry, catalog_owner = find_repo_entry(repo_name, repos_json=repos_json)

    # Gate 1 runs BEFORE any disk output or ffmpeg work (R25)
    g1 = authorship_gate(entry, expected_owner=expected_owner, catalog_owner=catalog_owner)
    if not g1.passed or entry is None:
        raise AuthorshipRefusedError("; ".join(g1.reasons))

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg not found on PATH.")

    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    storyboard = build_storyboard(entry, duration_s=duration_s, fmt=fmt, fast=fast)
    deliverables = build_text_deliverables(entry, storyboard)

    # Write grounded text/JSON deliverables
    (target_dir / "storyboard.json").write_text(
        json.dumps(storyboard, indent=2) + "\n", encoding="utf-8"
    )
    (target_dir / "brag-plan.md").write_text(deliverables["brag_plan_md"], encoding="utf-8")
    (target_dir / "narration.txt").write_text(deliverables["narration_txt"], encoding="utf-8")
    (target_dir / "captions.srt").write_text(deliverables["captions_srt"], encoding="utf-8")
    (target_dir / "share-copy.txt").write_text(deliverables["share_copy_txt"], encoding="utf-8")
    (target_dir / "credits.json").write_text(
        json.dumps(deliverables["credits"], indent=2) + "\n", encoding="utf-8"
    )

    video_path = target_dir / "brag.mp4"
    poster_path = target_dir / "poster.webp"

    w = int(storyboard["width"])
    h = int(storyboard["height"])
    fps = int(storyboard["fps"])
    preset = "ultrafast" if fast else "medium"
    crf = "26" if fast else "21"

    work_dir = Path(tempfile.mkdtemp(prefix="sdt_brag_work_"))
    try:
        filter_graph = _build_filter_graph(storyboard, work_dir)
        audio_expr = (
            "0.055*sin(2*PI*110*t)+0.035*sin(2*PI*165*t)"
            "+0.025*sin(2*PI*220*t)*(0.7+0.3*sin(2*PI*0.5*t))"
        )
        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x090d18:s={w}x{h}:r={fps}:d={duration_s:.3f}",
            "-f",
            "lavfi",
            "-i",
            f"aevalsrc={audio_expr}|{audio_expr}:s=48000:c=stereo:d={duration_s:.3f}",
            "-vf",
            filter_graph,
            "-af",
            f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.0, duration_s - 1.2):.3f}:d=1.2",
            "-c:v",
            "libx264",
            "-preset",
            preset,
            "-crf",
            crf,
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-shortest",
            str(video_path.resolve()),
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0 or not video_path.is_file():
            raise RenderError(f"ffmpeg render failed: {proc.stderr.strip()[:300]}")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    poster_w, poster_h, _ = FORMAT_PRESETS[fmt]["poster"]
    poster_bytes = _extract_webp_poster(
        video_path,
        poster_path,
        poster_time_s=float(storyboard["poster_time_s"]),
        poster_w=poster_w,
        poster_h=poster_h,
    )

    metadata = {
        "schema": "sdt.brag-metadata/1",
        "repo": entry["name"],
        "title": storyboard["title"],
        "format": fmt,
        "fast": fast,
        "width": w,
        "height": h,
        "fps": fps,
        "duration_s": duration_s,
        "video_file": video_path.name,
        "video_bytes": video_path.stat().st_size,
        "poster_file": poster_path.name,
        "poster_bytes": poster_bytes,
        "poster_dimensions": f"{poster_w}x{poster_h}",
        "claims": storyboard["claims"],
    }
    (target_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    result: dict[str, Any] = {
        "ok": True,
        "repo": entry["name"],
        "video_file": video_path.name,
        "video_bytes": video_path.stat().st_size,
        "poster_file": poster_path.name,
        "poster_bytes": poster_bytes,
        "duration_s": duration_s,
        "width": w,
        "height": h,
        "fps": fps,
        "fast": fast,
        "status": "rendered",
    }

    if run_gates:
        gate_report = run_all_gates(
            entry["name"],
            target_dir,
            repos_json=repos_json,
            expected_owner=expected_owner,
        )
        result["gates"] = gate_report["gates"]
        result["ok"] = gate_report["ok"]
        result["status"] = "waiting_for_owner_approval" if gate_report["ok"] else "gates_failed"
        result["self_watch_report"] = gate_report["self_watch_report"]

    return result
