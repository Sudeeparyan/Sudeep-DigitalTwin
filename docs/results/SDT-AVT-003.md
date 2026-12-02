# SDT-AVT-003 Result — Robot Factory Runtime

- **Task:** `SDT-AVT-003` · **Branch:** `task/SDT-AVT-003`
- **Deliverables:**
  - `apps/world/src/world/agents/factory/agents.yaml` — explicit `sdt.agent-recipe/1` recipes for all 13 roster robots (`opus-01`, `sonnet-unit`, `gemini-scout`, `jarvis-prime`, `librarian-l5`, `reel-scout`, `studio-cam`, `radar-owl`, `career-scout`, `founder-board`, `repo-gardener`, `sentinel`, `chrono`) matching `apps/world/public/models/robot-factory/manifest.json` and `tools/agent-hub/agents.json`.
  - `apps/world/src/world/agents/factory/recipes.ts` — pure TypeScript domain runtime (`AGENTS.md` R13/R14/R15/R20):
    - `parseAgentRecipesYaml` + `agentRecipeSchema` validation for all 13 roster recipes and Agent Hub ID aliases (`claude`, `sonnet`, `gemini`, `librarian`).
    - `resolveRobotRecipe(agentId, level?)` using FNV-1a 32-bit + Murmur3 finalizer mixing (`hashAgentId32`) across the 6,912 non-human modular combinations (`isHuman: false` invariant, zero clashes with the 13 roster silhouettes).
    - Deterministic level trim tiers `L1`..`L5` (`Matte Slate`, `Telemetry Cyan Trim`, `Gold Crown Halo`, `Prismatic Beacon`, `Quantum Orbit`) modulating per-instance accent intensity and badge trim with `0` extra draw calls.
    - `planFactoryBatches(agents)` grouping every agent's 4 modular slots (`locomotion`, `chassis`, `head`, `back`) across the 15-part shared-atlas kit (`robot-factory-pbr-atlas`) so 50 random agents (and 63 combined roster + random agents) render in `<= 15` total draw calls (`<= 0.30` draw calls/robot, `<= 1` draw call per unique part slot) and `<= 1,134 <= 4,000` triangles per assembled robot.
  - `apps/world/src/world/agents/factory/RobotFactoryField.tsx` — React Three Fiber `THREE.InstancedMesh` field loading `models/robot-factory/robot-factory-kit.glb` once, rendering one instanced mesh per active modular part on the single shared PBR atlas material with per-instance transforms and palette/level-trim colors via `setColorAt`.
  - `apps/world/src/world/agents/factory/index.ts` — barrel export.
  - `apps/world/tests/robot-factory.test.ts` — Vitest suite verifying `agentRecipeSchema` parity, manifest & GLB parity, 50 deterministic distinct non-human unknown agents, `<= 15` instanced draw-call / `<= 4,000` triangle budgets, and `L1`..`L5` trim descriptors.

## Verification

- `npm.cmd run -w @sdt/world check`: **0 TypeScript errors** (`exit 0`).
- `npm.cmd run -w @sdt/world test -- tests/robot-factory.test.ts`: **1 file, 5 tests passed** (`exit 0`).
- `npm.cmd run -w @sdt/world test`: **12 files, 97 tests passed** (`exit 0`).
- `npm.cmd run -w @sdt/world build`: **built cleanly in 7.55s** (`exit 0`).
- `node scripts/privacy-scan.mjs apps/world/src/world/agents/factory apps/world/tests/robot-factory.test.ts docs/results/SDT-AVT-003.md`: **PASS, 6 file(s) scanned, 0 findings, 0 allowlisted**.
- `node scripts/privacy-scan.mjs` (on `apps/world/dist`): **PASS, 76 file(s) scanned, 0 findings, 0 allowlisted**.
