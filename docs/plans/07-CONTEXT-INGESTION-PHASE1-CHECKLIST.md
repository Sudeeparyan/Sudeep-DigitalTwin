# 07 — Context Ingestion Phase 1 Checklist (Owner Intake Guide)

> **Related Task:** `SDT-OWN-001` (Unlocks `SDT-RES-003`, `SDT-IMG-001`, `SDT-JRV-003`, `SDT-SIM-001`, `SDT-WLD-004`, and `SDT-PRV-002`).
> **Privacy Guarantee:** Everything placed inside `private_inputs/` and `private_vault/` is git-ignored (`R16`) and never committed to GitHub.

---

## Batch 1: Avatar & Persona Data

### 1A. Sudeep Reference Photos (for 3D Stylized Protagonist Rig)
Drop **3 to 5 clear photos** into `private_inputs/photos/` (or share in chat). That folder is listed in `.gitignore`, so the photos never reach the public GitHub repo:
- [ ] **Photo 1 — Front Neutral Face:** Good even lighting, looking straight at camera (captures exact facial proportions, eyes, eyebrows, jawline, beard/stubble, glasses if worn).
- [ ] **Photo 2 — 45° Three-Quarter Angle:** Captures nose bridge, cheekbone depth, and hairline/hairstyle volume.
- [ ] **Photo 3 — Side Profile (90°):** Captures silhouette and ear/jaw profile.
- [ ] **Photo 4 — Full-Body Standing / Signature Outfit:** Shows build, posture, and preferred outfit style (e.g., smart-casual jacket/hoodie + sneakers) for the default protagonist skin.
- [ ] **Style Confirmation (`Q1`):**
  - Option A *(Recommended)*: **Stylized GTA-Realism** (detailed PBR skin/cloth textures + subtle cybernetic rim light matching the futuristic Nexus).
  - Option B: **Stylized Cel-PBR** (closer to `AI_World` anime-inspired cel shading).

### 1B. Raw Persona & Communication Dump (for Sudeep Twin Mode)
Drop raw text, Markdown, or audio transcripts into `private_inputs/persona/`:
- [ ] **How You Communicate:** 5–10 real examples of messages, emails, architecture memos, or explanations written in your natural voice.
- [ ] **How You Decide (Engineering & Life Principles):** E.g., *"Foundation first; small parts, many trials; upgrade, never rebuild; read-only wrapper before HITL automation before fine-tuning; visual & 10-year-old clarity over walls of text."*
- [ ] **Daily Rhythm & Preferences:** Wake/focus hours, preferred morning briefing format, accountability nudges you want from **Jarvis Co-Pilot Mode**.
- [ ] **Voice sample (optional, `SDT-RES-008`, `Q14`):** 1–3 minutes of you speaking naturally, saved as `private_inputs/voice/sample.wav`. It is used only on your machine to test voice cloning.

---

## Batch 2: Core Knowledge & ~230 GitHub Repositories

Already auto-discovered from `github.com/Sudeeparyan` (**219 public repos**: 97 original + 122 forks, plus 11 private) and `sudeeparyan.github.io`. Every repo has been read and classified in [11-GITHUB-REPO-INVENTORY.md](11-GITHUB-REPO-INVENTORY.md):
- **Education Verified:** Sri Chaitanya High School (93%) → Sri Chaitanya Institutions (94%) → Amrita Vishwa Vidyapeetham B.Tech (First Class, 2019–2023) → National College of Ireland MSc AI (2025–2026).
- **Experience Verified:** VTPS → Edureka → Soliton Technologies (Intern → Project Engineer → Senior Project Engineer) → Multi-Domain Forward-Deployed AI Engineer.

Optional overrides you can share anytime:
- [ ] **12 Flagship Machine Rooms (`Q3`):** confirm or edit the new default, chosen because each repo contains a working system a visitor can run ([11 §6](11-GITHUB-REPO-INVENTORY.md)):
  1. `SecondBrain`
  2. `DSW-Local-RAG`
  3. `Sudeep_final_submission`
  4. `TRACE`
  5. `ICARE`
  6. `thesis-project`
  7. `GRASP`
  8. `UniFund-Cityupstart`
  9. `accessibility-auditor`
  10. `template-resume-automation`
  11. `DSA` (also the Code Realm portal)
  12. `AI_Academy`
- [ ] **Private Repo Metadata Shells (`Q12`, optional):** List any of your 11 private repos you want shown as **locked/classified floating islands** (title + tech-stack badge only, zero private code exposed).
- [ ] **Peer project repos (`Q13`):** About 10 repos are MSc projects of friends or carry their names. Show them as anonymous moons (default), with names, or hide them?
- [ ] **Repo hygiene (`Q11`):** Your public `ChatBot` repo contains a committed `.env` file. If it ever held a real key, rotate that key first.

---

## Batch 3: Future Horizon Goals & Privacy World ("Doors & Secrets")

Drop into `private_vault/goals-and-secrets.md` (or share when ready):
- [ ] **6-Month Milestones:** (e.g., ship `AI_World` + `Sudeep-DigitalTwin` v1, target AI/FDE role or product launch milestones).
- [ ] **1-Year & 3-Year Landmarks:** Monumental spires to place along **Zone 5 (Future Horizon)**.
- [ ] **Secret Doors & Unlock Conditions (`Q5`):**
  - Which rooms require **Owner WebAuthn Passkey Only** (e.g., personal `SecondBrain/daily`, `people/` CRM, stealth startup ideas)?
  - Which secret rooms unlock via **Gamified Milestones** (e.g., 30-day streak, visiting all 4 Career eras, solving an MCP architecture challenge)?

---

## Batch 4: Decision History, Past Mistakes & Self-Simulation Calibration (`Q6` — Highest Leverage!)

To make the **Self-Simulation & Mistake-Prevention Engine** ([08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md)) accurately simulate *you* and protect you from repeating mistakes, drop raw bullets or voice notes into `private_vault/SecondBrain/05-decisions-and-lessons/`:

- [ ] **5–10 Past Mistakes / Hard Lessons Learned:**
  - *What happened?* (career, interview, project over-scoping, time management, study strategy, architecture, or personal trust/communication)
  - *Why did I make that choice at the time?* (what looked tempting or urgent?)
  - *What was the earliest warning sign I ignored?*
  - *What rule should my Digital Twin enforce if it sees me about to do this again?*
- [ ] **3–5 Best Decisions You Ever Made:** What conditions made you perform at your absolute peak?
- [ ] **Personal Operating Constraints & Habits:**
  - Peak deep-work hours vs. low-energy hours
  - Known triggers for procrastination, context-switching, or burnout
  - Non-negotiable weekly commitments (health, MSc, family, financial runway)
- [ ] **Current Top 3 Decisions You Want to Simulate First:** Real upcoming choices where you want `Realistic Sudeep Twin × Pre-Mortem Critic × Jarvis Strategist` to run 90-day branching simulations.
