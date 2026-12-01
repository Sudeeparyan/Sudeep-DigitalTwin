# Task Brief — `SDT-JRV-008`: Improvement loop v1 (13 §5, ADR-011)

- **Task ID:** `SDT-JRV-008` · **Milestone:** `SDT-M6` · **Agent:** `claude`
- **Depends:** `SDT-JRV-007`, `SDT-RES-009`
- **Touches:** `services/jarvis-core/app/improve`, `docs/results/SDT-JRV-008.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement Safe Self-Improvement Loop v1 (`harness-registry`, 80/20 hold-out evaluator, two-metric gate, 24h auto-rollback, immutable safety guardrails, Friday report).

## Requirements & Implementation Notes

Improvement loop v1 ([13 §5](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), ADR-011): harness registry, gate, owner tray for gated kinds, 24 h auto-rollback, Friday report. **Done when:** on fixtures a better prompt is adopted, a worse one rejected, and a regression rolled back.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-008.md` records exact commands and real outputs using repo-relative paths only.
