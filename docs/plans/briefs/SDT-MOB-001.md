# Task Brief — `SDT-MOB-001`: PUBG / Free Fire free-roam controls (03 §2)

- **Task ID:** `SDT-MOB-001` · **Milestone:** `SDT-M5` · **Agent:** `claude`
- **Depends:** `SDT-WLD-002`
- **Touches:** `apps/world/src/core/mobileControls.ts`, `apps/world/src/hud/MobileTouchHud.tsx`, `docs/results/SDT-MOB-001.md`
- **Design:** [03-MOBILE-CONTROLS-AND-HUD.md](../03-MOBILE-CONTROLS-AND-HUD.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement PUBG/Free-Fire free-roam touch controls (floating left stick + sprint-lock, right camera look + gyro toggle, thumb-arc action buttons) passing simultaneous 3-touch CDP test at 390x844 and 844x390.

## Requirements & Implementation Notes

PUBG / Free Fire free-roam controls ([03 §2](docs/plans/03-MOBILE-CONTROLS-AND-HUD.md)). **Done when:** stick + camera drag + jump at the same time pass at `390×844` and `844×390`.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-MOB-001.md` records exact commands and real outputs using repo-relative paths only.
