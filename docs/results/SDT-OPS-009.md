# Result — `SDT-OPS-009`: `/watch` Fixes from `SDT-RES-010`

- **Agent:** `claude` (lead, Sonnet 5.5) · **Date:** 2026-11-29 · **Branch:** `task/SDT-OPS-009`
- **Findings:** [RES-010 §4 and §7](../research/RES-010-video-in-out.md)

## Fixes

| Defect | Fix | Proof |
|---|---|---|
| Uniform frames showed content about half an interval **after** their label (up to ~11 s measured) | ffmpeg `fps=N:round=up` | Clock video (brightness = second): before, the frame labelled 0 s showed second 4 (0.1 fps) and 9 (0.05 fps); after, labels match |
| Scene mode kept only the **first** 40 cuts (a 90 s test covered 0–39 s) | `detect_scenes()` finds every cut once; `pick_times()` spreads the budget over the range | Cut-every-second test: last frame > 85 s of 90 |
| Slide recordings left long holes (8 min in a 15 min tutorial) | Gaps wider than max(30 s, 2 budget slots) get extra frames; each frame is extracted at its exact time | Live on the CC BY tutorial of RES-010: 30 frames, **max gap 41 s** (before: 13 frames, 8 min hole) |
| YouTube auto-captions came through ~2× | In files with word-timing tags (auto captions), the line carried from the previous cue is dropped; hand-made captions untouched | Real caption file: 1,958 → 987 words, ratio **1.98× → 1.00×** |
| Short-video self-review (gate 2): no hook microscope under 30 s, no pacing | Hook runs for any length; pacing comes from all detected cuts, also in focused ranges | 20 s test: frame 0, hook frames ≥ 18, `Shots: 3` |
| Deep spent 30 frames on a 30 s range | Deep default **12** frames (`--max-frames` to raise) | Test + SKILL.md |

Doc 14 §5.4 now says gate 2 times lines **meant to be read** (texture text is allowed, as `brag-slim` already says).

## Checks (real output)

```text
$ python -m unittest discover -s .claude/skills/watch/scripts/tests   -> Ran 39 tests OK (7 upstream + 32 SDT)
# the 12 new tests against main's code: 6 failures + 5 errors (only the hand-made-caption guard passes)
$ python tools/skills/check.py    -> watch: 7 unchanged, 9 adapted, 5 added ... ok
$ uv run tools/agent-hub/hub.py audit / build   -> ok, catalog unchanged
```

The downloaded tutorial was deleted after the live check.

## Not done (from RES-010)

- GPU Whisper on the GTX 1650: the tested recipe needs about 1.95 GB of NVIDIA wheels; it stays CPU until a task adds it as an opt-in.
- Deep on a video without captions still transcribes the whole file even for a focused range (cost only, not correctness).
