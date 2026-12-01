"""Jarvis robot loadout resolution, safe `skills use` command builder, and offline prompt renderer (SDT-HUB-003).

Enforces:
- Single source of truth: ``packages/world-data/agent-hub/catalog.json`` (schema ``sdt.agent-hub/1``, R20).
- Supply-chain safety (R26 / ADR-016): pinned ``skills@<version>``, ``use . --skill <name>`` only (never install),
  project-scope only (never ``-g``, ``--global``, ``--all``, ``-y``, ``--yes``), and telemetry disabled
  (``DISABLE_TELEMETRY=1``, ``DO_NOT_TRACK=1``).
- Subscription owner-only gate (R22 / ADR-006): dispatching subscription-backed builders (``workforce == "builders"``)
  or subscription CLI tiers (``claude_cli``, ``antigravity_cli``) requires an authenticated owner ``Caller``;
  missing callers default to ``VISITOR`` (deny by default).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence

from app.core.owner import VISITOR, Caller
from app.core.settings import REPO_ROOT
from app.providers.errors import TierRefused

CATALOG_SCHEMA = "sdt.agent-hub/1"
DEFAULT_CATALOG_REL = Path("packages/world-data/agent-hub/catalog.json")
PINNED_SKILLS_PACKAGE = "skills"
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
CLI_SPEC_RE = re.compile(r"^skills@[0-9]+\.[0-9]+\.[0-9]+$")

ALLOWED_NPX_NAMES = frozenset({"npx", "npx.cmd", "npx.exe"})
FORBIDDEN_FLAGS = frozenset({"-g", "--global", "--all", "-y", "--yes"})
REQUIRED_TELEMETRY_ENV: Mapping[str, str] = MappingProxyType({
    "DISABLE_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
})
ALLOWED_SKILL_PREFIXES = (".agents/skills/", ".claude/skills/")
ALLOWED_DEFINITION_PREFIXES = (".agents/", ".claude/")

OWNER_ONLY_WORKFORCES = frozenset({"builders"})
OWNER_ONLY_TIERS = frozenset({"claude_cli", "antigravity_cli"})


class LoadoutError(ValueError):
    """Base error for Agent Hub loadout loading, validation, and dispatch."""


class CatalogFormatError(LoadoutError):
    """Raised when catalog.json is missing, unreadable, or violates the sdt.agent-hub/1 contract."""


class UnknownRobotError(LoadoutError):
    """Raised when a requested robot ID does not exist in the Agent Hub catalog."""


class UnknownSkillError(LoadoutError):
    """Raised when a requested or referenced skill does not exist in the Agent Hub catalog."""


class SkillFileMissingError(LoadoutError):
    """Raised when a catalogued SKILL.md or definition file is missing or escapes the repository."""


class LoadoutPolicyError(LoadoutError):
    """Raised when a skills CLI invocation violates AGENTS.md R26 safety rules."""


class DispatchRefusedError(LoadoutError, TierRefused):
    """Raised when AGENTS.md R22 forbids dispatching a subscription-backed builder or tier for a visitor."""


@dataclass(frozen=True)
class SkillEntry:
    name: str
    description: str
    path: str
    pack: str
    origin: str
    internal: bool
    portable: bool
    scripts: int
    areas: tuple[str, ...]
    robots: tuple[str, ...]


@dataclass(frozen=True)
class SkillUseCommand:
    skill: str
    argv: tuple[str, ...]
    env: Mapping[str, str]
    cwd: str = "."
    internal: bool = False

    def shell_preview(self) -> str:
        prefix = " ".join(f"{k}={v}" for k, v in self.env.items())
        cmd = " ".join(self.argv)
        return f"{prefix} {cmd}" if prefix else cmd


@dataclass(frozen=True)
class RobotLoadout:
    robot_id: str
    robot: str
    workforce: str
    role: str
    status: str
    definition: str | None
    built_by: tuple[str, ...]
    skills_cli: str
    skills: tuple[SkillEntry, ...]
    commands: tuple[SkillUseCommand, ...]

    @property
    def skill_names(self) -> tuple[str, ...]:
        return tuple(s.name for s in self.skills)

    @property
    def requires_owner(self) -> bool:
        return self.workforce in OWNER_ONLY_WORKFORCES


@dataclass(frozen=True)
class DispatchPlan:
    loadout: RobotLoadout
    caller: Caller
    tier: str | None
    owner_required: bool
    commands: tuple[SkillUseCommand, ...]
    prompt: str | None = None

    @property
    def skill_names(self) -> tuple[str, ...]:
        return self.loadout.skill_names


def validate_skills_command(
    argv: Sequence[str],
    env: Mapping[str, str],
    *,
    expected_cli: str | None = None,
) -> None:
    """Enforce R26 invariants on a `skills use` command and its environment."""
    tokens = tuple(argv)
    for token in tokens:
        if token in FORBIDDEN_FLAGS:
            raise LoadoutPolicyError(f"forbidden skills CLI flag {token!r} (R26: project-scope use only)")

    if len(tokens) != 6:
        raise LoadoutPolicyError(
            f"expected 6 tokens ['npx', 'skills@<ver>', 'use', '.', '--skill', '<name>'], got {len(tokens)}"
        )

    npx_name = Path(tokens[0]).name.lower()
    if npx_name not in ALLOWED_NPX_NAMES:
        raise LoadoutPolicyError(f"unexpected executable {tokens[0]!r}; must be npx")

    cli_spec = tokens[1]
    if not CLI_SPEC_RE.match(cli_spec):
        raise LoadoutPolicyError(f"skills CLI must be pinned as 'skills@<major>.<minor>.<patch>', got {cli_spec!r} (R26)")
    if expected_cli is not None and cli_spec != expected_cli:
        raise LoadoutPolicyError(f"skills CLI {cli_spec!r} does not match catalog pin {expected_cli!r} (R26)")

    if tokens[2] != "use":
        raise LoadoutPolicyError(f"loadout dispatch only allows subcommand 'use', got {tokens[2]!r} (R26)")

    if tokens[3] != ".":
        raise LoadoutPolicyError(f"loadout dispatch must use local project source '.', got {tokens[3]!r} (R26)")

    if tokens[4] != "--skill":
        raise LoadoutPolicyError(f"expected '--skill' flag, got {tokens[4]!r}")

    if not SKILL_NAME_RE.match(tokens[5]):
        raise LoadoutPolicyError(f"invalid skill name {tokens[5]!r}")

    for key, required_value in REQUIRED_TELEMETRY_ENV.items():
        if env.get(key) != required_value:
            raise LoadoutPolicyError(f"required telemetry-off env var {key}={required_value!r} missing or altered (R26)")


def requires_owner(loadout: RobotLoadout, *, tier: str | None = None) -> bool:
    """True when dispatching this robot or tier spends an owner-only subscription (R22)."""
    if loadout.workforce in OWNER_ONLY_WORKFORCES:
        return True
    if tier is not None and tier in OWNER_ONLY_TIERS:
        return True
    return False


def check_dispatch_permission(
    loadout: RobotLoadout,
    caller: Caller | None = None,
    *,
    tier: str | None = None,
) -> None:
    """Reject non-owner callers for subscription-backed builders or CLI tiers (R22)."""
    effective_caller = VISITOR if caller is None else caller
    if requires_owner(loadout, tier=tier) and not effective_caller.owner:
        reason = (
            f"builder robot {loadout.robot_id!r}"
            if loadout.workforce in OWNER_ONLY_WORKFORCES
            else f"subscription tier {tier!r}"
        )
        raise DispatchRefusedError(
            f"dispatching {reason} requires an authenticated owner caller (AGENTS.md R22; got via={effective_caller.via!r})"
        )


def build_subprocess_env(
    command: SkillUseCommand,
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Merge base environment with mandatory telemetry-off flags for subprocess execution."""
    env = dict(os.environ if base_env is None else base_env)
    env.pop("INSTALL_INTERNAL_SKILLS", None)
    for k, v in command.env.items():
        env[k] = v
    for k, v in REQUIRED_TELEMETRY_ENV.items():
        env[k] = v
    return env


def _safe_repo_file(repo_root: Path, rel_posix: str, allowed_prefixes: tuple[str, ...]) -> Path:
    if not isinstance(rel_posix, str) or not rel_posix:
        raise SkillFileMissingError("empty skill or definition path")
    if "\\" in rel_posix or rel_posix.startswith("/") or ".." in rel_posix.split("/"):
        raise SkillFileMissingError(f"unsafe relative path {rel_posix!r}")
    if not rel_posix.startswith(allowed_prefixes):
        raise SkillFileMissingError(f"path {rel_posix!r} is outside allowed roots {allowed_prefixes}")

    root_resolved = repo_root.resolve()
    candidate = (root_resolved / rel_posix).resolve()
    if root_resolved not in candidate.parents:
        raise SkillFileMissingError(f"path {rel_posix!r} escapes repository root")
    if not candidate.is_file():
        raise SkillFileMissingError(f"referenced file not found on disk: {rel_posix}")
    return candidate


def _parse_catalog(catalog_path: Path) -> tuple[str, dict[str, SkillEntry], dict[str, dict[str, Any]]]:
    try:
        raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CatalogFormatError(f"Agent Hub catalog not found at {catalog_path.name}") from None
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogFormatError(f"could not parse Agent Hub catalog: {exc}") from None

    if not isinstance(raw, dict) or raw.get("schema") != CATALOG_SCHEMA:
        raise CatalogFormatError(f"catalog schema must be {CATALOG_SCHEMA!r}, got {raw.get('schema') if isinstance(raw, dict) else type(raw).__name__!r}")

    cli = raw.get("skills_cli")
    if not isinstance(cli, dict):
        raise CatalogFormatError("catalog missing skills_cli object")
    pkg, ver = cli.get("package"), cli.get("version")
    if pkg != PINNED_SKILLS_PACKAGE or not isinstance(ver, str) or not SEMVER_RE.match(ver):
        raise CatalogFormatError(f"invalid skills_cli pin: {cli!r}")
    cli_spec = f"{pkg}@{ver}"

    raw_skills = raw.get("skills")
    raw_agents = raw.get("agents")
    if not isinstance(raw_skills, list) or not isinstance(raw_agents, list):
        raise CatalogFormatError("catalog must contain 'skills' and 'agents' lists")

    skills_by_name: dict[str, SkillEntry] = {}
    for item in raw_skills:
        if not isinstance(item, dict):
            raise CatalogFormatError("skill entry must be an object")
        name = item.get("name")
        path = item.get("path")
        desc = item.get("description")
        if not isinstance(name, str) or not SKILL_NAME_RE.match(name):
            raise CatalogFormatError(f"invalid skill name in catalog: {name!r}")
        if name in skills_by_name:
            raise CatalogFormatError(f"duplicate skill name in catalog: {name!r}")
        if not isinstance(path, str) or not path.startswith(ALLOWED_SKILL_PREFIXES) or not path.endswith("/SKILL.md"):
            raise CatalogFormatError(f"invalid skill path for {name!r}: {path!r}")
        if not isinstance(desc, str) or not desc.strip():
            raise CatalogFormatError(f"skill {name!r} missing description")
        skills_by_name[name] = SkillEntry(
            name=name,
            description=desc,
            path=path,
            pack=str(item.get("pack") or ""),
            origin=str(item.get("origin") or ""),
            internal=bool(item.get("internal", False)),
            portable=bool(item.get("portable", True)),
            scripts=int(item.get("scripts", 0)),
            areas=tuple(str(a) for a in (item.get("areas") or ())),
            robots=tuple(str(r) for r in (item.get("robots") or ())),
        )

    agents_by_id: dict[str, dict[str, Any]] = {}
    for agent in raw_agents:
        if not isinstance(agent, dict):
            raise CatalogFormatError("agent entry must be an object")
        rid = agent.get("id")
        if not isinstance(rid, str) or not rid:
            raise CatalogFormatError(f"invalid agent id: {rid!r}")
        if rid in agents_by_id:
            raise CatalogFormatError(f"duplicate agent id in catalog: {rid!r}")
        agent_skills = agent.get("skills")
        if not isinstance(agent_skills, list) or not agent_skills:
            raise CatalogFormatError(f"agent {rid!r} must declare a non-empty skills list")
        agents_by_id[rid] = agent

    return cli_spec, skills_by_name, agents_by_id


class LoadoutLoader:
    """Resolves robot loadouts, builds safe `skills use` commands, and renders offline prompts."""

    def __init__(
        self,
        *,
        catalog_path: Path | None = None,
        repo_root: Path | None = None,
    ) -> None:
        self.repo_root = (REPO_ROOT if repo_root is None else Path(repo_root)).resolve()
        self.catalog_path = (
            self.repo_root / DEFAULT_CATALOG_REL if catalog_path is None else Path(catalog_path)
        ).resolve()
        self.skills_cli_spec, self._skills, self._agents = _parse_catalog(self.catalog_path)

    def list_robots(self) -> tuple[str, ...]:
        return tuple(self._agents.keys())

    def list_skills(self) -> tuple[str, ...]:
        return tuple(self._skills.keys())

    def resolve_skill(self, skill_name: str) -> SkillEntry:
        if not isinstance(skill_name, str) or not SKILL_NAME_RE.match(skill_name):
            raise UnknownSkillError(f"invalid or uncatalogued skill name {skill_name!r}")
        entry = self._skills.get(skill_name)
        if entry is None:
            raise UnknownSkillError(f"uncatalogued skill {skill_name!r}; not in Agent Hub catalog")
        return entry

    def build_skill_use_command(
        self,
        skill_name: str,
        *,
        npx_bin: str = "npx",
    ) -> SkillUseCommand:
        entry = self.resolve_skill(skill_name)
        env_dict: dict[str, str] = {
            "DISABLE_TELEMETRY": "1",
            "DO_NOT_TRACK": "1",
        }
        if entry.internal:
            env_dict["INSTALL_INTERNAL_SKILLS"] = "1"
        argv = (npx_bin, self.skills_cli_spec, "use", ".", "--skill", entry.name)
        validate_skills_command(argv, env_dict, expected_cli=self.skills_cli_spec)
        return SkillUseCommand(
            skill=entry.name,
            argv=argv,
            env=MappingProxyType(env_dict),
            cwd=".",
            internal=entry.internal,
        )

    def resolve_loadout(
        self,
        robot_id: str,
        *,
        npx_bin: str = "npx",
    ) -> RobotLoadout:
        agent = self._agents.get(robot_id)
        if agent is None:
            known = ", ".join(self._agents)
            raise UnknownRobotError(f"unknown robot id {robot_id!r}; known robots: {known}")

        seen: set[str] = set()
        resolved_skills: list[SkillEntry] = []
        commands: list[SkillUseCommand] = []
        for skill_name in agent["skills"]:
            entry = self.resolve_skill(skill_name)
            if entry.name in seen:
                continue
            seen.add(entry.name)
            resolved_skills.append(entry)
            commands.append(self.build_skill_use_command(entry.name, npx_bin=npx_bin))

        definition = agent.get("definition")
        if definition is not None and not isinstance(definition, str):
            raise CatalogFormatError(f"robot {robot_id!r} definition must be string or null")

        return RobotLoadout(
            robot_id=robot_id,
            robot=str(agent["robot"]),
            workforce=str(agent["workforce"]),
            role=str(agent["role"]),
            status=str(agent["status"]),
            definition=definition,
            built_by=tuple(str(t) for t in (agent.get("built_by") or ())),
            skills_cli=self.skills_cli_spec,
            skills=tuple(resolved_skills),
            commands=tuple(commands),
        )

    def render_loadout_prompt(
        self,
        robot_id: str,
        *,
        include_definition: bool = True,
    ) -> str:
        """Offline renderer: reads each resolved SKILL.md from disk cleanly."""
        loadout = self.resolve_loadout(robot_id)
        sections: list[str] = [
            f"# Robot Loadout: {loadout.robot} (`{loadout.robot_id}`)",
            "",
            f"- Workforce: {loadout.workforce}",
            f"- Role: {loadout.role}",
            f"- Status: {loadout.status}",
            f"- Skills ({len(loadout.skills)}): {', '.join(loadout.skill_names)}",
        ]

        if include_definition and loadout.definition:
            def_path = _safe_repo_file(self.repo_root, loadout.definition, ALLOWED_DEFINITION_PREFIXES)
            def_text = def_path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
            sections.extend([
                "",
                f"## Agent Definition (`{loadout.definition}`)",
                "",
                def_text,
            ])

        for skill in loadout.skills:
            skill_path = _safe_repo_file(self.repo_root, skill.path, ALLOWED_SKILL_PREFIXES)
            body = skill_path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
            sections.extend([
                "",
                f"## Skill: `{skill.name}` (`{skill.path}`)",
                "",
                body,
            ])

        return "\n".join(sections).rstrip("\n") + "\n"

    def prepare_dispatch(
        self,
        robot_id: str,
        *,
        caller: Caller | None = None,
        tier: str | None = None,
        include_prompt: bool = True,
        include_definition: bool = True,
        npx_bin: str = "npx",
    ) -> DispatchPlan:
        """Resolve loadout, enforce R22 owner gate, build safe R26 commands, and optionally render offline prompt."""
        effective_caller = VISITOR if caller is None else caller
        loadout = self.resolve_loadout(robot_id, npx_bin=npx_bin)
        check_dispatch_permission(loadout, effective_caller, tier=tier)
        prompt = (
            self.render_loadout_prompt(robot_id, include_definition=include_definition)
            if include_prompt
            else None
        )
        return DispatchPlan(
            loadout=loadout,
            caller=effective_caller,
            tier=tier,
            owner_required=requires_owner(loadout, tier=tier),
            commands=loadout.commands,
            prompt=prompt,
        )

    def run_skill_use(
        self,
        command: SkillUseCommand,
        *,
        runner: Callable[..., Any] = subprocess.run,
        base_env: Mapping[str, str] | None = None,
        timeout_s: float = 60.0,
    ) -> Any:
        """Execute a validated `skills use` command in project scope with telemetry disabled (R26)."""
        validate_skills_command(command.argv, command.env, expected_cli=self.skills_cli_spec)
        self.resolve_skill(command.skill)
        env = build_subprocess_env(command, base_env=base_env)
        return runner(
            list(command.argv),
            cwd=str(self.repo_root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )


@lru_cache(maxsize=1)
def get_default_loader() -> LoadoutLoader:
    return LoadoutLoader()


def _loader_for(catalog_path: Path | None, repo_root: Path | None) -> LoadoutLoader:
    if catalog_path is None and repo_root is None:
        return get_default_loader()
    return LoadoutLoader(catalog_path=catalog_path, repo_root=repo_root)


def resolve_loadout(
    robot_id: str,
    *,
    catalog_path: Path | None = None,
    repo_root: Path | None = None,
    npx_bin: str = "npx",
) -> RobotLoadout:
    return _loader_for(catalog_path, repo_root).resolve_loadout(robot_id, npx_bin=npx_bin)


def build_skill_use_command(
    skill_name: str,
    *,
    catalog_path: Path | None = None,
    repo_root: Path | None = None,
    npx_bin: str = "npx",
) -> SkillUseCommand:
    return _loader_for(catalog_path, repo_root).build_skill_use_command(skill_name, npx_bin=npx_bin)


def render_loadout_prompt(
    robot_id: str,
    *,
    catalog_path: Path | None = None,
    repo_root: Path | None = None,
    include_definition: bool = True,
) -> str:
    return _loader_for(catalog_path, repo_root).render_loadout_prompt(
        robot_id,
        include_definition=include_definition,
    )


def prepare_dispatch(
    robot_id: str,
    *,
    caller: Caller | None = None,
    tier: str | None = None,
    include_prompt: bool = True,
    include_definition: bool = True,
    catalog_path: Path | None = None,
    repo_root: Path | None = None,
    npx_bin: str = "npx",
) -> DispatchPlan:
    return _loader_for(catalog_path, repo_root).prepare_dispatch(
        robot_id,
        caller=caller,
        tier=tier,
        include_prompt=include_prompt,
        include_definition=include_definition,
        npx_bin=npx_bin,
    )
