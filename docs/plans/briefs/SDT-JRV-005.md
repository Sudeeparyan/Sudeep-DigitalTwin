# Task Brief — `SDT-JRV-005`: Push-to-talk voice (engine from SDT-RES-008), streaming replies, avatar lip-sync, audio-description mode (F-15

- **Task ID:** `SDT-JRV-005` · **Milestone:** `SDT-M6` · **Agent:** `claude`
- **Depends:** `SDT-JRV-003`, `SDT-MOB-001`, `SDT-RES-008`
- **Touches:** `apps/world/src/hud/JarvisSpatialHud.tsx`, `services/jarvis-core/app/ws`, `docs/results/SDT-JRV-005.md`
- **Design:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../02-AVATAR-AND-AI-ROBOT-CREW.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Implement push-to-talk WebSocket `/v1/jarvis/ws` voice/viseme stream + `JarvisSpatialHud.tsx` driving VRM lip-sync expressions + audio-description mode (`F-15`, `Q14`).

## Requirements & Implementation Notes

Push-to-talk voice (engine from `SDT-RES-008`), streaming replies, avatar lip-sync, audio-description mode (F-15). **Done when:** end-to-end voice works; public rate limits enforced.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-JRV-005.md` records exact commands and real outputs using repo-relative paths only.
