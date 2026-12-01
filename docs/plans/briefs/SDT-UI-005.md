# Task Brief — `SDT-UI-005`: Workforce HUD (F-16, F-80)

- **Task ID:** `SDT-UI-005` · **Milestone:** `SDT-M6` · **Agent:** `sonnet`
- **Depends:** `SDT-JRV-007`
- **Touches:** `apps/world/src/hud/Workforce`, `docs/results/SDT-UI-005.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Workforce HUD (13-robot org chart, fuel-ring budgets, leaderboard, Approval Tray, Friday Improvement Report) verified at 3 viewports.

## Requirements & Implementation Notes

Workforce HUD (F-16, F-80): org chart, budgets, leaderboard, approval tray, Improvement Report. **Done when:** E2E at 3 viewports; approving a fixture item updates the tray.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-UI-005.md` records exact commands and real outputs using repo-relative paths only.
