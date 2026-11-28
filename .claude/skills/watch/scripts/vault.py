#!/usr/bin/env python3
"""SDT: where /watch notes live in Sudeep-DigitalTwin (doc 14 §4.3, AGENTS.md R25).

Added by Sudeep-DigitalTwin (SDT-OPS-008); replaces upstream's Obsidian auto-detection and
`obsidian://` open step. Notes go to the owner's private SecondBrain vault, which is
git-ignored; this script refuses to write anywhere inside the repo that git would track.

  python vault.py where                 vault path, and whether git ignores it
  python vault.py find <url-or-id>      path of the existing note for that video (exit 1: none)
  python vault.py stage <report.md>     copy a filled report + at most 6 hero frames into
                                        00-inbox/watched/<slug>-YYYY-MM-DD/; a video that already
                                        has a note gets an "Angle" section instead of a duplicate

Vault: $WATCH_VAULT_DIR if set, else <repo>/private_vault/SecondBrain.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[3]  # scripts -> watch -> skills -> .claude -> repo
DEFAULT_VAULT = REPO_ROOT / "private_vault" / "SecondBrain"
INBOX = Path("00-inbox") / "watched"
FILED = Path("03-resources") / "watched"
MAX_HERO = 6
PENDING = "<!-- pending Claude fill"
_YT_ID = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)


def vault_dir() -> Path:
    env = os.environ.get("WATCH_VAULT_DIR", "").strip()
    return Path(env).expanduser().resolve() if env else DEFAULT_VAULT


def _inside_repo(path: Path) -> bool:
    try:
        path.resolve().relative_to(REPO_ROOT)
        return True
    except ValueError:
        return False


def is_git_ignored(path: Path) -> bool:
    """True if git would ignore a file at `path` (the path need not exist yet)."""
    rel = path.resolve().relative_to(REPO_ROOT).as_posix()
    probe = f"{rel}/watch-probe.md"
    r = subprocess.run(["git", "-C", str(REPO_ROOT), "check-ignore", "-q", probe],
                       capture_output=True)
    return r.returncode == 0


def ensure_private(vault: Path) -> None:
    """Refuse to write a note anywhere inside this public repo that git would commit."""
    if _inside_repo(vault) and not is_git_ignored(vault):
        raise SystemExit(
            f"refusing to write: {vault} is inside the repo but not git-ignored "
            "(watch notes are owner-private, R25)"
        )


def slugify(title: str, day: str) -> str:
    """Upstream rule: lowercase, ASCII-only, hyphens, max 60 chars, then -YYYY-MM-DD."""
    ascii_title = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:60].strip("-")
    return f"{slug or 'video'}-{day}"


def _unquote(v: str) -> str:
    v = v.strip()
    if v.startswith('"'):
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return v.strip('"')
    return v


def split_frontmatter(text: str) -> tuple[dict, list[str], str]:
    """Return (fields, frontmatter lines, body). Only the flat `key: value` shape report.py writes."""
    if not text.startswith("---"):
        return {}, [], text
    lines = text.split("\n")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, [], text
    fm_lines = lines[1:end]
    fields = {}
    for line in fm_lines:
        key, sep, value = line.partition(":")
        if sep and key and not key.startswith(" "):
            fields[key.strip()] = value.strip()
    return fields, fm_lines, "\n".join(lines[end + 1:])


def _list_field(value: str) -> list[str]:
    value = value.strip()
    if not (value.startswith("[") and value.endswith("]")):
        return [_unquote(value)] if value else []
    inner = value[1:-1].strip()
    return [_unquote(x) for x in inner.split(",") if x.strip()] if inner else []


def video_key(url_or_id: str) -> str:
    m = _YT_ID.search(url_or_id)
    return m.group(1) if m else url_or_id.strip()


def find(url_or_id: str, vault: Path | None = None) -> Path | None:
    vault = vault or vault_dir()
    key = video_key(url_or_id)
    for sub in (INBOX, FILED):
        root = vault / sub
        if not root.is_dir():
            continue
        for note in sorted(root.rglob("*.md")):
            try:
                head = note.read_text(encoding="utf-8")[:4000]
            except OSError:
                continue
            fields, _, _ = split_frontmatter(head + "\n")
            if _unquote(fields.get("video_id", "")) == key:
                return note
    return None


def _section(body: str, heading: str) -> str:
    """Text of one `## heading` section (without the heading), or ''."""
    m = re.search(rf"^## {re.escape(heading)}.*?$\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    return m.group(1).strip() if m else ""


def _drop_section(body: str, heading: str) -> str:
    return re.sub(rf"^## {re.escape(heading)}.*?$\n.*?(?=^## |\Z)", "", body, flags=re.M | re.S)


def _find_frame(report: Path, name: str, body: str) -> Path | None:
    """Hero frames are listed by file name; the report's 'All frames' section has full paths."""
    for m in re.finditer(r"`([^`]+)`", body):
        p = Path(m.group(1))
        if p.name == name and p.is_file():
            return p
    for cand in (report.parent / "frames" / name, report.parent / name):
        if cand.is_file():
            return cand
    return None


def _copy_hero(src: Path, dest_base: Path) -> str:
    """WebP if ffmpeg can make it (doc 14 §4.3), else the JPEG as is. Returns the file name."""
    webp = dest_base.with_suffix(".webp")
    if shutil.which("ffmpeg"):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
                            "-c:v", "libwebp", "-quality", "80", str(webp)], capture_output=True)
        if r.returncode == 0 and webp.is_file() and webp.stat().st_size > 0:
            return webp.name
        webp.unlink(missing_ok=True)  # a failed run can leave an empty file behind
    jpg = dest_base.with_suffix(src.suffix.lower() or ".jpg")
    shutil.copyfile(src, jpg)
    return jpg.name


def _set_field(fm_lines: list[str], key: str, value: str) -> list[str]:
    out, done = [], False
    for line in fm_lines:
        if line.startswith(f"{key}:"):
            out.append(f"{key}: {value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}: {value}")
    return out


def stage(report: Path, vault: Path | None = None, today: str | None = None) -> Path:
    vault = vault or vault_dir()
    ensure_private(vault)
    text = report.read_text(encoding="utf-8")
    if PENDING in text:
        raise SystemExit(
            f"{report} still has '{PENDING} ...' markers: fill every section before staging"
        )
    fields, fm_lines, body = split_frontmatter(text)
    if not fields.get("video_id"):
        raise SystemExit(f"{report} has no video_id in its frontmatter (made by an older watch.py?)")
    today = today or _dt.date.today().isoformat()
    vid = _unquote(fields["video_id"])

    existing = find(vid, vault)
    if existing is not None:
        # One note per video: add the new question as an Angle section.
        intent = _unquote(fields.get("intent", "")) or "(none)"
        depth = _unquote(fields.get("depth", ""))
        parts = [f"## Angle: {intent} ({today}, {depth})", ""]
        for h in ("TL;DR", "Key moments", "Hook microscope", "Quotable moments",
                  "Entities mentioned", "Concepts surfaced"):
            sec = _section(body, h)
            if sec and not sec.startswith("_Skipped"):
                parts += [f"### {h}", "", sec, ""]
        old = existing.read_text(encoding="utf-8")
        o_fields, o_fm, o_body = split_frontmatter(old)
        o_fm = _set_field(o_fm, "updated", today)
        new = "---\n" + "\n".join(o_fm) + "\n---\n" + o_body.rstrip() + "\n\n" + "\n".join(parts)
        existing.write_text(new.rstrip() + "\n", encoding="utf-8")
        return existing

    title = _unquote(fields.get("title", "")) or "video"
    day = (_unquote(fields.get("created", "")) or today)[:10]
    slug = slugify(title, day)
    dest = vault / INBOX / slug
    n = 2
    while dest.exists():  # a different video with the same title on the same day
        dest = vault / INBOX / f"{slug}-{n}"
        n += 1
    dest.mkdir(parents=True)

    hero_names: list[str] = []
    for i, name in enumerate(_list_field(fields.get("hero_frames", ""))[:MAX_HERO], start=1):
        src = _find_frame(report, name, body)
        if src is None:
            print(f"[vault] hero frame not found, skipped: {name}", file=sys.stderr)
            continue
        hero_names.append(_copy_hero(src, dest / f"hero-{i:02d}"))

    fm_lines = _set_field(fm_lines, "hero_frames", "[" + ", ".join(hero_names) + "]")
    fm_lines = _set_field(fm_lines, "updated", today)
    body = _drop_section(body, "All frames").rstrip()
    if hero_names:
        body += "\n\n## Hero frames\n\n" + "\n".join(f"![[{h}]]" for h in hero_names)
    note = dest / f"{dest.name}.md"
    note.write_text("---\n" + "\n".join(fm_lines) + "\n---\n" + body.lstrip("\n") + "\n",
                    encoding="utf-8")
    return note


def _show(p: Path) -> str:
    try:
        return p.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(p)


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("where", "find", "stage"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    cmd, rest = argv[0], argv[1:]
    v = vault_dir()
    if cmd == "where":
        inside = _inside_repo(v)
        state = ("git-ignored" if is_git_ignored(v) else "NOT git-ignored") if inside else "outside the repo"
        print(f"{_show(v)} ({state}; exists: {v.is_dir()})")
        return 0 if (not inside or is_git_ignored(v)) else 1
    if not rest:
        print(f"usage: vault.py {cmd} <{'url-or-id' if cmd == 'find' else 'report.md'}>", file=sys.stderr)
        return 2
    if cmd == "find":
        hit = find(rest[0], v)
        if hit is None:
            print("no note yet")
            return 1
        print(_show(hit))
        return 0
    note = stage(Path(rest[0]).expanduser().resolve(), v)
    print(_show(note))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
