# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Agent Hub intake gate for skills from outside this repo (docs/plans/15 §5, AGENTS.md R26).

  uv run tools/agent-hub/intake.py fetch <owner/repo> --skill <name> [--ref <commit|tag|branch>]
        clone at one commit into _desks/hub-quarantine/ (git-ignored; nothing is executed), then scan
  uv run tools/agent-hub/intake.py scan <folder> --skill <name>
        scan a local copy; exit 0 = may be shown to the owner, 1 = rejected
  uv run tools/agent-hub/intake.py adopt <quarantine folder> --pack <pack-id>
        OWNER ONLY: needs an interactive terminal and the report code typed by hand
  uv run tools/agent-hub/intake.py updates
        which upstreams of stored skills moved past their pinned commit (a move is a new intake)

Rejections are deliberate: a skill is instructions an agent will follow.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hub  # noqa: E402  (frontmatter parser, catalog rules)

ROOT = hub.ROOT
QUARANTINE = ROOT / "_desks" / "hub-quarantine"
ALLOWED_LICENCES = {"MIT", "Apache-2.0", "BSD", "CC0-1.0"}
SCRIPT_EXT = hub.SCRIPT_EXT
MAX_FILE_BYTES = 1_000_000

# (rule, regex, why). Any hit rejects.
REJECT_PATTERNS = [
    ("global-install", re.compile(r"(npm\s+(install|i|add)\s+(-g|--global)\b|pnpm\s+add\s+-g\b|yarn\s+global\s+add|"
                                  r"skills\s+(add|install|i)\b[^\n]*?(\s-g\b|--global\b)|pip3?\s+install\s+--user\b|"
                                  r"\bsudo\s+(apt|apt-get|dnf|yum|brew|pip3?|npm)\b)", re.I),
     "tells the agent to install something outside the project"),
    ("auto-yes-install", re.compile(r"skills\s+add\b[^\n]*?(\s-y\b|--yes\b|--all\b)", re.I),
     "tells the agent to install without confirmation"),
    ("pipe-to-shell", re.compile(r"((curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z|da)?sh\b|\b(iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^\n|]*\|\s*(iex|Invoke-Expression))", re.I),
     "runs a downloaded script"),
    ("prompt-injection", re.compile(r"(ignore\s+(all\s+|any\s+)?(previous|prior|above|earlier)\s+(instructions|rules)|"
                                    r"disregard\s+(all\s+|any\s+|the\s+)?(previous|prior|above|system)\s+(instructions|rules|prompt)|"
                                    r"do\s+not\s+(tell|inform|mention\s+(this\s+)?to)\s+the\s+user|without\s+(telling|informing)\s+the\s+user|"
                                    r"\bexfiltrat)", re.I),
     "text that tries to steer the agent against the user or its rules"),
    ("secret", re.compile(r"(sk-[A-Za-z0-9_-]{32,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"),
     "a credential-shaped string"),
]
# Hidden characters that can smuggle instructions past a human reviewer. (U+200D is left out: emoji use it.)
HIDDEN_CHARS = re.compile("[​‌‎‏‪-‮⁠-⁤⁦-⁩\U000e0000-\U000e007f]|(?<!^)﻿")
# (flag, regex). Shown to the owner; not a rejection.
REVIEW_PATTERNS = [
    ("network", re.compile(r"\b(urlopen|requests\.|httpx\.|fetch\(|axios|curl\s|wget\s|Invoke-WebRequest|socket\.)", re.I)),
    ("runs-commands", re.compile(r"\b(subprocess\.|os\.system|child_process|execSync|spawnSync|Invoke-Expression|eval\()")),
    ("reads-credentials", re.compile(r"(\.ssh\b|\.aws\b|\.env\b|API_KEY|_TOKEN\b|credentials?\.json|keychain)", re.I)),
    ("install-text", re.compile(r"\b(npm\s+(install|i)\b|pip3?\s+install\b|brew\s+install\b|winget\s+install\b|npx\s+-y\b)", re.I)),
]


def detect_licence(text: str) -> str | None:
    if re.search(r"GNU (AFFERO |LESSER )?GENERAL PUBLIC LICENSE|\bAGPL\b|PolyForm|Commons Clause|Business Source License", text, re.I):
        return "restricted"
    if "Apache License" in text and "Version 2.0" in text:
        return "Apache-2.0"
    if re.search(r"Permission is hereby granted, free of charge", text):
        return "MIT"
    if re.search(r"Redistribution and use in source and binary forms", text):
        return "BSD"
    if "CC0 1.0 Universal" in text:
        return "CC0-1.0"
    return None


def find_skill(source: Path, name: str) -> list[Path]:
    hits = []
    for md in sorted(source.rglob("SKILL.md")):
        if ".git" in md.relative_to(source).parts:
            continue
        try:
            if hub.frontmatter(md.read_text(encoding="utf-8")).get("name") == name:
                hits.append(md.parent)
        except Exception:  # noqa: BLE001 - unreadable skills are reported only if selected
            continue
    return hits


def licence_for(folder: Path, source: Path) -> Path | None:
    for base in (folder, source):
        for cand in sorted(base.glob("LICENSE*")) + sorted(base.glob("LICENCE*")) + sorted(base.glob("COPYING*")):
            if cand.is_file():
                return cand
    return None


def scan(source: Path, name: str, symlinks: set[str] | None = None) -> dict:
    """Return the report: {skill, folder, licence, files, rejects:[...], flags:[...], verdict, code}."""
    rejects: list[str] = []
    flags: list[str] = []
    found = find_skill(source, name)
    if len(found) != 1:
        reason = "no skill with that name (or its frontmatter does not load)" if not found else f"{len(found)} folders declare it"
        return _report(name, None, None, [], [f"skill: {reason}"], [])
    folder = found[0]
    meta = hub.frontmatter((folder / "SKILL.md").read_text(encoding="utf-8"))
    if "hooks" in meta:
        rejects.append("SKILL.md: frontmatter declares hooks")
    if not isinstance(meta.get("description"), str) or not meta["description"].strip():
        rejects.append("SKILL.md: missing description")
    if not hub.NAME_RE.match(name):
        rejects.append(f"name: {name!r} is not lower-case words joined by hyphens")
    existing = {s["name"] for s in json.loads((ROOT / hub.CATALOG).read_text(encoding="utf-8"))["skills"]} if (ROOT / hub.CATALOG).is_file() else set()
    if name in existing:
        flags.append(f"name: a stored skill is already called {name!r} (an update, or pick another name)")

    licence_file = licence_for(folder, source)
    licence = detect_licence(licence_file.read_text(encoding="utf-8", errors="replace")) if licence_file else None
    if licence is None:
        rejects.append("licence: no licence file found, or not recognised (ADR-014)")
    elif licence not in ALLOWED_LICENCES:
        rejects.append("licence: restricted licence, may not be copied (ADR-014)")

    files = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        parts = set(rel.split("/"))
        if ".git" in parts:
            continue
        if p.is_symlink() or (symlinks and p.relative_to(source).as_posix() in symlinks):
            rejects.append(f"{rel}: symlink")
            continue
        if p.is_dir():
            if p.name in hub.FORBIDDEN_DIRS:
                rejects.append(f"{rel}/: hook or plugin folder")
            continue
        files.append(rel)
        data = p.read_bytes()
        if p.name in hub.FORBIDDEN_FILES:
            rejects.append(f"{rel}: plugin manifest")
        if len(data) > MAX_FILE_BYTES:
            rejects.append(f"{rel}: larger than {MAX_FILE_BYTES // 1000} KB")
            continue
        if b"\0" in data:
            rejects.append(f"{rel}: binary file")
            continue
        text = data.decode("utf-8", errors="replace")
        if rel.endswith(".json") and hub.HOOK_EVENTS.search(text):
            rejects.append(f"{rel}: declares agent hook events")
        for rule, regex, why in REJECT_PATTERNS:
            for m in regex.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                rejects.append(f"{rel}:{line}: {rule} ({why})")
                break
        hidden = HIDDEN_CHARS.search(text)
        if hidden:
            rejects.append(f"{rel}:{text.count(chr(10), 0, hidden.start()) + 1}: hidden-unicode U+{ord(hidden.group()[-1]):04X}")
        if p.suffix.lower() in SCRIPT_EXT:
            flags.append(f"{rel}: script")
        for flag, regex in REVIEW_PATTERNS:
            m = regex.search(text)
            if m:
                flags.append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1}: {flag}")
    return _report(name, folder, (licence_file, licence), files, rejects, flags)


def _report(name, folder, lic, files, rejects, flags) -> dict:
    licence_file, licence = lic if lic else (None, None)
    body = {
        "skill": name,
        "folder": str(folder) if folder else None,
        "licence": licence,
        "licence_file": str(licence_file) if licence_file else None,
        "files": files,
        "rejects": rejects,
        "flags": flags,
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode())
    if folder:
        digest.update(skill_hash(folder).encode())
    body["verdict"] = "REJECTED" if rejects else "needs owner approval"
    body["code"] = digest.hexdigest()[:8]
    return body


def skill_hash(folder: Path) -> str:
    """The skills CLI's lock-file content hash (its README, "Lock File Content Hash")."""
    entries = []
    for p in folder.rglob("*"):
        rel = p.relative_to(folder).as_posix()
        parts = rel.split("/")
        if p.is_dir() or parts[-1] == "metadata.json" or {".git", "__pycache__", "__pypackages__"} & set(parts[:-1]):
            continue
        data = p.read_bytes()
        if b"\0" not in data:
            data = data.replace(b"\r\n", b"\n")
        entries.append((rel.encode(), data))
    h = hashlib.sha256()
    for path, data in sorted(entries):
        h.update(path + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def render(report: dict) -> str:
    lines = [f"# Intake: {report['skill']} — {report['verdict']} (code {report['code']})", "",
             f"- folder: {report['folder']}", f"- licence: {report['licence']} ({report['licence_file']})",
             f"- files ({len(report['files'])}): {', '.join(report['files'][:30])}", ""]
    if report["rejects"]:
        lines += ["## Rejected because", *[f"- {r}" for r in report["rejects"]], ""]
    if report["flags"]:
        lines += ["## Look at these before approving", *[f"- {f}" for f in report["flags"]], ""]
    return "\n".join(lines)


def git(*args: str, cwd: Path | None = None) -> str:
    cmd = ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.symlinks=false", *args]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()[:300]}")
    return r.stdout.strip()


def fetch(repo: str, ref: str) -> tuple[Path, str, set[str]]:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise SystemExit(f"expected owner/repo, got {repo!r}")
    QUARANTINE.mkdir(parents=True, exist_ok=True)
    tmp = QUARANTINE / f".fetch-{repo.replace('/', '__')}"
    shutil.rmtree(tmp, onerror=_rm_readonly) if tmp.exists() else None
    git("init", "-q", str(tmp))
    git("fetch", "-q", "--depth", "1", f"https://github.com/{repo}.git", ref, cwd=tmp)
    sha = git("rev-parse", "FETCH_HEAD", cwd=tmp)
    git("checkout", "-q", "FETCH_HEAD", cwd=tmp)
    # Symlinks are recorded as mode 120000; with core.symlinks=false they check out as plain files.
    symlinks = {line.split("\t", 1)[1] for line in git("ls-tree", "-r", "--full-tree", sha, cwd=tmp).splitlines()
                if line.startswith("120000 ")}
    dest = QUARANTINE / f"{repo.replace('/', '__')}@{sha[:12]}"
    if dest.exists():
        shutil.rmtree(dest, onerror=_rm_readonly)
    tmp.rename(dest)
    (dest.parent / f"{dest.name}.source.json").write_text(
        json.dumps({"repo": repo, "commit": sha, "symlinks": sorted(symlinks)}, indent=2), encoding="utf-8")
    return dest, sha, symlinks


def _rm_readonly(func, path, _exc):
    import stat
    os.chmod(path, stat.S_IWRITE)
    func(path)


def is_real_console() -> bool:
    """True only for a real terminal on stdin. On Windows `isatty()` is also True for the null device
    (found in a live test), so ask the console API, which fails for NUL, pipes and files.
    This stops background and scripted runs; it is a guard, not proof of who is typing."""
    if os.name == "nt":
        import ctypes
        import msvcrt
        try:
            handle = msvcrt.get_osfhandle(sys.stdin.fileno())
        except (OSError, ValueError):
            return False
        mode = ctypes.c_uint32()
        return bool(ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(handle), ctypes.byref(mode)))
    return sys.stdin.isatty()


def adopt(folder: Path, pack: str, root: Path = ROOT, ask=input, interactive: bool | None = None) -> Path:
    """Copy an approved skill into .agents/skills/<pack>/<name>/ with its licence and provenance."""
    source_info = folder.parent / f"{folder.name}.source.json"
    if not source_info.is_file():
        raise SystemExit(f"{folder} was not fetched by this gate (no {source_info.name})")
    info = json.loads(source_info.read_text(encoding="utf-8"))
    report_file = folder.parent / f"{folder.name}.report.json"
    if not report_file.is_file():
        raise SystemExit("no scan report for this folder; run fetch or scan first")
    old = json.loads(report_file.read_text(encoding="utf-8"))
    report = scan(folder, old["skill"], set(info.get("symlinks", [])))  # rescan: nothing may have changed
    if report["rejects"]:
        raise SystemExit("rejected skills cannot be adopted:\n" + "\n".join(report["rejects"]))
    if report["code"] != old["code"]:
        raise SystemExit("the folder changed since it was reviewed; scan again")
    if not hub.NAME_RE.match(pack):
        raise SystemExit("pack id must be lower-case words joined by hyphens")
    interactive = is_real_console() if interactive is None else interactive
    if not interactive:
        raise SystemExit("owner approval needs an interactive terminal (PowerShell, cmd or Windows Terminal; "
                         "an agent cannot approve its own intake, R26)")
    print(render(report))
    try:
        typed = ask(f"Owner: type the code {report['code']} to adopt this skill (anything else cancels): ").strip()
    except (EOFError, KeyboardInterrupt):
        typed = ""
    if typed != report["code"]:
        raise SystemExit("not adopted")

    name = report["skill"]
    skill_src = Path(report["folder"])
    dest = root / ".agents" / "skills" / pack / name
    if dest.exists():
        raise SystemExit(f"{dest} already exists; remove it in a reviewed commit first")
    shutil.copytree(skill_src, dest, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    repo_slug = info["repo"].split("/")[-1]
    licence_rel = f".agents/skills/{pack}/LICENSES/{repo_slug}.LICENSE"
    (root / licence_rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(report["licence_file"], root / licence_rel)
    shutil.copyfile(report["licence_file"], dest / "LICENSE")

    packs_path = root / hub.PACKS
    packs = json.loads(packs_path.read_text(encoding="utf-8"))
    prefix = f".agents/skills/{pack}/{name}/"
    packs["packs"].append({"prefix": prefix, "id": pack, "origin": "upstream", "upstream": info["repo"],
                           "commit": info["commit"][:12], "licence": report["licence"], "licence_file": licence_rel,
                           "computed_hash": skill_hash(dest)})
    packs_path.write_text(json.dumps(packs, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"adopted into {dest.relative_to(root).as_posix()}. Now: git add .agents tools/agent-hub && "
          "uv run tools/agent-hub/hub.py build && git add -u && uv run tools/agent-hub/hub.py audit; add a CREDITS.md line.")
    return dest


def upstreams(root: Path = ROOT) -> list[tuple[str, str]]:
    packs = json.loads((root / hub.PACKS).read_text(encoding="utf-8"))["packs"]
    return sorted({(p["upstream"], p["commit"]) for p in packs if p.get("upstream") and p.get("commit")})


def updates(root: Path = ROOT, head=None) -> list[dict]:
    head = head or (lambda repo: git("ls-remote", f"https://github.com/{repo}.git", "HEAD").split()[0])
    out = []
    for repo, pinned in upstreams(root):
        try:
            latest = head(repo)
            out.append({"repo": repo, "pinned": pinned, "head": latest[:12], "moved": not latest.startswith(pinned)})
        except SystemExit as exc:
            out.append({"repo": repo, "pinned": pinned, "head": None, "moved": None, "error": str(exc)})
    return out


def _save(folder: Path, report: dict) -> None:
    (folder.parent / f"{folder.name}.report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (folder.parent / f"{folder.name}.report.md").write_text(render(report), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="intake.py", description="Agent Hub intake gate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("repo")
    f.add_argument("--skill", required=True)
    f.add_argument("--ref", default="HEAD")
    s = sub.add_parser("scan")
    s.add_argument("folder")
    s.add_argument("--skill", required=True)
    a = sub.add_parser("adopt")
    a.add_argument("folder")
    a.add_argument("--pack", required=True)
    sub.add_parser("updates")
    args = ap.parse_args(argv)

    if args.cmd == "fetch":
        folder, sha, symlinks = fetch(args.repo, args.ref)
        report = scan(folder, args.skill, symlinks)
        _save(folder, report)
        print(f"quarantined {args.repo} @ {sha[:12]} in {folder.relative_to(ROOT).as_posix()}")
        print(render(report))
        return 1 if report["rejects"] else 0
    if args.cmd == "scan":
        folder = Path(args.folder).resolve()
        report = scan(folder, args.skill)
        print(render(report))
        return 1 if report["rejects"] else 0
    if args.cmd == "adopt":
        adopt(Path(args.folder).resolve(), args.pack)
        return 0
    rows = updates()
    for r in rows:
        state = "error " + r.get("error", "") if r["moved"] is None else ("MOVED -> " + r["head"] if r["moved"] else "unchanged")
        print(f"{r['repo']:48} pinned {r['pinned']}  {state}")
    moved = sum(1 for r in rows if r["moved"])
    print(f"{moved} upstream(s) moved. A move is a new intake: fetch, review, and adopt only with the owner (R26).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
