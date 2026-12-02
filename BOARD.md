# BOARD: who is doing what in Sudeep's Digital World (SDT)

Updated 2026-12-02 08:43 UTC by `_board\board.py`. **Only the Inbox keeps your edits**; everything else is rewritten from `_board\state.json` (a hand edit there is undone, with a copy in `_board\rejected\`).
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

- 01 Dec 08:59: Owner authorized full-board execution (A1-A4): Q1-Q23 defaults active, SDT-QA-005 approved, SDT-OWN-001..004 kept for owner sign-off
- 28 Nov 17:14: Research merged: RES-001 OpenJarvis map, RES-002 billion-context, RES-005 avatar (recommend pipeline B), RES-006 machines (AI_Academy too thin; VisionIreland_DUB14 suggested for Q3)
- 28 Nov 16:57: Q7 answered: Standalone board in this repo (lead, 2026-11-28): the ai_world board resolves app desks under its own root, so a project outside it would need board.py changes on a live shared board. Can move later.

## 3. Who is doing what

| AI | Runs in | State | Task | Since | Last sign of life | Next |
|---|---|---|---|---|---|---|
| **claude** | Claude Code (Opus 5.5): lead, high tier | idle | — | — | 29 Nov 09:58 | — |
| **gemini** | Antigravity (Gemini): Blender MCP, images, research | off | — | — | — | — |
| **sonnet** | Claude Code subagent: Sonnet 5.5 (mid tier) or Haiku 5.5 (low tier) | off | — | — | — | — |
| **sonnet2** | Claude Code subagent (Sonnet 5.5, mid tier) | off | — | — | 29 Nov 01:48 | — |
| **sonnet3** | Claude Code subagent (Sonnet 5.5, mid tier) | off | — | — | 29 Nov 02:01 | — |
| **sonnet4** | Claude Code subagent (Sonnet 5.5, mid tier) | off | — | — | 29 Nov 00:19 | — |
| **sonnet5** | Claude Code subagent (Sonnet 5.5, mid tier) | off | — | — | 29 Nov 01:48 | — |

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
| SDT-OWN-003 | SDT | Repo hygiene (11 §5) | owner | ready | — | — |
| [SDT-MOB-002](./docs/plans/briefs/SDT-MOB-002.md) | SDT | Temple Run pathway mode | claude | todo | SDT-MOB-001, SDT-WLD-003 | — |
| [SDT-UI-004](./docs/plans/briefs/SDT-UI-004.md) | SDT | Minimap + fast-travel map | sonnet | todo | SDT-MOB-001 | — |
| [SDT-QA-002](./docs/plans/briefs/SDT-QA-002.md) | SDT | Multi-touch and swipe regression suite | sonnet | todo | SDT-MOB-002 | — |
| SDT-OWN-002 | SDT | Real-phone playtest (mid-range Android + iPhone) | owner | todo | SDT-QA-002 | — |
| [SDT-JRV-005](./docs/plans/briefs/SDT-JRV-005.md) | SDT | Push-to-talk voice (engine from SDT-RES-008), streaming replies, avatar lip-sync, audio-description mode (F-15 | claude | todo | SDT-JRV-003, SDT-MOB-001, SDT-RES-008 | — |
| [SDT-QA-003](./docs/plans/briefs/SDT-QA-003.md) | SDT | Full privacy boundary tests + STRIDE / OWASP LLM Top 10 review | sonnet | todo | SDT-PRV-002 | — |
| [SDT-MOB-003](./docs/plans/briefs/SDT-MOB-003.md) | SDT | Capacitor 7 iOS/Android | claude | todo | SDT-MOB-002, SDT-PRV-002 | — |
| [SDT-QA-004](./docs/plans/briefs/SDT-QA-004.md) | SDT | Full regression | sonnet | todo | SDT-MOB-003 | — |
| [SDT-GEN-002](./docs/plans/briefs/SDT-GEN-002.md) | SDT | YouTube launch script, hooks, Shorts storyboard, made with F-90–F-92 (claude-code-video-toolkit, video-editing | gemini | todo | SDT-QA-004 | — |
| [SDT-OPS-006](./docs/plans/briefs/SDT-OPS-006.md) | SDT | Production deploy after owner sign-off (Q9) | claude | todo | SDT-QA-004 | — |
| [SDT-QA-006](./docs/plans/briefs/SDT-QA-006.md) | SDT | Guardrail tests for the improvement loop | sonnet | todo | SDT-JRV-008 | — |
| SDT-OWN-004 | SDT | Answer video questions Q16-Q19; optional Takeout watch-history.json (14 §8) | owner | todo | — | — |

## 6. Goals and milestones

| Milestone | App | Goal | Open tasks | Merged | State |
|---|---|---|---|---|---|
| SDT-M0 | SDT | Sprint 0: Board, CI, vendored repos, and de-risking spikes answered | 3 | 11 | open |
| SDT-M1 | SDT | Sprint 1: Walking skeleton + Knowledge Vault (capture anything, search it, see all repos in 3D) | 0 | 14 | open |
| SDT-M2 | SDT | Sprint 2: Self-Simulation MVP + Digital Twin (decision ledger, mistake shield, 3-branch simulation, Twin chat) | 0 | 12 | open |
| SDT-M3 | SDT | Sprint 3: Your photo-based avatar + 5 robot agents | 0 | 7 | open |
| SDT-M4 | SDT | Sprint 4: All world zones, every repo walkable, Chrono-Mirror chamber, preview deploy | 0 | 14 | open |
| SDT-M5 | SDT | Sprint 5: PUBG/Free Fire + Temple Run controls, passed on a real phone | 4 | 2 | open |
| SDT-M6 | SDT | Sprint 6: 24/7 Goal-GPS daemon, voice, Privacy World | 2 | 8 | open |
| SDT-M7 | SDT | Sprint 7: iOS/Android app, full regression, launch | 5 | 0 | open |

(Claude keeps `_board\goals.md`.)

## 7. Done in the last 24 hours (older: `_board\done.md`)

| ID | App | Task | By | Finished | Result |
|---|---|---|---|---|---|
| SDT-PRV-002 | SDT | Vault doors, hidden rooms, private simulation chamber, streamed only after unlock | claude | 08:43 | merged: Zone 6 Biometric Privacy Vaults merged and mounted: sealed visitor airlock, 14 Vitest PASS, 0 leaks |
| SDT-MOB-001 | SDT | PUBG / Free Fire free-roam controls (03 §2) | claude | 08:43 | merged: PUBG/Free-Fire multi-touch mobile controls merged: 3-touch simultaneous input, sprint-lock, 21 Vitest PASS |
| SDT-OPS-005 | SDT | Preview deploy per ADR-003 (Q8/Q9 gated) | claude | 08:43 | merged: Owner-gated preview deploy workflow & runbook merged: workflow_dispatch + canary abort verified |
| SDT-UI-003 | SDT | Repo search, cluster filter, inspector | sonnet | 08:43 | merged: Repo Explorer HUD merged and wired: 1.4ms search across 262 repos, 8 Vitest PASS, 0 axe violations |
| SDT-WLD-010 | SDT | Island trailer holo-screens: poster atlas + one shared VideoTexture (14 §5.6) | claude | 08:43 | merged: Island Trailer Holo-Screens merged and mounted: 13 posters + 1 shared VideoTexture, +1 draw call, 8 Vitest PASS |
| SDT-UI-005 | SDT | Workforce HUD (F-16, F-80) | sonnet | 08:24 | merged: Workforce & Approval Tray HUD merged and wired: 10 Vitest PASS, 0 axe violations |
| SDT-JRV-012 | SDT | Reel-Scout + Studio-Cam video jobs, Hook Library, self-watch loop (14 §6-7) | claude | 08:24 | merged: Reel-Scout & Studio-Cam agents merged: Hook Library, self-watch loop, hard publish gate, 12 pytest PASS |
| SDT-JRV-008 | SDT | Improvement loop v1 (13 §5, ADR-011) | claude | 08:24 | merged: Safe Self-Improvement Loop v1 merged: immutable fence, 80/20 gate, 24h canary rollback, 28 pytest PASS |
| SDT-WLD-007 | SDT | Agent Office floor (F-05, F-32) | claude | 08:24 | merged: Agent Office Z7 merged: Builder/Operator decks, Skill Wall, 6 draw calls, 8 Vitest PASS |
| SDT-WLD-006 | SDT | 3D Chrono-Mirror (public demo sandbox) | claude | 08:02 | merged: Chrono Mirror Chamber Z6 merged: 3-branch prisms & Pre-Mortem Shield, 4 draw calls, 7 Vitest PASS |
| SDT-WLD-005 | SDT | Skill Forge constellation + Future Horizon goals | claude | 08:02 | merged: Skill Forge Z4 & Future Horizon Z5 merged: 6 monoliths, pure XP engine, 3 beacons, 8 Vitest PASS |
| SDT-WLD-004 | SDT | All repos floating by group (11 §7) + Lite Lab for every repo from its code graph + the 12 flagship machine ro | claude | 08:02 | merged: Repo Archipelago & Lite Lab 3D diorama merged: 232 repos + 97 graphs validated, 7 Vitest PASS |
| SDT-WLD-003 | SDT | School → Amrita → NCI → Industry/FDE districts | claude | 08:02 | merged: Career Odyssey Z2 skyway merged: 5 eras, 8 milestones from biography.json, 5 draw calls, 8 Vitest PASS |
| SDT-WLD-002 | SDT | Command Nexus with live dashboards and robot desks | claude | 08:02 | merged: Command Nexus Z1 hub merged: KPI pillars, 6 zone portals, 5 draw calls, 9 Vitest PASS |
| SDT-JRV-007 | SDT | Operator agents (F-50–F-53) | claude | 00:38 | merged: Merged task/SDT-JRV-007: 6 Operator Agents + Approval Tray + MCP allowlist + PII scrubber + NEVER_SENDS guard; 44/44 pytest, privacy-scan PASS |
| SDT-AVT-003 | SDT | Robot Factory runtime | claude | 00:38 | merged: Merged task/SDT-AVT-003: Robot Factory runtime (13 roster + 6912 hash combos, 50+ robots <=15 draw calls); 5/5 Vitest, privacy-scan PASS |
| SDT-AVT-002 | SDT | Robot crew runtime driven by board + OpenJarvis telemetry | claude | 00:38 | merged: Merged task/SDT-AVT-002: 5-Hero Robot Crew runtime (<=5 draw calls, fail-closed public telemetry); 5/5 Vitest, privacy-scan PASS |
| SDT-UI-007 | SDT | Memory Cinema (owner) + Learning Log (public) panels (14 §4.5) | sonnet | 00:24 | merged: Merged lane/sonnet/SDT-UI-007: Owner Memory Cinema + Public Learning Log wired in Hud.tsx; 10 Vitest + UI quality + privacy-scan PASS |
| SDT-UI-006 | SDT | UI quality gate (F-13, F-34, F-35, F-38) | sonnet | 00:24 | merged: Merged lane/sonnet/SDT-UI-006: DESIGN.md, theme tokens, anti-slop + axe-core UI quality gate (--self-test PASS) + CI workflow; 17 Vitest PASS |
| SDT-GEN-005 | SDT | First 13 trailers: 12 flagship labs + SDT-M1 world brag (after Q3) | sonnet | 00:24 | merged: Merged lane/gemini/SDT-GEN-005: 13 Brag Studio WebP trailer posters (14-21 KB <= 120 KB) + trailers.json; 8/8 pytest PASS |
| SDT-QA-007 | SDT | Video privacy guard tests (R25) | sonnet | 00:24 | merged: Merged lane/sonnet/SDT-QA-007: Video Memory & Brag Studio 122-test privacy/safety matrix + SSRF URL hardening; 122/122 pytest PASS |
| SDT-WLD-008 | SDT | Generic machine room that replays machine.events.json (ADR-012) + Code Realm portal from your DSA repo (F-08, | claude | 00:24 | merged: Merged task/SDT-WLD-008: Generic 3D Machine Room (DSW-Local-RAG 8 combos, 12 flagships, DSA Code Realm, 6 draw calls); 8 Vitest PASS |
| SDT-AVT-001 | SDT | Build the chosen likeness pipeline | claude | 00:05 | merged: Merged task/SDT-AVT-001: Pipeline B+E sudeep.vrm (22 bones, 18 expressions, 2 mats, 627 KB) + protagonist runtime; 2 pytest + 3 Vitest PASS |
| SDT-BLD-003 | SDT | Robot Factory parts kit (13 §3.2, ADR-013) | gemini | 00:05 | merged: Merged lane/gemini/SDT-BLD-003: 15-part + combined Robot Factory glb kit (1 shared PBR atlas, 481 KB); 3/3 pytest, privacy-scan PASS |
| SDT-BLD-001 | SDT | 5 robot rigs with state animations | gemini | 00:05 | merged: Merged lane/gemini/SDT-BLD-001: 5 stylized non-human hero robot glb rigs (4950 tris, 604 KB, 1 mat each); 3/3 pytest, privacy-scan PASS |
| SDT-JRV-004 | SDT | 24/7 Goal-GPS daemon | claude | 00:05 | merged: Merged task/SDT-JRV-004: 24/7 Goal-GPS daemon + 7-day simulated-clock drift test; 5/5 pytest, privacy-scan PASS |
| SDT-SIM-003 | SDT | Council mode across router tiers (F-60) + seeded runs (F-61) + machine.events.json export (F-62, ADR-012) | claude | 00:05 | merged: Merged task/SDT-SIM-003: multi-tier Council mode, seeded runs, sdt.machine-events/1 exporter; 13/13 pytest, privacy-scan PASS |
| SDT-GEN-004 | SDT | Brag Studio runner: public non-fork repos, headless brag-slim, gates 1-4 (14 §5) | sonnet | 01 Dec 23:13 | merged: Merged lane/gemini/SDT-GEN-004: Brag Studio 4-gate pipeline + real ffmpeg 20s MP4/WebP; 12/12 pytest, privacy-scan PASS |
| SDT-UI-002 | SDT | 2D /portfolio route from the same bundles | sonnet | 01 Dec 23:13 | merged: Merged lane/sonnet/SDT-UI-002: 2D /portfolio parity route wired in App.tsx; 9 Vitest + 0 WCAG AA issues |
| SDT-UI-001 | SDT | Twin chat + Simulation panel + one-tap Capture (3D HUD and 2D) | sonnet | 01 Dec 23:13 | merged: Merged lane/sonnet/SDT-UI-001: Twin Chat, 3-branch Sim & Quick-Capture HUD wired in Hud.tsx; 13 Vitest PASS |
| SDT-REPO-002 | SDT | Code graph + How this repo works wall map for every public original (F-14, F-42) | gemini | 01 Dec 23:13 | merged: Merged lane/gemini/SDT-REPO-002: 97 sdt.repo-graph/1 JSON graphs + determinism; 7/7 node tests, privacy-scan PASS |
| SDT-GEN-003 | SDT | Sound pack made with earshot (F-33) | gemini | 01 Dec 23:13 | merged: Merged lane/gemini/SDT-GEN-003: 11 procedural Ogg audio tracks (283 KB <= 1.5 MB); 6/6 pytest, privacy-scan PASS |
| SDT-BLD-002 | SDT | Modular zone kits with baked atlases | gemini | 01 Dec 23:13 | merged: Merged lane/gemini/SDT-BLD-002-w2: 6 modular glb zone kits (4284 tris, 322 KB); 11/11 pytest, privacy-scan PASS |
| SDT-IMG-001 | SDT | Avatar turnaround + concept boards for the 12-robot roster (13 §3.1) | gemini | 01 Dec 23:13 | merged: Merged lane/gemini/SDT-IMG-001-w2: Q1 protagonist art bible + 13-robot SVG sheets; 7/7 pytest, privacy-scan PASS |
| SDT-RES-009 | SDT | Self-improvement stack spike (13 §5) | gemini | 01 Dec 23:13 | merged: Merged lane/gemini/SDT-RES-009-w2: Harness2 v1 eval & rollback design spec; 32/32 eval pytest, privacy-scan PASS |
| SDT-SIM-002 | SDT | 3-agent scenario simulator, 5 modes, prediction receipts, weekly Brier calibration (ADR-008) | claude | 01 Dec 23:13 | merged: Merged task/SDT-SIM-002-w2: 5-mode 3-branch simulation engine + Brier calibration; 17/17 pytest, privacy-scan PASS |
| SDT-OPS-007 | SDT | Always-on builder runner (13 §4.1) | claude | 01 Dec 23:13 | merged: Merged task/SDT-OPS-007-w2: workforce runner, leases, backoff, lessons; 15/15 pytest, privacy-scan PASS |
| SDT-PRV-001 | SDT | WebAuthn passkeys + AES-256-GCM vault service | claude | 01 Dec 19:19 | merged: WebAuthn ES256 replay-protected + AES-256-GCM Privacy Vault; 16/16 pytest PASS |
| SDT-JRV-011 | SDT | Video Memory service: watch pipeline, local-first transcription, vault notes, timestamped recall (14 §4) | claude | 01 Dec 19:19 | merged: Video Memory Service (captions-first, ffmpeg frames, 10/10 ?t= recall, R25 cloud gate); 12/12 pytest PASS |
| SDT-JRV-006 | SDT | Converters | claude | 01 Dec 19:19 | merged: 10-format local converters + review tray + Wiki compiler; 10/10 pytest PASS |
| SDT-JRV-003 | SDT | Dual persona (Twin + Co-Pilot) calibrated from owner samples (Q4) | claude | 01 Dec 19:19 | merged: Dual Persona Engine (twin + copilot, 20/20 distinction, 5.0/5.0 accuracy); 32/32 pytest PASS |
| SDT-SIM-001 | SDT | Decision & Mistake Ledger service + Pre-Mortem Mistake Shield (finds analogous past mistakes, enforces rule_fo | claude | 01 Dec 19:19 | merged: Decision ledger SQLite + Pre-Mortem Mistake Shield (10/10 rank-1); 12/12 pytest PASS |
| SDT-HUB-003 | SDT | Builder agent definitions + Jarvis loadout dispatch with skills use (15 §7) | claude | 01 Dec 19:19 | merged: sonnet-worker & haiku-worker defs + Jarvis loadouts with R26/R22 guards; 32/32 pytest & hub audit PASS |
| SDT-GEN-001 | SDT | Golden sets | gemini | 01 Dec 19:19 | merged: 5 golden eval sets (105 items, 84/21 holdout split, SHA-256 manifest) + runner; 32/32 pytest PASS |
| SDT-OPS-004 | SDT | Encrypted vault backups to an owner-chosen private remote, restore drill, crypto-erase procedure (R12a) | claude | 01 Dec 19:19 | merged: AES-256-GCM backup/restore + R12a crypto-erase under scripts/vault-backup; 13/13 pytest PASS |
| SDT-RES-008 | SDT | Voice and face spike (F-23–F-25) | gemini | 01 Dec 19:19 | merged: Measured GTX 1650 Whisper CUDA + Ollama 2459 MiB concurrent, 3.0us VRM visemes, Q14 boundaries |
| SDT-REPO-001 | SDT | All public repos (219 on 2026-11-28) + optional private shells via owner PAT in .env (never shipped) | gemini | 01 Dec 19:19 | merged: 232 public repos synced deterministically (97 orig, 135 forks, 14 anon peer moons); 9/9 tests & privacy-scan PASS |
| SDT-QA-005 | SDT | Read-only secret scan (gitleaks) of all 97 public original repos, cloned into a scratch folder outside this re | sonnet | 01 Dec 19:19 | merged: 97 original repos audited across 702 commits & 37163 blobs; 0 secret values logged; privacy-scan PASS |
| SDT-RES-003 | SDT | Verify claude -p --output-format stream-json, agy -p --output-format stream-json --json-schema, google-antigra | gemini | 01 Dec 09:11 | merged: Ollama qwen2.5:1.5b + nomic-embed-text verified live; Claude 2.1.332 live 429/rate_limit_event captured; agy/SDK absence documented; 37 pytest + privacy-scan pass |
