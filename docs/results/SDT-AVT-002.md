# SDT-AVT-002 Result — 5-Hero Robot Crew Runtime

- **Task:** `SDT-AVT-002` · **Branch:** `task/SDT-AVT-002`
- **Deliverables:**
  - `apps/world/src/world/agents/telemetry.ts` — Pure TypeScript (`AGENTS.md` R13) telemetry state mapper (`idle`, `working`, `review`, `reviewing`, `done`, `paused`, `blocked`, `error`) to hero animation clips (`idle`/`working`/`review`/`done`/`paused`), visor/beacon emissive colors, pulse frequencies, and generic public badges. Implements fail-closed `sanitizeTelemetryForPublic(events)` via allowlist projection (stripping private task titles, file paths, note contents, prompt snippets, and vault tokens) and enforces the `sdt.agent-telemetry/1` public-audience `task === null` invariant (`AGENTS.md` R16/R20/R21).
  - `apps/world/src/world/agents/heroCrew.ts` — Pure TypeScript definitions & Command Nexus station coordinates (anchored to `DESK_PADS`) for all 5 hero robots (`jarvis-prime`, `opus-01`, `gemini-scout`, `sonnet-unit`, `librarian-l5`), pointing to `models/robots/<id>.glb`, verifying R15 non-human (`isHuman: false`, `r15RoboticOnly: true`) and R14 draw-call budget (`1` draw call each, `5 <= 5` total across all 5 hero rigs).
  - `apps/world/src/world/agents/HeroRobots.tsx` — React Three Fiber component loading the 5 hero `.glb` rigs via a self-contained cache-backed `useGLTF` hook (with 1-draw-call merged procedural mesh fallback on load failure), crossfading mapped clips via `THREE.AnimationMixer`, smoothly lerping and pulsing visor/beacon emissive channels, and honoring `visibilityMode="public" | "owner"`.
  - `apps/world/src/world/agents/index.ts` — Barrel export.
  - `apps/world/tests/hero-robots.test.ts` — Vitest suite verifying state-to-clip/color mapping, public vs. owner privacy sanitization, 1:1 alignment with `apps/world/public/models/robots/manifest.json` and on-disk `.glb` binaries (`1` draw call each, `5` clips each, R15 robotic-only), and `agentTelemetrySchema` contract validation.

## Verification

- `npm.cmd run -w @sdt/world check`: **PASS** (`tsc -p tsconfig.json --noEmit`, 0 errors).
- `npm.cmd run -w @sdt/world test -- tests/hero-robots.test.ts`: **5 passed (5)** in `39ms`.
- `npm.cmd run -w @sdt/world test`: **12 test files passed (12), 97 tests passed (97)**.
- `npm.cmd run -w @sdt/world build`: **PASS** (`vite build`, 92 modules transformed, built in `8.99s`).
- `node scripts/privacy-scan.mjs apps/world/src/world/agents apps/world/tests/hero-robots.test.ts docs/results/SDT-AVT-002.md`: **PASS, 6 file(s) scanned, 0 findings, 0 allowlisted**.
- `node scripts/privacy-scan.mjs apps/world/dist`: **PASS, 76 file(s) scanned, 0 findings, 0 allowlisted**.
