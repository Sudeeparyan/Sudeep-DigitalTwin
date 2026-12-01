# Result — `SDT-BLD-002`: Modular 3D Zone Architectural Kits

- **Task ID:** `SDT-BLD-002` · **Milestone:** `SDT-M3` · **Agent:** `gemini`
- **Branch:** `lane/gemini/SDT-BLD-002-w2`
- **Scope (`touches`):** `apps/world/tools/blender/kits/`, `apps/world/public/models/kits/`, `docs/results/SDT-BLD-002.md`

## Deliverables

### Generator, Validator & Test Suite (`apps/world/tools/blender/kits/`)

| File | Purpose |
|---|---|
| `apps/world/tools/blender/kits/build_kits.py` | Standalone zero-dependency Python glTF 2.0 binary (`.glb`) procedural generator (stdlib `struct` + `json` + `math` + `zlib`) with optional Blender `bpy` export entrypoint (`--use-bpy` / `export_with_bpy`). Generates watertight, outward-wound, UV-mapped, normal-computed meshes with embedded `128x128` baked PBR albedo + emissive PNG atlases (1 PBR material, 1 draw call per kit for optimal `THREE.InstancedMesh` GPU instancing). |
| `apps/world/tools/blender/kits/validate_glb.py` | Validates every `.glb` in `apps/world/public/models/kits/`: `glTF` magic (`0x46546C67`), version `2`, 4-byte container & chunk alignment, valid JSON + BIN chunks, non-empty finite `POSITION` & unit-length `NORMAL` attributes, `TEXCOORD_0`, PNG signatures, `<= 2` materials, `<= 4,000` triangles per kit, total folder `<= 2 MB`, and zero local/private paths in `asset.generator`, `asset.extras`, or JSON metadata. |
| `apps/world/tools/blender/kits/test_kits.py` | Pytest suite (11 tests) verifying byte-for-byte regeneration determinism against committed assets, full validator pass + negative corruption/leak/budget tests, `licences.json` and `manifest.json` SHA-256 coverage, watertightness, positive signed volume (outward CCW winding), unit normals, and UV bounds. |

### Generated Modular Zone Kits (`apps/world/public/models/kits/`)

| Kit File | Zone | Triangles | Vertices | Materials | Draw Calls | Watertight | Size (Bytes) | SHA-256 (first 16) |
|---|---|---:|---:|---:|---:|:---:|---:|---|
| `nexus-terminal.glb` | Zone 1: Command Nexus | 280 | 528 | 1 | 1 | Yes | 21,940 | `a388eb195fdfd2c3` |
| `career-arch.glb` | Zone 2: Life & Career Odyssey | 612 | 1,196 | 1 | 1 | Yes | 45,328 | `deb595fab505f97a` |
| `repo-island-pad.glb` | Zone 3: Floating GitHub Sky-Archipelago | 458 | 864 | 1 | 1 | Yes | 33,768 | `dd6481a10ba5d8da` |
| `skill-monolith.glb` | Zone 4: The Skill Forge | 434 | 840 | 1 | 1 | Yes | 32,856 | `37b228d84afe3d41` |
| `vault-airlock-door.glb` | Zone 6: Privacy World | 1,108 | 2,160 | 1 | 1 | Yes | 79,168 | `8bea6d69407231bf` |
| `chrono-mirror-frame.glb` | Zone 5: Chrono-Mirror Chamber | 1,392 | 2,744 | 1 | 1 | Yes | 99,600 | `bf69d3320161fb28` |
| **Totals / Metadata** | `manifest.json` + `licences.json` included | **4,284** | **8,332** | **1 / kit** | **1 / kit** | **6 / 6** | **322,994** (folder total) | Budget: `<= 2,097,152` B (15.4% used) |

- **Licensing (`apps/world/public/models/kits/licences.json`):** All 6 `.glb` kits are Owner-authored and dual-licensed `MIT OR CC0-1.0` with exact SHA-256 hashes and repo-relative source pointers (`AGENTS.md` R19).
- **Draw-Call & Instancing Budget (`AGENTS.md` R14):** Every kit compiles to 1 mesh, 1 primitive, and 1 PBR material with embedded baked albedo + emissive atlases (1 draw call per instanced kit family, staying well inside the `< 100` draw-call zone budget).

## Verification Commands & Real Outputs

### 1. Kit Generation (`build_kits.py`)

```text
python apps/world/tools/blender/kits/build_kits.py
build_kits: generated 6 kits (4284 tris, 8332 verts, 312660 bytes GLB)
  - nexus-terminal.glb        280 tris   528 verts  1 mat   21940 B  watertight=True
  - career-arch.glb           612 tris  1196 verts  1 mat   45328 B  watertight=True
  - repo-island-pad.glb       458 tris   864 verts  1 mat   33768 B  watertight=True
  - skill-monolith.glb        434 tris   840 verts  1 mat   32856 B  watertight=True
  - vault-airlock-door.glb   1108 tris  2160 verts  1 mat   79168 B  watertight=True
  - chrono-mirror-frame.glb  1392 tris  2744 verts  1 mat   99600 B  watertight=True
```

### 2. glTF 2.0 Binary Validator (`validate_glb.py`)

```text
python apps/world/tools/blender/kits/validate_glb.py
validate_glb: scanned 6 .glb file(s) (folder total: 322,994 / 2,097,152 bytes)
  [PASS] career-arch.glb           612 tris  1196 verts  1 mat  1 prim  2 img   45328 B
  [PASS] chrono-mirror-frame.glb  1392 tris  2744 verts  1 mat  1 prim  2 img   99600 B
  [PASS] nexus-terminal.glb        280 tris   528 verts  1 mat  1 prim  2 img   21940 B
  [PASS] repo-island-pad.glb       458 tris   864 verts  1 mat  1 prim  2 img   33768 B
  [PASS] skill-monolith.glb        434 tris   840 verts  1 mat  1 prim  2 img   32856 B
  [PASS] vault-airlock-door.glb   1108 tris  2160 verts  1 mat  1 prim  2 img   79168 B
validate_glb: PASS (all budgets, glTF 2.0 chunks, geometry, and privacy metadata clean)
```

### 3. Pytest Suite (`test_kits.py`)

```text
pytest apps/world/tools/blender/kits/test_kits.py -q
...........                                                              [100%]
11 passed in 2.21s
```

### 4. Three.js `GLTFLoader` Parse Smoke Test

```text
Three.js GLTFLoader OK: career-arch.glb meshes=1 tris=612
Three.js GLTFLoader OK: chrono-mirror-frame.glb meshes=1 tris=1392
Three.js GLTFLoader OK: nexus-terminal.glb meshes=1 tris=280
Three.js GLTFLoader OK: repo-island-pad.glb meshes=1 tris=458
Three.js GLTFLoader OK: skill-monolith.glb meshes=1 tris=434
Three.js GLTFLoader OK: vault-airlock-door.glb meshes=1 tris=1108
```

### 5. Privacy Gate (`AGENTS.md` R16 / R21)

```text
node scripts/privacy-scan.mjs apps/world/public/models/kits apps/world/tools/blender/kits docs/results/SDT-BLD-002.md
privacy-scan: PASS, 12 file(s) scanned in apps/world/public/models/kits, apps/world/tools/blender/kits, docs/results/SDT-BLD-002.md, 0 findings, 0 allowlisted.
```
