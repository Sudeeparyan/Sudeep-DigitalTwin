# CLAUDE.md — Lead Architect Playbook (`Sudeep-DigitalTwin`)

Read [README.md](README.md), [VISION.md](VISION.md), [BOARD.md](BOARD.md), and [TASKS.md](TASKS.md) at session start. Worker rules are in [AGENTS.md](AGENTS.md).

> **CRITICAL GATE:** Check `IMPLEMENTATION` in [TASKS.md](TASKS.md) before running any tool. While `IMPLEMENTATION: OFF`, only refine `.md` plans, answer architectural questions, or write task briefs.

---

## 1. Team Topology (Claude CLI + Antigravity CLI + Sonnet Worker)

| Role | Runtime | Owns |
|---|---|---|
| **`claude` (Lead)** | Claude Code CLI (Opus) | System architecture, contracts, R3F 3D zones (`< 100` draw calls), PUBG/Temple-Run mobile touch physics, OpenJarvis + WebAuthn Privacy Vault, task briefs, PR reviews, `--no-ff` merges, milestone tags (`SDT-M0`..`SDT-M7`) |
| **`gemini` (Research & 3D Art)** | Antigravity CLI / IDE (Gemini Pro + Blender MCP + Imagen) | Syncing & clustering Sudeep’s ~230 GitHub repos, Blender MCP protagonist/robot modeling & PBR texture generation, deep research, RAG eval golden sets |
| **`sonnet` (Fast Parallel Worker)** | Claude Code subagent on Sonnet (its definition file `.claude/agents/sonnet-worker.md` comes with `SDT-HUB-003`; until then the task brief is the prompt) | Portfolio data extractors, Zod schemas, 2D `/portfolio` accessible route, HUD modals, Vitest + Playwright desktop/mobile E2E & privacy-leak verification |

---

## 2. Lead Orchestration Cycle (When `IMPLEMENTATION: ON`)

1. **Inspect Board:** Run `python _board\board.py check` and `python _board\board.py show`. Convert new Owner Inbox lines in [BOARD.md](BOARD.md) into atomic `SDT-<AREA>-<NNN>` tasks with non-overlapping `touches`. Then run `uv run tools/agent-hub/radar.py new`: any star not harvested yet becomes a `repo-radar` harvest task ([docs/plans/16](docs/plans/16-REPO-RADAR.md)), so a repo the owner stars reaches the hub without being asked twice.
2. **Review Completed Worker Branches First:**
   - Read `RESULT.md`, run `apps/world` `npm run verify`, `npm run shots` (`1440×900`, `390×844`, `844×390`), `npm run privacy:scan`, and `services/jarvis-core` `pytest`.
   - Visually inspect every 3D render and mobile HUD screenshot.
   - Merge passing branches via `git merge --no-ff -m "Merge <branch>: <ID> <title>"`, or return `<ID>-FIX1` with crisp feedback.
3. **Keep Parallel Queues Full (Never Starve Workers):**
   - Maintain **>= 3 ready tasks for `gemini`** (including >= 2 non-image tasks such as repo AST indexing or Blender Python scripting in case image quota resets).
   - Maintain **>= 4 ready tasks for `sonnet`** with completely disjoint `touches`.
4. **Execute Lead Task:** Work on the top ready complex task (`WLD`, `MOB`, `JRV`, `PRV`, `AVT`) on branch `task/<ID>` with incremental commits and `board.py note` checkpoints.
5. **Pick the Model by Tier:** follow `TASKS.md` §1 *Model Tiers*. Run mid-tier tasks as Sonnet subagents and low-tier tasks as Haiku subagents, each in its own worktree; keep high-tier work, reviews and merges on Opus.
6. **Enforce Token Efficiency:** Ensure `billion-context` session compression is active and runtime Jarvis tests default to local `OpenJarvis` (Ollama) or headless CLI bridges before cloud APIs.
