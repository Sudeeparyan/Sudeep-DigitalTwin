# Task Brief — `SDT-REPO-002`: Code graph + How this repo works wall map for every public original (F-14, F-42)

- **Task ID:** `SDT-REPO-002` · **Milestone:** `SDT-M3` · **Agent:** `gemini`
- **Depends:** `SDT-RES-007`, `SDT-REPO-001`
- **Touches:** `scripts/repo-graphs`, `packages/world-data/repo-graphs`, `docs/results/SDT-REPO-002.md`
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R0–R26 (especially R13 pure logic, R14 `< 100` draw calls, R15 Sudeep sole human, R16/R21 zero leak, R20 schema-first)

## Goal

Generate deterministic `sdt.repo-graph/1` code graphs + wall maps for all 97 public original repos (summary-only for forks), schema-valid and byte-identical across 2 runs.

## Requirements & Implementation Notes

Code graph + *How this repo works* wall map for every public original (F-14, F-42); summary only for forks. **Done when:** every original has a graph file under the size cap; two runs give identical output.

## Done when

- All deliverables inside `touches` are implemented cleanly without touching unrelated files (`R3`).
- Automated tests, contract checks, and `node scripts/privacy-scan.mjs` pass cleanly on touched paths (plus `npm run -w @sdt/world verify` / `shots` for UI/3D work or `uv run pytest -q` for backend work).
- `docs/results/SDT-REPO-002.md` records exact commands and real outputs using repo-relative paths only.
