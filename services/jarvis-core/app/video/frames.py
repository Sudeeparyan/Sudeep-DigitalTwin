"""Video probing, scene-change frame extraction, hero thumbnails, pacing & 0-10s hook metrics (SDT-JRV-011).

Ported and adapted from ``claude-watch`` (MIT, © 2026 Bradley Bonanno & Taoufik) and
``.claude/skills/watch/scripts/{frames,pacing,hook,vault}.py``, incorporating the
``SDT-RES-010`` accuracy fixes (``fps=...:round=up``, full-range scene cut picking,
and ``<= 40`` Watch frame ceiling / ``<= 6`` WebP hero frames).
"""
from __future__ import annotations

import json
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

MAX_FPS = 2.0
MAX_WATCH_FRAMES = 40
MAX_DEEP_FRAMES = 12
HARD_MAX_FRAMES = 100
MAX_HERO_FRAMES = 6
MIN_MAX_GAP_SECONDS = 30.0
SAME_SHOT_SECONDS = 0.5
HOOK_WINDOW_SECONDS = 10.0
HOOK_FPS = 2.0

_SUBPROC_KWARGS: dict[str, Any] = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


class FrameExtractionError(RuntimeError):
    """Probing or extracting frames with ffmpeg/ffprobe failed."""


def parse_time(value: str | float | int | None) -> float | None:
    """Parse ``SS``, ``MM:SS``, or ``HH:MM:SS`` (optional decimals) into seconds."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s:
        return None
    parts = s.split(":")
    try:
        if len(parts) == 1:
            return float(parts[0])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    except ValueError:
        pass
    raise ValueError(f"cannot parse time value {value!r} (expected SS, MM:SS, or HH:MM:SS)")


def format_duration(seconds: float) -> str:
    """Format seconds as ``MM:SS`` or ``HH:MM:SS`` matching ``watch-note.schema.json``."""
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, sec = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{sec:02d}"
    return f"{minutes:02d}:{sec:02d}"


def probe_video(video_path: Path | str) -> dict[str, Any]:
    """Probe video metadata using ``ffprobe``."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise FrameExtractionError("ffprobe is not installed on PATH")
    res = subprocess.run(
        [
            ffprobe, "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams", str(Path(video_path).resolve()),
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", **_SUBPROC_KWARGS,
    )
    if res.returncode != 0:
        raise FrameExtractionError(f"ffprobe failed: {(res.stderr or '').strip()[:300]}")
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}
    vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(fmt.get("duration") or vstream.get("duration") or 0.0)
    return {
        "duration_seconds": duration,
        "width": vstream.get("width"),
        "height": vstream.get("height"),
        "codec": vstream.get("codec_name"),
        "size_bytes": int(fmt.get("size") or 0),
        "has_audio": astream is not None,
    }


def _clamp_fps(fps: float, duration_seconds: float, max_frames: int) -> tuple[float, int]:
    fps = min(fps, MAX_FPS)
    target = min(max_frames, max(1, int(round(fps * duration_seconds))))
    return fps, target


def auto_fps(duration_seconds: float, max_frames: int = MAX_WATCH_FRAMES) -> tuple[float, int]:
    if duration_seconds <= 0:
        return 1.0, 1
    if duration_seconds <= 30:
        target = min(max_frames, max(4, int(round(duration_seconds))))
    elif duration_seconds <= 60:
        target = min(max_frames, 40)
    elif duration_seconds <= 180:
        target = min(max_frames, 60)
    elif duration_seconds <= 600:
        target = min(max_frames, 80)
    else:
        target = max_frames
    return _clamp_fps(target / duration_seconds, duration_seconds, max_frames)


def auto_fps_focus(duration_seconds: float, max_frames: int = MAX_DEEP_FRAMES) -> tuple[float, int]:
    if duration_seconds <= 0:
        return min(MAX_FPS, 2.0), 2
    if duration_seconds <= 5:
        target = min(max_frames, max(4, int(round(duration_seconds * 2))))
    elif duration_seconds <= 15:
        target = min(max_frames, max(8, int(round(duration_seconds * 2))))
    else:
        target = max_frames
    return _clamp_fps(target / duration_seconds, duration_seconds, max_frames)


def _parse_pts_times(*streams: str) -> list[float]:
    times: list[float] = []
    for stream in streams:
        for line in stream.splitlines():
            for tok in line.split():
                for sep in (":", "="):
                    if tok.startswith("pts_time" + sep):
                        try:
                            times.append(float(tok.split(sep, 1)[1]))
                        except ValueError:
                            pass
    return times


def detect_scenes(
    video_path: Path | str,
    *,
    scene_threshold: float = 0.3,
    start_seconds: float | None = None,
    end_seconds: float | None = None,
) -> list[float]:
    """Return sorted absolute timestamps of every scene cut in the range."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FrameExtractionError("ffmpeg is not installed on PATH")
    cmd: list[str] = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats"]
    if start_seconds is not None:
        cmd += ["-ss", f"{start_seconds:.3f}"]
    if end_seconds is not None:
        cmd += ["-to", f"{end_seconds:.3f}"]
    cmd += [
        "-i", str(Path(video_path).resolve()),
        "-an", "-sn",
        "-vf", f"select='gt(scene\\,{scene_threshold})',metadata=mode=print:file=-",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **_SUBPROC_KWARGS)
    if res.returncode != 0:
        raise FrameExtractionError(f"ffmpeg scene detection failed: {(res.stderr or '').strip()[:300]}")
    offset = start_seconds or 0.0
    return sorted({round(offset + t, 3) for t in _parse_pts_times(res.stdout, res.stderr)})


def pick_times(
    cuts: list[float],
    start: float,
    end: float,
    max_frames: int,
    max_gap: float | None = None,
) -> list[tuple[float, bool]]:
    """Select up to ``max_frames`` ``(timestamp, is_cut)`` points covering ``[start, end]``."""
    if end <= start or max_frames < 1:
        return [(start, False)]
    candidates: list[tuple[float, bool]] = [(start, False)]
    for c in sorted(cuts):
        if start < c < end and c - candidates[-1][0] >= SAME_SHOT_SECONDS:
            candidates.append((c, True))
    if len(candidates) > max_frames:
        width = (end - start) / max_frames
        by_bin: dict[int, tuple[float, bool]] = {}
        for t, is_cut in candidates:
            by_bin.setdefault(min(int((t - start) / width), max_frames - 1), (t, is_cut))
        candidates = [by_bin[k] for k in sorted(by_bin)]
    if max_gap is None:
        max_gap = max(MIN_MAX_GAP_SECONDS, 2.0 * (end - start) / max_frames)
    chosen = candidates[:]
    while len(chosen) < max_frames:
        edges = [t for t, _ in chosen] + [end]
        gaps = [(edges[i + 1] - edges[i], i) for i in range(len(chosen))]
        width, idx = max(gaps)
        if width <= max_gap:
            break
        chosen.insert(idx + 1, (round(edges[idx] + width / 2.0, 3), False))
    return chosen[:max_frames]


def extract_uniform(
    video_path: Path | str,
    out_dir: Path,
    *,
    fps: float,
    resolution: int = 512,
    max_frames: int = MAX_WATCH_FRAMES,
    start_seconds: float | None = None,
    end_seconds: float | None = None,
) -> list[dict[str, Any]]:
    """Extract evenly spaced frames with ``fps=...:round=up`` (SDT-RES-010 §4.1 fix)."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FrameExtractionError("ffmpeg is not installed on PATH")
    out_dir.mkdir(parents=True, exist_ok=True)
    for existing in out_dir.glob("frame_*.jpg"):
        existing.unlink(missing_ok=True)

    cmd: list[str] = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    if start_seconds is not None:
        cmd += ["-ss", f"{start_seconds:.3f}"]
    if end_seconds is not None:
        cmd += ["-to", f"{end_seconds:.3f}"]
    cmd += [
        "-i", str(Path(video_path).resolve()),
        "-vf", f"fps={fps}:round=up,scale={resolution}:-2",
        "-frames:v", str(max_frames),
        "-q:v", "4",
        str(out_dir / "frame_%04d.jpg"),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **_SUBPROC_KWARGS)
    if res.returncode != 0:
        raise FrameExtractionError(f"ffmpeg frame extraction failed: {(res.stderr or '').strip()[:300]}")

    offset = start_seconds or 0.0
    files = sorted(out_dir.glob("frame_*.jpg"))[:max_frames]
    return [
        {
            "index": i,
            "timestamp_seconds": round(offset + (i / fps if fps > 0 else 0.0), 2),
            "path": str(p),
            "source": "uniform",
            "cut": False,
        }
        for i, p in enumerate(files)
    ]


def extract_at(
    video_path: Path | str,
    out_dir: Path,
    times: list[tuple[float, bool]],
    *,
    resolution: int = 512,
) -> list[dict[str, Any]]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FrameExtractionError("ffmpeg is not installed on PATH")
    out_dir.mkdir(parents=True, exist_ok=True)
    for existing in out_dir.glob("frame_*.jpg"):
        existing.unlink(missing_ok=True)

    frames: list[dict[str, Any]] = []
    for t, is_cut in times:
        out = out_dir / f"frame_{len(frames) + 1:04d}.jpg"
        res = subprocess.run(
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                "-ss", f"{t:.3f}", "-i", str(Path(video_path).resolve()),
                "-frames:v", "1", "-vf", f"scale={resolution}:-2", "-q:v", "4", str(out),
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", **_SUBPROC_KWARGS,
        )
        if res.returncode != 0:
            raise FrameExtractionError(f"ffmpeg frame extraction failed: {(res.stderr or '').strip()[:300]}")
        if out.is_file() and out.stat().st_size > 0:
            frames.append({
                "index": len(frames),
                "timestamp_seconds": round(t, 2),
                "path": str(out),
                "source": "scene-change",
                "cut": is_cut,
            })
    return frames


def extract_scene_change(
    video_path: Path | str,
    out_dir: Path,
    *,
    scene_threshold: float = 0.3,
    resolution: int = 512,
    max_frames: int = MAX_WATCH_FRAMES,
    uniform_fallback_min: int = 10,
    start_seconds: float | None = None,
    end_seconds: float | None = None,
    cuts: list[float] | None = None,
    duration_seconds: float | None = None,
) -> list[dict[str, Any]]:
    """Extract at most ``max_frames`` scene-change frames (uniform fallback when few cuts)."""
    capped = max(1, min(int(max_frames), HARD_MAX_FRAMES))
    if cuts is None:
        cuts = detect_scenes(
            video_path, scene_threshold=scene_threshold,
            start_seconds=start_seconds, end_seconds=end_seconds,
        )
    if duration_seconds is None:
        duration_seconds = probe_video(video_path)["duration_seconds"]
    eff_start = start_seconds if start_seconds is not None else 0.0
    eff_end = end_seconds if end_seconds is not None else duration_seconds

    if len(cuts) + 1 < uniform_fallback_min:
        fps, _ = auto_fps(max(0.1, eff_end - eff_start), max_frames=capped)
        return extract_uniform(
            video_path, out_dir,
            fps=fps, resolution=resolution, max_frames=capped,
            start_seconds=start_seconds, end_seconds=end_seconds,
        )

    times = pick_times(cuts, eff_start, eff_end, capped)
    return extract_at(video_path, out_dir, times, resolution=resolution)


def compute_pacing(scene_times: list[float], video_duration: float) -> dict[str, Any]:
    """Compute shot count, cuts/min, mean and median shot length."""
    if not scene_times or video_duration <= 0:
        return {
            "shot_count": 0,
            "cuts_per_minute": 0.0,
            "mean_shot_length": 0.0,
            "median_shot_length": 0.0,
            "shots": [],
        }
    times = sorted(scene_times)
    if times[0] > 0.01:
        times = [0.0] + times

    shots: list[dict[str, Any]] = []
    for i, start in enumerate(times):
        end = times[i + 1] if i + 1 < len(times) else video_duration
        dur = max(0.0, end - start)
        shots.append({
            "start_seconds": round(start, 2),
            "duration_seconds": round(dur, 2),
            "motion_score": None,
        })
    durations = [s["duration_seconds"] for s in shots]
    return {
        "shot_count": len(shots),
        "cuts_per_minute": round(len(shots) / (video_duration / 60.0), 2),
        "mean_shot_length": round(statistics.mean(durations), 2),
        "median_shot_length": round(statistics.median(durations), 2),
        "shots": shots,
    }


def select_hero_frames(
    frames: list[dict[str, Any]],
    pacing: dict[str, Any] | None = None,
    *,
    hook_end_seconds: float = HOOK_WINDOW_SECONDS,
    max_hero: int = MAX_HERO_FRAMES,
    min_hero: int = 3,
) -> list[dict[str, Any]]:
    """Deterministically pick at most ``max_hero`` (hard-capped at 6) hero frames."""
    if not frames:
        return []
    cap = max(1, min(int(max_hero), MAX_HERO_FRAMES))
    chosen: list[int] = []

    def _add(idx: int) -> None:
        if 0 <= idx < len(frames) and idx not in chosen and len(chosen) < cap:
            chosen.append(idx)

    for i, f in enumerate(frames):
        if float(f.get("timestamp_seconds", 0.0)) <= hook_end_seconds:
            _add(i)
            break

    if pacing and pacing.get("shots"):
        shots = pacing["shots"]
        longest = max(shots, key=lambda s: s.get("duration_seconds", 0.0))
        start_t = float(longest.get("start_seconds", 0.0))
        for i, f in enumerate(frames):
            if float(f.get("timestamp_seconds", 0.0)) >= start_t:
                _add(i)
                break

    if len(chosen) < min(min_hero, len(frames), cap):
        gap = max(1, len(frames) // cap)
        for i in range(0, len(frames), gap):
            _add(i)
            if len(chosen) >= cap:
                break

    chosen = sorted(set(chosen))[:cap]
    return [frames[i] for i in chosen]


def save_hero_webp(src: Path, dest_base: Path) -> str:
    """Save one hero frame as ``hero-XX.webp`` (falling back to ``.jpg`` if libwebp is absent)."""
    dest_base.parent.mkdir(parents=True, exist_ok=True)
    webp = dest_base.with_suffix(".webp")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        res = subprocess.run(
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(src), "-c:v", "libwebp", "-quality", "80", str(webp),
            ],
            capture_output=True, **_SUBPROC_KWARGS,
        )
        if res.returncode == 0 and webp.is_file() and webp.stat().st_size > 0:
            return webp.name
        webp.unlink(missing_ok=True)
    jpg = dest_base.with_suffix(src.suffix.lower() if src.suffix.lower() == ".jpg" else ".jpg")
    shutil.copyfile(src, jpg)
    return jpg.name


def classify_hook_pattern(opening_text: str, *, cuts_in_hook: int) -> str:
    """Simple deterministic hook-pattern label for the 0-10s microscope."""
    text = opening_text.strip()
    if not text:
        return "visual-only"
    lower = text.lower()
    if "?" in text or re.match(r"^(why|how|what|have you|did you|ever wonder)\b", lower):
        return "question"
    if re.search(r"\b(stop|don't|never|wrong|myth|mistake|actually|lie)\b", lower):
        return "contrarian"
    if re.search(r"\b(watch|look|here is|let me show|demo|running|live)\b", lower):
        return "demo-first"
    if cuts_in_hook >= 3:
        return "fast-cut-cold-open"
    return "direct-claim"


def analyse_hook(
    video_path: Path | str,
    out_dir: Path,
    *,
    duration_seconds: float,
    cuts: list[float] | None = None,
    transcript_segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run the 0-10s hook microscope: 2 fps frames + pacing + opening transcript metrics."""
    window = min(HOOK_WINDOW_SECONDS, duration_seconds) if duration_seconds > 0 else HOOK_WINDOW_SECONDS
    hook_frames = extract_uniform(
        video_path,
        out_dir / "hook_frames",
        fps=HOOK_FPS,
        resolution=512,
        max_frames=25,
        start_seconds=0.0,
        end_seconds=window,
    )
    hook_cuts = [c for c in (cuts or []) if 0.0 < c <= window]
    hook_segs = [
        s for s in (transcript_segments or [])
        if float(s.get("start", 0.0)) < window and float(s.get("end", 0.0)) >= 0.0
    ]
    opening_text = " ".join(str(s.get("text", "")).strip() for s in hook_segs).strip()
    words = re.findall(r"\b\w+(?:'\w+)?\b", opening_text)
    first_speech_s = round(float(hook_segs[0]["start"]), 2) if hook_segs else None
    first_cut_s = round(hook_cuts[0], 2) if hook_cuts else None
    hook_cuts_per_min = round((len(hook_cuts) / (window / 60.0)), 2) if window > 0 else 0.0
    words_per_sec = round((len(words) / window), 2) if window > 0 else 0.0

    return {
        "ran": True,
        "window_s": round(window, 2),
        "frame_count": len(hook_frames),
        "frames": hook_frames,
        "cuts_in_hook": len(hook_cuts),
        "hook_cuts_per_min": hook_cuts_per_min,
        "first_cut_s": first_cut_s,
        "opening_text": opening_text,
        "word_count": len(words),
        "words_per_sec": words_per_sec,
        "first_speech_s": first_speech_s,
        "hook_pattern": classify_hook_pattern(opening_text, cuts_in_hook=len(hook_cuts)),
        "segments": hook_segs,
    }
