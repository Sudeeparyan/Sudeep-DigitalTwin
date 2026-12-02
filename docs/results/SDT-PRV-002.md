# SDT-PRV-002 — Zone 6 Biometric Privacy Vaults Result

- **Task ID:** `SDT-PRV-002`
- **Branch:** `task/SDT-PRV-002`
- **Milestone:** `SDT-M6`
- **Design Spec:** `docs/plans/05-PRIVACY-WORLD-AND-VAULT-SECURITY.md`, `docs/plans/briefs/SDT-PRV-002.md`

## Deliverables

1. `apps/world/src/world/zones/vault/model.ts`
   - Pure TypeScript domain model & fail-closed state machine (zero Three.js, React, or DOM imports per `AGENTS.md` R13).
   - Anchored West at `[-44, 0, 0]`, matching the Command Nexus West `Z6` portal target in `apps/world/src/world/zones/nexus/model.ts`.
   - Public door catalog (`PUBLIC_VAULT_DOORS`) conforms strictly to `packages/world-data/schema/vault-door.schema.json` (`sdt.vault-door/1`) with zero private room contents or paths.
   - `vaultAirlockReducer`: `sealed` -> `challenging` -> `unlocking` -> `open` (plus `locked_out` after 3 failed biometric attempts and `error` for transport failures), with inactivity auto-relock and session TTL expiration.
   - Fail-closed guards: `canEnterVault(state, nowMs)` and `resolveVisibleVaultRooms(state, nowMs)` return `false` / `[]` whenever `phase !== "open"`, `!ownerSessionValid`, or session/inactivity expired; `isAirlockCollisionActive(state, nowMs)` holds the solid collision barrier until the blast doors open past 75%.
   - HTTP client adapter (`createVaultPrivacyClient`) matching `services/jarvis-core/app/privacy/routes.py` (`/v1/jarvis/privacy/doors`, `/webauthn/challenge` with graceful 404 fallback to `/webauthn/authenticate/options`, `/webauthn/verify`, `/rooms/{room_id}`, `/rooms/{room_id}/lock` with `x-vault-session` header and `cache: "no-store"`), plus injectable `createMockVaultPrivacyClient`, `performOwnerUnlockFlow`, and `performOwnerLockFlow`.
   - `estimateVaultDrawCalls(isOpen, streamedRoomCount)` enforcing `<= 4` draw calls when sealed (`interiorMounted: false`) and `<= 6` draw calls when open with 3 streamed owner chambers.
2. `apps/world/src/world/zones/vault/PrivacyVaults.tsx`, `apps/world/src/world/zones/vault/index.ts`, and thin re-export `apps/world/src/world/zones/PrivacyVaults.tsx`
   - React Three Fiber component rendering the sealed Sentinel Biometric Airlock in visitor mode (merged obsidian shell/platform/buttresses, instanced split blast-door leaves firmly shut, holographic biometric scanner ring, instanced Sentinel status crown & flanking beacons — strictly 4 draw calls).
   - Owner-only `<OwnerVaultInterior>` subcomponent (2 `InstancedMesh` batches: chamber plinths + decrypted holo beacons -> 6 draw calls total) is mounted ONLY when `canEnterVault(state)` is true and decrypted rooms have streamed from the API.
   - Exposes non-React bridge `privacyVaultStore`, browser WebAuthn assertion helper `requestBrowserWebAuthnAssertion`, and WCAG 2.1 AA compact HUD helper `VaultAirlockPrompt` (48px primary / 44px secondary touch targets, zero anti-slop findings).
3. `apps/world/tests/zone-vault.test.ts`
   - 14 Vitest unit & integration tests covering anchor alignment, `sdt.vault-door/1` schema validation, R13 pure isolation, visitor fail-closed state & SSR output, forged WebAuthn rejection & lockout cooldown, valid owner unlock + 3-chamber streaming + blast-door motion + immediate memory purge on lock/timeout, live HTTP route adapter + fallback, R14 draw-call budgets (`4` sealed / `6` open), R16 token hygiene, and UI anti-slop static check.

## Verification Commands & Real Outputs

### 1. Targeted Vitest Suite (`tests/zone-vault.test.ts`)

```powershell
Push-Location apps/world
npx.cmd vitest run tests/zone-vault.test.ts
Pop-Location
```

```text
 ✓ tests/zone-vault.test.ts (14 tests) 49ms

 Test Files  1 passed (1)
      Tests  14 passed (14)
   Duration  1.22s
```

### 2. Full `@sdt/world` Vitest Suite

```powershell
Push-Location apps/world
npx.cmd vitest run
Pop-Location
```

```text
 Test Files  21 passed (21)
      Tests  173 passed (173)
   Duration  3.98s
```

### 3. TypeScript Strict Typecheck

```powershell
npx.cmd tsc -p apps/world/tsconfig.json --noEmit
```

```text
Exit code: 0 (0 errors)
```

### 4. Production Build & Privacy Scan (`AGENTS.md` R16 / R21)

```powershell
npm.cmd run -w @sdt/world build
node scripts/privacy-scan.mjs
node scripts/privacy-scan.mjs apps/world/src/world/zones/vault apps/world/src/world/zones/PrivacyVaults.tsx apps/world/tests/zone-vault.test.ts
```

```text
✓ 139 modules transformed.
✓ built in 4.46s
privacy-scan: PASS, 77 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
privacy-scan: PASS, 5 file(s) scanned in apps/world/src/world/zones/vault, apps/world/src/world/zones/PrivacyVaults.tsx, apps/world/tests/zone-vault.test.ts, 0 findings, 0 allowlisted.
```

### 5. UI Quality Gate (Static Checks)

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

## Draw-Call Budget Summary (`AGENTS.md` R14)

| Mode | Draw Calls | Budget Ceiling | Owner Interior Mounted |
|---|---:|---:|---|
| Visitor / Sealed | 4 | `<= 4` | No (0 interior meshes) |
| Owner / Unlocked (3 chambers) | 6 | `<= 6` | Yes (2 instanced interior batches) |
