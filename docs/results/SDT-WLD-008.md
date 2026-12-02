# Result — `SDT-WLD-008`: Generic 3D Machine Room & DSA Code Realm Portal

- **Date:** 2026-12-02 · **Branch:** `task/SDT-WLD-008` · **Brief:** [SDT-WLD-008](../plans/briefs/SDT-WLD-008.md)
- **Contract:** `sdt.machine-events/1` (`packages/world-data/schema/machine-events.schema.json`, ADR-012)

## Deliverables

- `apps/world/src/world/machines/fixtures.ts`:
  - Schema-validated `sdt.machine-events/1` generator for `DSW-Local-RAG` (`buildDswLocalRagEvents`) supporting all 8 deterministic combinations of `chunkSize` (`"small"` | `"large"`), `rerank` (`boolean`), and `hybridSearch` (`boolean`), each producing a distinct `config_hash`, retrieval trace, confidence score, and matching captions.
  - Deterministic `MachineProfile` definitions (`FLAGSHIP_MACHINE_PROFILES`) covering all 12 flagship repositories in `packages/world-data/repos/repos.json` (`DSW-Local-RAG`, `SecondBrain`, `Sudeep_final_submission`, `TRACE`, `ICARE`, `thesis-project`, `GRASP`, `UniFund-Cityupstart`, `accessibility-auditor`, `template-resume-automation`, `DSA`, `AI_Academy`), aligned with `docs/research/RES-006-flagship-machines.md`.
  - `DSA` **Code Realm** algorithm visualizer (`CODE_REALM_MACHINE_PROFILE`, `buildCodeRealmEvents`) replaying step-by-step `sdt.machine-events/1` traces for `bfs`, `dfs`, `dp`, and `dijkstra`.
- `apps/world/src/world/machines/player.ts`:
  - Pure TypeScript playback engine (`AGENTS.md` R13, zero Three.js/React imports) with `play`, `pause`, `togglePlay`, `stepForward`, `stepBackward`, `scrubToStep`, `scrubToProgress`, `reset`, `setSpeed`, `tick`, `mutateSwitches`, `cycleProfileSwitch`, `getCaptionTimeline`, `getCaptionSnapshot`, `computeVisualPulse`, and `estimateMachineRoomDrawCalls`.
  - Verifies strict `<= 6` instanced draw calls across the entire Machine Room (platform + stations + edges + packets + switch pedestals + Code Realm portal ring).
- `apps/world/src/world/machines/MachineRoom.tsx`:
  - React Three Fiber 3D Machine Room component using `InstancedMesh` batching (6 draw calls total: 1 merged platform mesh, 4 `InstancedMesh` batches for stations, edges, animated packets, and clickable switch pedestals, plus 1 `DSA` Code Realm portal ring mesh).
  - Exports `machineCaptionStore` live caption HUD bridge (zero React re-renders inside `useFrame`).
- `apps/world/src/world/machines/index.ts`: Barrel export.
- `apps/world/tests/machine-room.test.ts`: Vitest unit suite covering schema compliance, 12-flagship parity, all 8 `DSW-Local-RAG` switch combinations, pure playback transitions, and draw-call budget verification.

## Verification (real command outputs)

```text
$ npm.cmd run -w @sdt/world check
> @sdt/world@0.1.0 check
> tsc -p tsconfig.json --noEmit
(exit 0)

$ npm.cmd run -w @sdt/world test -- tests/machine-room.test.ts
 ✓ tests/machine-room.test.ts (8 tests) 62ms
 Test Files  1 passed (1)
      Tests  8 passed (8)

$ npm.cmd run -w @sdt/world test
 Test Files  9 passed (9)
      Tests  65 passed (65)

$ node scripts/privacy-scan.mjs apps/world/src/world/machines apps/world/tests/machine-room.test.ts docs/results/SDT-WLD-008.md
privacy-scan: PASS, 6 file(s) scanned in apps/world/src/world/machines, apps/world/tests/machine-room.test.ts, docs/results/SDT-WLD-008.md, 0 findings, 0 allowlisted.
```

## Draw-Call Budget Summary

| Mesh / Instanced Batch | Draw Calls | Notes |
|---|---:|---|
| `machine-platform` (merged deck + guide rings) | 1 | Single merged `BufferGeometry` with vertex colors |
| `machine-stations` (`InstancedMesh`) | 1 | All pipeline station nodes per profile |
| `machine-edges` (`InstancedMesh`) | 1 | All oriented pipeline conduit edges |
| `machine-packets` (`InstancedMesh`) | 1 | Animated data packets gliding along active edge |
| `machine-switches` (`InstancedMesh`) | 1 | Interactive clickable switch pedestals |
| `code-realm-portal` (`Mesh`) | 1 | Rotating `DSA` Code Realm torus portal ring |
| **Total** | **6** | Strictly `<= 6` (`<= 8`, well under `< 100` world budget) |
