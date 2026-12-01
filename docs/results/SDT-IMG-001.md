# Result — `SDT-IMG-001`: Protagonist Art Direction Sheet & 13-Robot Concept/Palette Bible

- **Task ID:** `SDT-IMG-001` · **Milestone:** `SDT-M2` · **Agent:** `gemini`
- **Branch:** `lane/gemini/SDT-IMG-001-w2`
- **Scope (`touches`):** `apps/world/tools/art-direction/`, `docs/results/SDT-IMG-001.md`

## Deliverables

Authored the machine-readable Q1 Stylized GTA-Realism protagonist art bible, the 13-robot non-human concept & palette bible (`AGENTS.md` R15), synchronized compact palette export, deterministic pure-Python SVG concept sheet generator, generated orthographic vector sheets, automated verification suite, and provenance manifest under `apps/world/tools/art-direction/`:

| File | Purpose | Size (bytes) | SHA-256 (first 16) |
|---|---|---:|---|
| `apps/world/tools/art-direction/art-bible.json` | Full machine-readable art bible (`sdt.art-bible/1`): Sudeep (1.78m athletic build, Q1 Stylized GTA-Realism, LOD0 `<= 30,000` tris / `<= 2` materials, Standard `<= 15,000`, LOD1 `<= 6,500` / 1 atlas, VRM 1.0 `55` bones / `18` expressions), universal telemetry status colors, Robot Factory PBR/GPU budgets, and all **13 distinct non-human robot archetypes** | 31,816 | `44e1db6e1fe2e233` |
| `apps/world/tools/art-direction/palette.json` | Compact palette export (`sdt.art-palette/1`) synced with `art-bible.json` for protagonist, telemetry states, and all 13 robots | 2,538 | `7bdb2994ac739440` |
| `apps/world/tools/art-direction/render_sheets.py` | Pure-Python standard-library deterministic SVG concept sheet generator with XML validation (`xml.etree.ElementTree`) and `--check` drift gate | 73,199 | `34761ea7af8d368f` |
| `apps/world/tools/art-direction/sheets/sudeep-turnaround.svg` | `1920x1080` orthographic Front / 3-4 Hero / Side / Back turnaround with `7.5-Head` & metric elevation grid (`1.78m` crown), PBR swatch callout panel, and LOD/VRM budget card (`220` SVG elements) | 26,019 | `e5d15a6aa4ac6f61` |
| `apps/world/tools/art-direction/sheets/robot-crew-lineup.svg` | `2720x1120` side-by-side scale lineup of all **13 distinct non-human robots** (3 Builders + 10 Operators) against the `1.78m` Sudeep reference bar, with unique accent hex swatches, Robot Factory recipe tags, and telemetry status legend (`418` SVG elements) | 47,485 | `0feefae93d019bea` |
| `apps/world/tools/art-direction/test_art_direction.py` | Pytest suite validating 1-to-1 coverage of all 13 agents in `tools/agent-hub/agents.json`, R15 zero-human/skin-token enforcement, 13 unique accent hexes, `packages/world-data/schema/agent-recipe.schema.json` enum alignment, XML parsing, determinism, and `licences.json` SHA-256 integrity | — | — |
| `apps/world/tools/art-direction/licences.json` | Owner-authored / `CC0-1.0` provenance manifest with exact byte counts and SHA-256 hashes for all 5 art-direction artifacts (`AGENTS.md` R19) | — | — |

## 13-Robot Roster & Accent Palette Summary (`AGENTS.md` R15)

| Robot ID | Agent Hub ID | Workforce | Height (m) | Accent Hex | Factory Recipe (`chassis / head / locomotion / back / palette`) |
|---|---|---|---:|---|---|
| `opus-01` | `claude` | `builders` | 2.15 | `#F59E0B` | `mech / visor / stride / tool-arm / gold` |
| `sonnet-unit` | `sonnet` | `builders` | 1.42 | `#10B981` | `biped / face-screen / stride / thrusters / emerald` |
| `gemini-scout` | `gemini` | `builders` | 1.93 | `#3B82F6` | `drone / lens / hover / thrusters / blue` |
| `jarvis-prime` | `jarvis-prime` | `operators` | 1.88 | `#00E5FF` | `android / visor / hover / thrusters / cyan` |
| `librarian-l5` | `librarian` | `operators` | 1.62 | `#FDE047` | `hover-sphere / lens / hover / antenna-mast / gold` |
| `reel-scout` | `reel-scout` | `operators` | 1.52 | `#FB7185` | `drone / lens / hover / antenna-mast / coral` |
| `studio-cam` | `studio-cam` | `operators` | 1.68 | `#EC4899` | `biped / camera / stride / tool-arm / magenta` |
| `radar-owl` | `radar-owl` | `operators` | 1.58 | `#14B8A6` | `biped / dish / stride / antenna-mast / teal` |
| `career-scout` | `career-scout` | `operators` | 1.74 | `#F97316` | `biped / visor / stride / satchel / amber` |
| `founder-board` | `founder-board` | `operators` | 1.36 | `#FEF08A` | `hover-sphere / antenna-crown / hover / antenna-mast / white-gold` |
| `repo-gardener` | `repo-gardener` | `operators` | 1.08 | `#22C55E` | `crawler / antenna-crown / six-legs / tool-arm / leaf` |
| `sentinel` | `sentinel` | `operators` | 2.04 | `#EF4444` | `mech / visor / wheels / antenna-mast / crimson` |
| `chrono` | `chrono` | `operators` | 1.82 | `#A855F7` | `hover-sphere / antenna-crown / hover / thrusters / violet` |

## Verification Commands & Real Outputs

### 1. Deterministic SVG Generation & Sync Check

```text
python apps/world/tools/art-direction/render_sheets.py
render_sheets: wrote sudeep-turnaround.svg (26019 bytes)
render_sheets: wrote robot-crew-lineup.svg (47485 bytes)

python apps/world/tools/art-direction/render_sheets.py --check
render_sheets: PASS (2 SVG sheets match art-bible.json byte-for-byte)
```

### 2. Pytest Validation Suite

```text
python -m pytest apps/world/tools/art-direction/test_art_direction.py -v -p no:cacheprovider
apps/world/tools/art-direction/test_art_direction.py::test_art_bible_covers_all_13_agents_from_agent_hub PASSED [ 14%]
apps/world/tools/art-direction/test_art_direction.py::test_protagonist_spec_and_budgets PASSED [ 28%]
apps/world/tools/art-direction/test_art_direction.py::test_r15_non_human_robot_constraints_and_distinct_accent_colors PASSED [ 42%]
apps/world/tools/art-direction/test_art_direction.py::test_robot_factory_recipes_align_with_world_data_schema PASSED [ 57%]
apps/world/tools/art-direction/test_art_direction.py::test_palette_json_matches_art_bible PASSED [ 71%]
apps/world/tools/art-direction/test_art_direction.py::test_generated_svg_sheets_exist_parse_as_valid_xml_and_are_deterministic PASSED [ 85%]
apps/world/tools/art-direction/test_art_direction.py::test_licences_manifest_covers_artifacts_with_valid_sha256 PASSED [100%]
7 passed in 0.36s
```

### 3. Privacy Gate (`AGENTS.md` R16 / R21)

```text
node scripts/privacy-scan.mjs apps/world/tools/art-direction docs/results/SDT-IMG-001.md
privacy-scan: PASS, 8 file(s) scanned in apps/world/tools/art-direction, docs/results/SDT-IMG-001.md, 0 findings, 0 allowlisted.
```
