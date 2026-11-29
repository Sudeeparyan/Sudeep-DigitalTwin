"""Voice notes: keep the recording in the vault, transcribe it on this machine (R25), never in the cloud.

Transcription runs faster-whisper (MIT) through ``uv run --no-project --with``, pinned exactly as the ``/watch`` skill
pins it (``SDT-OPS-008``), so nothing is installed into the project or the system and the model weights come from the
shared Hugging Face cache. The worker tries the GPU first and falls back to the CPU; if the GPU attempt kills the
process (missing CUDA libraries do that on Windows), it is run again on the CPU.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from ..core.settings import Settings
from ..providers.cli_common import clean_env

FASTER_WHISPER_PIN = "faster-whisper==1.2.1"
AV_PIN = "av==15.1.0"            # faster-whisper 1.2.1 passes an argument newer PyAV rejects
WHISPER_MODELS = ("tiny", "base", "small")
WORKER = Path(__file__).resolve().parent / "whisper_worker.py"
MAX_AUDIO_BYTES = 25 * 1024 * 1024
AUDIO_TYPES = {
    "audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a", "audio/m4a": ".m4a", "audio/aac": ".aac", "audio/wav": ".wav", "audio/x-wav": ".wav",
    "audio/wave": ".wav", "audio/flac": ".flac",
}
VOICE_FOLDER = "00-inbox/voice"


class TranscribeError(RuntimeError):
    """Transcription could not run here; the message says why (the recording is kept either way)."""


def suffix_for(content_type: str | None) -> str | None:
    if not content_type:
        return None
    return AUDIO_TYPES.get(content_type.split(";", 1)[0].strip().lower())


def save_audio(vault, data: bytes, suffix: str, now: datetime | None = None) -> Path:
    if suffix not in set(AUDIO_TYPES.values()):
        raise ValueError(f"unsupported audio type {suffix!r}")
    if not data:
        raise ValueError("empty recording")
    if len(data) > MAX_AUDIO_BYTES:
        raise ValueError(f"recording is larger than {MAX_AUDIO_BYTES // (1024 * 1024)} MB")
    now = (now or datetime.now(vault.tz)).astimezone(vault.tz)
    return vault.write_new(VOICE_FOLDER, f"{now:%Y-%m-%d-%H%M%S}-voice", suffix, data)


def _run(uv: str, audio: Path, model: str, device: str, settings: Settings) -> dict:
    cmd = [uv, "run", "--quiet", "--no-project", "--with", FASTER_WHISPER_PIN, "--with", AV_PIN,
           "python", "-I", str(WORKER), str(audio), "--model", model, "--device", device]
    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=settings.whisper_timeout_s, cwd=settings.home.resolve() / "cli-workdir",
                       env=clean_env(), **kwargs)
    if r.returncode != 0:
        raise TranscribeError(f"local Whisper exited {r.returncode}: {(r.stderr or '').strip()[-300:]}")
    return json.loads(r.stdout)


def transcribe(audio: Path, settings: Settings) -> str:
    """The transcript of a recording, made on this machine. Raises :class:`TranscribeError` if it cannot run."""
    if settings.whisper_model not in WHISPER_MODELS:
        raise TranscribeError(f"unknown Whisper model {settings.whisper_model!r}")
    uv = shutil.which("uv")
    if not uv:
        raise TranscribeError("local Whisper needs uv on PATH")
    try:
        try:
            data = _run(uv, audio, settings.whisper_model, "auto", settings)
        except (TranscribeError, json.JSONDecodeError):
            data = _run(uv, audio, settings.whisper_model, "cpu", settings)
    except subprocess.TimeoutExpired:
        raise TranscribeError(f"local Whisper took longer than {settings.whisper_timeout_s:.0f} s") from None
    except json.JSONDecodeError:
        raise TranscribeError("local Whisper printed something that is not its JSON result") from None
    except OSError as e:
        raise TranscribeError(f"local Whisper could not start: {e}") from None
    return " ".join(s["text"].strip() for s in data.get("segments", []) if s.get("text", "").strip())
