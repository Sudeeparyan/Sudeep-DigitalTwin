# Task Brief — `SDT-QA-006`: Guardrail tests for the improvement loop

- **Task ID:** `SDT-QA-006` · **Milestone:** `SDT-M7` · **Agent:** `sonnet`
- **Depends:** `SDT-JRV-008`
- **Touches:** `services/jarvis-core/tests/test_improve_guardrails.py`, `docs/results/SDT-QA-006.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Write `services/jarvis-core/tests/test_improve_guardrails.py` testing immutable privacy/budget/rules/publishing protections and hold-out leakage detection.

## Requirements & Implementation Notes

Guardrail tests for the improvement loop: proposals touching privacy, budgets, rules or publishing are refused; hold-out leakage is detected. **Done when:** all guardrail cases are green.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-QA-006.md` records exact commands and real outputs using repo-relative paths only.
