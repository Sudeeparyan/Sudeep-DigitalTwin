# Task Brief — `SDT-SIM-001`: Decision & Mistake Ledger service + Pre-Mortem Mistake Shield (finds analogous past mistakes, enforces rule_fo

- **Task ID:** `SDT-SIM-001` · **Milestone:** `SDT-M2` · **Agent:** `claude`
- **Depends:** `SDT-JRV-002`
- **Touches:** `services/jarvis-core/app/ledger`, `docs/results/SDT-SIM-001.md`
- **Design:** [08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](../08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build SQLite + Vault-backed Decision & Mistake Ledger (`decision-ledger` contract) and Pre-Mortem Mistake Shield with weighted tag/BM25/anti-pattern matching citing `rule_for_next_time`, scoring >= 9/10 on planted repeat-mistake scenarios.

## Requirements & Implementation Notes

Decision & Mistake Ledger service + **Pre-Mortem Mistake Shield** (finds analogous past mistakes, enforces `rule_for_next_time`). **Done when:** ≥ 9/10 planted repeat-mistake scenarios flagged with cited ledger entries.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-SIM-001.md` records exact commands and real outputs using repo-relative paths only.
