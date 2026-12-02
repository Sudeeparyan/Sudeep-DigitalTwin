# SDT-AVT-001 Result — Sudeep Protagonist VRM 1.0 Avatar & Runtime

- **Task:** `SDT-AVT-001` · **Branch:** `task/SDT-AVT-001`
- **Deliverables:**
  - `apps/world/tools/blender/sudeep/fit_photos.py` — local-only Pipeline B+E likeness proportion fitter (falls back cleanly to Q1 stylized GTA-realism defaults from `art-bible.json` when no private photos are supplied).
  - `apps/world/tools/blender/sudeep/build_sudeep_blender.py` — Blender `bpy` + standalone VRM 1.0 compiler emitting `apps/world/public/avatars/sudeep.vrm` (`627,044 B <= 2.5 MiB`, 2 PBR materials, 22 VRM 1.0 humanoid bones with `hips.y ~ 0.92m`, all 18 VRM preset expressions).
  - `apps/world/tools/blender/sudeep/{validate_vrm.py,test_sudeep_vrm.py,licences.json}` — automated VRM 1.0 contract & SHA-256 licence validation.
  - `apps/world/src/world/protagonist/{expressions.ts,lod.ts,index.ts}` & `apps/world/tests/protagonist.test.ts` — pure TypeScript expression/viseme crossfade controller, periodic blink driver, and LOD selector.

## Verification

- `python -m pytest apps/world/tools/blender/sudeep/test_sudeep_vrm.py -q`: **2 passed** (`exit 0`).
- `npm.cmd run -w @sdt/world check && npm.cmd run -w @sdt/world test -- tests/protagonist.test.ts`: **3 passed**, 0 TypeScript errors.
- `node scripts/privacy-scan.mjs apps/world/public/avatars/sudeep.vrm apps/world/tools/blender/sudeep apps/world/src/world/protagonist apps/world/tests/protagonist.test.ts docs/results/SDT-AVT-001.md`: **PASS, 0 findings**.
