# Task Brief — `SDT-AVT-001`: Build the chosen likeness pipeline

- **Task ID:** `SDT-AVT-001` · **Milestone:** `SDT-M3` · **Agent:** `claude`
- **Depends:** `SDT-IMG-001`, `SDT-WLD-001`
- **Touches:** `apps/world/tools/blender/sudeep`, `apps/world/public/avatars/sudeep.vrm`, `apps/world/src/world/protagonist`, `docs/results/SDT-AVT-001.md`
- **Design:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../02-AVATAR-AND-AI-ROBOT-CREW.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Pipeline B+E Blender `.py` scripts (`fit_photos.py`, `build_sudeep_blender.py`) + VRM 1.0 compiler generating `sudeep.vrm` (LOD0/Standard/LOD1 budgets, 22 humanoid bones, all 18 VRM expressions) + `src/world/protagonist/` runtime + `licences.json`.

## Requirements & Implementation Notes

Build the chosen likeness pipeline; VRM rig; motions; LOD tiers. **Done when:** crossfade test; budgets met; owner likeness sign-off.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-AVT-001.md` records exact commands and real outputs using repo-relative paths only.
