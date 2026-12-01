"""Structured cross-agent lessons store under ``_board/lessons/`` (SDT-OPS-007).

Records short factual lessons learned after task failure, retry, review fix, or merge.
Deduplicates deterministically by ``(task_id, slug)`` and enforces R16 privacy hygiene
so local paths, secrets, emails, and private vault names never enter the lessons store.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

SCHEMA_VERSION = "sdt.lesson/1"
VALID_EVENTS = frozenset({"failure", "retry", "merge", "review_fix", "seed"})
DEFAULT_MAX_ENTRIES = 200
DEFAULT_MAX_AGE_DAYS = 180
MAX_TEXT_LEN = 240

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_FORBIDDEN_SEGMENT_RE = re.compile(
    "|".join(
        (
            "".join(("private", "_", "vault")),
            "".join(("private", "_", "inputs")),
            "".join(("example", "_", "code")),
            "".join(("00", "-", "inbox")),
            "".join(("_desks", r"[\\/]")),
            "".join(("_backup", r"[\\/]")),
        )
    ),
    re.I,
)
_PRIVACY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "local-windows-path",
        re.compile(r"[A-Za-z]:(?:\\+|/)(?:Users|Documents and Settings|Desktop|Documents|Downloads)(?:\\+|/)", re.I),
    ),
    (
        "local-unix-path",
        re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/(?:Desktop|Documents|Downloads|\.ssh|\.config|\.claude|\.aws)"),
    ),
    ("private-path", _FORBIDDEN_SEGMENT_RE),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,24}")),
    ("api-key", re.compile(r"(?:sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35}|gh[pousr]_[A-Za-z0-9]{36,}|AKIA[0-9A-Z]{16})")),
)


class LessonPrivacyError(ValueError):
    """Raised when a lesson contains local paths, emails, or secret shapes (R16)."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def normalize_slug(text: str) -> str:
    """Normalize a free-form title or key into lowercase ASCII kebab-case."""
    cleaned = _SLUG_RE.sub("-", text.strip().lower()).strip("-")
    if not cleaned:
        raise ValueError("lesson slug must contain at least one alphanumeric character")
    return cleaned[:80]


def _clean_line(text: str) -> str:
    return " ".join(text.split())[:MAX_TEXT_LEN]


def _assert_privacy_safe(*texts: str) -> None:
    for text in texts:
        for rule, pattern in _PRIVACY_PATTERNS:
            if pattern.search(text):
                raise LessonPrivacyError(
                    f"Refusing to record lesson violating R16 privacy rule '{rule}'"
                )


@dataclass
class Lesson:
    task_id: str
    slug: str
    agent: str
    event: str
    summary: str
    rule: str
    tags: list[str] = field(default_factory=list)
    recorded_at: str = ""
    updated_at: str = ""
    occurrences: int = 1
    schema: str = SCHEMA_VERSION

    @property
    def dedupe_key(self) -> tuple[str, str]:
        return (self.task_id.strip().upper(), normalize_slug(self.slug))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Lesson:
        return cls(
            task_id=str(data["task_id"]).strip().upper(),
            slug=normalize_slug(str(data["slug"])),
            agent=str(data.get("agent", "all")).strip().lower(),
            event=str(data.get("event", "failure")).strip().lower(),
            summary=_clean_line(str(data["summary"])),
            rule=_clean_line(str(data["rule"])),
            tags=sorted({normalize_slug(str(t)) for t in (data.get("tags") or []) if str(t).strip()}),
            recorded_at=str(data.get("recorded_at") or ""),
            updated_at=str(data.get("updated_at") or data.get("recorded_at") or ""),
            occurrences=max(1, int(data.get("occurrences", 1))),
            schema=str(data.get("schema", SCHEMA_VERSION)),
        )


def _atomic_write_lines(path: Path, lines: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{time.monotonic_ns()}.tmp")
    content = "".join(f"{line}\n" for line in lines)
    tmp.write_text(content, encoding="utf-8", newline="\n")
    for _ in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05)
    tmp.unlink(missing_ok=True)
    raise PermissionError(f"Could not atomically write {path.name}")


class LessonStore:
    """Reader/writer for ``_board/lessons/entries.jsonl`` and ``_board/lessons/<agent>.md``."""

    def __init__(self, lessons_dir: Path, filename: str = "entries.jsonl") -> None:
        self.lessons_dir = Path(lessons_dir)
        self.entries_path = self.lessons_dir / filename

    def load_all(self) -> list[Lesson]:
        if not self.entries_path.exists():
            return []
        lessons: list[Lesson] = []
        seen: dict[tuple[str, str], int] = {}
        for line in self.entries_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw = json.loads(stripped)
                lesson = Lesson.from_dict(raw)
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                continue
            key = lesson.dedupe_key
            if key in seen:
                lessons[seen[key]] = lesson
            else:
                seen[key] = len(lessons)
                lessons.append(lesson)
        return lessons

    def _save_all(self, lessons: Sequence[Lesson]) -> None:
        lines = [
            json.dumps(lesson.to_dict(), sort_keys=True, ensure_ascii=False)
            for lesson in lessons
        ]
        _atomic_write_lines(self.entries_path, lines)

    def record(
        self,
        *,
        task_id: str,
        slug: str,
        agent: str,
        event: str,
        summary: str,
        rule: str,
        tags: Iterable[str] = (),
        now: datetime | None = None,
        update_existing: bool = True,
    ) -> tuple[Lesson, bool]:
        """Record a lesson deduplicated by ``(task_id, slug)``.

        Returns ``(lesson, created)`` where ``created`` is False when an existing
        ``(task_id, slug)`` entry was updated/incremented instead of duplicated.
        """
        norm_event = event.strip().lower()
        if norm_event not in VALID_EVENTS:
            raise ValueError(f"event must be one of {sorted(VALID_EVENTS)}, got {event!r}")

        norm_task = task_id.strip().upper()
        if not norm_task:
            raise ValueError("task_id must be non-empty")
        norm_slug = normalize_slug(slug)
        norm_agent = agent.strip().lower() or "all"
        clean_summary = _clean_line(summary)
        clean_rule = _clean_line(rule)
        if not clean_summary or not clean_rule:
            raise ValueError("summary and rule must be non-empty")

        _assert_privacy_safe(norm_task, norm_slug, clean_summary, clean_rule)

        norm_tags = sorted({normalize_slug(str(t)) for t in tags if str(t).strip()})
        ts = _format_iso(now or _utc_now())

        entries = self.load_all()
        target_key = (norm_task, norm_slug)
        for idx, existing in enumerate(entries):
            if existing.dedupe_key == target_key:
                existing.occurrences += 1
                existing.updated_at = ts
                if update_existing:
                    existing.summary = clean_summary
                    existing.rule = clean_rule
                    existing.event = norm_event
                    existing.tags = sorted(set(existing.tags) | set(norm_tags))
                entries[idx] = existing
                self._save_all(entries)
                return existing, False

        lesson = Lesson(
            task_id=norm_task,
            slug=norm_slug,
            agent=norm_agent,
            event=norm_event,
            summary=clean_summary,
            rule=clean_rule,
            tags=norm_tags,
            recorded_at=ts,
            updated_at=ts,
            occurrences=1,
        )
        entries.append(lesson)
        self._save_all(entries)
        return lesson, True

    def read_for_agent(
        self,
        agent: str,
        *,
        include_shared: bool = True,
        event: str | None = None,
        limit: int | None = None,
    ) -> list[Lesson]:
        target = agent.strip().lower()
        items = [
            lesson
            for lesson in self.load_all()
            if (lesson.agent == target or (include_shared and lesson.agent == "all"))
            and (event is None or lesson.event == event.strip().lower())
        ]
        # Most recently updated first, with deterministic tie-break on (task_id, slug).
        items.sort(key=lambda l: (l.updated_at, l.task_id, l.slug), reverse=True)
        return items[:limit] if limit is not None else items

    def read_agent_markdown(self, agent: str) -> str:
        path = self.lessons_dir / f"{agent.strip().lower()}.md"
        if not path.is_file():
            return ""
        return path.read_text(encoding="utf-8")

    def prune(
        self,
        *,
        now: datetime | None = None,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        max_age_days: int = DEFAULT_MAX_AGE_DAYS,
        keep_events: Sequence[str] = ("seed",),
    ) -> int:
        """Apply retention policy: drop expired non-seed entries and cap total size."""
        current = (now or _utc_now()).astimezone(timezone.utc)
        cutoff = current - timedelta(days=max_age_days)
        protected_events = {e.strip().lower() for e in keep_events}

        entries = self.load_all()
        kept_protected: list[Lesson] = []
        kept_regular: list[Lesson] = []

        for lesson in entries:
            if lesson.event in protected_events:
                kept_protected.append(lesson)
                continue
            updated = _parse_iso(lesson.updated_at) or _parse_iso(lesson.recorded_at)
            if updated is not None and updated < cutoff:
                continue
            kept_regular.append(lesson)

        # Keep most recently updated regular entries up to remaining budget.
        kept_regular.sort(key=lambda l: (l.updated_at, l.task_id, l.slug), reverse=True)
        budget = max(0, max_entries - len(kept_protected))
        final = kept_protected + kept_regular[:budget]
        removed = len(entries) - len(final)
        if removed > 0:
            self._save_all(final)
        return removed
