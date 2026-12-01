# Task Brief — `SDT-WLD-005`: Skill Forge constellation + Future Horizon goals

- **Task ID:** `SDT-WLD-005` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-DATA-002`
- **Touches:** `apps/world/src/world/zones/SkillForge.tsx`, `apps/world/src/world/zones/FutureHorizon.tsx`, `docs/results/SDT-WLD-005.md`
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Skill Forge constellation + Future Horizon 6m/1y/3y goal monuments driven by pure-domain XP/streak modules (R13).

## Requirements & Implementation Notes

Skill Forge constellation + Future Horizon goals. **Done when:** pure-domain XP drives deterministic visuals.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-005.md` records exact commands and real outputs using repo-relative paths only.
