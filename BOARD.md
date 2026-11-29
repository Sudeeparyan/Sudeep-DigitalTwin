# BOARD: who is doing what in Sudeep's Digital World (SDT)

Updated 2026-11-29 09:58 UTC by `_board\board.py`. **Only the Inbox keeps your edits**; everything else is rewritten from `_board\state.json` (a hand edit there is undone, with a copy in `_board\rejected\`).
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
- [ ] **Privacy first (Q22):** personal data in the old-portfolio snapshot (removed from the files on 2026-11-29) is still in this public repo's git history, on 4 old `task/*` branches, and in your public portfolio repo; the details are in the lead's report to you, not here. Purging history needs your yes; fixing the portfolio repo is yours
- [ ] **Security first:** your public `ChatBot` repo has a committed `.env` file. If it ever held a real key, rotate that key (Q11, `SDT-OWN-003`)
- [x] Owner: "start the development implementation and build the application"; Opus leads, models picked by task tier (`TASKS.md` §1 Model Tiers) → `IMPLEMENTATION: ON` (2026-11-28)
- [ ] Answer Q1–Q23 below when you can (Q16–Q19: video plan, docs/plans/14; Q20–Q21: Agent Hub, docs/plans/15; Q22: privacy purge; Q23: biography); until then each question's default applies (Q7 answered by the lead: standalone board, see `_board/README.md`)
- [x] SDT-OPS-001: board live (standalone, `_board/board.py` + `config.json`), 70 tasks seeded from TASKS.md, Q1–Q14 asked with defaults (2026-11-28)
- [ ] 
<!-- /inbox -->

## 2. Notices

- 28 Nov 17:14: Research merged: RES-001 OpenJarvis map, RES-002 billion-context, RES-005 avatar (recommend pipeline B), RES-006 machines (AI_Academy too thin; VisionIreland_DUB14 suggested for Q3)
- 28 Nov 16:57: Q7 answered: Standalone board in this repo (lead, 2026-11-28): the ai_world board resolves app desks under its own root, so a project outside it would need board.py changes on a live shared board. Can move later.

## 3. Who is doing what

| AI | Runs in | State | Task | Since | Last sign of life | Next |
|---|---|---|---|---|---|---|
| **claude** | Claude Code (Opus 5.5): lead, high tier | working | SDT-JRV-002: Knowledge Vault | 09:58 | 09:58 board | — |
| **gemini** | Antigravity (Gemini): Blender MCP, images, research | off | — | — | — | — |
| **sonnet** | Claude Code subagent: Sonnet 5.5 (mid tier) or Haiku 5.5 (low tier) | idle | — | — | — | — |
| **sonnet2** | Claude Code subagent (Sonnet 5.5, mid tier) | idle | — | — | 01:48 | — |
| **sonnet3** | Claude Code subagent (Sonnet 5.5, mid tier) | idle | — | — | 02:01 | — |
| **sonnet4** | Claude Code subagent (Sonnet 5.5, mid tier) | idle | — | — | 00:19 | — |
| **sonnet5** | Claude Code subagent (Sonnet 5.5, mid tier) | idle | — | — | 01:48 | — |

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
| Q15 | SDT | Install the Rust + MSVC build toolchain (several GB) so OpenJarvis's fast Rust memory backends work? (default if unanswered: no; stay on the pure-Python KnowledgeStore + HybridSearch, RES-001) | SDT-JRV-002 |
| Q16 | SDT | May Studio-Cam put your face (avatar or photos) or your cloned voice in auto-made launch videos? (default if unanswered: No; robots, UI and text only) | SDT-GEN-004,SDT-JRV-012 |
| Q17 | SDT | For YouTube videos in the watch queue: captions only, or also download a temporary copy to read frames (YouTube's terms restrict downloading)? (default if unanswered: captions only; frames only when you ask for that one video) | SDT-OPS-008,SDT-JRV-011 |
| Q18 | SDT | Where should approved launch videos live? (default if unanswered: GitHub Release assets on this repo; posting to YouTube/LinkedIn stays manual) | SDT-GEN-004,SDT-GEN-005 |
| Q19 | SDT | Also install /watch and /brag as Claude Code plugins for ALL your projects, outside this repo? (default if unanswered: No, project-scoped copies here only; you can run: /plugin marketplace add taoufik123-collab/claude-watch, /plugin install watch@claude-watch, /plugin marketplace add latent-spaces/brag, /plugin install brag@brag) | SDT-OPS-008 |
| Q20 | SDT | Agent Hub: promote this repo as a public skill collection (README badge, skills.sh listing)? Default: no; licences stay inside each skill and repo-only skills stay hidden (docs/plans/15 §9). | — |
| Q21 | SDT | Agent Hub: may agents run npx skills find (sends search words to skills.sh)? Default: only when you ask; generic words only, telemetry off (docs/plans/15 §9). | — |
| Q22 | SDT | Privacy (R16): the removed old-portfolio snapshot is still in this public repo's git history (and on the merged task/* branches). May claude rewrite history and force-push to purge it, and delete those merged branches? Default: no, nothing is rewritten without you. Also fix it at the source: your public sudeeparyan.github.io repo still publishes the same files. | — |
| Q23 | SDT | Biography (SDT-DATA-002): confirm you authored the 4 AI Academy family screenshots (co-founded product); release the 3 held-back company projects? Default: keep them held back; images stay until you say otherwise. | — |

## 5. Tasks (the most urgent first)

For: an AI, `any-gemini`, `any-worker`, `claude` or `owner`. States: todo (not ready yet) · ready · doing · paused · review (waits for Claude) · blocked.

| ID | App | Task | For | State | Needs | Branch · resume here |
|---|---|---|---|---|---|---|
| SDT-OWN-001 | SDT | Context Batches 1–4 (07) | owner | ready | — | — |
| [SDT-RES-003](./docs/plans/briefs/SDT-RES-003.md) | SDT | Verify claude -p --output-format stream-json, agy -p --output-format stream-json --json-schema, google-antigra | gemini | ready | SDT-OWN-001 | — |
| SDT-OWN-003 | SDT | Repo hygiene (11 §5) | owner | ready | — | — |
| [SDT-QA-005](./docs/plans/briefs/SDT-QA-005.md) | SDT | Read-only secret scan (gitleaks) of all 97 public original repos, cloned into a scratch folder outside this re | sonnet | blocked | SDT-OPS-001 | Haiku launch refused by Claude Code's safety classifier (scanning all repos for secrets); owner decides: run it yourself or approve |
| [SDT-REPO-001](./docs/plans/briefs/SDT-REPO-001.md) | SDT | All public repos (219 on 2026-11-28) + optional private shells via owner PAT in .env (never shipped) | gemini | todo | SDT-DATA-001 | — |
| [SDT-JRV-002](./docs/plans/briefs/SDT-JRV-002.md) | SDT | Knowledge Vault | claude | doing | SDT-JRV-001, SDT-DATA-001 | task/SDT-JRV-002 · started: owner said skip Ollama for now (disk); BM25 search, vector half switches on when an Ollama embedder answers |
| SDT-OPS-004 | SDT | Encrypted vault backups to an owner-chosen private remote, restore drill, crypto-erase procedure (R12a) | claude | todo | SDT-JRV-002 | — |
| [SDT-OPS-007](./docs/plans/briefs/SDT-OPS-007.md) | SDT | Always-on builder runner (13 §4.1) | claude | todo | SDT-OPS-001, SDT-RES-003 | — |
| SDT-RES-008 | SDT | Voice and face spike (F-23–F-25) | gemini | todo | SDT-OWN-001 | — |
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
| SDT-JRV-011 | SDT | Video Memory service: watch pipeline, local-first transcription, vault notes, timestamped recall (14 §4) | claude | todo | SDT-JRV-002, SDT-DATA-004, SDT-RES-010 | — |
| SDT-GEN-004 | SDT | Brag Studio runner: public non-fork repos, headless brag-slim, gates 1-4 (14 §5) | sonnet | todo | SDT-OPS-008, SDT-RES-010, SDT-REPO-001, SDT-DATA-004 | — |
| SDT-QA-007 | SDT | Video privacy guard tests (R25) | sonnet | todo | SDT-JRV-011, SDT-GEN-004 | — |
| SDT-GEN-005 | SDT | First 13 trailers: 12 flagship labs + SDT-M1 world brag (after Q3) | sonnet | todo | SDT-GEN-004 | — |
| SDT-WLD-010 | SDT | Island trailer holo-screens: poster atlas + one shared VideoTexture (14 §5.6) | claude | todo | SDT-WLD-004, SDT-DATA-004 | — |
| SDT-JRV-012 | SDT | Reel-Scout + Studio-Cam video jobs, Hook Library, self-watch loop (14 §6-7) | claude | todo | SDT-JRV-007, SDT-JRV-011, SDT-GEN-004 | — |
| SDT-UI-007 | SDT | Memory Cinema (owner) + Learning Log (public) panels (14 §4.5) | sonnet | todo | SDT-JRV-011, SDT-UI-001 | — |
| SDT-OWN-004 | SDT | Answer video questions Q16-Q19; optional Takeout watch-history.json (14 §8) | owner | todo | — | — |
| SDT-HUB-003 | SDT | Builder agent definitions + Jarvis loadout dispatch with skills use (15 §7) | claude | todo | SDT-HUB-001, SDT-JRV-001 | — |

## 6. Goals and milestones

| Milestone | App | Goal | Open tasks | Merged | State |
|---|---|---|---|---|---|
| SDT-M0 | SDT | Sprint 0: Board, CI, vendored repos, and de-risking spikes answered | 5 | 9 | open |
| SDT-M1 | SDT | Sprint 1: Walking skeleton + Knowledge Vault (capture anything, search it, see all repos in 3D) | 5 | 9 | open |
| SDT-M2 | SDT | Sprint 2: Self-Simulation MVP + Digital Twin (decision ledger, mistake shield, 3-branch simulation, Twin chat) | 11 | 0 | open |
| SDT-M3 | SDT | Sprint 3: Your photo-based avatar + 5 robot agents | 7 | 0 | open |
| SDT-M4 | SDT | Sprint 4: All world zones, every repo walkable, Chrono-Mirror chamber, preview deploy | 14 | 0 | open |
| SDT-M5 | SDT | Sprint 5: PUBG/Free Fire + Temple Run controls, passed on a real phone | 6 | 0 | open |
| SDT-M6 | SDT | Sprint 6: 24/7 Goal-GPS daemon, voice, Privacy World | 10 | 0 | open |
| SDT-M7 | SDT | Sprint 7: iOS/Android app, full regression, launch | 5 | 0 | open |

(Claude keeps `_board\goals.md`.)

## 7. Done in the last 24 hours (older: `_board\done.md`)

| ID | App | Task | By | Finished | Result |
|---|---|---|---|---|---|
| SDT-JRV-001 | SDT | jarvis-core extending OpenJarvis + 4-tier router (ADR-006), owner-only gate for Tiers 2–3, daily API cap | claude | 09:26 | merged: jarvis-core: router (4 tiers, policies, breaker with reset time, owner reserve), owner gate (token+loopback; no caller = visitor), daily cap (reserve before call). 69 tests, 6/6 mutants caught, CI 5/5. Live: Claude answered via real server in 3.0 s; Tiers 1/3/4 refuse with real reasons (no Ollama, no agy, cap 0) |
| SDT-OPS-010 | SDT | Board reads survive a concurrent write on Windows (CI race in test_eight_ais) + stale doc ranges | claude | 08:53 | merged: 158b4d8: load_state retries on Windows PermissionError; real-process test fails on old code, passes now; CI 5/5 green; stale Q/R ranges fixed |
| SDT-HUB-002 | SDT | Agent Hub intake gate for new skills + weekly update check (15 §5) | claude | 02:56 | merged: intake gate (rejects find-skills' -g -y line; console-only owner approval), search-only find-skills, weekly update check; last30days upstream moved |
| SDT-HUB-004 | SDT | 2D /hub page + Agent Office skill wall data layer (15 §8) | claude | 02:50 | merged: /hub page: 93 skills + 13 robots, search/filters, no 3D engine on the hub; capture determinism fixed (10/10) |
| SDT-WLD-001 | SDT | Port AI_World engine (input, physics, Player, avatar loader, shots.mjs, perf breakdown, capture.mjs) + walking | claude | 02:26 | merged: walkable Nexus with 223 repo islands, 36 draw calls, two-thumb touch, deterministic capture; privacy gate on dist green |
| SDT-OPS-009 | SDT | /watch fixes from RES-010: frame timestamps, long-video frame coverage, doubled auto-captions, short-video self-review, Deep frame budget | claude | 02:13 | merged: frame labels exact, full-video coverage (tutorial max gap 41s), captions 1.00x, short-video self-review; 39 watch tests; CI green |
| SDT-HUB-001 | SDT | Agent Hub v1: skill fixes, licences, audit, catalog contract, hub.py, loadouts, CI (15) | claude | 02:04 | merged: Agent Hub: 93 skills + 13 robot loadouts, audit, catalog contract, hub.py; fixed 2 unloadable skills; CI incl. live skills@1.9.1 conformance |
| SDT-RES-010 | SDT | Measure video in/out on this PC: Skim/Watch/Deep, local Whisper, one brag-slim run (14) | sonnet3 | 02:03 | merged: defaults and go/no-go measured; 3 /watch defects -> SDT-OPS-009; CUDA recipe for local Whisper |
| SDT-DATA-002 | SDT | Extract Education, Experience, Projects, Skills, Certifications + profile summary from vendor/portfolio-legacy | sonnet5 | 01:59 | merged: biography bundle (4 education, 3 experience, 11 projects, 10 certs, 39 skills, 5 reviewed images); extractor reads a local pinned clone; found personal data in the vendored portfolio, now removed (74e4c6f) |
| SDT-QA-001 | SDT | Privacy scan v0 (canary tokens, private paths, emails, phones, keys) wired into CI from day one + contract tes | sonnet2 | 01:56 | merged: privacy scan v0, 58 tests; wired test:scan into world-data tests; lead sweep of own tracked files found no further personal data |
| SDT-DATA-004 | SDT | WatchNote, HookPattern, TrailerManifest contracts (14, R20) | claude | 00:21 | merged: watch-note/hook-pattern/trailer-manifest + live watch-note contract test (found and fixed YAML base-60 duration bug) |
| SDT-DATA-003 | SDT | Repo curation file from 11 (group, era, top feature, place, flagship, fork verdict) + schema + test | sonnet4 | 00:20 | merged: 221 entries (97 originals + 124 forks; 2 forks post-snapshot), 12 flagships, 14 anonymous; test parses doc 11 so they cannot drift |
| SDT-DATA-001 | SDT | JSON Schema single source + generated Zod & Pydantic for biography, repos, skills, goals, decision-ledger, pre | claude | 00:14 | merged: 15 schemas / 14 contracts, Zod + Pydantic codegen with --check, 3-validator round-trip tests; CI green on Linux |
| SDT-OPS-008 | SDT | Project-scoped /watch + /brag-slim, adapted to SDT rules (14 §3, ADR-015, R25) | claude | 00:02 | merged: /watch (skim/watch/deep, local Whisper, R25 cloud gate, vault capture) + /brag-slim (gate refuses forks/private); 27+8 tests, CI green |
| SDT-RES-007 | SDT | Code-graph spike (F-42, F-43) | sonnet5 | 28 Nov 23:59 | merged: code-review-graph 2.4.0 confirmed (ADR-010); export sdt.repo-graph/1 with caps; GitNexus rejected (licence, speed, size) |
| SDT-RES-004 | SDT | Curated skill pack + SKILL_ROUTER.md (06), including the skills picked in 12 (F-21 arjun988/blender-skills, F- | sonnet2 | 28 Nov 23:59 | merged: 8 packs / 91 skills under .agents/, router, credits incl. claude-watch + brag; audit clean (no hooks, no network scripts, no secrets) |
| SDT-OPS-003 | SDT | npm workspaces (apps/, packages/), uv workspace (services/), CI jobs | claude | 28 Nov 17:40 | merged: CI green on all 4 jobs (run after f1f5722); merged d1b2b6a |
| SDT-RES-006 | SDT | Machine designs for the 12 flagship labs (11 §6) in the AI_World machine format (request, parts, switches, sce | sonnet4 | 28 Nov 17:13 | merged |
| SDT-RES-005 | SDT | Compare 5 photo-likeness pipelines (02 §3) | sonnet3 | 28 Nov 17:13 | merged |
| SDT-RES-002 | SDT | Verify bili / bili-proxy and exports (./client, ./server, ./dsh) for (a) CLI dev desks and (b) a Jarvis sideca | sonnet2 | 28 Nov 17:13 | merged |
| SDT-RES-001 | SDT | Map OpenJarvis's 32 modules to our needs | sonnet | 28 Nov 17:13 | merged |
| SDT-OPS-002 | SDT | Vendor the 4 must-have repos with git subtree --squash + vendor/MANIFEST.json incl | claude | 28 Nov 17:13 | merged |
| SDT-OPS-001 | SDT | Board per ADR-007 (Q7), .gitignore for private/secret paths, pre-commit secret & private-path guard, worker de | claude | 28 Nov 17:00 | merged |
