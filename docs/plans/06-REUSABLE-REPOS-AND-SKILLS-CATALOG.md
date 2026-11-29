# 06 — Reusable Repositories, Agent Harnesses & 3D Skills Master Catalog

> **Round 2 (2026-11-28):** all 230 of your repos are now read and classified in [11-GITHUB-REPO-INVENTORY.md](11-GITHUB-REPO-INVENTORY.md), the features taken from them are in [12-TOP-FEATURES-HARVEST.md](12-TOP-FEATURES-HARVEST.md), and §5 below gives **10 reuse kits for future apps**. Star counts here were re-checked the same day.
>
> **Purpose:** Complete researched catalog of all **16 GitHub repositories** specified by Sudeep — documenting exact stack, license, key internal folders, how each integrates into **`Sudeep-DigitalTwin`**, and how to reuse each across future applications (`AI_World`, `AI_KnowledgeBuilder`, `AI_Video_Generator`, and enterprise Forward-Deployed AI systems).

---

## 1. Mandatory Core Repositories (Must-Have Inside `Sudeep-DigitalTwin/vendor/`)

| # | Repository | Default Branch | Stack & License | Internal Architecture Verified | Exact Usage in `Sudeep-DigitalTwin` |
|---:|---|---|---|---|---|
| 1 | **[Sudeeparyan/Sudeep-DigitalTwin](https://github.com/Sudeeparyan/Sudeep-DigitalTwin.git)** | `main` | Monorepo Root | Clean initialized Git repository (`origin` configured). | Primary application monorepo (`apps/world`, `apps/mobile`, `services/jarvis-core`, `packages/world-data`, `vendor/`, `_board/`, `docs/plans/`). |
| 2 | **[Sudeeparyan/SecondBrain](https://github.com/Sudeeparyan/SecondBrain)** | `main` | Python + Markdown + Claude Skills | • PARA folders (`00-inbox/`, `01-projects/`, `02-areas/`, `03-resources/`, `04-archive/`)<br>• `daily/`, `people/`, `maps/`, `templates/`<br>• `scripts/brain.py` (L2–L5 engine: reindex, search, graph, digest, sync)<br>• `.claude/skills/` (`capture`, `organize-inbox`, `recall`, `daily-note`, `new-note`, `link-check`, `semantic-search`, `knowledge-graph`, `sync-brain`) + `.claude/agents/librarian.md` | **Memory & Knowledge Graph Core:** Public template vendored in `vendor/SecondBrain/`; Sudeep’s personal vault mounted in encrypted `private_vault/SecondBrain/`. Drives Jarvis’s PARA organization, Knowledge Graph links, and the in-world **Librarian-L5 Robot**. |
| 3 | **[Sudeeparyan/OpenJarvis](https://github.com/Sudeeparyan/OpenJarvis/tree/main)** | `main` | Python >= 3.11 + Rust (`Apache-2.0`, Stanford `arXiv:2605.17172`) | `src/openjarvis/` with 32 module packages: `a2a`, `agents`, `analytics`, `bench`, `channels`, `cli`, `connectors`, `core`, `daemon`, `engine`, `evals`, `intelligence`, `learning`, `mcp`, `memory`, `mining`, `operators`, `prompt`, `recipes`, `sandbox`, `scheduler`, `security`, `server`, `sessions`, `skills`, `speech`, `system`, `telemetry`, `templates`, `tools`, `traces`, `workflow`. | **24/7 Jarvis Backend Spine:** Powers local-first agent execution, energy/latency/cost-aware routing, voice (`speech`), trace-based continual learning (`learning` + `traces`), MCP tool hosting, and background `daemon`/`scheduler`. |
| 4 | **[Sudeeparyan/billion-context](https://github.com/Sudeeparyan/billion-context/tree/master)** | `master` | TypeScript / CLI Kernel Plugin | `.agents/plugins`, `.claude-plugin`, `kernel/`, `plugins/`, `src/`, `SESSION-IDENTITY.md`, `MESSAGE-IDENTITY.md`, `UNIFIED_LOOP_SPEC.md`. Compresses context **5×** so a 100K window supports **month-long single sessions (billions of tokens)** across Claude Code, Gemini CLI, Codex, Hermes, etc. | **Long-Horizon Context Engine:** Vendored in `vendor/billion-context/`; prevents context loss in multi-hour coding agent desks AND runs as a `bili-proxy` sidecar for Jarvis’s lifelong single-session conversation history. |
| 5 | **[Sudeeparyan/sudeeparyan.github.io](https://github.com/Sudeeparyan/sudeeparyan.github.io)** | `main` | React 18 + Vite 5 + MUI + Tailwind | `src/components/{Education,Experience,Projects,Skills,Certifications,Contact}.jsx`, `src/Assistant.jsx`, `src/chatbot.jsx`, `public/Sudeep_Aryan_Resume.pdf`, and project screenshots (`AI-Academy`, `AI-Finance`, `Rover`, `Quadcopter`, `S-Cart`, `S-Movies`). Coupled with **219 public repos** on `github.com/Sudeeparyan` (97 original + 122 forks). | **Biography & Portfolio Seed:** Vendored in `vendor/portfolio-legacy/`; parsed by `SDT-DATA-002` into structured JSON exhibits for **Zone 2 (School → University → Industry)** and **Zone 4 (Skill Forge)** while `SDT-REPO-001` syncs all ~230 floating GitHub repos. |

---

## 2. External Reference Repositories — Reusable Capabilities & Future App Matrix

### Group 1: 3D Modeling, Rigging, Motion & Game Engine Skills

| Repository | Stars / License | Key Directories & Tools | How `Sudeep-DigitalTwin` Uses It | How to Reuse in Future Applications |
|---|---|---|---|---|
| **[arjun988/blender-skills](https://github.com/arjun988/blender-skills)** | ★ 5.3k · `MIT` · *you have not forked this one: your fork comes from `kevinbadi/blender-skills` (photo-to-3D, camera moves, no licence), see [11 §5 H8](11-GITHUB-REPO-INVENTORY.md)* | `.claude/skills/` (94 specialist skills), `.mcp.json`, `SKILLS_GUIDE.md` | Combined directly with Antigravity’s installed **`blender` MCP server** (`execute_blender_code`, `generate_3d`, `look`) to sculpt Sudeep’s stylized avatar, build the 5 AI Robot Agents, unwrap UVs, bake AO/PBR atlases, and export optimized `< 100`-draw-call `.glb` kits. | Reusable 3D technical-art studio for **`AI_World`** (Flagship 3D Machine Rooms) and **`AI_Video_Generator`** (3D YouTube intros & animations). |
| **[OpenDCAI/GameFactory-3A](https://github.com/OpenDCAI/GameFactory-3A)** | ★ 1.4k · `Apache-2.0` | `agent_skills/`, `engine_adapters/` (`three.js`, `Blender`, `UE5`, `Unity`, `Godot`), `models/`, `pipeline/`, `docs/GameFactory3A-Motion/` (Puppeteer rigging + MoMask motion) | Blueprint for **Photo → 3D Textured Mesh → Auto-Rig → Motion Retargeting** (`Walk`, `Sprint`, `Glide`, `Interact`, `BiometricScan`) into Three.js/VRM, while keeping clean engine adapters if you ever ship a UE5/Unity desktop edition. | Reusable character + motion generation factory for any 3D game, digital twin, or simulation client. |
| **[gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills)** | ★ 11.8k · `Apache-2.0` | `skills/` (79 engine-checked skills), `router/`, `evals/`, `templates/` | Extract the **Three.js**, **Third-Person Camera**, **Mobile Virtual Joystick**, **Spatial HUD**, and **Asset Normalization** skills into `.agents/skills/gamedev-threejs/` so agents build buttery 60 fps mobile gameplay on the first pass. | Reusable across **`AI_World`** (Levels 2–5 bespoke topic games) and any Phaser/PixiJS/Godot/Unity prototype. |
| **[Donchitos/Claude-Code-Game-Studios](https://github.com/Donchitos/Claude-Code-Game-Studios)** | ★ 41.2k · `MIT` | `.claude/` (49 studio agents + 75 workflow skills), `design/game-brief.md`, `production/`, `studio-tests/` | Adopt its 1-page `game-brief.md` spec format and specialist review checklists (Level Designer, Mobile UX Lead, Performance Profiler, Playtest QA) when designing each of the 6 World Zones and Temple-Run sky-bridges. | Turnkey game-prototyping harness whenever you spin up new educational or commercial web/mobile games. |

---

### Group 2: Multi-Agent Harnesses, Swarms, Self-Improvement & CLI Subscription Routing

| Repository | Stars / License | Key Directories & Tools | How `Sudeep-DigitalTwin` Uses It | How to Reuse in Future Applications |
|---|---|---|---|---|
| **[ai-timon/timon](https://github.com/ai-timon/timon)** | ★ 801 · `AGPL-3.0` | `orchestrator/`, `desktop/`, `HOST_MODE.md`, `AGENTS.md` | Architectural reference for running an AI agent team on your own machine **consuming your existing paid CLI subscriptions** (`Claude CLI` + `Antigravity CLI`) with human approval gates. *(Kept strictly external due to `AGPL-3.0`; our `HybridLLMRouter` is written clean-room in Python).* | Install Timon as a standalone desktop orchestrator to monitor local CLI workers across multiple repos. |
| **[paperclipai/paperclip](https://github.com/paperclipai/paperclip)** | ★ 117.7k · `MIT` | `server/`, `ui/`, `cli/`, `packages/`, `adapter-plugin.md` | Inspires the **Agent Org-Chart, Heartbeat Telemetry & Token Budget Schema** rendered on the 3D Holographic Command Table in **Zone 1 (Command Nexus)** where your 5 AI Robot Agents report live status. | Full open-source control plane for managing enterprise AI agent teams in Forward-Deployed Engineering (FDE) engagements. |
| **[ruvnet/ruflo](https://github.com/ruvnet/ruflo)** | ★ 82.6k · `MIT` | `ruflo/`, `crates/`, `plugins/`, `v3/`, `SKILL.md` | Reference patterns for **multi-agent swarm handoffs** (Research Drone → Architect Mech → Sonnet QA Bot) and episodic vector memory indexing. | Reusable multi-agent swarm & federation harness for complex multi-repo coding or enterprise automation. |
| **[google-research/harness2](https://github.com/google-research/harness2)** | ★ 25.5k · `Apache-2.0` (`arXiv:2610.14224`) | `harness2/`, `docs/BENCHMARKS.md`, `scripts/` | **Propose–Probe–Compose** recursive harness optimization: paired with `OpenJarvis` nightly traces so Jarvis evaluates and upgrades its own retrieval/prompt/tool harnesses without fine-tuning weights! | High-leverage self-improving agent wrapper for **`AI_KnowledgeBuilder`** ("Score & Improve") and client RAG/Agent deployments. |

---

### Group 3: Software Engineering Rigor, Security/Browser QA & YouTube Growth

| Repository | Stars / License | Key Directories & Tools | How `Sudeep-DigitalTwin` Uses It | How to Reuse in Future Applications |
|---|---|---|---|---|
| **[mattpocock/skills](https://github.com/mattpocock/skills)** | ★ 334.5k · `MIT` | `skills/`, `.agents/`, `SCOPE.md` | Core composable engineering skills (vertical slices, strict TDD, domain-first design, clean PR slicing) vendored into `.agents/skills/engineering-core/` for all worker AIs. | Default `.agents` baseline for every TypeScript & Python repository you start. |
| **[vercel-labs/skills](https://github.com/vercel-labs/skills)** | ★ 41.3k · `MIT` · v1.9.1 · *not forked; requested 2026-11-29* | `src/` (CLI + API), `skills/find-skills/`, `docs/` | The Agent Hub's tool for listing, using and (through the intake gate) installing skills, pinned, telemetry off, project scope only ([15](15-AGENT-HUB.md), ADR-016). | The same hub for any repo: publish your own skills and install others safely. |
| **[garrytan/gstack](https://github.com/garrytan/gstack)** | ★ 142.8k · `MIT` | `/office-hours`, `/autoplan`, `/plan-eng-review`, `/plan-design-review`, `/review`, `/qa`, `/gstack-ship`, STRIDE/OWASP security audits | Powers pre-merge **Trust-Boundary & OWASP Security Reviews** on **Zone 6 (Privacy World)** and automated real-browser QA checks before tagging milestones (`SDT-M0`–`SDT-M7`). | Drop-in virtual Staff Eng + Security Officer + QA Lead across all your SaaS and enterprise repos. |
| **[Jakeschincariol/youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill)** | ★ 7.8k · `MIT` | `skills/yt-*` (11 skills: 21-hook scriptwriter, paired title+thumbnail linter, retention analyzer, transcript-to-EDL, Shorts cutter, niche outlier finder) | Vendored into `.agents/skills/youtube-showcase/` (`SDT-GEN-002`) to turn deterministic 60fps walkthrough captures of **Sudeep’s Digital World** into viral YouTube launch videos & 60s Shorts. | Direct content-growth engine for **`AI_Video_Generator` (`App 3`)** and personal brand building! |
| **[latent-spaces/brag](https://github.com/latent-spaces/brag)** | ★ 22.8k · `MIT` (music CC BY 4.0) | `skills/brag-slim/SKILL.md` (one file), `skills/brag/` + Hyperframes | Brag Studio: Studio-Cam makes a 20-second launch video for every public original repo and each milestone, gated by privacy checks and your approval ([14 §5](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)). | A launch video for any app you ship, in one command. |
| **[taoufik123-collab/claude-watch](https://github.com/taoufik123-collab/claude-watch)** | ★ 1.2k · `MIT` | `scripts/` (frames, hook, pacing, report), `SKILL.md` | Watch-Memory: YouTube and local videos become timestamped notes in your Second Brain; also reviews our own videos before you see them ([14 §4](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)). | Any app that has to understand video: research digests, bug-repro recordings, content analysis. |

---

## 3. Quick Reuse Decision Cheat-Sheet (For Future Projects)

- **Building a new 3D Web / Mobile World or Game?** → Combine `AI_World` core (`R3F 9 + SimClock + VRM`) + `arjun988/blender-skills` + `gamedev-skills/awesome-gamedev-agent-skills` + `OpenDCAI/GameFactory-3A`.
- **Building a Local-First Personal or Enterprise Agent Backend?** → Combine `Sudeeparyan/OpenJarvis` + `Sudeeparyan/SecondBrain` + `Sudeeparyan/billion-context` + `google-research/harness2`.
- **Running Multi-Agent Parallel Development Across CLIs?** → Combine `ai_world/_board/board.py` + `mattpocock/skills` + `garrytan/gstack` + `paperclipai/paperclip` telemetry (with `ai-timon/timon` as optional host desktop monitor).
- **Launching Devlogs / YouTube Educational Series?** → Combine `AI_World` `capture.mjs` (60/60 deterministic frames) + `Jakeschincariol/youtube-agent-skill`.

---

## 4. Verified Facts (2026-11-28)

- **`Sudeeparyan/OpenJarvis`:** Fork of `open-jarvis/OpenJarvis`, `Apache-2.0`, ~84 MB, Python `>=3.11,<3.14`, **32** module packages under `src/openjarvis/`.
- **`Sudeeparyan/billion-context`:** Fork of `ranxianglei/billion-context`, ~76 MB, **Node `>= 20` npm package** with `MIT` licence declared in `package.json` (GitHub API reports `NOASSERTION`); ships `bili` and `bili-proxy` binaries with `./client`, `./server`, and `./dsh` exports.
- **`Sudeeparyan/SecondBrain` & `Sudeeparyan/sudeeparyan.github.io`:** Owner’s own repositories; neither currently includes a `LICENSE` file.
- **Antigravity CLI & SDK:** Official CLI reference confirms headless `agy -p` / `--print`, `--output-format text|json|stream-json`, `--json-schema`, and `--print-timeout`; official **`google-antigravity`** Python SDK (`Agent` + `LocalAgentConfig`, read-only by default) also exists.
- **Round 2 licence checks (LICENSE files opened):** `billion-context` is **MIT** in its LICENSE file (GitHub shows NOASSERTION); `GitNexus` is **PolyForm Noncommercial** (tool only); `the-delegation` is MIT for code with assets under separate terms; `personaplex` code is MIT with a separate model licence; `llm-council`, `kevinbadi/blender-skills` and `Audio2Face-3D` have no top-level licence (pattern or research only).

---

## 5. Future-App Reuse Kits (Drawn From All 230 Repos)

Each kit is a tested combination you can start a new app with. *Own* = your repo. Licence verdicts from [11 §4](11-GITHUB-REPO-INVENTORY.md) apply (R24).

| # | Kit | Start from | Add | Pattern only / keep outside |
|---:|---|---|---|---|
| 1 | **3D web world or game** | `AI_World` engine (R3F + SimClock + VRM + `capture.mjs`) | `awesome-gamedev-agent-skills`, `arjun988/blender-skills`, `GameFactory-3A`, `earshot` (sound), `pretext` (labels) | `Claude-Code-Game-Studios` brief flow; `the-delegation` agent office |
| 2 | **Personal or enterprise agent backend** | `OpenJarvis` + own `SecondBrain` | `billion-context`, `markitdown`, `code-review-graph`, `modelcontextprotocol/servers`, own `DSW-Local-RAG` | `ruflo` swarm hand-offs |
| 3 | **Document ingestion service** | own `Sudeep_final_submission` (confidence scores) | `markitdown`, `Unlimited-OCR` (research) | own `Sudeep-wiki` compile step |
| 4 | **Multi-agent dev workforce** | `ai_world/_board` + `/loop` resume runner | `mattpocock/skills`, `agent-rules-books`, `gstack`, `spec-kit` | `paperclip` budgets; `timon` (AGPL, run separately) |
| 5 | **Career automation** | own `template-resume-automation` | `career-ops` and `ai-job-search` ideas (MIT) | `dossier` (AGPL, run separately) |
| 6 | **Voice and avatar** | VRM visemes + own `3d-car` photo pipeline | `voicebox` | `personaplex`, `Audio2Face-3D` (research), `kevinbadi` multi-photo (no licence) |
| 7 | **Content and video** | `claude-code-video-toolkit` + `brag` (`/brag-slim`: 20 s launch video per project) | `claude-watch` (video → notes and self-review), `video-editing-skill`, `youtube-agent-skill`, `linkedin-agent-skill` | `lemo-opuscar` (check its own terms) |
| 8 | **UI quality** | `impeccable` detector in CI | `modern-web-guidance`, `taste-skill`, `emilkowalski/skills`, own `accessibility-auditor` | `hallmark`, `awesome-design-md` |
| 9 | **Self-improving agents** | `harness2` + OpenJarvis skill optimisation | `AgentPilot`, `agent-lightning`, `Soup` (after evals are stable) | `llm-council` (no licence) |
| 10 | **Enterprise FDE demos** | own `TRACE` + `AWS_Integration` | own `ICARE` (visible agents), own `accessibility-auditor`, `adk-recipes` | — |
| 11 | **Teaching and learning products** | own `AI_2027` pack + own `DSA` 3D walkthroughs | `AI_World` levels; learning-library forks as reading lists | — |
