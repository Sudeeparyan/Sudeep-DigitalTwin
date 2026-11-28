# 08 — Cognitive Digital Twin: Self-Simulation, Mistake Prevention & Goal-Guidance Engine

> **Core Agenda (Owner Mandate, 2026-11-28):**
> *"The agenda of this application is to store my knowledge. I want to create a digital twin of myself so that I can do simulation of myself and avoid mistakes. AI should suggest and have all my context about myself so that it can guide perfectly to achieve my goals."*
>
> **Related Tasks:** `SDT-DATA-001`, `SDT-SIM-001`, `SDT-SIM-002`, `SDT-SIM-003`, `SDT-UI-001`, `SDT-WLD-006`, `SDT-JRV-004`, `SDT-GEN-001`.
> **Status:** `PLANNING COMPLETE · IMPLEMENTATION: OFF`

---

## 1. Why Most "Second Brains" Fail — And How Sudeep’s Digital Twin Solves It

Traditional note apps only store passive text. Even RAG chatbots only retrieve what you wrote—they do not **model how you behave under pressure**, **remember the exact patterns behind past mistakes**, or **simulate what will happen 30–180 days from now if you make Choice A vs. Choice B**.

**Sudeep’s Digital Twin** turns passive knowledge storage into an **Active Predictive Cognitive Engine** built on three pillars:
1. **Total Personal Context & Knowledge Vault (`Memory`):** Stores everything you learn, build, think, decide, and experience—including an explicit **Decision & Mistake Post-Mortem Ledger**.
2. **Multi-Timeline Self-Simulation (`Simulation`):** Runs forward counterfactual simulations of *you* before you commit time, money, reputation, or engineering effort—exposing hidden traps before they happen in real life.
3. **Proactive Goal GPS & Mistake Shield (`Guidance`):** Continuously compares your daily actions against your North-Star goals, interrupting drift and suggesting the highest-leverage next move.

---

## 2. Architecture of the Self-Simulation & Goal-Guidance Engine

```mermaid
flowchart TB
    subgraph Vault["1. Total Personal Context Spine (SecondBrain + Encrypted Vault)"]
        K1["Knowledge & Mental Models\n(Tech Skills, Books, FDE Playbooks, 230 Repos)"]
        K2["Decision & Mistake Ledger\n(Past Choices → Context → Outcome → Root-Cause Lesson)"]
        K3["Behavioral & Cognitive Profile\n(Strengths, Blind Spots, Focus/Energy Curves, Habits)"]
        K4["Goal Hierarchy (OKRs)\n(3-Year Vision → 1-Year Landmarks → 90-Day Sprints → Daily Quests)"]
    end

    subgraph Sim["2. Counterfactual Self-Simulation Engine (services/jarvis-core/app/simulation/)"]
        Trigger["Proposed Decision / Plan / Architecture / Schedule / Career Move"]
        A1["Agent A: Realistic Sudeep Twin\nSimulates how Sudeep ACTUALLY behaves\n(habits, bandwidth, deep-work velocity, tendencies)"]
        A2["Agent B: Pre-Mortem Mistake Hunter\nCross-checks Mistake Ledger & Constraints\nto predict failure modes & repeated traps"]
        A3["Agent C: Optimal Future-Sudeep (Jarvis)\nSimulates the de-risked, highest-EV path\naligned strictly with North-Star Goals"]
        Judge["Multi-Branch Scenario Synthesizer\nScores Goal Alignment, Mistake Risk, Time Cost & Regret"]
    end

    subgraph World3D["3. 3D Chrono-Mirror Chamber & Proactive HUD (apps/world)"]
        Branches["3D Branching Timeline Hologram\n• Red/Amber Path: Likely Trap / Burnout\n• Blue Path: Safe Baseline\n• Cyan/Gold Path: Jarvis-Optimized Route"]
        Guard["24/7 Proactive Mistake Shield\nDaily Drift Alerts, Pre-Commit Warnings & Next Best Action"]
        Calib["Outcome Calibration Loop (OpenJarvis Traces + Harness²)\nCompares Predicted Outcome vs. Real Outcome to Sharpen Twin"]
    end

    Vault --> A1 & A2 & A3
    Trigger --> A1 & A2 & A3
    A1 & A2 & A3 --> Judge
    Judge --> Branches & Guard
    Guard -->|"Real-World Outcome Logged"| Calib
    Calib -->|"Updates Twin Priors"| K3 & K2
```

---

## 3. Five Structured Memory Stores ("Everything About Myself")

Stored in Markdown + YAML frontmatter inside `private_vault/SecondBrain/` (human-readable, Git-backed privately, never locked in a proprietary blob) and indexed into the `OpenJarvis` Hybrid Vector + Temporal Knowledge Graph:

| Store | Vault Folder | Exact Structured Fields Captured | How It Prevents Mistakes |
|---|---|---|---|
| **1. Knowledge & Skill Vault** | `03-resources/` & `02-areas/` | Concepts mastered, code patterns across 230 repos, FDE playbooks, mental models, confidence score (`0–100%`), last-applied date | Surfaces exact prior solutions you already built so you never reinvent or forget hard-won technical insights |
| **2. Decision & Mistake Ledger** | `05-decisions-and-lessons/` | `decision_id`, `date`, `domain` (`career`, `architecture`, `time`, `study`, `product`, `people`), `options_considered`, `what_i_chose`, `assumptions_made`, `actual_outcome`, `mistake_root_cause`, `rule_for_next_time` | Feeds **Pre-Mortem Mistake Hunter** with your *real* historical failure modes (e.g., over-scoping parallel apps, under-estimating integration glue, skipping sleep before deadlines) |
| **3. Behavioral & Operating Telemetry** | `daily/` + GitHub + `_board` | Real coding velocity by hour, context-switching count, streak consistency, completion-to-planned ratio, energy dips | Grounds **Realistic Sudeep Twin** in your *actual* execution speed—not wishful-thinking schedules |
| **4. Goal & Milestone Tree** | `01-projects/goals.yaml` | `north_star`, `why_it_matters`, `deadline`, `leading_metrics`, `anti_goals` (what you refuse to sacrifice), `dependencies` | Gives Jarvis an objective scoring function to rank every opportunity, repo, or daily task |
| **5. Relationships & Stakeholder Context** | `people/` | Collaborators, mentors, recruiters, domain context, commitments made, follow-up cadences | Prevents dropped follow-ups or communication blind spots |

---

## 4. Five Core Self-Simulation Modes

### Mode 1: Life, Career & Strategy Fork Simulator (`30d / 90d / 1yr Rollout`)
- **Input:** *"Simulate the next 6 months if I prioritize [Option A: Enterprise FDE Roles in Dublin/London] vs. [Option B: Bootstrapping AI_World + YouTube Full-Time] vs. [Option C: 80/20 Hybrid]."*
- **Simulation Mechanics:** Runs 3 multi-step agentic rollouts week-by-week using your real weekly hours, financial/visa/time constraints, skill gaps, and historical momentum patterns.
- **Output:** Estimated likelihood (calibrated over time) of hitting the goal, stress/burnout load, worst-case downside, irreversible doors closed, and concrete Week-1 test to validate assumptions cheaply.

### Mode 2: Pre-Mortem "Mistake Shield" (Automatic Before Major Commitments)
- **Input:** Any new project plan, sprint backlog, system architecture, or major life commitment.
- **Simulation Mechanics:** Queries `05-decisions-and-lessons/` for analogous past situations ("Assume it is 60 days from now and this plan failed—based on Sudeep’s history, *how* did it fail?").
- **Output:** Top 3 personalized failure risks + concrete guardrails (e.g., *"LockApp 3 until App 1 & App 2 ship end-to-end — matches your 2026-11-22 focus rule"*).

### Mode 3: High-Stakes Conversation, Interview & Pitch Twin Simulator
- **Input:** Target scenario (e.g., *Principal AI / Forward-Deployed Engineer live architecture round*, *executive stakeholder pushback on legacy DB risk*, *salary negotiation*).
- **Simulation Mechanics:**
  1. **Simulated Counterpart Agent** plays the tough interviewer / CTO.
  2. **Sudeep Twin** drafts how you would naturally answer today (highlighting where your explanation is strong vs. too verbose or missing a trade-off).
  3. **Jarvis Coach** refines the response and lets *you* practice live via voice in the 3D Chamber.

### Mode 4: Weekly Bandwidth & Scope-Creep Simulator
- **Input:** Your Monday task queue across `Sudeep-DigitalTwin`, `ai_world`, MSc/career tasks, and personal life.
- **Simulation Mechanics:** Compares planned story points against your real trailing 4-week throughput and CLI token/time windows.
- **Output:** Flags over-commitment *on Monday morning* instead of Friday night, recommending what to defer, delegate to `claude`/`gemini`/`sonnet` robots, or drop.

### Mode 5: Technical Architecture Digital Twin (FDE Sandbox)
- **Input:** A client or project system bottleneck.
- **Simulation Mechanics:** Applies your codified FDE playbook (Read-Only Replica/CDC Wrapper → Governed OAuth 2.1 MCP + HITL → Eval Harness → Fine-Tuning only when telemetry proves it) and stress-tests latency, cost, and OWASP LLM Top 10 failure modes.

### How Every Mode Runs (Round 2, `SDT-SIM-003`)
- **Council (F-60, from `llm-council`):** the three agents (Realistic Twin, Pre-Mortem Critic, Jarvis Strategist) each answer on a *different* router tier, read and rank each other's answers, then a chairman writes the synthesis. Different models disagree in useful ways; one model playing three roles mostly agrees with itself.
- **Intention first (F-61, from your `thesis-project`):** each agent states its intention and assumptions before it reasons, the way your intersection cars announced their moves before acting.
- **Seeded and replayable (F-62, ADR-012):** every run has a seed and writes `machine.events.json`. The same seed gives the same events, so the Chrono-Mirror timeline is a replay, and a Friday review can re-open exactly what the Twin saw.

---

## 5. Inside the 3D World: "The Chrono-Mirror Chamber"

Located at the heart of **Zone 1 (Command Nexus)** (with private simulations locked inside **Zone 6: Owner Biometric Privacy World**):
- **Visual Experience:** Sudeep walks onto the central **Chrono-Platform**. Three translucent holographic projections of **Sudeep’s 3D Avatar** step forward along **three glowing 3D timeline branches**:
  - **Amber Branch (`Unchecked Habit Path`):** Shows projected bottlenecks/traps if past mistakes repeat.
  - **Blue Branch (`Conservative Baseline`):** Steady low-risk trajectory.
  - **Emerald-Cyan Branch (`Jarvis-Guided Optimal Path`):** Illuminated checkpoints showing exact weekly milestones to hit your goal fastest.
- **Interactive Nodes:** Tapping any checkpoint node along a 3D branch opens the simulated week’s state, assumptions, risk score, and "Lock This Plan into Nexus Missions" button.
- **Public Safe Demo vs. Owner Private Simulation:**
  - *Public Visitors:* Can run a **safe, sandboxed Engineering Career/Architecture Demo Simulation** showcasing your Digital Twin capability to recruiters/founders without touching a single byte of private data.
  - *Owner Mode (WebAuthn Verified):* Unlocks full life, career, financial, and personal mistake-ledger simulations routed exclusively through **Local OpenJarvis / Local CLI Bridges**.

---

## 6. Compounding Accuracy Loop (How the Twin Gets Smarter Every Week)

Every simulation saves a `prediction_receipt.json` inside `private_vault/simulations/`:
1. **Before Action:** Logs what the Twin predicted (`expected_hours`, `predicted_risks`, `confidence`).
2. **After Outcome (Weekly Review):** `OpenJarvis` compares reality vs. prediction in a 2-minute Friday check-in.
3. **Self-Calibration (`Harness²` Propose–Probe–Compose):** Updates your `Behavioral & Cognitive Profile` weights—so if the Twin underestimated how fast you build with parallel agents or overestimated your tolerance for administrative tasks, it corrects itself permanently.

---

## 7. Honesty, Limits & How Accuracy Is Measured ([ADR-008](10-ARCHITECTURE-DECISIONS.md))

- **Scenario & Pre-Mortem Analysis, Not Oracle:** Simulations are structured scenario and pre-mortem analyses grounded in your own Decision & Mistake Ledger—not forecasts of certainty or causal guarantees.
- **Measured by Brier Score:** Every simulation writes a `prediction_receipt.json` before action. During Friday calibration, real outcomes are scored using **Brier scores**; the Twin counts as "improving" only if its Brier score trends downward over time.
- **Owner Decides Always:** The Twin surfaces blind spots, historical traps, and ranked options; **you always make the final decision**.
- **Scope Boundary:** Not a substitute for licensed medical, legal, or financial professionals.
- **Garbage-In, Garbage-Out:** Calibration quality depends directly on honest Decision & Mistake Ledger entries (Batch 4 in [07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md](07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md)).

---

## 8. Value-First Delivery Order

- **Sprint 1 (`SDT-M1`):** Knowledge Vault + phone/text capture + hybrid search (`SDT-JRV-002`).
- **Sprint 2 (`SDT-M2`):** Decision & Mistake Ledger + Pre-Mortem Mistake Shield + 3-branch text/HUD simulation (`SDT-SIM-001`, `SDT-SIM-002`, `SDT-UI-001`).
- **Sprint 4 (`SDT-M4`):** 3D Chrono-Mirror Simulation Chamber (`SDT-WLD-006`).
- **Sprint 6 (`SDT-M6`):** 24/7 daily Goal-GPS & drift-alert daemon (`SDT-JRV-004`).
