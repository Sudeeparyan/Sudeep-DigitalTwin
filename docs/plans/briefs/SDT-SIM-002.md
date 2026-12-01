# Task Brief — `SDT-SIM-002`: 3-agent scenario simulator, 5 modes, prediction receipts, weekly Brier calibration (ADR-008)

- **Task ID:** `SDT-SIM-002` · **Milestone:** `SDT-M2` · **Agent:** `claude`
- **Depends:** `SDT-SIM-001`
- **Touches:** `services/jarvis-core/app/simulation`, `docs/results/SDT-SIM-002.md`
- **Design:** [08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](../08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build 3-branch Scenario Simulator (Conservative, Base, Moonshot) across 5 modes consulting Mistake Shield, emitting `prediction-receipt` records, computing weekly Brier scores, and serving `/v1/jarvis/simulate/*`.

## Requirements & Implementation Notes

3-agent scenario simulator, 5 modes, prediction receipts, weekly Brier calibration (ADR-008). **Done when:** 3 distinct branches with assumptions & risks; receipts stored; Brier score computed on fixtures.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-SIM-002.md` records exact commands and real outputs using repo-relative paths only.
