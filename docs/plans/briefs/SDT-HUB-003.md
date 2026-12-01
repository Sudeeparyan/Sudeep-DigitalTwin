# Task Brief — `SDT-HUB-003`: Builder agent definitions + Jarvis loadout dispatch with skills use (15 §7)

- **Task ID:** `SDT-HUB-003` · **Milestone:** `SDT-M2` · **Agent:** `claude`
- **Depends:** `SDT-HUB-001`, `SDT-JRV-001`
- **Touches:** `.claude/agents`, `services/jarvis-core/app/agents/loadouts`, `docs/results/SDT-HUB-003.md`
- **Design:** [15-AGENT-HUB.md](../15-AGENT-HUB.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Create `.claude/agents/sonnet-worker.md` & `haiku-worker.md`, implement Jarvis loadout dispatch (`services/jarvis-core/app/agents/loadouts/`), update `agents.json`, rebuild catalog & verify.

## Requirements & Implementation Notes

Builder agent definitions (incl. the missing `sonnet-worker.md`) and Jarvis loadout dispatch with `skills use`. **Done when:** offline test shows a dispatched robot gets exactly its loadout.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-HUB-003.md` records exact commands and real outputs using repo-relative paths only.
