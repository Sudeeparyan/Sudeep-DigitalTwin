"""Read SecondBrain notes with the vendored SecondBrain engine, and decide who may see each one (SDT-JRV-002).

The parsing (front matter, ``[[wiki-links]]``, titles, note types, tags) is the vendored
``vendor/SecondBrain/scripts/brain.py`` (F-01), loaded as a module and never edited. Its ``Note`` class finds the vault
from its own file location, so we call its pure helpers and its property functions directly instead.

Visibility (R16, R25): a note is **public** only when its front matter says ``visibility: public`` *and* it is not in
the inbox, ``daily/`` or ``people/``. Everything else (watch notes in the inbox included) is owner-only. A note whose
front matter cannot be read is owner-only too: the rule fails closed.
"""
from __future__ import annotations

import hashlib
import importlib.util
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import ModuleType, SimpleNamespace

from ..core.settings import REPO_ROOT

BRAIN_PY = REPO_ROOT / "vendor" / "SecondBrain" / "scripts" / "brain.py"
INBOX = "00-inbox"
PRIVATE_FOLDERS = frozenset({INBOX, "daily", "people"})  # never public, whatever a note says
PUBLIC, OWNER = "public", "owner"


@lru_cache(maxsize=1)
def brain() -> ModuleType:
    """The vendored SecondBrain engine, as a module (stdlib only)."""
    spec = importlib.util.spec_from_file_location("sdt_vendor_secondbrain_brain", BRAIN_PY)
    if spec is None or spec.loader is None:
        raise ImportError(f"SecondBrain engine not found at {BRAIN_PY}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def note_folders() -> tuple[str, ...]:
    return tuple(brain().NOTE_DIRS)


def is_note_file(rel_parts: tuple[str, ...]) -> bool:
    """A Markdown note in one of SecondBrain's note folders; no hidden parts, no structure files."""
    b = brain()
    return (len(rel_parts) >= 2 and rel_parts[0] in b.NOTE_DIRS and rel_parts[-1].endswith(".md")
            and rel_parts[-1] not in b.SKIP_NAMES and not any(p.startswith(".") for p in rel_parts))


def visibility_of(folder: str, meta: dict) -> str:
    if folder in PRIVATE_FOLDERS:
        return OWNER
    value = meta.get("visibility")
    return PUBLIC if isinstance(value, str) and value.strip().lower() == PUBLIC else OWNER


@dataclass(frozen=True)
class VaultNote:
    rel: str                  # vault-relative path with forward slashes, e.g. "01-projects/lighthouse-app.md"
    folder: str
    slug: str
    title: str
    type: str
    tags: tuple[str, ...]
    links: tuple[str, ...]    # wiki-link targets, as SecondBrain normalises them (slugs)
    body: str
    created: str
    visibility: str
    digest: str               # sha256 of the file's bytes: a changed file is re-indexed


def read_note(root: Path, path: Path) -> VaultNote:
    b = brain()
    data = path.read_bytes()
    raw = data.decode("utf-8", errors="replace")
    rel = path.relative_to(root).as_posix()
    folder = rel.split("/", 1)[0]
    try:
        meta = b.parse_frontmatter(raw)
    except Exception:  # noqa: BLE001 - malformed front matter: index the text, keep it owner-only
        meta = {}
    body = b.FRONTMATTER_RE.sub("", raw, count=1).strip()
    # brain.Note's properties only read these attributes, so they run without the vault-root global
    view = SimpleNamespace(meta=meta, body=body, slug=path.stem, folder=folder)
    tags = tuple(str(t) for t in b.Note.tags.fget(view) if str(t).strip())
    return VaultNote(
        rel=rel, folder=folder, slug=path.stem, title=str(b.Note.title.fget(view)), type=str(b.Note.type.fget(view)),
        tags=tags, links=tuple(dict.fromkeys(b.normalize_slug(m) for m in b.WIKILINK_RE.findall(raw))), body=body,
        created=str(meta.get("created") or ""), visibility=visibility_of(folder, meta),
        digest=hashlib.sha256(data).hexdigest())
