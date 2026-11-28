# TASKS.md — Master Agile Backlog (`Sudeep-DigitalTwin`)

Read [AGENTS.md](AGENTS.md) and [VISION.md](VISION.md) first. Designs live in `docs/plans/00..10-*.md`; the audit and the old → new ID map are in [09-PLAN-AUDIT-AND-IMPROVEMENTS.md](docs/plans/09-PLAN-AUDIT-AND-IMPROVEMENTS.md).

## Implementation Switch (Owner Only)

`IMPLEMENTATION: OFF (planning-only, 2026-11-28, owner)`

> While `OFF`, AI assistants may **only plan, research, and update Markdown documentation**: zero application code, package installs, repo clones, or modifying scripts. Change to `IMPLEMENTATION: ON (SDT-M0, YYYY-MM-DD, owner)` when ready to execute.

---

## 1. Agile Operating Model

- **Value first:** the core agenda (store knowledge → simulate yourself → avoid mistakes → reach goals) ships in Sprints 1–2; the 3D world grows around it.
- **Walking skeleton first:** Sprint 1 ends with a thin end-to-end slice: phone opens the world, a placeholder avatar walks, all repos float, the Twin answers from real data.
- **Sprint cadence:** 1 week (owner may change). **Monday:** `claude` plans the sprint, and the Twin runs a *Weekly Bandwidth Simulation* on the plan once `SDT-SIM-002` exists. **Friday:** review, retro, and prediction-vs-reality calibration.
- **WIP limit:** 1 task in progress per agent. Story points: 1 (hours) · 2 (half day) · 3 (a day) · 4–5 (2–3 days); anything larger is split.
- **Definition of Ready:** brief exists in `docs/plans/briefs/<ID>.md`, `touches` disjoint from all ready/in-progress tasks (`board.py check`), dependencies merged, owner inputs available.
- **Definition of Done:** every "Done when" check run in-session with real output in `RESULT.md`; `privacy-scan` clean; screenshots at `1440×900`, `390×844`, `844×390` for anything visible; pushed; reviewed and merged `--no-ff` by `claude`.

### Area → Agent Routing (single source; IDs must match)

| Agent | Areas |
|---|---|
| `claude` | `OPS` `WLD` `AVT` `MOB` `JRV` `SIM` `PRV` `DOC` |
| `gemini` | `RES` `REPO` `BLD` `IMG` `GEN` |
| `sonnet` | `QA` `UI` `DATA` |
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

---

## 3. Parallel Task Registry

### Sprint 0 — `SDT-M0`: Foundation & De-risking Spikes

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-OWN-001`** | `owner` | — | — | `private_inputs/`, `private_vault/` (git-ignored) | Context Batches 1–4 ([07](docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md)); install & log in to `claude` and `agy`; answer Q1–Q10. **Done when:** inputs present and questions answered on the board. |
| **`SDT-OPS-001`** | `claude` | Switch `ON` | 2 | `_board/`, `.gitignore`, `.githooks/` | Board per ADR-007 (Q7), `.gitignore` for private/secret paths, pre-commit secret & private-path guard, worker desks. **Done when:** `board.py check` exits 0; staging a dummy file in `private_vault/` is refused. |
| **`SDT-OPS-002`** | `claude` | `SDT-OPS-001` | 3 | `vendor/` | Vendor the 4 must-have repos with `git subtree --squash` + `vendor/MANIFEST.json` incl. fork upstreams (ADR-002). **Done when:** 4 trees present; manifest SHAs match `git ls-remote`; no `.env`/keys in `vendor/`. |
| **`SDT-OPS-003`** | `claude` | `SDT-OPS-001` | 2 | `package.json` (root), `pyproject.toml` (root), `.github/workflows/`, `.nvmrc`, `.python-version` | npm workspaces (`apps/*`, `packages/*`), uv workspace (`services/*`), CI jobs: verify, pytest, privacy-scan. **Done when:** CI green on empty workspaces. |
| **`SDT-RES-001`** | `gemini` | `SDT-OPS-002` | 2 | `docs/research/RES-001-openjarvis-map.md` | Map OpenJarvis's 32 modules to our needs; extension points; Windows + Python 3.12 + Ollama setup notes. **Done when:** every requirement in [04](docs/plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) maps to a module or an explicit gap. |
| **`SDT-RES-002`** | `gemini` | `SDT-OPS-002` | 2 | `docs/research/RES-002-billion-context.md` | Verify `bili` / `bili-proxy` and exports (`./client`, `./server`, `./dsh`) for (a) CLI dev desks and (b) a Jarvis sidecar. **Done when:** tested command lines (scratch dir outside repo) + recommended pattern. |
| **`SDT-RES-003`** | `gemini` | `SDT-OWN-001` | 2 | `docs/research/RES-003-cli-bridges.md` | Verify `claude -p --output-format stream-json`, `agy -p --output-format stream-json --json-schema`, `google-antigravity` SDK, Claude Agent SDK; quota/rate-limit signals; terms of use. **Done when:** real outputs + failover signals documented. |
| **`SDT-RES-004`** | `gemini` | `SDT-OPS-001` | 2 | `.agents/`, `CREDITS.md` | Curated skill pack + `SKILL_ROUTER.md` ([06](docs/plans/06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md)); AGPL `timon` excluded. **Done when:** every area resolves 2–3 skills; licences listed. |
| **`SDT-RES-005`** | `gemini` | — | 1 | `docs/research/RES-005-avatar-likeness.md` | Compare 3 photo-likeness pipelines ([02 §3](docs/plans/02-AVATAR-AND-AI-ROBOT-CREW.md)). **Done when:** comparison table + recommendation for Q1. |

### Sprint 1 — `SDT-M1`: Walking Skeleton + Knowledge Vault

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-DATA-001`** | `sonnet` | `SDT-OPS-003` | 3 | `packages/world-data/schema/`, `packages/world-data/generated/` | JSON Schema single source + generated Zod & Pydantic for biography, repos, skills, goals, decision-ledger, prediction-receipt, world-state, agent-telemetry, vault-door (ADR-004). **Done when:** codegen check + round-trip tests pass. |
| **`SDT-REPO-001`** | `gemini` | `SDT-DATA-001` | 3 | `scripts/sync-github-repos.mjs`, `packages/world-data/repos/` | All public repos (219 on 2026-11-28) + optional private shells via owner PAT in `.env` (never shipped); 6 clusters; deterministic coordinates; file-tree summary per repo for Lite Labs. **Done when:** schema-valid entry for every public repo; two runs give identical output. |
| **`SDT-DATA-002`** | `sonnet` | `SDT-DATA-001`, `SDT-OPS-002` | 3 | `scripts/extract-portfolio.mjs`, `packages/world-data/biography/` | Extract Education, Experience, Projects, Skills, Certifications + profile summary from `vendor/portfolio-legacy`. **Done when:** field-level test against source; assets copied with licence rows. |
| **`SDT-QA-001`** | `sonnet` | `SDT-DATA-001` | 2 | `scripts/privacy-scan.mjs`, `packages/world-data/tests/` | Privacy scan v0 (canary tokens, private paths, emails, phones, keys) wired into CI **from day one** + contract tests. **Done when:** planted leak fails; clean tree passes. |
| **`SDT-JRV-001`** | `claude` | `SDT-RES-001`, `SDT-RES-003` | 5 | `services/jarvis-core/app/core/`, `services/jarvis-core/app/providers/` | `jarvis-core` extending OpenJarvis + 4-tier router (ADR-006), owner-only gate for Tiers 2–3, daily API cap. **Done when:** pytest for failover, budget and owner gate; live smoke per tier in `RESULT.md`. |
| **`SDT-JRV-002`** | `claude` | `SDT-JRV-001`, `SDT-DATA-001` | 5 | `services/jarvis-core/app/memory/`, `services/jarvis-core/app/ingest/` | **Knowledge Vault:** mount `private_vault/SecondBrain`, reuse `brain.py`, capture API (text + voice note from phone), hybrid search, knowledge-graph links, separate `public_index` / `owner_index`. **Done when:** capture searchable in < 60 s; 30-question recall eval ≥ 90%; public index cannot return owner chunks. |
| **`SDT-OPS-004`** | `claude` | `SDT-JRV-002` | 2 | `scripts/vault-backup/`, `docs/runbooks/vault-backup.md` | Encrypted vault backups to an owner-chosen private remote, restore drill, crypto-erase procedure (R12a). **Done when:** restore drill on a scratch vault is byte-identical. |
| **`SDT-WLD-001`** | `claude` | `SDT-OPS-003`, `SDT-REPO-001` | 5 | `apps/world/` (scaffold, `src/core/`, `src/world/`) | Port `AI_World` engine (input, physics, Player, avatar loader, `shots.mjs`, perf breakdown, `capture.mjs`) + **walking skeleton**: CC0 placeholder VRM, Nexus blockout, basic touch joystick, all repos as instanced islands. **Done when:** `npm run verify`; shots at 3 viewports; < 100 draw calls with all islands. |

### Sprint 2 — `SDT-M2`: Self-Simulation MVP + Digital Twin (Core Agenda)

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-SIM-001`** | `claude` | `SDT-JRV-002` | 5 | `services/jarvis-core/app/ledger/` | Decision & Mistake Ledger service + **Pre-Mortem Mistake Shield** (finds analogous past mistakes, enforces `rule_for_next_time`). **Done when:** ≥ 9/10 planted repeat-mistake scenarios flagged with cited ledger entries. |
| **`SDT-SIM-002`** | `claude` | `SDT-SIM-001` | 5 | `services/jarvis-core/app/simulation/` | 3-agent scenario simulator, 5 modes, prediction receipts, weekly Brier calibration (ADR-008). **Done when:** 3 distinct branches with assumptions & risks; receipts stored; Brier score computed on fixtures. |
| **`SDT-JRV-003`** | `claude` | `SDT-JRV-002` | 4 | `services/jarvis-core/app/persona/` | Dual persona (Twin + Co-Pilot) calibrated from owner samples (Q4). **Done when:** owner rates ≥ 4/5 on 10 blind samples. |
| **`SDT-GEN-001`** | `gemini` | `SDT-JRV-002` | 3 | `services/jarvis-core/evals/` | Golden sets: recall, persona, mistake recall, simulation rubric, prompt-injection red team. **Done when:** `pytest evals/` runs with documented thresholds. |
| **`SDT-UI-001`** | `sonnet` | `SDT-WLD-001`, `SDT-JRV-003` | 3 | `apps/world/src/hud/twin/` | Twin chat + Simulation panel + one-tap Capture (3D HUD and 2D). **Done when:** E2E at 3 viewports. |
| **`SDT-UI-002`** | `sonnet` | `SDT-WLD-001`, `SDT-DATA-002`, `SDT-REPO-001` | 3 | `apps/world/src/portfolio2d/` | 2D `/portfolio` route from the same bundles. **Done when:** data-parity test; no sideways scroll at 390 px. |
| **`SDT-IMG-001`** | `gemini` | `SDT-OWN-001`, `SDT-RES-005` | 3 | `apps/world/tools/art-direction/` | Avatar turnaround + 5 robot concept boards. **Done when:** owner approves (Q1, Q9). |

### Sprint 3 — `SDT-M3`: Protagonist & Robot Crew

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-AVT-001`** | `claude` | `SDT-IMG-001`, `SDT-WLD-001` | 5 | `apps/world/tools/blender/sudeep/`, `apps/world/public/avatars/sudeep.vrm`, `apps/world/src/world/protagonist/` | Build the chosen likeness pipeline; VRM rig; motions; LOD tiers. **Done when:** crossfade test; budgets met; owner likeness sign-off. |
| **`SDT-BLD-001`** | `gemini` | `SDT-IMG-001` | 4 | `apps/world/tools/blender/robots/`, `apps/world/public/avatars/robots/` | 5 robot rigs with state animations. **Done when:** validator passes (tris, bones, licence). |
| **`SDT-BLD-002`** | `gemini` | `SDT-WLD-001` | 3 | `apps/world/tools/blender/kits/`, `apps/world/public/models/kits/` | Modular zone kits with baked atlases. **Done when:** budgets + `licences.json` pass. |
| **`SDT-AVT-002`** | `claude` | `SDT-BLD-001` | 3 | `apps/world/src/world/agents/` | Robot crew runtime driven by board + OpenJarvis telemetry; public mode shows generic states only. **Done when:** state → animation tests; no private task titles in public mode. |

### Sprint 4 — `SDT-M4`: World Zones

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-WLD-002`** | `claude` | `SDT-AVT-002`, `SDT-BLD-002` | 4 | `apps/world/src/world/zones/CommandNexus.tsx` | Command Nexus with live dashboards and robot desks. **Done when:** < 90 draw calls at all viewports. |
| **`SDT-WLD-003`** | `claude` | `SDT-DATA-002`, `SDT-BLD-002` | 5 | `apps/world/src/world/zones/CareerOdyssey.tsx` | School → Amrita → NCI → Industry/FDE districts. **Done when:** every milestone interactive by touch and keyboard. |
| **`SDT-WLD-004`** | `claude` | `SDT-REPO-001` | 5 | `apps/world/src/world/zones/RepoArchipelago.tsx`, `apps/world/src/world/diorama/` | All repos floating + **Lite Lab for every repo** + 12 curated flagship labs (Q3). **Done when:** < 95 draw calls with all islands; any repo enterable. |
| **`SDT-WLD-005`** | `claude` | `SDT-DATA-002` | 4 | `apps/world/src/world/zones/SkillForge.tsx`, `apps/world/src/world/zones/FutureHorizon.tsx` | Skill Forge constellation + Future Horizon goals. **Done when:** pure-domain XP drives deterministic visuals. |
| **`SDT-WLD-006`** | `claude` | `SDT-SIM-002`, `SDT-WLD-002` | 4 | `apps/world/src/world/zones/ChronoMirrorChamber.tsx` | 3D Chrono-Mirror (public demo sandbox). **Done when:** < 100 draw calls; privacy scan finds no private simulation data. |
| **`SDT-UI-003`** | `sonnet` | `SDT-WLD-004` | 3 | `apps/world/src/hud/RepoExplorer/` | Repo search, cluster filter, inspector. **Done when:** search < 16 ms over 250 repos; 390 px check. |
| **`SDT-OPS-005`** | `claude` | `SDT-WLD-002` | 2 | `.github/workflows/deploy-preview.yml`, `docs/runbooks/deploy.md` | Preview deploy per ADR-003 (Q8/Q9 gated). **Done when:** preview reachable; deploy blocked on a planted leak. |

### Sprint 5 — `SDT-M5`: Mobile Controls

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-MOB-001`** | `claude` | `SDT-WLD-002` | 5 | `apps/world/src/core/mobileControls.ts`, `apps/world/src/hud/MobileTouchHud.tsx` | PUBG / Free Fire free-roam controls ([03 §2](docs/plans/03-MOBILE-CONTROLS-AND-HUD.md)). **Done when:** stick + camera drag + jump at the same time pass at `390×844` and `844×390`. |
| **`SDT-MOB-002`** | `claude` | `SDT-MOB-001`, `SDT-WLD-003` | 4 | `apps/world/src/world/runner/`, `apps/world/src/hud/RunnerHud.tsx` | Temple Run pathway mode. **Done when:** spline physics tests + swipe E2E pass. |
| **`SDT-UI-004`** | `sonnet` | `SDT-MOB-001` | 3 | `apps/world/src/hud/Minimap.tsx`, `apps/world/src/hud/WorldMapModal.tsx` | Minimap + fast-travel map. **Done when:** `M` key + tap E2E pass. |
| **`SDT-QA-002`** | `sonnet` | `SDT-MOB-002` | 2 | `apps/world/scripts/e2e-mobile.mjs` | Multi-touch and swipe regression suite. **Done when:** green at both phone viewports. |
| **`SDT-OWN-002`** | `owner` | `SDT-QA-002` | — | — | Real-phone playtest (mid-range Android + iPhone): FPS, heat after 10 min, thumb comfort. **Done when:** results noted on the board. |

### Sprint 6 — `SDT-M6`: 24/7 Goal GPS, Voice & Privacy World

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-JRV-004`** | `claude` | `SDT-SIM-002` | 5 | `services/jarvis-core/app/daemon/` | 24/7 Goal-GPS daemon: GitHub sync, inbox gardening, drift & over-scope detection, morning briefing, Friday calibration. **Done when:** 7-day simulated-clock test catches planted drift. |
| **`SDT-JRV-005`** | `claude` | `SDT-JRV-003`, `SDT-MOB-001` | 4 | `apps/world/src/hud/JarvisSpatialHud.tsx`, `services/jarvis-core/app/ws/` | Push-to-talk voice, streaming replies, avatar lip-sync. **Done when:** end-to-end voice works; public rate limits enforced. |
| **`SDT-PRV-001`** | `claude` | `SDT-JRV-002` | 5 | `services/jarvis-core/app/privacy/` | WebAuthn passkeys + AES-256-GCM vault service. **Done when:** unauthenticated, expired and replayed assertions all rejected. |
| **`SDT-PRV-002`** | `claude` | `SDT-PRV-001`, `SDT-WLD-002`, `SDT-WLD-006` | 4 | `apps/world/src/world/zones/PrivacyVaults.tsx` | Vault doors, hidden rooms, private simulation chamber, streamed only after unlock. **Done when:** visitor sees sealed door; owner walks in. |
| **`SDT-QA-003`** | `sonnet` | `SDT-PRV-002` | 3 | `services/jarvis-core/tests/test_privacy_boundary.py`, `docs/security/threat-model.md` | Full privacy boundary tests + STRIDE / OWASP LLM Top 10 review. **Done when:** all findings fixed or accepted by the owner. |

### Sprint 7 — `SDT-M7`: Native App & Launch

| ID | Agent | Depends | Pts | Disjoint `touches` | Description & "Done when" |
|---|---|---|---:|---|---|
| **`SDT-MOB-003`** | `claude` | `SDT-MOB-002`, `SDT-PRV-002` | 4 | `apps/mobile/` | Capacitor 7 iOS/Android: haptics, offline asset cache, passkeys in the app (associated domains / native plugin, verified), briefing notifications. **Done when:** Android debug build boots the world and unlocks a vault. |
| **`SDT-QA-004`** | `sonnet` | `SDT-MOB-003` | 3 | `apps/world/tests/e2e-world.spec.ts` | Full regression: all zones, 3 viewports, < 100 draw calls, 60/60 deterministic capture. **Done when:** green with zero console errors. |
| **`SDT-GEN-002`** | `gemini` | `SDT-QA-004` | 2 | `docs/showcase/` | YouTube launch script, hooks, Shorts storyboard. **Done when:** package delivered. |
| **`SDT-OPS-006`** | `claude` | `SDT-QA-004` | 2 | `.github/workflows/deploy-prod.yml` | Production deploy after owner sign-off (Q9). **Done when:** live URL passes privacy scan and smoke test. |
