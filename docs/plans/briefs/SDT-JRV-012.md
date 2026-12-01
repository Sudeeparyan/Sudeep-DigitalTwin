# Task Brief — `SDT-JRV-012`: Reel-Scout + Studio-Cam video jobs, Hook Library, self-watch loop (14 §6-7)

- **Task ID:** `SDT-JRV-012` · **Milestone:** `SDT-M6` · **Agent:** `claude`
- **Depends:** `SDT-JRV-007`, `SDT-JRV-011`, `SDT-GEN-004`
- **Touches:** `services/jarvis-core/app/agents/reel_scout`, `services/jarvis-core/app/agents/studio`, `docs/results/SDT-JRV-012.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement Reel-Scout 01:00 skim job, Studio-Cam brag job, Hook Library, self-watch loop, and approval-tray enforcement in `services/jarvis-core/app/agents/{reel_scout,studio}/`.

## Requirements & Implementation Notes

Reel-Scout schedule, Studio-Cam Brag Studio job, Hook Library, self-watch loop, approval-tray items, budgets ([14 §6–7](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)). **Done when:** on fixtures a queued URL becomes a note before the briefing; a release event becomes a tray item; publishing without approval is blocked.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-012.md` records exact commands and real outputs using repo-relative paths only.
