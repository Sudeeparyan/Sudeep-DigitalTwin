"""The owner's SecondBrain vault on disk: where it may live, which files are notes, and capture (SDT-JRV-002).

Capture follows SecondBrain's own ``capture`` skill: one file per thought, ``00-inbox/YYYY-MM-DD-HHMM-<slug>.md``,
the owner's words kept as they were, filing left to the librarian. Files are written atomically, so the watcher never
indexes half a note.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ..core.settings import REPO_ROOT
from .notes import INBOX, VaultNote, is_note_file, note_folders, read_note

TAG = r"^[a-z0-9][a-z0-9_-]{0,31}$"
_TAG_RE = re.compile(TAG)


class VaultError(ValueError):
    """The vault is somewhere unsafe, or a capture is malformed; the message says which."""


def _git_ignores(path: Path) -> bool:
    git = shutil.which("git")
    if not git:
        return False
    probe = path / "sdt-ignore-probe.md"
    try:
        r = subprocess.run([git, "-C", str(REPO_ROOT), "check-ignore", "-q", "--", str(probe)],
                           capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def check_location(root: Path) -> Path:
    """A vault inside this public repository must be one git ignores (R16); outside it, anywhere is fine."""
    root = root.resolve()
    if (root == REPO_ROOT or REPO_ROOT in root.parents) and not _git_ignores(root):
        raise VaultError(f"vault {root} is inside the repository and git does not ignore it; "
                         "keep notes in the git-ignored vault folder or outside the repository")
    return root


def slugify(text: str, limit: int = 48) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    slug = ""
    for w in words:
        nxt = f"{slug}-{w}" if slug else w
        if len(nxt) > limit:
            break
        slug = nxt
    return slug or "capture"


def clean_title(text: str, limit: int = 120) -> str:
    line = " ".join(text.split())  # one line, single spaces
    line = line.strip().strip("[]\"'").strip()
    return line[:limit].rstrip() or "Capture"


def check_tags(tags) -> list[str]:
    out = []
    for t in tags:
        if not isinstance(t, str) or not _TAG_RE.match(t):
            raise VaultError(f"tag {t!r}: use lowercase letters, digits, '-' or '_' (up to 32)")
        out.append(t)
    return list(dict.fromkeys(out))


class Vault:
    def __init__(self, root: Path, *, timezone: str = "Europe/Dublin") -> None:
        self.root = check_location(root)
        self.tz = ZoneInfo(timezone)

    # ------------------------------------------------------------------ reading
    def note_paths(self) -> list[Path]:
        paths: list[Path] = []
        for folder in note_folders():
            base = self.root / folder
            if not base.is_dir():
                continue
            for p in base.rglob("*.md"):
                if p.is_file() and is_note_file(p.relative_to(self.root).parts):
                    paths.append(p)
        return sorted(paths)

    def read(self, path: Path) -> VaultNote:
        return read_note(self.root, path)

    # ------------------------------------------------------------------ capture
    def write_new(self, folder_rel: str, stem: str, suffix: str, data: bytes) -> Path:
        """Write a new file atomically under a name that does not exist yet; returns its path."""
        folder = self.root / folder_rel
        folder.mkdir(parents=True, exist_ok=True)
        for n in range(1, 1000):
            target = folder / (f"{stem}{suffix}" if n == 1 else f"{stem}-{n}{suffix}")
            if target.exists():
                continue
            tmp = folder / f".{target.name}.tmp"
            tmp.write_bytes(data)
            try:
                os.link(tmp, target)  # fails if the name was taken meanwhile: no overwrite, ever
            except FileExistsError:
                continue
            except OSError:
                if target.exists():
                    continue
                os.replace(tmp, target)
                return target
            finally:
                if tmp.exists():
                    tmp.unlink()
            return target
        raise VaultError(f"could not find a free file name for {stem} in {folder_rel}")

    def capture(self, text: str, *, title: str | None = None, tags=(), source: str = "jarvis",
                extra: dict[str, str] | None = None, now: datetime | None = None) -> Path:
        text = text.strip()
        if not text:
            raise VaultError("nothing to capture")
        now = (now or datetime.now(self.tz)).astimezone(self.tz)
        heading = clean_title(title or text.splitlines()[0])
        tag_list = check_tags(tags)
        lines = ["---", f"title: {heading}", "type: capture", "status: active",
                 f"tags: [{', '.join(tag_list)}]", f"created: {now:%Y-%m-%d}", f"updated: {now:%Y-%m-%d}",
                 f"captured_at: {now.isoformat(timespec='seconds')}", f"source: {clean_title(source, 60)}"]
        for key, value in (extra or {}).items():
            lines.append(f"{key}: {clean_title(value, 200)}")
        lines += ["---", "", f"# {heading}", "", text, "", "<!-- triage: leave for `organize-inbox` to file into PARA -->",
                  ""]
        stem = f"{now:%Y-%m-%d-%H%M}-{slugify(heading)}"
        return self.write_new(INBOX, stem, ".md", "\n".join(lines).encode("utf-8"))
