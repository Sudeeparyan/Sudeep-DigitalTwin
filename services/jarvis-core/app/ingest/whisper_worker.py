"""Runs inside ``uv run --no-project --with faster-whisper==...``: transcribe one file, print one JSON object.

Same approach as the ``/watch`` skill's worker (``SDT-OPS-008``). Progress and errors go to stderr.
"""
from __future__ import annotations

import argparse
import json
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--model", default="base", choices=["tiny", "base", "small"])
    ap.add_argument("--device", choices=["auto", "cpu"], default="auto")
    args = ap.parse_args()

    from faster_whisper import WhisperModel  # only exists inside the uv run

    attempts = [("cuda", "int8_float16"), ("cpu", "int8")] if args.device == "auto" else [("cpu", "int8")]
    last: Exception | None = None
    for device, compute_type in attempts:
        try:
            model = WhisperModel(args.model, device=device, compute_type=compute_type)
            segments, info = model.transcribe(args.audio, vad_filter=True, beam_size=5)
            segs = list(segments)  # decoding happens here, so device errors surface here too
        except Exception as exc:  # noqa: BLE001 - any failure means "try the next device"
            last = exc
            print(f"[voice] {device}/{compute_type} failed: {exc}", file=sys.stderr)
            continue
        json.dump({"device": f"{device}/{compute_type}", "language": getattr(info, "language", None),
                   "segments": [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
                                for s in segs if s.text and s.text.strip()]}, sys.stdout)
        return 0
    print(f"[voice] no device worked: {last}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
