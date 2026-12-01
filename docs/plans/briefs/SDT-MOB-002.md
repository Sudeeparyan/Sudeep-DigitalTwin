# Task Brief — `SDT-MOB-002`: Temple Run pathway mode

- **Task ID:** `SDT-MOB-002` · **Milestone:** `SDT-M5` · **Agent:** `claude`
- **Depends:** `SDT-MOB-001`, `SDT-WLD-003`
- **Touches:** `apps/world/src/world/runner`, `apps/world/src/hud/RunnerHud.tsx`, `docs/results/SDT-MOB-002.md`
- **Design:** [03-MOBILE-CONTROLS-AND-HUD.md](../03-MOBILE-CONTROLS-AND-HUD.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement Temple Run 3-lane spline pathway runner connecting zones with pure-domain physics/scoring (`R13`), 4-way swipe + keyboard controls, and `RunnerHud.tsx`.

## Requirements & Implementation Notes

Temple Run pathway mode. **Done when:** spline physics tests + swipe E2E pass.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-MOB-002.md` records exact commands and real outputs using repo-relative paths only.
