# Task Brief — `SDT-RES-009`: Self-improvement stack spike (13 §5)

- **Task ID:** `SDT-RES-009` · **Milestone:** `SDT-M2` · **Agent:** `gemini`
- **Depends:** `SDT-GEN-001`
- **Touches:** `docs/research/RES-009-self-improvement.md`, `docs/results/SDT-RES-009.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Evaluate Harness^2, OpenJarvis optimizer, AgentPilot, agent-lightning, Soup on fit/cost/licence/hardware + run Harness^2 dry benchmark on `evals/`.

## Requirements & Implementation Notes

Self-improvement stack spike ([13 §5](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)): Harness², OpenJarvis skill optimisation, AgentPilot, agent-lightning, Soup; what runs on owner hardware. **Done when:** each scored on fit, cost, licence, hardware; v1 pick with a dry run on one eval suite.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-RES-009.md` records exact commands and real outputs using repo-relative paths only.
