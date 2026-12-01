# SDT-UI-001 Result — Twin Chat, Self-Simulation & Quick-Capture HUD

- **Task ID:** `SDT-UI-001`
- **Branch:** `lane/sonnet/SDT-UI-001`
- **Status:** Complete (ready for Coordinator Wave 2 integration into `Hud.tsx` / 2D views)

## Deliverables

1. `apps/world/src/hud/twin/api.ts`
   - Typed HTTP client (`createTwinClient`, `askPersona`, `runSimulation`, `runPreMortem`, `captureMemory`) matching backend contracts for `/v1/jarvis/persona/ask`, `/v1/jarvis/simulation/run`, `/v1/jarvis/ledger/premortem`, and `/v1/jarvis/memory/capture`.
   - Graceful offline/static-site fallback (`offline_demo: true`) on network failure, timeout, non-JSON 404 (GitHub Pages), or unavailable daemon: returns publicly grounded Twin/Co-Pilot answers, deterministic 3-branch simulations, public engineering playbook Pre-Mortem checks, and offline capture responses without throwing unhandled errors.
   - Offline visitor safety guardrails blocking credentials, boundary overrides, private disclosure, and PII requests.
   - Client-side capture sanitization (`sanitizeCapturePayload`, `redactSensitiveText`, `sanitizeCaptureTags`) stripping API keys, AWS/GitHub/Google/Slack/HF tokens, PEM blocks, Bearer tokens, password/secret assignments, emails, phone numbers, and local user filesystem paths before network transmission or offline queueing.
2. `apps/world/src/hud/twin/state.ts`
   - Pure TypeScript domain state and reducer (`AGENTS.md` R13 — zero React, DOM, or Three.js dependencies): drawer open/close, tab switching (`chat`, `simulate`, `capture`), `twin` vs `copilot` mode toggle with isolated per-mode thread persistence, visitor vs owner scope badge formatting, canonical 3-branch simulation parsing & Chrono-Mirror card formatting (`emerald`, `blue`, `amber`), Pre-Mortem Mistake Shield warning badges & mandatory mitigations, and quick-capture queue management.
3. `apps/world/src/hud/twin/TwinPanel.tsx` & `apps/world/src/hud/twin/twin.css`
   - Accessible, responsive panel supporting both 3D HUD overlay (`variant="drawer"`, default) and 2D route embedding (`variant="embedded"`).
   - Keyboard accessibility: `Escape` closes the drawer and restores focus, `ArrowLeft`/`ArrowRight`/`Home`/`End` navigate tabs (`role="tablist"` / `role="tab"` / `role="tabpanel"`), inputs stop keydown propagation so typing never moves the 3D avatar behind the HUD, full `aria-label` coverage, and 40–44px minimum touch targets.
   - Responsive styling aligned with `apps/world/src/styles.css` and `apps/world/src/hub/hub.css` tokens across desktop (`1440x900` right drawer), mobile portrait (`390x844` bottom sheet), and mobile landscape (`844x390` compact right drawer).
4. `apps/world/src/hud/twin/index.ts`
   - Barrel export for `TwinPanel`, client helpers, state reducer, parsers, formatters, and TypeScript types.
5. `apps/world/tests/twin-hud.test.ts`
   - 13 Vitest unit tests covering `twin`/`copilot` mode toggle & caller scope badges, offline fallback across all 4 endpoints, offline visitor guardrails, online JSON transport, 3-branch simulation parsing/sorting/formatting, SSR accessibility rendering of `<TwinPanel />` across all 3 tabs, Pre-Mortem Mistake Shield warning formatting, and capture payload credential sanitization (including wire-payload verification).

## Coordinator Integration Note

Shared entrypoints (`apps/world/src/hud/Hud.tsx`, `apps/world/src/App.tsx`, etc.) were intentionally left untouched per task scope. To mount inside the 3D HUD:

```tsx
import { TwinPanel } from "./twin";
// Inside Hud():
<TwinPanel />
```

Or embedded inside a 2D view:

```tsx
import { TwinPanel } from "../hud/twin";
<TwinPanel variant="embedded" />
```

## Verification Commands & Real Outputs

### 1. TypeScript Check (`npm.cmd run -w @sdt/world check`)

```text
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit
```

Exit code: `0`

### 2. Vitest Suite (`npm.cmd run -w @sdt/world test`)

```text
> @sdt/world@0.1.0 test
> vitest run

 ✓ tests/physics.test.ts (8 tests)
 ✓ tests/controls.test.ts (7 tests)
 ✓ tests/hub.test.ts (6 tests)
 ✓ tests/layout.test.ts (6 tests)
 ✓ tests/fixture.test.ts (5 tests)
 ✓ tests/twin-hud.test.ts (13 tests)

 Test Files  6 passed (6)
      Tests  45 passed (45)
```

Exit code: `0`

### 3. Production Build (`npm.cmd run -w @sdt/world build`)

```text
vite v7.3.8 building client environment for production...
✓ 78 modules transformed.
dist/index.html                          0.98 kB │ gzip:   0.58 kB
dist/assets/HubPage-cheAdeXd.css         1.88 kB │ gzip:   0.77 kB
dist/assets/index-Ci_EBUM3.css           2.76 kB │ gzip:   1.03 kB
dist/assets/HubPage-D-lGj0ou.js         68.40 kB │ gzip:  18.55 kB
dist/assets/index-B89d_RNK.js          224.42 kB │ gzip:  70.25 kB
dist/assets/WorldScreen-CRm-7LNG.js  1,266.69 kB │ gzip: 322.30 kB
✓ built in 3.82s
```

Exit code: `0`

### 4. Privacy Scan

```text
$ node scripts/privacy-scan.mjs apps/world/src/hud/twin apps/world/tests/twin-hud.test.ts docs/results/SDT-UI-001.md
privacy-scan: PASS, 7 file(s) scanned in apps/world/src/hud/twin, apps/world/tests/twin-hud.test.ts, docs/results/SDT-UI-001.md, 0 findings, 0 allowlisted.

$ node scripts/privacy-scan.mjs apps/world/dist
privacy-scan: PASS, 10 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
```

Exit code: `0`
