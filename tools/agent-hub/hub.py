# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Agent Hub: every stored skill and agent in one audited catalog (docs/plans/15, ADR-016, AGENTS.md R26).

  uv run tools/agent-hub/hub.py audit                 check every stored skill (exit 1 on any problem)
  uv run tools/agent-hub/hub.py build [--check]       write (or verify) catalog.json and docs/AGENT_HUB.md
  uv run tools/agent-hub/hub.py search <words...>     find skills by name or description
  uv run tools/agent-hub/hub.py show <skill>          one skill: origin, licence, areas, robots, how to use it
  uv run tools/agent-hub/hub.py robot [<id>]          a robot's loadout (no id: list robots)
  uv run tools/agent-hub/hub.py cli-check             the pinned skills CLI lists exactly the catalog's skills
  uv run tools/agent-hub/hub.py install --into <project> [--pack P] [--skill S] [--check] [--update]
        hand skills to another project at project scope, with a lock file and HUB_INPUTS.md (install.py)

Only git-tracked files are read, so untracked or private files can never enter the catalog. Nothing is installed:
`show` and `robot` print `skills use` commands, which hand a skill to an agent without installing it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILL_ROOTS = (".agents/skills/", ".claude/skills/")
GUARDED_ROOTS = (".agents/", ".claude/")
ROUTER = ".agents/SKILL_ROUTER.md"
PACKS = "tools/agent-hub/packs.json"
AGENTS = "tools/agent-hub/agents.json"
CATALOG = "packages/world-data/agent-hub/catalog.json"
MARKDOWN = "docs/AGENT_HUB.md"
SKILLS_CLI = ("skills", "1.9.1")

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SCRIPT_EXT = {".py", ".mjs", ".js", ".cjs", ".ts", ".sh", ".ps1", ".bat", ".cmd"}
FORBIDDEN_DIRS = {"hooks", ".claude-plugin", ".codex-plugin"}
FORBIDDEN_FILES = {"plugin.json", "marketplace.json"}
HOOK_EVENTS = re.compile(r'"(PreToolUse|PostToolUse|PostToolUseFailure|SessionStart|SessionEnd|Stop|SubagentStop|UserPromptSubmit|PreCompact|Notification)"\s*:')
GLOBAL_INSTALL = re.compile(r"(npm (install|i) (-g|--global)\b|skills add [^\n]*(\s-g\b|--global)|brew install\b|winget install\b|pip install --user\b)")


# Media a skill may carry as data (fonts, images, sounds, short clips): allowed only when the bytes match the name,
# so an executable cannot pass as a picture. Anything else binary is refused (docs/plans/16 §5, owner-reviewed).
MEDIA_SIGNATURES = {
    ".png": ("image", lambda d: d.startswith(b"\x89PNG\r\n\x1a\n")),
    ".jpg": ("image", lambda d: d.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("image", lambda d: d.startswith(b"\xff\xd8\xff")),
    ".gif": ("image", lambda d: d[:6] in (b"GIF87a", b"GIF89a")),
    ".webp": ("image", lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP"),
    ".woff": ("font", lambda d: d[:4] == b"wOFF"),
    ".woff2": ("font", lambda d: d[:4] == b"wOF2"),
    ".ttf": ("font", lambda d: d[:4] in (b"\x00\x01\x00\x00", b"true")),
    ".otf": ("font", lambda d: d[:4] == b"OTTO"),
    ".mp3": ("audio", lambda d: d[:3] == b"ID3" or (len(d) > 1 and d[0] == 0xFF and d[1] & 0xE0 == 0xE0)),
    ".wav": ("audio", lambda d: d[:4] == b"RIFF" and d[8:12] == b"WAVE"),
    ".ogg": ("audio", lambda d: d[:4] == b"OggS"),
    ".m4a": ("audio", lambda d: d[4:8] == b"ftyp"),
    ".mp4": ("video", lambda d: d[4:8] == b"ftyp"),
    ".webm": ("video", lambda d: d[:4] == b"\x1a\x45\xdf\xa3"),
}


def media_kind(filename: str, data: bytes) -> str | None:
    """'image' / 'font' / 'audio' / 'video' when the file's bytes match its extension, else None."""
    sig = MEDIA_SIGNATURES.get(Path(filename).suffix.lower())
    return sig[0] if sig and sig[1](data) else None


class _UniqueKeys(yaml.SafeLoader):
    """YAML silently keeps the last duplicate key; several skill tools reject the file instead."""


def _unique_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}", key_node.start_mark)
        seen.add(key)
    return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)


_UniqueKeys.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return sorted(p for p in out.decode("utf-8").split("\0") if p and (root / p).is_file())


def untracked_skill_files(root: Path) -> list[str]:
    """Files in skill folders that git does not track yet: the catalog cannot see them until `git add`."""
    out = subprocess.run(["git", "ls-files", "-z", "--others", "--exclude-standard", "--", *GUARDED_ROOTS],
                         cwd=root, capture_output=True, check=True).stdout
    return sorted(p for p in out.decode("utf-8").split("\0") if p and "__pycache__" not in p)


# The catalog ships in the world app, whose leak gate (scripts/privacy-scan.mjs) rejects private vault
# paths. Public skill descriptions that name a vault folder are reworded, so the gate never needs an
# exception that would also let a real vault path through.
PUBLIC_REWORDINGS = ((re.compile(r"`?00-inbox/?`?"), "the inbox"),)


def public_text(text: str) -> str:
    for pattern, replacement in PUBLIC_REWORDINGS:
        text = pattern.sub(replacement, text)
    return text


def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\s*(\n|$)", text.replace("\r\n", "\n").lstrip("﻿"), re.S)
    if not m:
        raise ValueError("no YAML frontmatter")
    data = yaml.load(m.group(1), Loader=_UniqueKeys)
    if not isinstance(data, dict):
        raise ValueError("frontmatter is not a mapping")
    return data


def router_areas(text: str) -> dict[str, list[str]]:
    """{skill path relative to the repo: [areas]} from the router table (rows '| **AREA** ... |' and '| |')."""
    areas: dict[str, list[str]] = {}
    in_table, current = False, None
    for line in text.splitlines():
        if line.startswith("## "):
            in_table = line.startswith("## Router")
            continue
        if not in_table or not line.startswith("|"):
            continue
        head = re.match(r"^\| \*\*([A-Z]+)\*\*", line)
        if head:
            current = head.group(1)
        elif not line.startswith("| |"):
            continue
        for token in re.findall(r"`([^`]*SKILL\.md)`", line):
            path = token if token.startswith(".") else f".agents/skills/{token}"
            if current and current not in areas.setdefault(path, []):
                areas[path].append(current)
    return areas


def load_json(root: Path, rel: str):
    return json.loads((root / rel).read_text(encoding="utf-8"))


def _pack_for(path: str, packs: list[dict]) -> dict | None:
    hits = [p for p in packs if path.startswith(p["prefix"])]
    return max(hits, key=lambda p: len(p["prefix"])) if hits else None


def analyse(root: Path, files: list[str] | None = None) -> tuple[list[str], list[dict], list[dict]]:
    """Return (errors, skills, agents). Errors are the audit; skills and agents are catalog entries."""
    files = tracked_files(root) if files is None else files
    errors: list[str] = []
    packs = load_json(root, PACKS)["packs"]
    robots = load_json(root, AGENTS)["agents"]
    guarded = [f for f in files if f.startswith(GUARDED_ROOTS)]

    # Rules for every stored file under .agents/ and .claude/: no hooks, no plugin manifests, no binaries.
    for f in guarded:
        parts = f.split("/")
        if FORBIDDEN_DIRS & set(parts[:-1]):
            errors.append(f"{f}: hook or plugin folder (ADR-015, R26)")
        if parts[-1] in FORBIDDEN_FILES:
            errors.append(f"{f}: plugin manifest (R26)")
        data = (root / f).read_bytes()
        if b"\0" in data and not media_kind(parts[-1], data):
            errors.append(f"{f}: binary file in a skill folder (R26; only fonts, images and sounds whose bytes match)")
        elif parts[-1].endswith(".json") and HOOK_EVENTS.search(data.decode("utf-8", "replace")):
            errors.append(f"{f}: declares agent hook events (R26)")

    skill_files = [f for f in guarded if f.startswith(SKILL_ROOTS) and f.endswith("/SKILL.md")]
    folders = [f.rsplit("/", 1)[0] + "/" for f in skill_files]
    areas = router_areas((root / ROUTER).read_text(encoding="utf-8")) if (root / ROUTER).is_file() else {}
    skills: list[dict] = []
    by_name: dict[str, str] = {}
    for f in skill_files:
        folder = f.rsplit("/", 1)[0] + "/"
        try:
            meta = frontmatter((root / f).read_text(encoding="utf-8"))
        except (ValueError, yaml.YAMLError) as exc:
            errors.append(f"{f}: unloadable frontmatter: {str(exc).splitlines()[0]}")
            continue
        name, description = meta.get("name"), meta.get("description")
        if not isinstance(name, str) or not NAME_RE.match(name):
            errors.append(f"{f}: name must be lower-case words joined by hyphens, got {name!r}")
            continue
        if not isinstance(description, str) or not description.strip():
            errors.append(f"{f}: missing description")
            continue
        if "hooks" in meta:
            errors.append(f"{f}: frontmatter declares hooks (R26)")
        if name in by_name:
            errors.append(f"{f}: duplicate skill name {name!r} (also {by_name[name]}); the CLI keeps only one")
            continue
        by_name[name] = f

        pack = _pack_for(f, packs)
        if pack is None:
            errors.append(f"{f}: no provenance entry in {PACKS}")
            continue
        own = [g for g in guarded if g.startswith(folder)
               and not any(g.startswith(o) and o != folder and o.startswith(folder) for o in folders)]
        if pack["origin"] in ("upstream", "adapted"):
            wanted = [("LICENSE", pack["licence_file"])]
            if "notice_file" in pack:
                wanted.append(("NOTICE", pack["notice_file"]))
            for filename, source in wanted:
                target = folder + filename
                if target not in own:
                    errors.append(f"{f}: third-party skill without its {filename} inside the folder")
                elif lf((root / target).read_bytes()) != lf((root / source).read_bytes()):
                    errors.append(f"{target}: differs from the pack's {source}")
        text = (root / f).read_text(encoding="utf-8")
        flags = []
        if any(g.endswith(".md") and GLOBAL_INSTALL.search((root / g).read_text(encoding="utf-8", errors="replace")) for g in own):
            flags.append("global-install-text")
        internal = bool((meta.get("metadata") or {}).get("internal")) if isinstance(meta.get("metadata"), dict) else False
        skills.append({
            "name": name,
            "description": public_text(" ".join(description.split())),
            "path": f,
            "pack": pack["id"],
            "origin": pack["origin"],
            "upstream": pack.get("upstream"),
            "commit": pack.get("commit"),
            "licence": pack.get("licence"),
            "internal": internal,
            "portable": "../" not in text,
            "scripts": sum(1 for g in own if Path(g).suffix.lower() in SCRIPT_EXT),
            "flags": flags,
            "areas": sorted(areas.get(f, [])),
            "robots": [],
        })

    for path in sorted(areas):
        if path not in files:
            errors.append(f"{ROUTER}: routes to a missing skill {path}")

    tasks_text = (root / "TASKS.md").read_text(encoding="utf-8") if (root / "TASKS.md").is_file() else ""
    by_skill = {s["name"]: s for s in skills}
    seen_ids: set[str] = set()
    for robot in robots:
        rid = robot["id"]
        if rid in seen_ids:
            errors.append(f"{AGENTS}: duplicate robot id {rid!r}")
        seen_ids.add(rid)
        for skill in robot["skills"]:
            if skill not in by_skill:
                errors.append(f"{AGENTS}: {rid} carries unknown skill {skill!r}")
            else:
                by_skill[skill]["robots"].append(rid)
        if robot["definition"] and robot["definition"] not in files:
            errors.append(f"{AGENTS}: {rid} definition file is missing: {robot['definition']}")
        for task in robot["built_by"]:
            if tasks_text and f"`{task}`" not in tasks_text:
                errors.append(f"{AGENTS}: {rid} names unknown task {task}")

    for s in skills:
        s["robots"].sort()
    skills.sort(key=lambda s: s["name"])
    return errors, skills, robots


def catalog_dict(skills: list[dict], robots: list[dict]) -> dict:
    return {
        "schema": "sdt.agent-hub/1",
        "skills_cli": {"package": SKILLS_CLI[0], "version": SKILLS_CLI[1]},
        "skills": skills,
        "agents": [{k: r[k] for k in ("id", "robot", "workforce", "role", "status", "skills", "built_by", "definition")} for r in robots],
    }


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("<", "&lt;")


def _short(description: str, limit: int = 140) -> str:
    first = re.split(r"(?<=[.!?])\s", description, maxsplit=1)[0]
    return first if len(first) <= limit else first[: limit - 1].rstrip() + "…"


def markdown(catalog: dict) -> str:
    skills, agents = catalog["skills"], catalog["agents"]
    cli = f"{catalog['skills_cli']['package']}@{catalog['skills_cli']['version']}"
    lines = [
        "# Agent Hub",
        "",
        "> Generated by `tools/agent-hub/hub.py build` from the skills stored in this repo. **Do not edit.** "
        "Design and rules: [15-AGENT-HUB.md](plans/15-AGENT-HUB.md), `AGENTS.md` R26.",
        "",
        f"**{len(skills)} skills · {len(agents)} robots.** "
        f"{sum(1 for s in skills if s['internal'])} work only inside this repo · "
        f"{sum(1 for s in skills if not s['portable'])} are not portable (they point at sibling files).",
        "",
        "## Use It",
        "",
        "```bash",
        "uv run tools/agent-hub/hub.py search <words>      # find a skill",
        "uv run tools/agent-hub/hub.py show <skill>        # origin, licence, robots, how to use it",
        "uv run tools/agent-hub/hub.py robot <id>          # a robot's loadout",
        f"DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 npx {cli} use . --skill <skill>   # hand one skill to an agent, nothing installed",
        "```",
        "",
        "On Windows PowerShell, set the two variables first: `$env:DISABLE_TELEMETRY=1; $env:DO_NOT_TRACK=1`.",
        "",
        "## Add a Skill from Outside (intake gate, R26)",
        "",
        "```bash",
        "uv run tools/agent-hub/intake.py fetch <owner/repo> --skill <name>   # quarantine + scan; nothing runs",
        "uv run tools/agent-hub/intake.py adopt <folder> --pack <pack-id>     # you only: your own PowerShell, cmd or Windows Terminal",
        "uv run tools/agent-hub/intake.py updates                             # upstreams that moved (also weekly in GitHub Actions)",
        "```",
        "",
        "## Robots",
        "",
        "| Robot | Id | Workforce | Status | Role | Skills |",
        "|---|---|---|---|---|---|",
    ]
    for a in agents:
        lines.append(f"| **{a['robot']}** | `{a['id']}` | {a['workforce']} | {a['status']} | {_cell(a['role'])} | "
                     + ", ".join(f"`{s}`" for s in a["skills"]) + " |")
    lines += ["", "## Skills by Pack", ""]
    for pack in sorted({s["pack"] for s in skills}):
        group = [s for s in skills if s["pack"] == pack]
        origins = sorted({f"{s['upstream']} @ `{s['commit']}` ({s['licence'] or 'owner'})" if s["upstream"] else "written for this repo"
                          for s in group})
        lines += [f"### `{pack}` ({len(group)})", "", "From: " + "; ".join(origins) + ".", "",
                  "| Skill | What it does | Areas | Robots | Notes |", "|---|---|---|---|---|"]
        for s in group:
            notes = []
            if s["internal"]:
                notes.append("repo only")
            if not s["portable"]:
                notes.append("not portable")
            if s["scripts"]:
                notes.append(f"{s['scripts']} script{'s' if s['scripts'] != 1 else ''}")
            if "global-install-text" in s["flags"]:
                notes.append("docs mention global installs")
            lines.append(f"| [`{s['name']}`](../{s['path']}) | {_cell(_short(s['description']))} | {', '.join(s['areas'])} | "
                         f"{', '.join(s['robots'])} | {', '.join(notes)} |")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def outputs(skills: list[dict], robots: list[dict]) -> dict[str, str]:
    catalog = catalog_dict(skills, robots)
    return {CATALOG: json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", MARKDOWN: markdown(catalog)}


def parse_cli_list(text: str) -> tuple[int | None, list[str]]:
    """Names from `skills add <path> --list`: lines like '│    <name>' (descriptions are indented further)."""
    clean = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    found = re.search(r"Found (\d+) skills?", clean)
    names = re.findall(r"^[│|] {4}([a-z0-9][a-z0-9._-]*)\s*$", clean, re.M)
    return (int(found.group(1)) if found else None), sorted(set(names))


def run_cli_list(root: Path, include_internal: bool) -> tuple[int | None, list[str], str]:
    npx = shutil.which("npx")
    if not npx:
        raise SystemExit("npx (Node 22.20+) is needed for cli-check")
    env = {**os.environ, "DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}
    env.pop("INSTALL_INTERNAL_SKILLS", None)
    if include_internal:
        env["INSTALL_INTERNAL_SKILLS"] = "1"
    r = subprocess.run([npx, "-y", f"{SKILLS_CLI[0]}@{SKILLS_CLI[1]}", "add", str(root), "--list"],
                       cwd=root, env=env, capture_output=True, timeout=600)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    if r.returncode != 0:
        raise SystemExit(f"skills CLI failed (exit {r.returncode}):\n{text[-2000:]}")
    count, names = parse_cli_list(text)
    return count, names, text


def cli_check(root: Path, skills: list[dict]) -> list[str]:
    problems: list[str] = []
    for include_internal in (True, False):
        want = sorted(s["name"] for s in skills if include_internal or not s["internal"])
        count, names, text = run_cli_list(root, include_internal)
        label = "with internal skills" if include_internal else "as outsiders see it"
        if re.search(r"SKILLS_SKILL_SKIPPED", text):
            problems.append(f"{label}: the CLI skipped a skill")
        if count != len(want):
            problems.append(f"{label}: CLI found {count}, catalog has {len(want)}")
        for missing in sorted(set(want) - set(names)):
            problems.append(f"{label}: CLI does not list {missing}")
        for extra in sorted(set(names) - set(want)):
            problems.append(f"{label}: CLI lists {extra}, not in the catalog")
        if not problems:
            print(f"cli-check {label}: skills@{SKILLS_CLI[1]} lists exactly the {len(want)} catalog skills")
    return problems


def describe(s: dict) -> str:
    origin = f"{s['upstream']} @ {s['commit']} ({s['licence'] or 'owner'})" if s["upstream"] else "written for this repo"
    lines = [f"{s['name']}  [{s['pack']}]", f"  {s['description']}", f"  file:    {s['path']}", f"  origin:  {origin}",
             f"  areas:   {', '.join(s['areas']) or '-'}", f"  robots:  {', '.join(s['robots']) or '-'}",
             f"  scripts: {s['scripts']}   portable: {'yes' if s['portable'] else 'no (needs sibling files)'}   "
             f"repo only: {'yes' if s['internal'] else 'no'}" + (f"   flags: {', '.join(s['flags'])}" if s["flags"] else ""),
             f"  use:     npx {SKILLS_CLI[0]}@{SKILLS_CLI[1]} use . --skill {s['name']}   (telemetry off, nothing installed)"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="hub.py", description="Agent Hub")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("audit")
    sub.add_parser("build").add_argument("--check", action="store_true")
    sub.add_parser("search").add_argument("words", nargs="+")
    sub.add_parser("show").add_argument("skill")
    sub.add_parser("robot").add_argument("id", nargs="?")
    sub.add_parser("cli-check")
    ins = sub.add_parser("install")
    ins.add_argument("--into", required=True, help="the project folder (a git repo)")
    ins.add_argument("--pack", action="append", default=[])
    ins.add_argument("--skill", action="append", default=[])
    ins.add_argument("--dest", action="append", help="skill folder inside the project (default .claude/skills)")
    ins.add_argument("--check", action="store_true", help="only report what is out of step; exit 1 if anything is")
    ins.add_argument("--update", action="store_true", help="take newer hub versions of installed skills")
    args = ap.parse_args(argv)

    errors, skills, robots = analyse(ROOT)
    if args.cmd in ("audit", "build") and (new := untracked_skill_files(ROOT)):
        print(f"warning: {len(new)} untracked file(s) in skill folders are not checked or counted yet; "
              f"`git add` them, then re-run: {', '.join(new[:5])}", file=sys.stderr)
    if args.cmd in ("audit", "build", "cli-check", "install") and errors:
        for e in errors:
            print(f"FAIL {e}")
        print(f"agent hub: {len(errors)} problem(s)")
        return 1
    if args.cmd == "audit":
        print(f"ok: {len(skills)} skills, {len(robots)} robots; frontmatter, names, licences, router, loadouts, no hooks/binaries")
        return 0
    if args.cmd == "build":
        stale = []
        for rel, content in outputs(skills, robots).items():
            path = ROOT / rel
            current = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.is_file() else None
            if current != content:
                stale.append(rel)
                if not args.check:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(content, encoding="utf-8", newline="\n")
        if args.check and stale:
            print("stale, run `uv run tools/agent-hub/hub.py build`: " + ", ".join(stale))
            return 1
        print(("up to date" if args.check else f"wrote {len(stale)} file(s)") + f": {len(skills)} skills, {len(robots)} robots")
        return 0
    if args.cmd == "install":
        import install  # noqa: PLC0415 - sibling module

        code, text = install.run(ROOT, skills, tracked_files(ROOT), Path(args.into), args.pack, args.skill,
                                 args.dest, args.check, args.update)
        print(text)
        return code
    if args.cmd == "cli-check":
        problems = cli_check(ROOT, skills)
        for p in problems:
            print(f"FAIL {p}")
        return 1 if problems else 0
    if args.cmd == "search":
        words = [w.lower() for w in args.words]
        hits = [s for s in skills if all(w in f"{s['name']} {s['description']}".lower() for w in words)]
        for s in hits:
            print(f"{s['name']:28} {_short(s['description'], 90)}")
        print(f"{len(hits)} skill(s)")
        return 0
    if args.cmd == "show":
        hit = next((s for s in skills if s["name"] == args.skill), None)
        if not hit:
            print(f"no skill named {args.skill!r}; try: hub.py search {args.skill}")
            return 1
        print(describe(hit))
        return 0
    if args.id is None:
        for r in robots:
            print(f"{r['id']:14} {r['robot']:14} {r['status']:8} {len(r['skills'])} skills  {r['role']}")
        return 0
    robot = next((r for r in robots if r["id"] == args.id), None)
    if not robot:
        print(f"no robot {args.id!r}; run `hub.py robot` for the list")
        return 1
    by_name = {s["name"]: s for s in skills}
    print(f"{robot['robot']} ({robot['id']}, {robot['workforce']}, {robot['status']}): {robot['role']}")
    for name in robot["skills"]:
        s = by_name.get(name)
        print(f"  {name:24} {s['path'] if s else 'MISSING'}")
    print(f"hand a skill to this robot: npx {SKILLS_CLI[0]}@{SKILLS_CLI[1]} use . --skill <name>   (telemetry off)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
