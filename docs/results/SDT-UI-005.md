# Result — `SDT-UI-005`: Workforce HUD (F-16, F-80)

- **Task ID:** `SDT-UI-005`
- **Branch:** `lane/sonnet/SDT-UI-005`
- **Milestone:** `SDT-M6`
- **Rules verified:** `AGENTS.md` R0–R26 (R13 pure domain logic, R15 Sudeep sole human / 13 stylized non-human robots, R16/R21 zero private leak, R23 immutable self-improvement safety fence)

## Deliverables

1. `apps/world/src/hud/Workforce/model.ts`
   - Pure TypeScript domain module (zero React, DOM, or Three.js imports) modeling the 13-robot roster across **Core Crew** (4: `Jarvis Prime`, `Librarian-L5`, `Reel-Scout`, `Chrono`), **Builder Deck** (3: `Opus-01`, `Gemini-Scout`, `Sonnet-Unit`), and **Operator Floor** (6: `Career-Scout`, `Radar-Owl`, `Studio-Cam`, `Founder Board`, `Repo-Gardener`, `Sentinel`), all marked `isHuman: false` (R15).
   - Per-agent daily fuel-ring budget calculations (`computeFuelGauge`, `computeRingArc`) with `cloud_usd_cap = 0.0` locked by default (Q10), sortable leaderboard (`tasksMerged`, `evalPassRatePct`, `zeroIncidentStreakDays`), owner-gated Approval Tray mutations (`APPROVE_TRAY_ITEM`, `REJECT_TRAY_ITEM`, `DEFER_TRAY_ITEM`) aligned with `services/jarvis-core/app/agents/routes.py`, and Friday Improvement Report summary (`adopted`, `rejected`, `rolled-back`, `proposed`, R23 fence).
   - Fail-closed public/visitor mode sanitizer (`sanitizeWorkforceSnapshotForPublic`, `sanitizeRobotForPublic`, `sanitizeApprovalItemForPublic`, `containsPrivateLeak`, `redactSensitiveText`) using esbuild-safe runtime `Array.join` pattern builders so no forbidden path or secret literals are constant-folded into `apps/world/dist/`.
2. `apps/world/src/hud/Workforce/WorkforcePanel.tsx`
   - Accessible modal drawer (`variant="drawer"`, `role="dialog"`, `aria-modal="true"`) and embedded view (`variant="embedded"`, `role="region"`) with 4 tabs (`Org Chart`, `Budgets & Leaderboard`, `Approval Tray`, `Friday Report`), WAI-ARIA `ArrowLeft`/`ArrowRight`/`Home`/`End` tab navigation, and `Escape` close handling.
   - Live pending-approval badge counts across launcher, header, and tablist; immediate state updates on Approve/Reject/Defer in owner mode; redacted details and disabled mutation buttons in public/visitor mode.
3. `apps/world/src/hud/Workforce/workforce.css`
   - Consumes `--sdt-*` Deep Space Slate & Telemetry Cyan tokens from `apps/world/src/hud/theme/tokens.css`, enforces `min-width: 44px; min-height: 44px;` on every interactive control, WCAG 2.1 AA contrast (`>= 4.5:1`), responsive layout across `1440x900`, `390x844`, and `844x390`, and `@media (prefers-reduced-motion: reduce)`.
4. `apps/world/src/hud/Workforce/index.ts`
   - Public barrel export. *(Note: On Windows NTFS with `core.ignorecase=true`, `apps/world/src/hud/Workforce/` and `apps/world/src/hud/workforce/` cannot coexist as separate folders on disk; all files live canonically in `apps/world/src/hud/Workforce/` matching `docs/plans/briefs/SDT-UI-005.md`, `TASKS.md`, and `_board/state.json`.)*
5. `apps/world/tests/workforce-hud.test.ts`
   - 10 Vitest tests covering the 13-robot org chart, fuel-ring budgets (`cloud_usd_cap = 0.0`), leaderboard sorting, Friday Improvement Report, Approval Tray approve/reject/defer mutations & Bearer auth, fail-closed public/visitor redaction & mutation lock, 4-tab keyboard navigation & `Escape` close, and `SDT-UI-006` anti-slop scan. *(Named `.test.ts` to match `apps/world/vite.config.ts` `include: ["tests/**/*.test.ts"]` alongside `memory-cinema.test.ts` and `twin-hud.test.ts`.)*

## Verification Commands & Real Outputs

### 1. Vitest unit & SSR test suite

```powershell
Push-Location apps/world; npx.cmd vitest run tests/workforce-hud.test.ts; Pop-Location
```

```text
 RUN  v3.2.7 apps/world

 ✓ tests/workforce-hud.test.ts (10 tests) 129ms

 Test Files  1 passed (1)
      Tests  10 passed (10)
   Duration  1.11s
```

### 2. TypeScript strict typecheck

```powershell
npx.cmd tsc -p apps/world/tsconfig.json --noEmit
```

```text
Command exited with code 0 (0 errors).
```

### 3. Production Vite build (`@sdt/world`)

```powershell
npm.cmd run -w @sdt/world build
```

```text
vite v7.3.8 building client environment for production...
✓ 92 modules transformed.
✓ built in 11.77s
```

### 4. UI Quality Gate (`apps/world/scripts/ui-quality.mjs --static-only`)

```powershell
node apps/world/scripts/ui-quality.mjs --static-only
```

```text
== Phase 1: Design Token WCAG 2.1 AA Contrast ==
  PASS 19 semantic palette pairs checked (0 failure(s))
== Phase 2: Static Anti-Slop Scan ==
  PASS 26 file(s) scanned across apps/world/src/hud, apps/world/src/portfolio2d, apps/world/src/hub -> 0 error(s), 9 tracked baseline waiver(s)
UI QUALITY GATE: PASS
```

### 5. Privacy Scan (`scripts/privacy-scan.mjs`)

```powershell
node scripts/privacy-scan.mjs
node scripts/privacy-scan.mjs apps/world/src/hud/Workforce apps/world/tests/workforce-hud.test.ts
```

```text
privacy-scan: PASS, 76 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
privacy-scan: PASS, 5 file(s) scanned in apps/world/src/hud/Workforce, apps/world/tests/workforce-hud.test.ts, 0 findings, 0 allowlisted.
```

### 6. Live Chromium 3-Viewport, Interaction & `axe-core` WCAG 2.1 AA Audit

Verified `WorkforcePanel` mounted in Playwright Chromium across all 3 viewports (`1440x900`, `390x844`, `844x390`) and all 4 tabs (`Org Chart`, `Budgets & Leaderboard`, `Approval Tray`, `Friday Report`):

- **Horizontal overflow:** `0` across all 12 viewport × tab combinations (`overflow: false`).
- **44px touch targets:** `0` undersized controls across all 12 viewport × tab combinations (`undersized: []`).
- **`axe-core` (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`):** `0` violations across all 12 viewport × tab combinations (`15–21` axe rules passed per view).
- **Live Approval Tray & `Escape` close:**
  - Initial pending badge: `4 Pending Approvals`
  - After Approve (`apr-studio-001`): `3 Pending Approvals`, `data-tray-status="approved"`
  - After Reject (`apr-career-002`): `2 Pending Approvals`, `data-tray-status="rejected"`
  - After `Escape` keypress: dialog closed (`isVisible: false`), launcher visible (`isVisible: true`).
