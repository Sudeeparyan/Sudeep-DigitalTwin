#!/usr/bin/env python3
"""Setup / preflight for /watch.

Modes:
  setup.py --check      Silent preflight. Exit 0 if ready, 2 if a required tool is missing.
  setup.py --json       Machine-readable status for Claude to parse.
  setup.py              Prints what is there and the exact commands for anything missing.

SDT: changes (Sudeep-DigitalTwin, SDT-OPS-008; AGENTS.md R25):
- Never installs anything and never writes a file: no brew/apt/winget runs, no
  ~/.config/watch/.env scaffolding. It only prints commands for the user to run.
- A cloud Whisper key is optional, not part of "ready": transcription is local first
  (faster-whisper via uv), and cloud upload needs --cloud-whisper per video.
- yt-dlp counts as present when `uvx` can run the pinned version (download.YTDLP_PIN).
- `python`, not `python3`, in printed commands (works on Windows).
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from download import YTDLP_PIN  # noqa: E402

REQUIRED_BINARIES = ["ffmpeg", "ffprobe"]
CONFIG_FILE = Path.home() / ".config" / "watch" / ".env"


def _which(name: str) -> str | None:
    return shutil.which(name)


def _ytdlp_source() -> str | None:
    if _which("yt-dlp"):
        return "PATH"
    if _which("uvx"):
        return f"uvx yt-dlp=={YTDLP_PIN}"
    return None


def _cloud_key_backend() -> str | None:
    """Whether a cloud key exists (env or the skill's own file). Never prints the key."""
    for name, backend in (("GROQ_API_KEY", "groq"), ("OPENAI_API_KEY", "openai")):
        if (os.environ.get(name) or "").strip():
            return backend
        try:
            for line in CONFIG_FILE.read_text(encoding="utf-8").splitlines():
                key, sep, value = line.strip().partition("=")
                if sep and key.strip() == name and value.strip().strip("'\""):
                    return backend
        except OSError:
            pass
    return None


def _status() -> dict:
    missing = [b for b in REQUIRED_BINARIES if not _which(b)]
    ytdlp = _ytdlp_source()
    if ytdlp is None:
        missing.append("yt-dlp (or uv)")
    return {
        "status": "ready" if not missing else "needs_install",
        "missing_binaries": missing,
        "yt_dlp": ytdlp,
        "local_whisper": "uv run --with faster-whisper" if _which("uv") else None,
        "cloud_whisper_key": _cloud_key_backend(),
        "platform": platform.system(),
    }


def _hints(missing: list[str]) -> list[str]:
    system = platform.system()
    out = []
    if any(b in ("ffmpeg", "ffprobe") for b in missing):
        out.append({
            "Windows": "winget install Gyan.FFmpeg",
            "Darwin": "brew install ffmpeg",
        }.get(system, "sudo apt install ffmpeg   (or: sudo dnf install ffmpeg)"))
    if "yt-dlp (or uv)" in missing:
        out.append({
            "Windows": "winget install astral-sh.uv   (then yt-dlp runs through uvx)",
            "Darwin": "brew install uv   (then yt-dlp runs through uvx)",
        }.get(system, "install uv: https://docs.astral.sh/uv/getting-started/installation/"))
    return out


def cmd_check() -> int:
    s = _status()
    if s["status"] == "ready":
        return 0
    sys.stderr.write(
        f"[watch] missing: {', '.join(s['missing_binaries'])}. "
        f"Run: python {Path(__file__).resolve()}  (prints the install commands)\n"
    )
    return 2


def cmd_json() -> int:
    json.dump(_status(), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


def cmd_report() -> int:
    s = _status()
    print(f"[setup] ffmpeg/ffprobe: {'ok' if not any(b in s['missing_binaries'] for b in REQUIRED_BINARIES) else 'missing'}")
    print(f"[setup] yt-dlp: {s['yt_dlp'] or 'missing'}")
    print(f"[setup] local Whisper: {s['local_whisper'] or 'unavailable (needs uv)'}")
    print(f"[setup] cloud Whisper key: {s['cloud_whisper_key'] or 'none (fine: only used with --cloud-whisper)'}")
    if s["missing_binaries"]:
        print("[setup] run these yourself, then re-run /watch:")
        for h in _hints(s["missing_binaries"]):
            print(f"  {h}")
        return 2
    print("[setup] ready.")
    print(f"[setup] optional cloud fallback: put GROQ_API_KEY=... in {CONFIG_FILE} yourself;"
          " it is used only when you pass --cloud-whisper for a video.")
    return 0


def main() -> int:
    if len(sys.argv) > 1:
        if sys.argv[1] == "--check":
            return cmd_check()
        if sys.argv[1] == "--json":
            return cmd_json()
    return cmd_report()


if __name__ == "__main__":
    raise SystemExit(main())
