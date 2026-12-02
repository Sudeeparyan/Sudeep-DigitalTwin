# Result — `SDT-QA-004`: Full End-to-End World Regression Suite

- **Task ID:** `SDT-QA-004`
- **Branch:** `lane/sonnet/SDT-QA-004`
- **Deliverables:**
  - `apps/world/scripts/e2e-world.mjs`
  - `apps/world/tests/e2e-world.spec.ts`
  - `apps/world/vite.config.ts` (included `tests/**/*.spec.ts` in Vitest runner)
  - `docs/results/SDT-QA-004.md`

## Summary

Implemented the full end-to-end world regression suite (`apps/world/scripts/e2e-world.mjs`) and matching Vitest contract spec (`apps/world/tests/e2e-world.spec.ts`), verifying:
- **All 3 viewports (`1440x900`, `390x844`, `844x390`):** 232 public repo islands mounted, draw calls strictly `< 100` (`62`, `54`, `64`), zero horizontal overflow, 0 console/page errors.
- **All 8 canonical 3D zones & fast-travel teleportation:** `z1-nexus`, `z2-odyssey`, `z3-archipelago`, `z4-forge`, `z5-horizon`, `z6-chrono-mirror`, `z6-privacy` (verified sealed in visitor mode), and `z7-agent-office`, with draw calls remaining `< 100` (`50`–`61`) after teleportation.
- **All 5 major HUD drawers:** `Jarvis Twin`, `Voice` (verified `Public Synthetic Voice` Q14 visitor lock), `Cinema`, `Workforce`, and `Repos` (verified live search filtering `TRACE`), each opening and closing cleanly.
- **3-Lane Spline Runner Mode (`SDT-MOB-002`):** keyboard steering (`A`/`D`/`Space`), active draw calls `64` (`< 100`), clean exit.
- **60/60 Deterministic Capture:** stepped `60/60` frames via `window.__world.captureBegin/captureStep/captureEnd` (displacement `7.87 m`, yaw `0.25 rad`, peak draw calls `62 < 100`).
- **2D Parity Routes (`/#portfolio`, `/#hub`):** semantic `<main>` landmarks and zero console/page errors.

During live execution, the suite caught `JarvisSpatialHud` dialing `ws://127.0.0.1:8040` on static visitor builds without a live backend URL; resolved cleanly on `main` (`6d3a7d5`) so Option A static builds stay in `offline_fallback` with 0 console errors.

## Verification Commands & Exact Outputs

### 1. Vitest Contract Spec
```text
$ npx.cmd vitest run tests/e2e-world.spec.ts
 ✓ tests/e2e-world.spec.ts (3 tests) 334ms
 Test Files  1 passed (1)
      Tests  3 passed (3)
```

### 2. Live Playwright Full-World E2E Regression
```text
$ node apps/world/scripts/e2e-world.mjs

=== Viewport: desktop-1440x900 ===
  ok   [desktop-1440x900] 232 public repo islands mounted
  ok   [desktop-1440x900] draw calls 62 (< 100), 112450 triangles
  ok   [desktop-1440x900] zero horizontal overflow (1440 <= 1440)
  ok   [desktop-1440x900] zone waypoint present: z1-nexus .. z7-agent-office (8/8)
  ok   [desktop-1440x900] Privacy Vaults airlock sealed in visitor mode
  ok   [desktop-1440x900] teleported to z3-archipelago (50), z4-forge (53), z7-agent-office (61), z1-nexus (60)
  ok   [desktop-1440x900] HUD drawers opened & closed cleanly: Jarvis Twin, Voice HUD (Q14 verified), Memory Cinema, Agent Workforce, Repo Explorer (TRACE search verified)
  ok   [desktop-1440x900] Runner keyboard steering moved to lane=Left, draw calls 64 (< 100), exited cleanly
  ok   [desktop-1440x900] 60/60 deterministic capture stepped 60/60 frames (advanced=180), displacement=7.87 m, yaw=0.25 rad, peak draw calls 62 (< 100)
  ok   [desktop-1440x900] 0 console/page errors

=== Viewport: phone-390x844 ===
  ok   [phone-390x844] 232 public repo islands mounted, draw calls 54 (< 100), zero horizontal overflow, 0 console/page errors

=== Viewport: phone-landscape-844x390 ===
  ok   [phone-landscape-844x390] 232 public repo islands mounted, draw calls 64 (< 100), zero horizontal overflow, 0 console/page errors

=== 2D Parity Routes ===
  ok   [parity-portfolio] /#portfolio rendered semantic <main> with Sudeep portfolio content
  ok   [parity-hub] /#hub rendered semantic <main> with Agent Hub catalog
  ok   [parity-routes] 0 console/page errors on parity routes

SDT-QA-004 FULL WORLD E2E PASSED (3 viewports, 8 zones, 5 HUD drawers, Runner, 60/60 capture, /#portfolio, /#hub, 0 errors)
```

### 3. Privacy Scan
```text
$ node scripts/privacy-scan.mjs apps/world/scripts/e2e-world.mjs apps/world/tests/e2e-world.spec.ts
privacy-scan: PASS, 2 file(s) scanned in apps/world/scripts/e2e-world.mjs, apps/world/tests/e2e-world.spec.ts, 0 findings, 0 allowlisted.
```
