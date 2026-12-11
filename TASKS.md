# TASKS.md — Master Agile Backlog (`Sudeep-DigitalTwin`)

Read [AGENTS.md](AGENTS.md) and [VISION.md](VISION.md) first. Designs live in `docs/plans/00..15-*.md`; the audits (rounds 1 and 2) and the old → new ID map are in [09-PLAN-AUDIT-AND-IMPROVEMENTS.md](docs/plans/09-PLAN-AUDIT-AND-IMPROVEMENTS.md). Tasks marked 🆕 come from the repo inventory and feature harvest ([11](docs/plans/11-GITHUB-REPO-INVENTORY.md), [12](docs/plans/12-TOP-FEATURES-HARVEST.md), [13](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), [14](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)).

## Implementation Switch (Owner Only)

`IMPLEMENTATION: ON (SDT-M0, 2026-11-28, owner in chat: "start the development implementation and build the application")`

> While `OFF`, AI assistants may **only plan, research, and update Markdown documentation**: zero application code, package installs, repo clones, or modifying scripts. Change to `IMPLEMENTATION: ON (SDT-M0, YYYY-MM-DD, owner)` when ready to execute.

`RUNNER: OFF` (the always-on builder runner from `SDT-OPS-007`; the owner sets `ON` once that task is merged, and `OFF` stops every builder at its next step)

---

## 1. Agile Operating Model

- **Value first:** the core agenda (store knowledge → simulate yourself → avoid mistakes → reach goals) ships in Sprints 1–2; the 3D world grows around it.
- **Walking skeleton first:** Sprint 1 ends with a thin end-to-end slice: phone opens the world, a placeholder avatar walks, all repos float, the Twin answers from real data.
- **Sprint cadence:** 1 week (owner may change). **Monday:** `claude` plans the sprint, and the Twin runs a *Weekly Bandwidth Simulation* on the plan once `SDT-SIM-002` exists. **Friday:** review, retro, and prediction-vs-reality calibration.
- **WIP limit:** 1 task in progress per agent. Story points: 1 (hours) · 2 (half day) · 3 (a day) · 4–5 (2–3 days); anything larger is split.
- **Definition of Ready:** brief exists in `docs/plans/briefs/<ID>.md`, `touches` disjoint from all ready/in-progress tasks (`board.py check`), dependencies merged, owner inputs available.
- **Definition of Done:** every "Done when" check run in-session with real output in `RESULT.md`; `privacy-scan` clean; screenshots at `1440×900`, `390×844`, `844×390` for anything visible; pushed; reviewed and merged `--no-ff` by `claude`.

### Model Tiers (owner, 2026-11-28: "high model for higher tasks, low model for low-end tasks")

`claude` (Opus) plans, briefs, reviews and merges everything. Each task runs on the cheapest model that can do it well:

| Tier | Runs on | Task kinds | Examples |
|---|---|---|---|
| **High** | `claude` itself, or an Opus subagent | Architecture, contracts, risky infra, 3D engine, controls, backend, security, every review and merge | `OPS-001/002/003/007`, `DATA-001`, `WLD-*`, `AVT-*`, `MOB-*`, `JRV-*`, `SIM-*`, `PRV-*` |
| **Mid** | Sonnet subagent (board agent `sonnet`) | Research spikes, extractors, UI panels, test suites, repo sync | `RES-*` (while Gemini is not running), `DATA-002`, `UI-*`, `QA-001..004/006`, `REPO-*` |
| **Low** | Haiku subagent (board agent `sonnet`, tag `tier:low`) | Mechanical work with an exact recipe: scans, manifests, data entry from a doc, formatting | `QA-005`, `DATA-003`, `CREDITS.md` listings |
| **Gemini** | Antigravity, started by the owner | Blender MCP, image generation, audio/media; research when it is running | `BLD-*`, `IMG-*`, `GEN-*` |

**Escalation:** if a task fails review twice at its tier, the next attempt runs one tier up (`<ID>-FIX2` → higher model). **Never down-tier** security, privacy or contract work.

### Area → Agent Routing (single source; IDs must match)

| Agent | Areas |
|---|---|
| `claude` | `OPS` `WLD` `AVT` `MOB` `JRV` `SIM` `PRV` `DOC` |
| `gemini` | `RES` `REPO` `BLD` `IMG` `GEN` |
| `sonnet` | `QA` `UI` `DATA` |
| `claude` (Agent Hub) | `HUB` (catalog and intake are high tier; the 2D page `SDT-HUB-004` goes to `sonnet`) |
| `owner` | `OWN` |

---

## 2. Milestones

| Milestone | Sprint | Outcome |
|---|---|---|
| `SDT-M0` | 0 | Board, CI, vendored repos, and de-risking spikes answered |
| `SDT-M1` | 1 | **Walking skeleton + Knowledge Vault** (capture anything, search it, see all repos in 3D) |
| `SDT-M2` | 2 | **Self-Simulation MVP + Digital Twin** (decision ledger, mistake shield, 3-branch simulation, Twin chat) |
| `SDT-M3` | 3 | Your photo-based avatar + 5 robot agents |
| `SDT-M4` | 4 | All world zones, every repo walkable, Chrono-Mirror chamber, preview deploy |
| `SDT-M5` | 5 | PUBG/Free Fire + Temple Run controls, passed on a real phone |
| `SDT-M6` | 6 | 24/7 Goal-GPS daemon, voice, Privacy World |
| `SDT-M7` | 7 | iOS/Android app, full regression, launch |
| `SDT-M8` | 8 | **Repo Radar:** your stars and repos feed the best skills and processes into the hub and into every project ([16](docs/plans/16-REPO-RADAR.md)) |

---

## 3. Parallel Task Registry

### Sprint 0 — `SDT-M0`: Foundation & De-risking Spikes

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-OWN-001`** | `owner` | — | — | `private_inputs/`, `private_vault/` (git-ignored) | Context Batches 1–4 ([07](docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md)); install & log in to `claude` and `agy`; answer the Owner Questions on the board (Q1–Q23 so far). **Done when:** inputs present and questions answered on the board. |
| **`SDT-OPS-001`** | `claude` | Switch `ON` | 2 | `_board/`, `.gitignore`, `.githooks/` | Board per ADR-007 (Q7), `.gitignore` for private/secret paths, pre-commit secret & private-path guard, worker desks. **Done when:** `board.py check` exits 0; staging a dummy file in `private_vault/` is refused. |
| **`SDT-OPS-002`** | `claude` | `SDT-OPS-001` | 3 | `vendor/` | Vendor the 4 must-have repos as filtered snapshots (`vendor/sync.py`, ADR-002 as amended) + `vendor/MANIFEST.json` incl. fork upstreams. (Amended 2026-11-29: the portfolio snapshot was removed from this public repo, R16; 3 trees.) **Done when:** the trees present; manifest SHAs match `git ls-remote`; no `.env`/keys in `vendor/`. |
| **`SDT-OPS-003`** | `claude` | `SDT-OPS-001` | 2 | `package.json` (root), `pyproject.toml` (root), `.github/workflows/`, `.nvmrc`, `.python-version` | npm workspaces (`apps/*`, `packages/*`), uv workspace (`services/*`), CI jobs: verify, pytest, privacy-scan. **Done when:** CI green on empty workspaces. |
| **`SDT-RES-001`** | `gemini` | `SDT-OPS-002` | 2 | `docs/research/RES-001-openjarvis-map.md` | Map OpenJarvis's 32 modules to our needs; extension points; Windows + Python 3.12 + Ollama setup notes. **Done when:** every requirement in [04](docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) maps to a module or an explicit gap. |
| **`SDT-RES-002`** | `gemini` | `SDT-OPS-002` | 2 | `docs/research/RES-002-billion-context.md` | Verify `bili` / `bili-proxy` and exports (`./client`, `./server`, `./dsh`) for (a) CLI dev desks and (b) a Jarvis sidecar. **Done when:** tested command lines (scratch dir outside repo) + recommended pattern. |
| **`SDT-RES-003`** | `gemini` | `SDT-OWN-001` | 2 | `docs/research/RES-003-cli-bridges.md` | Verify `claude -p --output-format stream-json`, `agy -p --output-format stream-json --json-schema`, `google-antigravity` SDK, Claude Agent SDK; quota/rate-limit signals; terms of use. **Done when:** real outputs + failover signals documented. |
| **`SDT-RES-004`** | `gemini` | `SDT-OPS-001` | 2 | `.agents/`, `CREDITS.md` | Curated skill pack + `SKILL_ROUTER.md` ([06](docs/plans/06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md)), including the skills picked in [12](docs/plans/12-TOP-FEATURES-HARVEST.md) (F-21 `arjun988/blender-skills`, F-31, F-36, F-82–F-85); only licences allowed by [11 §4](docs/plans/11-GITHUB-REPO-INVENTORY.md) verdicts; no AGPL, GPL, PolyForm or unlicensed code. **Done when:** every area resolves 2–3 skills; licences listed. |
| **`SDT-RES-005`** | `gemini` | — | 2 | `docs/research/RES-005-avatar-likeness.md` | Compare 5 photo-likeness pipelines ([02 §3](docs/plans/02-AVATAR-AND-AI-ROBOT-CREW.md)): A–C plus **D** multi-photo service (e.g. Meshy; photos leave the machine, consent needed) and **E** an own pipeline modelled on your `3d-car` repo. **Done when:** comparison table + recommendation for Q1. |
| 🆕 **`SDT-OWN-003`** | `owner` | — | — | your GitHub account (outside this repo) | Repo hygiene ([11 §5](docs/plans/11-GITHUB-REPO-INVENTORY.md)): rotate any key that was in `ChatBot/.env`, then remove the file from that repo's history or archive the repo; answer `Q11`–`Q14`. **Done when:** key rotated (or confirmed never real) and questions answered on the board. |
| 🆕 **`SDT-QA-005`** | `sonnet` | `SDT-OPS-001` | 2 | `docs/security/owner-repo-secret-audit.md` | Read-only secret scan (gitleaks) of all 97 public original repos, cloned into a scratch folder outside this repo; findings listed by repo and file, **secret values never printed**. **Done when:** every repo has a result row; no secret value appears in the report. |
| 🆕 **`SDT-RES-006`** | `gemini` | — | 3 | `docs/research/RES-006-flagship-machines.md` | Machine designs for the 12 flagship labs ([11 §6](docs/plans/11-GITHUB-REPO-INVENTORY.md)) in the `AI_World` machine format (request, parts, switches, scenarios, analogy) + README drafts for flagship repos that lack one (drafts stay in the doc). **Done when:** 12 machine cards; every scenario cites a real file in its repo. |
| 🆕 **`SDT-RES-007`** | `gemini` | — | 2 | `docs/research/RES-007-code-graph.md` | Code-graph spike (F-42, F-43): `code-review-graph` (MIT) vs `GitNexus` (tool only) vs plain tree-sitter on 5 sample repos (Python, JS, TS, notebook, empty); time, output size, Windows setup, what a Lite Lab can draw. **Done when:** results table + recommended engine + graph → lab mapping. |
| 🆕 **`SDT-OWN-004`** | `owner` | — | — | `private_inputs/` (optional Takeout file) | Video questions `Q16`–`Q19` ([14 §8](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)); optionally drop a Google Takeout `watch-history.json` and mark which videos to keep. **Done when:** answered on the board. |

### Sprint 1 — `SDT-M1`: Walking Skeleton + Knowledge Vault

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-DATA-001`** | `sonnet` | `SDT-OPS-003` | 3 | `packages/world-data/schema/`, `packages/world-data/generated/` | JSON Schema single source + generated Zod & Pydantic for biography, repos, skills, goals, decision-ledger, prediction-receipt, world-state, agent-telemetry, vault-door, repo-curation, repo-graph, machine-events, agent-recipe, harness-registry (ADR-004, ADR-011–013). **Done when:** codegen check + round-trip tests pass. |
| **`SDT-REPO-001`** | `gemini` | `SDT-DATA-001` | 3 | `scripts/sync-github-repos.mjs`, `packages/world-data/repos/` | All public repos (219 on 2026-11-28) + optional private shells via owner PAT in `.env` (never shipped); 6 clusters; deterministic coordinates; file-tree summary per repo for Lite Labs. **Done when:** schema-valid entry for every public repo; two runs give identical output. |
| **`SDT-DATA-002`** | `sonnet` | `SDT-DATA-001`, `SDT-OPS-002` | 3 | `scripts/extract-portfolio.mjs`, `packages/world-data/biography/` | Extract Education, Experience, Projects, Skills, Certifications + profile summary from a local clone of the old portfolio (`example_code/core/portfolio-legacy`, git-ignored; not vendored, R16). **Done when:** field-level test against source; assets copied with licence rows. |
| **`SDT-QA-001`** | `sonnet` | `SDT-DATA-001` | 2 | `scripts/privacy-scan.mjs`, `packages/world-data/tests/` | Privacy scan v0 (canary tokens, private paths, emails, phones, keys) wired into CI **from day one** + contract tests. **Done when:** planted leak fails; clean tree passes. |
| **`SDT-JRV-001`** | `claude` | `SDT-RES-001`, `SDT-RES-003` | 5 | `services/jarvis-core/app/core/`, `services/jarvis-core/app/providers/` | `jarvis-core` extending OpenJarvis + 4-tier router (ADR-006), owner-only gate for Tiers 2–3, daily API cap. **Done when:** pytest for failover, budget and owner gate; live smoke per tier in `RESULT.md`. |
| **`SDT-JRV-002`** | `claude` | `SDT-JRV-001`, `SDT-DATA-001` | 5 | `services/jarvis-core/app/memory/`, `services/jarvis-core/app/ingest/` | **Knowledge Vault:** mount `private_vault/SecondBrain`, reuse `brain.py`, capture API (text + voice note from phone), hybrid search, knowledge-graph links, separate `public_index` / `owner_index`. **Done when:** capture searchable in < 60 s; 30-question recall eval ≥ 90%; public index cannot return owner chunks. |
| **`SDT-OPS-004`** | `claude` | `SDT-JRV-002` | 2 | `scripts/vault-backup/`, `docs/runbooks/vault-backup.md` | Encrypted vault backups to an owner-chosen private remote, restore drill, crypto-erase procedure (R12a). **Done when:** restore drill on a scratch vault is byte-identical. |
| 🆕 **`SDT-OPS-007`** | `claude` | `SDT-OPS-001`, `SDT-RES-003` | 3 | `_board/runner/`, `_board/lessons/`, `docs/runbooks/always-on-workforce.md` | Always-on builder runner ([13 §4.1](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)): `/loop 30m` resume prompt, lessons file per agent, night-shift task kinds, `RUNNER` stop switch, intention line on claim. **Done when:** a simulated quota pause resumes at the right step; `RUNNER: OFF` stops the next firing; owner runs the runbook once. |
| 🆕 **`SDT-DATA-003`** | `sonnet` | `SDT-DATA-001` | 2 | `packages/world-data/curation/` | Repo curation file from [11](docs/plans/11-GITHUB-REPO-INVENTORY.md) (group, era, top feature, place, flagship, fork verdict) + schema + test. **Done when:** every public repo has exactly one row; an unknown verdict fails the test; peer-project rows carry no personal names in captions (H6). |
| 🆕 **`SDT-RES-008`** | `gemini` | `SDT-OWN-001` | 2 | `docs/research/RES-008-voice-face.md` | Voice and face spike (F-23–F-25): `voicebox` clone quality from the owner's sample, `personaplex` (model licence, GPU need), `Audio2Face-3D` vs VRM visemes; Windows + GPU feasibility; consent rules for `Q14`. **Done when:** recommendation per feature with measured latency and licence notes. |
| **`SDT-WLD-001`** | `claude` | `SDT-OPS-003`, `SDT-REPO-001` | 5 | `apps/world/` (scaffold, `src/core/`, `src/world/`) | Port `AI_World` engine (input, physics, Player, avatar loader, `shots.mjs`, perf breakdown, `capture.mjs`) + **walking skeleton**: CC0 placeholder VRM, Nexus blockout, basic touch joystick, all repos as instanced islands. **Done when:** `npm run verify`; shots at 3 viewports; < 100 draw calls with all islands. |
| 🆕 **`SDT-OPS-008`** | `claude` | `SDT-OPS-003` | 2 | `.claude/skills/watch/`, `.claude/skills/brag-slim/`, `tools/skills/`, `.gitignore` | Project-scoped install of adapted `/watch` (`claude-watch`) and `/brag-slim` (`brag`) ([14 §3](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md), ADR-015, R25): vault target `private_vault/SecondBrain/00-inbox/watched/`, Windows-safe, local-first transcription, public non-fork repos only, pinned commits, no global plugin or hook. **Done when:** `/watch` on a public video writes a valid note into the vault inbox; `/brag-slim` refuses a fork and a private repo; no cloud upload without the flag; pre-commit and privacy scan pass. |
| 🆕 **`SDT-RES-010`** | `sonnet` | `SDT-OPS-008` | 2 | `docs/research/RES-010-video-in-out.md` | Measure Skim / Watch / Deep on 3 public videos, local Whisper on the GTX 1650, and one `/brag-slim` video of a small public original repo ([14](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)). **Done when:** time, tokens / quota and file sizes per depth; Whisper speed per model size; brag cost and wall time; go / no-go per piece. |
| 🆕 **`SDT-OPS-009`** | `claude` | `SDT-RES-010` | 3 | `.claude/skills/watch/`, `tools/skills/MANIFEST.json` | `/watch` fixes from [RES-010 §4 and §7](docs/research/RES-010-video-in-out.md): uniform-frame timestamps (`round=up`), scene frames spread over the whole video with a maximum gap, rolling YouTube auto-captions, hook microscope and frame 0 for short videos (gate 2), Deep default 12 frames. **Done when:** synthetic-video tests prove each fix. |
| 🆕 **`SDT-DATA-004`** | `claude` | `SDT-DATA-001` | 2 | `packages/world-data/schema/` (`watch-note`, `hook-pattern`, `trailer-manifest`; flat, as codegen reads it) | `WatchNote`, `HookPattern`, `TrailerManifest` contracts + generated Zod / Pydantic + fixtures (R20). **Done when:** fixtures validate in TypeScript and Python. |
| 🆕 **`SDT-HUB-001`** | `claude` | `SDT-RES-004`, `SDT-OPS-008`, `SDT-DATA-001` | 5 | `tools/agent-hub/`, `packages/world-data/agent-hub/`, `packages/world-data/schema/agent-hub*`, `.agents/`, `.claude/skills/`, `docs/AGENT_HUB.md` | **Agent Hub v1** ([15](docs/plans/15-AGENT-HUB.md), ADR-016, R26): fix the 2 unloadable skills, licences inside third-party skill folders, repo-only skills marked internal, `sdt.agent-hub/1` contract, `hub.py` build / audit / search / show / robot / cli-check, robot loadouts, generated catalog + `docs/AGENT_HUB.md`, CI. **Done when:** audit + `build --check` green in CI and the pinned `skills@1.9.1` lists exactly the catalog's installable skills. |

### Sprint 2 — `SDT-M2`: Self-Simulation MVP + Digital Twin (Core Agenda)

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-SIM-001`** | `claude` | `SDT-JRV-002` | 5 | `services/jarvis-core/app/ledger/` | Decision & Mistake Ledger service + **Pre-Mortem Mistake Shield** (finds analogous past mistakes, enforces `rule_for_next_time`). **Done when:** ≥ 9/10 planted repeat-mistake scenarios flagged with cited ledger entries. |
| **`SDT-SIM-002`** | `claude` | `SDT-SIM-001` | 5 | `services/jarvis-core/app/simulation/` | 3-agent scenario simulator, 5 modes, prediction receipts, weekly Brier calibration (ADR-008). **Done when:** 3 distinct branches with assumptions & risks; receipts stored; Brier score computed on fixtures. |
| **`SDT-JRV-003`** | `claude` | `SDT-JRV-002` | 4 | `services/jarvis-core/app/persona/` | Dual persona (Twin + Co-Pilot) calibrated from owner samples (Q4). **Done when:** owner rates ≥ 4/5 on 10 blind samples. |
| **`SDT-GEN-001`** | `gemini` | `SDT-JRV-002` | 3 | `services/jarvis-core/evals/` | Golden sets: recall, persona, mistake recall, simulation rubric, prompt-injection red team. **Done when:** `pytest evals/` runs with documented thresholds. |
| **`SDT-UI-001`** | `sonnet` | `SDT-WLD-001`, `SDT-JRV-003` | 3 | `apps/world/src/hud/twin/` | Twin chat + Simulation panel + one-tap Capture (3D HUD and 2D). **Done when:** E2E at 3 viewports. |
| **`SDT-UI-002`** | `sonnet` | `SDT-WLD-001`, `SDT-DATA-002`, `SDT-REPO-001` | 3 | `apps/world/src/portfolio2d/` | 2D `/portfolio` route from the same bundles. **Done when:** data-parity test; no sideways scroll at 390 px. |
| **`SDT-IMG-001`** | `gemini` | `SDT-OWN-001`, `SDT-RES-005` | 3 | `apps/world/tools/art-direction/` | Avatar turnaround + concept boards for the 12-robot roster ([13 §3.1](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)). **Done when:** owner approves (Q1, Q9). |
| 🆕 **`SDT-JRV-006`** | `claude` | `SDT-JRV-002` | 4 | `services/jarvis-core/app/ingest/converters/`, `services/jarvis-core/app/ingest/wiki/` | Converters: `markitdown` → your Knowledge Hub converter (confidence score) → OCR fallback; ingest-time wiki compile (F-02, F-03, F-40, F-41). **Done when:** 10 fixture files of 8 types convert with scores; low-confidence files land in the review tray; wiki pages link back to sources. |
| 🆕 **`SDT-SIM-003`** | `claude` | `SDT-SIM-002` | 3 | `services/jarvis-core/app/simulation/council/` | Council mode across router tiers (F-60) + seeded runs (F-61) + `machine.events.json` export (F-62, ADR-012). **Done when:** a council run on fixtures returns ranked answers + chairman synthesis; the same seed gives an identical events file. |
| 🆕 **`SDT-RES-009`** | `gemini` | `SDT-GEN-001` | 2 | `docs/research/RES-009-self-improvement.md` | Self-improvement stack spike ([13 §5](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)): Harness², OpenJarvis skill optimisation, AgentPilot, agent-lightning, Soup; what runs on owner hardware. **Done when:** each scored on fit, cost, licence, hardware; v1 pick with a dry run on one eval suite. |
| 🆕 **`SDT-JRV-011`** | `claude` | `SDT-JRV-002`, `SDT-DATA-004`, `SDT-RES-010` | 5 | `services/jarvis-core/app/video/` | **Video Memory service** ([14 §4](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)): ported `claude-watch` pipeline (credited), `Transcriber` (captions → local Whisper → cloud only per-video flag + budget), Skim / Watch / Deep, queue + capture type `video_url`, vault writer, owner-index chunks with timestamps, dedupe by video ID, optional Takeout import. **Done when:** offline pytest (VTT fixtures + `ffmpeg testsrc` clips) writes valid notes; 10-question recall eval cites correct timestamps; a network-mock test proves no audio upload without the flag; the public index cannot return a watch note. |
| 🆕 **`SDT-HUB-002`** | `claude` | `SDT-HUB-001` | 5 | `tools/agent-hub/intake*`, `.agents/skills/agent-hub/` | **Intake gate** ([15 §5](docs/plans/15-AGENT-HUB.md)): quarantine at a fixed commit, licence + static scan, report, approval step, weekly update check, adapted search-only `find-skills`. **Done when:** fixtures with a hook, a binary, a global-install line or an injection line are rejected with the reason; nothing is adopted without approval. |
| 🆕 **`SDT-HUB-003`** | `claude` | `SDT-HUB-001`, `SDT-JRV-001` | 3 | `.claude/agents/`, `services/jarvis-core/app/agents/loadouts/` | Builder agent definitions (incl. the missing `sonnet-worker.md`) and Jarvis loadout dispatch with `skills use`. **Done when:** offline test shows a dispatched robot gets exactly its loadout. |

### Sprint 3 — `SDT-M3`: Protagonist & Robot Crew

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-AVT-001`** | `claude` | `SDT-IMG-001`, `SDT-WLD-001` | 5 | `apps/world/tools/blender/sudeep/`, `apps/world/public/avatars/sudeep.vrm`, `apps/world/src/world/protagonist/` | Build the chosen likeness pipeline; VRM rig; motions; LOD tiers. **Done when:** crossfade test; budgets met; owner likeness sign-off. |
| **`SDT-BLD-001`** | `gemini` | `SDT-IMG-001` | 4 | `apps/world/tools/blender/robots/`, `apps/world/public/avatars/robots/` | 5 robot rigs with state animations. **Done when:** validator passes (tris, bones, licence). |
| **`SDT-BLD-002`** | `gemini` | `SDT-WLD-001` | 3 | `apps/world/tools/blender/kits/`, `apps/world/public/models/kits/` | Modular zone kits with baked atlases. **Done when:** budgets + `licences.json` pass. |
| **`SDT-AVT-002`** | `claude` | `SDT-BLD-001` | 3 | `apps/world/src/world/agents/` | Robot crew runtime driven by board + OpenJarvis telemetry; public mode shows generic states only. **Done when:** state → animation tests; no private task titles in public mode. |
| 🆕 **`SDT-BLD-003`** | `gemini` | `SDT-IMG-001` | 4 | `apps/world/tools/blender/robot-factory/`, `apps/world/public/models/robot-factory/` | Robot Factory parts kit ([13 §3.2](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), ADR-013): 6 chassis × 6 heads × 4 locomotion × 4 back modules, one skeleton per chassis, one atlas. **Done when:** validator passes (≤ 4k tris per assembled robot on Mobile, bones, licence); all 12 roster robots assemble. |
| 🆕 **`SDT-AVT-003`** | `claude` | `SDT-BLD-003`, `SDT-AVT-002` | 3 | `apps/world/src/world/agents/factory/` | Robot Factory runtime: `agents.yaml` recipes, hash recipe for unknown agents, instancing, level trims. **Done when:** 50 random agent IDs give 50 stable, distinct robots at ≤ 1 extra draw call each. |
| 🆕 **`SDT-REPO-002`** | `gemini` | `SDT-RES-007`, `SDT-REPO-001` | 3 | `scripts/repo-graphs/`, `packages/world-data/repo-graphs/` | Code graph + *How this repo works* wall map for every public original (F-14, F-42); summary only for forks. **Done when:** every original has a graph file under the size cap; two runs give identical output. |

### Sprint 4 — `SDT-M4`: World Zones

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-WLD-002`** | `claude` | `SDT-AVT-002`, `SDT-BLD-002` | 4 | `apps/world/src/world/zones/CommandNexus.tsx` | Command Nexus with live dashboards and robot desks. **Done when:** < 90 draw calls at all viewports. |
| **`SDT-WLD-003`** | `claude` | `SDT-DATA-002`, `SDT-BLD-002` | 5 | `apps/world/src/world/zones/CareerOdyssey.tsx` | School → Amrita → NCI → Industry/FDE districts. **Done when:** every milestone interactive by touch and keyboard. |
| **`SDT-WLD-004`** | `claude` | `SDT-REPO-001`, `SDT-REPO-002`, `SDT-WLD-008` | 5 | `apps/world/src/world/zones/RepoArchipelago.tsx`, `apps/world/src/world/diorama/` | All repos floating by group ([11 §7](docs/plans/11-GITHUB-REPO-INVENTORY.md)) + **Lite Lab for every repo** from its code graph + the 12 flagship machine rooms ([11 §6](docs/plans/11-GITHUB-REPO-INVENTORY.md), Q3) + crisp labels (F-37). **Done when:** < 95 draw calls with all islands; any repo enterable. |
| **`SDT-WLD-005`** | `claude` | `SDT-DATA-002` | 4 | `apps/world/src/world/zones/SkillForge.tsx`, `apps/world/src/world/zones/FutureHorizon.tsx` | Skill Forge constellation + Future Horizon goals. **Done when:** pure-domain XP drives deterministic visuals. |
| **`SDT-WLD-006`** | `claude` | `SDT-SIM-002`, `SDT-WLD-002` | 4 | `apps/world/src/world/zones/ChronoMirrorChamber.tsx` | 3D Chrono-Mirror (public demo sandbox). **Done when:** < 100 draw calls; privacy scan finds no private simulation data. |
| **`SDT-UI-003`** | `sonnet` | `SDT-WLD-004` | 3 | `apps/world/src/hud/RepoExplorer/` | Repo search, cluster filter, inspector. **Done when:** search < 16 ms over 250 repos; 390 px check. |
| 🆕 **`SDT-WLD-007`** | `claude` | `SDT-AVT-003`, `SDT-WLD-002` | 4 | `apps/world/src/world/zones/AgentOffice.tsx` | Agent Office floor (F-05, F-32): Builder deck + Operator floor, work packets between desks, approval desk, intention cards. **Done when:** a board + telemetry fixture drives the desks; < 90 draw calls; public mode shows generic states only. |
| 🆕 **`SDT-WLD-008`** | `claude` | `SDT-RES-006`, `SDT-REPO-002`, `SDT-WLD-001` | 5 | `apps/world/src/world/machines/` | Generic machine room that replays `machine.events.json` (ADR-012) + **Code Realm** portal from your `DSA` repo (F-08, F-09). **Done when:** the RAG machine (`DSW-Local-RAG`) plays every switch combination with matching captions; < 100 draw calls. |
| 🆕 **`SDT-GEN-003`** | `gemini` | `SDT-WLD-001` | 2 | `apps/world/public/audio/`, `apps/world/tools/audio/` | Sound pack made with `earshot` (F-33): footsteps, servos, vault doors, portals, UI. **Done when:** ≤ 1.5 MB total; every file listed in `licences.json`; loudness normalised. |
| **`SDT-OPS-005`** | `claude` | `SDT-WLD-002` | 2 | `.github/workflows/deploy-preview.yml`, `docs/runbooks/deploy.md` | Preview deploy per ADR-003 (Q8/Q9 gated). **Done when:** preview reachable; deploy blocked on a planted leak. |
| 🆕 **`SDT-GEN-004`** | `sonnet` | `SDT-OPS-008`, `SDT-RES-010`, `SDT-REPO-001`, `SDT-DATA-004` | 3 | `tools/brag-studio/` | **Brag Studio runner** ([14 §5](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)): picks public non-fork repos, fresh clone in `_desks/studio/`, headless `/brag-slim` on the Claude CLI, gates 1–4 (privacy scan, self-watch, file checks, licences), WebP poster, owner-run release upload script. **Done when:** a fixture public repo yields `brag.mp4` + poster + `share-copy.txt` passing all gates; a fork and a private repo are refused. |
| 🆕 **`SDT-QA-007`** | `sonnet` | `SDT-JRV-011`, `SDT-GEN-004` | 2 | `services/jarvis-core/tests/test_video_privacy.py`, `tools/brag-studio/tests/` | Video privacy guard tests (R25). **Done when:** no-upload-without-flag, fork / private refusal, planted secret caught by gate 1 or 2, and poster size cap are all green in CI. |
| 🆕 **`SDT-GEN-005`** | `sonnet` | `SDT-GEN-004`, `Q3` | 3 | `apps/world/public/trailers/` | First trailers: the 12 flagship labs + the `SDT-M1` world brag. **Done when:** 13 items in the approval tray; approved ones have posters + `trailers.json` committed and MP4s on the release. |
| 🆕 **`SDT-WLD-010`** | `claude` | `SDT-WLD-004`, `SDT-DATA-004` | 3 | `apps/world/src/world/trailers/` | Island holo-screens ([14 §5.6](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)): poster atlas on existing billboards, one shared `VideoTexture` for the nearest island, mobile autoplay rules, low-power posters only. **Done when:** shots show posters with draw calls ≤ baseline + 1; nearest island plays at 390×844. |
| 🆕 **`SDT-HUB-004`** | `sonnet` | `SDT-HUB-001`, `SDT-WLD-001` | 3 | `apps/world/src/hub/` | 2D `/hub` page + skill-wall data layer from the catalog ([15 §8](docs/plans/15-AGENT-HUB.md)). **Done when:** E2E at 3 viewports; search finds a skill and shows its robots. |

### Sprint 5 — `SDT-M5`: Mobile Controls

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-MOB-001`** | `claude` | `SDT-WLD-002` | 5 | `apps/world/src/core/mobileControls.ts`, `apps/world/src/hud/MobileTouchHud.tsx` | PUBG / Free Fire free-roam controls ([03 §2](docs/plans/03-MOBILE-CONTROLS-AND-HUD.md)). **Done when:** stick + camera drag + jump at the same time pass at `390×844` and `844×390`. |
| **`SDT-MOB-002`** | `claude` | `SDT-MOB-001`, `SDT-WLD-003` | 4 | `apps/world/src/world/runner/`, `apps/world/src/hud/RunnerHud.tsx` | Temple Run pathway mode. **Done when:** spline physics tests + swipe E2E pass. |
| **`SDT-UI-004`** | `sonnet` | `SDT-MOB-001` | 3 | `apps/world/src/hud/Minimap.tsx`, `apps/world/src/hud/WorldMapModal.tsx` | Minimap + fast-travel map. **Done when:** `M` key + tap E2E pass. |
| **`SDT-QA-002`** | `sonnet` | `SDT-MOB-002` | 2 | `apps/world/scripts/e2e-mobile.mjs` | Multi-touch and swipe regression suite. **Done when:** green at both phone viewports. |
| 🆕 **`SDT-UI-006`** | `sonnet` | `SDT-UI-002` | 2 | `apps/world/DESIGN.md`, `apps/world/src/hud/theme/`, `.github/workflows/ui-quality.yml` | UI quality gate (F-13, F-34, F-35, F-38): `impeccable` detector + modern-web-guidance scan + axe-core on HUD and `/portfolio`. **Done when:** CI fails on a planted slop pattern and a planted a11y error; the current HUD passes. |
| **`SDT-OWN-002`** | `owner` | `SDT-QA-002` | — | — | Real-phone playtest (mid-range Android + iPhone): FPS, heat after 10 min, thumb comfort. **Done when:** results noted on the board. |

### Sprint 6 — `SDT-M6`: 24/7 Goal GPS, Voice & Privacy World

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-JRV-004`** | `claude` | `SDT-SIM-002` | 5 | `services/jarvis-core/app/daemon/` | 24/7 Goal-GPS daemon: GitHub sync, inbox gardening, drift & over-scope detection, morning briefing, Friday calibration. **Done when:** 7-day simulated-clock test catches planted drift. |
| **`SDT-JRV-005`** | `claude` | `SDT-JRV-003`, `SDT-MOB-001`, `SDT-RES-008` | 4 | `apps/world/src/hud/JarvisSpatialHud.tsx`, `services/jarvis-core/app/ws/` | Push-to-talk voice (engine from `SDT-RES-008`), streaming replies, avatar lip-sync, audio-description mode (F-15). **Done when:** end-to-end voice works; public rate limits enforced. |
| **`SDT-PRV-001`** | `claude` | `SDT-JRV-002` | 5 | `services/jarvis-core/app/privacy/` | WebAuthn passkeys + AES-256-GCM vault service. **Done when:** unauthenticated, expired and replayed assertions all rejected. |
| **`SDT-PRV-002`** | `claude` | `SDT-PRV-001`, `SDT-WLD-002`, `SDT-WLD-006` | 4 | `apps/world/src/world/zones/PrivacyVaults.tsx` | Vault doors, hidden rooms, private simulation chamber, streamed only after unlock. **Done when:** visitor sees sealed door; owner walks in. |
| 🆕 **`SDT-JRV-007`** | `claude` | `SDT-JRV-004` | 5 | `services/jarvis-core/app/agents/` | Operator agents (F-50–F-53): Career-Scout, Radar-Owl, Studio-Cam, Founder Board, Repo-Gardener, Sentinel; per-agent budget; allowlisted MCP tool belt (F-44); PII filter before cloud tiers (F-86); approval tray API; "never sends" rule. **Done when:** each agent runs its morning job on fixtures; a send or post without approval is blocked in tests. |
| 🆕 **`SDT-UI-005`** | `sonnet` | `SDT-JRV-007` | 3 | `apps/world/src/hud/Workforce/` | Workforce HUD (F-16, F-80): org chart, budgets, leaderboard, approval tray, Improvement Report. **Done when:** E2E at 3 viewports; approving a fixture item updates the tray. |
| 🆕 **`SDT-JRV-008`** | `claude` | `SDT-JRV-007`, `SDT-RES-009` | 5 | `services/jarvis-core/app/improve/` | Improvement loop v1 ([13 §5](docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), ADR-011): harness registry, gate, owner tray for gated kinds, 24 h auto-rollback, Friday report. **Done when:** on fixtures a better prompt is adopted, a worse one rejected, and a regression rolled back. |
| **`SDT-QA-003`** | `sonnet` | `SDT-PRV-002` | 3 | `services/jarvis-core/tests/test_privacy_boundary.py`, `docs/security/threat-model.md` | Full privacy boundary tests + STRIDE / OWASP LLM Top 10 review. **Done when:** all findings fixed or accepted by the owner. |
| 🆕 **`SDT-JRV-012`** | `claude` | `SDT-JRV-007`, `SDT-JRV-011`, `SDT-GEN-004` | 3 | `services/jarvis-core/app/agents/reel_scout/`, `services/jarvis-core/app/agents/studio/` | Reel-Scout schedule, Studio-Cam Brag Studio job, Hook Library, self-watch loop, approval-tray items, budgets ([14 §6–7](docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)). **Done when:** on fixtures a queued URL becomes a note before the briefing; a release event becomes a tray item; publishing without approval is blocked. |
| 🆕 **`SDT-UI-007`** | `sonnet` | `SDT-JRV-011`, `SDT-UI-001` | 3 | `apps/world/src/hud/memory-cinema/` | Memory Cinema (owner) + Learning Log (public, promoted items only) panels, 3D HUD and 2D. **Done when:** E2E at 3 viewports; visitor mode shows promoted items only. |

### Sprint 7 — `SDT-M7`: Native App & Launch

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-MOB-003`** | `claude` | `SDT-MOB-002`, `SDT-PRV-002` | 4 | `apps/mobile/` | Capacitor 7 iOS/Android: haptics, offline asset cache, passkeys in the app (associated domains / native plugin, verified), briefing notifications. **Done when:** Android debug build boots the world and unlocks a vault. |
| **`SDT-QA-004`** | `sonnet` | `SDT-MOB-003` | 3 | `apps/world/tests/e2e-world.spec.ts` | Full regression: all zones, 3 viewports, < 100 draw calls, 60/60 deterministic capture. **Done when:** green with zero console errors. |
| **`SDT-GEN-002`** | `gemini` | `SDT-QA-004` | 2 | `docs/showcase/` | YouTube launch script, hooks, Shorts storyboard, made with F-90–F-92 (`claude-code-video-toolkit`, `video-editing-skill`, `youtube-agent-skill`). **Done when:** package delivered. |
| **`SDT-OPS-006`** | `claude` | `SDT-QA-004` | 2 | `.github/workflows/deploy-prod.yml` | Production deploy after owner sign-off (Q9). **Done when:** live URL passes privacy scan and smoke test. |
| 🆕 **`SDT-QA-006`** | `sonnet` | `SDT-JRV-008` | 2 | `services/jarvis-core/tests/test_improve_guardrails.py` | Guardrail tests for the improvement loop: proposals touching privacy, budgets, rules or publishing are refused; hold-out leakage is detected. **Done when:** all guardrail cases are green. |

### Sprint 8 — `SDT-M8`: Repo Radar (owner request 2026-12-11: "take the best of the repos I star into mine, for my projects")

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| 🆕 **`SDT-HUB-005`** | `claude` | `SDT-HUB-002` | 4 | `tools/agent-hub/radar.py`, `tools/agent-hub/needs.json`, `tools/agent-hub/radar/`, `tools/agent-hub/tests/test_radar.py`, `.github/workflows/hub-updates.yml`, `docs/radar/` | **Repo Radar** ([16](docs/plans/16-REPO-RADAR.md) §2-4): stars + public repos + fork upstreams through `gh` (private repos dropped before anything is written), tree scan for skills / agents / commands / hooks / MCP cached by commit, gap against the hub catalog, score against `needs.json`, `docs/radar/HARVEST.md`, weekly new-star check. **Done when:** offline tests prove private repos never leave the fetch and the gap and score rules; a live run reads every star and fork upstream with 0 errors. |
| 🆕 **`SDT-HUB-006`** | `claude` (high: supply chain) | `SDT-HUB-005` | 4 | `tools/agent-hub/intake.py`, `tools/agent-hub/install.py`, `tools/agent-hub/hub.py`, `tools/agent-hub/tests/test_intake.py`, `tools/agent-hub/tests/test_install.py`, `tools/agent-hub/tests/test_hub.py` | **Intake batches + project installs** ([16](docs/plans/16-REPO-RADAR.md) §5-6): `adopt-batch` with one owner code (all or nothing), per-skill reports, mirrored-skill paths, nested skills kept apart, NOTICE carried, rename, `exclude`, line-exact `accept` shown to the owner, media allowed only when bytes match the name; `hub.py install --into <project>` with `hub-inputs.json`, `hub-lock.json`, `HUB_INPUTS.md`, `--check`, `--update`. **Done when:** tests prove a wrong code or an agent adopts nothing, one changed item blocks a batch, a disguised executable is refused, installs never overwrite a project's own or hand-edited skill, and targets outside a git project are refused. |
| 🆕 **`SDT-HUB-007`** | `claude` | `SDT-HUB-005`, `SDT-HUB-006` | 3 | `docs/plans/16-REPO-RADAR.md`, `tools/agent-hub/radar/picks.json`, `.agents/skills/video-studio/`, `.agents/skills/harness/`, `.agents/skills/agent-hub/repo-radar/`, `.agents/SKILL_ROUTER.md`, `tools/agent-hub/packs.json`, `tools/agent-hub/agents.json`, `CREDITS.md` | **First star harvest:** picks (adopt / adapt / tool / watch) from reading the candidates, a quarantined batch for the owner, own skills `video-studio`, `team-orchestration`, `repo-radar`. **Done when:** every adopt pick reaches "needs owner approval" with each accepted line read; audit and `build --check` green. Then (owner): approve the batch; install the video kit into `AI_Video_Generator` once that app is restarted. |
| 🆕 **`SDT-HUB-008`** | `claude` | `SDT-HUB-005` | 1 | `CLAUDE.md`, `docs/plans/16-REPO-RADAR.md`, `TASKS.md` | **Star loop at every session:** the lead runs `radar.py new` in step 1 of its cycle; a new star becomes a `repo-radar` harvest task. **Done when:** the playbook says so and the command runs clean. |

### Later (not scheduled; promote by owner decision)

| ID | Agent | Trigger | Description |
|---|---|---|---|
| `SDT-JRV-009` | `claude` | `SDT-JRV-003` scores < 4/5 after prompt tuning | Persona LoRA for the Twin with `Soup` (F-74), trained on owner-approved samples only |
| `SDT-JRV-010` | `claude` | Owner wants Jarvis to drive desktop apps | App drivers via `CLI-Anything` (F-54) |
| `SDT-WLD-009` | `claude` | Owner wants a native desktop edition | Godot or UE5 edition from the same `.glb` / `.vrm` assets (`godot-mcp`, GameFactory-3A adapters) |
