# Result — `SDT-WLD-007`: Zone 7 Agent Office Floor (F-05, F-32)

- **Date:** 2026-12-02 · **Branch:** `task/SDT-WLD-007` · **Brief:** [SDT-WLD-007](../plans/briefs/SDT-WLD-007.md)
- **Design:** [13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md](../plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) · **Contracts:** `sdt.agent-telemetry/1`, `sdt.agent-hub/1`, `sdt.agent-recipe/1`

## Deliverables

- `apps/world/src/world/zones/office/model.ts`:
  - Pure TypeScript domain model (`AGENTS.md` R13, zero Three.js/React imports) anchored SE at `Z7` `(36, 0, 32)` (`OFFICE_ANCHOR`).
  - Two-tier workstation layout:
    - **Builder Deck** (elevated mezzanine, `y = 2.8m`): 4 desks (`claude` / Opus-01, `gemini` / Gemini-Scout, `sonnet` / Sonnet-Unit, `librarian` / Librarian-L5).
    - **Operator Floor** (ground tier, `y = 0m`): 6 desks (`sentinel`, `pulse`, `scout`, `curator`, `scribe`, `steward`) + front-center **Approval Desk** with pending tray beacon and owner approval indicator.
  - Integrates Robot Factory descriptors (`resolveRobotRecipe`, `computeSlotInstanceColor` from `apps/world/src/world/agents/factory`) guaranteeing every agent workstation hosts a stylized non-human robot (`r15RoboticOnly: true`, `isHuman: false`, `<= 4,000` triangles per robot, `AGENTS.md` R15).
  - **3D Skill Wall** driven directly by `wallTiles()` from `apps/world/src/hub/data.ts` (94 tiles across 10 packs / 28 columns from `packages/world-data/agent-hub/catalog.json`, or custom catalog override), mapping robot skill loadouts to office desks.
  - **Gliding Work Packets** evaluated deterministically along cubic Bezier splines (`evaluateWorkPacketPosition`) between Builder Deck desks, Operator Floor desks, Approval Desk, and Command Nexus gateway, mathematically bounded inside each spline's convex hull.
  - **Fail-closed public vs owner telemetry mode** (`AGENTS.md` R16/R21): public/visitor mode restricts desk states to generic safe values (`idle`, `active`, `review`, `queued`, `healthy`), forces `taskId: null` / `taskTitle: null` / `redacted: true` on intention cards and approval items, and passes recursive `auditOfficePublicPrivacy()`.
  - Deterministic draw-call budget estimator (`estimateOfficeDrawCalls`) proving strictly `<= 6` draw calls (`OFFICE_MAX_DRAW_CALLS = 6`, well under `< 90` world budget).
- `apps/world/src/world/zones/office/AgentOffice.tsx`, `apps/world/src/world/zones/office/index.ts`, and `apps/world/src/world/zones/AgentOffice.tsx`:
  - React Three Fiber zone component rendering the two-tier office architecture, 10 desks + Approval Desk console, 10 stylized non-human robot markers, monitors + floating Intention Cards + pulsing Approval Desk beacon, 3D Skill Wall tiles (highlighting active robot loadouts), and gliding work packets in **6 total draw calls** (`1` merged static `<mesh>` + `5` `<instancedMesh>` batches).
  - Exposes `onSelectDesk`, `onSelectApprovalDesk`, `onSelectSkillTile`, `onBudgetReport`, `onModelReady`, and `agentOfficeStore` HUD bridge.
  - Thin re-export at `apps/world/src/world/zones/AgentOffice.tsx` matching brief `touches`.
- `apps/world/tests/zone-office.test.ts`:
  - 8 Vitest unit tests covering SE anchor & R13 isolation, two-tier layout & R15 non-human Robot Factory compliance, board + telemetry + approval fixtures driving all 10 desks and Approval Desk, fail-closed public sanitization stripping raw private titles/emails/paths/tokens, `wallTiles()` 1:1 projection onto the 3D Skill Wall, `<= 6` draw-call budget (model + static TSX primitive count), and deterministic bounded spline evaluation for gliding work packets.

## Verification (real command outputs)

```text
$ npx.cmd vitest run tests/zone-office.test.ts   # (cwd: apps/world)
 ✓ tests/zone-office.test.ts (8 tests) 166ms
 Test Files  1 passed (1)
      Tests  8 passed (8)

$ npx.cmd tsc -p apps/world/tsconfig.json --noEmit
(exit 0)

$ npx.cmd vitest run   # (cwd: apps/world)
 Test Files  19 passed (19)
      Tests  149 passed (149)

$ npm.cmd run -w @sdt/world build
✓ 92 modules transformed.
✓ built in 14.93s

$ node scripts/privacy-scan.mjs
privacy-scan: PASS, 76 file(s) scanned in apps/world/dist, 0 findings, 0 allowlisted.

$ node scripts/privacy-scan.mjs apps/world/src/world/zones/office apps/world/src/world/zones/AgentOffice.tsx apps/world/tests/zone-office.test.ts docs/results/SDT-WLD-007.md
privacy-scan: PASS, 6 file(s) scanned in apps/world/src/world/zones/office, apps/world/src/world/zones/AgentOffice.tsx, apps/world/tests/zone-office.test.ts, docs/results/SDT-WLD-007.md, 0 findings, 0 allowlisted.
```

## Draw-Call Budget Summary

| Mesh / Instanced Batch | Draw Calls | Instances | Description |
|---|---:|---:|---|
| `office-architecture` (merged static `Mesh`) | 1 | 1 | Operator Floor, Builder Deck mezzanine, twin stairs, railings, Skill Wall frame & Approval dais |
| `office-desks` (`InstancedMesh`) | 1 | 11 | 4 Builder Deck desks + 6 Operator Floor desks + 1 Approval Desk console |
| `office-robots` (`InstancedMesh`) | 1 | 10 | 10 stylized non-human robot markers driven by Robot Factory recipes (R15) |
| `office-monitors-and-cards` (`InstancedMesh`) | 1 | 21 | 10 desk monitors + 10 floating Intention Cards + 1 pulsing Approval Desk beacon crown |
| `office-skill-wall-tiles` (`InstancedMesh`) | 1 | 94 | 3D Skill Wall tiles projected 1:1 from `wallTiles()` (`packages/world-data/agent-hub/catalog.json`) |
| `office-work-packets` (`InstancedMesh`) | 1 | 7+ | Gliding cubic Bezier spline packets linking desks, Approval Desk & Command Nexus |
| **Total** | **6** | **144+** | Strictly `<= 6` (well under `< 90` world budget, `AGENTS.md` R14) |
