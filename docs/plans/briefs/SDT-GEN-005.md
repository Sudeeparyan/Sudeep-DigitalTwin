# Task Brief — `SDT-GEN-005`: First 13 trailers: 12 flagship labs + SDT-M1 world brag (after Q3)

- **Task ID:** `SDT-GEN-005` · **Milestone:** `SDT-M4` · **Agent:** `sonnet`
- **Depends:** `SDT-GEN-004`
- **Touches:** `apps/world/public/trailers`, `docs/results/SDT-GEN-005.md`
- **Design:** [14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Generate first 13 flagship + SDT-M1 trailers via Brag Studio and commit validated `apps/world/public/trailers/trailers.json` + 13 WebP posters (<= 120 KB each) + `licences.json`.

## Requirements & Implementation Notes

First trailers: the 12 flagship labs + the `SDT-M1` world brag. **Done when:** 13 items in the approval tray; approved ones have posters + `trailers.json` committed and MP4s on the release.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-GEN-005.md` records exact commands and real outputs using repo-relative paths only.
