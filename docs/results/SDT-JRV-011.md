# Result — `SDT-JRV-011`: Video Memory Service (Watch Pipeline, Local-First Transcription, Vault Notes & Timestamped Recall)

- **Branch:** `task/SDT-JRV-011` · **Date:** 2026-12-01
- **Brief:** [SDT-JRV-011](../plans/briefs/SDT-JRV-011.md) · **Design:** [14 §4](../plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Contract:** `packages/world-data/schema/watch-note.schema.json` · **Rules:** R16, R18, R19, R20, R24, R25
- **Credits (MIT):** Ported and adapted from `claude-watch` (© 2026 Bradley Bonanno & Taoufik) and `.claude/skills/watch/scripts/`.

## Done-when, measured

| Criterion | Result |
|---|---|
| Offline pytest (VTT/SRT fixtures + real `ffmpeg testsrc` clip) writes `WatchNote`-valid notes | **PASS** — `Skim`, `Watch` (<= 40 scene frames, <= 6 `hero-XX.webp` thumbnails), and `Deep` (+ 0–10 s hook microscope & focus range) all write schema-valid notes in the owner vault inbox `watched/<slug>-YYYY-MM-DD/` validated against the generated Pydantic `WatchNote` contract (`packages/world-data/generated/py/watch_note.py`). |
| Dedupe by `video_id` | **PASS** — Re-watching the same `video_id` with a new `intent` appends `## Angle: <intent>` to the existing note, updates `updated`, keeps frontmatter `WatchNote`-valid, and creates zero duplicate folders. |
| `video_url` queue + selective Google Takeout import | **PASS** — Persistent SQLite `video_queue.sqlite3` in Jarvis home; `import_takeout(path, include_ids)` imports only explicitly named `video_id`s (empty list or wildcard `["*", "all"]` imports 0 of 5). |
| 10-question timestamped recall eval | **10/10 (100%)** exact `video_id`, exact `timestamp_s`, and exact `https://youtu.be/<id>?t=<sec>` link at rank 1 across 3 multi-topic watch notes. |
| Network-mock R25 cloud Whisper gate | **PASS (0 unauthorized uploads)** — `urlopen` mock asserts zero network calls when `allow_cloud_whisper=False` (default), when `caller.owner=False`, or when `DailyLedger` cap is `0` / exceeded; permitted only when all three pass, with budget reservation/settlement and automatic release on upload failure. |
| Public index & visitor isolation | **PASS (0 leaks)** — Watch notes are always `visibility: owner` (never `public`); `public_index.sqlite3` (+ `-wal`/`-shm`) has zero hits and zero canary bytes; visitor `/recall` never touches `owner_index` and returns `[]`; all mutating/queue routes (`/capture`, `/queue`, `/watch`, `/takeout`) return HTTP `403` for visitors and `401` without auth. |

## What changed

| Path | Summary |
|---|---|
| `services/jarvis-core/app/video/transcriber.py` | Captions-first `VTT`/`SRT` parser deduplicating rolling YouTube auto-captions -> pinned local `faster-whisper` runner (CUDA-first, CPU fallback) -> fail-closed R25 cloud Whisper gate requiring `allow_cloud_whisper=True` + `caller.owner=True` + `DailyLedger` budget reservation. |
| `services/jarvis-core/app/video/frames.py` | `ffprobe` metadata, `ffmpeg` scene-change detection + `fps=...:round=up` uniform extraction (`<= 40` Watch / `<= 12` Deep frames), pacing math, deterministic `<= 6` `hero-XX.webp` thumbnail exporter, and 0–10 s hook microscope metrics. |
| `services/jarvis-core/app/video/service.py` | `VideoMemoryService` (`Skim`/`Watch`/`Deep`), generated Pydantic `WatchNote` validator (R20), owner-vault writer + `transcript.md`, `video_id` dedupe (`## Angle: <intent>`), SQLite `video_url` capture queue (`VideoQueue`), selective `import_takeout(path, include_ids)`, and caller-scoped timestamped `recall()`. |
| `services/jarvis-core/app/video/routes.py` | FastAPI `APIRouter(prefix="/v1/jarvis/video", tags=["video"])` + `register(app)` hook auto-mounted by `launcher.build_app`: owner-only `/capture`, `/queue`, `/watch`, `/takeout` (HTTP `403` for visitors) and caller-scoped `/recall`. |
| `services/jarvis-core/app/video/__init__.py` | Public package exports. |
| `services/jarvis-core/tests/test_video_memory.py` | 12 offline tests covering VTT/SRT rolling dedupe, R25 zero-upload network mock, captions/local Whisper precedence, `Skim`/`Watch`/`Deep` with real `ffmpeg testsrc`, `WatchNote` schema validation, `video_id` angle dedupe, queue + selective Takeout import, 10-question timestamped recall eval, and HTTP + SQLite public-index privacy isolation. |

## Verification

```text
# Offline video memory suite
pytest services/jarvis-core/tests/test_video_memory.py -v
-> 12 passed in 53.44s

# Full jarvis-core regression suite
pytest services/jarvis-core/tests -q
-> 135 passed in 83.69s (123 existing + 12 new)

# Privacy scan on result doc
node scripts/privacy-scan.mjs docs/results/SDT-JRV-011.md
-> PASS, 1 file(s) scanned, 0 findings, 0 allowlisted
```

Note on scanning `services/jarvis-core/app/video/*.py` and `test_video_memory.py`: zero local paths, emails, phone numbers, API keys, PEM headers, or canaries; only the expected SecondBrain inbox folder constant used by the vault writer (matching `app/memory/notes.py`).
