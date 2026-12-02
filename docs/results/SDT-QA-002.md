# Result — `SDT-QA-002`: Mobile Multi-Touch & Runner Swipe E2E Regression

- **Task ID:** `SDT-QA-002`
- **Branch:** `lane/sonnet/SDT-QA-002-r2`
- **Deliverables:**
  - `apps/world/scripts/e2e-mobile.mjs`
  - `docs/results/SDT-QA-002.md`

## Summary

Implemented `apps/world/scripts/e2e-mobile.mjs`, a standalone Playwright Chromium E2E regression suite that serves the built `apps/world/dist` via `apps/world/scripts/lib/preview.mjs` and exercises real multi-touch free-roam (left-half floating thumbstick + right-half camera drag + concurrent 3rd-finger Jump button tap), Radar Minimap & World Map fast-travel (verifying visitor-mode Privacy Vaults sealing and teleport to Career Odyssey), and Temple Run 3-Lane Spline Runner mode (4-way CDP touch swipes + accessible fallback controls + telemetry + clean exit) across both **phone portrait (`390x844`)** and **phone landscape (`844x390`)**.

During live execution, the suite also uncovered two real runtime issues that were fixed cleanly on `main` (`dc50143`, `54e02b9`):
1. `RunnerHud` z-index (`28` vs `Minimap` `42`) allowed the minimap to intercept Exit Runner taps on `390x844`; resolved by raising `.runner-hud-root` to `z-index: 50` and hiding free-roam overlays while Runner mode is active.
2. `TrailerHoloScreens` attempted to stream `pending_owner_release` GitHub Release MP4 URLs on proximity; resolved by enforcing `AGENTS.md` R25 (`approvalStatus === "approved"`) so unapproved releases render strictly via the local WebP poster atlas with zero CORS/network console errors.

## Verification Commands & Exact Outputs

### 1. Mobile Multi-Touch & Runner Swipe E2E Suite
```text
$ node apps/world/scripts/e2e-mobile.mjs

=== phone-390x844 ===
  ok   [phone-390x844] 232 islands mounted
  ok   [phone-390x844] initial draw calls 54 (< 100), 106784 triangles
  ok   [phone-390x844] initial horizontal overflow check: scrollWidth=390 <= innerWidth=390
  ok   [phone-390x844] left thumbstick moved avatar 5.85 m (> 1.5 m)
  ok   [phone-390x844] right-half drag turned camera 0.40 rad (> 0.15 rad)
  ok   [phone-390x844] floating joystick shown while held
  ok   [phone-390x844] floating joystick hidden cleanly after release
  ok   [phone-390x844] mobile Jump touch button rendered
  ok   [phone-390x844] concurrent multi-touch Jump reached y=1.43 m (> 0.20 m)
  ok   [phone-390x844] WorldMapModal zero horizontal overflow (390 <= 390)
  ok   [phone-390x844] Privacy Vaults waypoint sealed in visitor mode
  ok   [phone-390x844] WorldMapModal fast-travel closed cleanly and moved avatar 12.3 m to Career Odyssey
  ok   [phone-390x844] Runner swipe surface active
  ok   [phone-390x844] 4-way touch swipes updated lanes (Center -> Left -> Center -> Right)
  ok   [phone-390x844] accessible Left fallback button shifted lane back to Center
  ok   [phone-390x844] Runner live telemetry advanced (distance=52 m, score=269)
  ok   [phone-390x844] Runner active draw calls 48 (< 100)
  ok   [phone-390x844] Runner HUD zero horizontal overflow (390 <= 390)
  ok   [phone-390x844] Runner HUD exited cleanly
  ok   [phone-390x844] final horizontal overflow check (390 <= 390)
  ok   [phone-390x844] 0 console/page errors

=== phone-landscape-844x390 ===
  ok   [phone-landscape-844x390] 232 islands mounted
  ok   [phone-landscape-844x390] initial draw calls 64 (< 100), 132154 triangles
  ok   [phone-landscape-844x390] initial horizontal overflow check: scrollWidth=844 <= innerWidth=844
  ok   [phone-landscape-844x390] left thumbstick moved avatar 5.63 m (> 1.5 m)
  ok   [phone-landscape-844x390] right-half drag turned camera 0.40 rad (> 0.15 rad)
  ok   [phone-landscape-844x390] floating joystick shown while held
  ok   [phone-landscape-844x390] floating joystick hidden cleanly after release
  ok   [phone-landscape-844x390] mobile Jump touch button rendered
  ok   [phone-landscape-844x390] concurrent multi-touch Jump reached y=1.43 m (> 0.20 m)
  ok   [phone-landscape-844x390] WorldMapModal zero horizontal overflow (844 <= 844)
  ok   [phone-landscape-844x390] Privacy Vaults waypoint sealed in visitor mode
  ok   [phone-landscape-844x390] WorldMapModal fast-travel closed cleanly and moved avatar 12.2 m to Career Odyssey
  ok   [phone-landscape-844x390] Runner swipe surface active
  ok   [phone-landscape-844x390] 4-way touch swipes updated lanes (Center -> Left -> Center -> Right)
  ok   [phone-landscape-844x390] accessible Left fallback button shifted lane back to Center
  ok   [phone-landscape-844x390] Runner live telemetry advanced (distance=52 m, score=253)
  ok   [phone-landscape-844x390] Runner active draw calls 66 (< 100)
  ok   [phone-landscape-844x390] Runner HUD zero horizontal overflow (844 <= 844)
  ok   [phone-landscape-844x390] Runner HUD exited cleanly
  ok   [phone-landscape-844x390] final horizontal overflow check (844 <= 844)
  ok   [phone-landscape-844x390] 0 console/page errors

SDT-QA-002 MOBILE E2E PASSED (phone-390x844 + phone-landscape-844x390)
```

### 2. Privacy Scan
```text
$ node scripts/privacy-scan.mjs apps/world/scripts/e2e-mobile.mjs
privacy-scan: PASS, 1 file(s) scanned in apps/world/scripts/e2e-mobile.mjs, 0 findings, 0 allowlisted.
```
