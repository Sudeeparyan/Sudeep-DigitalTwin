# Task Brief — `SDT-WLD-003`: School → Amrita → NCI → Industry/FDE districts

- **Task ID:** `SDT-WLD-003` · **Milestone:** `SDT-M4` · **Agent:** `claude`
- **Depends:** `SDT-DATA-002`, `SDT-BLD-002`
- **Touches:** `apps/world/src/world/zones/CareerOdyssey.tsx`, `docs/results/SDT-WLD-003.md`
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Career Odyssey connected sky-districts (Sri Chaitanya -> Amrita -> NCI Dublin -> Industry/FDE) from biography bundle with touch/keyboard kiosks.

## Requirements & Implementation Notes

School → Amrita → NCI → Industry/FDE districts. **Done when:** every milestone interactive by touch and keyboard.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-WLD-003.md` records exact commands and real outputs using repo-relative paths only.
