# Task Brief — `SDT-JRV-011`: Video Memory service: watch pipeline, local-first transcription, vault notes, timestamped recall (14 §4)

- **Task ID:** `SDT-JRV-011` · **Milestone:** `SDT-M2` · **Agent:** `claude`
- **Depends:** `SDT-JRV-002`, `SDT-DATA-004`, `SDT-RES-010`
- **Touches:** `services/jarvis-core/app/video`, `docs/results/SDT-JRV-011.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement Video Memory Service (`services/jarvis-core/app/video/`): captions-first + local Whisper + strict cloud gate, Skim/Watch/Deep, vault writer, video_id dedupe, Takeout selective import, timestamped recall eval.

## Requirements & Implementation Notes

**Video Memory service** ([14 §4](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)): ported `claude-watch` pipeline (credited), `Transcriber` (captions → local Whisper → cloud only per-video flag + budget), Skim / Watch / Deep, queue + capture type `video_url`, vault writer, owner-index chunks with timestamps, dedupe by video ID, optional Takeout import. **Done when:** offline pytest (VTT fixtures + `ffmpeg testsrc` clips) writes valid notes; 10-question recall eval cites correct timestamps; a network-mock test proves no audio upload without the flag; the public index cannot return a watch note.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-011.md` records exact commands and real outputs using repo-relative paths only.
