# Task Brief — `SDT-WLD-007`: Agent Office floor (F-05, F-32)

- **Task ID:** `SDT-WLD-007` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-AVT-003`, `SDT-WLD-002`
- **Touches:** `apps/world/src/world/zones/AgentOffice.tsx`, `docs/results/SDT-WLD-007.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Agent Office floor (Builder deck + Operator floor, Robot Factory robots, gliding packets, Approval Desk, Skill Wall from `wallTiles()`), < 90 draw calls, generic public states.

## Requirements & Implementation Notes

Agent Office floor (F-05, F-32): Builder deck + Operator floor, work packets between desks, approval desk, intention cards. **Done when:** a board + telemetry fixture drives the desks; < 90 draw calls; public mode shows generic states only.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-007.md` records exact commands and real outputs using repo-relative paths only.
