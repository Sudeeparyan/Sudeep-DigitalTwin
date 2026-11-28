# BOARD.md — Sudeep’s Digital World (`Sudeep-DigitalTwin`)

> **Mode:** `PLANNING COMPLETE (audited 2026-11-28) · IMPLEMENTATION: OFF`
> Once `IMPLEMENTATION: ON` is set by the owner in [TASKS.md](TASKS.md), Task `SDT-OPS-001` initializes the board so this file is rewritten by `board.py` (only **Section 1: Inbox** is edited by hand).

---

## 1. Owner Inbox (write free notes or commands here)

- [x] Master planning: 16 repos, 6 zones, avatar + robot crew, mobile controls, dual-CLI router, Privacy World → `docs/plans/00..07` (2026-11-28)
- [x] Core agenda: knowledge vault + self-simulation + mistake shield + goal GPS → `docs/plans/08` (2026-11-28)
- [x] Final audit: 6 critical / 10 major / 8 minor issues fixed; IDs re-aligned; value-first sprints → `docs/plans/09`, `docs/plans/10` (2026-11-28)
- [ ] Answer Q1–Q10 below, then flip `IMPLEMENTATION: ON` in `TASKS.md` to start Sprint 0

---

## 2. Waiting on Owner (`Q1`–`Q10`)

| ID | Question / input needed | Unlocks | Default if unanswered |
|---|---|---|---|
| **`Q1`** | 3–5 reference photos into `private_inputs/photos/`; style: **stylized GTA-realism** or **semi-realistic cel-PBR**; likeness pipeline after `SDT-RES-005` | `SDT-IMG-001`, `SDT-AVT-001` | Stylized GTA-realism |
| **`Q2`** | Vendoring: `git subtree --squash` into `vendor/` (ADR-002) | `SDT-OPS-002` | `git subtree --squash` |
| **`Q3`** | Confirm the 12 curated flagship repo labs (every other repo gets an auto Lite Lab) | `SDT-WLD-004` | List in [07 Batch 2](docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md) |
| **`Q4`** | Persona samples (writing, voice, decision rules) | `SDT-JRV-003` | Profile summary only |
| **`Q5`** | 6 m / 1 y / 3 y goals + secret-door rules | `SDT-WLD-005`, `SDT-PRV-002` | Placeholder goals |
| **`Q6`** | 5–10 past mistakes / lessons + top 3 decisions to simulate | `SDT-SIM-001`, `SDT-SIM-002` | Empty ledger (lower accuracy) |
| **`Q7`** | Board: **(a)** standalone `_board` in this repo, or **(b)** add `SDT` as App 4 on the shared `ai_world` board (ADR-007) | `SDT-OPS-001` | (b) shared board |
| **`Q8`** | Hosting (ADR-003): **A** always-on home PC + Tailscale (recommended), **B** cloud VM, **C** laptop only (not 24/7) | `SDT-JRV-001`, `SDT-JRV-004`, `SDT-OPS-005` | A |
| **`Q9`** | Publishing: may your 3D likeness be public? Should the world replace `sudeeparyan.github.io` or live at a new URL? | `SDT-IMG-001`, `SDT-OPS-005`, `SDT-OPS-006` | New URL; likeness public only after sign-off |
| **`Q10`** | Costs: daily cap for the cloud API tier; Apple ($99/yr) and Google Play ($25 one-off) developer accounts — yes/no | `SDT-JRV-001`, `SDT-MOB-003` | Cap = 0 (API off) until you set it; Android debug build only |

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
