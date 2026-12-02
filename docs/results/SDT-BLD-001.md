# SDT-BLD-001 Result — 5 Hero AI Robot `.glb` Rigs

- **Task:** `SDT-BLD-001` · **Branch:** `lane/gemini/SDT-BLD-001`
- **Deliverables:**
  - `apps/world/tools/blender/robots/build_robots.py` — standalone glTF 2.0 binary compiler + Blender `bpy` export entrypoint generating all 5 distinct non-human stylized hero robots (`jarvis-prime.glb`, `opus-01.glb`, `gemini-scout.glb`, `sonnet-unit.glb`, `librarian-l5.glb`) with 6 articulated skinned joints, 5 looping telemetry clips (`idle`, `working`, `review`, `done`, `paused`), and 1 baked PBR albedo+emissive atlas per robot (1 draw call each).
  - `apps/world/public/models/robots/{jarvis-prime,opus-01,gemini-scout,sonnet-unit,librarian-l5}.glb`, `manifest.json`, `licences.json` (Owner-authored MIT OR CC0-1.0).
  - `apps/world/tools/blender/robots/validate_robots.py` & `test_robots.py` — validates glTF 2.0 structure, R15 robotic-only constraints, distinct silhouette ratios, `<= 4,000` tris/robot, 1 material/robot, `604,400 B <= 2 MiB` total size, SHA-256 licence hashes, and byte-identical deterministic rebuild.

## Verification

- `python -m pytest apps/world/tools/blender/robots/test_robots.py -q`: **3 passed** (`exit 0`).
- `node scripts/privacy-scan.mjs apps/world/public/models/robots apps/world/tools/blender/robots docs/results/SDT-BLD-001.md`: **PASS, 0 findings**.
