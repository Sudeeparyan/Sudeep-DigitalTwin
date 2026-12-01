# Task Brief — `SDT-JRV-003`: Dual persona (Twin + Co-Pilot) calibrated from owner samples (Q4)

- **Task ID:** `SDT-JRV-003` · **Milestone:** `SDT-M2` · **Agent:** `claude`
- **Depends:** `SDT-JRV-002`
- **Touches:** `services/jarvis-core/app/persona`, `docs/results/SDT-JRV-003.md`
- **Design:** [04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md](../04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement Dual Persona Engine (`twin` mode mirroring Sudeep + `copilot` mode acting as Jarvis strategist), `/v1/jarvis/persona/*` routes, visitor guardrails, and 10-prompt blind rubric >= 4/5.

## Requirements & Implementation Notes

Dual persona (Twin + Co-Pilot) calibrated from owner samples (Q4). **Done when:** owner rates ≥ 4/5 on 10 blind samples.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-003.md` records exact commands and real outputs using repo-relative paths only.
