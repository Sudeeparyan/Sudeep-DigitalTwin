"""Local-first video transcription for Jarvis Video Memory (SDT-JRV-011; doc 14 §4.2, AGENTS.md R18/R25).

Ported and adapted from ``claude-watch`` (MIT, © 2026 Bradley Bonanno & Taoufik) and
``.claude/skills/watch/scripts/{transcribe,local_whisper,whisper}.py``.

Order of preference:
1. Captions first (``VTT`` / ``SRT``, deduplicating rolling YouTube auto-captions).
2. Local ``faster-whisper`` (MIT) via pinned ``uv run --no-project --with`` (or injectable local runner).
3. Cloud Whisper (Groq / OpenAI) is STRICTLY FORBIDDEN unless ALL THREE hold:
   - ``allow_cloud_whisper=True`` explicitly for this single call (defaults to ``False``),
   - ``caller.owner == True`` (fail closed; default ``VISITOR`` is rejected), and
   - the owner's :class:`DailyLedger` reserves the estimated cost within the daily cap.
"""
from __future__ import annotations

import html
import io
import json
import mimetypes
import os
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
from urllib.request import Request, urlopen

from ..core.budget import BudgetExceeded, DailyLedger
from ..core.owner import VISITOR, Caller
from ..core.settings import REPO_ROOT, Settings
from ..providers.cli_common import clean_env

FASTER_WHISPER_PIN = "faster-whisper==1.2.1"
AV_PIN = "av==15.1.0"
LOCAL_WHISPER_MODELS = ("tiny", "base", "small")
DEFAULT_LOCAL_MODEL = "base"

GROQ_ENDPOINT = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MODEL = "whisper-large-v3"
OPENAI_ENDPOINT = "https://api.openai.com/openai/v1/audio/transcriptions"
OPENAI_MODEL = "whisper-1"

CLOUD_RATES_USD_PER_MIN: dict[str, float] = {
    "groq": 0.00185,
    "openai": 0.006,
}

# Supports both HH:MM:SS.mmm and MM:SS.mmm (WebVTT) as well as HH:MM:SS,mmm (SRT).
_TS_RE = re.compile(
    r"(?:(?P<h1>\d{1,2}):)?(?P<m1>\d{2}):(?P<s1>\d{2})[.,](?P<ms1>\d{3})"
    r"\s+-->\s+"
    r"(?:(?P<h2>\d{1,2}):)?(?P<m2>\d{2}):(?P<s2>\d{2})[.,](?P<ms2>\d{3})"
)
_TAG_RE = re.compile(r"<[^>]+>")
_ROLLING_RE = re.compile(r"<\d{2}:\d{2}:\d{2}\.\d{3}>")
_WHITESPACE_RE = re.compile(r"\s+")

_WATCH_WORKER = REPO_ROOT / ".claude" / "skills" / "watch" / "scripts" / "local_whisper_worker.py"
_INGEST_WORKER = Path(__file__).resolve().parents[1] / "ingest" / "whisper_worker.py"


class TranscriptionError(RuntimeError):
    """Transcription failed locally or remotely."""


class CloudWhisperForbidden(PermissionError):
    """Cloud Whisper upload refused by the R25 privacy/owner/budget gate."""


@dataclass(frozen=True)
class TranscriptResult:
    segments: list[dict[str, Any]]
    source: str
    words: list[dict[str, Any]] = field(default_factory=list)
    local_used: bool = False
    cloud_used: bool = False
    cost_usd: float = 0.0
    reason: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.segments)


def _to_seconds(h: str | None, m: str, s: str, ms: str) -> float:
    return (int(h) if h else 0) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def _clean_cue_line(raw: str) -> str:
    stripped = _TAG_RE.sub("", raw)
    unescaped = html.unescape(stripped)
    return _WHITESPACE_RE.sub(" ", unescaped).strip()


def _dedupe_segments(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse rolling duplicates and prefix extensions common in YouTube auto-captions."""
    out: list[dict[str, Any]] = []
    for seg in segments:
        text = seg["text"]
        if not text:
            continue
        if out and text == out[-1]["text"]:
            out[-1]["end"] = max(out[-1]["end"], seg["end"])
            continue
        if out and text.startswith(out[-1]["text"] + " "):
            out[-1]["text"] = text
            out[-1]["end"] = max(out[-1]["end"], seg["end"])
            continue
        if out and out[-1]["text"].endswith(" " + text):
            out[-1]["end"] = max(out[-1]["end"], seg["end"])
            continue
        out.append({"start": seg["start"], "end": seg["end"], "text": text})
    return out


def parse_vtt_text(text: str) -> list[dict[str, Any]]:
    """Parse WebVTT text into deduplicated ``[{start, end, text}]`` segments."""
    lines = text.lstrip("\ufeff").splitlines()
    rolling = bool(_ROLLING_RE.search(text))
    previous_last: str | None = None

    segments: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        match = _TS_RE.match(lines[i].strip())
        if not match:
            i += 1
            continue

        start = _to_seconds(match.group("h1"), match.group("m1"), match.group("s1"), match.group("ms1"))
        end = _to_seconds(match.group("h2"), match.group("m2"), match.group("s2"), match.group("ms2"))
        i += 1

        cue_lines: list[str] = []
        while i < len(lines) and lines[i].strip():
            cleaned = _clean_cue_line(lines[i])
            if cleaned:
                cue_lines.append(cleaned)
            i += 1

        if cue_lines and (rolling or len(cue_lines) >= 2):
            if previous_last is not None and cue_lines[0] == previous_last:
                cue_lines = cue_lines[1:]
            if cue_lines:
                previous_last = cue_lines[-1]
            elif segments:
                segments[-1]["end"] = round(max(segments[-1]["end"], end), 2)
        elif cue_lines:
            previous_last = cue_lines[-1]

        cue_text = " ".join(cue_lines).strip()
        if cue_text:
            segments.append({"start": round(start, 2), "end": round(end, 2), "text": cue_text})
        i += 1

    return _dedupe_segments(segments)


def parse_srt_text(text: str) -> list[dict[str, Any]]:
    """Parse SubRip SRT text into deduplicated ``[{start, end, text}]`` segments."""
    # SRT cues have an optional numeric index line before the timestamp line; parse_vtt_text skips non-timestamp lines.
    return parse_vtt_text(text)


def parse_vtt(path: Path | str) -> list[dict[str, Any]]:
    return parse_vtt_text(Path(path).read_text(encoding="utf-8", errors="replace"))


def parse_srt(path: Path | str) -> list[dict[str, Any]]:
    return parse_srt_text(Path(path).read_text(encoding="utf-8", errors="replace"))


def parse_captions(path: Path | str) -> list[dict[str, Any]]:
    """Parse a ``.vtt`` or ``.srt`` caption file into deduplicated timestamped segments."""
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    if p.suffix.lower() == ".srt" and not text.lstrip("\ufeff").startswith("WEBVTT"):
        return parse_srt_text(text)
    return parse_vtt_text(text)


def filter_range(
    segments: list[dict[str, Any]],
    start_seconds: float | None,
    end_seconds: float | None,
) -> list[dict[str, Any]]:
    """Return segments whose time interval overlaps ``[start_seconds, end_seconds]``."""
    if start_seconds is None and end_seconds is None:
        return list(segments)
    lo = start_seconds if start_seconds is not None else float("-inf")
    hi = end_seconds if end_seconds is not None else float("inf")
    return [seg for seg in segments if float(seg.get("end", 0.0)) >= lo and float(seg.get("start", 0.0)) <= hi]


def format_timestamp(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, sec = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{sec:02d}"
    return f"{minutes:02d}:{sec:02d}"


def format_transcript(segments: list[dict[str, Any]]) -> str:
    return "\n".join(f"[{format_timestamp(float(seg.get('start', 0.0)))}] {seg.get('text', '').strip()}"
                     for seg in segments if str(seg.get("text", "")).strip())


def extract_audio(video_path: Path | str, out_path: Path) -> Path:
    """Extract mono 16 kHz 64 kbps MP3 locally with ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise TranscriptionError("ffmpeg is not installed on PATH")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(Path(video_path).resolve()),
        "-vn", "-acodec", "libmp3lame", "-ar", "16000", "-ac", "1", "-b:a", "64k",
        str(out_path.resolve()),
    ]
    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)
    if res.returncode != 0:
        raise TranscriptionError(f"ffmpeg audio extraction failed: {(res.stderr or '').strip()[:300]}")
    if not out_path.is_file() or out_path.stat().st_size == 0:
        raise TranscriptionError("ffmpeg produced no audio (video may have no audio stream)")
    return out_path


def local_whisper_available() -> bool:
    """True when pinned local faster-whisper can run via ``uv``."""
    return shutil.which("uv") is not None


def _run_local_worker(
    uv: str,
    audio_path: Path,
    model: str,
    device: str,
    word_timestamps: bool,
    timeout_s: float,
    workdir: Path | None,
) -> dict[str, Any]:
    worker = _WATCH_WORKER if (word_timestamps and _WATCH_WORKER.is_file()) else _INGEST_WORKER
    if not worker.is_file():
        raise TranscriptionError("local Whisper worker script not found")
    cmd = [
        uv, "run", "--quiet", "--no-project",
        "--with", FASTER_WHISPER_PIN, "--with", AV_PIN,
        "python", "-I", str(worker), str(audio_path.resolve()),
        "--model", model, "--device", device,
    ]
    if word_timestamps and worker == _WATCH_WORKER:
        cmd.append("--words")
    kwargs: dict[str, Any] = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    if workdir is not None:
        workdir.mkdir(parents=True, exist_ok=True)
        kwargs["cwd"] = str(workdir)
    res = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout_s, env=clean_env(), **kwargs,
    )
    if res.returncode != 0:
        raise TranscriptionError(f"local Whisper exited {res.returncode}: {(res.stderr or '').strip()[-300:]}")
    return json.loads(res.stdout)


def run_local_whisper(
    audio_path: Path,
    *,
    model: str = DEFAULT_LOCAL_MODEL,
    word_timestamps: bool = False,
    timeout_s: float = 600.0,
    workdir: Path | None = None,
) -> tuple[list[dict[str, Any]], str, list[dict[str, Any]]]:
    """Transcribe locally with faster-whisper (CUDA first, CPU int8 fallback)."""
    if model not in LOCAL_WHISPER_MODELS:
        raise TranscriptionError(f"unknown local Whisper model {model!r}; expected one of {LOCAL_WHISPER_MODELS}")
    uv = shutil.which("uv")
    if not uv:
        raise TranscriptionError("local Whisper requires uv on PATH")
    try:
        try:
            data = _run_local_worker(uv, audio_path, model, "auto", word_timestamps, timeout_s, workdir)
        except (TranscriptionError, json.JSONDecodeError):
            data = _run_local_worker(uv, audio_path, model, "cpu", word_timestamps, timeout_s, workdir)
    except subprocess.TimeoutExpired:
        raise TranscriptionError(f"local Whisper timed out after {timeout_s:.0f}s") from None
    except json.JSONDecodeError:
        raise TranscriptionError("local Whisper produced invalid JSON") from None
    except OSError as exc:
        raise TranscriptionError(f"local Whisper failed to start: {exc}") from None

    segments = [
        {"start": round(float(s.get("start", 0.0)), 2),
         "end": round(float(s.get("end", 0.0)), 2),
         "text": str(s.get("text", "")).strip()}
        for s in (data.get("segments") or [])
        if str(s.get("text", "")).strip()
    ]
    words = [
        {"word": str(w.get("word", "")).strip(),
         "start": round(float(w.get("start", 0.0)), 3),
         "end": round(float(w.get("end", 0.0)), 3)}
        for w in (data.get("words") or [])
        if str(w.get("word", "")).strip()
    ]
    device = str(data.get("device") or "cpu")
    label = f"local whisper ({model}, {device})"[:80]
    return segments, label, words


def estimate_cloud_whisper_usd(duration_s: float, backend: str = "groq") -> float:
    rate = CLOUD_RATES_USD_PER_MIN.get(backend, CLOUD_RATES_USD_PER_MIN["openai"])
    minutes = max(float(duration_s), 1.0) / 60.0
    return round(max(0.0005, minutes * rate), 6)


def _load_cloud_key(preferred: str | None = None) -> tuple[str | None, str | None]:
    candidates = (("GROQ_API_KEY", "groq"), ("OPENAI_API_KEY", "openai"))
    if preferred is not None:
        candidates = tuple(c for c in candidates if c[1] == preferred)
    for env_name, backend in candidates:
        val = (os.environ.get(env_name) or "").strip()
        if val:
            return backend, val
    return None, None


def _build_multipart(fields: dict[str, Any], file_path: Path) -> tuple[bytes, str]:
    boundary = f"----SDTWatchBoundary{uuid.uuid4().hex}"
    eol = b"\r\n"
    buf = io.BytesIO()
    for name, value in fields.items():
        values = value if isinstance(value, (list, tuple)) else [value]
        for v in values:
            buf.write(f"--{boundary}".encode())
            buf.write(eol)
            buf.write(f'Content-Disposition: form-data; name="{name}"'.encode())
            buf.write(eol + eol)
            buf.write(str(v).encode("utf-8"))
            buf.write(eol)
    mimetype = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    buf.write(f"--{boundary}".encode())
    buf.write(eol)
    buf.write(f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"'.encode())
    buf.write(eol)
    buf.write(f"Content-Type: {mimetype}".encode())
    buf.write(eol + eol)
    buf.write(file_path.read_bytes())
    buf.write(eol)
    buf.write(f"--{boundary}--".encode())
    buf.write(eol)
    return buf.getvalue(), boundary


def _default_cloud_post(
    endpoint: str,
    api_key: str,
    model: str,
    audio_path: Path,
    word_timestamps: bool,
) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "model": model,
        "response_format": "verbose_json",
        "temperature": "0",
    }
    if word_timestamps:
        fields["timestamp_granularities[]"] = "word"
    body, boundary = _build_multipart(fields, audio_path)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "sdt-video-memory/1.0 (+jarvis-core; python-urllib)",
    }
    req = Request(endpoint, data=body, headers=headers, method="POST")
    ctx = ssl.create_default_context()
    try:
        with urlopen(req, timeout=300, context=ctx) as resp:
            payload = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise TranscriptionError(f"cloud Whisper request failed: {exc}") from None
    try:
        return json.loads(payload)
    except json.JSONDecodeError as exc:
        raise TranscriptionError(f"cloud Whisper returned non-JSON: {exc}") from None


def _parse_whisper_json(data: dict[str, Any], word_timestamps: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    segments: list[dict[str, Any]] = []
    for seg in data.get("segments") or []:
        text = str(seg.get("text") or "").strip()
        if text:
            segments.append({
                "start": round(float(seg.get("start") or 0.0), 2),
                "end": round(float(seg.get("end") or 0.0), 2),
                "text": text,
            })
    if not segments:
        full = str(data.get("text") or "").strip()
        if full:
            segments.append({"start": 0.0, "end": 0.0, "text": full})
    words: list[dict[str, Any]] = []
    if word_timestamps:
        for w in data.get("words") or []:
            text = str(w.get("word") or "").strip()
            if text:
                words.append({
                    "word": text,
                    "start": round(float(w.get("start") or 0.0), 3),
                    "end": round(float(w.get("end") or 0.0), 3),
                })
    return segments, words


class Transcriber:
    """Captions-first -> local faster-whisper -> strictly gated cloud Whisper (R25)."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        ledger: DailyLedger | None = None,
        whisper_model: str | None = None,
        local_runner: Callable[..., tuple[list[dict[str, Any]], str, list[dict[str, Any]]]] | None = None,
        cloud_poster: Callable[[str, str, str, Path, bool], dict[str, Any]] | None = None,
        enable_local_whisper: bool = True,
    ) -> None:
        self.settings = settings
        self.ledger = ledger
        self.whisper_model = whisper_model or (settings.whisper_model if settings else DEFAULT_LOCAL_MODEL)
        self.timeout_s = settings.whisper_timeout_s if settings else 600.0
        self._local_runner = local_runner
        self._cloud_poster = cloud_poster or _default_cloud_post
        self.enable_local_whisper = enable_local_whisper

    def _enforce_cloud_gate(
        self,
        *,
        allow_cloud_whisper: bool,
        caller: Caller | None,
        duration_s: float,
        backend: str,
    ) -> tuple[int, float]:
        """Fail-closed R25 gate. Runs BEFORE any key lookup, audio upload, or network call."""
        if allow_cloud_whisper is not True:
            raise CloudWhisperForbidden(
                "cloud Whisper is forbidden by default (R25): set allow_cloud_whisper=True for this video"
            )
        if caller is None or caller.owner is not True:
            raise CloudWhisperForbidden("cloud Whisper is owner-only (R25)")
        if self.ledger is None:
            raise CloudWhisperForbidden("cloud Whisper requires an active DailyLedger budget cap (R25)")
        estimate = estimate_cloud_whisper_usd(duration_s, backend)
        reservation = self.ledger.reserve(f"cloud_whisper:{backend}", estimate)
        return reservation, estimate

    def transcribe_cloud(
        self,
        audio_path: Path,
        *,
        allow_cloud_whisper: bool = False,
        caller: Caller = VISITOR,
        duration_s: float = 60.0,
        backend: str | None = None,
        api_key: str | None = None,
        word_timestamps: bool = False,
    ) -> TranscriptResult:
        """Upload audio to Groq/OpenAI Whisper ONLY when every R25 gate passes."""
        # Check non-budget gates first so a denied caller never even probes env keys.
        if allow_cloud_whisper is not True:
            raise CloudWhisperForbidden(
                "cloud Whisper is forbidden by default (R25): set allow_cloud_whisper=True for this video"
            )
        if caller is None or caller.owner is not True:
            raise CloudWhisperForbidden("cloud Whisper is owner-only (R25)")

        chosen_backend, chosen_key = backend, api_key
        if not chosen_backend or not chosen_key:
            det_backend, det_key = _load_cloud_key(chosen_backend)
            chosen_backend = chosen_backend or det_backend
            chosen_key = chosen_key or det_key
        if not chosen_backend or not chosen_key:
            raise TranscriptionError("no cloud Whisper API key configured (GROQ_API_KEY or OPENAI_API_KEY)")

        if chosen_backend == "groq":
            endpoint, model = GROQ_ENDPOINT, GROQ_MODEL
        elif chosen_backend == "openai":
            endpoint, model = OPENAI_ENDPOINT, OPENAI_MODEL
        else:
            raise TranscriptionError(f"unknown cloud Whisper backend {chosen_backend!r}")

        reservation, estimate = self._enforce_cloud_gate(
            allow_cloud_whisper=allow_cloud_whisper,
            caller=caller,
            duration_s=duration_s,
            backend=chosen_backend,
        )
        assert self.ledger is not None
        try:
            payload = self._cloud_poster(endpoint, chosen_key, model, audio_path, word_timestamps)
            segments, words = _parse_whisper_json(payload, word_timestamps)
            actual_duration = float(payload.get("duration") or duration_s or 1.0)
            actual_usd = estimate_cloud_whisper_usd(actual_duration, chosen_backend)
            self.ledger.settle(reservation, actual_usd, tokens=0)
        except Exception:
            self.ledger.release(reservation)
            raise

        return TranscriptResult(
            segments=segments,
            source=f"whisper ({chosen_backend}, cloud)",
            words=words,
            cloud_used=True,
            cost_usd=actual_usd,
        )

    def transcribe(
        self,
        *,
        captions_path: Path | str | None = None,
        captions_text: str | None = None,
        captions_format: str = "vtt",
        video_path: Path | str | None = None,
        audio_path: Path | str | None = None,
        work_dir: Path | None = None,
        duration_s: float = 0.0,
        allow_cloud_whisper: bool = False,
        caller: Caller = VISITOR,
        cloud_backend: str | None = None,
        cloud_api_key: str | None = None,
        word_timestamps: bool = False,
        allow_local_whisper: bool = True,
    ) -> TranscriptResult:
        """Transcribe using the strict R25 hierarchy: captions -> local Whisper -> gated cloud Whisper."""
        # 1. Captions first (zero audio processing, zero network).
        if captions_path is not None:
            p = Path(captions_path)
            if p.is_file():
                segs = parse_captions(p)
                if segs:
                    return TranscriptResult(segments=segs, source="captions")
        if captions_text:
            segs = parse_srt_text(captions_text) if captions_format.lower() == "srt" else parse_vtt_text(captions_text)
            if segs:
                return TranscriptResult(segments=segs, source="captions")

        # Validate an explicit cloud request right away if caller is unauthorized (fail closed, never silent).
        if allow_cloud_whisper and (caller is None or not caller.owner):
            raise CloudWhisperForbidden("cloud Whisper is owner-only (R25)")

        prepared_audio: Path | None = Path(audio_path) if audio_path else None
        local_reason = ""

        # 2. Local faster-whisper (if enabled and configured/available).
        if allow_local_whisper and self.enable_local_whisper and (prepared_audio or video_path):
            can_run_local = self._local_runner is not None or local_whisper_available()
            if can_run_local:
                try:
                    if prepared_audio is None and video_path is not None:
                        target_dir = work_dir or Path(video_path).parent
                        prepared_audio = extract_audio(video_path, target_dir / "audio.mp3")
                    if prepared_audio is not None:
                        if self._local_runner is not None:
                            segs, label, words = self._local_runner(
                                prepared_audio, model=self.whisper_model, word_timestamps=word_timestamps
                            )
                        else:
                            workdir = (self.settings.home.resolve() / "cli-workdir") if self.settings else None
                            segs, label, words = run_local_whisper(
                                prepared_audio,
                                model=self.whisper_model,
                                word_timestamps=word_timestamps,
                                timeout_s=self.timeout_s,
                                workdir=workdir,
                            )
                        if segs:
                            return TranscriptResult(
                                segments=segs,
                                source=label[:80],
                                words=words,
                                local_used=True,
                            )
                        local_reason = "local Whisper returned no speech"
                except (TranscriptionError, OSError) as exc:
                    local_reason = str(exc)
            else:
                local_reason = "local faster-whisper unavailable (uv not on PATH)"

        # 3. Cloud Whisper: STRICTLY FORBIDDEN unless allow_cloud_whisper=True AND caller.owner AND budget permits.
        if allow_cloud_whisper is True:
            if prepared_audio is None and video_path is not None:
                target_dir = work_dir or Path(video_path).parent
                prepared_audio = extract_audio(video_path, target_dir / "audio.mp3")
            if prepared_audio is None:
                return TranscriptResult(
                    segments=[],
                    source="none",
                    reason="no audio source available for cloud Whisper",
                )
            return self.transcribe_cloud(
                prepared_audio,
                allow_cloud_whisper=True,
                caller=caller,
                duration_s=duration_s,
                backend=cloud_backend,
                api_key=cloud_api_key,
                word_timestamps=word_timestamps,
            )

        # Default fail-closed: zero network upload without allow_cloud_whisper=True.
        return TranscriptResult(
            segments=[],
            source="none",
            reason=local_reason or "no captions; cloud Whisper disabled (R25)",
        )
