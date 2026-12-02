# Result — `SDT-WLD-005`: Skill Forge (`Z4`) Monoliths & XP Engine + Future Horizon (`Z5`) Observatory

- **Date:** 2026-12-02 · **Branch:** `task/SDT-WLD-005` · **Brief:** [SDT-WLD-005](../plans/briefs/SDT-WLD-005.md)
- **Design:** [01-3D-WORLD-ZONES-AND-230-REPOS.md](../plans/01-3D-WORLD-ZONES-AND-230-REPOS.md) · **Rules:** `AGENTS.md` R13 (pure domain logic), R14 (`< 100` draw calls; `<= 5` combined across `Z4`+`Z5`), R16/R21 (zero private leakage)

## Deliverables

- `apps/world/src/world/zones/forge/model.ts`:
  - Pure TypeScript domain module (zero Three.js, React, or DOM imports; runs natively in Vite, Vitest, TypeScript 5.9, and Node 24 ESM).
  - **Skill Forge (`Z4`, East anchor `[40, 0, 0]`):** aggregates live language frequencies from `packages/world-data/repos/repos.json` (`232` public repos: `97` original, `135` forks, `34` learning-shelf repos) and combines them with `packages/world-data/biography/biography.json` (`6` skill groups, projects, certifications) to compute deterministic **XP**, **mastery tier (`Novice | Practitioner | Architect | Principal`)**, **level (`1..10`)**, **streak multiplier (`1.0..1.5`)**, **unlock progress**, crystal monolith geometry transforms, and orbital mastery rings (`20` instanced rings across `6` pillars + central constellation halo).
  - **Future Horizon (`Z5`, North anchor `[0, 0, -44]`):** defines the `3` strictly public North-Star horizon beacons (**Forward-Deployed AI Systems** `6m` @ `5.8m`, **Autonomous Multi-Agent Workforces** `1y` @ `8.6m`, **Spatial Personal Computing** `3y` @ `11.4m`) with ascending milestone elevation pylons (`9` pylons) and animated telescope/horizon rings (`2` observatory aperture rings + `9` beacon milestone rings), plus defensive `isPublicHorizonBeacon` filtering that blocks any `visibility !== "public"` or private Goal-GPS items.
  - **Draw-call budget estimator:** `estimateForgeDrawCalls` & `assertForgeDrawCallBudget` enforcing `<= 3` draw calls for `SkillForge`, `<= 2` for `FutureHorizon`, and `<= 5` combined.
- `apps/world/src/world/zones/forge/SkillForge.tsx`:
  - React Three Fiber component rendering `Z4` in **3 draw calls**: 1 merged vertex-colored octagonal forge deck with inlaid constellation rings & radial conduits, 1 `THREE.InstancedMesh` for faceted hexagonal crystal skill monoliths (`6` instances, clickable via `onSelectMonolith`), and 1 `THREE.InstancedMesh` for animated orbital mastery rings (`20` instances driven by deterministic `worldState.simTime` with zero per-frame allocations).
- `apps/world/src/world/zones/forge/FutureHorizon.tsx`:
  - React Three Fiber component rendering `Z5` in **2 draw calls**: 1 `THREE.InstancedMesh` for the North-Star observatory deck, central plinth, `3` beacon pillars, and `9` milestone elevation pylons (`14` instances, clickable via `onSelectBeacon`), and 1 `THREE.InstancedMesh` for animated telescope aperture & horizon rings (`11` instances).
- `apps/world/src/world/zones/forge/index.ts`: Barrel export for both components and all pure-domain helpers/types.
- `apps/world/tests/zone-forge.test.ts`: Vitest suite (`8` tests) verifying R13 purity, XP/mastery/streak math, deterministic `biography.json` + `repos.json` monolith layout, Future Horizon public-only enforcement, and `<= 5` combined draw-call compliance (both estimator and JSX primitive count).

## Derived Skill Forge Metrics (from `biography.json` + `repos.json`)

| Skill Monolith (`Z4`) | XP | Mastery Tier | Level | Unlocked Rings | Height (m) | Matched Repos (Orig) |
|---|---:|---|---:|---:|---:|---:|
| Programming Languages | 8,375 | `Principal` | 10 | 4 | 9.20 | 159 (64) |
| Artificial Intelligence | 6,569 | `Principal` | 10 | 4 | 9.20 | 105 (36) |
| Web Technologies | 4,499 | `Principal` | 9 | 4 | 8.02 | 77 (41) |
| Tools & Services | 1,492 | `Architect` | 5 | 3 | 4.80 | 5 (3) |
| Cloud Platforms | 998 | `Practitioner` | 4 | 2 | 4.27 | 6 (0) |
| DevOps Tools | 929 | `Practitioner` | 4 | 2 | 4.20 | 6 (0) |

- **Total Forge XP:** `22,862` · **Average Level:** `7` · **Learning-Shelf Forks:** `34`

## Draw-Call Budget Summary (`AGENTS.md` R14)

| Zone / Primitive | Draw Calls | Instances | Budget Limit |
|---|---:|---:|---:|
| `SkillForge` — `forge-deck` (merged vertex-colored `Mesh`) | 1 | 1 | — |
| `SkillForge` — `forge-monoliths` (`InstancedMesh`) | 1 | 6 | — |
| `SkillForge` — `forge-mastery-rings` (`InstancedMesh`) | 1 | 20 | — |
| **`SkillForge` (`Z4`) Subtotal** | **3** | **27** | **`<= 3`** |
| `FutureHorizon` — `horizon-deck-and-beacons` (`InstancedMesh`) | 1 | 14 | — |
| `FutureHorizon` — `horizon-telescope-rings` (`InstancedMesh`) | 1 | 11 | — |
| **`FutureHorizon` (`Z5`) Subtotal** | **2** | **25** | **`<= 2`** |
| **Combined Total (`Z4` + `Z5`)** | **5** | **52** | **`<= 5`** |

## Verification (real command outputs)

```text
$ npm.cmd run -w @sdt/world check
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit
(exit 0)

$ npm.cmd run -w @sdt/world test -- tests/zone-forge.test.ts
 ✓ tests/zone-forge.test.ts (8 tests) 389ms
 Test Files  1 passed (1)
      Tests  8 passed (8)

$ npm.cmd run -w @sdt/world test
 Test Files  14 passed (14)
      Tests  110 passed (110)

$ node scripts/privacy-scan.mjs apps/world/src/world/zones/forge apps/world/tests/zone-forge.test.ts docs/results/SDT-WLD-005.md
privacy-scan: PASS, 6 file(s) scanned in apps/world/src/world/zones/forge, apps/world/tests/zone-forge.test.ts, docs/results/SDT-WLD-005.md, 0 findings, 0 allowlisted.
```
