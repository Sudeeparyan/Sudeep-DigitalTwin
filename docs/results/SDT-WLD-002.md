# Result — `SDT-WLD-002`: Upgraded Command Nexus (`Z1`) Central Hub

- **Date:** 2026-12-02 · **Branch:** `task/SDT-WLD-002` · **Brief:** [SDT-WLD-002](../plans/briefs/SDT-WLD-002.md)
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../plans/01-3D-WORLD-ZONES-AND-230-REPOS.md)

## Deliverables

- `apps/world/src/world/zones/nexus/model.ts`:
  - Pure TypeScript domain module (`AGENTS.md` R13, zero Three.js or React imports).
  - **4 Holographic KPI Dashboard Pillars** around the inner plaza ring (`r = 5.4 m`, clear of `CORE`, `SPAWN`, `DESK_PADS`, and portals):
    - `public-repos`: **232** (`97 Original · 135 Forks`) computed from `packages/world-data/repos/repos.json`.
    - `flagship-labs`: **12** curated public non-peer flagship labs from `packages/world-data/repos/repos.json`.
    - `active-agent-crew`: **5** stylized AI hero robots (`Jarvis Prime`, `Opus-01`, `Gemini-Scout`, `Sonnet-Unit`, `Librarian-L5`; `AGENTS.md` R15).
    - `current-role-focus`: strictly public role & focus facts derived from `packages/world-data/biography/biography.json` (`AI and Forward-Deployed Engineer · Dublin, Ireland`, `Soliton Technologies`, `National College of Ireland`).
  - **6 Zone Portal Beacons** around the plaza rim (`r = 16 m`), preserving exact coordinates of the 4 base portals in `apps/world/src/domain/layout.ts` and framing the south `SPAWN` arrival walkway:
    - `z2-odyssey` (**Career Odyssey**, `(-11.31, 0, 11.31)`, `#f59e0b`, target `[-36, 0, 36]`)
    - `z3-archipelago` (**GitHub Archipelago**, `(11.31, 0, -11.31)`, `#22d3ee`, target `[30, 8, -30]`)
    - `z4-forge` (**Skill Forge**, `(16, 0, 0)`, `#10b981`, target `[44, 0, 0]`)
    - `z5-horizon` (**Future Horizon**, `(0, 0, -16)`, `#a78bfa`, target `[0, 4, -52]`)
    - `z6-chrono-mirror` (**Chrono Mirror**, `(-16, 0, 0)`, `#38bdf8`, target `[-44, 0, 0]`)
    - `z7-agent-office` (**Agent Office**, `(11.31, 0, 11.31)`, `#fb7185`, target `[36, 0, 36]`)
  - **Central Jarvis Prime Energy Core** anchored to `CORE` (`(0, 0)`, `r = 2.2`, `top = 6`) with 3 concentric instanced orbital energy rings, plus **5 Hero Robot Desk Pad Anchors** matched 1:1 to `DESK_PADS` in `apps/world/src/domain/layout.ts` and `HERO_CREW` in `apps/world/src/world/agents/heroCrew.ts`.
  - Pure spatial validator (`validateNexusLayout`), public-only privacy checker (`verifyNexusPublicOnly`), deterministic animation solvers (`computeOrbitalRingTransform`, `computeKpiScreenPulse`, `computePortalBeaconPulse`), and R14 draw-call estimator (`estimateNexusDrawCalls`) asserting strictly `<= 5` instanced draw calls.
- `apps/world/src/world/zones/nexus/CommandNexus.tsx`:
  - React Three Fiber component rendering all KPI terminal columns, floating translucent KPI screens, glowing interactive Zone Portal arches (`onSelectPortal`, `onHoverPortal`), hero robot desk pad anchors (`onSelectDeskPad`), and animated Jarvis Prime orbital energy rings in **5 `THREE.InstancedMesh` draw calls** with zero per-frame allocations in `useFrame` and full `BufferGeometry` disposal on unmount.
  - Exports `commandNexusStore` lightweight non-React HUD bridge.
- `apps/world/src/world/zones/nexus/index.ts`: Barrel export.
- `apps/world/tests/zone-nexus.test.ts`: Vitest suite (9 tests) covering R13 pure isolation, deterministic KPI stats, private-shell/peer exclusion, all 6 Zone Portal beacons, 1:1 `CORE` & `DESK_PADS` anchoring, zero overlap with `SPAWN`/`CORE`/`DESK_PADS`, `<= 5` instanced draw calls (both estimator and TSX static check), animation determinism, and zero private fields.

## Verification (real command outputs)

```text
$ npm.cmd run -w @sdt/world check
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit
(exit 0)

$ npm.cmd run -w @sdt/world test -- tests/zone-nexus.test.ts
 ✓ tests/zone-nexus.test.ts (9 tests) 86ms
 Test Files  1 passed (1)
      Tests  9 passed (9)

$ npm.cmd run -w @sdt/world test
 Test Files  14 passed (14)
      Tests  111 passed (111)

$ node scripts/privacy-scan.mjs apps/world/src/world/zones/nexus apps/world/tests/zone-nexus.test.ts docs/results/SDT-WLD-002.md
privacy-scan: PASS, 5 file(s) scanned in apps/world/src/world/zones/nexus, apps/world/tests/zone-nexus.test.ts, docs/results/SDT-WLD-002.md, 0 findings, 0 allowlisted.
```

## Draw-Call Budget Summary (`AGENTS.md` R14)

| Instanced Batch | Draw Calls | Instances | Notes |
|---|---:|---:|---|
| `nexus-kpi-columns` (`InstancedMesh`) | 1 | 4 | Merged plinth + fluted spire + emitter crown; per-instance accent color |
| `nexus-kpi-screens` (`InstancedMesh`) | 1 | 4 | Translucent holographic KPI display panes with deterministic pulse |
| `nexus-portal-arches` (`InstancedMesh`) | 1 | 6 | Merged torus portal ring + side pylons + floor plinth; interactive fast-travel callbacks |
| `nexus-desk-anchors` (`InstancedMesh`) | 1 | 5 | Merged halo collar + console bars anchored 1:1 to `DESK_PADS` |
| `nexus-orbital-core` (`InstancedMesh`) | 1 | 3 | Multi-axis Jarvis Prime orbital energy rings around `CORE` |
| **Total** | **5** | **22** | Strictly `<= 5` (`<= 6`, leaving full headroom under `< 100` world budget) |
