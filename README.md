# Sudeep’s Digital World (`Sudeep-DigitalTwin`)

> **Status:** `IMPLEMENTATION: ON` (since 2026-11-28, see [TASKS.md](TASKS.md)). Sprint 0 is done and Sprint 1 is in progress; the live status is on [BOARD.md](BOARD.md).

A mobile-first, playable **3D Cognitive Digital Twin & Second Brain**, **Self-Simulation & Mistake-Prevention Engine**, **Life & Career Odyssey (School → University → Industry → Future)**, and **~230 Floating GitHub Repositories Universe** where **Sudeep is the playable human protagonist** working alongside visibly distinct **3D AI Robot Agents** to store all personal knowledge, simulate future decisions before making mistakes, and execute relentlessly toward his goals.

---

## Run What Exists Today

```bash
npm install
npm run -w @sdt/world dev     # the world: http://127.0.0.1:5173  ·  Agent Hub: http://127.0.0.1:5173/hub
```

| Thing | How |
|---|---|
| **The 3D world** | Walk the Command Nexus with every public repo floating as an island ([apps/world](apps/world/README.md)) |
| **Agent Hub** | Every stored skill and robot: the `/hub` page, [docs/AGENT_HUB.md](docs/AGENT_HUB.md), or `uv run tools/agent-hub/hub.py search <words>` |
| **Ask Jarvis** | `uv sync --all-packages`, then `uv run python -m app ask "<question>"` or `uv run python -m app serve` ([services/jarvis-core](services/jarvis-core/README.md); answers through your Claude subscription today, citing your vault notes) |
| **Jarvis memory** | `uv run python -m app capture "<thought>"`, `uv run python -m app search "<words>"` ([services/jarvis-core](services/jarvis-core/README.md#memory-the-knowledge-vault); your SecondBrain vault, keyword search until Ollama is installed) |
| **Watch a video into memory** | In Claude Code in this folder: `/watch <video link> [why]` |
| **Launch video for a repo** | `/brag-slim` (your public, non-fork repos only; nothing is published without you) |

## Start Here (Map of Plan Documents)

| File | Purpose |
|---|---|
| **[VISION.md](VISION.md)** | Core agenda (**Knowledge Storage + Self-Simulation + Mistake Prevention + Goal GPS**), protagonist persona, 6 world zones, and Multi-Domain AI/FDE profile |
| **[AGENTS.md](AGENTS.md)** | Numbered rules (`R0`–`R26`) for every parallel AI worker (`claude`, `gemini` / Antigravity, `sonnet`) |
| **[CLAUDE.md](CLAUDE.md)** | Lead Architect cycle rules, review/merge gates, and parallel worker queue orchestration |
| **[BOARD.md](BOARD.md)** | Shared Agile status board: Inbox, Owner Questions (`Q1`–`Q23` so far), Agent Desks, Milestones (`SDT-M0`–`SDT-M7`), Ready Queue |
| **[TASKS.md](TASKS.md)** | `IMPLEMENTATION` switch + full Agile Sprint 0–7 backlog (`docs/plans/00..15-*.md`) with Task IDs (`SDT-<AREA>-<NNN>`), disjoint `touches`, and "Done when" checks |
| **[docs/plans/00-MASTER-ARCHITECTURE.md](docs/plans/00-MASTER-ARCHITECTURE.md)** | End-to-end system blueprint, monorepo folder tree, data contracts, and verification matrix |
| **[docs/plans/01-3D-WORLD-ZONES-AND-230-REPOS.md](docs/plans/01-3D-WORLD-ZONES-AND-230-REPOS.md)** | Spatial design of all 6 3D realms + GPU-instanced ~230 floating GitHub repos (`< 100` draw calls) + walk-inside 3D AST labs |
| **[docs/plans/02-AVATAR-AND-AI-ROBOT-CREW.md](docs/plans/02-AVATAR-AND-AI-ROBOT-CREW.md)** | GTA-inspired stylized-realistic Sudeep avatar pipeline (Photos → Blender MCP → VRM 1.0) + 5 stylized AI Robot Agent rigs |
| **[docs/plans/03-MOBILE-CONTROLS-AND-HUD.md](docs/plans/03-MOBILE-CONTROLS-AND-HUD.md)** | Dual mobile controls (**PUBG / Free Fire Free-Roam** + **Temple Run Pathway Runner**), `390×844` / `844×390` HUD, & 2D `/portfolio` fallback |
| **[docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md](docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md)** | Backend integration of `OpenJarvis` + `SecondBrain` + `billion-context`, Dual Persona Engine, 24/7 loop, & **Antigravity CLI + Claude CLI Token Router** |
| **[docs/plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md](docs/plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md)** | Owner-only Biometric Privacy World (WebAuthn Passkeys, AES-256-GCM encryption, milestone-gated doors, zero-leak `dist/` CI check) |
| **[docs/plans/06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md](docs/plans/06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md)** | Reuse catalog: the 4 must-vendor repos, the 11 reference repos you named (facts re-checked), and **10 reuse kits for future apps** drawn from all 230 repos |
| **[docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md](docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md)** | Step-by-step intake guide for Sudeep’s photos, persona dumps, past mistakes/decisions, featured repos, goals, and private vault secrets |
| **[docs/plans/08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](docs/plans/08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md)** | **North-Star Core:** Personal Knowledge & Mistake Ledger, 3-Timeline Counterfactual Self-Simulation Engine, 3D Chrono-Mirror Chamber, & Proactive Goal GPS |
| **[docs/plans/09-PLAN-AUDIT-AND-IMPROVEMENTS.md](docs/plans/09-PLAN-AUDIT-AND-IMPROVEMENTS.md)** | Audit round 1 (6 critical / 10 major / 8 minor) + **round 2** (what the repo inventory showed was missing), coverage scorecard, old → new task ID map |
| **[docs/plans/10-ARCHITECTURE-DECISIONS.md](docs/plans/10-ARCHITECTURE-DECISIONS.md)** | ADRs for stack, vendoring, hosting, contracts, storage, LLM routing, board, simulation framing, privacy, code graphs, self-improvement, machine events, Robot Factory, licences, video, and the Agent Hub (`ADR-001`–`ADR-016`) |
| **[docs/EXAMPLE_CODE.md](docs/EXAMPLE_CODE.md)** | Index of the **64 useful repos downloaded** into the git-ignored `example_code/` folder: source, commit, licence, and whether each is *use in the app*, *ideas only* or *research first* |
| **[docs/plans/11-GITHUB-REPO-INVENTORY.md](docs/plans/11-GITHUB-REPO-INVENTORY.md)** | **All 230 repos read and classified**: 97 originals (what each is, its top feature, its place in the world), 122 forks (upstream, stars, licence, verdict), 11 private (counted only), hygiene findings, the 12 flagship machine rooms |
| **[docs/plans/12-TOP-FEATURES-HARVEST.md](docs/plans/12-TOP-FEATURES-HARVEST.md)** | **The top features picked** from your own repos and your forks (`F-01`–`F-92`), how each is taken (vendor / reuse / adopt / pattern), where it appears in the world, and the task that builds it |
| **[docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)** | Agents that work for you all the time and improve themselves safely: Builders + Operators, the 12-robot roster, the **Robot Factory** (every agent gets its own robot style), daily schedule, improvement loop with gates and rollback |
| **[docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)** | Video in, video out: every video you watch becomes a timestamped Second Brain note (`claude-watch`), and every public project gets a 20-second launch video (`brag`), privacy-gated and owner-approved |
| **[docs/plans/15-AGENT-HUB.md](docs/plans/15-AGENT-HUB.md)** | Agent Hub: every stored skill and agent in one audited catalog, handed out with the `skills` CLI behind an intake gate. Browse it in [docs/AGENT_HUB.md](docs/AGENT_HUB.md) |

---

## Mandatory Core Repositories (Scheduled for Download in Task `SDT-OPS-002`)

When `IMPLEMENTATION: ON` is enabled in [TASKS.md](TASKS.md), Task `SDT-OPS-002` downloads and vendors these 4 required repositories into `vendor/` using `git subtree --squash` (with `private_vault/` git-ignored for personal notes):

1. **`Sudeeparyan/SecondBrain` (`main`)** → `vendor/SecondBrain/` — 5-Level PARA Markdown vault, `scripts/brain.py`, `.claude/skills/*`, and autonomous `librarian` agent.
2. **`Sudeeparyan/OpenJarvis` (`main`)** → `vendor/OpenJarvis/` — Stanford local-first personal AI backend (`src/openjarvis/`: daemon, memory, traces, evals, MCP, speech, scheduler).
3. **`Sudeeparyan/billion-context` (`master`)** → `vendor/billion-context/` — 5× token-compression engine for month-long single sessions across CLI agents and Jarvis threads.
4. **`Sudeeparyan/sudeeparyan.github.io` (`main`)** → read from a local, git-ignored clone (`example_code/core/portfolio-legacy`), **not vendored** since 2026-11-29 because it carries personal data (R16). The cleaned biography data lives in `packages/world-data/biography/`; repo data comes from the live GitHub sync.

> Note: `Sudeeparyan/OpenJarvis` and `Sudeeparyan/billion-context` are forks of `open-jarvis/OpenJarvis` and `ranxianglei/billion-context` (recorded in `vendor/MANIFEST.json`).

---

## Multi-Agent Parallel Execution Strategy

Modeled directly on your proven `C:\Users\sudee\Desktop\ai_world` architecture:
- **One Shared Board (`BOARD.md` + `_board/board.py`):** Atomic task claiming so two AIs never collide.
- **Isolated Agent Desks (`_desks/gemini/`, `_desks/sonnet/`):** Git worktrees with disjoint `touches` verified automatically.
- **Always On, Always Improving:** a `/loop` resume runner keeps builders working across quota resets, and the Jarvis daemon runs the operator agents on a daily schedule, both behind owner-set budgets and approval gates ([13](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)).
- **Dual CLI Subscription Consumption:** Dev tasks and runtime Jarvis background workflows route across **local OpenJarvis (Ollama/vLLM)**, **Claude CLI (`claude -p`)**, and **Antigravity CLI (`agy`)** before touching paid cloud API keys.
