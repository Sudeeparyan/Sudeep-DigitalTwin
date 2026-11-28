# 04 — 24/7 OpenJarvis Backend, Compounding Memory & Dual-CLI Token Router

> **Related Tasks:** `SDT-OPS-002`, `SDT-RES-001`..`SDT-RES-003`, `SDT-JRV-001`..`SDT-JRV-005`, `SDT-OPS-004`.
> **Core Vendored Repos Used:** `Sudeeparyan/OpenJarvis`, `Sudeeparyan/SecondBrain`, `Sudeeparyan/billion-context`.

---

## 1. Backend Architecture Overview

`services/jarvis-core` **extends** Stanford’s **OpenJarvis** (`vendor/OpenJarvis`, a fork of `open-jarvis/OpenJarvis`, Apache-2.0, Python 3.11–3.13) rather than wrapping it inside a separate parallel framework—reusing OpenJarvis’s own `server`, `scheduler`, `memory`, `speech`, `mcp`, `evals`, and `traces` modules (exact module-to-requirement mapping finalized in `SDT-RES-001`). It unites **local inference**, **your existing Claude CLI + Antigravity CLI/SDK subscriptions**, **`billion-context` session compression**, and **`SecondBrain` PARA + Knowledge Graph memory**.

```mermaid
flowchart LR
    subgraph Sources["Continuous Multi-Source Ingestion"]
        S1["219+ GitHub Repos\n(Code Trees, READMEs, Commits, Issues)"]
        S2["SecondBrain PARA Vault\n(00-inbox..04-archive, daily, people)"]
        S3["Voice Notes, Raw Dumps\n& Sprint Logs"]
    end

    subgraph Memory["Compounding Intelligence Layer"]
        Chunk["AST + Semantic Chunker"]
        Vec["Hybrid Vector + BM25 Store\n(pgvector / SQLite-VSS + Reranker)"]
        KG["Temporal Entity-Relation Graph\n(Projects ↔ Skills ↔ People ↔ Goals)"]
        BC["billion-context Compressor\n(5x Token Reduction · Infinite Threads)"]
    end

    subgraph Brain["OpenJarvis Engine & Dual Persona"]
        P1["Mode 1: Sudeep Twin\n(Style, Values & Past Decisions)"]
        P2["Mode 2: Jarvis 24/7 Co-Pilot\n(Strategist, Engineer & Briefing Daemon)"]
        Eval["OpenJarvis Evals + Harness²\nSelf-Refinement Loop"]
    end

    subgraph Providers["4-Tier Hybrid Token & CLI Router"]
        T1["Tier 1: Local OpenJarvis\n(Ollama / vLLM — $0 Cost, 24/7 Default)"]
        T2["Tier 2: Claude CLI Bridge\n(claude -p — Uses Claude Subscription)"]
        T3["Tier 3: Antigravity CLI Bridge\n(agy — Uses Antigravity Subscription)"]
        T4["Tier 4: Cloud API Fallback\n(Gemini / Anthropic API + Circuit Breaker)"]
    end

    Sources --> Chunk --> Vec
    Chunk --> KG
    Vec --> Brain
    KG --> Brain
    BC <--> Brain
    Brain --> Providers
    Eval -.->|"Nightly Trace Optimization"| Brain
```

---

## 2. Consuming Antigravity CLI + Claude CLI + Local Models + API Keys

To honor your requirement (*"I will keep API but I need to use both my antigravity cli and claude cli so that while using I can consume the tokens there"*), `services/jarvis-core/app/providers/hybrid_router.py` implements a **Policy-Driven 4-Tier Execution Router**:

| Tier | Provider Adapter | When Selected | Cost & Quota Behavior |
|---|---|---|---|
| **Tier 1 (Default 24/7 Background)** | `OpenJarvisLocalProvider` (Ollama / `vLLM`) | Routine repo indexing, entity extraction, heartbeat checks, quick FAQ, offline mode | **\$0 marginal cost**, 100% private on-device |
| **Tier 2 (Deep Architecture & Reasoning)** | `ClaudeCLIBridge` (`claude -p --output-format stream-json` or Claude Agent SDK, verified in `SDT-RES-003`) | Complex code analysis, daily strategic planning, PR synthesis when running on your host workstation | Consumes **Claude CLI subscription quota**; auto-detects rate-limit/5h reset and seamlessly falls over to Tier 3 |
| **Tier 3 (Long-Context, Web Research & Multimodal)** | `AntigravityCLIBridge` (preferred: official `google-antigravity` Python SDK with `Agent` + `LocalAgentConfig`, read-only by default; fallback: `agy -p --output-format stream-json --json-schema`, headless flags confirmed in CLI reference 2026-11-28) | Large multi-repo synthesis, grounded web research, media/diagram prompts when running on your host workstation | Consumes **Antigravity CLI/SDK subscription quota**; auto-falls over if quota is resting |
| **Tier 4 (Cloud Mobile / Fallback API)** | `CloudAPIProvider` (`google-genai` / `anthropic` SDKs) | When accessing your deployed cloud endpoint away from your laptop (if local tunnel is asleep) or when Tiers 1–3 are unavailable | Guarded by **strict per-day USD budget cap**, semantic response cache, and lightweight-first routing (`Flash` → `Pro`) |

> **Security Note on CLI Bridges:** `ClaudeCLIBridge` and `AntigravityCLIBridge` are **strictly gated to Authenticated Owner Mode** (`WebAuthn` session) with `--tools ""` (text-only inference mode by default, or allowlisted read-only MCP tools) so a public portfolio visitor can **never** invoke your local CLIs or consume your personal CLI quotas. Public visitors hit cached responses + lightweight rate-limited Tier 1 / Tier 4 public sandbox only.

---

## 3. `billion-context` Integration for Month-Long Sessions

`vendor/billion-context` is wired at two levels:
1. **Developer Agent Desks (`_desks/gemini`, `_desks/sonnet`, `claude`):** Keeps multi-day coding sessions compact (`5×` fewer tokens) across 100K context windows without losing architectural invariants.
2. **Jarvis Lifetime Thread (`bili-proxy` Sidecar):** `billion-context` is a **Node ≥ 20 npm package** (not a Python library), shipping `bili` / `bili-proxy` binaries and `./client`, `./server`, `./dsh` exports. `jarvis-core` supervises one pinned `bili` child process on loopback and talks to it over **HTTP only** (`http://127.0.0.1:<port>/bili/<upstream-url>` + an `x-acp-session` header; stdio exists only for `bili mcp`). It folds rolling conversation history (`compress.externalSummary`, `autoFold: true`, local summariser). **Correction (RES-002):** bili's `MESSAGE-IDENTITY` is a content hash of wire messages, not a pointer to SecondBrain files; Jarvis keeps its own source pointers. Full pattern: [RES-002](../research/RES-002-billion-context.md).
3. **Dev desks (RES-002):** start sessions with the per-session launcher `bili claude -- <args>`. **Never run `bili plugin install claude`**: it rewrites the user-global `~/.claude/settings.json`. Pin `billion-context@0.1.216` and set `ACP_AUTO_UPDATE=0`, `BILI_ADVISORY_CHECK=0`, `BILI_RELEASE_NOTES_CHECK=0`. Session stores hold conversation text in plaintext, so they live outside the repo.

---

## 4. Dual Persona Engine Specification

| Dimension | Mode 1: Sudeep Digital Twin | Mode 2: Jarvis 24/7 Co-Pilot |
|---|---|---|
| **Voice & Framing** | First-person (`"Here’s how I architected that at Soliton..."`) | Trusted Chief-of-Staff (`"Sudeep, 2 repos have open blockers; I’ve queued your top 3 priorities in the Nexus."`) |
| **Primary Corpus** | Sudeep’s raw reflections, architecture notes, resume, portfolio, commit style, FDE trade-off philosophy | Full Knowledge Graph + live `BOARD.md` + GitHub issues + calendar/sprint goals + learning backlog |
| **Public Visitor Access** | **Enabled (Read-Only Public Corpus):** Recruiters/engineers can interview Sudeep’s Digital Twin about his RAG, MCP, Legacy Modernization, MSc AI, and 219+ repos | **Preview Mode Only:** Shows non-sensitive architectural tour of the world |
| **Owner Authenticated Access** | Full reflective sparring partner calibrated on private decision logs | Full read/write SecondBrain capture, task creation, repo deep-dives, and secret vault retrieval |

---

## 5. 24/7 Autonomous Background Routines (`OpenJarvis` Daemon)

Even while Sudeep is offline or sleeping, `autonomous_loop.py` runs four scheduled jobs:
1. **GitHub Pulse Sync (Every 6h):** Pulls new commits, stars, and repos across `github.com/Sudeeparyan`, updates `repos-230.json` coordinates, and flags stale PRs.
2. **`SecondBrain` Inbox Gardener (Nightly 02:00):** Runs `SecondBrain/scripts/brain.py` + `librarian` skill to classify `00-inbox/` captures into `01-projects`..`03-resources`, cross-linking entities in the Knowledge Graph.
3. **Morning Nexus Briefing (07:30):** Synthesizes a 60-second audio + holographic briefing waiting in **Zone 1 (Command Nexus)** + optional mobile push notification.
4. **World Evolution & Quest Generator:** Turns knowledge gaps or upcoming interview/project targets into playable **3D Skill Forge Quests** waiting inside the world.
5. **Operator agents (round 2, `SDT-JRV-007`):** Career-Scout (07:00), Radar-Owl research digest (06:30), Studio-Cam drafts (Sunday), Founder Board on request, Repo-Gardener with every GitHub pulse. All of them draft only; anything that sends or publishes waits in the approval tray.
6. **Improvement loop (round 2, `SDT-JRV-008`):** nightly evals and harness proposals at 03:00, adoption only through the gate in ADR-011.

> The full daily schedule and the improvement loop are in [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md).

---

## 6. Where It Runs ([ADR-003](10-ARCHITECTURE-DECISIONS.md))

| Option | Public 3D World | 24/7 Jarvis + Owner Mode | Public Twin Chat |
|---|---|---|---|
| **A (Recommended)** | Static build on GitHub Pages | Always-on home PC / mini-server + Tailscale (where Ollama and logged-in CLIs live) | Small cloud VM / serverless function using `public_index` + rate-limited API tier only |
| **B** | Static build on GitHub Pages | Cloud VM (API + small VM model; no local subscription CLIs) | Same VM (`public_index` + API tier only, rate-limited) |
| **C** | Static build on GitHub Pages | Laptop only (**not 24/7**; runs only while laptop is awake) | Disabled |

See [10-ARCHITECTURE-DECISIONS.md](10-ARCHITECTURE-DECISIONS.md) (`ADR-003`, `ADR-006`) for the full hosting and token-routing decision records.

---

## 7. Setup Prerequisites (Verified 2026-11-28)

- **Present on machine:** Python `3.12.10`, Node `24.21.0`, `uv` `0.13.8`.
- **Not installed:** **Ollama** (required for Tier 1 local inference; install/setup documented in `SDT-RES-001` / `SDT-JRV-001`).
- **Not on `PATH`:** `claude` and `agy` binaries (Antigravity desktop app is installed; owner installs and logs in to both CLIs as part of `SDT-OWN-001`).

---

## 8. Ingestion Pipeline (Round 2, `SDT-JRV-006`)

```text
any file ──► markitdown (F-40) ──► your Knowledge Hub converter: Markdown + manifest + confidence score (F-03)
                │ no text layer                                │ score < threshold
                ▼                                              ▼
          OCR fallback (F-41)                         owner review tray
                                                               │ accepted
                                                               ▼
             chunk + embed + graph links (SDT-JRV-002) ──► wiki compile (F-02): interlinked pages with source links
```

It reuses your `Sudeep_final_submission` converter and the `Sudeep-wiki` idea instead of starting from zero ([12 §2](12-TOP-FEATURES-HARVEST.md)).

**Videos** take their own path (`SDT-JRV-011`, [14 §4](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)): captions first, local Whisper when there are none, scene frames only on request, and a timestamped watch note in the vault inbox, indexed for the owner only.

---

## 9. What the Spikes Found (2026-11-28, `SDT-RES-001`, `SDT-RES-002`)

| Finding | Consequence |
|---|---|
| OpenJarvis's default memory backends (`SQLiteMemory`, `BM25Memory`) need a compiled Rust extension; this PC has no Rust/MSVC toolchain | Sprints 1–2 use the pure-Python `KnowledgeStore` + `HybridSearch` (backend key `knowledge`). Installing the Rust toolchain is owner question `Q15` |
| No Claude CLI / Antigravity providers in the tree | `jarvis-core` registers its own `InferenceEngine` subclasses and pins a `HybridRouterEngine` (`SDT-JRV-001`) |
| OpenJarvis budgets are lifetime per agent; `/v1/budget` is inert | Daily budget is built in `jarvis-core` (ADR-006, `SDT-JRV-001`) |
| One static Bearer key, applied only to some paths | WebAuthn owner gate is built in `jarvis-core` (`SDT-PRV-001`); our routes mount under `/v1/jarvis` to inherit auth meanwhile |
| MCP client exists, no MCP server | Hosting our tools over MCP is built in `SDT-JRV-007` |
| `AgentScheduler` is what `jarvis serve` starts; `TaskScheduler` is not, and cron is UTC by default | All 24/7 routines are managed agents with `timezone: Europe/Dublin` (`SDT-JRV-004`) |
| `learning/spec_search` covers most of the improvement loop, but auto-adds tools and defaults to a paid cloud teacher | `SDT-JRV-008` overrides: new tools need the owner; teacher runs on the router (ADR-011) |
| Python 3.14 is also installed; OpenJarvis needs `< 3.14` | Pin 3.12 (`.python-version`, `SDT-OPS-003`) |
| Ollama not installed; GPU is a GTX 1650 (4 GB) | Start with a small local model (e.g. `qwen3.5:2b`) + `nomic-embed-text` for embeddings ([RES-001 §4.4](../research/RES-001-openjarvis-map.md)) |
