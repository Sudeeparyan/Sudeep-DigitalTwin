#!/usr/bin/env python3
"""/watch entry point: download video, extract frames, parse transcript.

Prints a markdown report to stdout listing frame paths + transcript. Claude
then Reads each frame path to see the video.

SDT changes (Sudeep-DigitalTwin, SDT-OPS-008; doc 14 §4, AGENTS.md R25):
- `--depth skim|watch|deep`. skim = captions + metadata only, no video download
  (default for URLs); watch = scene frames, max 40 (default for local files);
  deep = watch + 0-10s hook microscope at 1024 px, best with --start/--end.
- Transcription order: captions -> local Whisper (faster-whisper via uv) -> cloud
  Whisper only with `--cloud-whisper` for this video. Without that flag no audio
  leaves the machine (whisper.allow_cloud gate).
- The report carries SecondBrain frontmatter + video_id/depth/channel for the vault;
  `vault.py stage` copies it into private_vault/SecondBrain after Claude fills it.
- UTF-8 output on Windows; `python` (not `python3`) in hints.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path


SCRIPT_DIR = Path(__file__).parent.resolve()
sys.path.insert(0, str(SCRIPT_DIR))

from download import download, download_captions, is_url, video_id_for  # noqa: E402  (SDT)
from frames import (  # noqa: E402
    MAX_FPS, auto_fps, auto_fps_focus, detect_scenes, extract, extract_scene_change,
    format_time, get_metadata, parse_time, select_hero_frames,
)
from hook import analyse_hook  # noqa: E402
from local_whisper import MODELS as LOCAL_MODELS, DEFAULT_MODEL  # noqa: E402  (SDT)
from local_whisper import available as local_available, transcribe_local  # noqa: E402  (SDT)
from pacing import compute_pacing  # noqa: E402
from report import write_report  # noqa: E402
from transcribe import filter_range, format_transcript, parse_vtt  # noqa: E402
from whisper import allow_cloud, extract_audio, load_api_key, transcribe_video  # noqa: E402

# SDT: per-depth defaults (doc 14 §4.2). Hard cap stays 100 frames.
DEPTH_DEFAULTS = {
    "watch": {"max_frames": 40, "resolution": 512},
    # SDT: 12, not 30: 30 frames of a 30 s range held only a few distinct slides (SDT-RES-010 §1);
    # raise --max-frames when on-screen text changes quickly.
    "deep": {"max_frames": 12, "resolution": 1024},
}


def _utf8_stdio() -> None:
    """SDT: Windows pipes default to cp1252, which cannot print '→' and crashes the report."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:  # SDT: argv for tests
    _utf8_stdio()
    ap = argparse.ArgumentParser(
        prog="watch",
        description="Download a video, extract auto-scaled frames, and surface the transcript.",
    )
    ap.add_argument("source", help="Video URL or local file path")
    # SDT: depth, local and cloud transcription switches
    ap.add_argument(
        "--depth", choices=["skim", "watch", "deep"], default=None,
        help="skim = captions only, no download (default for URLs); watch = scene frames "
             "(default for local files); deep = + hook microscope, 1024 px",
    )
    ap.add_argument(
        "--local-whisper", choices=["off", *LOCAL_MODELS], default=DEFAULT_MODEL,
        help=f"Local faster-whisper model when captions are missing (default {DEFAULT_MODEL})",
    )
    ap.add_argument(
        "--cloud-whisper", action="store_true",
        help="Allow uploading this video's audio to Groq/OpenAI Whisper. Only when the user asked "
             "for it for this video (R25).",
    )
    ap.add_argument("--max-frames", type=int, default=None,
                    help="Cap on frame count (default: watch 40, deep 12; hard max 100)")
    ap.add_argument("--resolution", type=int, default=None,
                    help="Frame width in pixels (default: watch 512, deep 1024)")
    ap.add_argument("--fps", type=float, default=None, help="Override auto-fps")
    ap.add_argument("--start", type=str, default=None, help="Range start (SS, MM:SS, or HH:MM:SS)")
    ap.add_argument("--end", type=str, default=None, help="Range end (SS, MM:SS, or HH:MM:SS)")
    ap.add_argument("--out-dir", type=str, default=None, help="Working directory (default: tmp)")
    ap.add_argument(
        "--no-whisper",
        action="store_true",
        help="Disable all transcription fallbacks (local and cloud). Captions only.",
    )
    ap.add_argument(
        "--whisper",
        choices=["groq", "openai"],
        default=None,
        help="Cloud backend for --cloud-whisper. Default: prefer Groq, fall back to OpenAI.",
    )
    ap.add_argument(
        "--intent",
        type=str,
        default="",
        help="Why the user wants to watch this video. Shapes report.md TL;DR + entity emphasis.",
    )
    ap.add_argument(
        "--no-scene-change",
        action="store_true",
        help="Force uniform frame sampling (skip scene-change detection).",
    )
    ap.add_argument(
        "--no-hook-microscope",
        action="store_true",
        help="Skip the dense 0-10s hook re-pass (deep only).",
    )
    args = ap.parse_args(argv)

    source_is_url = is_url(args.source)
    depth = args.depth or ("skim" if source_is_url else "watch")  # SDT: Q17 default
    if depth == "skim" and not source_is_url:
        raise SystemExit("--depth skim reads a site's captions; for a local file use --depth watch")

    # SDT: the R25 gate. Off unless the user asked for cloud transcription for this video.
    use_cloud = args.cloud_whisper and not args.no_whisper
    allow_cloud(use_cloud)
    local_model = None if (args.no_whisper or args.local_whisper == "off") else args.local_whisper

    if args.out_dir:
        work = Path(args.out_dir).expanduser().resolve()
    else:
        work = Path(tempfile.mkdtemp(prefix="watch-"))
    work.mkdir(parents=True, exist_ok=True)
    print(f"[watch] working dir: {work}", file=sys.stderr)

    start_sec = parse_time(args.start)
    end_sec = parse_time(args.end)
    if start_sec is not None and start_sec < 0:
        raise SystemExit("--start must be non-negative")
    if end_sec is not None and start_sec is not None and end_sec <= start_sec:
        raise SystemExit("--end must be greater than --start")
    focused = start_sec is not None or end_sec is not None

    frames: list[dict] = []
    cuts: list[float] | None = None  # SDT: every detected cut (None = not detected)
    meta: dict = {}
    fps, target, max_frames, resolution = 0.0, 0, 0, 0
    sampling_mode = "none"
    hook_result = {"frames": [], "words": [], "segments": [], "ran": False,
                   "skipped_reason": f"{depth} depth"}

    if depth == "skim":
        # SDT: captions + metadata only. No video, no audio, no frames.
        print("[watch] skim: fetching captions + metadata only (no video download)…", file=sys.stderr)
        dl = download_captions(args.source, work / "download")
        video_path = None
        full_duration = float((dl.get("info") or {}).get("duration") or 0.0)
    else:
        print(
            "[watch] downloading via yt-dlp…" if source_is_url else "[watch] using local file…",
            file=sys.stderr,
        )
        dl = download(args.source, work / "download")
        video_path = dl["video_path"]
        meta = get_metadata(video_path)
        full_duration = meta["duration_seconds"]

    if full_duration > 0 and start_sec is not None and start_sec >= full_duration:
        raise SystemExit(f"--start {start_sec:.1f}s is past end of video ({full_duration:.1f}s)")

    effective_start = start_sec if start_sec is not None else 0.0
    effective_end = end_sec if end_sec is not None else full_duration
    effective_duration = max(0.0, effective_end - effective_start)

    if depth != "skim":
        defaults = DEPTH_DEFAULTS[depth]
        max_frames = min(args.max_frames or defaults["max_frames"], 100)
        resolution = args.resolution or defaults["resolution"]

        if focused:
            fps, target = auto_fps_focus(effective_duration, max_frames=max_frames)
        else:
            fps, target = auto_fps(effective_duration, max_frames=max_frames)
        if args.fps is not None:
            fps = min(args.fps, MAX_FPS)
            target = max(1, int(round(fps * effective_duration)))

        scope = (
            f"{format_time(effective_start)}-{format_time(effective_end)} ({effective_duration:.1f}s)"
            if focused else f"full {effective_duration:.1f}s"
        )
        print(f"[watch] extracting ~{target} frames at {fps:.3f} fps over {scope}…", file=sys.stderr)

        # SDT: find every cut once: it drives frame choice AND pacing (also in focused ranges).
        try:
            cuts = detect_scenes(video_path, 0.3, start_sec, end_sec)
        except SystemExit as exc:
            print(f"[watch] {exc}", file=sys.stderr)

        use_scene = (not args.no_scene_change) and not focused and args.fps is None
        if use_scene:
            print("[watch] extracting scene-change frames (one per shot)…", file=sys.stderr)
            frames = extract_scene_change(
                video_path,
                work / "frames",
                scene_threshold=0.3,
                resolution=resolution,
                max_frames=max_frames,
                uniform_fallback_min=10,
                start_seconds=start_sec,
                end_seconds=end_sec,
                cuts=cuts,
            )
            sampling_mode = (
                "scene-change" if frames and frames[0].get("source") == "scene-change"
                else "uniform-fallback"
            )
        else:
            frames = extract(
                video_path,
                work / "frames",
                fps=fps,
                resolution=resolution,
                max_frames=max_frames,
                start_seconds=start_sec,
                end_seconds=end_sec,
            )
            sampling_mode = "uniform"

    # SDT: pacing from ALL detected cuts, not from the sampled frames (SDT-RES-010 §7). Times are
    # relative to the range for the maths, then shifted back to the video timeline.
    scene_times = [0.0] + [c - effective_start for c in cuts if c > effective_start] if cuts is not None else []
    pacing = compute_pacing(
        scene_times=scene_times,
        video_duration=effective_duration,
        motion_scores=None,
    )
    for shot in pacing["shots"]:
        shot["start_seconds"] = round(shot["start_seconds"] + effective_start, 2)

    cloud_backend, cloud_key = (None, None)
    if use_cloud:
        cloud_backend, cloud_key = load_api_key(args.whisper)

    # SDT: hook microscope at deep depth, also in focused mode and for short videos: a 20 s launch
    # video's first 10 s matter most (SDT-RES-010 §7, gate 2).
    if depth == "deep" and not args.no_hook_microscope and full_duration > 0:
        print("[watch] running hook microscope on first 10s…", file=sys.stderr)
        hook_result = analyse_hook(
            video_path, work,
            backend=cloud_backend, api_key=cloud_key,
            full_video_duration=full_duration,
            local_model=local_model,
        )
    elif depth == "deep":
        hook_result["skipped_reason"] = (
            "--no-hook-microscope" if args.no_hook_microscope else "unknown video length"
        )

    transcript_segments: list[dict] = []
    transcript_text: str | None = None
    transcript_source: str | None = None
    if dl.get("subtitle_path"):
        try:
            all_segments = parse_vtt(dl["subtitle_path"])
            transcript_segments = filter_range(all_segments, start_sec, end_sec) if focused else all_segments
            transcript_text = format_transcript(transcript_segments)
            transcript_source = "captions"
        except Exception as exc:
            print(f"[watch] subtitle parse failed: {exc}", file=sys.stderr)

    # SDT: captions -> local Whisper -> cloud Whisper (only with --cloud-whisper).
    transcript_hint = ""
    if not transcript_segments and video_path and not args.no_whisper:
        all_segments: list[dict] = []
        if use_cloud and cloud_backend and cloud_key:
            try:
                all_segments, used_backend = transcribe_video(
                    video_path, work / "audio.mp3", backend=cloud_backend, api_key=cloud_key,
                )
                transcript_source = f"whisper ({used_backend}, cloud)"
            except SystemExit as exc:
                print(f"[watch] cloud whisper failed: {exc}", file=sys.stderr)
        elif use_cloud:
            transcript_hint = (
                "--cloud-whisper was given but no GROQ_API_KEY / OPENAI_API_KEY is set "
                "(environment or ~/.config/watch/.env)"
            )
        if not all_segments and local_model:
            if local_available():
                try:
                    audio = extract_audio(video_path, work / "audio.mp3")
                    all_segments, transcript_source, _ = transcribe_local(audio, model=local_model)
                except SystemExit as exc:
                    print(f"[watch] local whisper failed: {exc}", file=sys.stderr)
                    transcript_hint = f"local Whisper failed: {exc}"
            else:
                transcript_hint = "local Whisper needs uv on PATH"
        if all_segments:
            transcript_segments = filter_range(all_segments, start_sec, end_sec) if focused else all_segments
            transcript_text = format_transcript(transcript_segments)
        elif not transcript_hint:
            transcript_hint = "no captions, and local Whisper is off"
    elif not transcript_segments and depth == "skim":
        transcript_hint = ("this video has no captions, and skim never downloads audio; "
                           "re-run with --depth watch to transcribe it on this machine")

    info = dl.get("info") or {}

    # Build report.md (the ingest-ready artifact).
    hero_frames = select_hero_frames(frames, pacing=pacing) if frames else []
    report_path = write_report(
        out_path=work / "report.md",
        source=args.source,
        title=info.get("title") or Path(args.source).stem,
        duration_seconds=full_duration,
        intent=args.intent,
        transcript_segments=transcript_segments,
        transcript_source=transcript_source,
        all_frames=frames,
        hero_frames=hero_frames,
        pacing=pacing,
        hook=hook_result,
        depth=depth,  # SDT
        video_id=video_id_for(args.source, info),  # SDT
        channel=info.get("channel") or info.get("uploader"),  # SDT
        source_url=(info.get("url") or args.source) if source_is_url else None,  # SDT
    )

    print()
    print("# watch: video report")
    print()
    print(f"- **Source:** {args.source}")
    if info.get("title"):
        print(f"- **Title:** {info['title']}")
    if info.get("uploader"):
        print(f"- **Uploader:** {info['uploader']}")
    print(f"- **Depth:** {depth}")  # SDT
    print(f"- **Duration:** {format_time(full_duration)} ({full_duration:.1f}s)")
    if focused:
        print(
            f"- **Focus range:** {format_time(effective_start)} → {format_time(effective_end)} "
            f"({effective_duration:.1f}s)"
        )
    if meta.get("width") and meta.get("height"):
        print(f"- **Resolution:** {meta['width']}x{meta['height']} ({meta.get('codec') or 'unknown codec'})")
    if depth != "skim":
        mode = "focused" if focused else "full"
        print(f"- **Frames:** {len(frames)} @ {fps:.3f} fps, {mode} mode (budget {target}, max {max_frames})")
        print(f"- **Frame size:** {resolution}px wide")
    else:
        print("- **Frames:** none (skim reads captions only; re-run with `--depth watch` to see the video)")
    if hook_result.get("ran"):
        print(f"- **Hook microscope:** {len(hook_result.get('frames', []))} frames, "
              f"{len(hook_result.get('words', []))} timed words")
    if transcript_segments:
        in_range = " in range" if focused else ""
        print(
            f"- **Transcript:** {len(transcript_segments)} segments{in_range} "
            f"(via {transcript_source or 'captions'})"
        )
    else:
        print("- **Transcript:** none available")

    if depth != "skim" and not focused and full_duration > 600:
        mins = int(full_duration // 60)
        print()
        print(
            f"> **Warning:** This is a {mins}-minute video. Frame coverage is sparse at this length — "
            "accuracy degrades noticeably on anything over 10 minutes. For better results, "
            "re-run with `--start HH:MM:SS --end HH:MM:SS` to zoom into a specific section."
        )

    if frames:
        print()
        print("## Frames")
        print()
        print(f"Frames live at: `{work / 'frames'}`")
        print()
        print(
            "**Read each frame path below with the Read tool to view the image.** "
            "Frames are in chronological order; `t=MM:SS` is the absolute timestamp in the source video."
        )
        print()
        for frame in frames:
            print(f"- `{frame['path']}` (t={format_time(frame['timestamp_seconds'])})")
    if hook_result.get("frames"):
        print()
        print("## Hook frames (0-10s, 2 fps)")
        print()
        for frame in hook_result["frames"]:
            print(f"- `{frame['path']}` (t={format_time(frame['timestamp_seconds'])})")

    print()
    print("## Transcript")
    print()
    if transcript_text:
        label = transcript_source or "captions"
        if focused:
            print(f"_Source: {label}. Filtered to {format_time(effective_start)} → {format_time(effective_end)}:_")
        else:
            print(f"_Source: {label}._")
        print()
        print("```")
        print(transcript_text)
        print("```")
    elif focused and dl.get("subtitle_path"):
        print(f"_No transcript lines fell inside {format_time(effective_start)} → {format_time(effective_end)}._")
    else:
        print(f"_No transcript available: {transcript_hint or 'unknown reason'}._")  # SDT

    print()
    print("---")
    print(f"_Report (fill, then stage with vault.py): `{report_path}`_")  # SDT
    print(f"_Work dir: `{work}` — delete when done._")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
