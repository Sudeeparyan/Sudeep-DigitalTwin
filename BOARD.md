# BOARD: who is doing what in Sudeep's Digital World (SDT)

Updated 2026-11-28 16:59 UTC by `_board\board.py`. **Only the Inbox keeps your edits**; everything else is rewritten from `_board\state.json` (a hand edit there is undone, with a copy in `_board\rejected\`).
AIs: never pick work by reading this file. Run `board.py next --as <you>` (see `AGENTS.md`).

## 1. Inbox (owner: write here at any time)

Free lines are for Claude, who turns each into tasks and ticks it. Four commands are done by board.py itself at its next run (or run `board.py refresh`): `- [ ] give ID AI` · `- [ ] top ID` · `- [ ] drop ID` · `- [ ] stopped AI`.

<!-- inbox -->
- [x] Master planning: 16 repos, 6 zones, avatar + robot crew, mobile controls, dual-CLI router, Privacy World → `docs/plans/00..07` (2026-11-28)
- [x] Core agenda: knowledge vault + self-simulation + mistake shield + goal GPS → `docs/plans/08` (2026-11-28)
- [x] Final audit: 6 critical / 10 major / 8 minor issues fixed; IDs re-aligned; value-first sprints → `docs/plans/09`, `docs/plans/10` (2026-11-28)
- [x] All 230 GitHub repos read and classified (97 originals, 122 forks, 11 private counted only) → `docs/plans/11` (2026-11-28)
- [x] Top features picked from your repos and forks (F-01–F-92) → `docs/plans/12`; always-on, self-improving robot workforce → `docs/plans/13`; 21 new tasks in `TASKS.md` (2026-11-28)
- [x] Owner asked to download the useful code: 61 repos shallow-cloned into git-ignored `example_code/` (no installs, nothing run) → index `docs/EXAMPLE_CODE.md` (2026-11-28)
- [ ] **Security first:** your public `ChatBot` repo has a committed `.env` file. If it ever held a real key, rotate that key (Q11, `SDT-OWN-003`)
- [x] Owner: "start the development implementation and build the application"; Opus leads, models picked by task tier (`TASKS.md` §1 Model Tiers) → `IMPLEMENTATION: ON` (2026-11-28)
- [ ] Answer Q1–Q14 below when you can; until then each question's default applies (Q7 answered by the lead: standalone board, see `_board/README.md`)
- [x] SDT-OPS-001: board live (standalone, `_board/board.py` + `config.json`), 70 tasks seeded from TASKS.md, Q1–Q14 asked with defaults (2026-11-28)
- [ ] 
<!-- /inbox -->

## 2. Notices

- 16:57: Q7 answered: Standalone board in this repo (lead, 2026-11-28): the ai_world board resolves app desks under its own root, so a project outside it would need board.py changes on a live shared board. Can move later.

## 3. Who is doing what

| AI | Runs in | State | Task | Since | Last sign of life | Next |
|---|---|---|---|---|---|---|
| **claude** | Claude Code (Opus 5.5): lead, high tier | working | SDT-OPS-001: Board per ADR-007 (Q7), .gitignore for private/secret paths, pre-commit secre | 16:57 | — | — |
| **gemini** | Antigravity (Gemini): Blender MCP, images, research | off | — | — | — | — |
| **sonnet** | Claude Code subagent: Sonnet 5.5 (mid tier) or Haiku 5.5 (low tier) | working | SDT-RES-001: Map OpenJarvis's 32 modules to our needs | 16:57 | 16:47 commit | — |
| **sonnet2** | Claude Code subagent (Sonnet 5.5, mid tier) | off | SDT-RES-002: Verify bili / bili-proxy and exports (./client, ./server, ./dsh) for (a) CLI | 16:57 | — | — |
| **sonnet3** | Claude Code subagent (Sonnet 5.5, mid tier) | off | SDT-RES-005: Compare 5 photo-likeness pipelines (02 §3) | 16:57 | — | — |
| **sonnet4** | Claude Code subagent (Sonnet 5.5, mid tier) | off | SDT-RES-006: Machine designs for the 12 flagship labs (11 §6) in the AI_World machine form | 16:57 | — | — |
| **sonnet5** | Claude Code subagent (Sonnet 5.5, mid tier) | off | SDT-RES-007: Code-graph spike (F-42, F-43) | 16:57 | — | — |

## 4. Waiting on you

| # | App | Question | Unblocks |
|---|---|---|---|
| Q1 | SDT | 3–5 reference photos into private_inputs/photos/; style: stylized GTA-realism or semi-realistic cel-PBR; likeness pipeline after SDT-RES-005 (default if unanswered: Stylized GTA-realism) | SDT-IMG-001,SDT-AVT-001 |
| Q2 | SDT | Vendoring: git subtree --squash into vendor/ (ADR-002) (default if unanswered: git subtree --squash) | SDT-OPS-002 |
| Q3 | SDT | Confirm the 12 curated flagship machine rooms (every other repo gets an auto Lite Lab) (default if unanswered: New list in 11 §6: SecondBrain, DSW-Local-RAG, Sudeep_final_submission, TRACE, ICARE, thesis-project, GRASP, UniFund-Cityupstart, accessibility-auditor, template-resume-automation, DSA, AI_Academy) | SDT-RES-006,SDT-WLD-008,SDT-WLD-004 |
| Q4 | SDT | Persona samples (writing, voice, decision rules) (default if unanswered: Profile summary only) | SDT-JRV-003 |
| Q5 | SDT | 6 m / 1 y / 3 y goals + secret-door rules (default if unanswered: Placeholder goals) | SDT-WLD-005,SDT-PRV-002 |
| Q6 | SDT | 5–10 past mistakes / lessons + top 3 decisions to simulate (default if unanswered: Empty ledger (lower accuracy)) | SDT-SIM-001,SDT-SIM-002 |
| Q8 | SDT | Hosting (ADR-003): A always-on home PC + Tailscale (recommended), B cloud VM, C laptop only (not 24/7) (default if unanswered: A) | SDT-JRV-001,SDT-JRV-004,SDT-OPS-005 |
| Q9 | SDT | Publishing: may your 3D likeness be public? Should the world replace sudeeparyan.github.io or live at a new URL? (default if unanswered: New URL; likeness public only after sign-off) | SDT-IMG-001,SDT-OPS-005,SDT-OPS-006 |
| Q10 | SDT | Costs: daily cap for the cloud API tier; Apple ($99/yr) and Google Play ($25 one-off) developer accounts — yes/no (default if unanswered: Cap = 0 (API off) until you set it; Android debug build only) | SDT-JRV-001,SDT-MOB-003 |
| Q11 | SDT | Did ChatBot/.env (public repo) ever hold a real API key? Rotate it; then purge the file from history or archive the repo (default if unanswered: Treat it as leaked: rotate, then archive the repo) | SDT-OWN-003,SDT-QA-005 |
| Q12 | SDT | Which of your 11 private repos may appear as locked shells (title + tech badge only, no code)? (default if unanswered: None shown) | SDT-REPO-001,SDT-DATA-003 |
| Q13 | SDT | About 10 repos are peer MSc projects or carry other people's names: show as anonymous "MSc support" moons, show with names, or hide? (default if unanswered: Anonymous moons, no names) | SDT-DATA-003 |
| Q14 | SDT | May the Twin speak with a clone of your voice? Owner mode only, or also for public visitors? (default if unanswered: Owner mode only; public visitors hear a preset voice) | SDT-RES-008,SDT-JRV-005 |

## 5. Tasks (the most urgent first)

For: an AI, `any-gemini`, `any-worker`, `claude` or `owner`. States: todo (not ready yet) · ready · doing · paused · review (waits for Claude) · blocked.

| ID | App | Task | For | State | Needs | Branch · resume here |
|---|---|---|---|---|---|---|
| SDT-OWN-001 | SDT | Context Batches 1–4 (07) | owner | ready | — | — |
| [SDT-OPS-001](./docs/plans/briefs/SDT-OPS-001.md) | SDT | Board per ADR-007 (Q7), .gitignore for private/secret paths, pre-commit secret & private-path guard, worker de | claude | doing | — | task/SDT-OPS-001 · lead building: board ported + config, tests green; next: hooks, desks, check |
| [SDT-OPS-002](./docs/plans/briefs/SDT-OPS-002.md) | SDT | Vendor the 4 must-have repos with git subtree --squash + vendor/MANIFEST.json incl | claude | ready | SDT-OPS-001 | — |
| [SDT-OPS-003](./docs/plans/briefs/SDT-OPS-003.md) | SDT | npm workspaces (apps/, packages/), uv workspace (services/), CI jobs | claude | ready | SDT-OPS-001 | — |
| [SDT-RES-001](./docs/plans/briefs/SDT-RES-001.md) | SDT | Map OpenJarvis's 32 modules to our needs | sonnet | doing | SDT-OPS-002 | lane/sonnet/SDT-RES-001 · Sonnet subagent (mid tier) working in _desks/sonnet/SDT-RES-001 on lane/sonnet/SDT-RES-001 |
| [SDT-RES-002](./docs/plans/briefs/SDT-RES-002.md) | SDT | Verify bili / bili-proxy and exports (./client, ./server, ./dsh) for (a) CLI dev desks and (b) a Jarvis sideca | sonnet2 | doing | SDT-OPS-002 | lane/sonnet2/SDT-RES-002 · Sonnet subagent working in _desks/sonnet/SDT-RES-002 on lane/sonnet/SDT-RES-002 |
| [SDT-RES-003](./docs/plans/briefs/SDT-RES-003.md) | SDT | Verify claude -p --output-format stream-json, agy -p --output-format stream-json --json-schema, google-antigra | gemini | ready | SDT-OWN-001 | — |
| [SDT-RES-004](./docs/plans/briefs/SDT-RES-004.md) | SDT | Curated skill pack + SKILL_ROUTER.md (06), including the skills picked in 12 (F-21 arjun988/blender-skills, F- | gemini | ready | SDT-OPS-001 | — |
| [SDT-RES-005](./docs/plans/briefs/SDT-RES-005.md) | SDT | Compare 5 photo-likeness pipelines (02 §3) | sonnet3 | doing | — | lane/sonnet3/SDT-RES-005 · Sonnet subagent working in _desks/sonnet/SDT-RES-005 on lane/sonnet/SDT-RES-005 |
| SDT-OWN-003 | SDT | Repo hygiene (11 §5) | owner | ready | — | — |
| [SDT-QA-005](./docs/plans/briefs/SDT-QA-005.md) | SDT | Read-only secret scan (gitleaks) of all 97 public original repos, cloned into a scratch folder outside this re | sonnet | blocked | SDT-OPS-001 | Haiku launch refused by Claude Code's safety classifier (scanning all repos for secrets); owner decides: run it yourself or approve |
| [SDT-RES-006](./docs/plans/briefs/SDT-RES-006.md) | SDT | Machine designs for the 12 flagship labs (11 §6) in the AI_World machine format (request, parts, switches, sce | sonnet4 | doing | — | lane/sonnet4/SDT-RES-006 · Sonnet subagent working in _desks/sonnet/SDT-RES-006 on lane/sonnet/SDT-RES-006 |
| [SDT-RES-007](./docs/plans/briefs/SDT-RES-007.md) | SDT | Code-graph spike (F-42, F-43) | sonnet5 | doing | — | lane/sonnet5/SDT-RES-007 · Sonnet subagent working in _desks/sonnet/SDT-RES-007 on lane/sonnet/SDT-RES-007 |
| [SDT-DATA-001](./docs/plans/briefs/SDT-DATA-001.md) | SDT | JSON Schema single source + generated Zod & Pydantic for biography, repos, skills, goals, decision-ledger, pre | claude | ready | SDT-OPS-003 | — |
| [SDT-REPO-001](./docs/plans/briefs/SDT-REPO-001.md) | SDT | All public repos (219 on 2026-11-28) + optional private shells via owner PAT in .env (never shipped) | gemini | todo | SDT-DATA-001 | — |
| [SDT-DATA-002](./docs/plans/briefs/SDT-DATA-002.md) | SDT | Extract Education, Experience, Projects, Skills, Certifications + profile summary from vendor/portfolio-legacy | sonnet | ready | SDT-DATA-001, SDT-OPS-002 | — |
| [SDT-QA-001](./docs/plans/briefs/SDT-QA-001.md) | SDT | Privacy scan v0 (canary tokens, private paths, emails, phones, keys) wired into CI from day one + contract tes | sonnet | ready | SDT-DATA-001 | — |
| SDT-JRV-001 | SDT | jarvis-core extending OpenJarvis + 4-tier router (ADR-006), owner-only gate for Tiers 2–3, daily API cap | claude | todo | SDT-RES-001, SDT-RES-003 | — |
| SDT-JRV-002 | SDT | Knowledge Vault | claude | todo | SDT-JRV-001, SDT-DATA-001 | — |
| SDT-OPS-004 | SDT | Encrypted vault backups to an owner-chosen private remote, restore drill, crypto-erase procedure (R12a) | claude | todo | SDT-JRV-002 | — |
| [SDT-OPS-007](./docs/plans/briefs/SDT-OPS-007.md) | SDT | Always-on builder runner (13 §4.1) | claude | todo | SDT-OPS-001, SDT-RES-003 | — |
| [SDT-DATA-003](./docs/plans/briefs/SDT-DATA-003.md) | SDT | Repo curation file from 11 (group, era, top feature, place, flagship, fork verdict) + schema + test | sonnet | ready | SDT-DATA-001 | — |
| SDT-RES-008 | SDT | Voice and face spike (F-23–F-25) | gemini | todo | SDT-OWN-001 | — |
| SDT-WLD-001 | SDT | Port AI_World engine (input, physics, Player, avatar loader, shots.mjs, perf breakdown, capture.mjs) + walking | claude | todo | SDT-OPS-003, SDT-REPO-001 | — |
| SDT-SIM-001 | SDT | Decision & Mistake Ledger service + Pre-Mortem Mistake Shield (finds analogous past mistakes, enforces rule_fo | claude | todo | SDT-JRV-002 | — |
| SDT-SIM-002 | SDT | 3-agent scenario simulator, 5 modes, prediction receipts, weekly Brier calibration (ADR-008) | claude | todo | SDT-SIM-001 | — |
| SDT-JRV-003 | SDT | Dual persona (Twin + Co-Pilot) calibrated from owner samples (Q4) | claude | todo | SDT-JRV-002 | — |
| SDT-GEN-001 | SDT | Golden sets | gemini | todo | SDT-JRV-002 | — |
| SDT-UI-001 | SDT | Twin chat + Simulation panel + one-tap Capture (3D HUD and 2D) | sonnet | todo | SDT-WLD-001, SDT-JRV-003 | — |
| SDT-UI-002 | SDT | 2D /portfolio route from the same bundles | sonnet | todo | SDT-WLD-001, SDT-DATA-002, SDT-REPO-001 | — |
| SDT-IMG-001 | SDT | Avatar turnaround + concept boards for the 12-robot roster (13 §3.1) | gemini | todo | SDT-OWN-001, SDT-RES-005 | — |
| SDT-JRV-006 | SDT | Converters | claude | todo | SDT-JRV-002 | — |
| SDT-SIM-003 | SDT | Council mode across router tiers (F-60) + seeded runs (F-61) + machine.events.json export (F-62, ADR-012) | claude | todo | SDT-SIM-002 | — |
| SDT-RES-009 | SDT | Self-improvement stack spike (13 §5) | gemini | todo | SDT-GEN-001 | — |
| SDT-AVT-001 | SDT | Build the chosen likeness pipeline | claude | todo | SDT-IMG-001, SDT-WLD-001 | — |
| SDT-BLD-001 | SDT | 5 robot rigs with state animations | gemini | todo | SDT-IMG-001 | — |
| SDT-BLD-002 | SDT | Modular zone kits with baked atlases | gemini | todo | SDT-WLD-001 | — |
| SDT-AVT-002 | SDT | Robot crew runtime driven by board + OpenJarvis telemetry | claude | todo | SDT-BLD-001 | — |
| SDT-BLD-003 | SDT | Robot Factory parts kit (13 §3.2, ADR-013) | gemini | todo | SDT-IMG-001 | — |
| SDT-AVT-003 | SDT | Robot Factory runtime | claude | todo | SDT-BLD-003, SDT-AVT-002 | — |
| SDT-REPO-002 | SDT | Code graph + How this repo works wall map for every public original (F-14, F-42) | gemini | todo | SDT-RES-007, SDT-REPO-001 | — |
| SDT-WLD-002 | SDT | Command Nexus with live dashboards and robot desks | claude | todo | SDT-AVT-002, SDT-BLD-002 | — |
| SDT-WLD-003 | SDT | School → Amrita → NCI → Industry/FDE districts | claude | todo | SDT-DATA-002, SDT-BLD-002 | — |
| SDT-WLD-004 | SDT | All repos floating by group (11 §7) + Lite Lab for every repo from its code graph + the 12 flagship machine ro | claude | todo | SDT-REPO-001, SDT-REPO-002, SDT-WLD-008 | — |
| SDT-WLD-005 | SDT | Skill Forge constellation + Future Horizon goals | claude | todo | SDT-DATA-002 | — |
| SDT-WLD-006 | SDT | 3D Chrono-Mirror (public demo sandbox) | claude | todo | SDT-SIM-002, SDT-WLD-002 | — |
| SDT-UI-003 | SDT | Repo search, cluster filter, inspector | sonnet | todo | SDT-WLD-004 | — |
| SDT-WLD-007 | SDT | Agent Office floor (F-05, F-32) | claude | todo | SDT-AVT-003, SDT-WLD-002 | — |
| SDT-WLD-008 | SDT | Generic machine room that replays machine.events.json (ADR-012) + Code Realm portal from your DSA repo (F-08, | claude | todo | SDT-RES-006, SDT-REPO-002, SDT-WLD-001 | — |
| SDT-GEN-003 | SDT | Sound pack made with earshot (F-33) | gemini | todo | SDT-WLD-001 | — |
| SDT-OPS-005 | SDT | Preview deploy per ADR-003 (Q8/Q9 gated) | claude | todo | SDT-WLD-002 | — |
| SDT-MOB-001 | SDT | PUBG / Free Fire free-roam controls (03 §2) | claude | todo | SDT-WLD-002 | — |
| SDT-MOB-002 | SDT | Temple Run pathway mode | claude | todo | SDT-MOB-001, SDT-WLD-003 | — |
| SDT-UI-004 | SDT | Minimap + fast-travel map | sonnet | todo | SDT-MOB-001 | — |
| SDT-QA-002 | SDT | Multi-touch and swipe regression suite | sonnet | todo | SDT-MOB-002 | — |
| SDT-UI-006 | SDT | UI quality gate (F-13, F-34, F-35, F-38) | sonnet | todo | SDT-UI-002 | — |
| SDT-OWN-002 | SDT | Real-phone playtest (mid-range Android + iPhone) | owner | todo | SDT-QA-002 | — |
| SDT-JRV-004 | SDT | 24/7 Goal-GPS daemon | claude | todo | SDT-SIM-002 | — |
| SDT-JRV-005 | SDT | Push-to-talk voice (engine from SDT-RES-008), streaming replies, avatar lip-sync, audio-description mode (F-15 | claude | todo | SDT-JRV-003, SDT-MOB-001, SDT-RES-008 | — |
| SDT-PRV-001 | SDT | WebAuthn passkeys + AES-256-GCM vault service | claude | todo | SDT-JRV-002 | — |
| SDT-PRV-002 | SDT | Vault doors, hidden rooms, private simulation chamber, streamed only after unlock | claude | todo | SDT-PRV-001, SDT-WLD-002, SDT-WLD-006 | — |
| SDT-JRV-007 | SDT | Operator agents (F-50–F-53) | claude | todo | SDT-JRV-004 | — |
| SDT-UI-005 | SDT | Workforce HUD (F-16, F-80) | sonnet | todo | SDT-JRV-007 | — |
| SDT-JRV-008 | SDT | Improvement loop v1 (13 §5, ADR-011) | claude | todo | SDT-JRV-007, SDT-RES-009 | — |
| SDT-QA-003 | SDT | Full privacy boundary tests + STRIDE / OWASP LLM Top 10 review | sonnet | todo | SDT-PRV-002 | — |
| SDT-MOB-003 | SDT | Capacitor 7 iOS/Android | claude | todo | SDT-MOB-002, SDT-PRV-002 | — |
| SDT-QA-004 | SDT | Full regression | sonnet | todo | SDT-MOB-003 | — |
| SDT-GEN-002 | SDT | YouTube launch script, hooks, Shorts storyboard, made with F-90–F-92 (claude-code-video-toolkit, video-editing | gemini | todo | SDT-QA-004 | — |
| SDT-OPS-006 | SDT | Production deploy after owner sign-off (Q9) | claude | todo | SDT-QA-004 | — |
| SDT-QA-006 | SDT | Guardrail tests for the improvement loop | sonnet | todo | SDT-JRV-008 | — |

## 6. Goals and milestones

| Milestone | App | Goal | Open tasks | Merged | State |
|---|---|---|---|---|---|
| SDT-M0 | SDT | Sprint 0: Board, CI, vendored repos, and de-risking spikes answered | 13 | 0 | open |
| SDT-M1 | SDT | Sprint 1: Walking skeleton + Knowledge Vault (capture anything, search it, see all repos in 3D) | 11 | 0 | open |
| SDT-M2 | SDT | Sprint 2: Self-Simulation MVP + Digital Twin (decision ledger, mistake shield, 3-branch simulation, Twin chat) | 10 | 0 | open |
| SDT-M3 | SDT | Sprint 3: Your photo-based avatar + 5 robot agents | 7 | 0 | open |
| SDT-M4 | SDT | Sprint 4: All world zones, every repo walkable, Chrono-Mirror chamber, preview deploy | 10 | 0 | open |
| SDT-M5 | SDT | Sprint 5: PUBG/Free Fire + Temple Run controls, passed on a real phone | 6 | 0 | open |
| SDT-M6 | SDT | Sprint 6: 24/7 Goal-GPS daemon, voice, Privacy World | 8 | 0 | open |
| SDT-M7 | SDT | Sprint 7: iOS/Android app, full regression, launch | 5 | 0 | open |

(Claude keeps `_board\goals.md`.)

## 7. Done in the last 24 hours (older: `_board\done.md`)

| ID | App | Task | By | Finished | Result |
|---|---|---|---|---|---|
