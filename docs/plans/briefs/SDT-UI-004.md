# Task Brief — `SDT-UI-004`: Minimap + fast-travel map

- **Task ID:** `SDT-UI-004` · **Milestone:** `SDT-M5` · **Agent:** `sonnet`
- **Depends:** `SDT-MOB-001`
- **Touches:** `apps/world/src/hud/Minimap.tsx`, `apps/world/src/hud/WorldMapModal.tsx`, `docs/results/SDT-UI-004.md`
- **Design:** [03-MOBILE-CONTROLS-AND-HUD.md](../03-MOBILE-CONTROLS-AND-HUD.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build live Radar Minimap + World Map fast-travel modal (`M` key + tap) teleporting across zones and labs.

## Requirements & Implementation Notes

Minimap + fast-travel map. **Done when:** `M` key + tap E2E pass.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-UI-004.md` records exact commands and real outputs using repo-relative paths only.
