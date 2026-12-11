# Sudeep’s Digital World (`Sudeep-DigitalTwin`)

> **Status:** All **83 AI engineering tasks** across Milestones `SDT-M0` → `SDT-M7` are implemented, verified, and merged on `main`. The 4 human-only owner tasks (`SDT-OWN-001`–`SDT-OWN-004`) remain open for Sudeep on [BOARD.md](BOARD.md).

A mobile-first, playable **3D Cognitive Digital Twin & Second Brain**, **Self-Simulation & Mistake-Prevention Engine**, **Life & Career Odyssey**, and **232 Floating GitHub Repositories Universe** where **Sudeep (`sudeep.vrm`) is the sole human avatar** working alongside **13 stylized non-human AI Robot Agents** to store personal knowledge, simulate decisions, and execute toward long-term goals — all under **100 WebGL draw calls** and with a **$0.00 default daily cloud API spend cap**.

---

## Verified Architecture Highlights

| Capability | Verified Implementation |
|---|---|
| **8 Navigable 3D Zones** | Command Nexus (`Z1`), Career Odyssey (`Z2`), Repo Archipelago + Lite Lab 3D Codebase Dioramas (`Z3`), Skill Forge (`Z4`), Future Horizon (`Z5`), Chrono Mirror Chamber (`Z6A`), Biometric Privacy Vaults Airlock (`Z6B`), and Agent Office + 3D Skill Wall (`Z7`) |
| **232 Public GitHub Repos** | GPU-instanced floating islands (`packages/world-data/repos/repos.json`), **12 flagship labs**, **97 static Tree-sitter AST codebase graphs**, and **13 trailer holo-screen posters** (`approval_status`-gated per `R25`) |
| **Performance Budget (`R14`)** | **62 draw calls** (`1440×900` desktop), **54 draw calls** (`390×844` mobile portrait), **64 draw calls** (`844×390` mobile landscape) — strictly `< 100` |
| **Protagonist & Robot Crew (`R15`)** | Sole human VRM 1.0 protagonist (`apps/world/public/models/sudeep.vrm`), **5 Hero Robots** (`Jarvis`, `Opus`, `Gemini`, `Sonnet`, `Librarian`), **6 Operator Agents**, and modular 15-part **Robot Factory** (**6,912 combinations**) |
| **Mobile & Native Shell** | PUBG/Free-Fire simultaneous multi-touch controls, **Temple Run 3-Lane Spline Runner Mode** (`48–66` draw calls), and **Capacitor 7** Android/iOS wrapper (`apps/mobile/`) with offline SW privacy bypass & Android CI (`.github/workflows/mobile-android.yml`) |
| **Accessibility & 2D Parity** | **0 axe-core WCAG 2.1 AA violations** across all 6 desktop/mobile routes (`/`, `/#portfolio`, `/#hub`), full 2D `/#portfolio` fallback, instant **Repo Explorer** search, and **Audio-Description Mode (`F-15`)** |
| **Local-First OpenJarvis & Harness²** | `services/jarvis-core/` with 4-tier **HybridRouter** (Ollama local-first, `$0.00` daily cloud API cap), 5-viseme VRM lip-sync WebSocket (`/v1/jarvis/ws`), **Q14** owner-only voice cloning lock, and **Harness²** safe self-improvement loop (**175 red-team guardrail tests**) |
| **Zero-Leak Privacy Vaults (`R16`/`R21`)** | WebAuthn Passkey + AES-256-GCM E2EE vault backend, sealed visitor airlock, **0 findings** across `apps/world/dist` via `scripts/privacy-scan.mjs`, **216 privacy boundary penetration tests**, and STRIDE/OWASP LLM threat model ([docs/security/threat-model.md](docs/security/threat-model.md)) |
| **Agent Hub (`R26`) & Video Studio (`R25`)** | **94 audited skills** & **13 robots** in [docs/AGENT_HUB.md](docs/AGENT_HUB.md), pinned `skills@1.9.1` CLI with telemetry disabled, local-first `/watch` video memory, `/brag-slim` 4-gate launch video pipeline, and YouTube Launch Showcase pack ([docs/showcase/](docs/showcase/youtube-launch-script.md)) |

---

## Quick Start

### 1. Run the 3D World, 2D Portfolio & Agent Hub
```bash
npm ci
npm run -w @sdt/world dev
# 3D World:       http://127.0.0.1:5173/
# 2D Portfolio:   http://127.0.0.1:5173/#portfolio
# Agent Hub:      http://127.0.0.1:5173/#hub
```

### 2. Run Local OpenJarvis Backend (Optional Owner Mode)
```bash
uv sync --all-packages
uv run python -m app ask "Summarize my flagship projects"
uv run python -m app serve   # FastAPI + WebSocket at http://127.0.0.1:8040
```

### 3. Run Verification, E2E, Accessibility & Security Suites
```bash
# Typecheck, Vitest (245+ tests), codegen:check, Vite build, @sdt/mobile tests & privacy scan
npm run verify
npm run privacy:scan

# Headless Playwright verification (3 viewports, < 100 draw calls, axe-core WCAG 2.1 AA, multi-touch, 60/60 capture)
node apps/world/scripts/shots.mjs
node apps/world/scripts/ui-quality.mjs --self-test
node apps/world/scripts/e2e-mobile.mjs
node apps/world/scripts/e2e-world.mjs
npm run -w @sdt/mobile test:e2e

# Python backend, Privacy Penetration (216 tests), Harness² Guardrails (175 tests), Video/Brag & Board suites
uv run python -m pytest services/jarvis-core/tests services/jarvis-core/evals scripts/vault-backup/tests _board/runner/tests tools/brag-studio/tests -q
uv run python -m unittest discover -s _board -p "test_*.py"

# Agent Hub & Skills provenance checks (telemetry off)
DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 uv run python tools/agent-hub/hub.py audit
DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 uv run python tools/agent-hub/hub.py build --check
DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 uv run python tools/agent-hub/hub.py cli-check
```

### 5. Feed your stars into the hub and your projects (Repo Radar, [plan 16](docs/plans/16-REPO-RADAR.md))
```bash
uv run tools/agent-hub/radar.py new                       # stars not harvested yet
uv run tools/agent-hub/radar.py scan && uv run tools/agent-hub/radar.py harvest   # -> docs/radar/HARVEST.md
uv run tools/agent-hub/intake.py adopt-batch <batch.json>  # owner only, in your own terminal: one code per batch
uv run tools/agent-hub/hub.py install --into <project>     # skills + hub-lock.json + HUB_INPUTS.md in that project
```

### 4. Owner-Gated Preview & Production Deploys (`Q9`)
Neither preview nor production ever auto-deploys on push. Trigger manually via GitHub Actions `workflow_dispatch`:
- **Preview:** [`.github/workflows/deploy-preview.yml`](.github/workflows/deploy-preview.yml) (runbook: [docs/runbooks/deploy.md](docs/runbooks/deploy.md))
- **Production:** [`.github/workflows/deploy-prod.yml`](.github/workflows/deploy-prod.yml) — requires `dry_run=false`, `confirm_owner_signoff=APPROVE-PROD`, and approval on GitHub Environment `production`.
- **Android Debug APK:** [`.github/workflows/mobile-android.yml`](.github/workflows/mobile-android.yml) (guide: [apps/mobile/README.md](apps/mobile/README.md))

---

## Remaining Owner-Only Steps (`SDT-OWN-001` – `SDT-OWN-004`)

These 4 tasks require Sudeep directly and are intentionally kept open on [BOARD.md](BOARD.md):

1. **`SDT-OWN-001` — Personal Context & Vault Ingestion:** Drop personal notes, decision/mistake ledger entries, and goals into your local git-ignored personal intake folders (following [docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md](docs/plans/07-CONTEXT-INGESTION-PHASE1-CHECKLIST.md)).
2. **`SDT-OWN-002` — Protagonist Likeness & Avatar Approval:** Supply reference photos if desired and approve the final `sudeep.vrm` likeness and hero robot visual sign-off (`Q1`, `Q16`).
3. **`SDT-OWN-003` — Real-Phone Playtest & Passkey Enrollment:** Install the Android Debug APK (or open on phone), enroll your hardware/biometric WebAuthn Passkey, replace the signing fingerprint in `apps/mobile/public/.well-known/assetlinks.json`, and playtest free-roam + Runner controls on hardware.
4. **`SDT-OWN-004` — Trailer & Production Release Sign-Off:** Review and approve flagship MP4 trailers (`approval_status: "approved"` + GitHub Release upload per `R25`), then trigger `.github/workflows/deploy-prod.yml` with `APPROVE-PROD` (`Q9`).

---

## Architecture & Governance Map

| File | Purpose |
|---|---|
| **[VISION.md](VISION.md)** | Core mission, protagonist persona, world zones, and long-term goals |
| **[AGENTS.md](AGENTS.md)** | Binding engineering, performance (`< 100` draw calls), robot, privacy, video, and skill rules (`R0`–`R26`) |
| **[BOARD.md](BOARD.md)** & **[TASKS.md](TASKS.md)** | Live Agile board, owner questions (`Q1`–`Q23`), milestones (`SDT-M0`–`SDT-M7`), and complete task audit trail |
| **[docs/plans/00..15-*.md](docs/plans/00-MASTER-ARCHITECTURE.md)** | Complete architecture blueprints, 230-repo inventory, feature harvest (`F-01`–`F-92`), and ADRs (`ADR-001`–`ADR-016`) |
| **[docs/security/threat-model.md](docs/security/threat-model.md)** | STRIDE + OWASP LLM01–LLM10 threat model & privacy boundary verification |
| **[docs/AGENT_HUB.md](docs/AGENT_HUB.md)** | Audited catalog of every stored skill and the 13 robotic agents |
| **[docs/plans/16-REPO-RADAR.md](docs/plans/16-REPO-RADAR.md)** & **[docs/radar/HARVEST.md](docs/radar/HARVEST.md)** | Repo Radar: your GitHub stars and repos → best skills not yet in the hub → one-code owner approval → `hub.py install --into <project>` for any project |
| **[docs/showcase/youtube-launch-script.md](docs/showcase/youtube-launch-script.md)** | YouTube launch script, hooks, Shorts storyboards, and Brag Studio shot list |
| **[docs/runbooks/deploy.md](docs/runbooks/deploy.md)** | Owner-gated deployment & rollback runbook |
