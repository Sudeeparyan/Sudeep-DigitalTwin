# Task Brief — `SDT-UI-003`: Repo search, cluster filter, inspector

- **Task ID:** `SDT-UI-003` · **Milestone:** `SDT-M4` · **Agent:** `sonnet`
- **Depends:** `SDT-WLD-004`
- **Touches:** `apps/world/src/hud/RepoExplorer`, `docs/results/SDT-UI-003.md`
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Repo Explorer HUD (< 16 ms search over 250+ repos, cluster/language filters, graph inspector, teleport to island) verified at 390px.

## Requirements & Implementation Notes

Repo search, cluster filter, inspector. **Done when:** search < 16 ms over 250 repos; 390 px check.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-UI-003.md` records exact commands and real outputs using repo-relative paths only.
