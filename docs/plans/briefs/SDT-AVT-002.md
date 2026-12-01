# Task Brief — `SDT-AVT-002`: Robot crew runtime driven by board + OpenJarvis telemetry

- **Task ID:** `SDT-AVT-002` · **Milestone:** `SDT-M3` · **Agent:** `claude`
- **Depends:** `SDT-BLD-001`
- **Touches:** `apps/world/src/world/agents`, `docs/results/SDT-AVT-002.md`
- **Design:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../02-AVATAR-AND-AI-ROBOT-CREW.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Robot Crew Runtime loading the 5 hero `.glb` rigs driven by `agent-telemetry` status colors (public mode hides private task notes).

## Requirements & Implementation Notes

Robot crew runtime driven by board + OpenJarvis telemetry; public mode shows generic states only. **Done when:** state → animation tests; no private task titles in public mode.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-AVT-002.md` records exact commands and real outputs using repo-relative paths only.
