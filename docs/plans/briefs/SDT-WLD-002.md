# Task Brief — `SDT-WLD-002`: Command Nexus with live dashboards and robot desks

- **Task ID:** `SDT-WLD-002` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-AVT-002`, `SDT-BLD-002`
- **Touches:** `apps/world/src/world/zones/CommandNexus.tsx`, `docs/results/SDT-WLD-002.md`
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Upgrade Command Nexus with live 3D holographic dashboards, animated robot stations, kit geometry, and portal rings (< 90 draw calls).

## Requirements & Implementation Notes

Command Nexus with live dashboards and robot desks. **Done when:** < 90 draw calls at all viewports.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-002.md` records exact commands and real outputs using repo-relative paths only.
