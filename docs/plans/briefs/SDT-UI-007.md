# Task Brief — `SDT-UI-007`: Memory Cinema (owner) + Learning Log (public) panels (14 §4.5)

- **Task ID:** `SDT-UI-007` · **Milestone:** `SDT-M6` · **Agent:** `sonnet`
- **Depends:** `SDT-JRV-011`, `SDT-UI-001`
- **Touches:** `apps/world/src/hud/memory-cinema`, `docs/results/SDT-UI-007.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Build Memory Cinema (owner) + Learning Log (public promoted-only) panels in `apps/world/src/hud/memory-cinema/`, verified at 3 viewports.

## Requirements & Implementation Notes

Memory Cinema (owner) + Learning Log (public, promoted items only) panels, 3D HUD and 2D. **Done when:** E2E at 3 viewports; visitor mode shows promoted items only.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-UI-007.md` records exact commands and real outputs using repo-relative paths only.
