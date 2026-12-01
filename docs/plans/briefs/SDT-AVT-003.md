# Task Brief — `SDT-AVT-003`: Robot Factory runtime

- **Task ID:** `SDT-AVT-003` · **Milestone:** `SDT-M3` · **Agent:** `claude`
- **Depends:** `SDT-BLD-003`, `SDT-AVT-002`
- **Touches:** `apps/world/src/world/agents/factory`, `docs/results/SDT-AVT-003.md`
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Robot Factory runtime (`agents.yaml` for 13 roster robots + deterministic hash recipe + `InstancedMesh` + level trims), proving 50 random IDs render at <= 1 extra draw call per part slot.

## Requirements & Implementation Notes

Robot Factory runtime: `agents.yaml` recipes, hash recipe for unknown agents, instancing, level trims. **Done when:** 50 random agent IDs give 50 stable, distinct robots at ≤ 1 extra draw call each.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-AVT-003.md` records exact commands and real outputs using repo-relative paths only.
