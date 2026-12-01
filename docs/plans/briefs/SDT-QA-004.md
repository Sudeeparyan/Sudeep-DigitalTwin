# Task Brief — `SDT-QA-004`: Full regression

- **Task ID:** `SDT-QA-004` · **Milestone:** `SDT-M7` · **Agent:** `sonnet`
- **Depends:** `SDT-MOB-003`
- **Touches:** `apps/world/tests/e2e-world.spec.ts`, `docs/results/SDT-QA-004.md`
- **Design:** [00-MASTER-ARCHITECTURE.md](../00-MASTER-ARCHITECTURE.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build `apps/world/tests/e2e-world.spec.ts` full regression across all 6 zones, labs, runner, privacy airlock, `/portfolio`, `/hub`, 3 viewports, < 100 draw calls, 60/60 capture, and 0 errors.

## Requirements & Implementation Notes

Full regression: all zones, 3 viewports, < 100 draw calls, 60/60 deterministic capture. **Done when:** green with zero console errors.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-QA-004.md` records exact commands and real outputs using repo-relative paths only.
