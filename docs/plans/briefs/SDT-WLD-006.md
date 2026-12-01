# Task Brief — `SDT-WLD-006`: 3D Chrono-Mirror (public demo sandbox)

- **Task ID:** `SDT-WLD-006` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-SIM-002`, `SDT-WLD-002`
- **Touches:** `apps/world/src/world/zones/ChronoMirrorChamber.tsx`, `docs/results/SDT-WLD-006.md`
- **Design:** [08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](../08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build 3D Chrono-Mirror Chamber visualizing 3 counterfactual walkways from `machine.events.json` in public demo mode (< 100 draw calls, zero private leaks).

## Requirements & Implementation Notes

3D Chrono-Mirror (public demo sandbox). **Done when:** < 100 draw calls; privacy scan finds no private simulation data.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-006.md` records exact commands and real outputs using repo-relative paths only.
