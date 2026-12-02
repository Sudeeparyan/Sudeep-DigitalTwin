# SDT-UI-007 Result — Owner Memory Cinema & Public Learning Log

- **Task ID:** `SDT-UI-007`
- **Branch:** `lane/sonnet/SDT-UI-007`
- **Status:** Complete (ready for Coordinator integration into `Hud.tsx` / 2D views on `main`)

## Deliverables

1. `apps/world/src/hud/memory-cinema/model.ts`
   - Pure TypeScript domain model (`AGENTS.md` R13 — zero React, DOM, or Three.js dependencies) strictly separating **Owner Memory Cinema** (`OwnerWatchNote`, `WatchNoteFrontmatter` aligned with `packages/world-data/schema/watch-note.schema.json`, `WatchNoteKeyMoment`, `WatchNoteKeyframe`, `VideoRecallMoment`) from **Public Learning Log** (`PublicLearningCard`, `PUBLIC_LEARNING_LOG`).
   - Strict privacy boundary guards (`canAccessOwnerCinema`, `resolveVisibleOwnerNotes`, `resolveVisibleRecallMoments`, `getPrivacyBoundaryBadge`) and pure reducer (`memoryCinemaReducer`) that immediately purges any private owner state upon scope downgrade to visitor.
   - Timestamped playback deep-link helpers (`buildTimestampJumpUrl`, `formatTimestamp`, `formatTimestampParam`, `parseTimestampSeconds`) formatting `?t=<sec>` URLs and `?t=<sec>s` jump labels for YouTube, generic HTTP(S), and local video IDs.
   - Strict public-only sanitizer & auditor (`auditPublicLearningCard`, `sanitizePublicLearningLog`) rejecting private WatchNote fields, vault/local path tokens, personal video URLs, canary tokens, API key shapes, PEM blocks, emails, and unpromoted items (`AGENTS.md` R16/R25).
2. `apps/world/src/hud/memory-cinema/api.ts`
   - Typed client (`createMemoryCinemaClient`) for `GET /v1/jarvis/video/notes`, `GET /v1/jarvis/video/recall`, and `POST /v1/jarvis/video/ingest` plus `getPublicLearningLog`.
   - Defense-in-depth visitor gate: visitor mode never calls private video endpoints and immediately returns `{ ok: false, locked: true, notes: [], moments: [] }`. HTTP 401/403 responses immediately lock Owner Cinema; network/offline errors return structured responses without throwing.
3. `apps/world/src/hud/memory-cinema/MemoryCinemaPanel.tsx` & `apps/world/src/hud/memory-cinema/memory-cinema.css`
   - Accessible, responsive HUD drawer (`variant="drawer"`) and 2D embedded view (`variant="embedded"`) supporting desktop (`1440x900`), mobile portrait (`390x844`), and mobile landscape (`844x390`).
   - Full keyboard support (`Escape` closes drawer and restores focus, `ArrowLeft`/`ArrowRight`/`Home`/`End` navigate tabs, non-Escape keys stop propagation to prevent 3D movement bleed).
   - Clear privacy boundary badge (`Public Only · Vault Locked` vs `Owner Vault Unlocked`), Public Learning Log search & topic filters, Visitor Vault Lock Screen on Owner Cinema, and authenticated Owner Cinema features (`?t=<sec>s` timestamp jump buttons, keyframe strip gallery, semantic recall strip, depth/text filtering, and quick video ingest form).
4. `apps/world/src/hud/memory-cinema/index.ts`
   - Public barrel export for `MemoryCinemaPanel`, client API, domain model, sanitizer, reducer, and types.
5. `apps/world/tests/memory-cinema.test.ts`
   - 10 Vitest tests verifying visitor isolation (network + SSR markup + scope downgrade purge), Owner Cinema WatchNote rendering, search/depth filtering, `?t=<sec>` jump URL formatting, Bearer-authenticated client requests & 403 lockout, `watch-note.schema.json` frontmatter validation, and strict Public Learning Log sanitization.

## Coordinator Integration Note

Shared entrypoints (`apps/world/src/hud/Hud.tsx`, `apps/world/src/App.tsx`, etc.) were intentionally left untouched per task scope. To mount inside the 3D HUD:

```tsx
import { MemoryCinemaPanel } from "./memory-cinema";
// Inside Hud():
<MemoryCinemaPanel callerScope="visitor" ownerAuthenticated={false} />
```

Or embedded inside a 2D view:

```tsx
import { MemoryCinemaPanel } from "../hud/memory-cinema";
<MemoryCinemaPanel variant="embedded" callerScope="visitor" ownerAuthenticated={false} />
```

## Verification Commands & Real Outputs

### 1. TypeScript Check (`npm.cmd run -w @sdt/world check`)

```text
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit
```

Exit code: `0`

### 2. Targeted Vitest Suite (`npm.cmd run -w @sdt/world test -- tests/memory-cinema.test.ts`)

```text
> @sdt/world@0.1.0 test
> vitest run tests/memory-cinema.test.ts

 ✓ tests/memory-cinema.test.ts (10 tests) 61ms

 Test Files  1 passed (1)
      Tests  10 passed (10)
```

Exit code: `0`

### 3. Full `@sdt/world` Vitest Suite (`npm.cmd run -w @sdt/world test`)

```text
> @sdt/world@0.1.0 test
> vitest run

 ✓ tests/controls.test.ts (7 tests) 13ms
 ✓ tests/physics.test.ts (8 tests) 18ms
 ✓ tests/protagonist.test.ts (3 tests) 17ms
 ✓ tests/layout.test.ts (6 tests) 72ms
 ✓ tests/fixture.test.ts (5 tests) 141ms
 ✓ tests/hub.test.ts (6 tests) 69ms
 ✓ tests/memory-cinema.test.ts (10 tests) 95ms
 ✓ tests/twin-hud.test.ts (13 tests) 114ms
 ✓ tests/portfolio2d.test.ts (9 tests) 436ms

 Test Files  9 passed (9)
      Tests  67 passed (67)
```

Exit code: `0`

### 4. Privacy Scan (`node scripts/privacy-scan.mjs`)

```text
$ node scripts/privacy-scan.mjs apps/world/src/hud/memory-cinema apps/world/tests/memory-cinema.test.ts docs/results/SDT-UI-007.md
privacy-scan: PASS, 7 file(s) scanned in apps/world/src/hud/memory-cinema, apps/world/tests/memory-cinema.test.ts, docs/results/SDT-UI-007.md, 0 findings, 0 allowlisted.
```

Exit code: `0`
