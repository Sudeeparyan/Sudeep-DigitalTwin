# 01 — Spatial 3D World Zones & ~230 Floating GitHub Repos Spec

> **Related Tasks:** `SDT-REPO-001`, `SDT-REPO-002`, `SDT-DATA-002`, `SDT-DATA-003`, `SDT-BLD-002`, `SDT-WLD-002`..`SDT-WLD-008`, `SDT-UI-003`.
> **Round 2 (2026-11-28):** the full per-repo placement is in [11-GITHUB-REPO-INVENTORY.md](11-GITHUB-REPO-INVENTORY.md) and the features each zone gains are in [12 §4](12-TOP-FEATURES-HARVEST.md).

---

## 1. World Topology & Navigation Graph

The open world is arranged as a **radial climbing archipelago** around **The Command Nexus**, connected by **glowing particle sky-bridges** (which can be walked, glided across with Light-Wings, or ridden at high speed in **Temple Run Pathway Mode**):

```mermaid
flowchart TD
    Nexus["Zone 1: THE COMMAND NEXUS (0, 0, 0)\nCentral HQ · Live Priorities · Streaks · 5 AI Robot Desks"]
    Nexus -->|"South-West Bridge"| Z2["Zone 2: LIFE & CAREER ODYSSEY\nVijayawada School → Amrita B.Tech → NCI MSc AI → Industry & FDE Towers"]
    Nexus -->|"Sky Updraft / Orbital Lift"| Z3["Zone 3: FLOATING GITHUB ARCHIPELAGO\n219+ Public Repos in 6 Orbital Rings + Walk-Inside 3D Codebase Labs"]
    Nexus -->|"East Starlight Causeway"| Z4["Zone 4: THE SKILL FORGE\n4-Pillar 3D AI/FDE Constellation & XP Monuments"]
    Nexus -->|"North Horizon Spine"| Z5["Zone 5: FUTURE HORIZON\n6m / 1y / 3y Goal Landmarks & Boss Capstones"]
    Nexus -.->|"Biometric Elevator & Hidden Vault Doors"| Z6["Zone 6: PRIVACY WORLD (Owner Only)\nWebAuthn Encrypted SecondBrain, People CRM & Secret Labs"]
```

---

## 2. Detailed Zone Breakdown

### Zone 1: The Command Nexus (Central Hub)
- **Visual Design:** Sleek futuristic circular citadel with glass floor overlooking a glowing knowledge core, holographic mission rings, active daily streak pillars, and 5 dedicated **Robot Agent Stations**.
- **Interactive Terminals:**
  - **Daily Mission & Priority Holo-Table:** Displays live tasks from `BOARD.md` and `OpenJarvis` daily briefing.
  - **Agent Workforce Console (`Paperclip`-inspired):** Shows live status, current branch, and token/CLI quota health of `Jarvis Prime`, `Opus-01`, `Gemini-Scout`, `Sonnet-Unit`, and `Librarian-L5`.
  - **Portal Ring:** Fast-travel gates to Career Odyssey, Floating Repo Sky-Dock, Skill Forge, Future Horizon, and the sealed Biometric Vault Elevator.
  - **Agent Office (`SDT-WLD-007`):** a Builder deck and an Operator floor where every robot works at its own desk; work packets fly between desks and wait at the approval desk ([13 §7](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)).
  - **Library (F-02):** compiled wiki pages of everything you know, each linked to its sources.
  - **Twin Level meter (F-04):** how much of your life the Twin knows, with connector sockets that light up as sources are added (the idea from your `UniFund-Cityupstart`).

---

### Zone 2: Life & Career Odyssey (Gamified Biography & Portfolio)
Modeled as a playable progression trail where visitors and Sudeep experience his real academic and engineering milestones in chronological order:

| Sub-District | Real-World Milestone (from `sudeeparyan.github.io` & Profile) | 3D Architecture & Playable Exhibits |
|---|---|---|
| **2A. Vijayawada Origin Plaza** | • **Sri Chaitanya High School** (Secondary 2016–2017, **93%**) <br>• **Sri Chaitanya Institutions** (Higher Secondary 2017–2019, **94%**) | Sunlit foundational courtyard with mathematical monument pillars, foundational logic gates, and origin plaque. |
| **2B. Amrita Engineering Campus** | • **Amrita Vishwa Vidyapeetham, Coimbatore** — B.Tech (2019–2023, **First Class**) | Futuristic university robotics quad featuring interactive 3D models of Sudeep’s **Autonomous Rover** and **Quadcopter Drone** builds + C/C++/Python systems lab. |
| **2C. NCI Dublin AI Research Spire** | • **National College of Ireland, Dublin** — **MSc in Artificial Intelligence** (2025–2026) | Glass research tower showcasing `NCI-Thesis`, `GRASP`, `DSW-Local-RAG`, `AI_2027`, `UniFund-Cityupstart`, and ML/Deep Learning experiments. |
| **2D. Industry & FDE Skyscraper District** | • **VTPS** & **Edureka** foundations<br>• **Soliton Technologies** (*Internship → Project Engineer → Senior Project Engineer*)<br>• **Forward-Deployed AI Engineering Labs** | Multi-floor cybernetic tower:<br>• *Floor 1:* Full-Stack & Cloud Foundations (`S-Cart`, `S-Movies`, Azure/GCP, Docker/K8s).<br>• *Floor 2 (Soliton AI R&D):* Interactive holo-demos of `AI-Academy`, `AI-Notebook`, `AI-Solution-Builder`, `AI-KnowledgeBase`, `AI-Finance`.<br>• *Floor 3 (FDE & Legacy Modernization):* Live 3D animated **Strangler Fig / CDC Stream / Governed OAuth 2.1 MCP Wrapper** machine showing how fragile SOAP/SQL legacy cores are safely wrapped with HITL AI agents. |

---

### Zone 3: Floating GitHub Sky-Archipelago (~230 Repositories)
All **219 public repositories** verified on `github.com/Sudeeparyan` (as of 2026-11-28: **97 original + 122 forks**), plus any newly created repos or owner-approved private shells (title + stack badge only, zero private code), float as luminous anti-gravity islands in the sky above the Nexus.

#### Performance Architecture (`<= 4` Draw Calls for All 230 Islands)
- **`THREE.InstancedMesh` Base Islands (1 draw call):** 230 floating crystalline-tech platforms; instance matrix encodes `(x, y, z, scale)` where scale reflects stars/commits/size.
- **`THREE.InstancedMesh` Tech-Stack Beacons (1 draw call):** Per-instance color encodes primary language/domain (Cyan = Applied AI/RAG/MCP, Gold = Fine-Tuning/PyTorch, Emerald = TypeScript/React, Violet = Research/Jupyter, Amber = Systems/DevOps, Slate = Open-Source Fork Radar).
- **Trailer holo-screens (0–1 draw call, `SDT-WLD-010`):** posters of approved launch videos share one atlas on the existing billboards; only the nearest island plays its video on one shared screen ([14 §5.6](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)).
- **SDF / Atlas Floating Title Billboards (1–2 draw calls):** Distance-culled crisp labels visible within 45 meters.

#### Six Orbital Repo Clusters
1. **Ring 1 — Core Digital Twin & Agent OS:** `Sudeep-DigitalTwin`, `OpenJarvis`, `SecondBrain`, `billion-context`, `AI_World`, `Sudeep_Chatbot`, `Sudeep-wiki`.
2. **Ring 2 — Production RAG, MCP & Enterprise AI:** `DSW-Local-RAG`, `ai-email-classification`, resume automation & multi-agent pipelines.
3. **Ring 3 — ML, Fine-Tuning & MSc Research:** `NCI-Thesis`, `GRASP`, `AI_2027`, Jupyter research vaults.
4. **Ring 4 — Full-Stack Products & Startups:** `sudeeparyan.github.io`, `UniFund-Cityupstart`, `Sustainify`, `Resturant-idea`, `Template-ResumeBuilder`, `a-resume-builder`.
5. **Ring 5 — Algorithms, 3D & Core CS:** `DSA` (150 problems portal), `3d-car`, C/C++ & TeX engineering reports.
6. **Ring 6 — Outer Research Radar (122 Curated Forks):** Orbiting outer ring showing Sudeep’s technical radar, toggleable via HUD filter (`Original Only` vs `All 219+ Repos`).

> **Round 2 placement:** islands are grouped by the 7 original groups and 10 fork groups of [11](11-GITHUB-REPO-INVENTORY.md) and ordered by real creation date. The 34 learning-library forks become **book shelves in the Skill Forge**, not islands. Peer MSc projects are small anonymous moons around the NCI spire (`Q13`).

#### Walk-Inside 3D Codebase Architecture Labs (Flagship Arenas)
Stepping onto any flagship island’s warp pad transitions into an interior **3D Codebase Lab**:
- **3D Module Skyline & Dependency Graph:** Directories = districts, files = glowing nodes, imports/calls = animated pulse arcs (`orbit`, `explode`, and `signal-packet` modes upgraded from `AI_World`'s `ConceptDiorama`).
- **Interactive Data-Flow Pipeline:** Watch a simulated request flow through API Gateway → Hybrid Retriever → Reranker → MCP Tool Call → Eval Guardrail.
- **"Query This Repo with Jarvis":** Ask questions grounded directly in that repo’s indexed README, file tree, and key modules.

#### Every Repo Is Walkable: Lite Labs + Curated Flagship Labs
- **Warp Pad on Every Island:** Every one of the 219+ public floating repo islands has an active docking/warp pad.
- **Lazily Generated Lite Lab (All Repos):** Stepping onto any island’s warp pad loads a single shared, re-used `< 100`-draw-call lab scene hydrated dynamically from the file-tree summary stored by `SDT-REPO-001`:
  - Top-level folders become spatial districts and files become instanced glowing nodes.
  - Displays the repo’s README hologram, primary language, and tech-stack badges.
  - Includes **"Ask Jarvis about this repo"** scoped strictly to `public_index`.
- **12 Curated Flagship Machine Rooms (`Q3`):** the 12 repos in [11 §6](11-GITHUB-REPO-INVENTORY.md) (SecondBrain, DSW-Local-RAG, Sudeep_final_submission, TRACE, ICARE, thesis-project, GRASP, UniFund-Cityupstart, accessibility-auditor, template-resume-automation, DSA, AI_Academy) also get a **machine room**: the visitor runs the real system, flips switches and watches it fail and recover, replayed from a deterministic event file ([ADR-012](10-ARCHITECTURE-DECISIONS.md), `SDT-RES-006`, `SDT-WLD-008`).
- **Code graphs for every repo:** Lite Lab districts and nodes come from a Tree-sitter code graph per repo ([ADR-010](10-ARCHITECTURE-DECISIONS.md), `SDT-REPO-002`), plus a *How this repo works* wall map (F-14).
- **Private Repos:** Appear only as owner-approved locked/classified shells (title + tech-stack badge only, zero private code or file trees shipped publicly).

---

### Zone 4: The Skill Forge & XP Constellation
- Renders Sudeep’s 4 capability pillars (**Applied AI/RAG/Agents**, **Legacy Modernization & MCP**, **Fine-Tuning/Serving/MLOps**, **Cross-Domain Strategy**) as an overhead & walkable **3D Star Constellation**.
- **Real Gamification Rules (Pure Domain Module `src/domain/progression.ts`):**
  - Shipping commits, closing `BOARD.md` tasks, adding linked `SecondBrain` notes, and completing daily learning quests grant deterministic **Forge XP**.
  - Leveling a skill node brightens its star, unlocks new shader effects on Sudeep’s jacket/holo-gauntlet, and opens milestone-gated doors.
- **Code Realm portal (F-09, `SDT-WLD-008`):** walk through any of the NeetCode 150 solutions line by line in 3D, reusing your `DSA` repo's computed walkthroughs.
- **Learning Log:** the videos you chose to make public, with your own takeaway and a link (never other creators' transcripts or frames; [14 §4.5](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)).
- **Library shelves:** the 34 learning-library forks ([11 §4 group 10](11-GITHUB-REPO-INVENTORY.md)) as books; a skill gap found by the Career robot becomes a quest that points to the right book.

---

### Zone 5: Future Horizon (Goal World)
- Distant monumental spires connected by high-altitude light bridges representing **6-Month**, **1-Year**, and **3-Year** goals.
- Milestones appear as physical **Checkpoints** along the bridge; completed checkpoints ignite permanent sky-beacons visible from the Command Nexus.
