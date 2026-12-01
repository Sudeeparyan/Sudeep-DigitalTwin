# Task Brief — `SDT-WLD-004`: All repos floating by group (11 §7) + Lite Lab for every repo from its code graph + the 12 flagship machine ro

- **Task ID:** `SDT-WLD-004` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-REPO-001`, `SDT-REPO-002`, `SDT-WLD-008`
- **Touches:** `apps/world/src/world/zones/RepoArchipelago.tsx`, `apps/world/src/world/diorama`, `docs/results/SDT-WLD-004.md`
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Floating GitHub Sky-Archipelago with all synced repos by group, enterable Lite Lab diorama per repo from repo-graphs, 12 flagship room links, crisp labels (< 95 draw calls).

## Requirements & Implementation Notes

All repos floating by group ([11 §7](docs/plans/11-GITHUB-REPO-INVENTORY.md)) + **Lite Lab for every repo** from its code graph + the 12 flagship machine rooms ([11 §6](docs/plans/11-GITHUB-REPO-INVENTORY.md), Q3) + crisp labels (F-37). **Done when:** < 95 draw calls with all islands; any repo enterable.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-004.md` records exact commands and real outputs using repo-relative paths only.
