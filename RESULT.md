# RESULT: SDT-RES-007 code-graph engine spike

- **Branch / commit:** `lane/sonnet/SDT-RES-007`, `f90d10d` (one file: `docs/research/RES-007-code-graph.md`)
- **Agent:** `sonnet5` (Claude Sonnet 5.5). Not pushed (the task said "do not push").
- **Done when (from the brief):**
  - Results table 3 engines x 5 repos, real numbers: section 1.3 of the research doc (plus `OpenJarvis` as a 6th, large repo).
  - Recommended engine + export format for `SDT-REPO-002`: section 2.
  - Licence note, nothing from GitNexus enters the repo: section 4.

## Recommendation (5 lines)

1. Engine: `code-review-graph` 2.4.0 (MIT), ADR-010 confirmed. Fast, incremental, 44 languages, parses notebooks.
2. Run it in a throw-away clone with `CRG_DATA_DIR` set; never ship `graph.db` (absolute paths, 407 MB on a 2,200-file repo).
3. Export `sdt.repo-graph/1`: `districts`, `nodes` (with test-shield count `sh`), merged import/call `arcs`, `tests` totals.
4. Caps per repo: 450 nodes, 900 arcs, 128 KB raw / 24 KB gzip (measured max 111 KB / 20 KB); large repos collapse into per-district rubble nodes.
5. Fallback: plain tree-sitter exporter (Jaccard 0.93 to 1.00 on import arcs). `GitNexus` is tool-only and not adopted.

## Key numbers

| | code-review-graph | GitNexus | plain tree-sitter |
|---|---|---|---|
| Install | 2m56s, 334 MB | 1m07s, 1.3 GB | 5.2 s, 18 MB |
| Full index, `AgentMarketPlace` | 7.16 s | 63.1 s | 0.28 s (incl. export) |
| 1-file update, same repo | 1.83 s | 54.1 s | full re-run |
| Notebooks (`NCI-Thesis`, 15) | 70 functions, 5 classes | 0 symbols | 70 functions, 5 classes |
| Empty repo | exit 0, 0 nodes | exit 0, 0 nodes | exit 0, 0 nodes |

## Verification commands (real output is in section 5 of the research doc)

- `code-review-graph build` / `update` on 5 repos + `OpenJarvis`: all exit 0.
- `gitnexus analyze --index-only` on 5 repos: all exit 0 (about 45 to 50 s fixed cost per call).
- Export determinism: two from-scratch builds of `AgentMarketPlace`, `cmp` says identical for both exporters.
- `--data-dir` keeps the database out of the repo; it also writes `~/.code-review-graph/registry.json` (I removed my test copy).

## Blockers and things for the lead

1. **`board.py done` will refuse:** it requires the branch to be pushed, and the board tracks the task under branch `lane/sonnet5/SDT-RES-007` while the desk branch is `lane/sonnet/SDT-RES-007`. I was told not to push and did not rename the branch or bypass the check.
2. **RESULT.md is not committed:** the brief's only allowed `touches` is the research file, and the task said to commit only that file. This file is untracked in the desk. Commit it (or tell me to) if the board's check needs it in the branch.
3. Spike-only exporters live in scratch and are not in the commit; `SDT-REPO-002` must write the shipped adapter and the JSON schema (R20).
4. Not implemented in the spike: the 64-district cap and 48-character symbol truncation (specified in the doc).
