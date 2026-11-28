# BOARD.md — Sudeep’s Digital World (`Sudeep-DigitalTwin`)

> **Mode:** `IMPLEMENTATION: ON (Sprint 0 started 2026-11-28) · RUNNER: OFF`
> Once `IMPLEMENTATION: ON` is set by the owner in [TASKS.md](TASKS.md), Task `SDT-OPS-001` initializes the board so this file is rewritten by `board.py` (only **Section 1: Inbox** is edited by hand).

---

## 1. Owner Inbox (write free notes or commands here)

- [x] Master planning: 16 repos, 6 zones, avatar + robot crew, mobile controls, dual-CLI router, Privacy World → `docs/plans/00..07` (2026-11-28)
- [x] Core agenda: knowledge vault + self-simulation + mistake shield + goal GPS → `docs/plans/08` (2026-11-28)
- [x] Final audit: 6 critical / 10 major / 8 minor issues fixed; IDs re-aligned; value-first sprints → `docs/plans/09`, `docs/plans/10` (2026-11-28)
- [x] All 230 GitHub repos read and classified (97 originals, 122 forks, 11 private counted only) → `docs/plans/11` (2026-11-28)
- [x] Top features picked from your repos and forks (F-01–F-92) → `docs/plans/12`; always-on, self-improving robot workforce → `docs/plans/13`; 21 new tasks in `TASKS.md` (2026-11-28)
- [x] Owner asked to download the useful code: 61 repos shallow-cloned into git-ignored `example_code/` (no installs, nothing run) → index `docs/EXAMPLE_CODE.md` (2026-11-28)
- [ ] **Security first:** your public `ChatBot` repo has a committed `.env` file. If it ever held a real key, rotate that key (Q11, `SDT-OWN-003`)
- [x] Owner: "start the development implementation and build the application"; Opus leads, models picked by task tier (`TASKS.md` §1 Model Tiers) → `IMPLEMENTATION: ON` (2026-11-28)
- [ ] Answer Q1–Q14 below when you can; until then each question's default applies (Q7 answered by the lead: standalone board, see `_board/README.md`)

---

## 2. Waiting on Owner (`Q1`–`Q14`)

| ID | Question / input needed | Unlocks | Default if unanswered |
|---|---|---|---|
| **`Q1`** | 3–5 reference photos into `private_inputs/photos/`; style: **stylized GTA-realism** or **semi-realistic cel-PBR**; likeness pipeline after `SDT-RES-005` | `SDT-IMG-001`, `SDT-AVT-001` | Stylized GTA-realism |
| **`Q2`** | Vendoring: `git subtree --squash` into `vendor/` (ADR-002) | `SDT-OPS-002` | `git subtree --squash` |
| **`Q3`** | Confirm the 12 curated flagship machine rooms (every other repo gets an auto Lite Lab) | `SDT-RES-006`, `SDT-WLD-008`, `SDT-WLD-004` | New list in [11 §6](docs/plans/11-GITHUB-REPO-INVENTORY.md): SecondBrain, DSW-Local-RAG, Sudeep_final_submission, TRACE, ICARE, thesis-project, GRASP, UniFund-Cityupstart, accessibility-auditor, template-resume-automation, DSA, AI_Academy |
| **`Q4`** | Persona samples (writing, voice, decision rules) | `SDT-JRV-003` | Profile summary only |
| **`Q5`** | 6 m / 1 y / 3 y goals + secret-door rules | `SDT-WLD-005`, `SDT-PRV-002` | Placeholder goals |
| **`Q6`** | 5–10 past mistakes / lessons + top 3 decisions to simulate | `SDT-SIM-001`, `SDT-SIM-002` | Empty ledger (lower accuracy) |
| **`Q7`** | Board: **(a)** standalone `_board` in this repo, or **(b)** add `SDT` as App 4 on the shared `ai_world` board (ADR-007) | `SDT-OPS-001` | (b) shared board |
| **`Q8`** | Hosting (ADR-003): **A** always-on home PC + Tailscale (recommended), **B** cloud VM, **C** laptop only (not 24/7) | `SDT-JRV-001`, `SDT-JRV-004`, `SDT-OPS-005` | A |
| **`Q9`** | Publishing: may your 3D likeness be public? Should the world replace `sudeeparyan.github.io` or live at a new URL? | `SDT-IMG-001`, `SDT-OPS-005`, `SDT-OPS-006` | New URL; likeness public only after sign-off |
| **`Q10`** | Costs: daily cap for the cloud API tier; Apple ($99/yr) and Google Play ($25 one-off) developer accounts — yes/no | `SDT-JRV-001`, `SDT-MOB-003` | Cap = 0 (API off) until you set it; Android debug build only |
| **`Q11`** | Did `ChatBot/.env` (public repo) ever hold a real API key? Rotate it; then purge the file from history or archive the repo | `SDT-OWN-003`, `SDT-QA-005` | Treat it as leaked: rotate, then archive the repo |
| **`Q12`** | Which of your 11 private repos may appear as locked shells (title + tech badge only, no code)? | `SDT-REPO-001`, `SDT-DATA-003` | None shown |
| **`Q13`** | About 10 repos are peer MSc projects or carry other people's names: show as anonymous "MSc support" moons, show with names, or hide? | `SDT-DATA-003` | Anonymous moons, no names |
| **`Q14`** | May the Twin speak with a clone of your voice? Owner mode only, or also for public visitors? | `SDT-RES-008`, `SDT-JRV-005` | Owner mode only; public visitors hear a preset voice |

---

## 3. Agent Desks & Live State

| Agent | CLI / Runtime | Desk Path | Current Task | State |
|---|---|---|---|---|
| **`claude`** | Claude Code CLI (Opus) | Main folder (`Sudeep-DigitalTwin`) | — | `idle (waiting for IMPLEMENTATION: ON)` |
| **`gemini`** | Antigravity CLI / IDE | `_desks\gemini\Sudeep-DigitalTwin` | — | `idle (waiting for IMPLEMENTATION: ON)` |
| **`sonnet`** | Claude Code Subagent (Sonnet) | `_desks\sonnet\Sudeep-DigitalTwin` | — | `idle (waiting for IMPLEMENTATION: ON)` |

---

## 4. Milestones (`SDT-M0` → `SDT-M7`)

| Milestone | Title | Gate | Status |
|---|---|---|---|
| **`SDT-M0`** | Foundation & spikes | Board check, CI green, 4 repos vendored, `RES-001..005` answered | PLANNED |
| **`SDT-M1`** | Walking skeleton + Knowledge Vault | Phone opens world, all repos float, capture → search < 60 s, privacy scan in CI | PLANNED |
| **`SDT-M2`** | Self-Simulation MVP + Digital Twin | Mistake shield ≥ 9/10 planted cases, 3-branch simulation with receipts, Twin chat | PLANNED |
| **`SDT-M3`** | Protagonist & robot crew | Owner likeness sign-off; 5 robots animated from live state | PLANNED |
| **`SDT-M4`** | World zones | All zones < 100 draw calls; every repo enterable; Chrono-Mirror; preview deploy | PLANNED |
| **`SDT-M5`** | Mobile controls | PUBG + Temple Run E2E green; real-phone playtest passed | PLANNED |
| **`SDT-M6`** | 24/7 Goal GPS, voice, Privacy World | Drift caught in 7-day replay; WebAuthn vault passes security tests | PLANNED |
| **`SDT-M7`** | Native app & launch | Android build boots; full regression green; owner sign-off | PLANNED |

---

## 5. Ready Queue (unlocks when `IMPLEMENTATION: ON`)

| Order | Task ID | Agent | Summary | Disjoint `touches` |
|---:|---|---|---|---|
| 1 | `SDT-OPS-001` | `claude` | Board, git guards, desks | `_board/`, `.gitignore`, `.githooks/` |
| 2 | `SDT-RES-005` | `gemini` | Avatar likeness pipeline comparison | `docs/research/RES-005-avatar-likeness.md` |
| 3 | `SDT-OPS-002` | `claude` | Vendor 4 must-have repos | `vendor/` |
| 4 | `SDT-OPS-003` | `claude` | Workspaces + CI | root manifests, `.github/workflows/` |
| 5 | `SDT-RES-001` | `gemini` | OpenJarvis module map | `docs/research/RES-001-openjarvis-map.md` |
| 6 | `SDT-RES-002` | `gemini` | billion-context integration | `docs/research/RES-002-billion-context.md` |
| 7 | `SDT-RES-003` | `gemini` | CLI bridges + SDKs | `docs/research/RES-003-cli-bridges.md` |
| 8 | `SDT-RES-004` | `gemini` | Skill pack + router | `.agents/`, `CREDITS.md` |
| 9 | `SDT-QA-005` 🆕 | `sonnet` | Secret scan of your public repos | `docs/security/owner-repo-secret-audit.md` |
| 10 | `SDT-RES-006` 🆕 | `gemini` | Machine designs for the 12 flagship labs | `docs/research/RES-006-flagship-machines.md` |
| 11 | `SDT-RES-007` 🆕 | `gemini` | Code-graph engine spike | `docs/research/RES-007-code-graph.md` |
| — | `SDT-OWN-003` 🆕 | `owner` | Rotate the `ChatBot/.env` key; answer Q11–Q14 | your GitHub account |

> **Queue health:** `gemini` has 7 ready research tasks; `sonnet` has 1 in Sprint 0 (`SDT-QA-005`), and `SDT-DATA-001` + `SDT-DATA-003` become ready as soon as `SDT-OPS-003` merges, so keep Sprint 1 starting right after Sprint 0.
