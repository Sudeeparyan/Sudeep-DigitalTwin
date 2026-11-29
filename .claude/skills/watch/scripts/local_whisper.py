#!/usr/bin/env python3
"""SDT: local speech-to-text for /watch (AGENTS.md R25: audio stays on this machine).

Added by Sudeep-DigitalTwin (SDT-OPS-008); not part of upstream claude-watch.

Runs `faster-whisper` (MIT) through `uv run --with`, so nothing is installed system-wide
and the project's own uv workspace is left alone (`--no-project`). The model weights are
downloaded once into the Hugging Face cache on first use.

The worker (`local_whisper_worker.py`) tries CUDA first and falls back to CPU int8; if the
CUDA attempt crashes the whole process (missing cuDNN DLLs on Windows do that), this wrapper
re-runs it with `--device cpu`.

Returns segments in the same shape as transcribe.parse_vtt and whisper.transcribe_audio:
{"start": float, "end": float, "text": str}.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

FASTER_WHISPER_PIN = "faster-whisper==1.2.1"
# faster-whisper 1.2.1 calls av.open(..., metadata_errors=...), which newer PyAV rejects.
AV_PIN = "av==15.1.0"
MODELS = ("tiny", "base", "small")
DEFAULT_MODEL = "base"  # SDT-RES-010 measures tiny/base/small on the GTX 1650 and may change this
WORKER = Path(__file__).resolve().parent / "local_whisper_worker.py"


def available() -> bool:
    """True when `uv` is on PATH (the only thing the local path needs up front)."""
    return shutil.which("uv") is not None


def _run(audio_path: Path, model: str, word_timestamps: bool, device: str, timeout: int) -> dict:
    cmd = [
        "uv", "run", "--quiet", "--no-project", "--with", FASTER_WHISPER_PIN, "--with", AV_PIN,
        "python", "-I", str(WORKER), str(Path(audio_path).resolve()),
        "--model", model, "--device", device,
    ]
    if word_timestamps:
        cmd.append("--words")
    result = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
    )
    if result.returncode != 0:
        tail = (result.stderr or "").strip()[-600:]
        raise RuntimeError(f"exit {result.returncode}: {tail}")
    return json.loads(result.stdout)


def transcribe_local(
    audio_path: Path,
    model: str = DEFAULT_MODEL,
    word_timestamps: bool = False,
    timeout: int = 3600,
) -> tuple[list[dict], str, list[dict]]:
    """Transcribe an audio file on this machine. Returns (segments, label, words).

    Raises SystemExit with a readable reason when it cannot run.
    """
    if model not in MODELS:
        raise SystemExit(f"unknown local Whisper model {model!r}; use one of {', '.join(MODELS)}")
    if not available():
        raise SystemExit("local Whisper needs uv (https://docs.astral.sh/uv/); not found on PATH")

    print(f"[watch] local Whisper ({model}) on {Path(audio_path).name}…", file=sys.stderr)
    try:
        data = _run(audio_path, model, word_timestamps, "auto", timeout)
    except (RuntimeError, json.JSONDecodeError) as first:
        print(f"[watch] local Whisper (auto device) failed, retrying on CPU: {first}", file=sys.stderr)
        try:
            data = _run(audio_path, model, word_timestamps, "cpu", timeout)
        except (RuntimeError, json.JSONDecodeError) as exc:
            raise SystemExit(f"local Whisper failed: {exc}")
    except subprocess.TimeoutExpired:
        raise SystemExit(f"local Whisper timed out after {timeout}s")

    segments = data.get("segments") or []
    if not segments:
        raise SystemExit("local Whisper returned no speech")
    label = f"local whisper ({model}, {data.get('device', '?')})"
    print(f"[watch] transcribed {len(segments)} segments via {label}", file=sys.stderr)
    return segments, label, data.get("words") or []


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: local_whisper.py <audio-file> [model] [--words]", file=sys.stderr)
        raise SystemExit(2)
    m = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else DEFAULT_MODEL
    segs, lab, words = transcribe_local(Path(sys.argv[1]), m, "--words" in sys.argv)
    print(json.dumps({"label": lab, "segments": segs, "words": words}, indent=2))
