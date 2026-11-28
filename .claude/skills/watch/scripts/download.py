#!/usr/bin/env python3
"""Download a video via yt-dlp, or resolve a local file path.

Also fetches subtitles (manual first, then auto-generated) in VTT format so
transcribe.py can parse them without needing Whisper.

SDT: changes: yt-dlp runs from PATH or, if missing, as a pinned `uvx` tool (nothing
installed system-wide); `download_captions()` gets captions + metadata only, with no
video download (`--depth skim`); `video_id_for()` gives the dedupe key for the vault.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse


VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".wmv"}

# SDT: pinned yt-dlp for `uvx` (the [default] extra brings yt-dlp-ejs, which YouTube needs).
YTDLP_PIN = "2026.11.23"
SUB_LANGS = "en,en-US,en-GB,en-orig"
_YT_ID = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)


def ytdlp_cmd() -> list[str]:
    """SDT: the yt-dlp command: on PATH, else a pinned uvx run, else stop with a hint."""
    if shutil.which("yt-dlp"):
        base = ["yt-dlp"]
    elif shutil.which("uvx"):
        base = ["uvx", "--from", f"yt-dlp[default]=={YTDLP_PIN}", "yt-dlp"]
    else:
        raise SystemExit(
            "yt-dlp is not available and neither is uvx. Install uv (https://docs.astral.sh/uv/) "
            "or yt-dlp yourself, then re-run."
        )
    # YouTube needs a JavaScript runtime; use Node when it is there (yt-dlp defaults to Deno).
    if shutil.which("node") and not shutil.which("deno"):
        base += ["--js-runtimes", "node"]
    return base


def youtube_id(source: str) -> str | None:
    """SDT: the 11-character YouTube ID in a URL, or None."""
    m = _YT_ID.search(source or "")
    return m.group(1) if m else None


def video_id_for(source: str, info: dict) -> str:
    """SDT: one stable key per video, used to keep one vault note per video.

    YouTube: the 11-character ID. Other sites: `<extractor>:<id>`. Local file: `local:` +
    12 hex chars of SHA-256 over its size and first 4 MB (same file, same key, any path).
    """
    yid = youtube_id(source) or (info.get("id") if (info.get("extractor") or "").lower() == "youtube" else None)
    if yid:
        return yid
    if is_url(source):
        if info.get("id"):
            return f"{(info.get('extractor') or 'web').lower()}:{info['id']}"
        return "url:" + hashlib.sha256(source.encode("utf-8")).hexdigest()[:12]
    p = Path(source).expanduser()
    h = hashlib.sha256(str(p.stat().st_size).encode())
    with p.open("rb") as fh:
        h.update(fh.read(4 * 1024 * 1024))
    return "local:" + h.hexdigest()[:12]


def is_url(source: str) -> bool:
    if source.startswith("-"):
        return False
    parsed = urlparse(source)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def resolve_local(path: str) -> dict:
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise SystemExit(f"File not found: {p}")
    if p.suffix.lower() not in VIDEO_EXTS:
        print(
            f"[watch] warning: {p.suffix} is not a known video extension, proceeding anyway",
            file=sys.stderr,
        )
    return {
        "video_path": str(p),
        "subtitle_path": None,
        "info": {"title": p.name, "url": str(p)},
        "downloaded": False,
    }


def _pick_subtitle(out_dir: Path) -> Path | None:
    candidates = sorted(out_dir.glob("video*.vtt"))
    if not candidates:
        return None
    preferred = [c for c in candidates if ".en" in c.name]
    return preferred[0] if preferred else candidates[0]


def _pick_video(out_dir: Path) -> Path | None:
    for ext in (".mp4", ".mkv", ".webm", ".mov"):
        for candidate in out_dir.glob(f"video*{ext}"):
            return candidate
    for candidate in out_dir.glob("video.*"):
        if candidate.suffix.lower() in VIDEO_EXTS:
            return candidate
    return None


def _read_info(out_dir: Path, url: str) -> dict:
    """SDT: shared by both download paths; adds id, extractor and channel for the vault note."""
    info_path = out_dir / "video.info.json"
    if not info_path.exists():
        return {"url": url}
    try:
        raw = json.loads(info_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[watch] info.json parse failed: {exc}", file=sys.stderr)
        return {"url": url}
    return {
        "title": raw.get("title"),
        "uploader": raw.get("uploader") or raw.get("channel"),
        "channel": raw.get("channel") or raw.get("uploader"),
        "duration": raw.get("duration"),
        "url": raw.get("webpage_url") or url,
        "id": raw.get("id"),
        "extractor": raw.get("extractor_key") or raw.get("extractor"),
        "license": raw.get("license"),
    }


def download_captions(url: str, out_dir: Path) -> dict:
    """SDT: `--depth skim`. Captions + metadata only; the video itself is never downloaded."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ytdlp_cmd() + [
        "--skip-download",
        "--write-info-json",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs", SUB_LANGS,
        "--sub-format", "vtt",
        "--convert-subs", "vtt",
        "--no-playlist",
        "--ignore-errors",
        "-o", str(out_dir / "video.%(ext)s"),
        "--",
        url,
    ]
    result = subprocess.run(cmd, stdout=sys.stderr, stderr=sys.stderr)
    info = _read_info(out_dir, url)
    if result.returncode != 0 and not (out_dir / "video.info.json").exists():
        raise SystemExit(f"yt-dlp could not read {url} (exit {result.returncode})")
    subtitle = _pick_subtitle(out_dir)
    return {
        "video_path": None,
        "subtitle_path": str(subtitle) if subtitle else None,
        "info": info,
        "downloaded": False,
    }


def download_url(url: str, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(out_dir / "video.%(ext)s")

    cmd = ytdlp_cmd() + [  # SDT: PATH or pinned uvx, instead of a bare "yt-dlp"
        "-N", "8",
        "-f", "bv*[height<=720]+ba/b[height<=720]/bv+ba/b",
        "--merge-output-format", "mp4",
        "--write-info-json",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs", SUB_LANGS,
        "--sub-format", "vtt",
        "--convert-subs", "vtt",
        "--no-playlist",
        "--ignore-errors",
        "-o", output_template,
        "--",
        url,
    ]

    # yt-dlp may exit non-zero if a subtitle variant fails (e.g. 429) even when
    # the video itself downloaded fine. Treat "video file present" as success.
    result = subprocess.run(cmd, stdout=sys.stderr, stderr=sys.stderr)
    video = _pick_video(out_dir)
    if video is None:
        raise SystemExit(
            f"yt-dlp did not produce a video file in {out_dir} (exit {result.returncode})"
        )

    subtitle = _pick_subtitle(out_dir)
    info = _read_info(out_dir, url)  # SDT: shared helper, adds id/extractor/channel

    return {
        "video_path": str(video),
        "subtitle_path": str(subtitle) if subtitle else None,
        "info": info or {"url": url},
        "downloaded": True,
    }


def download(source: str, out_dir: Path) -> dict:
    if is_url(source):
        return download_url(source, out_dir)
    return resolve_local(source)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: download.py <url-or-path> <out-dir>", file=sys.stderr)
        raise SystemExit(2)
    result = download(sys.argv[1], Path(sys.argv[2]))
    print(json.dumps(result, indent=2))
