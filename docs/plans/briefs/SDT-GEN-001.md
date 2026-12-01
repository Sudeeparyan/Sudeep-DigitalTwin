# Task Brief — `SDT-GEN-001`: Golden sets

- **Task ID:** `SDT-GEN-001` · **Milestone:** `SDT-M2` · **Agent:** `gemini`
- **Depends:** `SDT-JRV-002`
- **Touches:** `services/jarvis-core/evals`, `docs/results/SDT-GEN-001.md`
- **Design:** [08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](../08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Create golden evaluation datasets (`recall`, `persona`, `mistake_shield`, `simulation_rubric`, `prompt_injection_redteam`) with 80/20 dev/hold-out split and `pytest evals/` runner.

## Requirements & Implementation Notes

Golden sets: recall, persona, mistake recall, simulation rubric, prompt-injection red team. **Done when:** `pytest evals/` runs with documented thresholds.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-GEN-001.md` records exact commands and real outputs using repo-relative paths only.
