#!/usr/bin/env python3
"""SDT: worker for local_whisper.py. Runs inside `uv run --with faster-whisper==…`.

Added by Sudeep-DigitalTwin (SDT-OPS-008); not part of upstream claude-watch.
Prints one JSON object on stdout: {device, language, segments, words}. Progress goes to stderr.
"""
from __future__ import annotations

import argparse
import json
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--model", default="base")
    ap.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    ap.add_argument("--words", action="store_true")
    args = ap.parse_args()

    from faster_whisper import WhisperModel  # imported here: only exists inside the uv run

    attempts = {
        "auto": [("cuda", "int8_float16"), ("cpu", "int8")],
        "cuda": [("cuda", "int8_float16")],
        "cpu": [("cpu", "int8")],
    }[args.device]

    last: Exception | None = None
    for device, compute_type in attempts:
        try:
            model = WhisperModel(args.model, device=device, compute_type=compute_type)
            seg_iter, info = model.transcribe(
                args.audio, word_timestamps=args.words, vad_filter=True, beam_size=5,
            )
            segs = list(seg_iter)  # decoding happens here, so CUDA errors surface here too
        except Exception as exc:  # noqa: BLE001 - any failure means "try the next device"
            last = exc
            print(f"[local-whisper] {device}/{compute_type} failed: {exc}", file=sys.stderr)
            continue
        out = {
            "device": f"{device}/{compute_type}",
            "language": getattr(info, "language", None),
            "segments": [
                {"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
                for s in segs if s.text and s.text.strip()
            ],
            "words": [
                {"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)}
                for s in segs for w in (s.words or []) if w.word and w.word.strip()
            ],
        }
        json.dump(out, sys.stdout)
        return 0

    print(f"[local-whisper] no device worked: {last}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
