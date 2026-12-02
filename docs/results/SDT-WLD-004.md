# SDT-WLD-004 Result — Repo Archipelago (`Z3`) Flagship Portals & Lite Lab 3D Codebase Diorama

- **Task ID:** `SDT-WLD-004`
- **Branch:** `task/SDT-WLD-004`
- **Scope:** `apps/world/src/world/diorama/`, `apps/world/src/world/zones/archipelago/`, `apps/world/tests/zone-archipelago.test.ts`, `docs/results/SDT-WLD-004.md`

## Delivered Files

1. **Lite Lab 3D Codebase Diorama (`apps/world/src/world/diorama/`)**
   - `apps/world/src/world/diorama/layout.ts` — Pure TypeScript (`AGENTS.md` R13, zero Three.js/R3F imports) layout engine for any `sdt.repo-graph/1` graph:
     - Deterministic contact-perimeter packing with golden-angle spiral fallback for district base pads (zero AABB overlap guaranteed, uniform XZ `fitRadius` scaling invariant).
     - Module towers scaled by `loc` and `fn` (with `cls` and `rdN` rubble mound support), coloured by language (`python`, `typescript`, `tsx`, `javascript`, `jsx`, `html`, `css`, `notebook`, `config`, `markdown`, etc.), and topped with green test-coverage shield halos (`#22c55e` / `#4ade80`) whenever `sh > 0`.
     - Quadratic Bezier dependency arc splines coloured by edge kind (`i` cyan, `c` amber, `ic` violet).
     - Exact draw-call budget calculator (`<= 4` draw calls regardless of district/node/arc count).
   - `apps/world/src/world/diorama/LiteLabDiorama.tsx` — React Three Fiber component rendering district pads, module towers, shield halos, and `LineSegments` arcs in strictly `<= 4` draw calls (`InstancedMesh` + single `LineSegments` buffer with cleanup).
   - `apps/world/src/world/diorama/index.ts` — Barrel export.

2. **Repo Archipelago Zone (`apps/world/src/world/zones/archipelago/`)**
   - `apps/world/src/world/zones/archipelago/model.ts` — Pure TypeScript (`R13`, zero Three.js/R3F imports) model identifying all 12 flagship portal islands at their exact `packages/world-data/repos/repos.json` coordinates, computing glowing portal ring radii, vertical beacon geometry, orbital guide rings, interactive Lite Lab staging pad metadata at `(36, 0, -36)`, and anonymized `Peer collaboration` labels (`publicUrl: null`) for all `peer-collab-*` repos (`H6` / `R16`).
   - `apps/world/src/world/zones/archipelago/RepoArchipelago.tsx` — React Three Fiber component rendering 12 instanced flagship portal rings (clickable to switch active Lite Lab repo), 12 instanced luminous beacon beams, and a single merged static mesh combining the Lite Lab staging pad at `(36, 0, -36)` with orbital guide ring ribbons (`<= 3` Archipelago draw calls), hosting `<LiteLabDiorama />` on the staging pad (`<= 7` combined draw calls).
   - `apps/world/src/world/zones/archipelago/index.ts` — Barrel export.

3. **Automated Tests (`apps/world/tests/zone-archipelago.test.ts`)**
   - Verifies deterministic zero-overlap diorama layouts and `<= 4` draw calls across `SecondBrain.json`, `DSW-Local-RAG.json`, `Sudeep-DigitalTwin.json`, all 97 committed graphs in `packages/world-data/repo-graphs/graphs/`, and a schema max-cap 450-node / 64-district / 900-arc stress graph.
   - Verifies all 12 flagship portal rings match `repos.json` coordinates, staging pad sits at `(36, 0, -36)`, all 14 `peer-collab-*` repos anonymize to `"Peer collaboration"` with zero leaked peer names or URLs, pure modules do not import `three`/`@react-three/fiber`, and combined Archipelago + Diorama budget stays `<= 7` draw calls.

## Measured Layout & Draw-Call Metrics

| Graph / Scene | Districts | Towers | Shields (`sh > 0`) | Arcs | District Overlaps | Tower Overlaps | Diorama DC | Archipelago DC | Combined DC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `SecondBrain.json` | 9 | 35 | 0 | 55 | 0 | 0 | 3 | 3 | 6 |
| `DSW-Local-RAG.json` | 2 | 11 | 0 | 10 | 0 | 0 | 3 | 3 | 6 |
| `Sudeep-DigitalTwin.json` | 9 | 17 | 0 | 12 | 0 | 0 | 3 | 3 | 6 |
| Schema max-cap stress (`450` nodes, `64` districts, `900` arcs) | 64 | 450 | 45 | 900 | 0 | 0 | 4 | 3 | 7 |

- Catalog totals verified against `packages/world-data/repos/repos.json`: **232** repos, **12** flagship portal islands, **9** orbital rings (`0..8`), **14** anonymised `peer-collab-*` entries (all labeled `"Peer collaboration"`).

## Verification Commands & Real Outputs

```text
> npm.cmd run -w @sdt/world check
tsc -p tsconfig.json --noEmit
(exit 0, 0 errors)

> npm.cmd run -w @sdt/world test -- tests/zone-archipelago.test.ts
 ✓ tests/zone-archipelago.test.ts (7 tests)
 Test Files  1 passed (1)
      Tests  7 passed (7)

> npm.cmd run -w @sdt/world test
 Test Files  14 passed (14)
      Tests  109 passed (109)

> npm.cmd run -w @sdt/world build
✓ 92 modules transformed.
✓ built in 15.72s

> node scripts/privacy-scan.mjs apps/world/src/world/diorama apps/world/src/world/zones/archipelago apps/world/tests/zone-archipelago.test.ts docs/results/SDT-WLD-004.md
privacy-scan: PASS, 8 file(s) scanned ..., 0 findings, 0 allowlisted.

> node scripts/privacy-scan.mjs apps/world/dist
privacy-scan: PASS, 76 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.
```
