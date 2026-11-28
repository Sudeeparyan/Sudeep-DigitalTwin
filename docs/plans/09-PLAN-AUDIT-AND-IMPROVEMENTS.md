# 09 — Final Plan Audit & Improvements (2026-11-28)

> **Question asked:** *"Is the plan done perfectly, or does it need improvements?"*
> **Verdict:** The plan covered **almost all** stated requirements, but it was **not perfect**. The audit found **6 critical, 10 major, and 8 minor issues**. All of them are fixed in this pass (Markdown only; `IMPLEMENTATION: OFF` is unchanged). Items that can only be settled by you are new owner questions `Q7`–`Q10` in [../../BOARD.md](../../BOARD.md).

---

## 1. What Was Verified (Facts Checked Live on 2026-11-28)

| Check | Result |
|---|---|
| `Sudeeparyan` public repos | **219** (97 original + 122 forks). "~230" is reached only with private repos or new ones; the plan now says "all public repos (219 today) + optional private shells". |
| `Sudeeparyan/OpenJarvis` | **Fork** of `open-jarvis/OpenJarvis`, Apache-2.0, ~84 MB, Python `>=3.11,<3.14`, **32** module packages under `src/openjarvis/` (the plan said 28). |
| `Sudeeparyan/billion-context` | **Fork** of `ranxianglei/billion-context`, ~76 MB, **Node ≥ 20 npm package** (`package.json` licence MIT; GitHub reports NOASSERTION). It ships `bili` / `bili-proxy` binaries and exports `./client`, `./server`, `./dsh`. It is **not a Python library**, but the plan assumed one. |
| `Sudeeparyan/SecondBrain`, `sudeeparyan.github.io` | Your own repos, **no LICENSE file** (fine for you; matters only if others reuse them). |
| Antigravity CLI headless mode | **Confirmed** in the official CLI reference: `agy -p` / `--print`, `--output-format text|json|stream-json`, `--json-schema`, `--print-timeout`. An official **Antigravity Python SDK** (`pip install google-antigravity`, `Agent` + `LocalAgentConfig`, read-only by default) also exists and is a cleaner integration than spawning a subprocess. |
| Local machine | `claude` and `agy` are **not on PATH** in this shell (the Antigravity app is installed). Python 3.12.10, Node 24.21, uv 0.13.8 are present; **Ollama is not installed**. |
| `ai_world` board | `board.py` routes work by area (`AREA_FOR`) and supports adding apps (`DEFAULT_APPS`), so `Sudeep-DigitalTwin` could join the shared board as App 4. |

---

## 2. Requirement Coverage Scorecard

| # | Your requirement | Where it is planned | Status after audit |
|---:|---|---|---|
| 1 | Plan only, all plans saved as `.md`, no code | Whole repo; `TASKS.md` line 7 `IMPLEMENTATION: OFF` | ✅ Covered |
| 2 | Download & keep `SecondBrain`, `OpenJarvis`, `billion-context`, portfolio inside the app | `SDT-OPS-002` (vendoring), [ADR-002](10-ARCHITECTURE-DECISIONS.md) | ✅ Fixed: `--squash` subtree, fork upstreams recorded |
| 3 | OpenJarvis as the backend | [04](04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), `SDT-RES-001`, `SDT-JRV-001` | ✅ Fixed: "extend, don't wrap" |
| 4 | billion-context for long-running sessions | [04 §3](04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), `SDT-RES-002` | ✅ Fixed: Node sidecar/plugin, not Python import |
| 5 | Portfolio + all GitHub repos floating as a world | [01](01-3D-WORLD-ZONES-AND-230-REPOS.md), `SDT-REPO-001`, `SDT-WLD-004` | ✅ Fixed: **every** repo walkable (Lite Lab), 12 curated flagship labs |
| 6 | Game like `AI_World`, but your school → university → experience journey | [01 Zone 2](01-3D-WORLD-ZONES-AND-230-REPOS.md), `SDT-WLD-003` | ✅ Covered (real data from your portfolio) |
| 7 | Generate your character from your photos | [02](02-AVATAR-AND-AI-ROBOT-CREW.md), `SDT-RES-005`, `SDT-IMG-001`, `SDT-AVT-001` | ✅ Fixed: 3 likeness pipelines compared, owner picks |
| 8 | Human you + AI agents as robots in different styles | [02 §2](02-AVATAR-AND-AI-ROBOT-CREW.md), `AGENTS.md` R15, `SDT-BLD-001`, `SDT-AVT-002` | ✅ Covered |
| 9 | Mobile: cursor + buttons like PUBG/Free Fire, or Temple Run | [03](03-MOBILE-CONTROLS-AND-HUD.md), `SDT-MOB-001/002` | ✅ Fixed: added a real-phone test gate (`SDT-OWN-002`) |
| 10 | Privacy world only you can see | [05](05-PRIVACY-WORLD-AND-VAULT-SECURITY.md), `SDT-PRV-001/002` | ✅ Fixed: privacy scan from Sprint 1, backups, crypto-erase |
| 11 | Top 3D skills (Blender, Three.js) | Blender MCP + `blender-skills` + R3F, `SDT-BLD-*` | ✅ Covered |
| 12 | Follow the `ai_world` multi-project strategy | `AGENTS.md`, `CLAUDE.md`, board | ⚠️ Decision needed: **Q7**, standalone board vs App 4 in the shared board |
| 13 | Use both Antigravity CLI and Claude CLI tokens, keep API as fallback | [04 §2](04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), `SDT-RES-003`, `SDT-JRV-001` | ✅ Fixed: verified flags + SDK path, owner-only |
| 14 | Reusable list from the 11 reference repos | [06](06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md) | ✅ Covered (facts corrected) |
| 15 | Agile, task IDs, parallel AI work | [TASKS.md](../../TASKS.md) | ✅ Fixed: IDs re-aligned to routing, DoR/DoD, walking skeleton |
| 16 | Jarvis 24/7: ingestion, knowledge graph, background loop | [04](04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), `SDT-JRV-002/004` | ⚠️ Fixed in plan; **needs Q8**: 24/7 requires an always-on host |
| 17 | Context Ingestion Phase 1 prompts | [07](07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md) | ✅ Covered (Batches 1–4) |
| 18 | **Core agenda:** store knowledge, simulate yourself, avoid mistakes, guide to goals | [08](08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md), `SDT-JRV-002`, `SDT-SIM-*` | ✅ Fixed: moved from Sprint 5 to **Sprints 1–2** |

---

## 3. Critical Issues (Fixed)

| ID | Issue | Why it matters | Fix applied |
|---|---|---|---|
| **C1** | **Priority inversion.** The core agenda (knowledge vault, decision/mistake ledger, self-simulation) was scheduled in Sprint 5, after all the 3D work. | The value you asked for most would arrive last; the 3D world is the shell, not the brain. | Value-first reorder: **Sprint 1** Knowledge Vault + capture, **Sprint 2** Decision Ledger + Mistake Shield + Simulation MVP (text/HUD). The 3D Chrono-Mirror comes in Sprint 4. |
| **C2** | **No walking skeleton.** The first end-to-end playable slice arrived only in Sprints 3–4. | Agile needs a thin working slice early to find integration problems. | `SDT-WLD-001` is now a **walking skeleton** in Sprint 1: CC0 placeholder avatar, Nexus blockout, basic touch joystick, all repos as instanced islands from real data. |
| **C3** | **Hosting topology undefined.** "24/7 Jarvis" needs an always-on machine; your local CLIs only run on your machine; GitHub Pages cannot host a backend. | Without this, the 24/7 loop and phone access cannot work as described. | [ADR-003](10-ARCHITECTURE-DECISIONS.md): static world on GitHub Pages; `jarvis-core` on an always-on PC or home server reached privately (e.g. Tailscale); optional small cloud VM for the public Twin (API tier only). **Owner decision Q8.** |
| **C4** | **Task IDs contradicted area routing.** E.g. `SDT-AVT-001`, `SDT-WLD-005/006`, `SDT-JRV-005` were given to `gemini`, and `SDT-SIM-001/003`, `SDT-REPO-003` to `sonnet`, but `board.py` assigns AIs by area. | The board would hand tasks to the wrong AI. | All tasks re-IDed so area = agent (old → new map in §6). |
| **C5** | **No contracts-first task.** Three parallel tasks would each invent `packages/world-data` schemas. | Schema drift and merge conflicts between parallel AIs. | New `SDT-DATA-001`: a JSON Schema single source of truth, generating Zod (TypeScript) and Pydantic (Python), done before the extractors start. |
| **C6** | **No backup for a lifelong vault**, and "never delete" conflicted with deleting secrets and with GDPR (you live in Ireland; `people/` notes are about other people). | Losing the vault or being unable to erase data are both serious failures. | `SDT-OPS-004`: encrypted backup + restore drill. `AGENTS.md` **R12a**: crypto-erase exception for private vault data. |

---

## 4. Major Issues (Fixed)

| ID | Issue | Fix |
|---|---|---|
| **M1** | billion-context treated as a Python library (`billion_context_adapter.py`). | It is a Node ≥ 20 package: used as a **plugin for the CLI dev agents** and as a **`bili-proxy` sidecar** for Jarvis sessions. Spike `SDT-RES-002` confirms the exact commands. |
| **M2** | CLI bridges assumed, not verified; terms of use not addressed. | Verified `agy -p --output-format stream-json --json-schema`; the **Antigravity Python SDK** is the preferred path. `claude -p` and the Claude Agent SDK will be verified in `SDT-RES-003` (CLIs not on PATH yet). Subscription tiers stay **owner-only, personal use**, never exposed to public visitors (ADR-006). |
| **M3** | OpenJarvis wrapped inside a separate FastAPI app; fork upstream ignored. | "Extend, don't wrap": reuse its own `server`, `scheduler`, `memory`, `speech`, `mcp`, `evals`, `traces`. Upstream `open-jarvis/OpenJarvis` is recorded for periodic sync. Spike `SDT-RES-001` maps all 32 modules. |
| **M4** | Vendoring ~185 MB of repos with full history would bloat the repo. | `git subtree add --squash` (one commit per import), upstream remotes in `vendor/MANIFEST.json`, `vendor/` excluded from the world build. |
| **M5** | Only 12 flagship repos were walkable; you asked for each repo. | **Lite Lab** auto-generated for every repo (from its file tree, lazy-loaded) + 12 curated flagship labs ([01 §2](01-3D-WORLD-ZONES-AND-230-REPOS.md)). |
| **M6** | One avatar pipeline assumed; likeness from photos is unreliable. "GTA fidelity" vs `< 15k` triangles not reconciled. | `SDT-RES-005` compares 3 pipelines; owner picks. Quality tiers: desktop/ultra LOD0 up to 30k tris, mobile ≤ 15k. Owner consent for a public likeness (Q9). |
| **M7** | Performance gate was headless draw calls only; WebAuthn inside the Capacitor web view is not guaranteed. | `SDT-OWN-002` real-phone gate (FPS, heat after 10 min). Passkeys in the native app verified in `SDT-MOB-003` (associated domains / native passkey plugin). |
| **M8** | No CI, no ADRs, no monorepo tooling decision. | `SDT-OPS-003` (npm workspaces + uv workspace + GitHub Actions). [10-ARCHITECTURE-DECISIONS.md](10-ARCHITECTURE-DECISIONS.md) added. |
| **M9** | Simulation over-claimed ("Monte-Carlo", "probability"). | Reframed as structured scenario and pre-mortem analysis; accuracy measured with **Brier scores** on prediction receipts; you always decide; no substitute for medical, legal or financial advice ([08 §7](08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md)). |
| **M10** | Multi-project strategy unclear: the same `gemini`/`sonnet` agents would have to watch two boards. | ADR-007 + **Q7**: (a) standalone board, or (b) register `SDT` as App 4 on the shared `ai_world` board. |

---

## 5. Minor Issues (Fixed)

| ID | Issue | Fix |
|---|---|---|
| m1 | `README.md` claimed rules `R0`–`R45`; only `R0`–`R19` existed. | Now `R0`–`R22` (new R12a, R20–R22). |
| m2 | `TASKS.md` / `AGENTS.md` pointed to `docs/plans/00..07` / `00..06`. | Now `00..10`. |
| m3 | The 2D `/portfolio` task did not depend on the `apps/world` scaffold. | Dependency added (`SDT-UI-002` needs `SDT-WLD-001`). |
| m4 | OpenJarvis module count wrong (28 → 32); billion-context licence ambiguity not recorded. | Corrected in [06](06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md). |
| m5 | Private repo metadata needs a GitHub token; not mentioned. | Owner PAT in `.env` only, never shipped (`SDT-REPO-001`). |
| m6 | App store accounts and the public API budget are owner costs; not listed. | **Q10**. |
| m7 | Ollama not installed; Tier 1 assumed available. | Setup listed in `SDT-RES-001` / `SDT-JRV-001`. |
| m8 | Public Twin chat abuse (spam, prompt injection, cost). | Rate limits, cached answers, public-only index (ADR-006, ADR-009). |

---

## 6. Task ID Changes (Old → New)

| Old ID | New ID | Why |
|---|---|---|
| `SDT-REPO-001` (vendor 4 repos) | `SDT-OPS-002` | Infra task → `claude` (OPS) |
| `SDT-OPS-002` (skills pack) | `SDT-RES-004` | Curation/research → `gemini` |
| `SDT-REPO-002` (sync GitHub repos) | `SDT-REPO-001` | Renumbered |
| `SDT-REPO-003` (portfolio extractor) | `SDT-DATA-002` | Extractor → `sonnet` (DATA) |
| `SDT-SIM-001` (ledger schemas) | merged into `SDT-DATA-001` + `SDT-SIM-001` (ledger service) | Contracts first |
| `SDT-SIM-003` (simulation HUD) | `SDT-UI-001` | UI → `sonnet` |
| `SDT-AVT-001` (turnarounds) | `SDT-IMG-001` | Images → `gemini` |
| `SDT-AVT-002` (Sudeep VRM) | `SDT-AVT-001` | Renumbered |
| `SDT-AVT-003` (robot models) | `SDT-BLD-001` | Blender → `gemini` |
| `SDT-WLD-006` (zone kits) | `SDT-BLD-002` | Blender → `gemini` |
| `SDT-WLD-005` (Skill Forge, was `gemini`) | `SDT-WLD-005` (`claude`) | WLD → `claude` |
| `SDT-WLD-007` (Chrono-Mirror) | `SDT-WLD-006` | Renumbered |
| `SDT-UI-001` (2D portfolio) | `SDT-UI-002` | Renumbered |
| `SDT-UI-002` (minimap/map) | `SDT-UI-004` | Renumbered |
| `SDT-JRV-002` (memory + persona) | split: `SDT-JRV-002` (vault) + `SDT-JRV-003` (persona) | Smaller tasks |
| `SDT-JRV-003` (voice HUD) | `SDT-JRV-005` | Renumbered |
| `SDT-JRV-005` (evals, was `gemini`) | `SDT-GEN-001` | Datasets → `gemini` (GEN) |
| `SDT-GEN-001` (YouTube package) | `SDT-GEN-002` | Renumbered |
| `SDT-PRV-003` (privacy scanner) | `SDT-QA-001` (v0, Sprint 1) + `SDT-QA-003` (full) | Privacy from day one |
| `SDT-QA-002` (full regression) | `SDT-QA-004` | Renumbered |
| — | **New:** `SDT-OPS-003..006`, `SDT-RES-001/002/003/005`, `SDT-DATA-001`, `SDT-AVT-002`, `SDT-QA-002`, `SDT-OWN-002` | Gaps closed |

---

## 7. Remaining Risks (Honest List)

1. **Photo likeness** may still need manual sculpting even with the best pipeline; budget time for owner review rounds.
2. **`claude` is the bottleneck**: about 60% of the points are `claude` areas (3D, backend, security). Mitigation: keep `gemini`/`sonnet` queues full, and let the owner allow `--for` overrides when `claude` is quota-paused.
3. **Subscription terms** for using CLIs inside a personal app can change; the router keeps the API tier as a fallback.
4. **iOS WebGL + VRM performance** is only known after `SDT-OWN-002` on a real phone.
5. **Self-simulation quality** depends on how many honest decision/mistake entries you log (Batch 4 in [07](07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md)).

---

## 8. Audit Round 2 (2026-11-28): What the Repo Inventory Showed Was Missing

> **Owner feedback:** *"I think you missed a lot. I need to understand all the GitHub repos that I kept, the ones I have taken as top repositories, and pick all the top features."*
> **Verdict:** correct. Round 1 named about 20 of your repos and treated the 122 forks as one "research radar" ring. Nobody had read them. Round 2 read all 230 (method in [11 §1](11-GITHUB-REPO-INVENTORY.md)).

### 8.1 Gaps found and fixed

| ID | Gap | Why it mattered | Fix |
|---|---|---|---|
| **G1** | Only ~20 of 219 public repos were described; 32 originals have no README and were never opened | The world's biggest zone was built on names, not content | [11](11-GITHUB-REPO-INVENTORY.md): every public repo classified with what it is, its top feature and its place |
| **G2** | Your own repos already solve many Twin features (memory, ingestion, visible agents, self-healing, intention-sharing simulation, 3D replays, photo-to-3D, career agent) | The plan would have rebuilt things you have | [12 §2](12-TOP-FEATURES-HARVEST.md) F-01–F-16, VISION principle 5 "Reuse before you build" |
| **G3** | 110 of 122 forks unused, including the strongest matches (3D agent office, code graphs, voice clone, lip-sync, sound, council, self-improvement, ingestion, daily agents) | Missed features you had already picked out | [12 §3](12-TOP-FEATURES-HARVEST.md) F-20–F-92 |
| **G4** | "Agents work for me every time and improve themselves" had no design of its own | Background routines existed, but no always-on runner, no improvement loop, no guardrails | [13](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), ADR-011, `AGENTS.md` R23 |
| **G5** | "Multiple agents in different styles" had 5 fixed robots | New agents would have no body | Robot Factory (ADR-013), 12-robot roster |
| **G6** | Flagship list mixed tools you forked and folders with no runnable system | Labs with nothing to show | New 12 machine rooms ([11 §6](11-GITHUB-REPO-INVENTORY.md)), `Q3` default updated |
| **G7** | `blender-skills` pointed at `arjun988`, but your fork is `kevinbadi` | Wrong source for the avatar pipeline | [11 §5 H8](11-GITHUB-REPO-INVENTORY.md); likeness options D and E added |
| **G8** | No licence check on forks | Copying AGPL / PolyForm / unlicensed code would be a legal problem | Licence verdict per fork, ADR-014, `AGENTS.md` R24 |
| **G9** | Security: a committed `.env` in your public `ChatBot` repo; no secret scan of your public repos | A leaked key costs money or data | `Q11`, `SDT-OWN-003`, `SDT-QA-005` |
| **G10** | Privacy: other people's names in ~10 peer-project repos; private repo names | Showing them publicly needs your decision | `Q12`, `Q13`; private names kept out of this public repo |
| **G11** | This repo is **public** and had no `.gitignore` | Photos placed in `private_inputs/` could have been pushed | Minimal `.gitignore` committed now (`SDT-OPS-001` extends it) |
| **G12** | The `AI_World` *machine* contract (simulate → events → replay) was not reused | Labs and simulations would each invent their own format | ADR-012 |

### 8.2 Updated coverage scorecard rows

| # | Requirement | Where it is planned now | Status |
|---:|---|---|---|
| 5 | Portfolio + all GitHub repos floating as a world | [11](11-GITHUB-REPO-INVENTORY.md), [01](01-3D-WORLD-ZONES-AND-230-REPOS.md), `SDT-REPO-001/002`, `SDT-DATA-003`, `SDT-WLD-004/008` | ✅ Every repo read, placed and walkable |
| 8 | Human you + AI agents as robots in different styles | [13 §3](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), ADR-013 | ✅ 12 robots + Robot Factory |
| 14 | Reusable list from the reference repos | [06 §5](06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md), [11 §4](11-GITHUB-REPO-INVENTORY.md) | ✅ 11 reuse kits from all 230 repos |
| 19 | Understand all my repos and pick the top features | [11](11-GITHUB-REPO-INVENTORY.md), [12](12-TOP-FEATURES-HARVEST.md) | ✅ New |
| 20 | All agents always working and improving themselves | [13](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), `SDT-OPS-007`, `SDT-JRV-007/008`, `SDT-QA-006` | ✅ New; 24/7 still depends on `Q8` |
| 21 | Commit everything and push to GitHub | `main` of `Sudeeparyan/Sudeep-DigitalTwin` | ✅ Pushed 2026-11-28 |

### 8.3 Remaining risks added by round 2

1. **More scope.** Round 2 adds 21 tasks (61 points, 32 of them `claude`'s, which deepens the bottleneck in risk 2 above). The value-first order still holds: nothing new lands before Sprint 1's walking skeleton, and most of it is in Sprints 3–6.
2. **Voice cloning and photo services** carry consent and privacy duties; both default to owner-only (`Q14`, option D needs consent).
3. **Self-improvement can overfit its own evals**; hold-out sets and the real-outcome Brier score are the check ([13 §5.2](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)).
