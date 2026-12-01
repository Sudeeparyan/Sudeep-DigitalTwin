# Task Brief — `SDT-UI-006`: UI quality gate (F-13, F-34, F-35, F-38)

- **Task ID:** `SDT-UI-006` · **Milestone:** `SDT-M5` · **Agent:** `sonnet`
- **Depends:** `SDT-UI-002`
- **Touches:** `apps/world/DESIGN.md`, `apps/world/src/hud/theme`, `.github/workflows/ui-quality.yml`, `docs/results/SDT-UI-006.md`
- **Design:** [12-TOP-FEATURES-HARVEST.md](../12-TOP-FEATURES-HARVEST.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Author `apps/world/DESIGN.md`, theme tokens, anti-slop heuristic scan + Playwright `axe-core` WCAG gate + `.github/workflows/ui-quality.yml`, proving planted slop & a11y errors fail.

## Requirements & Implementation Notes

UI quality gate (F-13, F-34, F-35, F-38): `impeccable` detector + modern-web-guidance scan + axe-core on HUD and `/portfolio`. **Done when:** CI fails on a planted slop pattern and a planted a11y error; the current HUD passes.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-UI-006.md` records exact commands and real outputs using repo-relative paths only.
