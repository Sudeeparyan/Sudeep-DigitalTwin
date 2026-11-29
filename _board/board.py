#!/usr/bin/env python3
"""board.py: the one way every AI and the owner change the shared work board (Python 3.12, stdlib only).

Copied from ai_world\\_board\\board.py on 2026-11-28 (sha256 2f9f880a…) for Sudeep-DigitalTwin (SDT-OPS-001). The only
change is the optional _board\\config.json (see CONFIG below), which replaces the project settings; without it the
ai_world defaults apply, so the original test_board.py still passes unchanged. Second change (2026-11-29, SDT-OPS-010):
load_state reads through read_text_retry, so a read during another AI's write no longer crashes on Windows.

Run it from any folder, always with this full path:
    C:\\Users\\sudee\\AppData\\Local\\Programs\\Python\\Python312\\python.exe C:\\Users\\sudee\\Desktop\\Sudeep_digital_twin\\Sudeep-DigitalTwin\\_board\\board.py <command> ...

The truth is _board\\state.json. BOARD.md is a view, written again after every change; only its Inbox keeps what
people type there. A hand edit anywhere else in BOARD.md is undone, and a copy of it is kept in _board\\rejected\\.

Workers (gemini, in Antigravity, and sonnet, a Claude Code agent):
    next  --as NAME                 your task now (claimed for you, with its folder, branch and commands), or none
    note  ID TEXT --as NAME         the task's "resume here" note; also says you are alive
    done  ID --as NAME [--pr URL]   finished: checks the branch is pushed with a RESULT.md, then waits for review
    block ID TEXT --as NAME         you cannot finish it: TEXT says why
    pause --as NAME --until HH:MM [--quota image] [TEXT]   your limit stopped you (UTC time it resets)
Claude and the owner (add --by owner when the owner runs it):
    add --app APP --area AREA --title TEXT [--brief PATH] [--for WHO] [--state S] [--needs IDS] [--tags T]
        [--touches PATHS] [--ms MILESTONE] [--top | --after ID]     the ID is made for you: KB-IMG-014
    set ID FIELD=VALUE ...          fields: app, title, brief, for, state, needs, branch, note, tags, touches, ms,
                                    base (origin/<branch> a new branch starts from; default origin/main)
    milestone MID [--app APP --title TEXT] [--state open|done|dropped]
    give ID WHO | top ID | drop ID | stopped NAME     (the same four also work as lines in the Inbox)
    review ID merged|fix [TEXT]     merged: done; fix: sent back as a new ready task ID-FIXn for the same AI
    ask --app APP TEXT [--unblocks IDS]   |   answer QID [TEXT]       the "Waiting on you" list
    agent NAME FIELD=VALUE ...      fields: kind, tool, desk, ports, state (add a new AI the same way);
                                    desk_next=PATH: the desk moves there when the AI next takes a new task
    retire NAME                     take an AI off the board (give its open tasks away first)
    rename OLD NEW                  an AI's new name: its tasks go with it; OLD still works and says the new name
    (add without --for: the area picks the AI, see AREA_FOR: complex work to claude; RES, IMG and GEN to Gemini;
     QA, UI and GAME to sonnet)
    say TEXT                        a line under Notices for everyone
    check | audit | show [--as NAME] | refresh | init
Times are UTC. Exit codes: 0 fine, 2 refused (the message says why), 3 the task is no longer yours.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(os.environ.get("BOARD_ROOT") or Path(__file__).resolve().parent.parent)
HERE = ROOT / "_board"
STATE = HERE / "state.json"
BOARD = ROOT / "BOARD.md"
GOALS = HERE / "goals.md"
LOCKFILE = HERE / ".lock"
HISTORY = HERE / "history.jsonl"
DONE_ARCHIVE = HERE / "done.md"
REJECTED = HERE / "rejected"
BACKUPS = HERE / "backups"
PYTHON = r"C:\Users\sudee\AppData\Local\Programs\Python\Python312\python.exe"
SELF = r"C:\Users\sudee\Desktop\ai_world\_board\board.py"

STATES = ("todo", "ready", "doing", "paused", "review", "blocked", "done", "dropped")
OPEN = ("todo", "ready", "doing", "paused", "review", "blocked")
KINDS = ("lead", "sonnet", "gemini")
POOLS = {"any-gemini": {"gemini"}, "any-worker": {"gemini", "sonnet"}}
SPECIAL_FOR = {"claude", "owner"} | set(POOLS)
QUIET = timedelta(minutes=30)        # after a known stop (pause, or the owner's "stopped"), another AI may take over
SILENT = timedelta(minutes=60)       # with no known stop: no board call, commit or file change for this long
KEEP_DONE = timedelta(hours=24)
IDLE_ASKS_ALERT = 6                  # 6 empty answers 5 minutes apart: Claude is alerted (the AI never stops)
LOW_READY_HOURS = 3                  # check warns when a running worker has less ready work than this (1 task ~ 1 h)
TIME_FMT = "%Y-%m-%d %H:%M"
NONE = "—"
INBOX_START, INBOX_END = "<!-- inbox -->", "<!-- /inbox -->"

DEFAULT_APPS = {
    "App 1": {"folder": "AI_KnowledgeBuilder", "name": "AI Knowledge Builder", "prefix": "KB"},
    "App 2": {"folder": "AI_World", "name": "AI World", "prefix": "AW", "private_results": "plan/handoff/results"},
    "App 3": {"folder": "AI_Video_Generator", "name": "AI Video Generator", "prefix": "VG"},
    "all": {"folder": None, "name": "all apps, the board and the tools", "prefix": "OPS"},
}
# The areas a task ID names: <PREFIX>-<AREA>-<NNN>, such as KB-IMG-014. A fix of a task adds -FIXn.
AREAS = {
    "CUR": "curriculum and topic content", "RES": "research and sources", "IMG": "pictures",
    "FIG": "figures and diagrams", "UI": "screens and dashboard", "MACH": "machines and animations",
    "GAME": "games and play", "WORLD": "the 3D world", "VID": "video", "AUD": "audio and voice",
    "QA": "checks, reviews and audits", "DOC": "plans and documents", "OPS": "tools, board and set-up",
    "GEN": "generated media and data: audio, video clips, tables (pictures are IMG)",
}
# Who does what by default (the owner's design, 2026-11-22, second version: no Kimi): claude (Claude Code, Opus 5.5)
# takes the complex and long work (3D, animations, machines, video code, figures, curriculum), every plan, brief,
# review and merge; gemini (Antigravity) does Google search, deep research and new findings, and generates pictures,
# audio, video clips and tables; sonnet (a Claude Code subagent on Sonnet 5.5, run by claude) takes the small,
# repetitive daily tasks (checks, audits, small fixes, games made by a recipe). `add --for` overrides it.
AREA_FOR = {
    "MACH": "claude", "WORLD": "claude", "VID": "claude", "AUD": "claude", "FIG": "claude", "CUR": "claude",
    "DOC": "claude", "OPS": "claude", "IMG": "any-gemini", "RES": "any-gemini", "GEN": "any-gemini",
    "QA": "sonnet", "UI": "sonnet", "GAME": "sonnet",
}
NEW_ID = re.compile(r"^(KB|AW|VG|OPS)-([A-Z]+)-(\d{3})(-FIX\d+)?$")
ANY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")
DEFAULT_AGENTS = {  # the team a new board starts with (`init`); `agent` adds more, `retire` takes one off
    "claude": {"kind": "lead", "tool": "Claude Code (Opus 5.5)", "desk": "main folders", "ports": "8040-8061"},
    "gemini": {"kind": "gemini", "tool": "Antigravity (Gemini 4 Neon Max)", "desk": "_desks/gemini", "ports": "8032"},
    "sonnet": {"kind": "sonnet", "tool": "Claude Code subagent (Sonnet 5.5)", "desk": "_desks/sonnet", "ports": "8037"},
}

TITLE = "who is doing what, across the three apps"
# Per-project settings (added 2026-11-28 for Sudeep-DigitalTwin): an optional _board/config.json replaces the defaults
# above, so the same board.py serves any project. Keys (all optional): self, title, apps, areas, area_for, id_prefixes, agents.
CONFIG = HERE / "config.json"
if CONFIG.exists():
    _cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    SELF = _cfg.get("self", SELF)
    TITLE = _cfg.get("title", TITLE)
    DEFAULT_APPS = _cfg.get("apps", DEFAULT_APPS)
    AREAS = _cfg.get("areas", AREAS)
    AREA_FOR = _cfg.get("area_for", AREA_FOR)
    DEFAULT_AGENTS = _cfg.get("agents", DEFAULT_AGENTS)
    if _cfg.get("id_prefixes"):
        NEW_ID = re.compile(r"^(" + "|".join(map(re.escape, _cfg["id_prefixes"])) + r")-([A-Z]+)-(\d{3})(-FIX\d+)?$")


class Refused(Exception):
    code = 2


class NotYours(Refused):
    code = 3


# ----------------------------------------------------------------------------------------------- time and text
def now() -> datetime:
    fixed = os.environ.get("BOARD_NOW")
    if fixed:
        return datetime.strptime(fixed, TIME_FMT).replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc).replace(second=0, microsecond=0)


def stamp(t: datetime | None = None) -> str:
    return (t or now()).strftime(TIME_FMT)


def parse_time(text: str | None) -> datetime | None:
    try:
        return datetime.strptime((text or "").strip(), TIME_FMT).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def cell(text) -> str:
    """A value as one table cell: one line, no pipe."""
    text = " ".join(str(text if text is not None else "").split()).replace("|", "/")
    return text or NONE


def hhmm(text: str | None) -> str:
    t = parse_time(text)
    if t is None:
        return NONE
    return t.strftime("%H:%M") if t.date() == now().date() else t.strftime("%d %b %H:%M")


# ----------------------------------------------------------------------------------------------- state
def fresh_state() -> dict:
    agents = {}
    for name, a in DEFAULT_AGENTS.items():
        agents[name] = dict(a, state="off", task=None, since=None, seen=None, seen_how=None, stop_at=None,
                            pause_until=None, idle_asks=0, lost=[])
    return {"version": 1, "apps": DEFAULT_APPS, "agents": agents, "tasks": [], "done": [], "waiting": [],
            "milestones": [], "counters": {}, "notices": [], "holds": {}, "next_q": 1, "render_hash": None}


def load_state() -> dict:
    if not STATE.exists():
        raise Refused(f"there is no {STATE}; Claude creates it with 'board.py init'")
    try:
        return json.loads(read_text_retry(STATE))
    except json.JSONDecodeError as e:
        newest = sorted(BACKUPS.glob("state-*.json"))
        raise Refused(f"{STATE} cannot be read ({e}); the newest good copy is "
                      f"{newest[-1] if newest else 'missing'}: ask Claude")


def save_state(st: dict) -> None:
    BACKUPS.mkdir(parents=True, exist_ok=True)
    hourly = BACKUPS / f"state-{now():%Y%m%d-%H}.json"
    if STATE.exists() and not hourly.exists():
        shutil.copyfile(STATE, hourly)
        for old in sorted(BACKUPS.glob("state-*.json"))[:-48]:  # two days of hourly copies
            old.unlink()
    replace_text(STATE, json.dumps(st, indent=1, ensure_ascii=False) + "\n")


def read_text_retry(path: Path, tries: int = 200, wait: float = 0.05) -> str:
    """Read a file that another AI may be swapping in at this moment (replace_text). On Windows a reader that opens it
    during the swap gets PermissionError for a few milliseconds; this happened in CI (SDT-OPS-010). Try again for up to
    ten seconds, then refuse with a message instead of a traceback."""
    for attempt in range(tries):
        try:
            return path.read_text(encoding="utf-8-sig")
        except PermissionError:
            if attempt == tries - 1:
                raise Refused(f"{path.name} stayed locked by another program; nothing was changed, try again")
            time.sleep(wait)
    raise AssertionError("unreachable")


def replace_text(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    for _ in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # WinError 5 or 32: an editor, indexer or antivirus holds it for a moment
            time.sleep(0.25)
    tmp.unlink(missing_ok=True)
    raise Refused(f"{path.name} stayed locked by another program; nothing was changed")


def log(who: str, what: str, **detail) -> None:
    HERE.mkdir(parents=True, exist_ok=True)
    with HISTORY.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": stamp(), "who": who, "what": what, **detail}, ensure_ascii=False) + "\n")


def notice(st: dict, text: str) -> None:
    st["notices"].insert(0, {"t": stamp(), "text": text})
    del st["notices"][15:]


@contextlib.contextmanager
def locked():
    """An OS lock on _board\\.lock: Windows frees it when the holder dies, so a killed AI never blocks the others."""
    HERE.mkdir(parents=True, exist_ok=True)
    f = open(LOCKFILE, "a+b")
    try:
        deadline = time.monotonic() + 60
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise Refused("the board stayed busy for a minute; try again")
                time.sleep(0.05)
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    finally:
        f.close()


# ----------------------------------------------------------------------------------------------- lookups
def agent(st: dict, name: str) -> dict:
    a = st["agents"].get(name)
    if a is None:
        raise Refused(f"no AI called '{name}' (known: {', '.join(st['agents'])})")
    return a


def task(st: dict, tid: str) -> dict:
    for t in st["tasks"]:
        if t["id"] == tid:
            return t
    if any(d["id"] == tid for d in st["done"]) or archived(tid):
        raise Refused(f"{tid} is finished already")
    raise Refused(f"no task {tid} on the board")


def archived(tid: str) -> bool:
    return DONE_ARCHIVE.exists() and f"| {tid} |" in DONE_ARCHIVE.read_text(encoding="utf-8")


def finished(st: dict, tid: str) -> bool:
    if any(d["id"] == tid for d in st["done"]) or archived(tid):
        return True
    return any(t["id"] == tid and t["state"] in ("done", "dropped") for t in st["tasks"])


def app_folder(st: dict, t: dict) -> str | None:
    return st["apps"].get(t["app"], {}).get("folder")


def desk_of(st: dict, a_name: str, t: dict) -> Path | None:
    a, folder = st["agents"][a_name], app_folder(st, t)
    if a["kind"] == "lead":
        return ROOT / folder if folder else ROOT
    return ROOT / a["desk"] / folder if folder else ROOT / a["desk"]


def brief_path(st: dict, t: dict) -> Path | None:
    if not t.get("brief"):
        return None
    p = Path(t["brief"].replace("\\", "/"))
    if p.is_absolute():
        return p
    folder = app_folder(st, t)
    return (ROOT / folder / p) if folder else (ROOT / p)


def branch_for(name: str, tid: str) -> str:
    return f"task/{tid}" if name == "claude" else f"lane/{name}/{tid}"


def held(st: dict, a: dict, t: dict) -> str | None:
    """A quota hold that stops this kind of AI from this task (for example every Gemini's image quota)."""
    for tag in t.get("tags", []):
        until = parse_time(st["holds"].get(f"{a['kind']}:{tag}"))
        if until and now() < until:
            return f"the {a['kind']} {tag} quota is used up until {until:%H:%M} UTC"
    return None


def eligible(st: dict, t: dict, name: str) -> bool:
    a = st["agents"][name]
    who = t["for"]
    if t["state"] != "ready" or not (who == name or (who in POOLS and a["kind"] in POOLS[who])):
        return False
    return all(finished(st, n) for n in t.get("needs", [])) and not held(st, a, t)


def next_for(st: dict, name: str) -> dict | None:
    """The first ready task from the top that this AI may take (the list is in the owner's order of urgency)."""
    return next((t for t in st["tasks"] if eligible(st, t, name)), None)


# ----------------------------------------------------------------------------------------------- signs of life
def git(desk: Path, *args: str) -> str | None:
    if os.environ.get("BOARD_NO_GIT"):
        return None
    try:
        r = subprocess.run(["git", "-C", str(desk), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def last_sign(st: dict, name: str, t: dict) -> tuple[datetime | None, str]:
    """The newest sign of life: a board call, a commit on the task's branch, or a change to a file git lists as
    changed in the AI's desk (git skips ignored folders such as node_modules; the whole desk is never scanned)."""
    a = st["agents"][name]
    best: tuple[datetime | None, str] = (parse_time(a.get("seen")), "board")
    desk = desk_of(st, name, t)
    if desk is None or not desk.is_dir():
        return best
    signs = []
    old_log = desk.parent / "LOG.md"  # the old desks' log (ai_world_lanes), read while the board is a mirror
    if old_log.is_file():
        signs.append((datetime.fromtimestamp(old_log.stat().st_mtime, timezone.utc), "desk log"))
    out = git(desk, "log", "-1", "--format=%ct", t.get("branch") or "HEAD", "--")
    if out and out.strip().isdigit():
        signs.append((datetime.fromtimestamp(int(out.strip()), timezone.utc), "commit"))
    out = git(desk, "status", "--porcelain")
    for ln in (out or "").splitlines()[:200]:
        p = desk / ln[3:].strip().strip('"').split(" -> ")[-1]
        with contextlib.suppress(OSError):
            signs.append((datetime.fromtimestamp(p.stat().st_mtime, timezone.utc), "files"))
    for s in signs:
        if best[0] is None or s[0] > best[0]:
            best = s
    return best


def stopped(st: dict, name: str, t: dict) -> bool:
    a = st["agents"][name]
    seen, _ = last_sign(st, name, t)
    if seen is None:
        return True
    quiet = now() - seen
    return (a.get("stop_at") is not None and quiet >= QUIET) or quiet >= SILENT


# ----------------------------------------------------------------------------------------------- claims
def claim(st: dict, t: dict, name: str, how: str) -> None:
    a = st["agents"][name]
    if t["for"] in POOLS:
        t["pool"] = t["for"]
    t["for"], t["state"] = name, "doing"
    t["claim"] = t.get("claim", 0) + 1
    t["holder"] = name
    a.update(task=t["id"], since=stamp(), state="working", stop_at=None, pause_until=None, idle_asks=0)
    log(name, "claim", id=t["id"], claim=t["claim"], how=how)


def release(st: dict, name: str, done_with: str | None = None) -> None:
    """The AI lets go of its task. The lead may hold several: it then shows the next one it still holds, not idle."""
    a = st["agents"][name]
    if a.get("kind") == "lead":
        other = next((t for t in st["tasks"] if t.get("holder") == name and t["id"] != done_with
                      and t["state"] in ("doing", "paused")), None)
        if other is not None:
            a.update(task=other["id"], since=None, state="working")
            return
    a.update(task=None, since=None, state="idle")


def commands_for(st: dict, t: dict, name: str, base: str) -> list[str]:
    desk = desk_of(st, name, t)
    b = t["branch"]
    lines = [f"  folder: {desk}"]
    if desk is not None and not desk.is_dir():
        lines.append("          (this folder does not exist yet: tell the owner, and stop)")
    lines += ["  commands, in that folder:", "    git fetch origin",
              f"    git switch {b}    (if that fails because the branch is new: git switch -c {b} {base})"]
    return lines


def describe(st: dict, t: dict, header: str, name: str, base: str = "origin/main") -> str:
    a = st["agents"][name]
    lines = [header, f"  task:   {t['id']} ({t['app']}): {t['title']}"]
    bp = brief_path(st, t)
    if bp:
        lines.append(f"  brief:  {bp}    (read it there, in the main folder; never edit the main folder)")
    lines.append(f"  branch: {t['branch']}    (made from {base}; the board's folder and branch win over the brief's)")
    lines += commands_for(st, t, name, base)
    lines.append(f"  ports:  {a.get('ports') or NONE}    (use only these for any server you start)")
    if t.get("note"):
        lines.append(f"  resume here: {t['note']}")
    lines.append(f"  save every 30 minutes: commit, push, then: board.py note {t['id']} \"resume here: ...\" --as {name}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------- the inbox
INBOX_CMD = re.compile(r"^(\s*)- \[ \]\s*(give|top|drop|stopped)\b(.*)$", re.I)


def read_inbox(text: str | None) -> str | None:
    if not text:
        return None
    a, b = text.find(INBOX_START), text.find(INBOX_END)
    if a < 0 or b < a:
        return None
    return text[a + len(INBOX_START):b].strip("\n")


def apply_inbox(st: dict, inbox: str) -> str:
    out = []
    for ln in inbox.split("\n"):
        m = INBOX_CMD.match(ln)
        if not m:
            out.append(ln)
            continue
        indent, verb, rest = m.group(1), m.group(2).lower(), m.group(3).split()
        try:
            msg = inbox_command(st, verb, rest, "owner")
            out.append(f"{indent}- [x] {verb} {' '.join(rest)}  → {msg} ({hhmm(stamp())})")
        except Refused as e:
            out.append(f"{indent}- [!] {verb} {' '.join(rest)}  → not done: {e}")
    return "\n".join(out)


def inbox_command(st: dict, verb: str, rest: list[str], who: str) -> str:
    if verb == "give" and len(rest) == 2:
        return do_give(st, rest[0], rest[1], who)
    if verb == "top" and len(rest) == 1:
        t = task(st, rest[0])
        st["tasks"].remove(t)
        st["tasks"].insert(0, t)
        log(who, "top", id=t["id"])
        return "moved to the top"
    if verb == "drop" and len(rest) == 1:
        t = task(st, rest[0])
        if t.get("holder"):
            release(st, t["holder"], t["id"])
        t["state"], t["holder"] = "dropped", None
        log(who, "drop", id=t["id"])
        return "dropped"
    if verb == "stopped" and len(rest) == 1:
        a = agent(st, rest[0])
        a["stop_at"] = stamp()
        a["state"] = "stopped"
        log(who, "stopped", agent=rest[0])
        return f"{rest[0]} marked stopped; its task can be taken over in {int(QUIET.total_seconds() // 60)} minutes"
    raise Refused("write it as: give ID AI · top ID · drop ID · stopped AI")


def do_give(st: dict, tid: str, who_to: str, who: str) -> str:
    t = task(st, tid)
    if who_to not in SPECIAL_FOR:
        agent(st, who_to)
    check_for(st, who_to, t["app"])
    if t.get("holder") and t["holder"] != who_to:
        old = st["agents"][t["holder"]]
        old["lost"] = (old.get("lost") or []) + [f"{tid}: given to {who_to} by {who} at {stamp()}"]
        release(st, t["holder"], tid)
        t["holder"] = None
        if t["state"] in ("doing", "paused"):
            t["state"] = "ready"
            t["base"] = f"origin/{t['branch']}"
            t["branch"] = None
    t["for"] = who_to
    log(who, "give", id=tid, to=who_to)
    return f"given to {who_to}"


# ----------------------------------------------------------------------------------------------- render
def task_link(st: dict, t: dict) -> str:
    folder = app_folder(st, t)
    if t.get("brief") and not Path(t["brief"]).is_absolute():
        rel = f"{folder}/{t['brief']}" if folder else t["brief"]
        return f"[{t['id']}]({rel.replace(chr(92), '/').replace(' ', '%20')})"
    return t["id"]


def agent_state(st: dict, name: str) -> tuple[str, str]:
    a = st["agents"][name]
    t = next((x for x in st["tasks"] if x["id"] == a.get("task")), None)
    if a["state"] == "working" and t is not None:
        seen, how = last_sign(st, name, t) if a["kind"] != "lead" else (parse_time(a.get("seen")), "board")
        if seen is None:
            return "working", NONE
        q = now() - seen
        life = f"{hhmm(stamp(seen))} {how}"
        # Stable words (no minute counter), so BOARD.md changes only when something really changes.
        if q >= SILENT:
            return f"SILENT since {hhmm(stamp(seen))}: restart it", life
        if q >= QUIET:
            return f"quiet since {hhmm(stamp(seen))}", life
        return "working", life
    if a["state"] == "paused" and a.get("pause_until"):
        return f"paused until {a['pause_until']}", hhmm(a.get("seen"))
    return a["state"], hhmm(a.get("seen"))


def render(st: dict, inbox: str) -> str:
    L = [f"# BOARD: {TITLE}", "",
         f"Updated {stamp()} UTC by `_board\\board.py`. **Only the Inbox keeps your edits**; everything else is "
         "rewritten from `_board\\state.json` (a hand edit there is undone, with a copy in `_board\\rejected\\`).",
         "AIs: never pick work by reading this file. Run `board.py next --as <you>` (see `AGENTS.md`).", "",
         "## 1. Inbox (owner: write here at any time)", "",
         "Free lines are for Claude, who turns each into tasks and ticks it. Four commands are done by board.py "
         "itself at its next run (or run `board.py refresh`): `- [ ] give ID AI` · `- [ ] top ID` · "
         "`- [ ] drop ID` · `- [ ] stopped AI`.", "", INBOX_START, inbox, INBOX_END, ""]
    if st["notices"]:
        L += ["## 2. Notices", ""] + [f"- {hhmm(n['t'])}: {n['text']}" for n in st["notices"][:8]] + [""]
    else:
        L += ["## 2. Notices", "", "- none", ""]
    L += ["## 3. Who is doing what", "", "| AI | Runs in | State | Task | Since | Last sign of life | Next |",
          "|---|---|---|---|---|---|---|"]
    for name, a in st["agents"].items():
        state, life = agent_state(st, name)
        t = next((x for x in st["tasks"] if x["id"] == a.get("task")), None)
        cur = f"{a['task']}: {t['title']}" if t else NONE
        nxt = next_for(st, name) if a["kind"] != "lead" else None
        L.append("| " + " | ".join(cell(x) for x in (
            f"**{name}**", a.get("tool"), state, cur[:90], hhmm(a.get("since")), life,
            nxt["id"] if nxt else NONE)) + " |")
    L += ["", "## 4. Waiting on you", ""]
    if st["waiting"]:
        L += ["| # | App | Question | Unblocks |", "|---|---|---|---|"]
        L += ["| " + " | ".join(cell(x) for x in (w["id"], w["app"], w["text"], w.get("unblocks"))) + " |"
              for w in st["waiting"]]
    else:
        L.append("Nothing.")
    open_tasks = [t for t in st["tasks"] if t["state"] in OPEN]
    L += ["", "## 5. Tasks (the most urgent first)", "",
          "For: an AI, `any-gemini`, `any-worker`, `claude` or `owner`. States: todo (not ready yet) · ready · doing · "
          "paused · review (waits for Claude) · blocked.", "",
          "| ID | App | Task | For | State | Needs | Branch · resume here |", "|---|---|---|---|---|---|---|"]
    for t in open_tasks:
        tail = " · ".join(x for x in (t.get("branch"), t.get("note")) if x) or NONE
        L.append("| " + " | ".join([task_link(st, t)] + [cell(x) for x in (
            t["app"], t["title"], t["for"], t["state"], ", ".join(t.get("needs", [])) or NONE, tail[:160])]) + " |")
    L += ["", "## 6. Goals and milestones", ""]
    if st.get("milestones"):
        L += ["| Milestone | App | Goal | Open tasks | Merged | State |", "|---|---|---|---|---|---|"]
        for m in st["milestones"]:
            n_open = sum(t.get("ms") == m["id"] and t["state"] in OPEN for t in st["tasks"])
            L.append("| " + " | ".join(cell(x) for x in (m["id"], m["app"], m["title"], n_open, m.get("done", 0),
                                                          m["state"])) + " |")
        L.append("")
    L += [GOALS.read_text(encoding="utf-8").strip() if GOALS.exists() else "(Claude keeps `_board\\goals.md`.)"]
    L += ["", "## 7. Done in the last 24 hours (older: `_board\\done.md`)", "",
          "| ID | App | Task | By | Finished | Result |", "|---|---|---|---|---|---|"]
    L += ["| " + " | ".join(cell(x) for x in (d["id"], d["app"], d["title"], d["by"], hhmm(d["finished"]),
                                               d["result"])) + " |" for d in st["done"]]
    return "\n".join(L) + "\n"


def outside_inbox(text: str) -> str:
    a, b = text.find(INBOX_START), text.find(INBOX_END)
    body = text[:a] + text[b:] if 0 <= a < b else text
    return re.sub(r"(?m)^Updated .*$", "", body)


def digest(text: str) -> str:
    return hashlib.sha256(outside_inbox(text.replace("\r\n", "\n").lstrip("\ufeff")).encode()).hexdigest()


def sync_board(st: dict) -> None:
    """Read the owner's Inbox, apply its commands, undo hand edits elsewhere, archive old done rows, write BOARD.md."""
    text = BOARD.read_text(encoding="utf-8-sig").replace("\r\n", "\n") if BOARD.exists() else None
    inbox = read_inbox(text)
    if text is not None and st.get("render_hash") and digest(text) != st["render_hash"]:
        REJECTED.mkdir(parents=True, exist_ok=True)
        copy = REJECTED / f"BOARD-{now():%Y%m%d-%H%M}-{os.getpid()}.md"
        copy.write_text(text, encoding="utf-8")
        notice(st, f"a hand edit outside the Inbox was undone (copy: `_board\\rejected\\{copy.name}`); "
                   "use the Inbox commands, or ask Claude")
        log("board.py", "undid a hand edit", copy=copy.name)
    if inbox is None:
        if text is not None:
            notice(st, "the Inbox markers were lost; the Inbox was started again (the old file is in _board\\rejected\\)")
        inbox = "- [ ] "
    new_inbox = apply_inbox(st, inbox)
    archive_old_done(st)
    out = render(st, new_inbox)
    same = text is not None and digest(out) == digest(text) and new_inbox == inbox
    st["render_hash"] = digest(out)
    save_state(st)
    if not same:  # an editor with the file open is disturbed only by real changes
        replace_text(BOARD, out)


def archive_old_done(st: dict) -> None:
    keep, old = [], []
    for d in st["done"]:
        t = parse_time(d["finished"])
        (old if t and now() - t > KEEP_DONE else keep).append(d)
    if old:
        if not DONE_ARCHIVE.exists():
            DONE_ARCHIVE.write_text("# Finished tasks, moved from BOARD.md after 24 hours\n\n"
                                    "| ID | App | Task | By | Finished | Result |\n|---|---|---|---|---|---|\n",
                                    encoding="utf-8")
        with DONE_ARCHIVE.open("a", encoding="utf-8") as f:
            for d in old:
                f.write("| " + " | ".join(cell(d[k]) for k in ("id", "app", "title", "by", "finished", "result"))
                        + " |\n")
        st["done"] = keep


def change(who: str, what: str, fn) -> str:
    """Run fn(state) under the lock on a fresh read; then write state.json and BOARD.md."""
    with locked():
        st = load_state()
        msg = fn(st)
        invariants(st)
        sync_board(st)
        log(who, what, result=(msg or "").splitlines()[0][:200] if msg else "")
        return msg


def invariants(st: dict) -> None:
    holders = {}
    for t in st["tasks"]:
        if t["state"] in ("doing", "paused"):
            h = t.get("holder")
            if not h:
                raise Refused(f"internal: {t['id']} is {t['state']} with no holder; nothing was changed")
            if h in holders and st["agents"].get(h, {}).get("kind") != "lead":  # Claude may hold several
                raise Refused(f"internal: {h} would hold {holders[h]} and {t['id']}; nothing was changed")
            holders[h] = t["id"]


# ----------------------------------------------------------------------------------------------- worker commands
def touch(st: dict, name: str) -> dict:
    a = agent(st, name)
    a["seen"] = stamp()
    return a


def mine(st: dict, tid: str, name: str) -> dict:
    t = task(st, tid)
    h = t.get("holder")
    if h == name:
        return t
    if not h:  # nobody holds it (never taken, or given back): there is nothing to rescue from another AI
        raise NotYours(f"{tid} is not held by anyone now, so it is not yours to change: push any commits you have for "
                       f"it, then run: board.py next --as {name} (it gives you {tid} if it is yours to do)")
    raise NotYours(f"{tid} is not yours any more (it is {h}'s now): do not continue it. Push any commits "
                   f"you have to a new branch lane/{name}/{tid}-rescue, then run: board.py next --as {name}")


def cmd_next(name: str) -> str:
    def fn(st: dict) -> str:
        a = touch(st, name)
        told = ""
        if a.get("lost"):
            told = "".join(f"TAKEN OVER: {x}. Do not continue it; push any commits you have to a new branch "
                           f"lane/{name}/<ID>-rescue.\n" for x in a["lost"])
            a["lost"] = []
        cur = next((t for t in st["tasks"] if t.get("holder") == name and t["state"] in ("doing", "paused")), None)
        if cur is not None and held(st, a, cur):
            # Its tool's quota is used up (for example pictures): it waits in the list, and other work comes now.
            told += (f"{cur['id']} waits: {held(st, a, cur)}. It comes back to you after that, on the same branch.\n")
            cur["state"], cur["holder"] = "ready", None
            cur["base"], cur["branch"] = f"origin/{cur['branch']}", None
            release(st, name)
            a.update(pause_until=None, stop_at=None)
            cur = None
        if cur is not None:
            cur["state"] = "doing"
            a.update(state="working", task=cur["id"], stop_at=None, pause_until=None, idle_asks=0)
            return told + describe(st, cur, "Go on with your task:", name, cur.get("base") or "origin/main")
        if a.get("desk_next"):  # a desk move waits until the AI is between tasks (its current work stays put)
            a["desk"] = a.pop("desk_next")
            told += (f"YOUR DESK HAS MOVED: from now on work only in {ROOT / a['desk']} (one folder per app). Leave "
                     "the old desk as it is.\n")
        t = next_for(st, name)
        how = "claimed"
        if t is None and a["kind"] != "lead":
            for cand in st["tasks"]:
                h = cand.get("holder")
                if (cand["state"] not in ("doing", "paused") or not h or h == name
                        or st["agents"][h]["kind"] != a["kind"] or held(st, a, cand)):
                    continue
                if stopped(st, h, cand):
                    t, how = cand, f"taken over from {h}"
                    st["agents"][h]["lost"] = (st["agents"][h].get("lost") or []) + [
                        f"{cand['id']}: taken over by {name} at {stamp()}"]
                    release(st, h, cand["id"])
                    st["agents"][h]["state"] = "away"
                    cand["base"] = f"origin/{cand['branch']}"
                    cand["note"] = f"{cand.get('note') or ''} [taken over from {h} at {hhmm(stamp())}]".strip()
                    cand["branch"] = None
                    notice(st, f"{name} took over {cand['id']} from {h}")
                    break
        if t is None:
            a["idle_asks"] = a.get("idle_asks", 0) + 1
            release(st, name)
            if a["idle_asks"] == IDLE_ASKS_ALERT:
                notice(st, f"{name} has had nothing ready for 30 minutes: Claude, add work for {name}")
            return told + ("Nothing is ready for you right now. Do not stop and do not open a new chat. Wait 5 "
                           "minutes (in PowerShell: Start-Sleep -Seconds 300), then run again: "
                           f"board.py next --as {name}")
        base = t.get("base") or "origin/main"
        t["branch"] = t.get("branch") or branch_for(name, t["id"])
        claim(st, t, name, how)
        head = "Your task:" if how == "claimed" else (f"Your task, {how}: continue from its branch and its note "
                                                      "(your branch starts from the old one):")
        return told + describe(st, t, head, name, base)
    return change(name, "next", fn)


def cmd_note(tid: str, text: str, name: str) -> str:
    def fn(st: dict) -> str:
        a = touch(st, name)
        t = task(st, tid)
        if a["kind"] == "lead" and not t.get("holder"):
            t["note"] = cell(text)  # the lead records plans and decisions on tasks nobody holds (never a worker's)
        else:
            mine(st, tid, name)["note"] = cell(text)
        return f"noted on {tid}"
    return change(name, f"note {tid}", fn)


def verify_done(st: dict, t: dict, name: str) -> None:
    if os.environ.get("BOARD_NO_GIT") or st["agents"][name]["kind"] == "lead":
        return
    desk, b = desk_of(st, name, t), t["branch"]
    if desk is None or not desk.is_dir():
        raise Refused(f"your folder {desk} does not exist")
    local = (git(desk, "rev-parse", "--verify", "-q", f"refs/heads/{b}") or "").strip()
    if not local:
        raise Refused(f"there is no branch {b} in {desk}: commit your work on that branch first")
    remote = (git(desk, "ls-remote", "origin", f"refs/heads/{b}") or "").split()
    if not remote or remote[0] != local:
        raise Refused(f"{b} is not pushed (or GitHub has another copy): run 'git push -u origin {b}', then again")
    private = {**DEFAULT_APPS.get(t["app"], {}), **st["apps"].get(t["app"], {})}.get("private_results")
    if private:  # a public repository: the result stays in the desk, in a git-ignored folder
        if not (desk / private / t["id"] / "RESULT.md").is_file():
            raise Refused(f"there is no {private}/{t['id']}/RESULT.md in {desk}: write it there (it stays local, "
                          "never committed: this app's repository is public), then again")
        return
    files = git(desk, "diff", "--name-only", f"origin/main...{b}") or ""
    if not any(f.endswith("RESULT.md") for f in files.splitlines()):
        raise Refused(f"{b} has no RESULT.md: write the brief's RESULT.md, commit, push, then again")


def cmd_done(tid: str, name: str, pr: str | None) -> str:
    with locked():
        st = load_state()
        t = mine(st, tid, name)
    verify_done(st, t, name)  # git and the network, outside the lock

    def fn(st: dict) -> str:
        touch(st, name)
        t = mine(st, tid, name)
        t["state"], t["holder"] = "review", None
        t["note"] = f"done; pull request {pr}" if pr else "done; waits for Claude's review"
        release(st, name)
        notice(st, f"{name} finished {tid}: it waits for Claude's review")
        return f"{tid} waits for Claude's review. Now run: board.py next --as {name}"
    return change(name, f"done {tid}", fn)


def cmd_block(tid: str, text: str, name: str) -> str:
    def fn(st: dict) -> str:
        touch(st, name)
        t = mine(st, tid, name)
        t["state"], t["holder"], t["note"] = "blocked", None, cell(f"blocked: {text}")
        release(st, name)
        notice(st, f"{name} is blocked on {tid}: {text}")
        return f"{tid} is blocked. Now run: board.py next --as {name}"
    return change(name, f"block {tid}", fn)


def cmd_pause(name: str, until: str, quota: str | None, text: str | None) -> str:
    if not re.fullmatch(r"\d{1,2}:\d{2}", until):
        raise Refused("--until takes the UTC time your limit resets, such as 17:40")

    def fn(st: dict) -> str:
        a = touch(st, name)
        cur = next((t for t in st["tasks"] if t.get("holder") == name and t["state"] == "doing"), None)
        if quota:
            # Only one tool ran out (for example the image tool): the AI goes on with other work.
            h, m = map(int, until.split(":"))
            end = now().replace(hour=h, minute=m)
            if end <= now():
                end += timedelta(days=1)
            st["holds"][f"{a['kind']}:{quota}"] = stamp(end)
            notice(st, f"every {a['kind']} agent's {quota} work waits until {until} UTC (reported by {name})")
            if cur is not None and quota in cur.get("tags", []):
                cur["state"], cur["holder"] = "ready", None  # back in the list, still for this AI
                cur["base"], cur["branch"] = f"origin/{cur['branch']}", None
                if text:
                    cur["note"] = cell(text)
                release(st, name)
                return (f"{cur['id']} waits for the {quota} quota until {until} UTC and then comes back to you, on "
                        f"the same branch. Now run: board.py next --as {name}")
            return f"{quota} work waits until {until} UTC. Go on with your work: board.py next --as {name}"
        if cur is not None:
            cur["state"] = "paused"
            if text:
                cur["note"] = cell(text)
        a.update(state="paused", pause_until=until, stop_at=stamp())
        return f"paused until {until}" + (f"; {cur['id']} waits for you" if cur else "")
    return change(name, "pause", fn)


# ----------------------------------------------------------------------------------------------- Claude and the owner
def check_for(st: dict, who: str, app: str | None = None) -> None:
    if who not in SPECIAL_FOR and who not in st["agents"]:
        raise Refused(f"'for' must be an AI's name or one of {', '.join(sorted(SPECIAL_FOR))}, not '{who}'")
    # A worker's task lives in one app: its desk copy, branch and RESULT.md are that app's. Work across all apps is
    # Claude's (or the owner's); split it into one task per app for a worker.
    if app is not None and not st["apps"].get(app, {}).get("folder") and who not in ("claude", "owner"):
        raise Refused(f"a task for '{app}' has no app folder, so only claude or owner can take it; give a worker one "
                      "task per app instead")


def split_ids(text: str | None) -> list[str]:
    return [x for x in re.split(r"[,\s]+", text or "") if x and x != NONE]


def new_id(st: dict, app: str, area: str) -> str:
    """The next free <PREFIX>-<AREA>-<NNN>: one counter per prefix and area, never reused."""
    if area not in AREAS:
        raise Refused(f"--area must be one of: " + ", ".join(f"{k} ({v})" for k, v in AREAS.items()))
    key = f"{st['apps'][app]['prefix']}-{area}"
    used = [int(m.group(3)) for i in [t["id"] for t in st["tasks"]] + [d["id"] for d in st["done"]]
            if (m := NEW_ID.match(i)) and f"{m.group(1)}-{m.group(2)}" == key]
    n = max([st.setdefault("counters", {}).get(key, 0)] + used) + 1
    st["counters"][key] = n
    return f"{key}-{n:03d}"


def split_paths(text: str | None) -> list[str]:
    return [x.strip().replace("\\", "/").strip("/") for x in (text or "").split(",") if x.strip()]


def cmd_add(who: str, tid: str | None, app: str, title: str, brief: str | None, for_: str, state: str,
            needs: str | None, tags: str | None, top: bool, after: str | None, area: str | None = None,
            touches: str | None = None, ms: str | None = None) -> str:
    def fn(st: dict) -> str:
        if app not in st["apps"]:
            raise Refused(f"--app must be one of {', '.join(st['apps'])}")
        if state not in OPEN or state in ("doing", "paused"):
            raise Refused("a new task starts as todo, ready, review or blocked")
        if ms and not any(m["id"] == ms for m in st.get("milestones", [])):
            raise Refused(f"no milestone {ms}; add it first with: board.py milestone {ms} --app ... --title ...")
        if tid is None:
            if area is None:
                raise Refused("give the task an --area (the ID is made for you), or an ID")
            the_id = new_id(st, app, area)
        else:
            the_id = tid
            if not ANY_ID.match(the_id):
                raise Refused(f"'{the_id}' is not an ID: use letters, digits and '-'")
        if any(t["id"] == the_id for t in st["tasks"]) or finished(st, the_id):
            raise Refused(f"{the_id} is already on the board")
        nonlocal for_
        if for_ is None:
            for_ = AREA_FOR.get(area or "", "claude")
        check_for(st, for_, app)
        t = {"id": the_id, "app": app, "title": cell(title), "brief": brief, "for": for_, "state": state,
             "needs": split_ids(needs), "tags": split_ids(tags), "touches": split_paths(touches), "ms": ms,
             "branch": None, "note": None, "claim": 0, "holder": None, "added": stamp()}
        if top:
            st["tasks"].insert(0, t)
        elif after:
            st["tasks"].insert(st["tasks"].index(task(st, after)) + 1, t)
        else:
            st["tasks"].append(t)
        return f"added {the_id} ({state}, for {for_})"
    return change(who, f"add {tid or area}", fn)


def cmd_milestone(who: str, mid: str, app: str | None, title: str | None, state: str | None) -> str:
    def fn(st: dict) -> str:
        ms = st.setdefault("milestones", [])
        m = next((x for x in ms if x["id"] == mid), None)
        if m is None:
            if not (app and title):
                raise Refused("a new milestone needs --app and --title")
            if app not in st["apps"]:
                raise Refused(f"--app must be one of {', '.join(st['apps'])}")
            m = {"id": mid, "app": app, "title": cell(title), "state": "open", "done": 0}
            ms.append(m)
        if title:
            m["title"] = cell(title)
        if state:
            if state not in ("open", "done", "dropped"):
                raise Refused("a milestone's state is open, done or dropped")
            m["state"] = state
        return f"milestone {mid}: {m['title']} ({m['state']})"
    return change(who, f"milestone {mid}", fn)


def overlaps(a: list[str], b: list[str]) -> list[str]:
    return [f"{x} / {y}" for x in a for y in b if x == y or x.startswith(y + "/") or y.startswith(x + "/")]


FIELDS = ("app", "title", "brief", "for", "state", "needs", "branch", "note", "tags", "touches", "ms", "base")
BASE_RE = re.compile(r"^origin/[A-Za-z0-9._/-]+$")  # the branch a worker's new branch starts from (default origin/main)


def cmd_set(who: str, tid: str, pairs: list[str]) -> str:
    def fn(st: dict) -> str:
        t = task(st, tid)
        out = []
        for pair in pairs:
            key, eq, value = pair.partition("=")
            key, value = key.strip().lower(), value.strip()
            if key not in FIELDS or not eq:
                raise Refused(f"'{pair}': use FIELD=VALUE with FIELD one of {', '.join(FIELDS)}")
            if key == "for":
                out.append(do_give(st, tid, value, who))
                continue
            if key == "state":
                if value not in STATES:
                    raise Refused(f"state must be one of {', '.join(STATES)}")
                if value in ("doing", "paused"):
                    h = t["for"]
                    if h not in st["agents"]:
                        raise Refused(f"only an AI can be {value}; first: set {tid} for=<AI>")
                    if not t.get("holder"):
                        busy = next((x for x in st["tasks"] if x.get("holder") == h and x is not t), None)
                        if busy and st["agents"][h]["kind"] != "lead":
                            raise Refused(f"{h} already holds {busy['id']}")
                        t["branch"] = t.get("branch") or branch_for(h, tid)
                        claim(st, t, h, f"set by {who}")
                    t["state"] = value
                    out.append(f"state={value}")
                    continue
                if t.get("holder") and value not in ("doing", "paused"):
                    release(st, t["holder"], tid)
                    t["holder"] = None
            if key == "app" and value not in st["apps"]:
                raise Refused(f"app must be one of {', '.join(st['apps'])}")
            if key == "base" and value not in ("", NONE) and not BASE_RE.match(value):
                raise Refused("base must be a pushed branch, origin/<branch> (for example origin/task/VG-NLE-FIX-10)")
            if key == "ms" and value and not any(m["id"] == value for m in st.get("milestones", [])):
                raise Refused(f"no milestone {value}")
            t[key] = (split_ids(value) if key in ("needs", "tags") else split_paths(value) if key == "touches"
                      else (value if value not in ("", NONE) else None))
            out.append(f"{key}={value}")
        return f"{tid}: " + ", ".join(out)
    return change(who, f"set {tid}", fn)


def cmd_simple(who: str, verb: str, rest: list[str]) -> str:
    return change(who, f"{verb} {' '.join(rest)}", lambda st: inbox_command(st, verb, rest, who))


def cmd_review(who: str, tid: str, verdict: str, text: str | None) -> str:
    if verdict not in ("merged", "fix"):
        raise Refused("review takes 'merged' or 'fix'")

    def fn(st: dict) -> str:
        t = task(st, tid)
        by = t.get("holder") or t["for"]
        if t.get("holder"):
            release(st, t["holder"], tid)
        done = {"id": tid, "app": t["app"], "title": t["title"], "by": by, "finished": stamp(), "result": ""}
        if verdict == "merged":
            done["result"] = "merged" + (f": {text}" if text else "")
            msg = f"{tid} merged"
            m = next((x for x in st.get("milestones", []) if x["id"] == t.get("ms")), None)
            if m is not None:
                m["done"] = m.get("done", 0) + 1
        else:
            n = 1
            while any(x["id"] == f"{tid}-FIX{n}" for x in st["tasks"]) or finished(st, f"{tid}-FIX{n}"):
                n += 1
            fid = f"{tid}-FIX{n}"
            st["tasks"].insert(st["tasks"].index(t), {
                "id": fid, "app": t["app"], "title": cell(f"Fix {tid}: {text or 'see REVIEW.md'}"),
                "brief": t.get("brief"), "for": by if by in st["agents"] else t.get("pool", "any-worker"),
                "state": "ready", "needs": [], "tags": t.get("tags", []), "touches": t.get("touches", []),
                "ms": t.get("ms"), "branch": t.get("branch"),
                "note": cell(f"sent back by Claude: {text or 'see REVIEW.md next to RESULT.md'}"),
                "claim": 0, "holder": None, "added": stamp()})
            done["result"] = f"sent back as {fid}"
            msg = f"{tid} sent back as {fid} (ready, for {by})"
        st["tasks"].remove(t)
        st["done"].insert(0, done)
        return msg
    return change(who, f"review {tid} {verdict}", fn)


def cmd_ask(who: str, app: str, text: str, unblocks: str | None) -> str:
    def fn(st: dict) -> str:
        if app not in st["apps"]:
            raise Refused(f"--app must be one of {', '.join(st['apps'])}")
        qid = f"Q{st['next_q']}"
        st["next_q"] += 1
        st["waiting"].append({"id": qid, "app": app, "text": cell(text), "unblocks": cell(unblocks or NONE),
                              "asked": stamp()})
        return f"added {qid}"
    return change(who, "ask", fn)


def cmd_answer(who: str, qid: str, text: str | None) -> str:
    def fn(st: dict) -> str:
        w = next((x for x in st["waiting"] if x["id"] == qid), None)
        if w is None:
            raise Refused(f"no question {qid}")
        st["waiting"].remove(w)
        notice(st, f"{qid} answered: {text or 'see APP_PLAN.md'}")
        log(who, "answer", id=qid, question=w["text"], answer=text or "")
        return f"{qid} answered"
    return change(who, f"answer {qid}", fn)


def cmd_retire(who: str, name: str) -> str:
    """Take an AI off the board (kept under 'retired' in state.json). Its open tasks must be given away first."""
    def fn(st: dict) -> str:
        a = agent(st, name)
        if a["kind"] == "lead":
            raise Refused("the lead cannot be retired")
        named = [t["id"] for t in st["tasks"] if (t["for"] == name or t.get("holder") == name) and t["state"] in OPEN]
        if named:
            raise Refused(f"open tasks are still {name}'s: {', '.join(named)}; give each to another AI first")
        st.setdefault("retired", {})[name] = dict(a, retired=stamp())
        del st["agents"][name]
        notice(st, f"{name} was taken off the board by {who}")
        return f"{name} retired"
    return change(who, f"retire {name}", fn)


NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,23}$")


def cmd_rename(who: str, old: str, new: str) -> str:
    """Give an AI a new name (the owner's wish, 2026-11-22: gemini2 became gemini). Its tasks, the one it is doing
    included, go with it; branches already made keep their names, new ones are lane/NEW/<ID>. The old name stays as
    an alias: a command run with --as OLD works and is told the new name (resolve_name)."""
    if not NAME_RE.match(new) or new in SPECIAL_FOR:
        raise Refused(f"'{new}' cannot be a name: use small letters, digits and '-', and not {', '.join(sorted(SPECIAL_FOR))}")

    def fn(st: dict) -> str:
        a = agent(st, old)
        if a["kind"] == "lead":
            raise Refused("the lead cannot be renamed (its branches are task/<ID>)")
        if new in st["agents"]:
            raise Refused(f"there is already an AI called '{new}'")
        st["agents"] = {(new if k == old else k): v for k, v in st["agents"].items()}  # same place in the table
        moved = []
        for t in st["tasks"]:
            if t["for"] == old or t.get("holder") == old:
                moved.append(t["id"])
            if t["for"] == old:
                t["for"] = new
            if t.get("holder") == old:
                t["holder"] = new
        retired = st.setdefault("retired", {})
        if new in retired:  # an earlier AI of the same name: kept, under its name and the time it left
            earlier = retired.pop(new)
            retired[f"{new}@{earlier.get('retired', 'earlier')}"] = earlier
        aliases = st.setdefault("aliases", {})
        aliases.pop(new, None)
        for k, v in list(aliases.items()):
            if v == old:
                aliases[k] = new
        aliases[old] = new
        notice(st, f"{old} is now called {new} ({who}); its tasks went with it ({len(moved)}). The old name still "
                   f"works and says the new one; start lines use '{new}' from now on")
        return f"{old} is now {new}; tasks moved: {', '.join(moved) or 'none'}"
    return change(who, f"rename {old} {new}", fn)


def resolve_name(name: str | None) -> tuple[str | None, str]:
    """An old name (see cmd_rename) becomes the AI's current one, with a line that says so."""
    if not name:
        return name, ""
    try:
        st = load_state()
    except Refused:
        return name, ""
    new = st.get("aliases", {}).get(name)
    if name in st["agents"] or not new or new not in st["agents"]:
        return name, ""
    return new, (f"NOTE: '{name}' is now called '{new}'. Use --as {new} from now on, and '{new}' in your start "
                 "line.\n")


AGENT_FIELDS = ("kind", "tool", "desk", "desk_next", "ports", "state")


def cmd_agent(who: str, name: str, pairs: list[str]) -> str:
    def fn(st: dict) -> str:
        a = st["agents"].get(name)
        if a is None:
            a = st["agents"][name] = {"kind": "gemini", "tool": NONE, "desk": f"_desks/{name}", "ports": None,
                                      "state": "off", "task": None, "since": None, "seen": None, "seen_how": None,
                                      "stop_at": None, "pause_until": None, "idle_asks": 0, "lost": []}
        for pair in pairs:
            key, eq, value = pair.partition("=")
            key = key.strip().lower()
            if key not in AGENT_FIELDS or not eq:
                raise Refused(f"'{pair}': use FIELD=VALUE with FIELD one of {', '.join(AGENT_FIELDS)}")
            if key == "kind" and value not in KINDS:
                raise Refused(f"kind must be one of {', '.join(KINDS)}")
            a[key] = value.strip()
        return f"{name}: " + ", ".join(pairs)
    return change(who, f"agent {name}", fn)


def problems(st: dict) -> list[str]:
    out = []
    ids = [t["id"] for t in st["tasks"]] + [d["id"] for d in st["done"]]
    out += [f"task {i} is on the board twice" for i in sorted(set(ids)) if ids.count(i) > 1]
    for t in st["tasks"]:
        tid = t["id"]
        if t["state"] not in STATES:
            out.append(f"{tid}: state '{t['state']}' is not known")
        if t["app"] not in st["apps"]:
            out.append(f"{tid}: app '{t['app']}' is not known")
        if t["for"] not in SPECIAL_FOR and t["for"] not in st["agents"]:
            out.append(f"{tid}: for '{t['for']}' is not an AI or a group")
        for n in t.get("needs", []):
            if not (any(x["id"] == n for x in st["tasks"]) or finished(st, n)):
                out.append(f"{tid}: needs {n}, which is not on the board")
        bp = brief_path(st, t)
        if t["state"] == "ready" and t["for"] not in ("claude", "owner") and (bp is None or not bp.exists()):
            out.append(f"{tid}: ready for a worker, but its brief {bp or '(none)'} does not exist")
    live = [t for t in st["tasks"] if t["state"] in ("ready", "doing", "paused") and t.get("touches")]
    for i, x in enumerate(live):
        for y in live[i + 1:]:
            if x["app"] != y["app"] or y["id"] in x.get("needs", []) or x["id"] in y.get("needs", []):
                continue
            both = overlaps(x["touches"], y["touches"])
            if both:
                out.append(f"{x['id']} and {y['id']} may run at the same time but both change {both[0]}: "
                           f"make one wait (set {y['id']} needs={x['id']})")
    for name, a in st["agents"].items():
        if a["kind"] not in KINDS:
            out.append(f"{name}: kind '{a['kind']}' is not known")
        if a["kind"] == "lead" or a["state"] in ("off", "stopped"):
            continue
        ready = [t for t in st["tasks"] if t["state"] == "ready" and (t["for"] == name or (
            t["for"] in POOLS and a["kind"] in POOLS[t["for"]]))]
        if len(ready) < LOW_READY_HOURS:
            out.append(f"{name} is running with only {len(ready)} ready task(s) it may take: add work")
    try:
        invariants(st)
    except Refused as e:
        out.append(str(e))
    return out


def audit() -> list[str]:
    """Replay history.jsonl: no task may have two claims open at once, and claim numbers only rise."""
    out, last = [], {}
    if not HISTORY.exists():
        return out
    for ln in HISTORY.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(ln)
        except json.JSONDecodeError:
            out.append(f"history.jsonl: a line cannot be read: {ln[:80]}")
            continue
        if e.get("what") == "claim":
            tid, n = e["id"], e["claim"]
            if n <= last.get(tid, 0):
                out.append(f"{tid}: claim {n} after claim {last[tid]}")
            last[tid] = n
    return out


def cmd_show(name: str | None) -> str:
    st = load_state()
    if name:
        a = agent(st, name)
        cur = next((t for t in st["tasks"] if t.get("holder") == name), None)
        lines = [f"{name}: {agent_state(st, name)[0]}, last seen {hhmm(a.get('seen'))}"]
        if cur is not None:
            lines.append(describe(st, cur, "Now:", name, cur.get("base") or "origin/main"))
        ready = [t for t in st["tasks"] if eligible(st, t, name)]
        lines.append("Your list, in order (board.py next always gives you the first):" if ready else
                     "Your list: nothing ready yet.")
        lines += [f"  {i}. {t['id']} ({t['app']}): {t['title']}" for i, t in enumerate(ready[:15], 1)]
        later = [t for t in st["tasks"] if t["state"] == "todo" and (t["for"] == name or (
            t["for"] in POOLS and a["kind"] in POOLS[t["for"]]))]
        if later:
            lines.append("Coming later (each waits for what it needs):")
            lines += [f"  - {t['id']} ({t['app']}): {t['title']}" + (f"  [needs {', '.join(t['needs'])}]"
                                                                      if t.get("needs") else "") for t in later[:15]]
        return "\n".join(lines)
    rows = [f"{n:<8} {agent_state(st, n)[0]:<30} {a.get('task') or NONE:<22} next "
            f"{(next_for(st, n) or {}).get('id', NONE) if a['kind'] != 'lead' else NONE}" for n, a in st["agents"].items()]
    counts = {s: sum(t["state"] == s for t in st["tasks"]) for s in STATES}
    return "\n".join(rows + ["tasks: " + ", ".join(f"{k} {v}" for k, v in counts.items() if v)])


def cmd_init() -> str:
    with locked():
        if STATE.exists():
            raise Refused(f"{STATE} exists already; nothing was changed")
        if BOARD.exists():
            raise Refused(f"{BOARD} exists already; move it away first")
        st = fresh_state()
        sync_board(st)
        log("board.py", "init")
    return f"wrote {STATE} and {BOARD}"


# ----------------------------------------------------------------------------------------------- the command line
def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="board.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def p(name, *pos, as_=False, by=False):
        q = sub.add_parser(name)
        for x in pos:
            q.add_argument(x)
        if as_:
            q.add_argument("--as", dest="name", required=True)
        if by:
            q.add_argument("--by", default="claude")
        return q
    p("next", as_=True)
    p("note", "id", "text", as_=True)
    p("done", "id", as_=True).add_argument("--pr")
    p("block", "id", "text", as_=True)
    q = p("pause", as_=True)
    q.add_argument("--until", required=True)
    q.add_argument("--quota")
    q.add_argument("text", nargs="?")
    q = p("add", by=True)
    q.add_argument("id", nargs="?")
    q.add_argument("--app", required=True)
    q.add_argument("--title", required=True)
    for opt in ("--brief", "--needs", "--tags", "--after", "--area", "--touches", "--ms"):
        q.add_argument(opt)
    q.add_argument("--for", dest="for_")  # default: by --area (AREA_FOR), else claude
    q.add_argument("--state", default="ready")
    q.add_argument("--top", action="store_true")
    p("say", "text", by=True)
    q = p("milestone", "mid", by=True)
    for opt in ("--app", "--title", "--state"):
        q.add_argument(opt)
    p("set", "id", by=True).add_argument("pairs", nargs="+")
    p("give", "id", "to", by=True)
    p("top", "id", by=True)
    p("drop", "id", by=True)
    p("stopped", "agent", by=True)
    p("review", "id", "verdict", by=True).add_argument("text", nargs="?")
    q = p("ask", "text", by=True)
    q.add_argument("--app", required=True)
    q.add_argument("--unblocks")
    p("answer", "qid", by=True).add_argument("text", nargs="?")
    p("agent", "agent", by=True).add_argument("pairs", nargs="+")
    p("retire", "agent", by=True)
    p("rename", "old", "new", by=True)
    for x in ("check", "audit", "refresh", "init"):
        sub.add_parser(x)
    sub.add_parser("show").add_argument("--as", dest="name")
    a = ap.parse_args(argv)
    told = ""
    if getattr(a, "name", None):
        a.name, told = resolve_name(a.name)
    if told:
        print(told, end="")
    try:
        c = a.cmd
        if c == "next":
            out = cmd_next(a.name)
        elif c == "note":
            out = cmd_note(a.id, a.text, a.name)
        elif c == "done":
            out = cmd_done(a.id, a.name, a.pr)
        elif c == "block":
            out = cmd_block(a.id, a.text, a.name)
        elif c == "pause":
            out = cmd_pause(a.name, a.until, a.quota, a.text)
        elif c == "add":
            out = cmd_add(a.by, a.id, a.app, a.title, a.brief, a.for_, a.state, a.needs, a.tags, a.top, a.after,
                          a.area, a.touches, a.ms)
        elif c == "say":
            out = change(a.by, "say", lambda st: notice(st, cell(a.text)) or "said")
        elif c == "milestone":
            out = cmd_milestone(a.by, a.mid, a.app, a.title, a.state)
        elif c == "set":
            out = cmd_set(a.by, a.id, a.pairs)
        elif c == "give":
            out = cmd_simple(a.by, "give", [a.id, a.to])
        elif c in ("top", "drop"):
            out = cmd_simple(a.by, c, [a.id])
        elif c == "stopped":
            out = cmd_simple(a.by, "stopped", [a.agent])
        elif c == "review":
            out = cmd_review(a.by, a.id, a.verdict, a.text)
        elif c == "ask":
            out = cmd_ask(a.by, a.app, a.text, a.unblocks)
        elif c == "answer":
            out = cmd_answer(a.by, a.qid, a.text)
        elif c == "agent":
            out = cmd_agent(a.by, a.agent, a.pairs)
        elif c == "retire":
            out = cmd_retire(a.by, a.agent)
        elif c == "rename":
            out = cmd_rename(a.by, a.old, a.new)
        elif c in ("check", "audit"):
            found = problems(load_state()) if c == "check" else audit()
            print("\n".join(found) if found else f"{c}: fine")
            return 1 if found else 0
        elif c == "show":
            out = cmd_show(a.name)
        elif c == "refresh":
            out = change("board.py", "refresh", lambda st: "refreshed")
        else:
            out = cmd_init()
    except Refused as e:
        print(f"board.py: {e}", file=sys.stderr)
        return e.code
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
