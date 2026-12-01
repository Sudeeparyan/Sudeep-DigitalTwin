# Task Brief — `SDT-GEN-003`: Sound pack made with earshot (F-33)

- **Task ID:** `SDT-GEN-003` · **Milestone:** `SDT-M4` · **Agent:** `gemini`
- **Depends:** `SDT-WLD-001`
- **Touches:** `apps/world/public/audio`, `apps/world/tools/audio`, `docs/results/SDT-GEN-003.md`
- **Design:** [12-TOP-FEATURES-HARVEST.md](../12-TOP-FEATURES-HARVEST.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Synthesize & loudness-normalize earshot web audio pack (footsteps, servos, vault doors, portals, UI taps) <= 1.5 MB total + `licences.json`.

## Requirements & Implementation Notes

Sound pack made with `earshot` (F-33): footsteps, servos, vault doors, portals, UI. **Done when:** ≤ 1.5 MB total; every file listed in `licences.json`; loudness normalised.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-GEN-003.md` records exact commands and real outputs using repo-relative paths only.
