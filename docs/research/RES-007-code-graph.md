# RES-007: Code-graph engine spike (confirms ADR-010)

- **Task:** `SDT-RES-007`, milestone `SDT-M0`. Feeds `SDT-REPO-002` and the Lite Lab (`SDT-WLD-004`).
- **Author:** `sonnet5` (Claude Sonnet 5.5), 2026-11-28.
- **Machine:** Windows 11, Python 3.12.10, Node 24.21.0, npm 11.19.0, 12 logical CPUs. All experiments ran in a scratch folder outside this repo (own venvs, local npm install, nothing global, nothing written into `example_code/`).
- **Versions tested:** `code-review-graph` 2.4.0 (PyPI, MIT), `gitnexus` 1.6.12 (npm, PolyForm Noncommercial, comparison only), `py-tree-sitter` 0.27.0 with `tree-sitter-python` 0.25.0, `-javascript` 0.25.0, `-typescript` 0.23.2 (all MIT).

## 0. Decision in five lines

1. **Engine: `code-review-graph` 2.4.0** (ADR-010 confirmed). Fast, incremental, 44 languages, parses notebooks, MIT, and its SQLite file is readable with the Python standard library.
2. **Never ship its database.** `graph.db` holds absolute paths and reached 407 MB on a 2,200-file repo. `SDT-REPO-002` runs it in a throw-away clone and exports a small JSON.
3. **Export format `sdt.repo-graph/1`** (section 2): districts, nodes, arcs, tests. Caps: 450 nodes, 900 arcs, 128 KB raw and 24 KB gzip per repo. Measured worst case: 111 KB raw, 20 KB gzip.
4. **Fallback: plain tree-sitter** exporter (about 170 lines). It matched `code-review-graph` on import arcs (Jaccard 0.93 to 1.00) and is 18 MB to install, but covers only the 4 grammars I wired in.
5. **`GitNexus`: not adopted, nothing copied.** Licence, a fixed 45 to 50 s cost per invocation on this machine, a 1.3 GB install, and no symbols from notebooks.

## 1. Results

### 1.1 Sample repos

| Repo (role) | Tracked files | Mix (tracked) | Notes |
|---|---:|---|---|
| `SecondBrain` (Python) | 40 | 36 md, 2 py | Only 2 source files; the rest is notes (not indexed, never exported) |
| `sudeeparyan.github.io` (JavaScript) | 111 | 15 jsx, 54 png, 16 css | Copied from the local clone `portfolio-legacy` |
| `AgentMarketPlace` (TypeScript + Python) | 108 | 42 tsx, 27 py, 12 ts | React front end, FastAPI back end |
| `NCI-Thesis` (notebooks) | 449 | 65 py, 15 ipynb, 184 png | Shallow clone, 259 MB working tree |
| `nodeapi` (empty) | 0 | empty repository | `git clone` warns "empty repository" |
| `OpenJarvis` (extra, large) | 2,237 | 1,448 py, 137 rs, 110 ts/tsx | Added to test caps and summarising; not one of the five |

### 1.2 Install on Windows

| | `code-review-graph` | `GitNexus` | Plain tree-sitter |
|---|---|---|---|
| Command | `pip install code-review-graph` in a fresh venv | `npm install gitnexus` in an empty folder | `pip install tree-sitter tree-sitter-python tree-sitter-javascript tree-sitter-typescript` |
| Wall time | 2 min 56 s | 1 min 07 s | 5.2 s |
| Disk | 334 MB venv, 68 packages (171 MB is `tree-sitter-language-pack` 0.13.0) | 1.3 GB `node_modules`, 254 packages | 18 MB venv, 4 wheels |
| Compiler needed | No (wheels) | No (prebuilt natives load; `gitnexus doctor` reports the native store loaded) | No (wheels) |
| Runtime needed | Python >= 3.10 | Node ^22.18 or >= 24.11 | Python |
| Windows issues | None blocking. See gotchas below | None blocking. See gotchas below | None |

**`code-review-graph` gotchas (all worked around):**
- `build` writes `.code-review-graph/graph.db` plus a `.gitignore` into the repo being indexed, and stores absolute Windows paths (as `C:/Users/...`) in every node name. The exporter must strip the repo root; I did, and the export contains only repo-relative paths.
- `--data-dir <dir>` moves the database out of the repo (tested, works) but also writes a **global registry** `~/.code-review-graph/registry.json`, and later builds of that repo silently use it. I hit this, then removed the registry file I had created. For the pipeline, set the `CRG_DATA_DIR` environment variable per run (documented in its `incremental.py`) or work in a disposable clone and delete it.
- It installs the whole MCP stack (fastmcp, mcp, pydantic, cryptography, pywin32) even if only the parser is needed. That is the reason for the 3 minute install.
- Many `INFO:` migration lines on first run (schema version 15). Harmless, goes to stderr.

**`GitNexus` gotchas:**
- Every `analyze` call costs **about 45 to 50 s of wall time even when nothing changed**, while the engine itself reports 2.7 to 24 s. A V8 CPU profile (`node --cpu-prof`) puts the top self-time in `core/analyzer-identity.js` (hashing and `lstat` of its own runtime files). I did not find a flag to skip it.
- The LadybugDB `fts` extension download returns **HTTP 404** for `v0.18.1/win_amd64`, so full-text and vector search are disabled (`gitnexus doctor`: "FTS: unavailable"). Setting `GITNEXUS_LBUG_EXTENSION_INSTALL=never` stops the retry.
- A default `analyze` also rewrites `AGENTS.md`/`CLAUDE.md` and installs skills in the **target repo**. `--index-only` stops that; I used it on every run. It still writes `.gitnexus/` into the repo and a registry under `GITNEXUS_HOME` (I redirected that to scratch).
- npm 11 prints "17 packages have install scripts not yet covered by allowScripts"; the natives worked regardless. It also prints an npx-crash nudge (GitNexus issue #1939) and a Node `DEP0190` warning.

### 1.3 Index time, output size, nodes and edges

Single run per cell on one machine (small-repo times vary about 2x between cold and warm: `AgentMarketPlace` was 7.16 s cold and 3.63 s on a warm rebuild). "1-file update" = append one comment line to one source file, run the engine's update, restore the file.

**`code-review-graph` 2.4.0** (`build`, `update`; counts read from `graph.db`)

| Repo | Files indexed | Full build | graph.db | Nodes / edges | No-op update | 1-file update |
|---|---:|---:|---:|---:|---:|---:|
| `SecondBrain` | 2 | 2.10 s | 0.95 MB | 34 / 488 | 1.16 s | 1.98 s |
| `sudeeparyan.github.io` | 20 | 3.00 s | 1.68 MB | 167 / 692 | 1.66 s | 1.66 s (3 files re-parsed) |
| `AgentMarketPlace` | 98 | 7.16 s | 5.07 MB | 396 / 2,414 | 1.39 s | 1.83 s |
| `NCI-Thesis` | 81 | 18.44 s | 21.7 MB | 439 / 12,466 | 3.01 s | 2.07 s |
| `nodeapi` (empty) | 0 | 1.18 s, exit 0 | 0.16 MB | 0 / 0 | 0.83 s ("full rebuild, no usable incremental base") | n/a |
| `OpenJarvis` (extra) | 1,771 | 211 s | 407 MB | 25,378 / 182,707 | 2.59 s | 37.8 s (touched the package `__init__`, 116 dependants re-parsed) |

**`GitNexus` 1.6.12** (`analyze --index-only`; wall time includes the fixed overhead above; counts from `gitnexus list`)

| Repo | Full analyze (wall / engine) | `.gitnexus/` | Files / symbols / edges | No-op re-analyze | 1-file re-analyze |
|---|---:|---:|---:|---:|---:|
| `SecondBrain` | 48.1 s / 6.6 s | 7.4 MB | 27 / 201 / 256 | 52.4 s | 57.0 s |
| `sudeeparyan.github.io` | 53.8 s / 7.8 s | 8.1 MB | 35 / 136 / 237 | 44.6 s | 55.0 s |
| `AgentMarketPlace` | 63.1 s / 15.2 s | 18.2 MB | 102 / 849 / 1,451 | 45.6 s | 54.1 s |
| `NCI-Thesis` | 76.3 s / 24.2 s | 33.4 MB | 195 / 2,546 / 3,115 | 72.6 s | 67.6 s |
| `nodeapi` (empty) | 66.5 s / 2.7 s, exit 0 | 0.72 MB | 0 / 0 / 0 | 51.2 s | n/a |

Not run on `OpenJarvis` (the fixed overhead made it poor value). Node and edge counts are not comparable between engines: `GitNexus` counts folders, communities and processes as nodes, `code-review-graph` counts JSON/YAML path nodes (91 of 396 nodes in `AgentMarketPlace`).

**Plain tree-sitter** (my exporter: parse, resolve imports, export; no incremental mode, so a full re-run is the update cost)

| Repo | Files parsed | Wall time | Export raw / gzip |
|---|---:|---:|---:|
| `SecondBrain` | 2 | 0.10 s | 677 B / 374 B |
| `sudeeparyan.github.io` | 17 | 0.17 s | 3.4 KB / 0.9 KB |
| `AgentMarketPlace` | 82 | 0.28 s | 14.8 KB / 2.7 KB |
| `NCI-Thesis` | 80 (15 notebooks) | 1.01 s | 16.3 KB / 3.0 KB |
| `nodeapi` (empty) | 0 | 0.10 s | 299 B / 199 B |
| `OpenJarvis` (extra) | 1,566 | 14.5 to 17.2 s | 101.9 KB / 17.9 KB |

### 1.4 Languages, notebooks, empty repo

| | `code-review-graph` | `GitNexus` | Plain tree-sitter |
|---|---|---|---|
| Languages | 44 (82 extensions), incl. Rust, Go, Java, C/C++, shell, SQL, Svelte, Vue | At least C#, C++, Go, Java, JavaScript, PHP, Python, Ruby, Rust, TypeScript | Python, JS/JSX, TS/TSX (the 4 grammars I wired; each new one is a wheel plus a node-type map) |
| Notebooks (15 in `NCI-Thesis`) | **Parsed**: 15 file nodes, 70 functions, 5 classes | 11 file nodes, **0 symbols** (notebook code is not parsed) | Parsed: code cells joined and parsed as Python, same 70 / 5 as `code-review-graph` |
| Empty repo | Exit 0, empty graph | Exit 0, "0 nodes, 0 edges" | Exit 0, empty graph |
| Tests | `is_test` flag plus `TESTED_BY` edges (13 in `NCI-Thesis`, 41,527 in `OpenJarvis`) | Not examined | Filename and folder convention only (`test_*.py`, `*.test.ts`, `tests/`) |

### 1.5 Edge quality

I compared the two engines whose output I could turn into the same shape (file-to-file arcs) on the four non-empty samples.

| Repo | Import arcs (crg / mine) | Jaccard | Cross-file call arcs (crg / mine) | Jaccard |
|---|---:|---:|---:|---:|
| `sudeeparyan.github.io` | 15 / 14 | 0.93 | 10 / 11 | 0.91 |
| `AgentMarketPlace` | 54 / 54 | 1.00 | 5 / 18 | 0.28 |
| `NCI-Thesis` | 67 / 68 | 0.99 | 44 / 45 | 0.98 |

- Import arcs agree almost everywhere, so **import arcs are the reliable structure** for the Lite Lab.
- `code-review-graph` is precision-first on calls: `CALLS` edges marked `direct` were 31 of 432, 47 of 375, 128 of 1,643 and 1,272 of 11,432 across the four repos; the rest are bare names it could not resolve. In `AgentMarketPlace` my heuristic found 13 extra pairs (every API endpoint file to the in-memory `db` module). I opened one such file: it imports `db` and calls its methods, so these arcs are real, and `code-review-graph` simply does not link a call on an imported singleton. Both pairs already have an import arc, so little is lost.
- Function counts differ on two repos (`portfolio-legacy` 69 vs 53, `AgentMarketPlace` classes 34 vs 17). I did not hand-check why; my exporter counts only `class` declarations and named functions.

## 2. Recommendation and export format for `SDT-REPO-002`

### 2.1 Pipeline

1. Shallow-clone the public repo into a temp folder (never the owner's working copy); `git ls-files` defines what is indexed (no `node_modules`, `dist`, vendored trees).
2. `CRG_DATA_DIR=<temp>/graph code-review-graph build --repo <clone>` (pinned `==2.4.0`).
3. A small adapter reads `graph.db` with stdlib `sqlite3`, read-only, and writes `packages/world-data/repo-graphs/<repo>.json` (schema in `packages/world-data/schema/`, per R20). Reading takes 0.04 to 1.0 s.
4. Delete the clone and the database. Only the JSON is kept.
5. **Determinism** (the `SDT-REPO-002` done-when): I rebuilt `AgentMarketPlace` from scratch twice with each engine and the exported JSON was byte-identical (`cmp`), because the exporter sorts everything and uses no timestamps or database ids.
6. Forks: summary only (language mix and top-level folders), no graph, as `TASKS.md` says.
7. If a future language is missing or a `code-review-graph` upgrade changes its schema, switch the adapter to the plain tree-sitter exporter; both emit the same format.

### 2.2 Format `sdt.repo-graph/1`

One file per repo. Real excerpt from `OpenJarvis` (shortened):

```json
{"schema":"sdt.repo-graph/1","repo":"OpenJarvis","engine":{"name":"code-review-graph","version":"2.4.0"},"commit":"<short sha>",
 "stats":{"files":1771,"src_files":984,"files_shown":334,"arcs":1806,"arcs_shown":900,"truncated":true,
          "langs":{"python":1448,"rust":137,"tsx":62,"typescript":48}},
 "districts":[{"id":"d0","path":".","files":3},{"id":"d1","path":".github","files":23}],
 "nodes":[{"id":"n6","d":"d7","p":"examples/cross_device_travel/src/travel.rs","l":"rust","loc":489,"fn":20,"cls":3,
           "top":["Scenario","DemoTransport","LostSaveReply","parse","decompose","new"],"sh":2},
          {"id":"rd0","d":"d0","p":"./…","l":"mixed","loc":56,"fn":0,"cls":0,"top":[],"sh":0,"rest":2}],
 "arcs":[{"s":"n186","t":"rd55","k":"ic","w":170}],
 "tests":{"files":787,"covered":570,"uncovered":414}}
```

| Field | Meaning |
|---|---|
| `districts[]` | Folder groups. `path` is repo-relative; `files` counts source files in it |
| `nodes[]` | One per file: `d` district id, `p` path, `l` language, `loc` lines, `fn`/`cls` counts, `top` up to 6 symbol names (classes first, then non-underscore functions), `sh` number of test files that import or call it (shield strength) |
| `nodes[].rest` | A **rubble node**: stands for `rest` collapsed files of that district (`loc` is their total) |
| `arcs[]` | One per node pair: `k` is `i` (import), `c` (call) or `ic`; `w` is the summed link count |
| `tests` | Test files are not drawn as nodes. They only produce `sh` and these totals |

Contents rule: **names only**. No code bodies, docstrings, comments, absolute paths, commit authors or timestamps.

### 2.3 Size cap per repo and how large repos are summarised

| Limit | Value | Measured |
|---|---|---|
| File nodes | 300 top-ranked, plus one representative per district, plus one rubble node per district with leftovers; total <= 450 | 0 to 393 (the 393 is `OpenJarvis`: 334 files + 59 rubble nodes) |
| Arcs | <= 900 | 0 to 900 |
| `top` symbols | <= 6 per node, each <= 48 characters (truncate) | 6 |
| Districts | <= 64 (spike produced 128 for `OpenJarvis`; the exporter must merge the smallest sibling districts into their parent) | 0 to 128 |
| Size | **128 KB raw / 24 KB gzip** per repo; exporter fails the build above it | max 110.9 KB / 19.9 KB (`OpenJarvis`) |

Summarising a large repo (all implemented in the spike unless marked):
- **District depth is adaptive**: a folder with more than 24 files is split by its next path segment, to a maximum depth of 3.
- **Rank files** by `degree x 10 + loc / 100` and keep the top 300; everything else in that district collapses into one rubble node (file count and total lines kept).
- **Aggregate arcs** between nodes (rubble nodes included), sum the weights, rank imports first and then by weight, and keep 900. A first version kept one arc per kind and ranked by weight alone; on `OpenJarvis` only 146 of the 900 kept arcs were imports (plain tree-sitter run). Merging per pair and ranking imports first fixed it: every kept arc now carries an import link.
- **Tests become shields** (`sh`) and totals instead of nodes; this keeps 787 of 1,771 files (`code-review-graph`) and 775 of 1,566 (plain tree-sitter) out of the node list on `OpenJarvis`.
- `stats.truncated` tells the lab to show a "summarised" badge.
- Not implemented in the spike: the district cap (64) and the 48-character symbol truncation.

Bundle budget estimate (not measured): the 6 samples give 0.2 to 20 KB gzip, so the typical repo is a few KB. Even if all ~219 public repos hit the 24 KB cap the total is about 5 MB gzip. Each file is lazy-loaded when the visitor steps on that island's warp pad, so none of it is in the initial bundle.

Privacy: folder and file names are copied verbatim. One sample repo has folders named after people, so the graph JSON files must go through `scripts/privacy-scan.mjs` (R16, R21) like every other public data file. Private repos are never exported.

## 3. Graph to Lite Lab mapping (sketch)

The Lite Lab is one shared scene under 100 draw calls, hydrated from the JSON.

| Graph element | Lab element | Rendering |
|---|---|---|
| District (`districts[]`) | A plot of ground in a grid laid out by path order; plot area proportional to `sqrt(files)` | One ground mesh plus one batched label sprite for district signs |
| File node (`nodes[]`) | A building on its plot | One `InstancedMesh`: height from `log(loc)`, colour from `l` (8-colour palette plus grey for `mixed`), emissive for hubs (highest arc degree) |
| Rubble node (`rest`) | A grey rubble pile at the plot edge, scaled by `rest` | Second small `InstancedMesh` |
| Arc (`arcs[]`) | A glowing curve between two buildings | One line-segments buffer: import `i` solid, call-only `c` dashed, `ic` brighter; width from `w` |
| Shield (`nodes[].sh`) | A translucent bubble around the building, opacity from `min(sh, 5) / 5`; no bubble means untested | Third `InstancedMesh` |
| District coverage (`tests`) | Sign text "570 / 984 files covered by tests" for the whole lab | Part of the label batch |
| `top` symbols | Shown only when the visitor is near a building or taps it | Text on demand, not in the batch |
| `stats.truncated` | "Summarised view" badge | HUD |

Draw-call plan (estimate, to be measured in `SDT-WLD-004`): ground 1, nodes 1, rubble 1, shields 1, arcs 1, labels about 2, README hologram 1, so roughly 8 of the 100-call budget.

"Ask Jarvis about this repo": the same JSON (districts, top symbols, arc neighbours) is the context for the public index (`public_index` scope). In owner mode only, the local `code-review-graph` database can answer deeper blast-radius queries through its MCP server (not tested here).

## 4. Licence note

- `code-review-graph`: MIT (LICENSE read in the local clone; PyPI metadata says MIT). May be adopted; add it to `licences.json` and `CREDITS.md` when `SDT-REPO-002` uses it. Its dependencies reported by pip metadata: `tree-sitter` MIT, `tree-sitter-language-pack` MIT or Apache-2.0, `networkx` BSD-3-Clause, `fastmcp` Apache-2.0, `mcp` MIT, `watchdog` Apache-2.0, `pyyaml` MIT, `pywin32` PSF. We run it; we do not redistribute it.
- Plain `tree-sitter`, `tree-sitter-python`, `-javascript`, `-typescript`: MIT.
- `GitNexus` 1.6.12: **PolyForm Noncommercial 1.0.0** (npm `license` field). It was installed only in the scratch folder and run as a local tool. **Nothing from GitNexus enters this repository**: no source, no config, no generated output, no code snippets, no schema. This document records only facts about running it (timings, counts, error messages). Its indexes were written outside the repo and stay there. This follows the Tool-only verdict in `AGENTS.md` R24 and ADR-014.
- The exporter used in the spike is my own code in scratch; it is not part of this commit. `SDT-REPO-002` writes the shipped version (R24: ideas from `code-review-graph`'s schema are fine, the adapter is new code).

## 5. Verification

Scratch root below is `<scratch>`; all commands ran from there. Outputs are copied from the real runs.

**Versions and installs**

```
$ venv-crg/Scripts/code-review-graph.exe --version
code-review-graph 2.4.0
$ npm view gitnexus license version
license = 'PolyForm-Noncommercial-1.0.0'   version = '1.6.12'
$ node gn/node_modules/gitnexus/dist/cli/index.js --version
1.6.12
install times: crg 2m56s (334 MB) | gitnexus 1m07s (1.3 GB) | tree-sitter 5.2s (18 MB)
```

**`code-review-graph` build and incremental update** (`tools/crg_bench.py <repo> <file>`)

```
== AgentMarketPlace: build rc=0 wall=7.16s
   last: Full build: 98 files, 396 nodes, 2442 edges (postprocess=full)
   noop update rc=0 wall=1.39s :: Incremental: 0 files updated, 0 nodes, 0 edges
   1-file update (frontend/src/features/admin/adminApi.ts) rc=0 wall=1.83s :: Incremental: 1 files updated, 1 nodes, 8 edges
== nodeapi: build rc=0 wall=1.18s
   last: Full build: 0 files, 0 nodes, 0 edges (postprocess=full)
   noop update rc=0 wall=0.83s :: Full rebuild (no usable incremental base): 0 files, 0 nodes, 0 edges
== OpenJarvis: build rc=0 wall=211.35s
   last: Full build: 1772 files, 25378 nodes, 182707 edges (postprocess=full)
   1-file update (src/openjarvis/__init__.py) rc=0 wall=37.81s :: Incremental: 116 files updated, 1806 nodes, 17076 edges
```

**`GitNexus` analyze** (`tools/gn_bench.py <repo> <file>`, runs `analyze --index-only`)

```
== SecondBrain: analyze rc=0 wall=48.1s engine=6.6s :: 201 nodes | 256 edges | 7 clusters | 7 flows .gitnexus=7427851 bytes
   noop re-analyze rc=0 wall=52.4s engine=- :: -
   1-file re-analyze (scripts/brain.py) rc=0 wall=57.0s engine=7.7s :: 201 nodes | 256 edges | 7 clusters | 7 flows
== nodeapi: analyze rc=0 wall=66.5s engine=2.7s :: 0 nodes | 0 edges | 0 clusters | 0 flows .gitnexus=721909 bytes
$ gitnexus doctor
  Full-text search: unavailable
    HTTP Returns: 404, Failed to download extension: "fts" from https://extension.ladybugdb.com/v0.18.1/win_amd64/fts/libfts.lbug_extension
```

**Notebooks** (`NCI-Thesis`)

```
crg ipynb files 15 | crg ipynb symbols [('Class', 5), ('Function', 70)]
ts  ipynb nodes 15 fn 70 cls 5
gitnexus cypher: ipynb File nodes = 11 ; symbols defined in ipynb files = 0 ; symbols defined in .py files = 628
```

**Exports** (`tools/crg_export.py`, `tools/ts_export.py`; `files` counts all indexed files, `src` excludes test files)

```
SecondBrain        crg  files=2 src=2 shown=2 districts=1 arcs=0/0shown tests=0files/0shielded json=679B gz=372B export=0.06s
AgentMarketPlace   crg  files=98 src=98 shown=98 districts=16 arcs=54/54shown tests=0files/0shielded json=16831B gz=3010B export=0.06s
NCI-Thesis         crg  files=81 src=77 shown=77 districts=7 arcs=67/67shown tests=4files/2shielded json=16489B gz=3022B export=0.09s
nodeapi            crg  files=0 src=0 shown=0 districts=0 arcs=0/0shown tests=0files/0shielded json=301B gz=196B export=0.04s
OpenJarvis         crg  files=1771 src=984 shown=334 districts=128 arcs=1806/900shown tests=787files/570shielded json=110887B gz=19886B export=0.99s
OpenJarvis         ts   files=1566 src=791 shown=309 districts=95 arcs=1746/900shown tests=775files/570shielded json=101917B gz=17853B total=17.17s
```

**Engine agreement** (`tools/compare.py`)

```
AgentMarketPlace  files crg=98 ts=82 | import arcs crg=54 ts=54 jaccard=1.00 | call arcs crg=5 ts=18 jaccard=0.28
NCI-Thesis        files crg=77 ts=76 | import arcs crg=67 ts=68 jaccard=0.99 | call arcs crg=44 ts=45 jaccard=0.98
```

**Determinism** (two from-scratch builds and exports of `AgentMarketPlace`)

```
crg export identical on re-run
ts export identical on re-run
```

**`--data-dir`**

```
INFO: Graph database will be stored at: <scratch>\crg-data\amp
in repo: 0 .code-review-graph dir(s)
crg-data/amp/.gitignore   crg-data/amp/graph.db
```

**Clean-up** (processes stopped, global state removed)

```
~/.code-review-graph/registry.json (created by the --data-dir test) removed; ~/.gitnexus never created (GITNEXUS_HOME redirected)
no code-review-graph or node processes left running from this task
```

**Repo hygiene** (this desk)

```
$ grep -niE "AppData|C:\\Users|<names of people from the thesis folders>" docs/research/RES-007-code-graph.md
(no matches)
```
