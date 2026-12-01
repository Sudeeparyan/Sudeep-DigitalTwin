# Task Brief — `SDT-UI-002`: 2D /portfolio route from the same bundles

- **Task ID:** `SDT-UI-002` · **Milestone:** `SDT-M2` · **Agent:** `sonnet`
- **Depends:** `SDT-WLD-001`, `SDT-DATA-002`, `SDT-REPO-001`
- **Touches:** `apps/world/src/portfolio2d`, `docs/results/SDT-UI-002.md`
- **Design:** [03-MOBILE-CONTROLS-AND-HUD.md](../03-MOBILE-CONTROLS-AND-HUD.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build `/portfolio` (`#portfolio`) 2D accessible route from `@sdt/world-data` biography, synced repos, and curation; verify data parity and 0px horizontal overflow at 390px.

## Requirements & Implementation Notes

2D `/portfolio` route from the same bundles. **Done when:** data-parity test; no sideways scroll at 390 px.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-UI-002.md` records exact commands and real outputs using repo-relative paths only.
