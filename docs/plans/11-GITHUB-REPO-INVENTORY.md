# 11 — GitHub Repository Inventory: All 230 Repos, Read and Classified

> **For:** the owner and every AI agent. This answers *"understand all the GitHub repos I kept, including the ones I took as top repositories"*.
> **Related:** [12-TOP-FEATURES-HARVEST.md](12-TOP-FEATURES-HARVEST.md) (what the Digital Twin takes from these repos), [06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md](06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md) (reuse kits for future apps), tasks `SDT-REPO-001`, `SDT-DATA-003`, `SDT-OWN-003`, `SDT-QA-005`.
> **Status:** `IMPLEMENTATION: OFF`. Planning and research only.

---

## 1. Method (How This Was Checked)

On 2026-11-28, using the owner's logged-in `gh` session:

1. **Every repository** owned by `Sudeeparyan` was listed with the GitHub GraphQL API (name, fork parent, language, size, dates, licence, stars).
2. **All 65 original READMEs** were read. For the **32 originals without a README**, the top-level file tree and the language breakdown were read instead, plus the key nested docs (`GRASP/autodrive-ai-sim`, `ICARE/icare_principal`, `thesis-project/multi_agent_llm/plan.md`, `UniFund/PROJECT_REPORT.md`, `UniFund-Cityupstart/Script.md`, `AgentMarketPlace/plan-agentVerse.prompt.md`, `AWS_Integration/INDEX.md`, `VisionIreland_DUB14/Kiro_gen`).
3. **All 122 forks**: the *upstream* README was read (it is newer than the fork copy), and unclear licences were checked by opening the `LICENSE` file.
4. Nothing was cloned or installed (`IMPLEMENTATION: OFF`). Tables in §3 and §4 are generated from the API data, so names, dates, languages, stars and licences are exact for that day.

---

## 2. Headline Numbers and What They Tell Us

| Measure | Value |
|---|---|
| Total repositories | **230** = 219 public + **11 private** |
| Public originals | **97** (28 Python, 28 JavaScript, 7 Jupyter, 7 TypeScript, 4 HTML, 3 TeX, 1 CSS, 18 with no code language) |
| Public forks | **122** (109 of them forked in 2026) |
| Originals created per year | 2021: 1 · 2022: 15 · 2023: 15 · 2024: 9 · 2025: 15 · **2026: 42** |
| Originals with no README | 32 (4 of them completely empty); 3 more hold only a one-line title README |
| Stars on your originals | 8 in total. The 3D world is also a visibility play. |

**Private repos.** This repository (`Sudeep-DigitalTwin`) is **public**, so private repo names and descriptions are **not** listed here. The only private projects named anywhere in these plans are `AI_World`, `AI_KnowledgeBuilder` and `AI_Video_Generator`, which you referenced as local folders; only their names and design patterns appear, never their code. They appear in the world only as locked shells the owner approves one by one (question `Q12`, task `SDT-REPO-001`).

### Five findings

1. **Your originals tell your life story in order.** 2021–22: B.Tech projects (`S-cart`, `Quadcopter`, `Rover-`, MERN clones). 2023: full-stack (`planner`, `SudeepCart`, a Python workshop). 2024: Soliton foundations (`Data_Visualization`, `Stencil_learnings`, `DevOps_learning`, `langgraph`). 2025: Soliton AI (`AI_Academy`, `AI_Knowledge_Base`, MCP, AWS, `ICARE`). 2026: NCI MSc and the agent era (42 repos). **The Career Odyssey (Zone 2) can be built from dates, not guesses.**
2. **You have already built most of the Digital Twin's organs, once each, in separate repos:**
   - memory: `SecondBrain`, `Sudeep-wiki`
   - ingestion with confidence scores: `Sudeep_final_submission`
   - a personal agent whose level grows with context: `UniFund-Cityupstart`
   - a multi-agent system where every agent is visible: `ICARE`
   - self-healing agents: `TRACE`
   - agents that state their intention before acting, compared over seeded runs: `thesis-project`
   - deterministic 3D replays of code running: `DSA`
   - photos turned into a 3D likeness: `3d-car`
   - a career agent that never sends anything on its own: `template-resume-automation`

   The Twin should **reuse these, not reinvent them** ([12 §2](12-TOP-FEATURES-HARVEST.md)).
3. **Your 122 forks are a deliberate radar with three bets:**
   - agent harnesses and skills (~37 repos)
   - creative production: 3D, voice, sound, video, design (~27)
   - a learning library (~39)

   The earlier plan used only 12 of the 122.
4. **The earlier plan missed several of the strongest forks:**
   - `the-delegation`: a 3D office where agent teams work.
   - `code-review-graph`: code graphs for every repo lab.
   - `voicebox` and `personaplex`: your voice and live talk.
   - `Audio2Face-3D`: lip-sync.
   - `earshot`: game sound.
   - `llm-council`: multi-model simulation.
   - `harness2`, `agent-lightning`, `AgentPilot` and `Soup`: self-improvement.
   - `markitdown` and `Unlimited-OCR`: ingestion.
   - `career-ops` and `last30days`: daily agents.
   - `impeccable` and `pretext`: UI quality and 3D text.
5. **Hygiene needs a pass before the world shows these repos:** a committed `.env`, duplicates, empty repos and missing READMEs (§5).

---
## 3. Your 97 Original Repositories

★ = recommended curated flagship lab (§6); ◆ = core of the world itself, not a lab. *Created* is the GitHub creation date. *Size* is GitHub's disk usage.

### A. Digital Twin, memory & portfolio core (4)

| Repo | Created | Language | Size | What it is | Top feature to harvest | Place in the world |
|---|---|---|---:|---|---|---|
| ◆ [`Sudeep-DigitalTwin`](https://github.com/Sudeeparyan/Sudeep-DigitalTwin) | 2026-11 | — | 0 KB | This app: plans only (empty on GitHub until this push) | The world itself | Nexus |
| ★ [`SecondBrain`](https://github.com/Sudeeparyan/SecondBrain) | 2026-09 | Python | 46 KB | 5-level PARA Markdown vault: folders → wiki index → semantic search → knowledge graph → autonomous librarian; `brain.py` + Claude skills | Whole memory engine (vendor) | Nexus · Librarian robot |
| [`Sudeep-wiki`](https://github.com/Sudeeparyan/Sudeep-wiki) | 2026-04 | — | 7 KB | LLM-Wiki idea file: the agent compiles sources into an interlinked Markdown wiki at ingest time instead of re-retrieving chunks per query | Ingest-time wiki compilation layer on top of RAG | Nexus · Library |
| ◆ [`sudeeparyan.github.io`](https://github.com/Sudeeparyan/sudeeparyan.github.io) | 2024-08 | JavaScript | 24.2 MB | Portfolio (React + Vite + MUI + Tailwind), deployed to `gh-pages` | Biography seed + 2D `/portfolio` content (vendor) | Career Odyssey · 2D route |

### B. Applied AI products & agent systems (industry / FDE towers) (24)

| Repo | Created | Language | Size | What it is | Top feature to harvest | Place in the world |
|---|---|---|---:|---|---|---|
| ★ [`TRACE`](https://github.com/Sudeeparyan/TRACE) | 2025-11 | Python | 2.5 MB | Telecom network manager run by AI agents: live dashboard, anomaly detection, auto-remediation, ADK principal agent, Gemini / Bedrock providers | Detect → fix → verify self-healing loop for the Jarvis daemon | FDE tower · machine room |
| [`AWS_Integration`](https://github.com/Sudeeparyan/AWS_Integration) | 2025-11 | Python | 50 KB | TRACE on AWS: MCP servers deployment, AWS principal agent, connection tests, deploy verifier | MCP server deployment + `verify_deployment.py` pattern | FDE tower |
| [`Vinay`](https://github.com/Sudeeparyan/Vinay) | 2026-05 | Jupyter Notebook | 19.5 MB | TRACE v2 with report docs (peer MSc project) | — | FDE tower (annex) |
| ★ [`ICARE`](https://github.com/Sudeeparyan/ICARE) | 2025-11 | Python | 264 KB | Hierarchical ADK multi-agent system (principal → coordinators → child agents) for autonomous driving, built so every agent is visible in the ADK web UI | "See every agent at work": the robot-visibility requirement already solved once | NCI spire · agent office |
| ★ [`Sudeep_final_submission`](https://github.com/Sudeeparyan/Sudeep_final_submission) | 2026-08 | Python | 9.9 MB | Knowledge Hub Markdown Converter: Excel / PDF / Word / PPT / CSV / ZIP → Markdown + manifest, per-file **confidence score**, vision captions for images | Governed ingestion with confidence scores (Jarvis ingest) | Library · ingestion machine |
| ★ [`DSW-Local-RAG`](https://github.com/Sudeeparyan/DSW-Local-RAG) | 2026-05 | Python | 6.3 MB | Fully offline RAG: Ollama LLM, built-in vector store, persistent DB, streaming chat, Python API + CLI | Tier-1 local RAG reference; pilot "RAG machine" | FDE tower · machine room |
| ★ [`UniFund-Cityupstart`](https://github.com/Sudeeparyan/UniFund-Cityupstart) | 2026-05 | JavaScript | 33.8 MB | Agent-as-a-Service: every student gets a personal agent that learns them; Runway Studio (spending), Agent Studio (feed knowledge, MCP connectors to LinkedIn / YouTube / Instagram / X), **agent levels that grow with context** | Twin level = how much context it has; social connectors | Nexus · Twin level meter |
| [`UniFund`](https://github.com/Sudeeparyan/UniFund) | 2026-02 | TypeScript | 20.4 MB | "Stash" student-finance app for Dublin (FastAPI + React 19): budgets, flatmate splits, grocery deals, FX rates, rewards, AI chat | Personal-finance widgets for the owner-only vault | Career Odyssey (NCI) |
| [`AgentMarketPlace`](https://github.com/Sudeeparyan/AgentMarketPlace) | 2026-03 | TypeScript | 143 KB | AgentVerse plan + FastAPI / React scaffold: marketplace where developers deploy agents; multi-model leaderboards; 14 independently verifiable phases | Agent leaderboard + phase-by-phase verifiable plan | Nexus · workforce HUD |
| ★ [`accessibility-auditor`](https://github.com/Sudeeparyan/accessibility-auditor) | 2026-02 | JavaScript | 294 KB | AccessibilityAI Auditor: WCAG 2.1 checks with axe-core + GPT-4o semantic layer; local Express/React and AWS serverless (Lambda, SQS, DynamoDB) | Hybrid rule + LLM checker (pattern for privacy and a11y QA) | FDE tower |
| [`API-design`](https://github.com/Sudeeparyan/API-design) | 2026-02 | JavaScript | 246 KB | Same README as `accessibility-auditor` (earlier copy) | — | archive (duplicate) |
| [`VisionIreland_DUB14`](https://github.com/Sudeeparyan/VisionIreland_DUB14) | 2026-01 | Python | 26.1 MB | Comic Audio Narrator: comics → audio stories for blind and low-vision users (Bedrock vision + Polly, FastAPI) | Audio-description mode for the world | Career Odyssey (NCI) |
| [`Diwaker_ML`](https://github.com/Sudeeparyan/Diwaker_ML) | 2026-04 | JavaScript | 164 KB | GeoTrade: trading signals from geopolitical events (Groq, Alpha Vantage, Finnhub); peer project | — | FDE tower (annex) |
| ★ [`AI_Academy`](https://github.com/Sudeeparyan/AI_Academy) | 2025-02 | TypeScript | 290 KB | Soliton AI Academy (Client / Server, Python + TypeScript, CI) | Career exhibit | Industry tower · Soliton floor |
| [`AI_Knowledge_Base`](https://github.com/Sudeeparyan/AI_Knowledge_Base) | 2025-02 | HTML | 38.0 MB | Soliton AI Knowledge Base (HTML build) | Career exhibit | Industry tower · Soliton floor |
| [`AI_Implementation`](https://github.com/Sudeeparyan/AI_Implementation) | 2025-08 | Python | 1.4 MB | AI implementation work (README title only) | — | Industry tower |
| [`AWS`](https://github.com/Sudeeparyan/AWS) | 2025-11 | Python | 1.6 MB | Copy of AI_Implementation with AWS work | — | Industry tower |
| [`langgraph`](https://github.com/Sudeeparyan/langgraph) | 2024-09 | Jupyter Notebook | 420 KB | LangGraph notebooks | Skill Forge proof for LangGraph | Skill Forge |
| [`ChatBot`](https://github.com/Sudeeparyan/ChatBot) | 2023-12 | Jupyter Notebook | 15.5 MB | Python LLM chatbot with notebook demo (`app.py`, `llm.py`). **Has a committed `.env` file — see §5** | — | archive |
| [`Simple_AI_Chatbot`](https://github.com/Sudeeparyan/Simple_AI_Chatbot) | 2025-08 | CSS | 70 KB | Client / server chatbot | — | archive |
| [`MCP_Chatbot_exmaples`](https://github.com/Sudeeparyan/MCP_Chatbot_exmaples) | 2025-07 | — | 0 KB | Empty | — | archive (empty) |
| [`Google_Prototype`](https://github.com/Sudeeparyan/Google_Prototype) | 2026-01 | TypeScript | 48 KB | Google AI Studio (Gemini) app prototype | — | archive |
| [`Personal-App`](https://github.com/Sudeeparyan/Personal-App) | 2026-02 | TypeScript | 110 KB | Google AI Studio (Gemini) app prototype | — | archive |
| [`aimoney`](https://github.com/Sudeeparyan/aimoney) | 2025-07 | Python | 6.5 MB | Flask web-app starter (Python, ~6.6 MB) | — | archive |

### C. Career automation (job-search agents) (5)

| Repo | Created | Language | Size | What it is | Top feature to harvest | Place in the world |
|---|---|---|---:|---|---|---|
| ★ [`template-resume-automation`](https://github.com/Sudeeparyan/template-resume-automation) | 2026-09 | Python | 4.5 MB | Private-by-default career workspace for Ireland: finds open roles that can lead to a work permit, writes honest tailored CVs, dashboard, **morning jobs**, installs Claude Code + Antigravity; never applies on its own | Career agent for the Twin + "agent never sends" HITL rule | Career wing · career robot |
| [`Template-ResumeBuilder`](https://github.com/Sudeeparyan/Template-ResumeBuilder) | 2026-08 | Python | 237 KB | One-person job-search workspace: `context/` in, tailored resume + company research + study plan + tracker out | `context/` → `output/` data contract | Career wing |
| [`resume-builder`](https://github.com/Sudeeparyan/resume-builder) | 2026-03 | TeX | 9.4 MB | Agent system for Ireland / Germany roles, resume tailoring, application tracking (LaTeX) | LaTeX CV templates | Career wing |
| [`public-resume-builder`](https://github.com/Sudeeparyan/public-resume-builder) | 2026-03 | TeX | 199 KB | Public-safe copy of the resume agents with example identity data; `verify_job_url` skill (ACTIVE / EXPIRED / BROKEN) | Public vs private template split (same idea as the Twin's public/owner split) | Career wing |
| [`a-resume-builder`](https://github.com/Sudeeparyan/a-resume-builder) | 2026-09 | Python | 44.8 MB | Multi-profile career workspace: one isolated profile per person, profiles kept out of git, local dashboard | Per-profile isolation | Career wing |

### D. MSc AI research (National College of Ireland) (16)

| Repo | Created | Language | Size | What it is | Top feature to harvest | Place in the world |
|---|---|---|---:|---|---|---|
| ★ [`GRASP`](https://github.com/Sudeeparyan/GRASP) | 2026-02 | Python | 33.8 MB | Research project: `autodrive-ai-sim` (React + TS + Vitest over HighwayEnv), ADK agents, research paper and demo | Driving simulation room | NCI spire · lab |
| ★ [`thesis-project`](https://github.com/Sudeeparyan/thesis-project) | 2026-02 | Python | 322 KB | LLM agents as autonomous cars that share their intentions in natural language before acting at an intersection (HighwayEnv, GPT-4.1); seeded baseline vs LLM runs | "Say your intention, then act" + seeded A/B runs → self-simulation engine | NCI spire · Chrono-Mirror demo |
| [`NCI-Thesis`](https://github.com/Sudeeparyan/NCI-Thesis) | 2026-04 | Jupyter Notebook | 131.9 MB | Thesis workspace grouping several peer project folders | — | NCI spire |
| [`Sudeep_Report`](https://github.com/Sudeeparyan/Sudeep_Report) | 2026-08 | TeX | 2.0 MB | Final thesis submission (LaTeX) | Thesis hologram | NCI spire |
| [`Transformer-Neural-Network`](https://github.com/Sudeeparyan/Transformer-Neural-Network) | 2026-02 | Jupyter Notebook | 40.5 MB | Transformer components coded piece by piece | Attention machine room | Skill Forge |
| [`AI_2027`](https://github.com/Sudeeparyan/AI_2027) | 2026-09 | Jupyter Notebook | 344.2 MB | 12-week Generative AI MSc teaching pack: revised descriptor, verified sources, build tools that check the Word file stays byte-identical outside one section | Build-checked deliverables | NCI spire · lecture hall |
| [`ai-email-classification-Sudeep-Masthan-CA-1`](https://github.com/Sudeeparyan/ai-email-classification-Sudeep-Masthan-CA-1) | 2026-03 | Python | 2.0 MB | Email classification assignment: two design choices, embeddings, verification report, Overleaf paper | — | NCI spire |
| [`ai-email-classification-Sudeep-Masthan-CA-1-test`](https://github.com/Sudeeparyan/ai-email-classification-Sudeep-Masthan-CA-1-test) | 2026-03 | Python | 119 KB | Test copy of the email classification assignment | — | archive (duplicate) |
| [`ai-email-classification-Sudeep-Masthan-CA-1-test-2`](https://github.com/Sudeeparyan/ai-email-classification-Sudeep-Masthan-CA-1-test-2) | 2026-03 | Python | 96 KB | Test copy of the email classification assignment | — | archive (duplicate) |
| [`Masthan`](https://github.com/Sudeeparyan/Masthan) | 2026-05 | Python | 34.0 MB | Peer MSc project: medical chatbot + literature analysis + report | — | NCI spire (annex) |
| [`Mukesh`](https://github.com/Sudeeparyan/Mukesh) | 2026-05 | Python | 11.4 MB | Peer MSc project: stock forecasting (notebook + Streamlit + IEEE report) | — | NCI spire (annex) |
| [`Prabha`](https://github.com/Sudeeparyan/Prabha) | 2026-05 | Python | 11.3 MB | Peer MSc project: thesis chatbot with LSTM | — | NCI spire (annex) |
| [`Prabha_Final`](https://github.com/Sudeeparyan/Prabha_Final) | 2026-05 | Python | 17.4 MB | Peer MSc project: final code | — | NCI spire (annex) |
| [`Pradeep`](https://github.com/Sudeeparyan/Pradeep) | 2026-03 | Jupyter Notebook | 1.3 MB | Peer MSc project: market-insight dissertation | — | NCI spire (annex) |
| [`Sudeep_Chatbot`](https://github.com/Sudeeparyan/Sudeep_Chatbot) | 2026-08 | — | 13.1 MB | Chatbot code from a peer project (README title `Masthan_new_code`) | — | NCI spire (annex) |
| [`Sudeep_Markdown`](https://github.com/Sudeeparyan/Sudeep_Markdown) | 2026-08 | — | 217 KB | Markdown notes for a peer final project | — | NCI spire (annex) |

### E. Engineering & hardware (Amrita B.Tech) (5)

| Repo | Created | Language | Size | What it is | Top feature to harvest | Place in the world |
|---|---|---|---:|---|---|---|
| [`Quadcopter`](https://github.com/Sudeeparyan/Quadcopter) | 2022-02 | — | 2.0 MB | First project: quadcopter build | 3D quadcopter exhibit | Amrita campus |
| [`Rover-`](https://github.com/Sudeeparyan/Rover-) | 2022-03 | — | 3.2 MB | Autonomous rover build | 3D rover exhibit | Amrita campus |
| [`hardware`](https://github.com/Sudeeparyan/hardware) | 2023-02 | Python | 1.1 MB | Hardware scripts (Python) | — | Amrita campus |
| [`sim`](https://github.com/Sudeeparyan/sim) | 2022-10 | — | 0 KB | Empty | — | archive (empty) |
| [`3d-car`](https://github.com/Sudeeparyan/3d-car) | 2026-09 | Python | 65.9 MB | Photo-matched 160 mm Mustang display model generated in Python from six photos, with painted previews and a print checklist | **Photos → 3D likeness pipeline you already built** (avatar precedent; print your avatar figurine) | Amrita campus · maker bench |

### F. Full-stack web era (2021–2024) (34)

| Repo | Created | Language | Size | What it is | Top feature to harvest | Place in the world |
|---|---|---|---:|---|---|---|
| [`S-cart`](https://github.com/Sudeeparyan/S-cart) | 2021-11 | HTML | 1.1 MB | Shopping cart ("project 2") | — | Career Odyssey · web era |
| [`ECOMMERCE`](https://github.com/Sudeeparyan/ECOMMERCE) | 2022-01 | JavaScript | 936 KB | E-commerce site | — | Career Odyssey · web era |
| [`SudeepCart`](https://github.com/Sudeeparyan/SudeepCart) | 2023-07 | JavaScript | 85.5 MB | React shopping cart | — | Career Odyssey · web era |
| [`S-Movies`](https://github.com/Sudeeparyan/S-Movies) | 2023-11 | HTML | 220 KB | Movie site (HTML / CSS) | — | Career Odyssey · web era |
| [`Zomato`](https://github.com/Sudeeparyan/Zomato) | 2022-03 | JavaScript | 7.8 MB | Zomato-style food app (React) | — | Career Odyssey · web era |
| [`zomatoreactapp`](https://github.com/Sudeeparyan/zomatoreactapp) | 2022-07 | JavaScript | 7.7 MB | Zomato-style React app | — | Career Odyssey · web era |
| [`Zomatoapi`](https://github.com/Sudeeparyan/Zomatoapi) | 2022-02 | JavaScript | 45 KB | API for the Zomato-style app (Node) | — | Career Odyssey · web era |
| [`reactapp`](https://github.com/Sudeeparyan/reactapp) | 2022-02 | JavaScript | 7.7 MB | Internship assignment (React) | — | Career Odyssey · web era |
| [`loginapi`](https://github.com/Sudeeparyan/loginapi) | 2022-02 | JavaScript | 508 KB | Login app (React) | — | Career Odyssey · web era |
| [`loginkey`](https://github.com/Sudeeparyan/loginkey) | 2022-01 | JavaScript | 11 KB | Login app | — | Career Odyssey · web era |
| [`nodeapi`](https://github.com/Sudeeparyan/nodeapi) | 2022-02 | — | 0 KB | Empty | — | archive (empty) |
| [`smato`](https://github.com/Sudeeparyan/smato) | 2022-07 | JavaScript | 12 KB | Node API | — | Career Odyssey · web era |
| [`smatonodeapi`](https://github.com/Sudeeparyan/smatonodeapi) | 2022-07 | JavaScript | 9 KB | Node API | — | Career Odyssey · web era |
| [`HackStartPrototype`](https://github.com/Sudeeparyan/HackStartPrototype) | 2022-02 | — | 1.3 MB | Hackathon prototype | — | Career Odyssey · web era |
| [`HotelBooking`](https://github.com/Sudeeparyan/HotelBooking) | 2024-04 | JavaScript | 310 KB | Hotel booking app | — | Career Odyssey · web era |
| [`Hooks`](https://github.com/Sudeeparyan/Hooks) | 2023-04 | JavaScript | 182 KB | React hooks practice | — | Career Odyssey · web era |
| [`React`](https://github.com/Sudeeparyan/React) | 2023-04 | JavaScript | 183 KB | React practice | — | Career Odyssey · web era |
| [`js2`](https://github.com/Sudeeparyan/js2) | 2023-02 | JavaScript | 2.1 MB | JavaScript practice | — | Career Odyssey · web era |
| [`Bootstrap`](https://github.com/Sudeeparyan/Bootstrap) | 2022-09 | HTML | 8 KB | Bootstrap practice | — | Career Odyssey · web era |
| [`planner`](https://github.com/Sudeeparyan/planner) | 2023-03 | EJS | 919 KB | Planner app (EJS) | — | Career Odyssey · web era |
| [`Planner_drag-and-drop`](https://github.com/Sudeeparyan/Planner_drag-and-drop) | 2023-03 | JavaScript | 921 KB | Planner with drag and drop | — | Career Odyssey · web era |
| [`Planner_final`](https://github.com/Sudeeparyan/Planner_final) | 2023-03 | JavaScript | 924 KB | Planner, final version | — | Career Odyssey · web era |
| [`WeatherApp`](https://github.com/Sudeeparyan/WeatherApp) | 2023-03 | — | 0 KB | Empty | — | archive (empty) |
| [`WeatherApp.github.io`](https://github.com/Sudeeparyan/WeatherApp.github.io) | 2023-03 | JavaScript | 2.0 MB | Weather app | — | Career Odyssey · web era |
| [`weather_report`](https://github.com/Sudeeparyan/weather_report) | 2023-01 | JavaScript | 45 KB | Weather report | — | Career Odyssey · web era |
| [`Data_Visualization`](https://github.com/Sudeeparyan/Data_Visualization) | 2024-10 | JavaScript | 54.3 MB | Data-visualization app (client / server, Docker) | — | Career Odyssey · web era |
| [`MLOps_Data_Visualization`](https://github.com/Sudeeparyan/MLOps_Data_Visualization) | 2024-10 | JavaScript | 2.6 MB | DevOps data-visualization | — | Career Odyssey · web era |
| [`DV`](https://github.com/Sudeeparyan/DV) | 2023-08 | JavaScript | 54.1 MB | React + Vite template | — | Career Odyssey · web era |
| [`Sustainify`](https://github.com/Sudeeparyan/Sustainify) | 2026-05 | JavaScript | 2.2 MB | Eircode-based sustainability React app with an **AI-readable project guide** documenting every file and data flow | AI-readable project guide: every repo lab gets one | Career Odyssey · web era |
| [`Resturant-idea`](https://github.com/Sudeeparyan/Resturant-idea) | 2026-05 | JavaScript | 69 KB | Coffee-shop QR menu: owner dashboard + customer QR view (Flask) | — | Career Odyssey · web era |
| [`durga`](https://github.com/Sudeeparyan/durga) | 2026-01 | TypeScript | 20 KB | Small website (TypeScript) | — | Career Odyssey · web era |
| [`dileep`](https://github.com/Sudeeparyan/dileep) | 2025-06 | — | 69 KB | Small website | — | Career Odyssey · web era |
| [`Bank_service`](https://github.com/Sudeeparyan/Bank_service) | 2023-05 | — | 43 KB | Python workshop examples (Poetry, May 2023) | — | Career Odyssey · web era |
| [`automation`](https://github.com/Sudeeparyan/automation) | 2025-01 | Python | 7 KB | Tiny scheduled script | — | archive |

### G. Learning, DSA & CS (9)

| Repo | Created | Language | Size | What it is | Top feature to harvest | Place in the world |
|---|---|---|---:|---|---|---|
| ★ [`DSA`](https://github.com/Sudeeparyan/DSA) | 2026-11 | Python | 1.7 MB | NeetCode 150 study site: each problem as question → idea → **3D walkthrough of the real solution, one line at a time**; Python computes, the site only draws JSON; deployed on Vercel | Code Realm portal + "compute once, replay anywhere" pattern | Skill Forge · Code Realm |
| [`Neetcode150`](https://github.com/Sudeeparyan/Neetcode150) | 2026-01 | Python | 128 KB | NeetCode 150 solutions by topic (Python) | Problem bank for the Code Realm | Skill Forge |
| [`PythonLearning`](https://github.com/Sudeeparyan/PythonLearning) | 2024-11 | — | 108 KB | Python learning notes | — | Skill Forge |
| [`pytohnAssignments`](https://github.com/Sudeeparyan/pytohnAssignments) | 2025-01 | Python | 35.9 MB | Python course: 20+ assignments and two milestone projects | — | Skill Forge |
| [`Stencil_learnings`](https://github.com/Sudeeparyan/Stencil_learnings) | 2024-10 | TypeScript | 283 KB | Stencil web-components starter | — | Skill Forge |
| [`DevOps_learning`](https://github.com/Sudeeparyan/DevOps_learning) | 2024-10 | — | 6.2 MB | DevOps tutorial-series notes | — | Skill Forge |
| [`AI_Assignments`](https://github.com/Sudeeparyan/AI_Assignments) | 2025-01 | — | 0 KB | Empty | — | archive (empty) |
| [`AI_Learnings_HandsOn`](https://github.com/Sudeeparyan/AI_Learnings_HandsOn) | 2024-09 | — | 0 KB | Empty | — | archive (empty) |
| [`Personal_PPT`](https://github.com/Sudeeparyan/Personal_PPT) | 2025-07 | — | 143.1 MB | Presentation files (~146 MB) | — | archive |

## 4. Your 122 Forks (the repositories you picked as top references; 124 since `claude-watch` and `brag` were forked after the snapshot)

Upstream, stars and licence come from the upstream repository on 2026-11-28. **Verdict:** *Vendor* = copied into `vendor/`; *Adopt* = run as a dependency or local service; *Copy skills* = selected skill files into `.agents/` with credit; *Pattern* = re-implement the idea, copy no code; *Tool* = install and use, nothing copied; *Learn* = Skill Forge library shelf; *Skip* = no role here.

### 1. Must-vendor core (2)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`OpenJarvis`](https://github.com/Sudeeparyan/OpenJarvis) | [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis) | 19,232 | Apache-2.0 | Local-first personal-AI stack: agents, memory, scheduler, speech, MCP, evals, traces, skill optimisation from trace history | **Vendor** | Jarvis backend spine (`SDT-JRV-*`) |
| [`billion-context`](https://github.com/Sudeeparyan/billion-context) | [ranxianglei/billion-context](https://github.com/ranxianglei/billion-context) | 8,637 | MIT (LICENSE file) | Context-compression plugin: `compress`, `decompress`, `search_context`, `acp_status`; month-long sessions in a 100K window | **Vendor** | Dev desks + Jarvis lifetime thread (`SDT-RES-002`) |

### 2. Game dev, 3D & embodied agents (9)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`Claude-Code-Game-Studios`](https://github.com/Sudeeparyan/Claude-Code-Game-Studios) | [Donchitos/Claude-Code-Game-Studios](https://github.com/Donchitos/Claude-Code-Game-Studios) | 41,254 | MIT | Idea → questions → one-page `game-brief.md` → playable browser build → grow / `/cut` / polish; 49 studio agents, 75 skills | Pattern | Zone briefs, playtest reviews, `/cut` before each milestone |
| [`awesome-gamedev-agent-skills`](https://github.com/Sudeeparyan/awesome-gamedev-agent-skills) | [gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) | 11,839 | Apache-2.0 | 79 engine-checked game-dev skills + router (three.js, Godot, Unity…); asset workflow that locks a visual target and normalises outputs | **Copy skills** (Apache-2.0) | `.agents/skills/gamedev-threejs/` (`SDT-RES-004`) |
| [`GameFactory-3A`](https://github.com/Sudeeparyan/GameFactory-3A) | [OpenDCAI/GameFactory-3A](https://github.com/OpenDCAI/GameFactory-3A) | 1,431 | Apache-2.0 | Requirement → assets + engine code; image, 3D, motion (Puppeteer rigging + MoMask), audio and CG video; three.js / Blender / UE5 / Unity / Godot adapters | Pattern + selective copy (Apache-2.0) | Robot rigging & motion (`SDT-BLD-001`, `SDT-BLD-003`) |
| [`blender-skills`](https://github.com/Sudeeparyan/blender-skills) | [kevinbadi/blender-skills](https://github.com/kevinbadi/blender-skills) | 407 | none (no LICENSE file) | Your fork is **kevinbadi/blender-skills** (no licence): `image-to-3d`, `multi-image-to-3d` (1–4 photos → model via Meshy), turntable / crane / dolly camera moves, Mixamo retargeting | Pattern only (no licence) | Avatar likeness option D (`SDT-RES-005`), showcase camera moves |
| [`godot-mcp`](https://github.com/Sudeeparyan/godot-mcp) | [Coding-Solo/godot-mcp](https://github.com/Coding-Solo/godot-mcp) | 6,801 | MIT | MCP server that launches / runs Godot and captures debug output | Keep in reserve | Only if a Godot edition is ever made |
| [`the-delegation`](https://github.com/Sudeeparyan/the-delegation) | [arturitu/the-delegation](https://github.com/arturitu/the-delegation) | 739 | MIT code; assets separate | No-code **3D office where agent teams work**: React Flow team editor, 6 team templates, per-agent model, cost & token tracking, PR-style HITL approvals | **Pattern** (code MIT, assets separate) | Agent Office floor + robot delegation (`SDT-WLD-007`) |
| [`Audio2Face-3D`](https://github.com/Sudeeparyan/Audio2Face-3D) | [NVIDIA/Audio2Face-3D](https://github.com/NVIDIA/Audio2Face-3D) | 588 | per component | Audio → 3D facial animation (lip-sync, emotion) SDK, models, UE5 / Maya plugins | Research (licence per component) | Avatar lip-sync option (`SDT-RES-008`) |
| [`alpamayo`](https://github.com/Sudeeparyan/alpamayo) | [NVlabs/alpamayo](https://github.com/NVlabs/alpamayo) | 2,078 | Apache-2.0 | Open 10B reasoning VLA model for autonomous driving | Learn | NCI spire research shelf |
| [`waymo-open-dataset`](https://github.com/Sudeeparyan/waymo-open-dataset) | [waymo-research/waymo-open-dataset](https://github.com/waymo-research/waymo-open-dataset) | 3,441 | unclear | Waymo Open Dataset tools | Learn | NCI spire research shelf |

### 3. Agent orchestration, harnesses & self-improvement (25)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`timon`](https://github.com/Sudeeparyan/timon) | [ai-timon/timon](https://github.com/ai-timon/timon) | 801 | AGPL-3.0 | Agent team on your CLI subscriptions: orchestrator / coder / reviewer / merger, per-agent memory, resumable missions, **quota fallback** between backends, phone / Telegram access | **External tool only** (AGPL-3.0) | Router failover & workforce ideas (`SDT-OPS-007`) |
| [`paperclip`](https://github.com/Sudeeparyan/paperclip) | [paperclipai/paperclip](https://github.com/paperclipai/paperclip) | 117,698 | MIT | Agents as a company: org charts, goals, **budgets**, approvals, heartbeats, skills manager, run from your phone | Pattern (MIT) | Workforce HUD + budgets (`SDT-UI-005`, `SDT-JRV-007`) |
| [`ruflo`](https://github.com/Sudeeparyan/ruflo) | [ruvnet/ruflo](https://github.com/ruvnet/ruflo) | 82,573 | MIT | Swarm harness for Claude Code: agents, hooks, memory, MCP server, Mission Control, federation that strips PII before sending work | Pattern | Swarm hand-offs, PII-strip rule for any outbound task |
| [`harness2`](https://github.com/Sudeeparyan/harness2) | [google-research/harness2](https://github.com/google-research/harness2) | 25,498 | Apache-2.0 | Recursive harness optimisation with fixed weights: Propose → Probe → Compose per task + a persistent improvement harness of lessons | **Adopt** (Apache-2.0) | Self-improvement loop (`SDT-JRV-008`) |
| [`agent-lightning-reinforcement-`](https://github.com/Sudeeparyan/agent-lightning-reinforcement-) | [microsoft/agent-lightning](https://github.com/microsoft/agent-lightning) | 19,010 | MIT | ~3,500-line agentic RL trainer that works with real agent harnesses unchanged (GRPO examples) | Research | Later: train Jarvis policies on traces (`SDT-RES-009`) |
| [`OpenSpace`](https://github.com/Sudeeparyan/OpenSpace) | [HKUDS/AgentPilot](https://github.com/HKUDS/AgentPilot) | 8,146 | MIT | Upstream renamed **HKUDS/AgentPilot**: a small 9B strategy model tells a big model what to try next, learns from each trial, knows when to stop | Research | Next-move strategist for the improvement loop (`SDT-RES-009`) |
| [`AgentHarness`](https://github.com/Sudeeparyan/AgentHarness) | [ApodexAI/AgentHarness](https://github.com/ApodexAI/AgentHarness) | 465 | Apache-2.0 | Evaluation harness for deep-research benchmarks (isolated runs, kill and rerun per sample) | Pattern | Eval runner hygiene (`SDT-GEN-001`) |
| [`MetaGPT`](https://github.com/Sudeeparyan/MetaGPT) | [FoundationAgents/MetaGPT](https://github.com/FoundationAgents/MetaGPT) | 71,511 | MIT | Multi-agent "software company" with roles and SOPs | Learn | Background for robot roles |
| [`agency-agents`](https://github.com/Sudeeparyan/agency-agents) | [msitarzewski/agency-agents](https://github.com/msitarzewski/agency-agents) | 170,756 | MIT | Large roster of specialist agents, each with personality, process and deliverables | Pattern (MIT) | Specialist robot personas (`SDT-JRV-007`) |
| [`everything-claude-code`](https://github.com/Sudeeparyan/everything-claude-code) | [affaan-m/ECC](https://github.com/affaan-m/ECC) | 312,116 | MIT | Upstream **affaan-m/ECC**: harness tuning: skills, instincts, memory, security (AgentShield), research-first development | Pattern | Dev-desk hygiene, security scan ideas |
| [`gstack`](https://github.com/Sudeeparyan/gstack) | [garrytan/gstack](https://github.com/garrytan/gstack) | 142,848 | MIT | Virtual team via slash commands: CEO / eng-manager / designer / reviewer / QA (real browser) / security (OWASP + STRIDE) / release | **Copy skills** (MIT) | Milestone reviews, `/qa`, security review of Privacy World |
| [`claude-code-templates`](https://github.com/Sudeeparyan/claude-code-templates) | [davila7/claude-code-templates](https://github.com/davila7/claude-code-templates) | 34,247 | MIT | Catalogue + CLI for Claude Code agents, commands, skills, hooks, MCPs | Tool | Fast desk setup |
| [`claw-code-parity`](https://github.com/Sudeeparyan/claw-code-parity) | [ultraworkers/claw-code-parity](https://github.com/ultraworkers/claw-code-parity) | 6,573 | none | Rust port work of claw-code | Skip | — |
| [`opencode`](https://github.com/Sudeeparyan/opencode) | [opencode-ai/opencode](https://github.com/opencode-ai/opencode) | 13,942 | MIT | Terminal AI coding agent (Go) | Keep in reserve | Possible 4th worker CLI |
| [`CLI-Anything`](https://github.com/Sudeeparyan/CLI-Anything) | [HKUDS/CLI-Anything](https://github.com/HKUDS/CLI-Anything) | 67,222 | Apache-2.0 | Generates agent-usable CLIs for any software; CLI-Hub registry | Tool (Apache-2.0) | Give Jarvis CLIs for desktop apps it must drive |
| [`pluginart`](https://github.com/Sudeeparyan/pluginart) | [dlahoza/pluginart](https://github.com/dlahoza/pluginart) | 2 | MIT | Language-agnostic plugin system (Go) | Skip | — |
| [`spec-kit`](https://github.com/Sudeeparyan/spec-kit) | [github/spec-kit](https://github.com/github/spec-kit) | 152,503 | MIT | Spec-driven development, bug-fix and idea-assessment processes for coding agents | Pattern | Brief template for `docs/plans/briefs/` |
| [`rea`](https://github.com/Sudeeparyan/rea) | [morluto/rea](https://github.com/morluto/rea) | 481,640 | MIT | Reverse-engineer apps and binaries with agents | Skip | — |
| [`claude-code-settings`](https://github.com/Sudeeparyan/claude-code-settings) | [feiskyer/claude-code-settings](https://github.com/feiskyer/claude-code-settings) | 1,689 | MIT | Curated skills, sub-agents, config templates | Reference | Desk setup |
| [`commands`](https://github.com/Sudeeparyan/commands) | [wshobson/commands](https://github.com/wshobson/commands) | 2,644 | MIT | Archived original Claude Code slash commands | Skip | — |
| [`llm-council`](https://github.com/Sudeeparyan/llm-council) | [karpathy/llm-council](https://github.com/karpathy/llm-council) | 27,075 | none (no LICENSE file) | Several LLMs answer, review and rank each other, a chairman writes the final answer (no licence) | **Pattern** | Council mode for simulations (`SDT-SIM-003`) |
| [`agent2agent`](https://github.com/Sudeeparyan/agent2agent) | [bhancockio/agent2agent](https://github.com/bhancockio/agent2agent) | 132 | none | A2A protocol examples | Learn | Skill Forge (A2A star) |
| [`adk-samples`](https://github.com/Sudeeparyan/adk-samples) | [google/adk-recipes](https://github.com/google/adk-recipes) | 10,701 | Apache-2.0 | Upstream **google/adk-recipes**: ADK agent recipes and patterns | Learn | Your TRACE / ICARE stack |
| [`agent-development-kit-crash-course`](https://github.com/Sudeeparyan/agent-development-kit-crash-course) | [bhancockio/agent-development-kit-crash-course](https://github.com/bhancockio/agent-development-kit-crash-course) | 906 | none | ADK crash course | Learn | Skill Forge |
| [`adk-mcp-tutorial`](https://github.com/Sudeeparyan/adk-mcp-tutorial) | [bhancockio/adk-mcp-tutorial](https://github.com/bhancockio/adk-mcp-tutorial) | 90 | none | ADK + MCP tutorial | Learn | Skill Forge |

### 4. Skill libraries & agent rules (12)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`skills`](https://github.com/Sudeeparyan/skills) | [mattpocock/skills](https://github.com/mattpocock/skills) | 334,502 | MIT | mattpocock: small composable engineering skills (`/grill-me`, `/to-spec`, `/tdd`, `/triage`, `/retro`) | **Copy skills** (MIT) | `.agents/skills/engineering-core/`; `/retro` in the Friday loop |
| [`agent-rules-books`](https://github.com/Sudeeparyan/agent-rules-books) | [mattpocock/agent-rules-books](https://github.com/mattpocock/agent-rules-books) | 613 | MIT | AGENTS.md rule sets distilled from Clean Code, DDD, DDIA, Refactoring… in mini / nano / full sizes | **Copy** (MIT) | Rules for worker desks (nano size saves context) |
| [`Ai-Claude-skills`](https://github.com/Sudeeparyan/Ai-Claude-skills) | [anthropics/skills](https://github.com/anthropics/skills) | 201,707 | none | Upstream **anthropics/skills**: official Agent Skills (licence per skill) | Copy per-skill licence | Docs / PDF / XLSX skills for Jarvis |
| [`antigravity-awesome-skills`](https://github.com/Sudeeparyan/antigravity-awesome-skills) | [sickn33/agentic-awesome-skills](https://github.com/sickn33/agentic-awesome-skills) | 50,471 | MIT | Upstream **sickn33/agentic-awesome-skills**: 3,000+ skills + local catalogue search | Reference | Skill discovery |
| [`awesome-agent-skills`](https://github.com/Sudeeparyan/awesome-agent-skills) | [VoltAgent/awesome-agent-skills](https://github.com/VoltAgent/awesome-agent-skills) | 37,602 | MIT | 1,000+ curated skills | Reference | Skill discovery |
| [`awesome-claude-skills`](https://github.com/Sudeeparyan/awesome-claude-skills) | [travisvn/awesome-claude-skills](https://github.com/travisvn/awesome-claude-skills) | 15,960 | none | Curated Claude skills list | Reference | Skill discovery |
| [`awesome-claude-code`](https://github.com/Sudeeparyan/awesome-claude-code) | [hesreallyhim/awesome-claude-code](https://github.com/hesreallyhim/awesome-claude-code) | 58,967 | unclear | Curated Claude Code resources | Reference | — |
| [`awesome-claude`](https://github.com/Sudeeparyan/awesome-claude) | [webfuse-com/awesome-claude](https://github.com/webfuse-com/awesome-claude) | 1,732 | CC0-1.0 | Curated Claude resources (CC0) | Reference | — |
| [`claude-code-best-practice`](https://github.com/Sudeeparyan/claude-code-best-practice) | [shanraisshan/claude-code-best-practice](https://github.com/shanraisshan/claude-code-best-practice) | 69,475 | MIT | Agentic-engineering practice guide | Reference | — |
| [`claude-code-system-prompts`](https://github.com/Sudeeparyan/claude-code-system-prompts) | [Piebald-AI/claude-code-system-prompts](https://github.com/Piebald-AI/claude-code-system-prompts) | 13,246 | MIT | Claude Code system and sub-agent prompts | Reference | Prompt design for Jarvis agents |
| [`system-prompts-and-models-of-ai-tools`](https://github.com/Sudeeparyan/system-prompts-and-models-of-ai-tools) | [x1xhlol/system-prompts-and-models-of-ai-tools](https://github.com/x1xhlol/system-prompts-and-models-of-ai-tools) | 144,902 | GPL-3.0 | System prompts of many AI tools (GPL-3.0) | Reference only | — |
| [`modern-web-guidance`](https://github.com/Sudeeparyan/modern-web-guidance) | [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) | 27,210 | Apache-2.0 | Chrome team skills: modern web APIs, performance, accessibility, legacy-pattern scan | **Copy skill** (Apache-2.0) | HUD + 2D route quality (`SDT-UI-006`) |

### 5. Design & UI taste (8)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`open-design`](https://github.com/Sudeeparyan/open-design) | [nexu-io/open-design](https://github.com/nexu-io/open-design) | 109,953 | Apache-2.0 | Local-first AI design workspace: prototypes, decks, motion; refactors a repo to a `DESIGN.md` | Tool (Apache-2.0) | HUD design system draft |
| [`taste-skill`](https://github.com/Sudeeparyan/taste-skill) | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | 122,483 | MIT | Art direction + reference images + browser check instead of generic AI pages | Copy skill (MIT) | HUD / 2D route look |
| [`impeccable`](https://github.com/Sudeeparyan/impeccable) | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | 118,282 | Apache-2.0 | Design vocabulary (`polish`, `bolder`, `critique`, `audit`) + 62-rule deterministic slop detector, runs in CI | **Use detector in CI** (Apache-2.0) | `SDT-UI-006` |
| [`hallmark`](https://github.com/Sudeeparyan/hallmark) | [Nutlope/hallmark](https://github.com/Nutlope/hallmark) | 62,281 | MIT | Anti-slop page builder with 50 material themes, linted in a real browser | Pattern (MIT) | 2D `/portfolio` theme |
| [`awesome-design-md`](https://github.com/Sudeeparyan/awesome-design-md) | [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) | 129,517 | MIT | `DESIGN.md` files of known brands for agents to follow | Reference | Write our own `DESIGN.md` |
| [`skill`](https://github.com/Sudeeparyan/skill) | [emilkowalski/skills](https://github.com/emilkowalski/skills) | 60,724 | MIT | Upstream **emilkowalski/skills**: animation and design-engineering skills (curves, durations, review) | Copy skill (MIT) | HUD motion rules |
| [`pretext`](https://github.com/Sudeeparyan/pretext) | [chenglou/pretext](https://github.com/chenglou/pretext) | 51,112 | MIT (LICENSE file) | Text measurement and layout without the DOM (Canvas / SVG) | **Use library** (MIT) | Crisp 3D labels / holo-text layout |
| [`responsive-portfolio-website-chris`](https://github.com/Sudeeparyan/responsive-portfolio-website-chris) | [bedimcode/responsive-portfolio-website-chris](https://github.com/bedimcode/responsive-portfolio-website-chris) | 215 | none | HTML / CSS portfolio template | Skip | — |

### 6. Voice, sound & video (10 + 2 forked after the snapshot)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`voicebox`](https://github.com/Sudeeparyan/voicebox) | [jamiepine/voicebox](https://github.com/jamiepine/voicebox) | 61,434 | MIT | Local voice studio: 8 TTS engines, zero-shot **voice cloning**, 23 languages, emotion tags, dictation, API | **Adopt as local service** (MIT) | Twin / Jarvis voices (`SDT-RES-008`, `SDT-JRV-005`) |
| [`personaplex-voice-agent`](https://github.com/Sudeeparyan/personaplex-voice-agent) | [NVIDIA/personaplex](https://github.com/NVIDIA/personaplex) | 12,370 | MIT code; model licence separate | Upstream **NVIDIA/personaplex**: real-time full-duplex speech-to-speech with persona prompts (code MIT; model licence separate) | Research | Live talk with Jarvis (`SDT-RES-008`) |
| [`FluidVoice`](https://github.com/Sudeeparyan/FluidVoice) | [altic-dev/FluidVoice](https://github.com/altic-dev/FluidVoice) | 13,342 | GPL-3.0 | On-device dictation app (GPL-3.0, macOS first) | Reference only | — |
| [`earshot`](https://github.com/Sudeeparyan/earshot) | [Leonxlnx/earshot](https://github.com/Leonxlnx/earshot) | 5,962 | MIT | Sound effects made in code: 922 designs, recipes from recorded parts, listening model, MCP server | **Adopt as tool** (MIT) | Game sound pack (`SDT-GEN-003`) |
| [`claude-code-video-toolkit`](https://github.com/Sudeeparyan/claude-code-video-toolkit) | [digitalsamba/claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) | 2,813 | MIT | Script → voice → visuals → render with Remotion; templates for demos, sprint reviews, Shorts; Blender 3D presenters | Tool (MIT) | Devlogs + launch video (`SDT-GEN-002`) |
| [`lemo-opuscar`](https://github.com/Sudeeparyan/lemo-opuscar) | [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) | 22,196 | own terms (REUSE) | 99 film styles in code for Claude (own licence; check REUSE file) | Tool, check licence | Cinematic trailer styles |
| [`awesome-claude-video-skills`](https://github.com/Sudeeparyan/awesome-claude-video-skills) | [zhuyansen/awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills) | 2,929 | unclear | Graded list of video-making skills (HyperFrames, Remotion, avatars) | Reference | Pick video tools |
| [`video-editing-skill`](https://github.com/Sudeeparyan/video-editing-skill) | [social-media-skills/video-editing-skill](https://github.com/social-media-skills/video-editing-skill) | 15 | MIT | Edits talking-head video: transcript, cut silences and retakes | Tool (MIT) | Devlog editing |
| [`youtube-agent-skill`](https://github.com/Sudeeparyan/youtube-agent-skill) | [Jakeschincariol/youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) | 7,845 | MIT | 11 YouTube skills: hook-scored scripts, title + thumbnail pairing lint, retention reader, EDL, Shorts finder | **Copy skills** (MIT) | `SDT-GEN-002` |
| [`claude-watch`](https://github.com/Sudeeparyan/claude-watch) *(forked 2026-11-28, after the snapshot)* | [taoufik123-collab/claude-watch](https://github.com/taoufik123-collab/claude-watch) | 1,241 | MIT | Claude watches a video: scene-change frames, captions-first transcript, 0–10 s hook microscope, pacing metrics, vault-ready report | **Copy skills** (MIT) | `/watch` + Video Memory ([14](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md), `SDT-OPS-008`, `SDT-JRV-011`) |
| [`brag`](https://github.com/Sudeeparyan/brag) *(forked 2026-11-28, after the snapshot)* | [latent-spaces/brag](https://github.com/latent-spaces/brag) | 22,798 | MIT (bundled music CC BY 4.0) | One-command 15–25 s launch video from a project's real code; `/brag-slim` needs no extra tools | **Copy skills** (MIT; music not copied) | Brag Studio ([14](14-VIDEO-MEMORY-AND-BRAG-STUDIO.md), `SDT-OPS-008`, `SDT-GEN-004`) |
| [`watermarks-remover`](https://github.com/Sudeeparyan/watermarks-remover) | [guillaumemeyer/watermarks-remover](https://github.com/guillaumemeyer/watermarks-remover) | 29,020 | MIT | Strips AI watermarks from your own content | Skip | — |

### 7. Knowledge ingestion, research & code intelligence (11)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`markitdown`](https://github.com/Sudeeparyan/markitdown) | [microsoft/markitdown](https://github.com/microsoft/markitdown) | 198,813 | MIT | Files and office documents → Markdown (PDF, DOCX, PPTX, XLSX, images with captions, audio transcripts, ZIP) | **Adopt** (MIT) | Jarvis ingest converters (`SDT-JRV-006`) |
| [`Unlimited-OCR`](https://github.com/Sudeeparyan/Unlimited-OCR) | [baidu/Unlimited-OCR](https://github.com/baidu/Unlimited-OCR) | 32,911 | MIT | Long-document OCR model (v2), Transformers / SGLang | Research | Scanned-document fallback (`SDT-JRV-006`) |
| [`code-review-graph`](https://github.com/Sudeeparyan/code-review-graph) | [tirth8205/code-review-graph](https://github.com/tirth8205/code-review-graph) | 32,968 | MIT | Tree-sitter code graph in one SQLite file, incremental updates, blast-radius analysis, MCP server | **Adopt** (MIT) | Lite Lab graphs for every repo (`SDT-RES-007`, `SDT-REPO-002`) |
| [`GitNexus`](https://github.com/Sudeeparyan/GitNexus) | [abhigyanpatwari/GitNexus](https://github.com/abhigyanpatwari/GitNexus) | 48,945 | PolyForm Noncommercial | Code knowledge graph (symbols, calls, flows) + web graph explorer, multi-repo | **Tool only** (PolyForm Noncommercial) | Compare in `SDT-RES-007`; never vendor |
| [`firecrawl`](https://github.com/Sudeeparyan/firecrawl) | [firecrawl/firecrawl](https://github.com/firecrawl/firecrawl) | 211,969 | AGPL-3.0 | Web search / scrape API for agents (AGPL-3.0) | External service only | Research robot, optional |
| [`last30days-skill`](https://github.com/Sudeeparyan/last30days-skill) | [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill) | 76,581 | MIT | Researches a topic across Reddit, X, YouTube, HN, Polymarket, web; scored, quoted summary | Copy skill (MIT) | Research Radar robot (`SDT-JRV-007`) |
| [`tinyfish-cookbook`](https://github.com/Sudeeparyan/tinyfish-cookbook) | [tinyfish-io/tinyfish-cookbook](https://github.com/tinyfish-io/tinyfish-cookbook) | 2,337 | MIT | Web-agent sample apps | Reference | — |
| [`MCP-servers`](https://github.com/Sudeeparyan/MCP-servers) | [modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers) | 92,309 | MIT → Apache-2.0 | Reference MCP servers (filesystem, git, fetch, memory…); MIT → Apache-2.0 transition | **Use servers** | Jarvis tool belt (`SDT-JRV-007`) |
| [`public-apis`](https://github.com/Sudeeparyan/public-apis) | [public-apis/public-apis](https://github.com/public-apis/public-apis) | 501,871 | MIT | List of free public APIs | Reference | — |
| [`free-llm-api-resources`](https://github.com/Sudeeparyan/free-llm-api-resources) | [jtig37/free-llm-api-resources](https://github.com/jtig37/free-llm-api-resources) | 207 | none | List of free LLM API tiers | Reference | Tier-4 fallback options |
| [`awesome-n8n-templates`](https://github.com/Sudeeparyan/awesome-n8n-templates) | [enescingoz/awesome-n8n-templates](https://github.com/enescingoz/awesome-n8n-templates) | 26,610 | unclear | 280+ n8n automation templates | Reference | Possible connectors (Gmail, Calendar) |

### 8. Career, growth & business agents (6)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`ai-job-search`](https://github.com/Sudeeparyan/ai-job-search) | [ai-job-search-dev/ai-job-search](https://github.com/ai-job-search-dev/ai-job-search) | 73,797 | MIT | Claude Code job framework: evaluate postings, tailor CV, cover letters, interview prep | Pattern (MIT) | Career robot (`SDT-JRV-007`) |
| [`career-ops`](https://github.com/Sudeeparyan/career-ops) | [career-ops-hq/career-ops](https://github.com/career-ops-hq/career-ops) | 85,308 | MIT | Job agent that checks a posting is live, scores it 1–5 against your CV, drafts but **never sends**, names your skill gap after rejections | Pattern (MIT) | Career robot + skill-gap quests |
| [`dossier`](https://github.com/Sudeeparyan/dossier) | [AienTech/dossier](https://github.com/AienTech/dossier) | 5,535 | AGPL-3.0 | Self-hosted resume / cover-letter / application tracker that never invents experience (AGPL-3.0) | External tool only | — |
| [`linkedin-agent-skill`](https://github.com/Sudeeparyan/linkedin-agent-skill) | [Jakeschincariol/linkedin-agent-skill](https://github.com/Jakeschincariol/linkedin-agent-skill) | 4,051 | MIT | 11 LinkedIn skills incl. profile score and humanizer | Copy skills (MIT) | Content Studio robot |
| [`founder-skill`](https://github.com/Sudeeparyan/founder-skill) | [Jakeschincariol/founder-skill](https://github.com/Jakeschincariol/founder-skill) | 5,256 | MIT | 11 skills that test a business before launch: board, CFO, pricing, competitors, launch | Copy skills (MIT) | Founder Board in Future Horizon |
| [`day-trader-skill`](https://github.com/Sudeeparyan/day-trader-skill) | [Jakeschincariol/day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill) | 9,954 | MIT | 11 day-trading skills | Skip (high-risk domain) | — |

### 9. LLM training & fine-tuning (5)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`Soup`](https://github.com/Sudeeparyan/Soup) | [MakazhanAlpamys/Soup](https://github.com/MakazhanAlpamys/Soup) | 10,854 | Apache-2.0 | Fine-tune / post-train from one YAML; 8B on a 4 GB GPU; `soup serve` collects feedback for a continual-learning loop | **Research → adopt** | Persona LoRA for the Twin (`SDT-RES-009`) |
| [`nanochat`](https://github.com/Sudeeparyan/nanochat) | [karpathy/nanochat](https://github.com/karpathy/nanochat) | 60,964 | MIT | Minimal full-stack LLM training harness (tokeniser → pretrain → finetune → eval → chat) | Learn | Skill Forge (training star) |
| [`nanoGPT`](https://github.com/Sudeeparyan/nanoGPT) | [karpathy/nanoGPT](https://github.com/karpathy/nanoGPT) | 65,165 | MIT | Small GPT training / finetuning | Learn | Skill Forge |
| [`train-llm-from-scratch`](https://github.com/Sudeeparyan/train-llm-from-scratch) | [FareedKhan-dev/train-llm-from-scratch](https://github.com/FareedKhan-dev/train-llm-from-scratch) | 13,333 | MIT | LLM training walkthrough | Learn | Skill Forge |
| [`Hands-On-Large-Language-Models`](https://github.com/Sudeeparyan/Hands-On-Large-Language-Models) | [HandsOnLLM/Hands-On-Large-Language-Models](https://github.com/HandsOnLLM/Hands-On-Large-Language-Models) | 30,430 | Apache-2.0 | O'Reilly book code | Learn | Skill Forge |

### 10. Learning library (feeds Skill Forge quests) (34)

| Your fork | Upstream | ★ upstream | Licence | What it gives you | Verdict | Where in the Digital Twin |
|---|---|---:|---|---|---|---|
| [`build-your-own-x`](https://github.com/Sudeeparyan/build-your-own-x) | [codecrafters-io/build-your-own-x](https://github.com/codecrafters-io/build-your-own-x) | 566,108 | none | Master programming by recreating your favorite technologies from scratch. | Learn | Library shelf in Skill Forge |
| [`developer-roadmap`](https://github.com/Sudeeparyan/developer-roadmap) | [nilbuild/developer-roadmap](https://github.com/nilbuild/developer-roadmap) | 372,922 | unclear | Interactive roadmaps, guides and other educational content to help developers grow in their careers. | Learn | Library shelf in Skill Forge |
| [`Python`](https://github.com/Sudeeparyan/Python) | [TheAlgorithms/Python](https://github.com/TheAlgorithms/Python) | 226,522 | MIT | All Algorithms implemented in Python | Learn | Library shelf in Skill Forge |
| [`computer-science-end-to-end`](https://github.com/Sudeeparyan/computer-science-end-to-end) | [ossu/computer-science](https://github.com/ossu/computer-science) | 211,631 | MIT | 🎓 Path to a free self-taught education in Computer Science! | Learn | Library shelf in Skill Forge |
| [`awesome-llm-apps`](https://github.com/Sudeeparyan/awesome-llm-apps) | [Shubhamsaboo/awesome-llm-apps](https://github.com/Shubhamsaboo/awesome-llm-apps) | 146,001 | Apache-2.0 | 100+ AI Agents, Agent Skills and RAG Apps - Free and Open Source. | Learn | Library shelf in Skill Forge |
| [`app-ideas`](https://github.com/Sudeeparyan/app-ideas) | [florinpop17/app-ideas](https://github.com/florinpop17/app-ideas) | 98,763 | MIT | A Collection of application ideas which can be used to improve your coding skills. | Learn | Library shelf in Skill Forge |
| [`ML-For-Beginners`](https://github.com/Sudeeparyan/ML-For-Beginners) | [microsoft/ML-For-Beginners](https://github.com/microsoft/ML-For-Beginners) | 92,524 | MIT | 12 weeks, 26 lessons, 52 quizzes, classic Machine Learning for all | Learn | Library shelf in Skill Forge |
| [`ai-engineering-from-scratch`](https://github.com/Sudeeparyan/ai-engineering-from-scratch) | [rohitg00/ai-engineering-from-scratch](https://github.com/rohitg00/ai-engineering-from-scratch) | 80,951 | MIT | Learn AI Engineering! Learn it | Learn | Library shelf in Skill Forge |
| [`openai-cookbook`](https://github.com/Sudeeparyan/openai-cookbook) | [openai/openai-cookbook](https://github.com/openai/openai-cookbook) | 77,547 | MIT | Examples and guides for using the OpenAI API | Learn | Library shelf in Skill Forge |
| [`awesome-machine-learning`](https://github.com/Sudeeparyan/awesome-machine-learning) | [josephmisiti/awesome-machine-learning](https://github.com/josephmisiti/awesome-machine-learning) | 74,927 | unclear | A curated list of awesome Machine Learning frameworks, libraries and software. | Learn | Library shelf in Skill Forge |
| [`Made-With-ML`](https://github.com/Sudeeparyan/Made-With-ML) | [GokuMohandas/Made-With-ML](https://github.com/GokuMohandas/Made-With-ML) | 50,231 | MIT | Learn how to develop, deploy and iterate on production-grade ML applications. | Learn | Library shelf in Skill Forge |
| [`ai-engineering-hub`](https://github.com/Sudeeparyan/ai-engineering-hub) | [patchy631/ai-engineering-hub](https://github.com/patchy631/ai-engineering-hub) | 42,168 | MIT | In-depth tutorials on LLMs, RAGs and real-world AI agent applications. | Learn | Library shelf in Skill Forge |
| [`prompt-eng-interactive-tutorial`](https://github.com/Sudeeparyan/prompt-eng-interactive-tutorial) | [anthropics/prompt-eng-interactive-tutorial](https://github.com/anthropics/prompt-eng-interactive-tutorial) | 39,937 | none | Anthropic's Interactive Prompt Engineering Tutorial | Learn | Library shelf in Skill Forge |
| [`google-styleguide-production`](https://github.com/Sudeeparyan/google-styleguide-production) | [google/styleguide](https://github.com/google/styleguide) | 39,887 | unclear | Style guides for Google-originated open-source projects | Learn | Library shelf in Skill Forge |
| [`ML-From-Scratch`](https://github.com/Sudeeparyan/ML-From-Scratch) | [eriklindernoren/ML-From-Scratch](https://github.com/eriklindernoren/ML-From-Scratch) | 33,466 | MIT | Machine Learning From Scratch | Learn | Library shelf in Skill Forge |
| [`awesome-generative-ai-guide`](https://github.com/Sudeeparyan/awesome-generative-ai-guide) | [aishwaryanr/awesome-generative-ai-guide](https://github.com/aishwaryanr/awesome-generative-ai-guide) | 30,421 | MIT | A one stop repository for generative AI research updates, interview resources, notebooks and much more! | Learn | Library shelf in Skill Forge |
| [`awesome-datascience`](https://github.com/Sudeeparyan/awesome-datascience) | [academic/awesome-datascience](https://github.com/academic/awesome-datascience) | 30,379 | MIT | :memo: An awesome Data Science repository to learn and apply for real world problems. | Learn | Library shelf in Skill Forge |
| [`ML-cs249r_book`](https://github.com/Sudeeparyan/ML-cs249r_book) | [harvard-edge/cs249r_book](https://github.com/harvard-edge/cs249r_book) | 30,326 | unclear | Machine Learning Systems: Foundations, Scaling, Agentic AI, and Physical AI (Vols I–IV) • Harvard CS249r \| htt | Learn | Library shelf in Skill Forge |
| [`stanford-cs-229-machine-learning`](https://github.com/Sudeeparyan/stanford-cs-229-machine-learning) | [afshinea/stanford-cs-229-machine-learning](https://github.com/afshinea/stanford-cs-229-machine-learning) | 20,409 | MIT | VIP cheatsheets for Stanford's CS 229 Machine Learning | Learn | Library shelf in Skill Forge |
| [`ds-cheatsheets`](https://github.com/Sudeeparyan/ds-cheatsheets) | [FavioVazquez/ds-cheatsheets](https://github.com/FavioVazquez/ds-cheatsheets) | 16,389 | MIT | List of Data Science Cheatsheets to rule the world | Learn | Library shelf in Skill Forge |
| [`AI-Project-Gallery`](https://github.com/Sudeeparyan/AI-Project-Gallery) | [KalyanM45/AI-Project-Gallery](https://github.com/KalyanM45/AI-Project-Gallery) | 7,152 | none | This Repository Contain All the Artificial Intelligence Projects such as Machine Learning, Deep Learning and G | Learn | Library shelf in Skill Forge |
| [`stanford-cme-295-transformers-large-language-models`](https://github.com/Sudeeparyan/stanford-cme-295-transformers-large-language-models) | [afshinea/stanford-cme-295-transformers-large-language-models](https://github.com/afshinea/stanford-cme-295-transformers-large-language-models) | 5,183 | MIT | VIP cheatsheet for Stanford's CME 295 Transformers and Large Language Models | Learn | Library shelf in Skill Forge |
| [`DataScienceResources`](https://github.com/Sudeeparyan/DataScienceResources) | [jonathan-bower/DataScienceResources](https://github.com/jonathan-bower/DataScienceResources) | 4,227 | none | Open Source Data Science Resources. | Learn | Library shelf in Skill Forge |
| [`Strivers-A2Z-DSA-Sheet`](https://github.com/Sudeeparyan/Strivers-A2Z-DSA-Sheet) | [Codensity30/Strivers-A2Z-DSA-Sheet](https://github.com/Codensity30/Strivers-A2Z-DSA-Sheet) | 1,027 | none | Contains everything related to Stiver's A2Z sheet along with question, approach and code. | Learn | Library shelf in Skill Forge |
| [`RAG-Tutorials`](https://github.com/Sudeeparyan/RAG-Tutorials) | [krishnaik06/RAG-Tutorials](https://github.com/krishnaik06/RAG-Tutorials) | 522 | GPL-3.0 | Learning resource | Learn | Library shelf in Skill Forge |
| [`Pradeep-FNSPID_Financial_News_Dataset`](https://github.com/Sudeeparyan/Pradeep-FNSPID_Financial_News_Dataset) | [Zdong104/FNSPID_Financial_News_Dataset](https://github.com/Zdong104/FNSPID_Financial_News_Dataset) | 486 | unclear | FNSPID: A Comprehensive Financial News Dataset in Time Series | Learn | Library shelf in Skill Forge |
| [`Book-Agentic_Design_Patterns`](https://github.com/Sudeeparyan/Book-Agentic_Design_Patterns) | [AnkunHuang/Agentic_Design_Patterns](https://github.com/AnkunHuang/Agentic_Design_Patterns) | 245 | none | Agentic Design Patterns: A Hands-On Guide to Building Intelligent Systems by Antonio Gulli | Learn | Library shelf in Skill Forge |
| [`Agentic-LanggraphCrash-course`](https://github.com/Sudeeparyan/Agentic-LanggraphCrash-course) | [krishnaik06/Agentic-LanggraphCrash-course](https://github.com/krishnaik06/Agentic-LanggraphCrash-course) | 234 | GPL-3.0 | Learning resource | Learn | Library shelf in Skill Forge |
| [`Langchain-V1-Crash-Course`](https://github.com/Sudeeparyan/Langchain-V1-Crash-Course) | [krishnaik06/Langchain-V1-Crash-Course](https://github.com/krishnaik06/Langchain-V1-Crash-Course) | 197 | GPL-3.0 | Learning resource | Learn | Library shelf in Skill Forge |
| [`MCPSERVERLangchain`](https://github.com/Sudeeparyan/MCPSERVERLangchain) | [krishnaik06/MCPSERVERLangchain](https://github.com/krishnaik06/MCPSERVERLangchain) | 70 | GPL-3.0 | Learning resource | Learn | Library shelf in Skill Forge |
| [`pradeep-MarketInsight`](https://github.com/Sudeeparyan/pradeep-MarketInsight) | [KalyanM45/MarketInsight](https://github.com/KalyanM45/MarketInsight) | 53 | GPL-3.0 | This repository contains a comprehensive stock market analysis project that integrates historical data with re | Learn | Library shelf in Skill Forge |
| [`Strivers_A2Z_DSA-Python`](https://github.com/Sudeeparyan/Strivers_A2Z_DSA-Python) | [SatyamVyas04/Strivers_A2Z_DSA](https://github.com/SatyamVyas04/Strivers_A2Z_DSA) | 31 | MIT | Solutions to problems from Striver's A2Z DSA Course, covering essential DSA concepts with problems sourced fro | Learn | Library shelf in Skill Forge |
| [`Medical-Assisstant`](https://github.com/Sudeeparyan/Medical-Assisstant) | [KalyanM45/Medical-Assisstant](https://github.com/KalyanM45/Medical-Assisstant) | 19 | GPL-3.0 | The Medical Query Generator is a web application that leverages Google's GenerativeAI to generate detailed and | Learn | Library shelf in Skill Forge |
| [`Chatbot-Using-Langchain`](https://github.com/Sudeeparyan/Chatbot-Using-Langchain) | [KalyanM45/Chatbot-Using-Langchain](https://github.com/KalyanM45/Chatbot-Using-Langchain) | 13 | GPL-3.0 |  This Streamlit app, "LangChain ChatBot," invites users to input queries, utilizing the LangChain library and  | Learn | Library shelf in Skill Forge |

---

## 5. Hygiene and Security Findings (Owner Action List)

| # | Finding | Risk | Action | Task |
|---|---|---|---|---|
| H1 | **`ChatBot` has a committed `.env` file** (public repo). Its contents were not opened. | If it ever held a real API key, that key is public and must be treated as leaked. | Owner rotates any key that was in it, then deletes the file and purges it from history (or archives the repo). | `SDT-OWN-003` |
| H2 | No other public original was scanned for secrets yet. | Other keys may sit in notebooks or configs. | Read-only secret scan (gitleaks) over all 97 public originals; report only, the owner fixes. | `SDT-QA-005` |
| H3 | Duplicates: `API-design` = `accessibility-auditor`; two `ai-email-classification-…-test*` copies. | Clutter in the Archipelago. | Show as one island each with "earlier copy" moons, or archive on GitHub (owner's call). | `SDT-DATA-003` |
| H4 | Empty or title-only repos: `AI_Assignments`, `AI_Learnings_HandsOn`, `nodeapi`, `MCP_Chatbot_exmaples`, `WeatherApp`, `sim`. | Empty islands look broken. | Render as small "seed" rocks, or hide behind the `Original only` filter. | `SDT-DATA-003` |
| H5 | 32 originals have no README. | Lite Labs and the Twin have nothing to say about them. | Gemini drafts a README per flagship repo; owner approves before any push to those repos. | `SDT-RES-006` |
| H6 | Around 10 originals are peer MSc projects or carry another person's name in the repo name or README. | Showing other people's work or names publicly needs care (GDPR, courtesy). | Default: show them as anonymous "MSc support" moons around the NCI spire, no names in captions, until the owner says otherwise (`Q13`). | `SDT-DATA-003` |
| H7 | Several forks are **AGPL-3.0** (`timon`, `dossier`, `firecrawl`), **GPL-3.0** (`FluidVoice`, `system-prompts-and-models-of-ai-tools`, several tutorial repos), **PolyForm Noncommercial** (`GitNexus`), or have **no licence** (`llm-council`, `kevinbadi/blender-skills`). | Copying their code would put this app under their terms. | Verdicts in §4 are binding: *Pattern*, *Tool* or *External* only, no code copied ([AGENTS.md](../../AGENTS.md) R19, R24). | all |
| H8 | Your `blender-skills` fork comes from **kevinbadi/blender-skills** (photo-to-3D + camera moves, no licence). The repo you named, **arjun988/blender-skills** (94 skills, MIT, 5,268 ★), is a different project that you have not forked. | The plans pointed at one while you hold the other. | Use **arjun988** for skill files (MIT) and kevinbadi's **multi-image-to-3d** only as a pattern. | `SDT-RES-004`, `SDT-RES-005` |
| H9 | `UniFund-Cityupstart` (public) tracks `.claude/settings.local.json` and holds the owner's profile with an email address in `knowledgeBase.js`; two other repos contain Azure hostnames (found by RES-006) | Personal data and local tool settings in a public repo | Owner reviews and removes them if unwanted; the world never ships these files (privacy scan) | `SDT-OWN-003` |

---

## 6. The 12 Curated Flagship Labs (New Default for `Q3`)

Every public repo gets an auto-generated **Lite Lab** (its folders as districts, its files as nodes, its README as a hologram). Twelve repos also get a **curated lab**: a hand-built "machine room" where a visitor can run the system, flip a switch, break it and watch what happens. This follows the `AI_World` *machine* pattern: one pure, deterministic simulation produces an event list, and the 3D room only replays it ([ADR-012](10-ARCHITECTURE-DECISIONS.md)).

The earlier default list mixed tools you forked (`billion-context`), the world itself and folders with no runnable system. The list below picks the repos that **already contain a working system worth showing**:

| # | Repo | The machine visitors run in its lab | Switches they can flip |
|---:|---|---|---|
| 1 | `SecondBrain` | A note enters the inbox, gets filed by PARA, indexed, linked in the graph, then found by the librarian | Level 1–5 on/off; stale index |
| 2 | `DSW-Local-RAG` | Question → retriever → library → context tray → local model → answer → checker | Search off; stale library; 1 / 3 / 10 pages; checker off |
| 3 | `Sudeep_final_submission` | A PDF / Excel / PPT is converted to Markdown with a confidence score per file | Scanned PDF; image captions on/off; low-confidence gate |
| 4 | `TRACE` | Network anomaly → agent diagnoses → auto-remediates → verifies | Remediation on/off; provider Gemini vs Bedrock; human approval |
| 5 | `ICARE` | Principal agent → coordinators → child agents drive a scenario, every agent visible | Scenario switch; a child agent fails |
| 6 | `thesis-project` | Two LLM-driven cars **state their intentions**, then cross an intersection | Intention sharing on/off (baseline vs LLM); seed |
| 7 | `GRASP` | Autonomous-driving simulation with ADK agents | Agent on/off; traffic density |
| 8 | `UniFund-Cityupstart` | A personal agent levels up as more context and connectors are added | Connectors on/off; context amount |
| 9 | `accessibility-auditor` | Page → axe-core rules → GPT semantic layer → merged findings | LLM layer on/off (findings by source; the README's "~40% fewer false positives" is not implemented, RES-006) |
| 10 | `template-resume-automation` | Job posting → live-check → fit score → honest tailored CV → owner approves | Posting expired; weak fit; approval withheld |
| 11 | `DSA` | Any NeetCode problem replayed line by line in 3D (the **Code Realm** portal) | Problem picker; step speed |
| 12 | `AI_Academy` | Soliton AI Academy architecture walk-through (client ↔ server ↔ CI) | Request path; failure injection. **RES-006: too thin** (sample-data front end, 40-line server); recommended replacement `VisionIreland_DUB14` (Comic Audio Narrator) — owner decides in `Q3` |

**Honourable mentions** (Lite Lab plus a special exhibit, no machine): `3d-car` (printed-model turntable), `VisionIreland_DUB14` (comic narrated aloud), `AgentMarketPlace` (agent leaderboard), `Sustainify` (its AI-readable guide shown as a wall map), `sudeeparyan.github.io` (the old portfolio in a glass case).

---

## 7. Placement in the World (Summary)

| Group | Repos | Where they float | Look |
|---|---:|---|---|
| A. Twin, memory & portfolio core | 4 | Ring 1 around the Command Nexus | Largest islands, gold beacons |
| B. Applied AI & agent systems | 24 | Ring 2 next to the Industry & FDE towers | Cyan beacons |
| C. Career automation | 5 | Career wing bridge | Amber beacons |
| D. MSc AI research | 16 | Ring 3 around the NCI spire (peer projects as small moons) | Violet beacons |
| E. Engineering & hardware | 5 | Amrita campus bay | Copper beacons |
| F. Full-stack web era | 34 | Ring 4, ordered by creation date | Emerald beacons |
| G. Learning, DSA & CS | 9 | Skill Forge orbit | White beacons |
| Forks, groups 1–9 | 88 | **Outer Research Radar ring**, one sector per group | Slate, dimmer |
| Forks, group 10 (learning library) | 34 | **Library shelves** in the Skill Forge (books, not islands) | Book spines |
| Private | 11 | Hidden; owner-approved locked shells only (`Q12`) | Sealed crates |

The HUD filter keeps the three views from the plan: `Original only` · `Original + radar` · `All`.

---

## 8. Keeping This Current

- **`SDT-REPO-001`** automates §3–§4 (same API calls) and runs every 6 hours in the Jarvis daemon (GitHub Pulse Sync).
- **`SDT-DATA-003`** turns the hand-written columns (group, top feature, place, flagship, verdict) into `packages/world-data/curation/repos.curation.yaml`, validated by the schema, so the world and this document never disagree.
- A **new fork** lands in the Research Radar automatically with verdict `unreviewed`; Gemini classifies it at the next weekly review and proposes a row for this document.

## 9. Added on Request (Not Forks)

Repos the owner asked to use that are not forks of theirs. Licence verdicts follow [ADR-014](10-ARCHITECTURE-DECISIONS.md) as in §4.

| Repo | Licence | Stars (2026-11-29) | Verdict | Where it is used |
|---|---|---:|---|---|
| vercel-labs/skills (https://github.com/vercel-labs/skills) | MIT | 41,291 | **Tool** (pinned `skills@1.9.1`); its `find-skills` skill only as an adapted copy (`SDT-HUB-002`) | Agent Hub ([15](15-AGENT-HUB.md)) |
