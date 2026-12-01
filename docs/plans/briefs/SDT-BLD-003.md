# Task Brief — `SDT-BLD-003`: Robot Factory parts kit (13 §3.2, ADR-013)

- **Task ID:** `SDT-BLD-003` · **Milestone:** `SDT-M3` · **Agent:** `gemini`
- **Depends:** `SDT-IMG-001`
- **Touches:** `apps/world/tools/blender/robot-factory`, `apps/world/public/models/robot-factory`, `docs/results/SDT-BLD-003.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Robot Factory modular parts kit (`robot-factory-kit.glb` + manifest: 6 chassis x 6 heads x 4 locomotions x 4 back modules x 12 palettes) + validator <= 4k tris + `licences.json`.

## Requirements & Implementation Notes

Robot Factory parts kit ([13 §3.2](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), ADR-013): 6 chassis × 6 heads × 4 locomotion × 4 back modules, one skeleton per chassis, one atlas. **Done when:** validator passes (≤ 4k tris per assembled robot on Mobile, bones, licence); all 12 roster robots assemble.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-BLD-003.md` records exact commands and real outputs using repo-relative paths only.
