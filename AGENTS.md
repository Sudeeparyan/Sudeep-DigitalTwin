# AGENTS.md — Rules for Every AI Worker in `Sudeep-DigitalTwin`

> **Adapted from `C:\Users\sudee\Desktop\ai_world\AGENTS.md` & `AI_World\AGENTS.md` for `Sudeep-DigitalTwin`.**
> Read **[TASKS.md](TASKS.md)** first every session: while `IMPLEMENTATION: OFF` is set there, **NO AI may write application code, install packages, or run modifying setup scripts**—only planning, research, and Markdown reviews are allowed.

---

## 0. Precedence & Implementation Gate

- **R0. Implementation Switch Wins.** Check line 7 of [TASKS.md](TASKS.md). While `IMPLEMENTATION: OFF`, do not create `.ts`, `.tsx`, `.js`, `.py`, `package.json`, or run `git clone` / `npm install` / `pip install`. Only `.md` plan refinements or owner-requested research are allowed until the owner flips `IMPLEMENTATION: ON`.

---

## 1. Team Roster & Isolated Desks

| Agent Name | Tool / CLI | Role | Worktree Desk | Dev Ports |
|---|---|---|---|---|
| **`claude`** | Claude Code CLI (Opus) | Lead Architect, 3D Engine, Mobile Controls, OpenJarvis, Privacy Vault, Reviews & `--no-ff` Merges | Main repo (`Sudeep-DigitalTwin`) | `8140–8155` |
| **`gemini`** | Antigravity CLI / IDE (Gemini Pro + Blender MCP + Imagen) | Deep Research, 230-Repo Sync, Blender MCP 3D Avatar/Robots/Assets, Textures, Eval Datasets | `_desks\gemini\Sudeep-DigitalTwin` | `8132` |
| **`sonnet`** | Claude Code Subagent (Sonnet) | Fast Parallel Tasks: Schemas, 2D `/portfolio` Parity, Playwright Mobile/Desktop QA, Privacy Scans | `_desks\sonnet\Sudeep-DigitalTwin` | `8137` |
| **`owner`** | Sudeep | Approves Plans, Art Bible, Vault Passkeys, Deployment & Paid APIs | — | `8110` |

### Area Routing Matrix

| Agent | Assigned Task Areas (`SDT-<AREA>-<NNN>`) |
|---|---|
| **`claude`** | `OPS` (board/infra), `WLD` (3D zones & engine), `AVT` (rigging/VRM integration), `MOB` (PUBG/Temple-Run controls & Capacitor), `JRV` (OpenJarvis/RAG/CLI router), `SIM` (self-simulation, mistake shield & goal GPS), `PRV` (WebAuthn & E2EE vault), `DOC` (specs) |
| **`gemini`** | `RES` (research), `REPO` (230-repo indexing & AST metadata), `BLD` (Blender MCP 3D modeling & baking), `IMG` (PBR textures, turnarounds, holo-cards), `GEN` (eval/simulation golden datasets & audio) |
| **`sonnet`** | `QA` (Playwright, Vitest, draw-call & privacy checks), `UI` (HUD panels, simulation UI, 2D `/portfolio` fallback, search modals), `DATA` (portfolio/decision-ledger extractors & Zod validators) |
| **`owner`** | `OWN` (context batches, likeness approvals, real-phone playtest, the Owner Questions on BOARD.md) |

---

## 2. The Execution Loop (Once `IMPLEMENTATION: ON`)

- **R1. Claim Exclusively via Board.** Run `python _board\board.py next --as <name>`. Never self-assign by hand-editing `BOARD.md` or `TASKS.md`. Skip any `OWNER` task.
- **R2. Respect Board Folder & Branch.** `claude` works on `task/<ID>` from `origin/main`; workers work in `_desks\<name>\Sudeep-DigitalTwin` on `lane/<name>/<ID>`.
- **R3. Read Before Writing.** Read the task brief (`docs/plans/briefs/<ID>.md`), [VISION.md](VISION.md), and the relevant architecture plan in `docs/plans/00..13-*.md`. Touch **only** the paths listed in the task’s `touches`.
- **R4. Checkpoint Every 30 Minutes.** Commit small working steps (`<ID>: <concise summary>`), push your branch, and record `python _board\board.py note <ID> "resume here: <done>, next: <todo>" --as <name>` so another session or CLI agent can resume seamlessly if a 5-hour CLI quota resets.
- **R5. Context Compaction (`billion-context`).** When context reaches ~60%, checkpoint (R4), compact via `billion-context` / `/compact`, and resume from `board.py next`.
- **R6. Definition of Done.** Run every check in the task’s "Done when", inspect screenshots at `1440×900` (desktop), `390×844` (mobile portrait), and `844×390` (mobile landscape), write `RESULT.md` with real command outputs, push, and run `board.py done <ID> --as <name> --pr <url>`.
- **R7. Two-Strike Stop Rule.** If the same verification command fails twice in the exact same way, stop, log the command and error in `board.py block <ID> "<reason>" --as <name>`, and escalate.

---

## 3. Hard Architecture, Performance & Privacy Rules

- **R10. Write Only in Your Desk.** Workers never modify the main folder or another worker’s desk.
- **R11. Revertable Git History.** Never work directly on `main`. Never force-push or squash pushed history. Only `claude` merges to `main` via `git merge --no-ff -m "Merge <branch>: <ID> <title>"` after full verification, and tags completed milestones (`git tag -a SDT-M<n>`).
- **R12. Never Delete.** Never run destructive deletes on tracked or legacy assets; move superseded files to `_backup\<YYYY-MM-DD>-cleanup\` with a `MANIFEST.json` SHA-256 entry.
- **R12a. Crypto-Erase Exception.** Private vault entries may be crypto-erased on the owner's instruction: key destroyed, ciphertext removed, backups rotated. This covers secrets and GDPR requests about people in `people/` ([ADR-009](docs/plans/10-ARCHITECTURE-DECISIONS.md)). It never applies to code or public assets.
- **R13. Pure Domain Logic.** XP, skill unlocks, streak rules, spline runner scoring, and vault access gates live in pure TypeScript/Python domain modules—never inside Three.js meshes, shaders, or camera hooks.
- **R14. `< 100` Draw Calls Budget.** Every 3D zone must render in **under 100 draw calls** on Standard & Mobile tiers (using `InstancedMesh`, merged static geometry, and baked atlases). Any PR raising draw calls above budget fails `shots.mjs`.
- **R15. Protagonist vs. Robot Visual Rule.** **Sudeep is the only human avatar** in the world. All AI agents (`Jarvis`, `Opus`, `Gemini`, `Sonnet`, `Librarian`, future subagents) must be visibly **stylized robotic/cybernetic entities**—never human clones. Every new agent gets its robot from the **Robot Factory** ([ADR-013](docs/plans/10-ARCHITECTURE-DECISIONS.md)), never a human model.
- **R16. Zero Private Vault Leakage (`CRITICAL`).** `private_vault/`, `private_inputs/`, `.env`, reference photos (until explicitly approved for public avatar textures), and personal `SecondBrain` notes (`00-inbox`, `daily`, `people`) are strictly git-ignored and **must never appear in `apps/world/dist/`**—not even in comments or source maps. `scripts/privacy-scan.mjs` enforces this on every build.
- **R17. Capital Drive Letter on Windows Vite Builds.** Always run PowerShell Vite/Playwright commands from `C:\...` (uppercase `C:`) to avoid Windows path casing bugs in Vite HTML proxies.
- **R18. CLI-First Token Economy.** Never wire paid cloud LLM calls without routing through `HybridRouter` (`local OpenJarvis` → `Claude CLI` / `Antigravity CLI` → owner-approved API fallback with hard daily spend cap).
- **R19. Facts & Licences Only.** Never fabricate repo counts, metrics, test outputs, or quotes. Every 3D asset, motion clip, font, or HDRI requires a CC0 / MIT / Apache-2.0 / Owner-authored entry in `licences.json` and `CREDITS.md` (keep AGPL tools like `timon` strictly external).
- **R20. Contracts First.** Shared data shapes change only through `packages/world-data/schema/*.schema.json` ([ADR-004](docs/plans/10-ARCHITECTURE-DECISIONS.md)). Never hand-edit generated Zod or Pydantic files.
- **R21. Privacy Scan From Day One.** `scripts/privacy-scan.mjs` runs in CI from Sprint 1 (`SDT-QA-001`). A failing scan blocks merge and deploy.
- **R22. Subscription CLIs Are Owner-Only.** Claude CLI and Antigravity CLI/SDK tiers run only in authenticated owner mode, on the owner's machine, for personal use. Never expose them to public visitors ([ADR-006](docs/plans/10-ARCHITECTURE-DECISIONS.md)).
- **R23. Self-Improvement Stays Inside Its Fence.** The improvement loop may change prompts, skills, retrieval settings, routing and tool allowlists only after passing its eval gate, and must keep a rollback. It never edits the privacy gate, vault code, these rules, budgets or cloud-tier switches, never publishes or sends anything, and never trains weights without owner approval ([ADR-011](docs/plans/10-ARCHITECTURE-DECISIONS.md), [13 §5](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)).
- **R24. Licence Verdicts Are Binding.** Before copying any file from another repo, check its verdict in [11 §4](docs/plans/11-GITHUB-REPO-INVENTORY.md). Only *Vendor* and *Copy skills* rows may enter this repo; *Pattern*, *Tool*, *External*, *Learn* and *Skip* rows contribute ideas only ([ADR-014](docs/plans/10-ARCHITECTURE-DECISIONS.md)). The local, git-ignored `example_code/` folder ([docs/EXAMPLE_CODE.md](docs/EXAMPLE_CODE.md)) is for reading; copying from it follows the same tiers, never installs or runs anything without a task brief, and every copied file is credited in `CREDITS.md`.
- **R25. Video In, Video Out ([14](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md), ADR-015).** Watch notes go to the owner's private vault and owner index only. Audio is transcribed locally; a cloud Whisper call needs the owner's flag for that one video. Launch videos are made only from public repos the owner authored (never forks, never private code), pass the privacy gates and a self-watch review, and are published only after the owner approves. Agents never install plugins globally or add hooks to the owner's user settings.
- **R26. Skills Are Code ([15](docs/plans/15-AGENT-HUB.md), ADR-016).** No skill from outside this repo enters the project, and none is installed, without the Agent Hub intake gate and the owner's approval. The `skills` CLI runs pinned (`npx skills@1.9.1`), with `DISABLE_TELEMETRY=1` and `DO_NOT_TRACK=1`, at project scope only: never `-g`/`--global`, never `--all`, never `-y` on an unreviewed source, and never the upstream `find-skills` auto-install. A change to any stored skill keeps `python tools/agent-hub/hub.py audit` and `build --check` green.

---

## 4. Naming Conventions

- **Task ID:** `SDT-<AREA>-<NNN>` (e.g., `SDT-WLD-004`, `SDT-MOB-001`, `SDT-PRV-002`)
- **Review Fix ID:** `SDT-<AREA>-<NNN>-FIX1`
- **Milestone Tag:** `SDT-M0` through `SDT-M7`
- **Owner Question:** `Q1`, `Q2`, … (tracked in [BOARD.md](BOARD.md))
