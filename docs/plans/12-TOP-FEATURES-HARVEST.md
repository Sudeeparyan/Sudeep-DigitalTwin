# 12 — Top Features Harvest: What the Digital Twin Takes From Every Repo

> **For:** the owner and every AI agent. This answers *"pick all the top features"* from the repos in [11-GITHUB-REPO-INVENTORY.md](11-GITHUB-REPO-INVENTORY.md).
> **Rule:** reuse before you build. If one of your own repos already solved a problem, the Digital Twin reuses that solution. If a fork solved it with a compatible licence, we copy or adopt it. Otherwise we take the idea only.
> **Status:** `IMPLEMENTATION: OFF`. Every feature below is scheduled as a task in [TASKS.md](../../TASKS.md).

---

## 1. How to Read This Document

- **Feature ID** `F-nn` is stable. Briefs and tasks cite it.
- **How we take it:**
  - **Vendor**: the code is copied into `vendor/`.
  - **Reuse own**: your own code or design is reused.
  - **Adopt**: run it as a dependency or local service.
  - **Copy skills**: selected `SKILL.md` files go into `.agents/` with credit.
  - **Pattern**: re-implement the idea, copy no code.
  - **Tool**: install and use it, copy nothing.
  - **Research**: a spike decides.
- Licences were checked on 2026-11-28 ([11 §4](11-GITHUB-REPO-INVENTORY.md), [11 §5 H7](11-GITHUB-REPO-INVENTORY.md)).

---

## 2. From Your Own Repos (Already Built Once — Reuse First)

| ID | Feature | Taken from | How | What it becomes in the Digital Twin | Task |
|---|---|---|---|---|---|
| **F-01** | 5-level memory engine (PARA → index → semantic search → graph → librarian) | `SecondBrain` | Vendor | Jarvis memory + the **Librarian-L5** robot | `SDT-JRV-002` |
| **F-02** | Ingest-time wiki compilation (the agent keeps an interlinked wiki, not just chunks) | `Sudeep-wiki` | Pattern | A **Library** in the Nexus: the Twin answers from compiled wiki pages and links back to the sources | `SDT-JRV-006` |
| **F-03** | Governed ingestion with a **confidence score** per converted file | `Sudeep_final_submission` | Reuse own | Every capture shows a confidence badge; low confidence goes to the owner's review tray | `SDT-JRV-006` |
| **F-04** | Agent **level grows with the context it has** + social connectors | `UniFund-Cityupstart` | Reuse own design | **Twin Level meter** in the Nexus HUD (how much of your life it knows) + connector sockets that light up | `SDT-JRV-003`, `SDT-UI-001` |
| **F-05** | Hierarchical agents that are **all visible** (principal → coordinators → children) | `ICARE` | Reuse own pattern | The **Agent Office**: Jarvis Prime as principal, coordinator robots, child mini-drones | `SDT-WLD-007`, `SDT-AVT-003` |
| **F-06** | Detect → fix → verify self-healing loop | `TRACE`, `AWS_Integration` | Reuse own pattern | Jarvis daemon repairs stale indexes and failed syncs on its own and writes proof to the log | `SDT-JRV-004` |
| **F-07** | Agents **state their intention before acting**; seeded baseline-vs-plan runs | `thesis-project` | Reuse own pattern | Every agent posts an **intention card** before work; simulations compare *baseline* and *plan* on fixed seeds | `SDT-SIM-003`, `SDT-OPS-007` |
| **F-08** | Compute once, replay anywhere (Python computes JSON, the 3D view only draws it) | `DSA` + `AI_World` *machine* | Reuse own pattern | One event-file contract for every machine room and every Chrono-Mirror timeline ([ADR-012](10-ARCHITECTURE-DECISIONS.md)) | `SDT-WLD-008`, `SDT-SIM-003` |
| **F-09** | 3D line-by-line walkthrough of the 150 NeetCode solutions | `DSA`, `Neetcode150` | Reuse own content | **Code Realm** portal in the Skill Forge | `SDT-WLD-008` |
| **F-10** | Photos → matched 3D model (+ print checklist) | `3d-car` | Reuse own knowledge | Avatar likeness **option E**; a 3D-printable figurine of your avatar | `SDT-RES-005`, `SDT-AVT-001` |
| **F-11** | Career agent that finds, scores and drafts but **never sends** | `template-resume-automation` (+ `Template-ResumeBuilder`, `resume-builder`) | Reuse own code | The **Career robot** and the Career wing | `SDT-JRV-007` |
| **F-12** | Public-safe template next to the private workspace | `public-resume-builder` | Reuse own pattern | Same split for `public_index` / `owner_index`, and for anything the world shows from a repo | `SDT-QA-003` |
| **F-13** | Hybrid checker: deterministic rules first, LLM second | `accessibility-auditor` | Reuse own pattern | Privacy scan v2 (regex and canaries first, an LLM pass for paraphrased leaks) + a11y audit of the HUD | `SDT-QA-003`, `SDT-UI-006` |
| **F-14** | AI-readable project guide (every file, link and data flow explained) | `Sustainify` | Reuse own pattern | Each Lite Lab shows a generated *How this repo works* wall map | `SDT-REPO-002` |
| **F-15** | Audio narration for blind and low-vision users | `VisionIreland_DUB14` | Reuse own pattern | **Audio-description mode**: Jarvis describes the scene and each exhibit aloud | `SDT-JRV-005` |
| **F-16** | Agent leaderboards + phase-by-phase verifiable build plan | `AgentMarketPlace` | Pattern | Workforce HUD leaderboard (tasks done, rework rate, cost per task) | `SDT-UI-005` |

---

## 3. From Your Forks and the 11 Reference Repos

### 3.1 Your avatar, your voice, and the robot crew

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-20** | 1–4 photos → textured 3D model (Meshy) | `kevinbadi/blender-skills` (your fork, no licence) | Pattern | Likeness **option D**. *Your photos would leave your machine; owner consent first.* | `SDT-RES-005` |
| **F-21** | 94 Blender tech-art skills; reference-photo match loop; polycount budgets; export checklist | `arjun988/blender-skills` (MIT) | Copy skills | Avatar sculpt, robot builds, zone kits | `SDT-RES-004`, `SDT-BLD-*` |
| **F-22** | Agentic rigging + reliable motion (Puppeteer + MoMask chain) | `GameFactory-3A` (Apache-2.0) | Pattern + selective copy | Robot rigs and protagonist motions | `SDT-BLD-001`, `SDT-BLD-003` |
| **F-23** | Local zero-shot **voice cloning**, 23 languages, emotion tags | `voicebox` (MIT) | Adopt (local service) | The Twin speaks in **your** voice. Owner-only by default; public use only after `Q14`. | `SDT-RES-008`, `SDT-JRV-005` |
| **F-24** | Full-duplex speech-to-speech with a persona prompt | `personaplex` (code MIT, model licence separate) | Research | Talk to Jarvis without holding a button | `SDT-RES-008` |
| **F-25** | Audio → facial animation (lip-sync, emotion) | `Audio2Face-3D` (licence per component) | Research | Lip-sync on `sudeep.vrm`; fallback is VRM visemes from audio amplitude | `SDT-RES-008`, `SDT-JRV-005` |
| **F-26** | **Robot Factory**: every agent gets a distinct robot automatically | New design from `agency-agents` personas + F-22 rigging + F-05 visibility | Pattern | Any new agent (even one added next year) spawns its own robot style with no new art. See [13 §3](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) | `SDT-BLD-003`, `SDT-AVT-003` |

### 3.2 The world, the game and the interface

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-30** | One-page game brief → playable build → `/cut` + polish list | `Claude-Code-Game-Studios` (MIT) | Pattern | Each zone gets a 1-page brief before it is built; `/cut` review before each milestone | all `SDT-WLD-*` briefs |
| **F-31** | 79 engine-checked game skills + a router that loads 2–3 of them | `awesome-gamedev-agent-skills` (Apache-2.0) | Copy skills | `.agents/skills/gamedev-threejs/` | `SDT-RES-004` |
| **F-32** | A 3D office where agent teams work; per-agent model; cost tracking; PR-style human approvals | `the-delegation` (code MIT) | Pattern | The **Agent Office** floor in the Command Nexus | `SDT-WLD-007` |
| **F-33** | Sound effects made in code, from 922 designs | `earshot` (MIT) | Tool | Footsteps, robot servos, vault doors, portals, UI clicks: one consistent sound pack | `SDT-GEN-003` |
| **F-34** | Design vocabulary + 62-rule slop detector that runs in CI | `impeccable` (Apache-2.0) | Tool (CI) | UI quality gate for HUD and `/portfolio` | `SDT-UI-006` |
| **F-35** | Modern web APIs, performance and accessibility guidance | `modern-web-guidance` (Apache-2.0) | Copy skill | Same gate | `SDT-UI-006` |
| **F-36** | Animation curves, durations, motion review | `emilkowalski/skills` (MIT) | Copy skill | HUD motion rules | `SDT-RES-004` |
| **F-37** | Text measurement and layout without the DOM | `pretext` (MIT) | Adopt (library) | Crisp holographic labels on islands and machine rooms | `SDT-WLD-004` |
| **F-38** | `DESIGN.md` as the single design spec for agents | `awesome-design-md`, `open-design` | Pattern | `apps/world/DESIGN.md` for the HUD look | `SDT-UI-006` |

### 3.3 Memory, ingestion and code intelligence

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-40** | Any file → Markdown (PDF, Office, images with captions, audio transcripts, ZIP) | `markitdown` (MIT) | Adopt | First converter in the capture pipeline, in front of F-03 | `SDT-JRV-006` |
| **F-41** | OCR for very long scanned documents | `Unlimited-OCR` | Research (optional) | Fallback when a PDF has no text layer | `SDT-JRV-006` |
| **F-42** | Tree-sitter code graph in one SQLite file, incremental, blast radius, MCP server | `code-review-graph` (MIT) | Adopt | Lite Lab districts and nodes for **every** repo + "Ask Jarvis about this repo" context | `SDT-RES-007`, `SDT-REPO-002` |
| **F-43** | Multi-repo code graph with web explorer | `GitNexus` (PolyForm Noncommercial) | Tool only | Compared in the spike; never vendored or shipped | `SDT-RES-007` |
| **F-44** | Reference MCP servers (filesystem, git, fetch, memory…) | `modelcontextprotocol/servers` | Adopt | Jarvis's allowlisted tool belt | `SDT-JRV-007` |
| **F-45** | Context compression for month-long sessions | `billion-context` (MIT) | Vendor | Dev desks + Jarvis lifetime thread | `SDT-RES-002` |

### 3.4 Agents that work for you every day (the Operators)

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-50** | Live-check a posting, score fit 1–5, draft CV and note, **never send**, name the skill gap after rejections | `career-ops`, `ai-job-search` (MIT) + your F-11 | Pattern + reuse own | **Career robot**; skill gaps become Skill Forge quests | `SDT-JRV-007` |
| **F-51** | Topic research across Reddit, X, YouTube, HN, Polymarket and the web, scored and quoted | `last30days-skill` (MIT) | Copy skill | **Research Radar robot**: a morning digest of your fields + triage of new forks | `SDT-JRV-007` |
| **F-52** | Hook-scored scripts, title + thumbnail lint, LinkedIn profile score + humanizer | `youtube-agent-skill`, `linkedin-agent-skill` (MIT) | Copy skills | **Content Studio robot** (drafts only, you publish) | `SDT-JRV-007`, `SDT-GEN-002` |
| **F-53** | Test a business before launch: board, CFO, pricing, competitors | `founder-skill` (MIT) | Copy skills | **Founder Board** in Future Horizon; also feeds simulation mode 1 | `SDT-JRV-007` |
| **F-54** | Give agents a CLI for any desktop app | `CLI-Anything` (Apache-2.0) | Tool (later) | Jarvis can drive apps you use | backlog |

### 3.5 Self-simulation

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-60** | **LLM council**: several models answer, rank each other, a chairman writes the result | `llm-council` (no licence) | Pattern | Council mode for simulations: Twin, Pre-Mortem Critic and Strategist each run on a different router tier, peer-rank, then synthesise | `SDT-SIM-003` |
| **F-61** | Intention cards + seeded baseline-vs-plan runs | your `thesis-project` (F-07) | Reuse own | Each simulation branch is a seeded run; receipts store the seed | `SDT-SIM-003` |
| **F-62** | Simulation → event file → 3D replay | `AI_World` machine + F-08 | Reuse own | Chrono-Mirror timelines are replays of `machine.events.json` | `SDT-SIM-003`, `SDT-WLD-006` |

### 3.6 Agents that improve themselves

Full design and guardrails: [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md).

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-70** | Propose → Probe → Compose harness edits with fixed weights + a persistent improvement harness | `harness2` (Apache-2.0) | Adopt | Core of the improvement loop | `SDT-JRV-008` |
| **F-71** | Optimise skills from your own trace history; benchmark the impact | `OpenJarvis` | Vendor | Nightly skill tuning | `SDT-JRV-008` |
| **F-72** | Small strategy model decides what to try next and when to stop | `AgentPilot` (MIT) | Research | Cheaper experiment selection | `SDT-RES-009` |
| **F-73** | RL training on real agent traces | `agent-lightning` (MIT) | Research (later) | Only after evals are stable | `SDT-RES-009` |
| **F-74** | One-YAML fine-tuning + feedback-collecting serve loop | `Soup` | Research → later | Persona LoRA for the Twin, only if prompting fails the ≥ 4/5 blind test | `SDT-RES-009`, backlog `SDT-JRV-009` |
| **F-75** | Weekly retro on the agents' own environment | `mattpocock/skills` `/retro` (MIT) | Copy skill | Friday step of the builder loop | `SDT-OPS-007` |
| **F-76** | A rule learned once is injected into the next mission | `timon` (AGPL, idea only) | Pattern | Lessons file per agent, read at the start of each task | `SDT-OPS-007` |

### 3.7 Agents that build the app (the Builders)

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-80** | Org chart, goals, **budgets**, heartbeats, approvals, run from the phone | `paperclip` (MIT) | Pattern | Workforce HUD + per-agent budgets | `SDT-UI-005`, `SDT-OPS-007` |
| **F-81** | Move work to the next subscription when one runs out | `timon` (idea only) | Pattern | Builder failover order `claude` → `gemini` → local, and the Jarvis router | `SDT-OPS-007`, `SDT-JRV-001` |
| **F-82** | Virtual review team: `/review`, `/qa` (real browser), security (OWASP + STRIDE), release | `gstack` (MIT) | Copy skills | Milestone gates `SDT-M0`–`M7` | `SDT-RES-004` |
| **F-83** | Small composable engineering skills (`/grill-me`, `/to-spec`, `/tdd`, `/triage`) | `mattpocock/skills` (MIT) | Copy skills | Worker defaults | `SDT-RES-004` |
| **F-84** | Book-distilled agent rules in `nano` size | `agent-rules-books` (MIT) | Copy | Low-context rules for desks | `SDT-RES-004` |
| **F-85** | Spec-driven brief, bug-fix and idea-assessment templates | `spec-kit` (MIT) | Pattern | Brief template in `docs/plans/briefs/` | `SDT-RES-004` |
| **F-86** | Strip personal data before work leaves the machine | `ruflo` federation (MIT) | Pattern | Rule: any task sent to a cloud tier passes a PII filter first | `SDT-JRV-007` |

### 3.8 Showing the world to others

| ID | Feature | Taken from | How | Becomes | Task |
|---|---|---|---|---|---|
| **F-90** | Script → voice → visuals → render with Remotion; sprint-review and Shorts templates | `claude-code-video-toolkit` (MIT) | Tool | Weekly devlog video from the deterministic capture | `SDT-GEN-002` |
| **F-91** | Cut silences and retakes from talking-head video | `video-editing-skill` (MIT) | Tool | Edit your own commentary | `SDT-GEN-002` |
| **F-92** | YouTube script, hook, title/thumbnail, Shorts | `youtube-agent-skill` (MIT) | Copy skills | Launch package | `SDT-GEN-002` |
| **F-93** | Watch a video: scene-change frames + captions-first transcript + structured report | `claude-watch` (MIT) | Copy skills, adapted | `/watch` here + the 24/7 Video Memory service ([14](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)) | `SDT-OPS-008`, `SDT-JRV-011` |
| **F-94** | Video memory notes with timestamps, linked into the vault graph | `claude-watch` report + own `SecondBrain` rules | Pattern + port | `WatchNote` contract; Twin recall with `?t=` links | `SDT-DATA-004`, `SDT-JRV-011` |
| **F-95** | 0–10 s hook microscope + pacing numbers | `claude-watch` (MIT) | Port | Hook Library learned from what you watch | `SDT-JRV-012` |
| **F-96** | One-command 20-second launch video from a project's real code and UI | `brag` → `/brag-slim` (MIT) | Copy skills, adapted | Brag Studio, Studio-Cam's main tool | `SDT-OPS-008`, `SDT-GEN-004` |
| **F-97** | Trailers on repo islands (poster atlas + one live video screen) | `brag` outputs | Own code | Island holo-screens, 2D posters | `SDT-WLD-010`, `SDT-GEN-005` |
| **F-98** | Self-review: watch our own videos before the owner does | `claude-watch` on `brag.mp4` | Own loop | Gate before the approval tray; Friday trend | `SDT-GEN-004`, `SDT-JRV-012` |
| **F-99** | Agent Hub catalog: every stored skill and agent, audited | Our stored packs, roster, router | Own code | `docs/AGENT_HUB.md`, catalog the world reads | `SDT-HUB-001` |
| **F-100** | Skill hand-out and install tool | [`vercel-labs/skills`](https://github.com/vercel-labs/skills) (MIT) | Tool, pinned 1.9.1 | `skills use` for robot loadouts; lock file | `SDT-HUB-001`, `SDT-HUB-003` |
| **F-101** | Intake gate: quarantine, licence, scan, owner approval, weekly update check | Our own design over `skills check` | Own code | Approval tray item | `SDT-HUB-002` |
| **F-102** | Skill wall in the Agent Office + 2D `/hub` page | Catalog | Own code | Walk up to a robot to see its skills | `SDT-HUB-004` |

---

## 4. What Changes in Each Zone

| Zone | New because of this harvest |
|---|---|
| **1. Command Nexus** | **Agent Office** floor (F-05, F-32), **Twin Level meter** (F-04), **Library** of compiled wiki pages (F-02), Workforce HUD with budgets and leaderboard (F-16, F-80) |
| **2. Career Odyssey** | Eras ordered by real repo dates ([11 §2](11-GITHUB-REPO-INVENTORY.md)); **Career wing** with the Career robot (F-11, F-50); Amrita maker bench with the `3d-car` turntable |
| **3. Repo Archipelago** | Code graph for every repo (F-42); *How this repo works* wall maps (F-14); **12 machine rooms** ([11 §6](11-GITHUB-REPO-INVENTORY.md)); crisp labels (F-37); Research Radar outer ring for forks |
| **4. Skill Forge** | **Code Realm** portal (F-09); learning-library shelves from 34 forks; quests created from career skill gaps (F-50) |
| **5. Future Horizon** | **Founder Board** (F-53); simulation council runs (F-60) |
| **6. Privacy World** | Owner-only voice clone (F-23); private simulations replayed from event files (F-62) |
| **Everywhere** | Sound pack (F-33); audio-description mode (F-15); robot styles from the Robot Factory (F-26) |

---

## 5. What We Deliberately Do Not Take

| Repo | Why not | Instead |
|---|---|---|
| `timon`, `dossier`, `firecrawl` (AGPL-3.0) | Copying code would put this app under AGPL | Ideas only; run them as separate tools if you like |
| `GitNexus` (PolyForm Noncommercial) | Not allowed for commercial use; the portfolio may become commercial | `code-review-graph` (MIT) |
| `FluidVoice`, tutorial repos under GPL-3.0 | Copyleft | `voicebox` (MIT); tutorials stay as reading |
| `day-trader-skill` | High-risk financial domain; outside this app's purpose | — |
| `rea`, `watermarks-remover`, `claw-code-parity`, `pluginart` | No role in this app | — |
| `llm-council`, `kevinbadi/blender-skills` (no licence) | No permission to copy code | Re-implement the idea (F-60, F-20) |

---

## 6. New Tasks Created by This Harvest

All are in [TASKS.md](../../TASKS.md) with dependencies, disjoint `touches` and "Done when" checks.

| ID | Agent | Sprint | Features |
|---|---|---:|---|
| `SDT-OWN-003` | owner | 0 | Repo hygiene H1, answers `Q11`–`Q14` |
| `SDT-QA-005` | sonnet | 0 | Secret scan of your public repos (H2) |
| `SDT-RES-006` | gemini | 0 | Machine designs for the 12 flagship labs + README drafts (H5) |
| `SDT-RES-007` | gemini | 0 | Code-graph spike (F-42, F-43) |
| `SDT-OPS-007` | claude | 1 | Always-on builder runner (F-07, F-75, F-76, F-80, F-81) |
| `SDT-DATA-003` | sonnet | 1 | Repo curation file from doc 11 |
| `SDT-RES-008` | gemini | 1 | Voice and face spike (F-23, F-24, F-25) |
| `SDT-JRV-006` | claude | 2 | Ingestion converters + wiki compile (F-02, F-03, F-40, F-41) |
| `SDT-SIM-003` | claude | 2 | Council mode + event files (F-60, F-61, F-62) |
| `SDT-RES-009` | gemini | 2 | Self-improvement stack spike (F-72, F-73, F-74) |
| `SDT-BLD-003` | gemini | 3 | Robot Factory parts kit (F-26) |
| `SDT-AVT-003` | claude | 3 | Robot Factory runtime (F-26) |
| `SDT-REPO-002` | gemini | 3 | Code graphs + wall maps for every repo (F-14, F-42) |
| `SDT-WLD-007` | claude | 4 | Agent Office floor (F-05, F-32) |
| `SDT-WLD-008` | claude | 4 | Machine rooms + Code Realm (F-08, F-09) |
| `SDT-GEN-003` | gemini | 4 | Sound pack (F-33) |
| `SDT-UI-006` | sonnet | 5 | UI quality gate (F-34, F-35, F-38, F-13) |
| `SDT-JRV-007` | claude | 6 | Operator agents (F-44, F-50–F-53, F-86) |
| `SDT-UI-005` | sonnet | 6 | Workforce HUD (F-16, F-80) |
| `SDT-JRV-008` | claude | 6 | Self-improvement loop v1 (F-70, F-71) |
| `SDT-QA-006` | sonnet | 7 | Improvement-loop guardrail tests |
| `SDT-OPS-008` | claude | 1 | Project-scoped `/watch` + `/brag-slim` (F-93, F-96) |
| `SDT-RES-010` | sonnet | 1 | Video in / out measurements (F-93–F-96) |
| `SDT-DATA-004` | claude | 1 | `WatchNote`, `HookPattern`, `TrailerManifest` contracts (F-94) |
| `SDT-JRV-011` | claude | 2 | Video Memory service (F-93, F-94) |
| `SDT-GEN-004` | sonnet | 4 | Brag Studio runner (F-96, F-98) |
| `SDT-QA-007` | sonnet | 4 | Video privacy guard tests |
| `SDT-GEN-005` | sonnet | 4 | First 13 trailers (F-96, F-97) |
| `SDT-WLD-010` | claude | 4 | Island holo-screens (F-97) |
| `SDT-JRV-012` | claude | 6 | Reel-Scout + Studio-Cam jobs, Hook Library (F-95, F-98) |
| `SDT-UI-007` | sonnet | 6 | Memory Cinema + Learning Log (F-94) |
| `SDT-HUB-001` | claude | 1 | Agent Hub catalog, audit, loadouts, skill fixes (F-99, F-100) |
| `SDT-HUB-002` | claude | 2 | Intake gate and update check (F-101) |
| `SDT-HUB-003` | claude | 2 | Agent definitions + loadout dispatch (F-100) |
| `SDT-HUB-004` | sonnet | 4 | 2D `/hub` + skill wall (F-102) |
