# Task Brief — `SDT-MOB-003`: Capacitor 7 iOS/Android

- **Task ID:** `SDT-MOB-003` · **Milestone:** `SDT-M7` · **Agent:** `claude`
- **Depends:** `SDT-MOB-002`, `SDT-PRV-002`
- **Touches:** `apps/mobile`, `docs/results/SDT-MOB-003.md`
- **Design:** [03-MOBILE-CONTROLS-AND-HUD.md](../03-MOBILE-CONTROLS-AND-HUD.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Capacitor 7 iOS/Android project (`apps/mobile/`): haptics, offline SW precache, native passkey asset links, briefing notifications, synced Android project + mobile APK CI workflow.

## Requirements & Implementation Notes

Capacitor 7 iOS/Android: haptics, offline asset cache, passkeys in the app (associated domains / native plugin, verified), briefing notifications. **Done when:** Android debug build boots the world and unlocks a vault.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-MOB-003.md` records exact commands and real outputs using repo-relative paths only.
