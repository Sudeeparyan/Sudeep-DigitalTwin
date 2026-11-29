# 13 — The Always-On, Self-Improving Agent Workforce

> **Owner's words (2026-11-28):** *"All the agents should be working for me every time and constantly improve itself."* and *"I should be the human, and all working AI agents robots that work for me, like multiple agents. I should see them in that world with different styles."*
> **Related:** [02](02-AVATAR-AND-AI-ROBOT-CREW.md) (robot crew), [04](04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) (Jarvis daemon), [08](08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) (calibration), [12 §3.6–3.7](12-TOP-FEATURES-HARVEST.md) (features F-70–F-86), ADR-011 and ADR-013 in [10](10-ARCHITECTURE-DECISIONS.md).
> **Status:** `IMPLEMENTATION: OFF`.

---

## 1. Two Workforces, One Board

| | **Builders** | **Operators** |
|---|---|---|
| **Job** | Build and improve *this app* | Work for *you* every day (memory, career, research, content, simulations) |
| **Who** | `claude` (Opus-01 mech), `gemini` (Gemini-Scout drone), `sonnet` (Sonnet-Unit bots) | Jarvis Prime (principal) + Librarian-L5 + specialist robots (§3) |
| **Runs on** | Claude Code CLI, Antigravity CLI, Sonnet subagents | `services/jarvis-core` (OpenJarvis daemon) with the 4-tier router |
| **Queue** | `_board` tasks (`SDT-*`) | OpenJarvis schedules + your requests |
| **Improves through** | Review findings, rework rate, `/retro`, lessons files | Traces, eval scores, Brier calibration, Harness² |
| **Seen in the world as** | Robots on the **Builder deck** of the Agent Office | Robots on the **Operator floor** and out in the zones |

Both workforces write their state to the same telemetry feed (`agent-telemetry` schema, ADR-004). That is what the 3D world animates.

---

## 2. You Are the Only Human

`AGENTS.md` R15 stays: **Sudeep is the only human in the world.** Every agent, now or added later, is a robot, drone or mech. Agents are never human clones, even when the Twin speaks in your voice (the Twin's voice comes out of Jarvis Prime's visor, not out of a second Sudeep).

---

## 3. The Robot Roster and the Robot Factory

### 3.1 Roster (v1)

| Robot | Agent | Workforce | Silhouette | Colour | Where you meet it |
|---|---|---|---|---|---|
| **Jarvis Prime** | OpenJarvis principal | Operators | Obsidian android, halo visor | Cyan | At your side, or the Nexus centre |
| **Librarian-L5** | Memory (SecondBrain) | Operators | Brass hover-sphere with orbiting shards | Warm gold | Library, Skill Forge, vault |
| **Opus-01** | `claude` | Builders | Heavy gold-and-graphite mech | Gold | Builder deck, construction pads |
| **Gemini-Scout** | `gemini` | Builders | Dual-ring levitating drone | Electric blue | Over the Archipelago |
| **Sonnet-Unit** | `sonnet` | Builders | Agile silver biped, emerald face screen | Emerald | Patrolling shrines and doors |
| **Career-Scout** *(new)* | Career agent (F-50) | Operators | Long-stride courier bot with a document satchel | Amber | Career wing |
| **Radar-Owl** *(new)* | Research Radar (F-51) | Operators | Perched sentinel with a turning dish head | Teal | Outer Research Radar ring |
| **Studio-Cam** *(new)* | Content Studio (F-52) | Operators | Tripod-legged bot with a camera head | Magenta | A small studio by the Nexus |
| **Founder Board** *(new)* | Founder skills (F-53) | Operators | Three short pillar-bots that sit as a board | White and gold | Future Horizon boardroom |
| **Repo-Gardener** *(new)* | GitHub pulse + code graphs | Operators | Six-legged maintenance crawler | Leaf green | Climbing over repo islands |
| **Sentinel** *(new)* | Privacy and security checks | Operators | Shielded door-guard | Crimson and black | Beside every vault door |
| **Reel-Scout** *(new, [14](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md))* | Video Memory (F-93–F-95) | Operators | Drone with a lens head and an antenna mast (Robot Factory recipe) | Coral | Memory Cinema, inside the Privacy World |
| **Chrono** *(new)* | Simulation council chair (F-60) | Operators | Hourglass-core hover unit | Violet | Chrono-Mirror Chamber |

Sub-agents (for example three `sonnet` workers at once) appear as **mini-drones tethered to their parent**, GPU-instanced, so they add no draw calls.

### 3.2 Robot Factory: a new agent gets a new style automatically

You will add agents for years, so drawing a new robot for each one by hand does not scale. The **Robot Factory** ([ADR-013](10-ARCHITECTURE-DECISIONS.md), tasks `SDT-BLD-003` + `SDT-AVT-003`) builds every robot from a modular kit:

| Part slot | Options in v1 |
|---|---|
| Chassis | android · mech · drone · biped · hover-sphere · crawler (6) |
| Head | visor · lens · dish · face-screen · antenna crown · camera (6) |
| Locomotion | stride · hover · wheels · six legs (4) |
| Back module | satchel · thrusters · antenna mast · tool arm (4) |
| Emissive palette | 12 colour pairs (cyan, gold, blue, emerald, amber, teal, magenta, white-gold, leaf, crimson, coral, violet; coral and violet added in `SDT-DATA-001` because Reel-Scout and Chrono use them) |

That kit gives 6 × 6 × 4 × 4 × 12 = **6,912 distinct robots**. The recipe contract is `packages/world-data/schema/agent-recipe.schema.json`.

- **Recipe:** `agents.yaml` names a recipe for each known agent. An unknown agent gets a **deterministic recipe from a hash of its ID**, so it always looks the same and never clashes with the roster above.
- **Budget:** one shared skeleton per chassis, one texture atlas, and instanced parts, so a new robot costs **≤ 1 extra draw call** and ≤ 4,000 triangles on the Mobile tier.
- **Status colour language** from [02 §2](02-AVATAR-AND-AI-ROBOT-CREW.md) applies to every robot: cyan = working, gold = reviewing, emerald = done, violet = idle, amber = paused for quota.
- **Level trims:** each time an agent's harness version improves (§5), its robot gains a visible trim (shoulder stripes, a brighter core, a small badge). You can *see* which agents are getting better.

---

## 4. "Working for Me Every Time": the Always-On Mechanics

### 4.1 Builders (dev agents), modelled on `ai_world`

1. **One queue:** every worker takes tasks with `board.py next --as <name>`. Nobody hand-picks.
2. **The resume runner** (`SDT-OPS-007`): `claude` runs `/loop 30m` in a dedicated Claude Code window, following the `ai_world` resume loop. While the usage limit is spent, firings do nothing. **The first firing after the 5-hour reset continues from the last ticked step.** Nobody has to type "continue".
3. **Checkpoint after every step:** commit + `board.py note "<ID> resume here: …"`. A cut-off loses at most one step.
4. **Quota failover (F-81):** when an agent is paused, its *area* waits. The owner can move one task with the Inbox command `- [ ] give <ID> <agent>`. A stopped `gemini` task may be taken over by another `gemini` session after 30 minutes (the `ai_world` rule).
5. **Night shift (01:00–06:00):** only low-risk task kinds run unattended: research, tests, evals, docs, asset bakes. Merges still need `claude`'s review; deploys still need you.
6. **Weekly rhythm:** Monday, plan + *Weekly Bandwidth Simulation* (simulation mode 4). Friday, review, `/retro` on the agents' own environment (F-75), and prediction-vs-reality calibration.
7. **Stop switch:** `RUNNER: OFF` in `TASKS.md`, or `- [ ] stopped all` in the Inbox, halts every builder at its next step.

### 4.2 Operators (Jarvis agents): the daily schedule

| Time (Europe/Dublin) | Agent | What it does | Output |
|---|---|---|---|
| Every 6 h | Repo-Gardener | GitHub pulse: new commits, repos and forks; refresh code graphs | Updated islands; new forks tagged `unreviewed` |
| 02:00 | Librarian-L5 | Inbox gardening, PARA filing, graph links, wiki compile (F-02) | Tidy vault, link report |
| 03:00 | Jarvis (improvement loop) | Nightly evals + harness proposals (§5) | Candidate list for the morning |
| 06:30 | Radar-Owl | Research digest of your fields (F-51) | 10-item digest with sources |
| 07:00 | Career-Scout | Scan target roles, live-check, score fit (F-50) | Shortlist. **Drafts only, never sends.** |
| 07:30 | Jarvis Prime | Morning briefing: priorities, blockers, digest, shortlist, one simulation insight | Nexus hologram + optional phone push |
| On request | Chrono | Simulation council (F-60) | Branches + prediction receipt |
| 01:00 | Reel-Scout | Skim every video queued since yesterday (captions only) and suggest which deserve a full watch ([14 §4](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)) | Watch notes in the vault inbox; list for the briefing |
| On release / milestone tag | Studio-Cam | 20-second brag video of that repo or milestone (F-96) | Item in your approval tray |
| Sunday 18:00 | Studio-Cam | Draft the week's devlog / LinkedIn post (F-52), plus a brag if something visible shipped | Drafts in your review tray |
| Friday 17:00 | Jarvis Prime | Calibration + **Improvement Report** | Report hologram + Brier trend |

"Every time" needs an always-on machine: [ADR-003](10-ARCHITECTURE-DECISIONS.md) option A (home PC or mini-server + Tailscale), owner question `Q8`. On a laptop (option C) the schedule runs only while the laptop is awake.

---

## 5. "Constantly Improve Itself": the Safe Improvement Loop

The loop changes **harnesses**: prompts, skills, retrieval settings, tool allowlists, routing rules. It does **not** change model weights in v1 (F-70, Harness²: fixed weights).

```mermaid
flowchart LR
    O["1. Observe\ntraces, board history,\nreview findings, receipts"] --> S["2. Score\neval suites, rework rate,\nBrier, cost, latency"]
    S --> P["3. Propose\nHarness² edits;\nstrategist ranks them (F-72)"]
    P --> T["4. Probe\nreplay the same tasks\nin a sandbox, fixed seeds"]
    T --> G{"5. Gate\nbetter on target,\nno suite worse,\nprivacy tests pass,\ncost ≤ +10%"}
    G -->|"pass + auto-allowed kind"| A["6. Adopt\nnew harness version"]
    G -->|"pass + needs owner"| Q["Owner approval tray"]
    G -->|fail| X["Rejected, reason logged"]
    Q --> A
    A --> R["7. Watch 24 h\nauto-rollback if metrics drop"]
    R --> O
```

### 5.1 What may change on its own, and what needs you

| Change | Automatic after passing the gate | Needs owner approval | Never |
|---|---|---|---|
| Prompt wording, examples, skill text | ✅ | | |
| Retrieval settings (chunk size, top-k, reranker on/off), cache TTLs | ✅ | | |
| Routing between local / Claude CLI / Antigravity tiers within budget | ✅ | | |
| New tool, new MCP server, new data source or connector | | ✅ | |
| Persona voice or Twin style changes | | ✅ | |
| Anything that sends, posts, applies, emails or deploys | | ✅ (every single time) | |
| Fine-tuning or LoRA training (F-74) | | ✅ after `SDT-RES-009` | |
| Privacy gate, vault code, `AGENTS.md` rules, budget caps, cloud-tier switch | | | ⛔ |
| Deleting data (except owner-ordered crypto-erase, R12a) | | | ⛔ |

### 5.2 Guarding against "improving the score, not the agent"

- **Hold-out set:** 20% of every golden set is hidden from the proposer and rotated monthly.
- **Two-metric rule:** a change must improve its target metric *and* keep every other suite within noise.
- **Real-outcome anchor:** the Friday Brier score (real outcomes vs predictions) is the final judge for the Twin. Evals alone are not enough.
- **Registry and rollback:** every adopted harness is versioned in `services/jarvis-core/app/improve/registry/`, with one-command rollback and automatic rollback after a 24-hour regression.

### 5.3 Builders improve too

- `/retro` every Friday proposes changes to the builders' environment: checks, rules, briefs (F-75).
- **Lessons files** (F-76): each agent keeps `_board/lessons/<agent>.md`. A rule learned once (for example the `ai_world` trap *"run Vite from `C:\` with a capital C"*) is read at the start of every task.
- **Rework rate** (`-FIX<n>` tasks ÷ tasks done) is tracked per agent. A rising rate triggers a brief-template review, not more autonomy.

---

## 6. Budgets and Approvals (F-80)

| Budget | Default | Set by |
|---|---|---|
| Builder CLI share | Claude CLI and Antigravity CLI used first for builders during the day; operators get them at night | Owner |
| Operator token budget | Per agent per day, shown on its robot as a fuel ring | Owner (`Q10`) |
| Cloud API (Tier 4) | **€0/day until you set a cap** | Owner (`Q10`) |
| Approval tray | One list in the Workforce HUD and on the phone: sends, publishes, new tools, persona changes | — |

---

## 7. How You See All of This in the World

- **Agent Office** (`SDT-WLD-007`, F-32): a floor in the Command Nexus with a **Builder deck** and an **Operator floor**. Work items fly between desks as glowing packets. A packet waiting for you pulses at the **approval desk**.
- **Skill wall** (Agent Hub, [15 §8](15-AGENT-HUB.md)): every stored skill as a tile; walking up to a robot lights its loadout.
- **Intention cards** (F-07): before a robot starts a task, a small card above it says what it is about to do.
- **Workforce HUD** (`SDT-UI-005`): org chart, budgets, leaderboard, approval tray, the week's Improvement Report.
- **Public visitors** see the robots and their generic states only (`working`, `reviewing`). Task titles and private data never leave owner mode (R16, `SDT-AVT-002`).

---

## 8. Measures (Shown in the Friday Improvement Report)

| Measure | Target direction |
|---|---|
| Builder tasks done per week; rework rate | ↑ / ↓ |
| Operator eval scores (recall, persona, mistake shield, injection red-team) | ↑, none below threshold |
| Twin Brier score (4-week trend) | ↓ |
| Cost per useful output; CLI quota used per agent | ↓ / within share |
| Approvals waiting > 24 h | ↓ |
| Harness versions adopted / rolled back | informative |

---

## 9. Risks and Answers

| Risk | Answer |
|---|---|
| A loop runs away and burns quota or money | Budgets per agent; cloud cap €0 by default; stop switch; night shift limited to low-risk kinds |
| The agent games its own evals | Hold-out sets, two-metric rule, Brier on real outcomes |
| Content fetched by Radar-Owl or Career-Scout carries a prompt injection | Fetched text is data, not instructions; those agents have no send/write tools; red-team evals in `SDT-GEN-001` |
| Subscription terms for CLIs change | Router keeps the API tier as fallback (ADR-006); CLIs stay owner-only (R22) |
| Too many robots clutter the world | Robot Factory budget (≤ 1 draw call each); idle robots dock at their desks |

---

## 10. Tasks

| ID | What | Sprint |
|---|---|---:|
| `SDT-OPS-007` | Always-on builder runner: `/loop` resume, lessons files, night shift, stop switch, runbook | 1 |
| `SDT-RES-009` | Self-improvement stack spike (Harness², AgentPilot, agent-lightning, Soup, OpenJarvis skill optimisation) | 2 |
| `SDT-BLD-003` | Robot Factory parts kit | 3 |
| `SDT-AVT-003` | Robot Factory runtime (recipes, hashing, instancing, level trims) | 3 |
| `SDT-WLD-007` | Agent Office floor | 4 |
| `SDT-JRV-007` | Operator agents + tool belt + approval tray API | 6 |
| `SDT-UI-005` | Workforce HUD | 6 |
| `SDT-JRV-008` | Improvement loop v1 (registry, gate, rollback, report) | 6 |
| `SDT-QA-006` | Guardrail tests for the improvement loop | 7 |
| `SDT-JRV-012` | Reel-Scout + Studio-Cam video jobs, Hook Library, self-watch loop ([14](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)) | 6 |
