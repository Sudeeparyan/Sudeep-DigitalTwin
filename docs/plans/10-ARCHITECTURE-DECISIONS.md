# 10 — Architecture Decision Records (ADRs)

> One record per lasting decision. **Accepted** = approved by the owner (the plan approval of 2026-11-28 counts for ADR-001). **Proposed** = recommended, waiting for the owner question named in the record. A changed decision gets a new ADR that supersedes the old one; old ADRs are never edited away.

| ADR | Decision | Status | Owner question |
|---|---|---|---|
| ADR-001 | Client stack: Three.js r187 + React Three Fiber 9 + VRM 1.0 + Blender MCP; Capacitor 7 for iOS/Android | **Accepted** | — |
| ADR-002 | Vendoring: `git subtree add --squash` for the 4 must-have repos | Proposed | Q2 |
| ADR-003 | Deployment topology for public world, 24/7 Jarvis and private owner mode | Proposed | Q8 |
| ADR-004 | Data contracts: JSON Schema as single source → generated Zod + Pydantic | Proposed | — |
| ADR-005 | Storage: local-first SQLite (+ vector extension + graph tables), Postgres + pgvector only if cloud-hosted | Proposed | Q8 |
| ADR-006 | LLM routing: 4 tiers; subscription CLIs owner-only | Proposed | Q10 (budget) |
| ADR-007 | Board strategy: standalone board vs App 4 on the shared `ai_world` board | Proposed | Q7 |
| ADR-008 | Self-simulation is scenario analysis, scored by Brier score | Proposed | — |
| ADR-009 | Privacy split: public bundle/index vs owner index; crypto-erase exception | Proposed | Q9 |
| ADR-010 | Code-graph engine: `code-review-graph` (MIT) by default; `GitNexus` as a local tool only | Proposed | — (`SDT-RES-007` confirms) |
| ADR-011 | Self-improvement changes harnesses, not weights, behind a gate with rollback | Proposed | — |
| ADR-012 | One event-file contract (the `AI_World` *machine*) for machine rooms and simulation replays | Proposed | — |
| ADR-013 | Robot Factory: every agent's robot is assembled from a modular kit by recipe | Proposed | — |
| ADR-014 | Licence verdicts in doc 11 are binding for what may be copied | Proposed | — |

---

## ADR-001 — Client Stack (Accepted)
- **Decision:** Vite 7 + React 19 + R3F 9.8 + Three.js 0.187 + `@pixiv/three-vrm` 3.5, ported from the proven `AI_World` engine (`< 100` draw calls, deterministic 60 Hz `SimClock`, `shots.mjs`, `capture.mjs`). Capacitor 7 wraps the same build for iOS/Android. All 3D assets are standard `.glb`/`.vrm` authored in Blender (MCP), so a future Unity/UE5 edition stays possible.
- **Versions:** re-checked when `SDT-WLD-001` starts; `@pixiv/three-vrm` 3.6.0 was released 2026-11-24 (RES-005).
- **Rejected:** Unity/Unreal as primary (heavy install, breaks the instant browser portfolio link, binary scenes conflict in parallel multi-AI work). React Native + Expo (weaker WebGL/VRM path than a web view with Three.js).

## ADR-002 — Vendoring the 4 Must-Have Repos (Proposed, Q2)
- **Decision:** `git subtree add --prefix vendor/<name> <url> <branch> --squash` for `SecondBrain`, `OpenJarvis`, `billion-context`, `sudeeparyan.github.io` → `vendor/portfolio-legacy`. `vendor/MANIFEST.json` records URL, branch, commit SHA, licence, tree hash, and the **upstream parent** for forks (`open-jarvis/OpenJarvis`, `ranxianglei/billion-context`).
- **Amended 2026-11-29:** `sudeeparyan.github.io` is **not vendored** (it carries personal data, `AGENTS.md` R16). Tools read a local, git-ignored clone; only cleaned data is committed. A removed snapshot stays in git history until the owner decides whether to rewrite it.
- **Why:** The code really lives inside your app (your requirement), clones never break on missing submodules, and `--squash` avoids importing ~185 MB of history.
- **Updates:** `git subtree pull --squash` on a dedicated `task/SDT-OPS-*` branch; upstream changes reach your forks first.
- **Amended 2026-11-28 by the lead (`SDT-OPS-002`), owner may overrule via `Q2`:** vendored as **filtered snapshots** instead of `git subtree`. OpenJarvis tracks a 73.5 MB prebuilt Ollama binary for macOS (`desktop/src-tauri/binaries/`), which a subtree would push into this public repo's history forever. `vendor/sync.py` exports the files tracked at the commit pinned in `vendor/MANIFEST.json`, skips listed paths (that binary; billion-context's `benchmarks/`, `paper/`, `website/`), and records a content hash. `--verify` proves `vendor/` still matches; `--bump NAME` moves to the newest commit. Result: ~95 MB instead of ~180 MB. `vendor/** -text` in `.gitattributes` keeps the bytes identical to upstream.

## ADR-003 — Deployment Topology (Proposed, Q8)
| Option | Public 3D world | Jarvis 24/7 + owner mode | Public Twin chat | Trade-off |
|---|---|---|---|---|
| **A (recommended)** | Static build on GitHub Pages | Always-on home PC / mini-server running `jarvis-core` + Ollama + your CLIs, reached privately over Tailscale from your phone | Small cloud VM or serverless function using the API tier only, public index only, rate-limited | Cheapest; CLIs only work where they are logged in (your machine) |
| B | GitHub Pages | Cloud VM (no local CLIs; API + local small model on VM) | Same VM | 24/7 without home hardware; costs more; loses CLI-quota use |
| C | GitHub Pages | Laptop only | Disabled | Free; **not 24/7** (jobs run only while the laptop is on) |

## ADR-004 — Data Contracts (Proposed)
- **Decision:** `packages/world-data/schema/*.schema.json` is the only hand-written schema. A codegen step produces Zod types for `apps/world` and Pydantic models for `services/jarvis-core`. CI fails if generated files are stale.
- **Covers:** biography, repos, skills, goals, decision-ledger, prediction-receipt, world-state, agent-telemetry, vault-door; round 2 adds repo-curation, repo-graph, machine-events (ADR-012), agent-recipe (ADR-013) and harness-registry entries (ADR-011).

## ADR-005 — Storage (Proposed, Q8)
- **Decision (Option A hosting):** One local SQLite database with a vector extension and graph tables for the knowledge graph, encrypted at rest. Markdown in `private_vault/SecondBrain` stays the human-readable source of truth; the database is a rebuildable index.
- **If cloud-hosted (Option B):** Postgres + pgvector.
- **Confirm in `SDT-RES-001`** what OpenJarvis's `memory` module already supports before adding anything.

## ADR-006 — LLM Routing & CLI Use (Proposed, Q10)
- Tier 1 local (Ollama/vLLM via OpenJarvis) → Tier 2 Claude (`claude -p --output-format stream-json` or Claude Agent SDK) → Tier 3 Antigravity (**`google-antigravity` Python SDK**, read-only by default; fallback `agy -p --output-format stream-json --json-schema`) → Tier 4 cloud API with a **daily spend cap set by the owner**.
- Tiers 2–3 run **only in authenticated owner mode, on the owner's machine, for personal use**. Public visitors never reach them. Failover is triggered by rate-limit or quota signals that `SDT-RES-003` records.

## ADR-007 — Board Strategy (Proposed, Q7)
- **(a) Standalone** `Sudeep-DigitalTwin/_board` (as written in `AGENTS.md`): simple isolation, but `gemini`/`sonnet` must be pointed at one board at a time.
- **(b) App 4 on the shared `ai_world` board** (`DEFAULT_APPS` entry with prefix `SDT`): one queue for all your projects, one place to see every AI. Needs desks for a folder outside `ai_world` (supported by giving the app an absolute folder path, to be confirmed in `SDT-OPS-001`).
- **Recommendation:** (b), because you said you will run multiple projects with the same AIs.

## ADR-008 — Self-Simulation Framing (Proposed)
- Simulations are **structured scenario and pre-mortem analyses** grounded in your own ledger, not predictions of the future. Each run stores a prediction receipt; the weekly review scores it with a **Brier score**, and the twin is "improving" only if that score drops over time. You always make the decision.

## ADR-009 — Privacy Split & Erasure (Proposed, Q9)
- Two physically separate indexes: `public_index` (portfolio, public repos, approved notes) and `owner_index` (vault). Public APIs can only open `public_index`.
- Anything in `apps/world/dist/` is public. Private content streams only after WebAuthn unlock.
- **Exception to "never delete" (`AGENTS.md` R12a):** private vault entries can be crypto-erased (key destroyed, ciphertext removed, backups rotated) on the owner's instruction: needed for secrets and for GDPR requests about people in `people/`.

## ADR-010 — Code-Graph Engine (Accepted 2026-11-29, confirmed by `SDT-RES-007`)
- **Decision:** Lite Labs and "Ask Jarvis about this repo" use **`code-review-graph`** (MIT): Tree-sitter parsing into one SQLite file, incremental updates, blast-radius queries, an MCP server. `SDT-REPO-002` exports a small per-repo graph JSON for the world.
- **Not chosen:** `GitNexus`. Its graph explorer is strong, but its licence is PolyForm Noncommercial. It may run on the owner's machine as a tool for comparison; nothing from it is vendored or shipped.
- **Confirmed by `SDT-RES-007`** ([RES-007](../research/RES-007-code-graph.md)): `code-review-graph` 2.4.0, 1–18 s builds, ~2 s one-file updates, notebooks parsed. Run it in a throw-away clone with `CRG_DATA_DIR` set and never ship `graph.db` (absolute paths, up to 407 MB). Export format `sdt.repo-graph/1` = `packages/world-data/schema/repo-graph.schema.json`. Fallback: plain tree-sitter exporter.

## ADR-011 — Self-Improvement Scope and Guardrails (Proposed)
- **Decision:** the improvement loop ([13 §5](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)) changes **harnesses only**: prompts, skills, retrieval settings, routing, tool allowlists. Model weights stay fixed in v1 (Harness² approach). Every adopted change is versioned in a registry, gated by evals (target better, no suite worse, privacy tests green, cost ≤ +10%), watched for 24 hours, and rolled back automatically on regression.
- **Owner approval** for new tools, data sources, persona changes, anything that sends or publishes, and any fine-tuning.
- **Never automatic:** privacy gate, vault code, `AGENTS.md` rules, budgets, enabling cloud tiers, deleting data.

## ADR-012 — Machine Event Contract (Proposed)
- **Decision:** reuse the `AI_World` *machine* contract. A pure, seeded simulation (`simulate(config) -> list[event]`) produces `machine.events.json` (fields: `step`, `part`, `action`, `cards_in_context`, `evidence`, `verdict`, `cost`, `caption`, `trace`). The 3D machine rooms (`SDT-WLD-008`), the Chrono-Mirror timelines (`SDT-WLD-006`, `SDT-SIM-003`) and devlog scenes are **replays** of that file, so words, numbers and pictures cannot disagree.
- **Schema:** added to `packages/world-data/schema/` by `SDT-DATA-001` (ADR-004).
- **Why:** your `DSA` repo and `AI_World` already prove the pattern; it keeps 3D code free of logic (R13) and makes every run reproducible.

## ADR-013 — Robot Factory (Proposed)
- **Decision:** robots are assembled from a modular kit (chassis, head, locomotion, back module, palette) by a recipe in `agents.yaml`. Unknown agents get a deterministic recipe from a hash of their ID. One skeleton per chassis, one atlas, instanced parts: ≤ 1 extra draw call and ≤ 4,000 triangles per robot on Mobile.
- **Why:** new agents keep arriving; hand-modelling each one does not scale, and R15 (only Sudeep is human) must hold for agents nobody has drawn yet.

## ADR-014 — Licence Verdicts Are Binding (Proposed)
- **Decision:** the *Verdict* column in [11 §4](11-GITHUB-REPO-INVENTORY.md) decides what may enter this repo. *Vendor* and *Copy skills* need MIT, Apache-2.0, BSD, CC0 or the owner's own work. AGPL, GPL, PolyForm and unlicensed repos are *Pattern*, *Tool* or *External* only. A verdict changes only by editing doc 11 in a reviewed commit (`AGENTS.md` R24).

## ADR-015 — Video In, Video Out (Proposed, 2026-11-28)
- **Decision:** (1) the `claude-watch` pipeline (MIT) is copied as a project-scoped skill and ported into `jarvis-core` as the Video Memory service, with captions first, **local Whisper by default** and cloud Whisper only per video with the owner's flag; (2) **`/brag-slim`** is the default launch-video maker, full `/brag` + Hyperframes (pinned) only when narration is needed; (3) videos never enter git: approved MP4s are GitHub Release assets, posters and `trailers.json` are committed; (4) only public repos the owner authored get videos; (5) every video passes the privacy scan, file checks and a self-watch review, then waits in the owner's approval tray.
- **Why:** the owner watches many videos and wants them remembered; every project deserves a shareable video; both touch personal data and other people's content, so the defaults keep data local and publishing manual.
- **Details:** [14](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md), `AGENTS.md` R25.

## ADR-016 — Agent Hub and the Skills CLI (Accepted 2026-11-29, owner request)
- **Decision:** one catalog of every stored agent and skill (`packages/world-data/agent-hub/catalog.json`, contract `sdt.agent-hub/1`), built from git-tracked files only and audited in CI. [`vercel-labs/skills`](https://github.com/vercel-labs/skills) (MIT), pinned at **1.9.1**, is the tool for listing, using and (through an intake gate) installing skills: telemetry off, project scope only, never `-g`, `--all` or `-y` on unreviewed sources.
- **Intake:** a skill from outside enters only after quarantine, a licence check (ADR-014), a static scan and the owner's approval. Upstream updates are new intakes.
- **Why:** skills are instructions agents follow, sometimes with scripts, so adding one is a supply-chain decision; the first real CLI run also showed that stored skills can silently fail to load.
- **Details:** [15](15-AGENT-HUB.md), `AGENTS.md` R26.
