# Task Brief — `SDT-JRV-004`: 24/7 Goal-GPS daemon

- **Task ID:** `SDT-JRV-004` · **Milestone:** `SDT-M6` · **Agent:** `claude`
- **Depends:** `SDT-SIM-002`
- **Touches:** `services/jarvis-core/app/daemon`, `docs/results/SDT-JRV-004.md`
- **Design:** [04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md](../04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement 24/7 Goal-GPS daemon (`Europe/Dublin` scheduler, GitHub sync pulse, PARA inbox gardener, goal drift detector, 07:30 morning briefing, Friday Brier check) verified by 7-day simulated clock.

## Requirements & Implementation Notes

24/7 Goal-GPS daemon: GitHub sync, inbox gardening, drift & over-scope detection, morning briefing, Friday calibration. **Done when:** 7-day simulated-clock test catches planted drift.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-004.md` records exact commands and real outputs using repo-relative paths only.
