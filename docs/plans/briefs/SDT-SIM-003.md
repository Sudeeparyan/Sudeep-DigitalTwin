# Task Brief — `SDT-SIM-003`: Council mode across router tiers (F-60) + seeded runs (F-61) + machine.events.json export (F-62, ADR-012)

- **Task ID:** `SDT-SIM-003` · **Milestone:** `SDT-M2` · **Agent:** `claude`
- **Depends:** `SDT-SIM-002`
- **Touches:** `services/jarvis-core/app/simulation/council`, `docs/results/SDT-SIM-003.md`
- **Design:** [08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](../08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement multi-tier Council mode + seeded deterministic runs + `sdt.machine-events/1` (`machine.events.json`) exporter (`ADR-012`).

## Requirements & Implementation Notes

Council mode across router tiers (F-60) + seeded runs (F-61) + `machine.events.json` export (F-62, ADR-012). **Done when:** a council run on fixtures returns ranked answers + chairman synthesis; the same seed gives an identical events file.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-SIM-003.md` records exact commands and real outputs using repo-relative paths only.
