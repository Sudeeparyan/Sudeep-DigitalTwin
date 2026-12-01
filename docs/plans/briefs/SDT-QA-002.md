# Task Brief — `SDT-QA-002`: Multi-touch and swipe regression suite

- **Task ID:** `SDT-QA-002` · **Milestone:** `SDT-M5` · **Agent:** `sonnet`
- **Depends:** `SDT-MOB-002`
- **Touches:** `apps/world/scripts/e2e-mobile.mjs`, `docs/results/SDT-QA-002.md`
- **Design:** [03-MOBILE-CONTROLS-AND-HUD.md](../03-MOBILE-CONTROLS-AND-HUD.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Playwright multi-touch + swipe regression suite `apps/world/scripts/e2e-mobile.mjs` at 390x844 and 844x390.

## Requirements & Implementation Notes

Multi-touch and swipe regression suite. **Done when:** green at both phone viewports.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-QA-002.md` records exact commands and real outputs using repo-relative paths only.
