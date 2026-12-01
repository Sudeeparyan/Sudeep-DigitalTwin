# Task Brief — `SDT-BLD-001`: 5 robot rigs with state animations

- **Task ID:** `SDT-BLD-001` · **Milestone:** `SDT-M3` · **Agent:** `gemini`
- **Depends:** `SDT-IMG-001`
- **Touches:** `apps/world/tools/blender/robots`, `apps/world/public/avatars/robots`, `docs/results/SDT-BLD-001.md`
- **Design:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../02-AVATAR-AND-AI-ROBOT-CREW.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build 5 stylized non-human hero robot `.glb` rigs (`jarvis-prime`, `librarian-l5`, `opus-01`, `gemini-scout`, `sonnet-unit`) with state animations + Blender `.py` builders + validator + `licences.json`.

## Requirements & Implementation Notes

5 robot rigs with state animations. **Done when:** validator passes (tris, bones, licence).

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-BLD-001.md` records exact commands and real outputs using repo-relative paths only.
