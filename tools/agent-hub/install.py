"""Hand hub skills to another project, at project scope (SDT-HUB-006, docs/plans/16 §6). Used by `hub.py install`.

A project lists what it takes from the hub in `<project>/hub-inputs.json`:

    {"schema": "sdt.hub-inputs/1", "project": "AI_Video_Generator", "packs": ["video-studio"],
     "skills": ["ponytail"], "dest": [".claude/skills", ".agents/skills"]}

`install` copies those skills (git-tracked hub files only, each with its licence) into the project, records every
skill's source repo, commit, licence and content hash in `<dest>/hub-lock.json`, and writes `HUB_INPUTS.md`: the
project's input repos and how to develop with them. Nothing is installed globally, ever (AGENTS.md R25, R26).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path

INPUTS = "hub-inputs.json"
LOCK = "hub-lock.json"
REPORT = "HUB_INPUTS.md"
DEFAULT_DEST = [".claude/skills"]
HUB_NAME = "Sudeeparyan/Sudeep-DigitalTwin"


class InstallError(SystemExit):
    pass


def check_project(project: Path, hub_root: Path) -> Path:
    """The target must be a git project of its own: never the hub, the home folder or a user-level .claude folder."""
    project = project.resolve()
    home = Path.home().resolve()
    if not project.is_dir():
        raise InstallError(f"{project} is not a folder")
    if project == hub_root.resolve():
        raise InstallError("the hub cannot install into itself")
    if project == home or project in (home / ".claude").parents or home / ".claude" in (project, *project.parents):
        raise InstallError("refusing the home folder or a user-level .claude folder: project scope only (R26)")
    if not (project / ".git").exists():
        raise InstallError(f"{project} is not a git project; skills are installed into projects only")
    return project


def load_inputs(project: Path) -> dict:
    path = project / INPUTS
    if not path.is_file():
        raise InstallError(f"{path} is missing: list the packs and skills this project takes from the hub "
                           f"(see tools/agent-hub/install.py), or pass --pack / --skill")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "sdt.hub-inputs/1":
        raise InstallError(f"{path}: expected schema sdt.hub-inputs/1")
    return data


def resolve(catalog_skills: list[dict], packs: list[str], names: list[str]) -> list[dict]:
    """Catalog entries for the wanted packs and skills. Repo-only and non-portable skills cannot leave the hub."""
    by_name = {s["name"]: s for s in catalog_skills}
    unknown_packs = [p for p in packs if not any(s["pack"] == p for s in catalog_skills)]
    unknown = [n for n in names if n not in by_name]
    if unknown_packs or unknown:
        raise InstallError("not in the hub catalog: " + ", ".join(unknown_packs + unknown))
    chosen = {s["name"]: s for s in catalog_skills if s["pack"] in packs}
    chosen.update({n: by_name[n] for n in names})
    refused = []
    for s in list(chosen.values()):
        if s["internal"]:
            refused.append(f"{s['name']} (works only inside the hub repo)")
        elif not s["portable"]:
            refused.append(f"{s['name']} (refers to files outside its folder)")
    explicit = [r for r in refused if r.split(" ", 1)[0] in names]
    if explicit:
        raise InstallError("cannot hand out: " + "; ".join(explicit))
    return sorted((s for s in chosen.values() if s["portable"] and not s["internal"]), key=lambda s: s["name"])


def skill_files(skill_path: str, tracked: list[str]) -> list[str]:
    """Tracked files of one skill folder, without nested skill folders (each of those is its own skill)."""
    folder = skill_path.rsplit("/", 1)[0] + "/"
    nested = {f.rsplit("/", 1)[0] + "/" for f in tracked
              if f.startswith(folder) and f.endswith("/SKILL.md") and f.rsplit("/", 1)[0] + "/" != folder}
    return [f for f in tracked if f.startswith(folder) and not any(f.startswith(n) for n in nested)
            and "__pycache__" not in f.split("/")]


def files_hash(entries: list[tuple[str, bytes]]) -> str:
    """Content hash of a skill folder (same idea as the skills CLI lock: path, size, bytes; CRLF counted as LF)."""
    h = hashlib.sha256()
    for rel, data in sorted(entries):
        if b"\0" not in data:
            data = data.replace(b"\r\n", b"\n")
        h.update(rel.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def hub_entries(hub_root: Path, skill: dict, tracked: list[str]) -> list[tuple[str, bytes]]:
    folder = skill["path"].rsplit("/", 1)[0] + "/"
    return [(f[len(folder):], (hub_root / f).read_bytes()) for f in skill_files(skill["path"], tracked)]


def installed_entries(folder: Path) -> list[tuple[str, bytes]]:
    return [(p.relative_to(folder).as_posix(), p.read_bytes()) for p in sorted(folder.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts]


def hub_commit(hub_root: Path) -> str:
    r = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=hub_root, capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def plan(hub_root: Path, project: Path, skills: list[dict], dest: str, tracked: list[str]) -> list[dict]:
    """One row per skill: install (new), update (hub changed, no local edits), same, edited (local edits),
    conflict (a folder of the project's own with that name)."""
    lock = read_lock(project / dest)
    rows = []
    for s in skills:
        entries = hub_entries(hub_root, s, tracked)
        want = files_hash(entries)
        target = project / dest / s["name"]
        locked = lock["skills"].get(s["name"])
        if not target.exists():
            state = "install"
        elif not locked:
            state = "conflict"
        else:
            have = files_hash(installed_entries(target))
            if have != locked["hash"]:
                state = "edited"
            elif have == want:
                state = "same"
            else:
                state = "update"
        rows.append({"skill": s, "entries": entries, "hash": want, "state": state, "dest": dest})
    return rows


def read_lock(folder: Path) -> dict:
    path = folder / LOCK
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"schema": "sdt.hub-lock/1", "hub": HUB_NAME, "skills": {}}


def apply(project: Path, rows: list[dict], commit: str, allow_update: bool) -> dict[str, list[str]]:
    blocked = [r for r in rows if r["state"] in ("conflict", "edited") or (r["state"] == "update" and not allow_update)]
    if blocked:
        why = {"conflict": "the project already has its own skill with this name",
               "edited": "the installed copy was edited by hand (move your change into the hub or a new skill)",
               "update": "the hub has a newer version (run again with --update)"}
        raise InstallError("nothing installed:\n" + "\n".join(
            f"  {r['dest']}/{r['skill']['name']}: {why[r['state']]}" for r in blocked))
    done: dict[str, list[str]] = {"install": [], "update": [], "same": []}
    for dest in sorted({r["dest"] for r in rows}):
        lock = read_lock(project / dest)
        for r in (x for x in rows if x["dest"] == dest):
            s, target = r["skill"], project / dest / r["skill"]["name"]
            if r["state"] in ("install", "update"):
                if target.exists():
                    for p in sorted(target.rglob("*"), reverse=True):
                        p.unlink() if p.is_file() else p.rmdir()
                for rel, data in r["entries"]:
                    out = target / rel
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(data)
            lock["skills"][s["name"]] = {"hub_path": s["path"], "pack": s["pack"], "origin": s["origin"],
                                         "upstream": s.get("upstream"), "commit": s.get("commit"),
                                         "licence": s.get("licence"), "description": s["description"],
                                         "hash": r["hash"]}
            done[r["state"]].append(f"{dest}/{s['name']}")
        lock["hub_commit"] = commit
        lock["skills"] = dict(sorted(lock["skills"].items()))
        (project / dest).mkdir(parents=True, exist_ok=True)
        (project / dest / LOCK).write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8", newline="\n")
    return done


def inputs_markdown(project_name: str, lock: dict, inputs: dict, today: str) -> str:
    repos: dict[str, dict] = {}
    for name, e in lock["skills"].items():
        key = e["upstream"] or HUB_NAME
        row = repos.setdefault(key, {"commit": e["commit"] or lock.get("hub_commit"), "licence": e["licence"] or "-",
                                     "skills": []})
        row["skills"].append(name)
    lines = [
        f"# Inputs from the Agent Hub: {project_name}",
        "",
        f"> Written by `hub.py install` from the hub ({HUB_NAME}) at commit `{lock.get('hub_commit')}` on {today}. "
        f"Do not edit: change `{INPUTS}` and install again.",
        "",
        "## Input repos",
        "",
        "Every skill this project uses came from one of these repos, at the commit shown, through the hub's intake "
        "gate (licence check, static scan, owner approval).",
        "",
        "| Repo | Commit | Licence | Skills taken |",
        "|---|---|---|---|",
    ]
    for repo in sorted(repos, key=str.lower):
        r = repos[repo]
        link = f"[{repo}](https://github.com/{repo})"
        lines.append(f"| {link} | `{r['commit']}` | {r['licence']} | {', '.join(f'`{s}`' for s in sorted(r['skills']))} |")
    lines += ["", "## Skills installed", "", "| Skill | From | What it does |", "|---|---|---|"]
    for name, e in lock["skills"].items():
        desc = e["description"] if len(e["description"]) <= 160 else e["description"][:159] + "…"
        lines.append(f"| `{name}` | {e['upstream'] or 'the hub'} | {desc.replace('|', '/')} |")
    lines += [
        "",
        "## How to develop with these inputs",
        "",
        "1. **Ask Claude here.** It sees the skills in " + " and ".join(f"`{d}/`" for d in inputs.get("dest", DEFAULT_DEST))
        + "; start from the router skill if this project has one (for video: `video-studio`).",
        "2. **Found a better repo?** Star it on GitHub. In the hub, ask Claude to run the `repo-radar` skill: it reads the "
        "new star, compares it with what the hub has, and proposes picks.",
        "3. **Approve in your own terminal.** The hub quarantines the picks and you adopt the whole batch with one code "
        "(`uv run tools/agent-hub/intake.py adopt-batch <batch>`). Nothing outside enters without that code.",
        f"4. **Take it into this project.** Add the skill or pack to `{INPUTS}`, then in the hub: "
        f"`uv run tools/agent-hub/hub.py install --into <this project>`.",
        "5. **Keep it current.** `hub.py install --into <this project> --check` lists what changed in the hub or here; "
        "`--update` takes the hub's newer versions. Never edit an installed skill in place: change it in the hub, or "
        "copy it into a skill of your own under a new name.",
        "",
    ]
    return "\n".join(lines)


def run(hub_root: Path, catalog_skills: list[dict], tracked: list[str], project: Path, packs: list[str],
        names: list[str], dests: list[str] | None, check: bool, allow_update: bool) -> tuple[int, str]:
    project = check_project(project, hub_root)
    inputs = {"schema": "sdt.hub-inputs/1", "project": project.name, "packs": packs, "skills": names,
              "dest": dests or DEFAULT_DEST}
    if not packs and not names:
        inputs = {**load_inputs(project)}
        inputs.setdefault("dest", DEFAULT_DEST)
        if dests:
            inputs["dest"] = dests
    for d in inputs["dest"]:
        if Path(d).is_absolute() or ".." in Path(d).parts:
            raise InstallError(f"dest {d!r} must be a folder inside the project")
    skills = resolve(catalog_skills, inputs.get("packs", []), inputs.get("skills", []))
    rows = [r for d in inputs["dest"] for r in plan(hub_root, project, skills, d, tracked)]
    if check:
        changed = [r for r in rows if r["state"] != "same"]
        text = "\n".join(f"{r['state']:9} {r['dest']}/{r['skill']['name']}" for r in rows)
        return (1 if changed else 0), text + f"\n{len(changed)} of {len(rows)} not in step with the hub"
    done = apply(project, rows, hub_commit(hub_root), allow_update)
    lock = read_lock(project / inputs["dest"][0])
    (project / REPORT).write_text(inputs_markdown(inputs.get("project", project.name), lock, inputs,
                                                  dt.date.today().isoformat()), encoding="utf-8", newline="\n")
    summary = (f"installed {len(done['install'])}, updated {len(done['update'])}, unchanged {len(done['same'])} "
               f"into {project} ({', '.join(inputs['dest'])}); wrote {REPORT} and {LOCK}")
    dirty = uncommitted(hub_root, sorted({s["path"].rsplit("/", 1)[0] for s in skills}))
    if dirty:
        summary += (f"\nwarning: {len(dirty)} installed skill folder(s) have changes not committed in the hub, so "
                    f"hub_commit does not describe them: {', '.join(dirty[:5])}. Commit in the hub, then --update.")
    return 0, summary


def uncommitted(hub_root: Path, folders: list[str]) -> list[str]:
    if not folders:
        return []
    r = subprocess.run(["git", "status", "--porcelain", "--", *folders], cwd=hub_root, capture_output=True, text=True)
    return sorted({line[3:].strip().rsplit("/", 1)[0] for line in r.stdout.splitlines() if line.strip()})
