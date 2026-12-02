# SDT-BLD-003 Result — Modular Robot Factory `.glb` Kit

- **Task:** `SDT-BLD-003` · **Branch:** `lane/gemini/SDT-BLD-003`
- **Deliverables:**
  - `apps/world/tools/blender/robot-factory/build_factory_kit.py` — standalone glTF 2.0 compiler + Blender `bpy` exporter building 15 watertight modular non-human parts (`chassis-*`, `head-*`, `loco-*`, `acc-*`) plus combined `robot-factory-kit.glb` on 1 shared 128x128 PBR atlas (6,912 procedural combinations; max assembled robot 1,134 tris `<= 4,000`; `481,356 B <= 2 MiB`).
  - `apps/world/public/models/robot-factory/*.glb` (16 files), `manifest.json`, `licences.json` (Owner-authored MIT OR CC0-1.0).
  - `apps/world/tools/blender/robot-factory/validate_factory_kit.py` & `test_factory_kit.py` — validates glTF 2.0 headers, 1 shared material, non-human R15 compliance, triangle/size budgets, SHA-256 licence hashes, and deterministic rebuild.

## Verification

- `python -m pytest apps/world/tools/blender/robot-factory/test_factory_kit.py -q`: **3 passed** (`exit 0`).
- `node scripts/privacy-scan.mjs apps/world/public/models/robot-factory apps/world/tools/blender/robot-factory docs/results/SDT-BLD-003.md`: **PASS, 0 findings**.
