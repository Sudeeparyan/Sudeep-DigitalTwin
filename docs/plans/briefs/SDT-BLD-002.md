# Task Brief — `SDT-BLD-002`: Modular zone kits with baked atlases

- **Task ID:** `SDT-BLD-002` · **Milestone:** `SDT-M3` · **Agent:** `gemini`
- **Depends:** `SDT-WLD-001`
- **Touches:** `apps/world/tools/blender/kits`, `apps/world/public/models/kits`, `docs/results/SDT-BLD-002.md`
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build modular architectural zone kit `.glb` assets (`nexus-kit`, `odyssey-kit`, `forge-kit`, `vault-kit`, `archipelago-kit`) + Blender `.py` builders + atlas + validator + `licences.json`.

## Requirements & Implementation Notes

Modular zone kits with baked atlases. **Done when:** budgets + `licences.json` pass.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-BLD-002.md` records exact commands and real outputs using repo-relative paths only.
