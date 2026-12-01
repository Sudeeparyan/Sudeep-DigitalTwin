"""Offline tests for Jarvis robot loadouts, R26 safe `skills use` dispatch, and R22 owner gate (SDT-HUB-003)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.agents.loadouts import (
    FORBIDDEN_FLAGS,
    CatalogFormatError,
    DispatchRefusedError,
    LoadoutLoader,
    LoadoutPolicyError,
    SkillFileMissingError,
    SkillUseCommand,
    UnknownRobotError,
    UnknownSkillError,
    build_skill_use_command,
    build_subprocess_env,
    prepare_dispatch,
    render_loadout_prompt,
    resolve_loadout,
    validate_skills_command,
)
from app.core.owner import VISITOR, Caller
from app.core.settings import REPO_ROOT
from app.providers.errors import TierRefused

EXPECTED_ROBOTS = (
    "claude",
    "sonnet",
    "gemini",
    "jarvis-prime",
    "librarian",
    "reel-scout",
    "studio-cam",
    "radar-owl",
    "career-scout",
    "founder-board",
    "repo-gardener",
    "sentinel",
    "chrono",
)
BUILDER_ROBOTS = ("claude", "sonnet", "gemini")
OPERATOR_ROBOTS = tuple(r for r in EXPECTED_ROBOTS if r not in BUILDER_ROBOTS)


def _read_real_catalog() -> dict:
    return json.loads((REPO_ROOT / "packages/world-data/agent-hub/catalog.json").read_text(encoding="utf-8"))


def test_every_robot_resolves_exact_catalog_skills():
    catalog = _read_real_catalog()
    loader = LoadoutLoader()
    assert loader.list_robots() == EXPECTED_ROBOTS

    expected_cli = f"{catalog['skills_cli']['package']}@{catalog['skills_cli']['version']}"
    assert loader.skills_cli_spec == expected_cli == "skills@1.9.1"

    catalog_agents = {a["id"]: a for a in catalog["agents"]}
    catalog_skills = {s["name"]: s for s in catalog["skills"]}

    for robot_id in EXPECTED_ROBOTS:
        loadout = resolve_loadout(robot_id)
        expected_skills = tuple(catalog_agents[robot_id]["skills"])

        assert loadout.robot_id == robot_id
        assert loadout.skill_names == expected_skills
        assert len(loadout.commands) == len(expected_skills)

        for skill, cmd in zip(loadout.skills, loadout.commands, strict=True):
            assert skill.path == catalog_skills[skill.name]["path"]
            assert cmd.skill == skill.name
            assert cmd.argv == ("npx", "skills@1.9.1", "use", ".", "--skill", skill.name)
            assert cmd.cwd == "."
            assert cmd.env["DISABLE_TELEMETRY"] == "1"
            assert cmd.env["DO_NOT_TRACK"] == "1"
            if skill.internal:
                assert cmd.env.get("INSTALL_INTERNAL_SKILLS") == "1"
            else:
                assert "INSTALL_INTERNAL_SKILLS" not in cmd.env
            assert not (FORBIDDEN_FLAGS & set(cmd.argv))
            preview = cmd.shell_preview()
            assert "DISABLE_TELEMETRY=1" in preview
            assert "DO_NOT_TRACK=1" in preview
            assert f"npx skills@1.9.1 use . --skill {skill.name}" in preview


def test_offline_render_loadout_prompt_contains_only_robot_skills():
    catalog = _read_real_catalog()
    catalog_agents = {a["id"]: a for a in catalog["agents"]}

    for robot_id in EXPECTED_ROBOTS:
        expected_skills = list(catalog_agents[robot_id]["skills"])
        prompt = render_loadout_prompt(robot_id)

        headers = re.findall(r"^## Skill: `([a-z0-9-]+)` \(`([^`]+)`\)$", prompt, re.M)
        rendered_names = [name for name, _ in headers]
        assert rendered_names == expected_skills

        # Every resolved SKILL.md content must be non-empty.
        assert f"# Robot Loadout:" in prompt
        assert f"(`{robot_id}`)" in prompt
        assert len(prompt) > 200


def test_render_loadout_prompt_librarian_definition_toggle():
    with_def = render_loadout_prompt("librarian", include_definition=True)
    without_def = render_loadout_prompt("librarian", include_definition=False)

    assert "## Agent Definition (`.agents/skills/secondbrain/agents/librarian.md`)" in with_def
    assert "## Agent Definition" not in without_def


@pytest.mark.parametrize("bad_robot", ["", "unknown-bot", "opus", "haiku", "../claude"])
def test_unknown_robot_raises_error(bad_robot: str):
    with pytest.raises(UnknownRobotError):
        resolve_loadout(bad_robot)
    with pytest.raises(UnknownRobotError):
        render_loadout_prompt(bad_robot)
    with pytest.raises(UnknownRobotError):
        prepare_dispatch(bad_robot, caller=Caller(owner=True, via="cli-owner"))


@pytest.mark.parametrize("bad_skill", ["", "not-in-catalog", "TDD", "../tdd", "skill;rm -rf /"])
def test_uncatalogued_or_invalid_skill_raises_error(bad_skill: str):
    with pytest.raises(UnknownSkillError):
        build_skill_use_command(bad_skill)


def test_robot_referencing_uncatalogued_skill_in_custom_catalog_is_rejected(tmp_path: Path):
    catalog = {
        "schema": "sdt.agent-hub/1",
        "skills_cli": {"package": "skills", "version": "1.9.1"},
        "skills": [
            {
                "name": "alpha",
                "description": "Alpha test skill.",
                "path": ".agents/skills/test/alpha/SKILL.md",
                "pack": "test",
                "origin": "sdt",
                "upstream": None,
                "commit": None,
                "licence": None,
                "internal": False,
                "portable": True,
                "scripts": 0,
                "flags": [],
                "areas": [],
                "robots": ["bot"],
            }
        ],
        "agents": [
            {
                "id": "bot",
                "robot": "Bot",
                "workforce": "operators",
                "role": "Test bot",
                "status": "active",
                "skills": ["alpha", "ghost-skill"],
                "built_by": ["SDT-HUB-003"],
                "definition": None,
            }
        ],
    }
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
    loader = LoadoutLoader(catalog_path=catalog_path, repo_root=tmp_path)

    with pytest.raises(UnknownSkillError, match="ghost-skill"):
        loader.resolve_loadout("bot")
    with pytest.raises(UnknownSkillError, match="ghost-skill"):
        loader.render_loadout_prompt("bot")


def test_missing_skill_file_and_traversal_are_rejected(tmp_path: Path):
    def make_catalog(skill_path: str) -> Path:
        data = {
            "schema": "sdt.agent-hub/1",
            "skills_cli": {"package": "skills", "version": "1.9.1"},
            "skills": [
                {
                    "name": "alpha",
                    "description": "Alpha test skill.",
                    "path": skill_path,
                    "pack": "test",
                    "origin": "sdt",
                    "upstream": None,
                    "commit": None,
                    "licence": None,
                    "internal": False,
                    "portable": True,
                    "scripts": 0,
                    "flags": [],
                    "areas": [],
                    "robots": ["bot"],
                }
            ],
            "agents": [
                {
                    "id": "bot",
                    "robot": "Bot",
                    "workforce": "operators",
                    "role": "Test bot",
                    "status": "active",
                    "skills": ["alpha"],
                    "built_by": ["SDT-HUB-003"],
                    "definition": None,
                }
            ],
        }
        p = tmp_path / "catalog.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        return p

    # Valid path syntax, but SKILL.md does not exist on disk.
    loader = LoadoutLoader(catalog_path=make_catalog(".agents/skills/test/alpha/SKILL.md"), repo_root=tmp_path)
    with pytest.raises(SkillFileMissingError):
        loader.render_loadout_prompt("bot")

    # Traversal attempt fails during render.
    loader_trav = LoadoutLoader(catalog_path=make_catalog(".agents/skills/../../../etc/SKILL.md"), repo_root=tmp_path)
    with pytest.raises(SkillFileMissingError, match="unsafe relative path"):
        loader_trav.render_loadout_prompt("bot")

    # Path outside allowed skill prefixes fails catalog validation.
    with pytest.raises(CatalogFormatError):
        LoadoutLoader(catalog_path=make_catalog("scripts/SKILL.md"), repo_root=tmp_path)


@pytest.mark.parametrize(
    "argv,env,reason",
    [
        (["npx", "skills@1.9.1", "use", ".", "--skill", "tdd", "-g"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "-g"),
        (["npx", "skills@1.9.1", "use", ".", "--skill", "tdd", "--global"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "--global"),
        (["npx", "skills@1.9.1", "use", ".", "--skill", "tdd", "-y"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "-y"),
        (["npx", "skills@1.9.1", "use", ".", "--skill", "tdd", "--all"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "--all"),
        (["npx", "skills@1.9.1", "add", ".", "--skill", "tdd"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "use"),
        (["npx", "skills", "use", ".", "--skill", "tdd"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "pinned"),
        (["npx", "skills@1.9.1", "use", "vercel-labs/skills", "--skill", "tdd"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "local project source"),
        (["npx", "skills@1.9.1", "use", ".", "--skill", "tdd"], {"DO_NOT_TRACK": "1"}, "DISABLE_TELEMETRY"),
        (["npx", "skills@1.9.1", "use", ".", "--skill", "tdd"], {"DISABLE_TELEMETRY": "1"}, "DO_NOT_TRACK"),
        (["npx", "skills@1.9.1", "use", ".", "--skill", "tdd"], {"DISABLE_TELEMETRY": "0", "DO_NOT_TRACK": "1"}, "DISABLE_TELEMETRY"),
        (["bash", "skills@1.9.1", "use", ".", "--skill", "tdd"], {"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}, "npx"),
    ],
)
def test_validate_skills_command_rejects_r26_violations(argv, env, reason):
    with pytest.raises(LoadoutPolicyError, match=re.escape(reason)):
        validate_skills_command(argv, env, expected_cli="skills@1.9.1")


def test_r22_owner_gate_enforced_for_subscription_backed_builders():
    owner = Caller(owner=True, via="cli-owner")
    visitor = Caller(owner=False, via="api-visitor")

    for builder_id in BUILDER_ROBOTS:
        # Default (None -> VISITOR) and explicit visitor are refused.
        with pytest.raises(DispatchRefusedError) as exc_info:
            prepare_dispatch(builder_id)
        assert isinstance(exc_info.value, TierRefused)

        with pytest.raises(DispatchRefusedError):
            prepare_dispatch(builder_id, caller=visitor)

        with pytest.raises(DispatchRefusedError):
            prepare_dispatch(builder_id, caller=VISITOR)

        # Authenticated owner succeeds and receives exact loadout + offline prompt.
        plan = prepare_dispatch(builder_id, caller=owner)
        assert plan.owner_required is True
        assert plan.caller.owner is True
        assert plan.loadout.robot_id == builder_id
        assert plan.skill_names == resolve_loadout(builder_id).skill_names
        assert plan.prompt is not None
        assert f"(`{builder_id}`)" in plan.prompt


def test_r22_operator_dispatch_local_vs_subscription_tiers():
    owner = Caller(owner=True, via="api-owner")
    visitor = Caller(owner=False, via="api-visitor")

    # Operators on local/default tier can prepare loadout without owner privilege.
    for op_id in ("jarvis-prime", "chrono", "sentinel"):
        plan = prepare_dispatch(op_id, caller=visitor, tier="local")
        assert plan.owner_required is False
        assert plan.skill_names == resolve_loadout(op_id).skill_names

    # Operators dispatched on subscription CLI tiers require owner (R22).
    for tier in ("claude_cli", "antigravity_cli"):
        with pytest.raises(DispatchRefusedError):
            prepare_dispatch("jarvis-prime", caller=visitor, tier=tier)
        with pytest.raises(DispatchRefusedError):
            prepare_dispatch("jarvis-prime", tier=tier)

        plan = prepare_dispatch("jarvis-prime", caller=owner, tier=tier)
        assert plan.owner_required is True
        assert plan.tier == tier


def test_run_skill_use_enforces_telemetry_env_offline():
    loader = LoadoutLoader()
    cmd = loader.build_skill_use_command("sdt-qa")
    recorded: dict = {}

    def fake_runner(argv, **kwargs):
        recorded["argv"] = argv
        recorded["cwd"] = kwargs["cwd"]
        recorded["env"] = kwargs["env"]
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    # Even if caller base_env attempts to turn telemetry back on, telemetry-off flags win.
    res = loader.run_skill_use(
        cmd,
        runner=fake_runner,
        base_env={"PATH": "/usr/bin", "DISABLE_TELEMETRY": "0", "DO_NOT_TRACK": "0"},
    )
    assert res.returncode == 0
    assert recorded["argv"] == ["npx", "skills@1.9.1", "use", ".", "--skill", "sdt-qa"]
    assert Path(recorded["cwd"]).resolve() == REPO_ROOT.resolve()
    assert recorded["env"]["DISABLE_TELEMETRY"] == "1"
    assert recorded["env"]["DO_NOT_TRACK"] == "1"
    assert recorded["env"]["INSTALL_INTERNAL_SKILLS"] == "1"

    # Non-internal skill does not leak INSTALL_INTERNAL_SKILLS from base_env.
    public_cmd = loader.build_skill_use_command("tdd")
    merged = build_subprocess_env(public_cmd, base_env={"INSTALL_INTERNAL_SKILLS": "1", "DISABLE_TELEMETRY": "0"})
    assert merged["DISABLE_TELEMETRY"] == "1"
    assert merged["DO_NOT_TRACK"] == "1"
    assert "INSTALL_INTERNAL_SKILLS" not in merged


def test_run_skill_use_rejects_tampered_command():
    loader = LoadoutLoader()
    bad_cmd = SkillUseCommand(
        skill="tdd",
        argv=("npx", "skills@1.9.1", "add", ".", "--skill", "tdd", "-g"),
        env={"DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"},
    )
    with pytest.raises(LoadoutPolicyError):
        loader.run_skill_use(bad_cmd, runner=lambda *a, **k: None)


@pytest.mark.parametrize(
    "filename,expected_name,expected_model",
    [
        ("sonnet-worker.md", "sonnet-worker", "sonnet"),
        ("haiku-worker.md", "haiku-worker", "haiku"),
    ],
)
def test_builder_agent_definitions_are_clean_and_valid(filename: str, expected_name: str, expected_model: str):
    path = REPO_ROOT / ".claude" / "agents" / filename
    assert path.is_file(), f"missing {path}"
    raw = path.read_bytes()
    assert b"\0" not in raw

    text = raw.decode("utf-8").replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, f"{filename} missing YAML frontmatter"
    fm_lines = m.group(1).splitlines()
    keys = [line.split(":", 1)[0].strip() for line in fm_lines if ":" in line and not line.startswith(" ")]
    assert len(keys) == len(set(keys)), f"duplicate frontmatter keys in {filename}: {keys}"
    assert "hooks" not in keys

    assert f"name: {expected_name}" in fm_lines
    assert f"model: {expected_model}" in fm_lines
    assert any(line.startswith("description:") for line in fm_lines)
    assert any(line.startswith("tools:") for line in fm_lines)
    assert "DISABLE_TELEMETRY=1" in text
    assert "DO_NOT_TRACK=1" in text
    assert "skills@1.9.1 use . --skill" in text
