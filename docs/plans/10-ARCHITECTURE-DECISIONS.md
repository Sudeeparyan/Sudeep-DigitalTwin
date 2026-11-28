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

---

## ADR-001 — Client Stack (Accepted)
- **Decision:** Vite 7 + React 19 + R3F 9.8 + Three.js 0.187 + `@pixiv/three-vrm` 3.5, ported from the proven `AI_World` engine (`< 100` draw calls, deterministic 60 Hz `SimClock`, `shots.mjs`, `capture.mjs`). Capacitor 7 wraps the same build for iOS/Android. All 3D assets are standard `.glb`/`.vrm` authored in Blender (MCP), so a future Unity/UE5 edition stays possible.
- **Rejected:** Unity/Unreal as primary (heavy install, breaks the instant browser portfolio link, binary scenes conflict in parallel multi-AI work). React Native + Expo (weaker WebGL/VRM path than a web view with Three.js).

## ADR-002 — Vendoring the 4 Must-Have Repos (Proposed, Q2)
- **Decision:** `git subtree add --prefix vendor/<name> <url> <branch> --squash` for `SecondBrain`, `OpenJarvis`, `billion-context`, `sudeeparyan.github.io` → `vendor/portfolio-legacy`. `vendor/MANIFEST.json` records URL, branch, commit SHA, licence, tree hash, and the **upstream parent** for forks (`open-jarvis/OpenJarvis`, `ranxianglei/billion-context`).
- **Why:** The code really lives inside your app (your requirement), clones never break on missing submodules, and `--squash` avoids importing ~185 MB of history.
- **Updates:** `git subtree pull --squash` on a dedicated `task/SDT-OPS-*` branch; upstream changes reach your forks first.

## ADR-003 — Deployment Topology (Proposed, Q8)
| Option | Public 3D world | Jarvis 24/7 + owner mode | Public Twin chat | Trade-off |
|---|---|---|---|---|
| **A (recommended)** | Static build on GitHub Pages | Always-on home PC / mini-server running `jarvis-core` + Ollama + your CLIs, reached privately over Tailscale from your phone | Small cloud VM or serverless function using the API tier only, public index only, rate-limited | Cheapest; CLIs only work where they are logged in (your machine) |
| B | GitHub Pages | Cloud VM (no local CLIs; API + local small model on VM) | Same VM | 24/7 without home hardware; costs more; loses CLI-quota use |
| C | GitHub Pages | Laptop only | Disabled | Free; **not 24/7** (jobs run only while the laptop is on) |

## ADR-004 — Data Contracts (Proposed)
- **Decision:** `packages/world-data/schema/*.schema.json` is the only hand-written schema. A codegen step produces Zod types for `apps/world` and Pydantic models for `services/jarvis-core`. CI fails if generated files are stale.
- **Covers:** biography, repos, skills, goals, decision-ledger, prediction-receipt, world-state, agent-telemetry, vault-door.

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
