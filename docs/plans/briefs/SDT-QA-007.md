# Task Brief — `SDT-QA-007`: Video privacy guard tests (R25)

- **Task ID:** `SDT-QA-007` · **Milestone:** `SDT-M4` · **Agent:** `sonnet`
- **Depends:** `SDT-JRV-011`, `SDT-GEN-004`
- **Touches:** `services/jarvis-core/tests/test_video_privacy.py`, `tools/brag-studio/tests`, `docs/results/SDT-QA-007.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement R25 video privacy guard tests (`services/jarvis-core/tests/test_video_privacy.py`, `tools/brag-studio/tests/`).

## Requirements & Implementation Notes

Video privacy guard tests (R25). **Done when:** no-upload-without-flag, fork / private refusal, planted secret caught by gate 1 or 2, and poster size cap are all green in CI.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-QA-007.md` records exact commands and real outputs using repo-relative paths only.
