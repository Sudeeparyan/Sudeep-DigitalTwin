# Result — `SDT-REPO-002`: Repo Code-Graph Extractor

- **Task ID:** `SDT-REPO-002`
- **Branch:** `lane/gemini/SDT-REPO-002`
- **Status:** Complete (all checks green)

## Deliverables

- `scripts/repo-graphs/extract-repo-graphs.mjs`: Offline-deterministic Node 24 code-graph extractor generating `sdt.repo-graph/1` graphs for all 97 public original repos in `packages/world-data/repos/repos.json`, plus `index.json` (lookup manifest, *How this repo works* wall maps, and summary-only entries for all 135 public forks).
  - Supports three deterministic sources: local static AST/import inspection (`vendor/SecondBrain` automatically, plus optional `--local-repos-dir <dir>`), verified architectural specs from `docs/research/RES-006-flagship-machines.md` merged with `repos.json` trees (for the 12 flagship labs and `VisionIreland_DUB14`), and layered tree/language/topic/README graph synthesis for all remaining public original repos.
  - Enforces every `packages/world-data/generated/ts/repo-graph.ts` Zod constraint, referential integrity (districts, nodes, arcs, zero self-loops, zero duplicates), RES-007 §2.3 size caps (`<= 450` nodes, `<= 900` arcs, `<= 64` districts, `<= 128 KB` raw, `<= 24 KB` gzip), zero timestamps, and `scripts/privacy-scan.mjs` R16/R21 rules before writing.
- `scripts/repo-graphs/repo-graphs.test.mjs`: Automated `node --test` verification suite (7 tests across 2 suites) covering schema validation, 97-repo coverage, 12-flagship richness (`>= 5` nodes, `>= 4` edges, `>= 2` districts), fork summary-only separation, two-run byte-identical determinism, local AST/import/shield inspection, and privacy scan.
- `packages/world-data/repo-graphs/index.json`: Lookup manifest + wall-map summaries for all 97 originals and 135 fork summaries.
- `packages/world-data/repo-graphs/graphs/<slug>.json`: 97 schema-valid `sdt.repo-graph/1` JSON graphs.

## Metrics Summary

| Metric | Value | Budget / Target |
|---|---:|---|
| Public original graphs generated | 97 | 97 (all public originals in `repos.json`) |
| Flagship graphs (`flagship: true`) | 12 | 12 |
| Fork summaries in `index.json` | 135 | Summary-only (0 files in `graphs/`) |
| Total nodes across 97 graphs | 678 | `<= 450` per repo |
| Total arcs across 97 graphs | 789 | `<= 900` per repo |
| Min flagship nodes / edges | 6 nodes / 5 edges (`AI_Academy`) | `>= 5` nodes, `>= 4` edges |
| Max graph raw size | 16,068 B (`SecondBrain.json`) | `<= 131,072` B (128 KB) |
| Max graph gzip size | 2,291 B (`SecondBrain.json`) | `<= 24,576` B (24 KB) |
| Zod (`repoGraphSchema`) validation | 97 / 97 PASS | 100% |
| Pydantic (`RepoGraph`) validation | 97 / 97 PASS | 100% |
| Two-run byte-identical determinism | PASS (`--check` + temp dir test) | 100% |
| Privacy scan findings | 0 findings across 101 files | 0 findings |

### Flagship Breakdown (12 repos)

| Repo | Source | Nodes | Arcs | Districts | Raw Bytes | Gzip Bytes |
|---|---|---:|---:|---:|---:|---:|
| `AI_Academy` | `flagship-spec` | 6 | 5 | 3 | 2,666 | 674 |
| `DSA` | `flagship-spec` | 24 | 23 | 8 | 8,375 | 1,213 |
| `DSW-Local-RAG` | `flagship-spec` | 11 | 10 | 2 | 3,989 | 808 |
| `GRASP` | `flagship-spec` | 8 | 8 | 5 | 3,736 | 803 |
| `ICARE` | `flagship-spec` | 17 | 40 | 5 | 8,185 | 1,001 |
| `SecondBrain` | `local-ast` | 35 | 55 | 9 | 16,068 | 2,291 |
| `Sudeep_final_submission` | `flagship-spec` | 15 | 19 | 7 | 6,146 | 975 |
| `TRACE` | `flagship-spec` | 15 | 20 | 4 | 6,044 | 1,005 |
| `UniFund-Cityupstart` | `flagship-spec` | 12 | 16 | 4 | 5,161 | 923 |
| `accessibility-auditor` | `flagship-spec` | 8 | 9 | 3 | 3,499 | 752 |
| `template-resume-automation` | `flagship-spec` | 27 | 30 | 7 | 9,799 | 1,236 |
| `thesis-project` | `flagship-spec` | 9 | 13 | 2 | 3,945 | 725 |

## Verification Commands & Real Outputs

### 1. Run extractor and determinism `--check`

```text
$ node scripts/repo-graphs/extract-repo-graphs.mjs
repo-graphs: WROTE 97 graphs (12 flagships, 678 nodes, 789 arcs, 135 fork summaries) to packages/world-data/repo-graphs.

$ node scripts/repo-graphs/extract-repo-graphs.mjs --check
repo-graphs: CHECK OK (97 originals, 12 flagships, 135 fork summaries).
```

### 2. Run test suite (`node --test`)

```text
$ node --test scripts/repo-graphs/repo-graphs.test.mjs
✔ index.json exists, has schema sdt.repo-graph-index/1, and matches counts (2.7409ms)
✔ every public original repo in repos.json has a schema-valid sdt.repo-graph/1 JSON file under size caps (150.6101ms)
✔ all 12 flagship repos have rich multi-layer graphs (>= 5 nodes, >= 4 edges, >= 2 districts) (3.1256ms)
✔ forks are summary-only in index.json and never emit files in graphs/ (11.0734ms)
✔ running extractor twice produces byte-identical output matching committed files (744.4297ms)
✔ local AST/import inspector extracts symbols, import+call arcs, test shields, and skips private folders (12.9957ms)
✔ zero privacy-scan findings across packages/world-data/repo-graphs and scripts/repo-graphs (117.638ms)
tests 7 | suites 2 | pass 7 | fail 0
```

### 3. Cross-validate with Python Pydantic & `@sdt/world-data` TS contract tests

```text
Pydantic RepoGraph validated: 97/97 PASS
npm.cmd run -w @sdt/world-data test:ts -> tests 52 | pass 52 | fail 0
```

### 4. Privacy scan (`scripts/privacy-scan.mjs`)

```text
$ node scripts/privacy-scan.mjs packages/world-data/repo-graphs scripts/repo-graphs docs/results/SDT-REPO-002.md
privacy-scan: PASS, 101 file(s) scanned in packages/world-data/repo-graphs, scripts/repo-graphs, docs/results/SDT-REPO-002.md, 0 findings, 0 allowlisted.
```
