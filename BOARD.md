# BOARD: who is doing what in Sudeep's Digital World (SDT)

Updated 2026-12-11 17:35 UTC by `_board\board.py`. **Only the Inbox keeps your edits**; everything else is rewritten from `_board\state.json` (a hand edit there is undone, with a copy in `_board\rejected\`).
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

- 17:35: claude finished SDT-HUB-008: it waits for Claude's review
- 09:19: claude finished SDT-JRV-004-FIX1: it waits for Claude's review
- 09:06: claude finished SDT-HUB-006: it waits for Claude's review
- 09:06: claude finished SDT-HUB-005: it waits for Claude's review
- 01 Dec 08:59: Owner authorized full-board execution (A1-A4): Q1-Q23 defaults active, SDT-QA-005 approved, SDT-OWN-001..004 kept for owner sign-off
- 28 Nov 17:14: Research merged: RES-001 OpenJarvis map, RES-002 billion-context, RES-005 avatar (recommend pipeline B), RES-006 machines (AI_Academy too thin; VisionIreland_DUB14 suggested for Q3)
- 28 Nov 16:57: Q7 answered: Standalone board in this repo (lead, 2026-11-28): the ai_world board resolves app desks under its own root, so a project outside it would need board.py changes on a live shared board. Can move later.

## 3. Who is doing what

| AI | Runs in | State | Task | Since | Last sign of life | Next |
|---|---|---|---|---|---|---|
| **claude** | Claude Code (Opus 5.5): lead, high tier | idle | — | — | 17:35 | — |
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
| Q24 | SDT | AI_Video_Generator is marked PAUSED in its AGENTS.md (since 2026-11-22). Does your 2026-12-11 message restart it, so claude may add hub-inputs.json, install the video kit (video-studio + the adopted video skills) and make the first video there? Default: no; it stays paused and nothing is written into that repo. | SDT-OWN-005 |

## 5. Tasks (the most urgent first)

For: an AI, `any-gemini`, `any-worker`, `claude` or `owner`. States: todo (not ready yet) · ready · doing · paused · review (waits for Claude) · blocked.

| ID | App | Task | For | State | Needs | Branch · resume here |
|---|---|---|---|---|---|---|
| SDT-OWN-001 | SDT | Context Batches 1–4 (07) | owner | ready | — | — |
| SDT-OWN-003 | SDT | Repo hygiene (11 §5) | owner | ready | — | — |
| SDT-OWN-002 | SDT | Real-phone playtest (mid-range Android + iPhone) | owner | todo | SDT-QA-002 | — |
| SDT-OWN-004 | SDT | Answer video questions Q16-Q19; optional Takeout watch-history.json (14 §8) | owner | todo | — | — |
| SDT-OWN-005 | SDT | Approve the first Repo Radar batch: in your own terminal run intake.py adopt-batch _desks\hub-quarantine\batch-2026-12-11.json, read the 20 reports, type the one code (docs/plans/16 §8) | owner | ready | — | — |

## 6. Goals and milestones

| Milestone | App | Goal | Open tasks | Merged | State |
|---|---|---|---|---|---|
| SDT-M0 | SDT | Sprint 0: Board, CI, vendored repos, and de-risking spikes answered | 3 | 11 | open |
| SDT-M1 | SDT | Sprint 1: Walking skeleton + Knowledge Vault (capture anything, search it, see all repos in 3D) | 0 | 14 | done |
| SDT-M2 | SDT | Sprint 2: Self-Simulation MVP + Digital Twin (decision ledger, mistake shield, 3-branch simulation, Twin chat) | 0 | 12 | done |
| SDT-M3 | SDT | Sprint 3: Your photo-based avatar + 5 robot agents | 0 | 7 | done |
| SDT-M4 | SDT | Sprint 4: All world zones, every repo walkable, Chrono-Mirror chamber, preview deploy | 0 | 14 | done |
| SDT-M5 | SDT | Sprint 5: PUBG/Free Fire + Temple Run controls, passed on a real phone | 1 | 5 | open |
| SDT-M6 | SDT | Sprint 6: 24/7 Goal-GPS daemon, voice, Privacy World | 0 | 11 | done |
| SDT-M7 | SDT | Sprint 7: iOS/Android app, full regression, launch | 0 | 5 | done |
| SDT-M8 | SDT | Repo Radar: your stars and repos feed the best skills into every project | 1 | 4 | open |

(Claude keeps `_board\goals.md`.)

## 7. Done in the last 24 hours (older: `_board\done.md`)

| ID | App | Task | By | Finished | Result |
|---|---|---|---|---|---|
| SDT-HUB-008 | SDT | Lead checks new stars at every session start (closes the star-to-skill loop) | claude | 17:35 | merged: 40f4ea9: lead cycle step 1 runs radar.py new; 0 new stars today |
| SDT-JRV-004-FIX1 | SDT | Daemon HTTP e2e test failed by calendar date (real clock vs fixed 2026-12-07 check-in): pin the test clock | claude | 09:19 | merged: test clock pinned to 2026-12-07T10:00Z; 925 pytest PASS locally |
| SDT-HUB-007 | SDT | First star harvest: picks, quarantine batch, own repo-radar + video-studio skills, video kit into AI_Video_Generator, one real video | claude | 09:07 | merged: 1de2624: lead part done - 20 skills at needs-owner-approval, own skills video-studio/team-orchestration/repo-radar; adoption and AI_Video_Generator install wait for the owner (SDT-OWN-005, Q24) |
| SDT-HUB-006 | SDT | Intake batches (one owner code per batch) + hub install into other projects (project scope, lock file) | claude | 09:06 | merged: 1de2624: adopt-batch one owner code + hub.py install; real scratch install 6/6 in step |
| SDT-HUB-005 | SDT | Repo Radar: stars + repos -> capability scan -> gap vs hub -> ranked harvest; weekly new-star check | claude | 09:06 | merged: 1de2624: Repo Radar; 84 hub tests, audit, build --check, cli-check PASS |
