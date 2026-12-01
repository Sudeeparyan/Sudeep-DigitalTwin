"""Validation suite for SDT-IMG-001 Protagonist & 13-Robot Art Direction Bible."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ART_DIR = Path(__file__).resolve().parent
REPO_ROOT = ART_DIR.parents[3]
ART_BIBLE_PATH = ART_DIR / "art-bible.json"
PALETTE_PATH = ART_DIR / "palette.json"
LICENCES_PATH = ART_DIR / "licences.json"
SHEETS_DIR = ART_DIR / "sheets"
AGENTS_JSON_PATH = REPO_ROOT / "tools" / "agent-hub" / "agents.json"
AGENT_RECIPE_SCHEMA_PATH = REPO_ROOT / "packages" / "world-data" / "schema" / "agent-recipe.schema.json"

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

EXPECTED_ROBOT_IDS = {
    "opus-01",
    "sonnet-unit",
    "gemini-scout",
    "jarvis-prime",
    "librarian-l5",
    "reel-scout",
    "studio-cam",
    "radar-owl",
    "career-scout",
    "founder-board",
    "repo-gardener",
    "sentinel",
    "chrono",
}

FORBIDDEN_ROBOT_HUMAN_TOKENS = (
    "skin",
    "flesh",
    "lips",
    "nose",
    "mouth",
    "eyebrow",
    "eyelash",
    "cheek",
    "chin",
    "beard",
    "stubble",
    "hair",
    "pores",
    "human_face",
    "human-face",
    "humanoid_face",
)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_render_module():
    spec = importlib.util.spec_from_file_location("sdt_render_sheets", ART_DIR / "render_sheets.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_strings(v)


def test_art_bible_covers_all_13_agents_from_agent_hub() -> None:
    bible = _load_json(ART_BIBLE_PATH)
    agents_doc = _load_json(AGENTS_JSON_PATH)

    robots = bible["robots"]
    assert len(robots) == 13
    assert {r["id"] for r in robots} == EXPECTED_ROBOT_IDS

    hub_agents = {a["id"]: a for a in agents_doc["agents"]}
    assert len(hub_agents) == 13
    assert {r["agent_id"] for r in robots} == set(hub_agents.keys())

    for robot in robots:
        hub_entry = hub_agents[robot["agent_id"]]
        assert robot["display_name"] == hub_entry["robot"]
        assert robot["workforce"] == hub_entry["workforce"]


def test_protagonist_spec_and_budgets() -> None:
    bible = _load_json(ART_BIBLE_PATH)
    protagonist = bible["protagonist"]

    assert protagonist["id"] == "sudeep"
    assert protagonist["is_human"] is True
    assert "GTA-Realism" in protagonist["style_direction"]
    assert protagonist["proportions"]["height_m"] == 1.78
    assert protagonist["proportions"]["build"] == "athletic"

    lods = protagonist["lod_budgets"]
    assert lods["lod0_desktop"]["max_materials"] <= 2
    assert lods["lod0_desktop"]["max_draw_calls"] <= 2
    assert lods["lod0_desktop"]["max_triangles"] <= 30000
    assert lods["standard"]["max_triangles"] <= 15000
    assert lods["lod1_mobile"]["max_triangles"] <= 6500
    assert lods["lod1_mobile"]["max_materials"] == 1

    vrm = protagonist["vrm_contract"]
    assert vrm["format"] == "VRM 1.0"
    assert vrm["humanoid_bone_names_total"] == 55
    assert vrm["humanoid_bones_required"] == 15
    assert vrm["preset_expressions_total"] == 18
    assert set(vrm["visemes"]) == {"aa", "ih", "ou", "ee", "oh"}

    for mat_key, mat in protagonist["palette_and_materials"].items():
        assert HEX_RE.match(mat["hex"]), f"Invalid hex for {mat_key}"
        assert HEX_RE.match(mat["emissive"]), f"Invalid emissive hex for {mat_key}"
        assert 0.0 <= mat["roughness"] <= 1.0
        assert 0.0 <= mat["metalness"] <= 1.0
        assert mat["emissive_intensity"] >= 0.0


def test_r15_non_human_robot_constraints_and_distinct_accent_colors() -> None:
    bible = _load_json(ART_BIBLE_PATH)
    robots = bible["robots"]

    accents: list[str] = []
    for robot in robots:
        rid = robot["id"]
        assert robot["is_human"] is False, f"{rid} must not be human (R15)"
        assert robot["non_human_silhouette"] is True, f"{rid} must require non-human silhouette (R15)"

        constraints = robot["silhouette_constraints"]
        for field in ("chassis_shape", "optic_visor", "antenna_or_thruster", "locomotion_detail"):
            assert isinstance(constraints[field], str) and len(constraints[field].strip()) >= 15

        # Scan all string values in the robot spec for forbidden human-face/skin tokens
        combined_text = " ".join(_iter_strings(robot)).lower()
        for token in FORBIDDEN_ROBOT_HUMAN_TOKENS:
            assert not re.search(rf"\b{re.escape(token)}\b", combined_text), (
                f"R15 violation: forbidden human/skin token '{token}' found in robot '{rid}'"
            )

        pal = robot["palette"]
        for key in ("primary_hex", "secondary_hex", "accent_hex"):
            assert HEX_RE.match(pal[key]), f"{rid} invalid {key}: {pal[key]}"
        accents.append(pal["accent_hex"].upper())

        for mat_name, mat in robot["pbr_materials"].items():
            assert HEX_RE.match(mat["base_color"]), f"{rid}.{mat_name} invalid base_color"
            assert HEX_RE.match(mat["emissive"]), f"{rid}.{mat_name} invalid emissive"
            assert 0.0 <= mat["roughness"] <= 1.0
            assert 0.0 <= mat["metalness"] <= 1.0
            assert mat["emissive_intensity"] >= 0.0
        assert robot["pbr_materials"]["optic_emissive"]["emissive_intensity"] >= 1.0

    # All 13 robot accent hex colors must be strictly unique
    assert len(set(accents)) == 13, f"Duplicate robot accent hex colors detected: {accents}"


def test_robot_factory_recipes_align_with_world_data_schema() -> None:
    bible = _load_json(ART_BIBLE_PATH)
    schema = _load_json(AGENT_RECIPE_SCHEMA_PATH)
    item_props = schema["properties"]["recipes"]["items"]["properties"]

    valid_chassis = set(item_props["chassis"]["enum"])
    valid_head = set(item_props["head"]["enum"])
    valid_locomotion = set(item_props["locomotion"]["enum"])
    valid_back = set(item_props["back"]["enum"])
    valid_palette = set(item_props["palette"]["enum"])

    for robot in bible["robots"]:
        recipe = robot["factory_recipe"]
        assert recipe["chassis"] in valid_chassis, f"{robot['id']} invalid chassis"
        assert recipe["head"] in valid_head, f"{robot['id']} invalid head"
        assert recipe["locomotion"] in valid_locomotion, f"{robot['id']} invalid locomotion"
        assert recipe["back"] in valid_back, f"{robot['id']} invalid back"
        assert recipe["palette"] in valid_palette, f"{robot['id']} invalid palette"


def test_palette_json_matches_art_bible() -> None:
    bible = _load_json(ART_BIBLE_PATH)
    palette = _load_json(PALETTE_PATH)

    assert palette["protagonist"]["id"] == bible["protagonist"]["id"]
    for key, mat in bible["protagonist"]["palette_and_materials"].items():
        assert palette["protagonist"][key] == mat["hex"]

    for state, info in bible["telemetry_status_colors"].items():
        assert palette["telemetry_status"][state] == info["hex"]

    assert set(palette["robots"].keys()) == EXPECTED_ROBOT_IDS
    for robot in bible["robots"]:
        p_entry = palette["robots"][robot["id"]]
        assert p_entry["primary"] == robot["palette"]["primary_hex"]
        assert p_entry["secondary"] == robot["palette"]["secondary_hex"]
        assert p_entry["accent"] == robot["palette"]["accent_hex"]
        assert p_entry["factory_palette"] == robot["factory_recipe"]["palette"]


def test_generated_svg_sheets_exist_parse_as_valid_xml_and_are_deterministic(tmp_path: Path) -> None:
    bible = _load_json(ART_BIBLE_PATH)
    render_mod = _load_render_module()

    sudeep_svg_path = SHEETS_DIR / "sudeep-turnaround.svg"
    crew_svg_path = SHEETS_DIR / "robot-crew-lineup.svg"
    assert sudeep_svg_path.is_file() and sudeep_svg_path.stat().st_size > 1000
    assert crew_svg_path.is_file() and crew_svg_path.stat().st_size > 1000

    # Parse both committed SVGs as strict XML
    sudeep_xml = sudeep_svg_path.read_text(encoding="utf-8")
    crew_xml = crew_svg_path.read_text(encoding="utf-8")
    sudeep_root = ET.fromstring(sudeep_xml)
    crew_root = ET.fromstring(crew_xml)

    assert sudeep_root.tag.endswith("svg")
    assert crew_root.tag.endswith("svg")

    sudeep_ids = {el.attrib.get("id") for el in sudeep_root.iter() if "id" in el.attrib}
    for required_id in (
        "proportion-grid",
        "sudeep-front",
        "sudeep-three-quarter",
        "sudeep-side",
        "sudeep-back",
        "material-swatches-panel",
    ):
        assert required_id in sudeep_ids
    assert "1.78m" in sudeep_xml

    crew_ids = {el.attrib.get("id") for el in crew_root.iter() if "id" in el.attrib}
    assert "reference-sudeep-scale" in crew_ids
    for robot in bible["robots"]:
        assert f"robot-{robot['id']}" in crew_ids
        assert robot["palette"]["accent_hex"] in crew_xml

    # Determinism check: regenerating into tmp_path matches committed SVGs byte-for-byte
    assert render_mod.check_sheets_in_sync(ART_BIBLE_PATH, SHEETS_DIR) == []
    generated = render_mod.generate_all_sheets(ART_BIBLE_PATH, tmp_path)
    assert (tmp_path / "sudeep-turnaround.svg").read_text(encoding="utf-8") == sudeep_xml
    assert (tmp_path / "robot-crew-lineup.svg").read_text(encoding="utf-8") == crew_xml
    assert set(generated.keys()) == {"sudeep-turnaround.svg", "robot-crew-lineup.svg"}


def test_licences_manifest_covers_artifacts_with_valid_sha256() -> None:
    licences = _load_json(LICENCES_PATH)
    assert isinstance(licences, list) and len(licences) >= 5

    approved_licences = {"CC0-1.0", "MIT", "Apache-2.0", "Owner-authored"}
    indexed_paths: set[str] = set()
    for entry in licences:
        rel_path = entry["path"]
        assert "\\" not in rel_path and not rel_path.startswith("/") and ":" not in rel_path
        assert entry["licence"] in approved_licences
        abs_path = REPO_ROOT / rel_path
        assert abs_path.is_file(), f"Missing file listed in licences.json: {rel_path}"
        # Normalize CRLF -> LF so hashes stay deterministic across Windows autocrlf and POSIX checkouts
        raw = abs_path.read_bytes().replace(b"\r\n", b"\n")
        assert entry["bytes"] == len(raw), f"Byte count mismatch for {rel_path}"
        assert entry["sha256"] == hashlib.sha256(raw).hexdigest(), f"SHA-256 mismatch for {rel_path}"
        indexed_paths.add(rel_path)

    for required in (
        "apps/world/tools/art-direction/art-bible.json",
        "apps/world/tools/art-direction/palette.json",
        "apps/world/tools/art-direction/render_sheets.py",
        "apps/world/tools/art-direction/sheets/sudeep-turnaround.svg",
        "apps/world/tools/art-direction/sheets/robot-crew-lineup.svg",
    ):
        assert required in indexed_paths
