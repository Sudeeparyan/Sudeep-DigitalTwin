# Task Brief — `SDT-RES-007`: Code-Graph Engine Spike

- **Task ID:** `SDT-RES-007`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `IMPLEMENTATION: ON`
- **Allowed `touches`:** `docs/research/RES-007-code-graph.md`

---

## Goal
Pick the engine that turns every repo into a code graph for its Lite Lab and for "Ask Jarvis about this repo" ([ADR-010](../10-ARCHITECTURE-DECISIONS.md), features F-42 / F-43 in [12](../12-TOP-FEATURES-HARVEST.md)).

## Candidates
| Engine | Licence | Role allowed |
|---|---|---|
| `tirth8205/code-review-graph` | MIT | May be adopted |
| `abhigyanpatwari/GitNexus` | PolyForm Noncommercial | **Comparison only**, run as a local tool, nothing vendored |
| Plain `tree-sitter` + own exporter | MIT | Fallback |

## Steps
1. In a scratch folder **outside this repo**, run each engine on 5 sample repos: `SecondBrain` (Python), `sudeeparyan.github.io` (JS), `AgentMarketPlace` (TS), `NCI-Thesis` (notebooks), `nodeapi` (empty).
2. Measure: install steps on Windows, time to index, output size, incremental update time, languages covered, what happens with notebooks and empty repos.
3. Sketch the mapping from graph to Lite Lab: folders → districts, files → nodes, imports/calls → arcs, tests → shields. Note the size cap per repo for the world bundle.

## Verification ("Done when")
- Results table for 3 engines × 5 repos with real numbers.
- Recommended engine + export format for `SDT-REPO-002`.
- Licence note confirming nothing from GitNexus enters the repo.
