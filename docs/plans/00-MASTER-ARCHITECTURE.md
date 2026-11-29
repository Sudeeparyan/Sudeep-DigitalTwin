# 00 — Master System Architecture (`Sudeep-DigitalTwin`)

> **Status:** Approved Blueprint · `IMPLEMENTATION: OFF` until switched in [../../TASKS.md](../../TASKS.md).

---

## 1. Architectural Overview

**Sudeep’s Digital World** unifies two strictly decoupled planes:
1. **The Spatial 3D Client (`apps/world` + `apps/mobile`):** A sub-100-draw-call **React Three Fiber 9 + Three.js r187 + VRM 1.0** open world playable in any desktop/mobile browser (`sudeeparyan.github.io` evolution) and packaged natively for **iOS & Android via Capacitor 7**. It runs 100% deterministically offline/statically for public visitors using pre-compiled world bundles (`packages/world-data/`), and upgrades dynamically over WebSocket when connected to Jarvis.
2. **The 24/7 Jarvis & Compounding Memory Backend (`services/jarvis-core`):** Built on Stanford’s **`OpenJarvis`** (`vendor/OpenJarvis`), **`SecondBrain`** (`vendor/SecondBrain`), and **`billion-context`** (`vendor/billion-context`), routing inference across **local Ollama/vLLM**, **Claude CLI (`claude -p`)**, **Antigravity CLI (`agy`)**, and optional cloud API fallbacks, plus serving encrypted **Owner-Only Privacy Vaults** over WebAuthn.

```mermaid
flowchart TB
    subgraph Monorepo["Sudeep-DigitalTwin Monorepo"]
        subgraph Vendor["vendor/ (4 Mandatory Core Repos)"]
            VSB["vendor/SecondBrain\n(PARA + brain.py + 9 Skills)"]
            VOJ["vendor/OpenJarvis\n(Local-First Agent Daemon, Eval, MCP, Speech)"]
            VBC["vendor/billion-context\n(5x Context Compression Kernel)"]
            VPF["packages/world-data/biography\n(cleaned from the old portfolio; source not vendored)"]
        end

        subgraph Data["packages/world-data/ (Pure Zod-Validated Bundles)"]
            B1["biography.json\n(School → Amrita → NCI → VTPS/Edureka/Soliton/FDE)"]
            B2["repos-230.json\n(219+ Public Repos + 6 Orbital Clusters + 12 AST Graphs)"]
            B3["skills-constellation.json\n(4 AI/FDE Pillars + XP Rules)"]
        end

        subgraph Frontend["apps/world/ (R3F 9 + Three.js r187 + VRM) & apps/mobile/ (Capacitor 7)"]
            Hero["Playable Protagonist: sudeep.vrm"]
            Crew["5 Stylized AI Robot Agents (.glb)"]
            Realms["6 Spatial 3D Realms (< 100 Draw Calls)"]
            Controls["PUBG Free-Roam Stick + Temple-Run Pathway Runner"]
            Fallback["2D /portfolio Accessible Route"]
        end

        subgraph Backend["services/jarvis-core/ (FastAPI + OpenJarvis)"]
            Router["Hybrid LLM Router\nLocal Ollama → Claude CLI → Antigravity CLI → Cloud API"]
            Graph["Hybrid Vector + Knowledge Graph RAG"]
            Twin["Dual Persona Engine\n(Sudeep Twin + Jarvis 24/7 Co-Pilot)"]
            Vault["WebAuthn + AES-256-GCM Privacy Vault"]
        end
    end

    VPF --> B1
    VSB --> Graph
    VOJ --> Backend
    VBC --> Router
    Data --> Frontend
    Frontend <-->|"WSS / HTTPS"| Backend
```

---

## 2. Planned Monorepo Directory Layout

```text
Sudeep-DigitalTwin/
├── README.md
├── VISION.md
├── AGENTS.md                         # Numbered multi-agent rules (R0–R26)
├── CLAUDE.md                         # Lead architect orchestration cycle
├── BOARD.md                          # Live multi-agent status board (written by _board/board.py)
├── TASKS.md                          # Implementation switch + Agile backlog (SDT-*)
├── CREDITS.md                        # Upstream open-source & CC0 asset attributions
│
├── _board/                           # Ported atomic lockfile task manager from ai_world
│   ├── board.py
│   ├── state.json
│   └── hooks/main-folder-guard.sh
│
├── _desks/                           # Git-ignored worker worktrees (created by SDT-OPS-001)
│   ├── gemini/Sudeep-DigitalTwin/
│   └── sonnet/Sudeep-DigitalTwin/
│
├── _backup/                          # Non-destructive archive (Rule R12: never delete)
│
├── .agents/                          # Curated reusable agent skills + router
│   ├── SKILL_ROUTER.md
│   └── skills/
│       ├── secondbrain/
│       ├── blender-3d/
│       ├── gamedev-threejs/
│       ├── avatar-motion/
│       ├── engineering-core/
│       ├── security-and-qa/
│       └── youtube-showcase/
│
├── docs/
│   ├── research/                     # Spike outputs (RES-001..005)
│   ├── runbooks/                     # Backup, restore & deployment runbooks
│   ├── security/                     # Threat model & boundary audits
│   └── plans/                        # Complete Markdown architectural specifications
│       ├── 00-MASTER-ARCHITECTURE.md
│       ├── 01-3D-WORLD-ZONES-AND-230-REPOS.md
│       ├── 02-AVATAR-AND-AI-ROBOT-CREW.md
│       ├── 03-MOBILE-CONTROLS-AND-HUD.md
│       ├── 04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md
│       ├── 05-PRIVACY-WORLD-AND-VAULT-SECURITY.md
│       ├── 06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md
│       ├── 07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md
│       ├── 08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md
│       ├── 09-PLAN-AUDIT-AND-IMPROVEMENTS.md
│       ├── 10-ARCHITECTURE-DECISIONS.md
│       └── briefs/                   # Per-task execution briefs (SDT-*.md)
│
├── vendor/                           # Mandatory downloaded repositories + SHA-256 MANIFEST.json
│   ├── MANIFEST.json
│   ├── SecondBrain/                  # Public template & brain.py from Sudeeparyan/SecondBrain
│   ├── OpenJarvis/                   # Stanford local-first AI stack from Sudeeparyan/OpenJarvis
│   ├── billion-context/              # Context compression plugin from Sudeeparyan/billion-context
│   └── (portfolio: not vendored, R16) # Cleaned data only, in packages/world-data/biography/
│
├── private_inputs/                   # GIT-IGNORED: Sudeep's reference photos, voice dumps, raw notes
├── private_vault/                    # GIT-IGNORED: Encrypted personal SecondBrain vault & secrets
│
├── packages/
│   └── world-data/                   # Shared Zod schemas & deterministic JSON world manifests
│
├── apps/
│   ├── world/                        # Vite 7 + React 19 + R3F 9.8 + Three.js 0.187 + VRM 3.5
│   └── mobile/                       # Capacitor 7 iOS & Android native project
│
└── services/
    └── jarvis-core/                  # Python 3.12 + FastAPI + OpenJarvis + Hybrid CLI Router + Vault
```

---

## 3. Why Three.js r187 + R3F 9 + VRM 1.0 + Blender MCP + Capacitor 7 Wins

| Requirement | R3F + Three.js + Blender MCP + Capacitor 7 | Native Unity / Unreal Engine |
|---|---|---|
| **Instant Portfolio Link (`sudeeparyan.github.io`)** | Loads in `< 2.5s` in any mobile/desktop browser with zero install | Requires multi-GB native download or heavy WASM WebGL blob |
| **Native iOS & Android Feel** | 60 fps WebGL2/WebGPU + native haptics, FaceID WebAuthn, offline `.glb` cache via Capacitor | High fidelity, but heavy battery/storage footprint for a Second Brain |
| **Reuse of Your `AI_World` Investment** | 100% compatible with your proven `SimClock`, VRM loader, `< 100` draw-call pipeline, and `capture.mjs` | Zero code reuse from `AI_World` |
| **Parallel AI Agent Velocity (`claude` + `gemini` + `sonnet`)** | Pure TypeScript + declarative JSX + headless Playwright E2E screenshots | Binary scene serialization causes constant multi-agent merge conflicts |
| **Future 3A Engine Portability** | All characters/kits authored as standard `.glb` / `.vrm` via Blender MCP + `GameFactory-3A`, ready to import into UE5/Unity anytime | Locked to engine-specific prefabs |

---

## 4. End-to-End Verification Matrix

1. **Static & Domain Gate (`npm run verify`):** TypeScript `--noEmit`, Zod bundle validation, Vitest unit suite (physics, spline runner, XP progression, no-drift checks), Vite production build.
2. **Zero-Leak Privacy Gate (`npm run privacy:scan`):** Scans `apps/world/dist/` + source maps to guarantee zero `private_vault`, `.env`, or unapproved personal strings ever ship publicly.
3. **GPU & Mobile Viewport Gate (`npm run shots`):** Headless Chromium captures every zone at `1440×900` (desktop), `390×844` (phone portrait), and `844×390` (phone landscape), failing if Standard/Mobile draw calls exceed `100`.
4. **Deterministic Replay Gate (`npm run capture -- --check`):** Two consecutive 60-frame walkthrough runs produce identical SHA-256 frame hashes (`60/60`), guaranteeing clean capture export for YouTube devlogs.
5. **Backend & Security Gate (`pytest`):** Tests `HybridLLMRouter` failover (`Ollama` → `claude` CLI → `agy` CLI/SDK → API), `bili-proxy` sidecar compression, RAG faithfulness (`>= 90%`), and WebAuthn Vault replay/tamper rejection.

---

## 5. Decisions & Deployment

All lasting architectural choices (`ADR-001` through `ADR-009`) are recorded in [10-ARCHITECTURE-DECISIONS.md](10-ARCHITECTURE-DECISIONS.md). In particular, [ADR-003](10-ARCHITECTURE-DECISIONS.md#adr-003--deployment-topology-proposed-q8) covers the three hosting options for the static world, 24/7 Jarvis, and owner mode:
- **Option A (Recommended):** Static 3D world on GitHub Pages; `jarvis-core` + Ollama + logged-in CLIs on an always-on home PC / mini-server reached privately over Tailscale; small cloud VM/function for rate-limited public Twin chat (`public_index` + API tier only).
- **Option B:** Static 3D world on GitHub Pages; `jarvis-core` on a cloud VM (no local CLIs; API + small local VM model).
- **Option C:** Static 3D world on GitHub Pages; `jarvis-core` on laptop only (free, but **not 24/7**).
