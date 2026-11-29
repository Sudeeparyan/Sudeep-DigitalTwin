#!/usr/bin/env python3
"""SDT: input gate for /brag-slim in Sudeep-DigitalTwin (doc 14 §5, AGENTS.md R25). Stdlib only.

A brag video may only be made for a PUBLIC, NON-FORK GitHub repo owned by the owner, from a
fresh clone outside the project folder, with output under media/ (git-ignored).

  python tools/skills/brag_gate.py check <repo|owner/repo>
      exit 0 + JSON {ok, repo, clone_dir, out_dir} when allowed; exit 1 + "refused: <reason>"
  python tools/skills/brag_gate.py clone <repo|owner/repo>
      check, then a fresh shallow clone into _desks/studio/<name>/ and an empty
      media/trailers/<name>/<YYYY-MM-DD-HHmmss>/; prints the same JSON

Owner login: $SDT_OWNER_LOGIN, else "Sudeeparyan". Needs the GitHub CLI (`gh`), logged in.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDIO = REPO_ROOT / "_desks" / "studio"
TRAILERS = REPO_ROOT / "media" / "trailers"
DEFAULT_OWNER = "Sudeeparyan"
_NAME = re.compile(r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?$")


class Refused(Exception):
    pass


def owner_login() -> str:
    return (os.environ.get("SDT_OWNER_LOGIN") or DEFAULT_OWNER).strip()


def full_name(repo: str) -> str:
    repo = repo.strip().removesuffix(".git")
    repo = re.sub(r"^https?://github\.com/", "", repo).strip("/")
    if not _NAME.match(repo) or repo.startswith(("-", ".")):
        raise Refused(f"'{repo}' is not a GitHub repo name")
    return repo if "/" in repo else f"{owner_login()}/{repo}"


def gh_view(repo: str) -> dict:
    if shutil.which("gh") is None:
        raise Refused("the GitHub CLI (gh) is not installed, so the repo cannot be checked")
    r = subprocess.run(["gh", "repo", "view", repo, "--json", "name,isFork,isPrivate,visibility,owner"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise Refused(f"cannot read {repo} on GitHub ({(r.stderr or '').strip()[:160]})")
    return json.loads(r.stdout)


def decide(repo: str, info: dict) -> None:
    """Raise Refused with a one-line reason unless the repo may get a video."""
    if info.get("isPrivate") or str(info.get("visibility", "")).upper() not in ("PUBLIC", ""):
        raise Refused(f"{repo} is private: brag videos are only for public repos")
    if info.get("isFork"):
        raise Refused(f"{repo} is a fork (someone else's work): a brag video would claim it as yours")
    login = ((info.get("owner") or {}).get("login") or "")
    if login.lower() != owner_login().lower():
        raise Refused(f"{repo} belongs to {login or 'someone else'}, not {owner_login()}")


def paths(repo: str, now: _dt.datetime | None = None) -> tuple[Path, Path]:
    name = repo.split("/")[-1]
    stamp = (now or _dt.datetime.now()).strftime("%Y-%m-%d-%H%M%S")
    return STUDIO / name, TRAILERS / name / stamp


def check(repo: str) -> dict:
    repo = full_name(repo)
    decide(repo, gh_view(repo))
    clone_dir, out_dir = paths(repo)
    return {"ok": True, "repo": repo, "clone_dir": str(clone_dir), "out_dir": str(out_dir)}


def _rm_readonly(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)  # .git pack files are read-only on Windows
    func(path)


def clone(repo: str) -> dict:
    result = check(repo)
    clone_dir, out_dir = Path(result["clone_dir"]), Path(result["out_dir"])
    if clone_dir.resolve().parent != STUDIO.resolve():
        raise Refused(f"unexpected clone path {clone_dir}")
    if clone_dir.exists():
        shutil.rmtree(clone_dir, onerror=_rm_readonly)  # always a fresh clone
    STUDIO.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["gh", "repo", "clone", result["repo"], str(clone_dir), "--", "--depth", "1"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise Refused(f"clone failed ({(r.stderr or '').strip()[:160]})")
    out_dir.mkdir(parents=True, exist_ok=True)
    return result


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] not in ("check", "clone"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        result = check(argv[1]) if argv[0] == "check" else clone(argv[1])
    except Refused as exc:
        print(f"refused: {exc}")
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
