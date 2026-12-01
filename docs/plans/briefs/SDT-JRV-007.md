# Task Brief — `SDT-JRV-007`: Operator agents (F-50–F-53)

- **Task ID:** `SDT-JRV-007` · **Milestone:** `SDT-M6` · **Agent:** `claude`
- **Depends:** `SDT-JRV-004`
- **Touches:** `services/jarvis-core/app/agents`, `docs/results/SDT-JRV-007.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement 6 Operator Agents (Career-Scout, Radar-Owl, Studio-Cam, Founder Board, Repo-Gardener, Sentinel) with per-agent budgets, allowlisted MCP tools, outbound PII scrubber, and Approval Tray API.

## Requirements & Implementation Notes

Operator agents (F-50–F-53): Career-Scout, Radar-Owl, Studio-Cam, Founder Board, Repo-Gardener, Sentinel; per-agent budget; allowlisted MCP tool belt (F-44); PII filter before cloud tiers (F-86); approval tray API; "never sends" rule. **Done when:** each agent runs its morning job on fixtures; a send or post without approval is blocked in tests.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-007.md` records exact commands and real outputs using repo-relative paths only.
