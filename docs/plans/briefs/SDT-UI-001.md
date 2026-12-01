# Task Brief — `SDT-UI-001`: Twin chat + Simulation panel + one-tap Capture (3D HUD and 2D)

- **Task ID:** `SDT-UI-001` · **Milestone:** `SDT-M2` · **Agent:** `sonnet`
- **Depends:** `SDT-WLD-001`, `SDT-JRV-003`
- **Touches:** `apps/world/src/hud/twin`, `docs/results/SDT-UI-001.md`
- **Design:** [03-MOBILE-CONTROLS-AND-HUD.md](../03-MOBILE-CONTROLS-AND-HUD.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Twin Chat + 3-Branch Simulation Panel + One-Tap Capture overlay in `apps/world/src/hud/twin/` connecting to `/v1/jarvis/*` with interactive offline demo mode; verify at 3 viewports.

## Requirements & Implementation Notes

Twin chat + Simulation panel + one-tap Capture (3D HUD and 2D). **Done when:** E2E at 3 viewports.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-UI-001.md` records exact commands and real outputs using repo-relative paths only.
