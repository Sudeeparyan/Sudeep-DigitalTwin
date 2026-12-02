# SDT-WLD-010 — Island Trailer Holo-Screens (`apps/world/src/world/trailers/`)

- **Task ID:** `SDT-WLD-010`
- **Branch:** `task/SDT-WLD-010`
- **Design Reference:** `docs/plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md` (§5.6)
- **Rules Verified:** `AGENTS.md` R13 (pure domain logic), R14 (`< 100` draw calls; strictly `<= 2` standard / `<= 1` posters-only), R16/R21 (zero private leaks), R19 (real outputs only)

## Deliverables

1. `apps/world/src/world/trailers/model.ts` — Pure TypeScript domain module (zero Three.js / React imports):
   - Reads and sanitizes all 13 trailer entries from `apps/world/public/trailers/trailers.json` (`12` flagship labs + `1` `SDT-M1` world milestone trailer for `Sudeep-DigitalTwin`), supporting injected manifests (`sdt.trailer-catalog/1` & `sdt.trailer-manifest/1`) and async `loadTrailerManifest()`.
   - Maps all 13 trailers onto their exact `packages/world-data/repos/repos.json` island coordinates (matching `RepoIslands` / `RepoArchipelago`), computing inward-facing billboard transforms, 16:9 dimensions (`3.84m x 2.16m`), non-z-fighting `videoPosition` normal offsets (`+0.035m`), and a deterministic `4x4` shared poster atlas UV layout (`computePosterAtlasLayout`).
   - Pure deterministic `selectNearestTrailer(playerPos, billboards, options)` assigning the single shared `VideoTexture` slot to the nearest island within `<= 28m` (supporting both `{ x, y, z }` and `{ pos: { x, y, z } }`, deterministic tie-breaking, and optional boundary hysteresis).
   - Pure `resolvePlaybackMode({ isMobile, reducedMotion, lowPower, muted, userGestured, documentHidden })`:
     - Low-power or `prefers-reduced-motion` enforces `posters-only` (`allowVideoAllocation: false`, `maxActiveVideos: 0`).
     - Mobile (`390x844` / `844x390` touch) enforces `muted: true`, `playsInline: true`, `loop: true`, `preload: "none"`, `maxActiveVideos: 1` on the single nearest island only (with tap-to-unmute after `userGestured: true`).
   - Pure `estimateTrailerDrawCalls()` proving strictly `<= 2` draw calls (`1` InstancedMesh poster atlas + `1` shared `VideoTexture` overlay quad; `<= 1` draw call in low-power / reduced-motion `posters-only` mode).
2. `apps/world/src/world/trailers/TrailerHoloScreens.tsx` & `apps/world/src/world/trailers/index.ts` — React Three Fiber component & barrel exports:
   - Renders all poster billboards via `1` `InstancedMesh` backed by a shared 2D canvas poster atlas (procedural fallback cards rendered immediately; WebP posters loaded asynchronously into each tile slot).
   - Allocates at most `1` hidden `<video>` element + `1` `THREE.VideoTexture` overlay mesh (strictly omitted in low-power / reduced-motion modes), repositions it onto whichever island is nearest to `worldState.body`, pauses cleanly when out of range or tab hidden, and disposes video, textures, geometries, and materials on unmount.
   - Exposes `trailerScreenStore` (non-React subscribe/publish bridge) for HUD and test inspection of active nearest island and playback state.
3. `apps/world/tests/trailers.test.ts` — 8 Vitest unit tests verifying manifest loading (13/13 matched repos & existing WebP posters), `selectNearestTrailer` determinism & range/hysteresis rules, low-power/reduced-motion posters-only enforcement, mobile `390x844` / `844x390` muted + `playsInline` policy, draw-call budgets (`<= 2` standard, `<= 1` posters-only even at 200 islands), `trailerScreenStore` bridge, and zero private leaks.

## Verification Commands & Real Outputs

### 1. Trailer Unit Tests (`apps/world/tests/trailers.test.ts`)

```text
$ Set-Location apps/world; npx.cmd vitest run tests/trailers.test.ts
 ✓ tests/trailers.test.ts (8 tests) 47ms

 Test Files  1 passed (1)
      Tests  8 passed (8)
   Duration  1.11s
```

### 2. Full `@sdt/world` Unit Test Suite

```text
$ Set-Location apps/world; npx.cmd vitest run
 Test Files  21 passed (21)
      Tests  167 passed (167)
   Duration  4.31s
```

### 3. TypeScript Strict Typecheck

```text
$ npx.cmd tsc -p apps/world/tsconfig.json --noEmit
(exit code 0, 0 errors)
```

### 4. Production Build (`@sdt/world`) & Standalone Vite Bundle Check

```text
$ npm.cmd run -w @sdt/world build
✓ 139 modules transformed.
✓ built in 6.28s
```

Standalone Vite bundle verification of `apps/world/src/world/trailers/index.ts`:
- `11 modules transformed`, `built in 250ms`
- Minified bundle size: `312,544 bytes`, `0` privacy findings

### 5. Privacy Scan (`scripts/privacy-scan.mjs`)

```text
$ node scripts/privacy-scan.mjs
privacy-scan: PASS, 77 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.

$ node scripts/privacy-scan.mjs apps/world/src/world/trailers apps/world/tests/trailers.test.ts apps/world/public/trailers docs/results/SDT-WLD-010.md
privacy-scan: PASS, 20 file(s) scanned in apps/world/src/world/trailers, apps/world/tests/trailers.test.ts, apps/world/public/trailers, docs/results/SDT-WLD-010.md, 0 findings, 0 allowlisted.
```
