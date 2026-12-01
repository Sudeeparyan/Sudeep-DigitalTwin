# Task Brief — `SDT-IMG-001`: Avatar turnaround + concept boards for the 12-robot roster (13 §3.1)

- **Task ID:** `SDT-IMG-001` · **Milestone:** `SDT-M2` · **Agent:** `gemini`
- **Depends:** `SDT-OWN-001`, `SDT-RES-005`
- **Touches:** `apps/world/tools/art-direction`, `docs/results/SDT-IMG-001.md`
- **Design:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../02-AVATAR-AND-AI-ROBOT-CREW.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Generate SVG/PNG protagonist turnaround (stylized GTA-realism per Q1 default) and 13-robot concept cards + `palette.json` + `licences.json`.

## Requirements & Implementation Notes

Avatar turnaround + concept boards for the 12-robot roster ([13 §3.1](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)). **Done when:** owner approves (Q1, Q9).

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-IMG-001.md` records exact commands and real outputs using repo-relative paths only.
