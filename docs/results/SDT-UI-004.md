# Result — `SDT-UI-004`: Minimap + World Fast-Travel Map Modal

- **Task ID:** `SDT-UI-004`
- **Branch:** `lane/sonnet/SDT-UI-004-r2`
- **Milestone:** `SDT-M5`
- **Rules verified:** `AGENTS.md` R0–R26 (R13 pure domain logic, R16/R21 zero private leak, R19 facts only, `apps/world/DESIGN.md` WCAG 2.1 AA + `>= 44px` touch targets + reduced motion)

## Deliverables

1. `apps/world/src/hud/map/model.ts`
   - Pure TypeScript coordinate projection, nearest-zone lookup, heading arrow rotation, keyboard shortcut logic, and canonical 8-zone waypoint catalog (zero Three.js, React, or DOM imports; R13).
   - Imports exact canonical anchors from every mounted 3D zone:
     - `z1-nexus` — Command Nexus `(0, 0, 0)` (spawn landing `(0, 0, 12)`)
     - `z2-odyssey` — Career Odyssey `(-24, 0, 24)` (`ODYSSEY_ANCHOR`)
     - `z3-archipelago` — Repo Archipelago / Lite Lab `(36, 0, -36)` (`LITE_LAB_STAGING_PAD`)
     - `z4-forge` — Skill Forge `(40, 0, 0)` (`SKILL_FORGE_ANCHOR`)
     - `z5-horizon` — Future Horizon `(0, 0, -44)` (`FUTURE_HORIZON_ANCHOR`)
     - `z6-chrono-mirror` — Chrono Mirror Chamber `(-38, 0, -24)` (`CHRONO_ANCHOR`)
     - `z6-privacy` — Privacy Vaults Airlock `(-44, 0, 0)` (`VAULT_ANCHOR`, fail-closed `sealed: true` in visitor mode, exterior landing `(-38, 0, 0)` outside collision barrier)
     - `z7-agent-office` — Agent Office `(36, 0, 32)` (`OFFICE_ANCHOR`)
   - Pure `projectWorldToMap(worldPos, bounds, viewportSize)` (North-up `-Z` top / `+X` right with viewport padding and safe clamping), `computeNearestZone(worldPos)`, `computeHeadingArrowDegrees(headingRad)` & `computeCardinalHeading(headingRad)` aligned with `apps/world/src/domain/physics.ts`, and `applyWaypointTeleport(body, waypoint)`.
   - Pure keyboard & interaction helpers (`isEditableKeyboardTarget`, `resolveWorldMapShortcut`, `createWorldMapKeydownHandler`, `activateMapWaypoint`) and esbuild-safe public-only privacy guards (`containsMapPrivateLeak`, `redactMapSensitiveText`, `auditWorldMapWaypoints` using `["private", "vault"].join("_")`).
2. `apps/world/src/hud/Minimap.tsx`
   - Compact clickable live radar button (`>= 44px` hit target, WCAG 2.5.3 `aria-label` containing exact visible text, North-up SVG radar of all 8 mounted zones, live player dot + rotated heading arrow, current zone pill, and `M` keycap hint).
   - Polls `worldState.body` at 10 Hz when uncontrolled or renders controlled `playerPos`/`playerHeading` props; tapping invokes `onOpenMap`.
3. `apps/world/src/hud/WorldMapModal.tsx`
   - Interactive full World Fast-Travel Map modal (`role="dialog"`, `aria-modal="true"`) toggled by `M` key (ignored inside `<input>`, `<textarea>`, `<select>`, and `contentEditable`) or by tapping `Minimap`.
   - Clicking any zone waypoint (interactive SVG map pin or fast-travel zone card) fires `onTeleport(waypoint)` and closes cleanly; `Escape` and backdrop clicks close cleanly.
   - Visitor mode explicitly badges `Privacy Vaults Airlock` as **Sealed** (`Visitor Mode · Vault Sealed`).
4. `apps/world/src/hud/world-map.css`
   - Consumes `apps/world/src/hud/theme/tokens.css` Deep Space Slate & Telemetry Cyan tokens, WCAG 2.1 AA contrast (`>= 4.5:1`), `min-width: 44px; min-height: 44px;` on all interactive targets (`48px` on zone cards/mobile), responsive zero-overflow layout across `1440x900`, `390x844`, and `844x390`, and `@media (prefers-reduced-motion: reduce)`.
5. `apps/world/tests/world-map.test.ts`
   - 9 Vitest tests proving all 8 canonical waypoints match mounted 3D anchors and project cleanly, `computeNearestZone` matches each anchor and teleport landing, heading arrow rotation matches `physics.ts`, `M` toggles modal and ignores editable inputs while `Escape` closes, clicking pins/cards invokes `onTeleport` and closes cleanly, visitor mode marks Privacy Vaults Sealed fail-closed, SSR ARIA markup is leak-free, and static anti-slop gate passes with 0 errors.

## Verification Commands & Real Outputs

### 1. Vitest Suite (`apps/world/tests/world-map.test.ts`)

```powershell
Push-Location apps/world; npx.cmd vitest run tests/world-map.test.ts; Pop-Location
```

```text
 RUN  v3.2.7 apps/world

 ✓ tests/world-map.test.ts (9 tests) 38ms

 Test Files  1 passed (1)
      Tests  9 passed (9)
   Duration  1.65s
```

### 2. Vitest Regression (`tests/world-map.test.ts` + `tests/ui-quality.test.ts`)

```powershell
Push-Location apps/world; npx.cmd vitest run tests/world-map.test.ts tests/ui-quality.test.ts; Pop-Location
```

```text
 RUN  v3.2.7 apps/world

 ✓ tests/ui-quality.test.ts (17 tests) 22ms
 ✓ tests/world-map.test.ts (9 tests) 41ms

 Test Files  2 passed (2)
      Tests  26 passed (26)
   Duration  1.16s
```

### 3. TypeScript Strict Typecheck

```powershell
npx.cmd tsc -p apps/world/tsconfig.json --noEmit
```

```text
Command exited with code 0 (0 errors).
```

### 4. UI Quality Gate (`apps/world/scripts/ui-quality.mjs --static-only`)

```powershell
node apps/world/scripts/ui-quality.mjs --static-only
```

```text
== Phase 1: Design Token WCAG 2.1 AA Contrast ==
  PASS 19 semantic palette pairs checked (0 failure(s))
== Phase 2: Static Anti-Slop Scan ==
  PASS 36 file(s) scanned across apps/world/src/hud, apps/world/src/portfolio2d, apps/world/src/hub -> 0 error(s), 9 tracked baseline waiver(s)
UI QUALITY GATE: PASS
```

### 5. Production Build & Privacy Scan (`scripts/privacy-scan.mjs`)

```powershell
npm.cmd run -w @sdt/world build
node scripts/privacy-scan.mjs
node scripts/privacy-scan.mjs apps/world/src/hud/map/model.ts apps/world/src/hud/Minimap.tsx apps/world/src/hud/WorldMapModal.tsx apps/world/src/hud/world-map.css apps/world/tests/world-map.test.ts docs/results/SDT-UI-004.md
```

```text
✓ 152 modules transformed.
✓ built in 3.62s
privacy-scan: PASS, 77 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
privacy-scan: PASS, 6 file(s) scanned in apps/world/src/hud/map/model.ts, apps/world/src/hud/Minimap.tsx, apps/world/src/hud/WorldMapModal.tsx, apps/world/src/hud/world-map.css, apps/world/tests/world-map.test.ts, docs/results/SDT-UI-004.md, 0 findings, 0 allowlisted.
```
