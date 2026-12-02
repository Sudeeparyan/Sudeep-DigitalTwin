# Task Result — `SDT-MOB-001`: PUBG / Free Fire Free-Roam Mobile Touch Controls

- **Task ID:** `SDT-MOB-001`
- **Branch:** `task/SDT-MOB-001`
- **Design Reference:** `docs/plans/03-MOBILE-CONTROLS-AND-HUD.md` (§2)

## Deliverables

1. `apps/world/src/core/mobileControls.ts`
   - Pure TypeScript multi-touch PUBG / Free-Fire controller and `useSyncExternalStore`-compatible state store (`AGENTS.md` R13; zero Three.js/React dependencies).
   - Strict `pointerId` isolation across 3+ simultaneous touches (`movePointerId`, `lookPointerId`, and `actionPointers` map) with zero pointer clobbering.
   - Floating left thumbstick in the left viewport half (`clientX < width * 0.48`), knob clamped to `MOBILE_JOYSTICK_RADIUS` (`60px`), `0.12` dead-zone, smooth quadratic sensitivity curve, and PUBG-style upward sprint-lock latch (`> 1.25 * MOBILE_JOYSTICK_RADIUS`) that coasts on release and disengages on pullback, re-tap, or Sprint button tap.
   - Right-half camera look with configurable sensitivity clamped to `[0.5, 2.0]`, pitch clamped strictly to `[-0.85, 0.95]`, and optional `DeviceOrientationEvent` gyroscope delta adapter (disabled by default, baseline-aligned on enable, `0°/360°` wrap-safe, iOS permission fallback).
   - Right-thumb action arc (`jump`, `sprint`, `interact`, `dash`) with timestamped edge triggers (`consumeActions()` / `readMoveIntent()`).
   - Safe-area aware layout calculator `computeThumbArcLayout(width, height, safeArea)` guaranteeing non-overlapping `>= 48px` targets (`>= 56px` primary Jump) strictly inside the right half for both `390x844` (portrait) and `844x390` (landscape).
2. `apps/world/src/hud/MobileTouchHud.tsx` & `apps/world/src/hud/mobile-touch-hud.css`
   - Accessible overlay rendering the floating left thumbstick + sprint-lock chevron indicator, tap-to-release auto-sprint pill, right-thumb action arc (`Jump`, `Interact`, `Dash`, `Sprint`), and `Gyro` toggle pill.
   - Supports automatic touch-device detection and `forceVisible` preview mode.
   - Deep Space Slate & Telemetry Cyan tokens (`>= 4.5:1` WCAG 2.1 AA contrast), `min-width/min-height >= 48px` (`>= 56px` Jump), `touch-action: none`, `env(safe-area-inset-*)`, and `@media (prefers-reduced-motion: reduce)`.
3. `apps/world/tests/mobile-controls.test.ts`
   - 21 Vitest unit tests covering simultaneous 3-touch and 4-touch sequences at `390x844` and `844x390`, dead-zone + quadratic curve, sprint-lock engage/coast/disengage, sensitivity & pitch clamping, gyro disabled-by-default + wrap-safe deltas + permission fallback, zero-overlap safe-area thumb-arc layout invariants, store snapshot stability, static anti-slop scan, and SSR rendering of `MobileTouchHud`.

## Verification Commands & Real Outputs

### 1. Targeted Unit Tests (`apps/world`)
```powershell
Push-Location apps/world
npx.cmd vitest run tests/mobile-controls.test.ts
Pop-Location
```
```text
 ✓ tests/mobile-controls.test.ts (21 tests) 46ms

 Test Files  1 passed (1)
      Tests  21 passed (21)
   Duration  1.02s
```

### 2. TypeScript Typecheck
```powershell
npx.cmd tsc -p apps/world/tsconfig.json --noEmit
```
```text
tsc exit: 0
```

### 3. UI Quality Gate (WCAG 2.1 AA Contrast + Static Anti-Slop Scan)
```powershell
node apps/world/scripts/ui-quality.mjs --static-only
```
```text
== Phase 1: Design Token WCAG 2.1 AA Contrast ==
  PASS 19 semantic palette pairs checked (0 failure(s))
== Phase 2: Static Anti-Slop Scan ==
  PASS 28 file(s) scanned across apps/world/src/hud, apps/world/src/portfolio2d, apps/world/src/hub -> 0 error(s), 9 tracked baseline waiver(s)
UI QUALITY GATE: PASS
```

### 4. Full `@sdt/world` Verification (`check` + `test` + `build`) & Privacy Scan
```powershell
npm.cmd run -w @sdt/world verify
node scripts/privacy-scan.mjs
```
```text
 Test Files  21 passed (21)
      Tests  180 passed (180)
   Duration  4.07s

✓ 139 modules transformed.
✓ built in 5.92s

privacy-scan: PASS, 77 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
```
