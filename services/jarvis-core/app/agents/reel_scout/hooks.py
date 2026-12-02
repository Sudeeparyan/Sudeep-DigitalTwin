"""Hook Library SQLite/JSON store for Reel-Scout and Studio-Cam (SDT-JRV-012; doc 14 §7, R16/R20/R25).

Captures structural hook patterns, pacing notes, visual beats, and source tags extracted from
watched videos. Entries are strictly validated against the generated ``HookPattern`` Pydantic
contract (``packages/world-data/generated/py/hook_pattern.py``, R20) — structural patterns and
numbers only, NEVER copied footage, frames, or verbatim script quotes.

Privacy invariant (R16, R25):
- Individual Hook Library records are **owner-private** (derived from watch history) and require
  an authenticated owner ``Caller`` to read or export.
- Public telemetry (``public_stats()``) and Studio-Cam structural recommendations
  (``recommend_for_studio()``) return aggregate pattern distributions and pacing bands ONLY —
  zero video IDs, channel names, intents, notes, or watch-note paths.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import re
import sqlite3
import statistics
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

from ...core.owner import VISITOR, Caller
from ...core.settings import REPO_ROOT
from ...video.service import WatchResult

HOOK_LIBRARY_DB = "hook_library.sqlite3"
_HOOK_PATTERN_MODEL_PATH = (
    REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "hook_pattern.py"
)

HookPatternType = Literal[
    "question",
    "contrarian-claim",
    "in-medias-res",
    "demo-first",
    "bold-number",
    "story",
    "promise",
    "other",
]

VALID_HOOK_PATTERNS: frozenset[str] = frozenset({
    "question",
    "contrarian-claim",
    "in-medias-res",
    "demo-first",
    "bold-number",
    "story",
    "promise",
    "other",
})

# Default structural pacing band used by Studio-Cam when the library is empty.
DEFAULT_PACING_BAND: dict[str, float] = {
    "min_cuts_per_min": 10.0,
    "max_cuts_per_min": 28.0,
    "target_first_cut_s": 1.8,
}


class HookLibraryError(Exception):
    """Base error for Hook Library operations."""


class HookLibraryOwnerOnlyError(PermissionError, HookLibraryError):
    """Raised when a non-owner caller attempts to inspect private Hook Library entries."""


@lru_cache(maxsize=1)
def hook_pattern_model() -> type[Any]:
    """Load the generated Pydantic ``HookPattern`` contract (R20) without duplicating it."""
    mod_name = "sdt_generated_hook_pattern"
    if mod_name in sys.modules:
        return sys.modules[mod_name].HookPattern
    spec = importlib.util.spec_from_file_location(mod_name, _HOOK_PATTERN_MODEL_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"HookPattern model not found at {_HOOK_PATTERN_MODEL_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod.HookPattern


def _require_owner(caller: Caller | None) -> Caller:
    eff = VISITOR if caller is None else caller
    if not eff.owner:
        raise HookLibraryOwnerOnlyError(
            f"HookLibrary read/export requires an authenticated owner caller (got via={eff.via!r})"
        )
    return eff


def _normalize_entry_id(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (raw or "").lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:80].strip("-")
    if not slug:
        slug = "hook-" + hashlib.sha256((raw or "entry").encode("utf-8")).hexdigest()[:10]
    return slug


def _clean_tags(tags: Sequence[str] | None) -> list[str]:
    out: list[str] = []
    for raw in tags or ():
        norm = re.sub(r"[^a-z0-9_-]+", "-", str(raw).strip().lower()).strip("-")[:40]
        if norm and norm not in out:
            out.append(norm)
    return out[:20]


def _clean_visual_beats(beats: Sequence[str] | None) -> list[str]:
    out: list[str] = []
    for raw in beats or ():
        text = " ".join(str(raw).split()).strip()[:80]
        if text and text not in out:
            out.append(text)
    return out[:12]


def map_hook_pattern_label(
    raw_label: str | None,
    opening_text: str = "",
    *,
    cuts_in_hook: int = 0,
) -> HookPatternType:
    """Map watch-pipeline labels or opening transcript structure into a schema-valid ``HookPatternType``."""
    label = (raw_label or "").strip().lower()
    direct_map: dict[str, HookPatternType] = {
        "question": "question",
        "contrarian": "contrarian-claim",
        "contrarian-claim": "contrarian-claim",
        "in-medias-res": "in-medias-res",
        "fast-cut-cold-open": "in-medias-res",
        "demo-first": "demo-first",
        "bold-number": "bold-number",
        "story": "story",
        "promise": "promise",
        "other": "other",
    }
    if label in direct_map:
        return direct_map[label]

    text = " ".join((opening_text or "").split()).strip()
    lower = text.lower()
    if text:
        if "?" in text or re.match(r"^(why|how|what|have you|did you|ever wonder)\b", lower):
            return "question"
        if re.search(r"\b(stop|don't|never|wrong|myth|mistake|actually|lie)\b", lower):
            return "contrarian-claim"
        if re.search(r"\b(watch|look|here is|let me show|demo|running|live|built)\b", lower):
            return "demo-first"
        if re.search(r"\b\d+(?:\.\d+)?\s*(?:%|x|ms|s|k|m|million|billion|repos|models|days)\b", lower):
            return "bold-number"
        if re.search(r"\b(yesterday|last week|when i|story|started|ago)\b", lower):
            return "story"
        if re.search(r"\b(in this video|by the end|you will learn|how to|guide|step by step)\b", lower):
            return "promise"
    if cuts_in_hook >= 3:
        return "in-medias-res"
    return "other"


def _infer_pacing_notes(
    *,
    depth: str,
    cuts_per_minute: float | None,
    mean_shot_length: float | None,
    first_cut_s: float | None,
) -> str:
    if cuts_per_minute is None or cuts_per_minute <= 0:
        return f"{depth} capture (caption pacing only; no visual scene cuts measured)"
    if cuts_per_minute >= 24.0:
        tempo = "rapid-cut"
    elif cuts_per_minute >= 12.0:
        tempo = "brisk"
    elif cuts_per_minute >= 6.0:
        tempo = "steady"
    else:
        tempo = "deliberate"
    parts = [f"{tempo} pacing (~{cuts_per_minute:.1f} cuts/min"]
    if mean_shot_length is not None and mean_shot_length > 0:
        parts.append(f", mean shot {mean_shot_length:.2f}s")
    if first_cut_s is not None:
        parts.append(f", first cut at {first_cut_s:.2f}s")
    parts.append(")")
    return "".join(parts)[:240]


def _infer_visual_beats(
    *,
    pattern: HookPatternType,
    first_cut_s: float | None,
    cuts_per_minute: float | None,
    text_on_screen: bool | None,
    depth: str,
) -> list[str]:
    beats: list[str] = [f"opening:{pattern}"]
    if first_cut_s is not None and first_cut_s <= 2.0:
        beats.append("fast-first-cut-under-2s")
    elif first_cut_s is not None:
        beats.append("measured-opening-hold")
    if text_on_screen:
        beats.append("on-screen-headline-under-2s")
    if cuts_per_minute is not None and cuts_per_minute >= 15.0:
        beats.append("kinetic-cut-cadence")
    elif depth == "skim":
        beats.append("caption-structure-only")
    return beats


def _build_structural_note(
    *,
    pattern: HookPatternType,
    depth: str,
    first_cut_s: float | None,
    words_first_3s: int | None,
    cuts_per_minute: float | None,
) -> str:
    """Create a concise structural description (NO verbatim quotes from the source video)."""
    bits = [f"Opens with {pattern} structure ({depth})"]
    if first_cut_s is not None:
        bits.append(f"first cut {first_cut_s:.1f}s")
    if words_first_3s is not None:
        bits.append(f"{words_first_3s} words in first 3s")
    if cuts_per_minute is not None and cuts_per_minute > 0:
        bits.append(f"{cuts_per_minute:.1f} cuts/min")
    return "; ".join(bits)[:300]


def _strict_float_or_none(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    f = float(val)
    return round(f, 3) if f >= 0.0 else 0.0


def _strict_int_or_none(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    i = int(round(float(val)))
    return max(0, i)


def _strict_bool_or_none(val: Any) -> bool | None:
    if val is None:
        return None
    return bool(val)


@dataclass(frozen=True)
class HookEntry:
    """One validated Hook Library entry + owner-private structural pacing/beat annotations."""

    id: str
    pattern: HookPatternType
    video_id: str
    channel: str
    intent: str
    first_cut_s: float | None
    words_first_3s: int | None
    cuts_per_minute: float | None
    mean_shot_length: float | None
    text_on_screen: bool | None
    note: str
    source_note: str
    created: str
    pacing_notes: str = ""
    visual_beats: tuple[str, ...] = field(default_factory=tuple)
    source_tags: tuple[str, ...] = field(default_factory=tuple)
    depth: str = "skim"

    def to_contract_dict(self) -> dict[str, Any]:
        """Return the exact ``hook-pattern.schema.json`` shape (passes ``HookPattern`` strict validation)."""
        return {
            "id": self.id,
            "pattern": self.pattern,
            "video_id": self.video_id,
            "channel": self.channel,
            "intent": self.intent,
            "first_cut_s": self.first_cut_s,
            "words_first_3s": self.words_first_3s,
            "cuts_per_minute": self.cuts_per_minute,
            "mean_shot_length": self.mean_shot_length,
            "text_on_screen": self.text_on_screen,
            "note": self.note,
            "source_note": self.source_note,
            "created": self.created,
        }

    def to_dict(self) -> dict[str, Any]:
        data = self.to_contract_dict()
        data.update({
            "pacing_notes": self.pacing_notes,
            "visual_beats": list(self.visual_beats),
            "source_tags": list(self.source_tags),
            "depth": self.depth,
        })
        return data


def build_hook_entry_from_watch(
    watch_result: WatchResult,
    *,
    opening_text: str = "",
    words_first_3s: int | None = None,
    text_on_screen: bool | None = None,
    source_tags: Sequence[str] = (),
    visual_beats: Sequence[str] | None = None,
    pacing_notes: str | None = None,
    note: str | None = None,
    created: str | None = None,
) -> HookEntry:
    """Derive a schema-validated :class:`HookEntry` from a :class:`WatchResult`."""
    fm = watch_result.frontmatter or {}
    hook = watch_result.hook or {}
    pacing = watch_result.pacing or {}

    raw_opening = opening_text or str(hook.get("opening_text") or "")
    cuts_in_hook = int(hook.get("cuts_in_hook") or 0)
    pattern = map_hook_pattern_label(
        hook.get("hook_pattern"),
        raw_opening,
        cuts_in_hook=cuts_in_hook,
    )

    first_cut_s = _strict_float_or_none(hook.get("first_cut_s"))
    if words_first_3s is not None:
        w3 = _strict_int_or_none(words_first_3s)
    elif hook.get("words_per_sec") is not None:
        w3 = _strict_int_or_none(float(hook["words_per_sec"]) * 3.0)
    elif raw_opening:
        opening_words = re.findall(r"\b\w+(?:'\w+)?\b", raw_opening)
        w3 = min(len(opening_words), 18)
    else:
        w3 = None

    cpm = _strict_float_or_none(pacing.get("cuts_per_minute"))
    if cpm == 0.0 and int(pacing.get("shot_count") or 0) == 0:
        cpm = None
    mean_shot = _strict_float_or_none(pacing.get("mean_shot_length"))
    if mean_shot == 0.0 and int(pacing.get("shot_count") or 0) == 0:
        mean_shot = None

    day = (created or str(fm.get("created") or "")).strip()
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        day = datetime.now(timezone.utc).date().isoformat()

    channel = str(fm.get("channel") or "").strip()[:200]
    intent = str(fm.get("intent") or "(none)").strip()[:500]
    fm_tags = list(fm.get("tags") or [])
    merged_tags = _clean_tags([*fm_tags, *source_tags])

    entry_id = _normalize_entry_id(f"hook-{watch_result.video_id}-{day}")
    struct_note = (note or _build_structural_note(
        pattern=pattern,
        depth=watch_result.depth,
        first_cut_s=first_cut_s,
        words_first_3s=w3,
        cuts_per_minute=cpm,
    )).strip()[:300]

    p_notes = (
        pacing_notes
        if pacing_notes is not None
        else _infer_pacing_notes(
            depth=watch_result.depth,
            cuts_per_minute=cpm,
            mean_shot_length=mean_shot,
            first_cut_s=first_cut_s,
        )
    )
    beats = _clean_visual_beats(
        visual_beats
        if visual_beats is not None
        else _infer_visual_beats(
            pattern=pattern,
            first_cut_s=first_cut_s,
            cuts_per_minute=cpm,
            text_on_screen=_strict_bool_or_none(text_on_screen),
            depth=watch_result.depth,
        )
    )

    entry = HookEntry(
        id=entry_id,
        pattern=pattern,
        video_id=watch_result.video_id,
        channel=channel,
        intent=intent,
        first_cut_s=first_cut_s,
        words_first_3s=w3,
        cuts_per_minute=cpm,
        mean_shot_length=mean_shot,
        text_on_screen=_strict_bool_or_none(text_on_screen),
        note=struct_note,
        source_note=watch_result.note_path,
        created=day,
        pacing_notes=p_notes,
        visual_beats=tuple(beats),
        source_tags=tuple(merged_tags),
        depth=watch_result.depth,
    )
    hook_pattern_model().model_validate(entry.to_contract_dict())
    return entry


class HookLibrary:
    """Owner-private SQLite store of validated ``HookPattern`` entries with sanitized public stats."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS hook_patterns (
                    id TEXT PRIMARY KEY,
                    pattern TEXT NOT NULL,
                    video_id TEXT NOT NULL UNIQUE,
                    channel TEXT NOT NULL DEFAULT '',
                    intent TEXT NOT NULL DEFAULT '',
                    first_cut_s REAL,
                    words_first_3s INTEGER,
                    cuts_per_minute REAL,
                    mean_shot_length REAL,
                    text_on_screen INTEGER,
                    note TEXT NOT NULL,
                    source_note TEXT NOT NULL,
                    created TEXT NOT NULL,
                    pacing_notes TEXT NOT NULL DEFAULT '',
                    visual_beats_json TEXT NOT NULL DEFAULT '[]',
                    source_tags_json TEXT NOT NULL DEFAULT '[]',
                    depth TEXT NOT NULL DEFAULT 'skim'
                )
                """
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_hook_patterns_pattern ON hook_patterns (pattern)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_hook_patterns_created ON hook_patterns (created DESC)"
            )

    @contextlib.contextmanager
    def _db(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _row_to_entry(row: sqlite3.Row) -> HookEntry:
        tos_raw = row["text_on_screen"]
        tos = None if tos_raw is None else bool(int(tos_raw))
        beats = tuple(json.loads(row["visual_beats_json"] or "[]"))
        tags = tuple(json.loads(row["source_tags_json"] or "[]"))
        return HookEntry(
            id=str(row["id"]),
            pattern=row["pattern"],
            video_id=str(row["video_id"]),
            channel=str(row["channel"]),
            intent=str(row["intent"]),
            first_cut_s=_strict_float_or_none(row["first_cut_s"]),
            words_first_3s=_strict_int_or_none(row["words_first_3s"]),
            cuts_per_minute=_strict_float_or_none(row["cuts_per_minute"]),
            mean_shot_length=_strict_float_or_none(row["mean_shot_length"]),
            text_on_screen=tos,
            note=str(row["note"]),
            source_note=str(row["source_note"]),
            created=str(row["created"]),
            pacing_notes=str(row["pacing_notes"] or ""),
            visual_beats=beats,
            source_tags=tags,
            depth=str(row["depth"] or "skim"),
        )

    def upsert(self, entry: HookEntry) -> HookEntry:
        """Validate ``entry`` against ``HookPattern`` (R20) and upsert keyed by ``video_id``."""
        hook_pattern_model().model_validate(entry.to_contract_dict())
        tos_val = None if entry.text_on_screen is None else (1 if entry.text_on_screen else 0)
        with self._db() as db:
            existing = db.execute(
                "SELECT id FROM hook_patterns WHERE video_id = ?",
                (entry.video_id,),
            ).fetchone()
            target_id = str(existing["id"]) if existing is not None else entry.id
            persisted = HookEntry(
                id=target_id,
                pattern=entry.pattern,
                video_id=entry.video_id,
                channel=entry.channel,
                intent=entry.intent,
                first_cut_s=entry.first_cut_s,
                words_first_3s=entry.words_first_3s,
                cuts_per_minute=entry.cuts_per_minute,
                mean_shot_length=entry.mean_shot_length,
                text_on_screen=entry.text_on_screen,
                note=entry.note,
                source_note=entry.source_note,
                created=entry.created,
                pacing_notes=entry.pacing_notes,
                visual_beats=entry.visual_beats,
                source_tags=entry.source_tags,
                depth=entry.depth,
            )
            hook_pattern_model().model_validate(persisted.to_contract_dict())
            db.execute(
                """
                INSERT INTO hook_patterns (
                    id, pattern, video_id, channel, intent,
                    first_cut_s, words_first_3s, cuts_per_minute, mean_shot_length, text_on_screen,
                    note, source_note, created, pacing_notes, visual_beats_json, source_tags_json, depth
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(video_id) DO UPDATE SET
                    pattern = excluded.pattern,
                    channel = excluded.channel,
                    intent = excluded.intent,
                    first_cut_s = COALESCE(excluded.first_cut_s, hook_patterns.first_cut_s),
                    words_first_3s = COALESCE(excluded.words_first_3s, hook_patterns.words_first_3s),
                    cuts_per_minute = COALESCE(excluded.cuts_per_minute, hook_patterns.cuts_per_minute),
                    mean_shot_length = COALESCE(excluded.mean_shot_length, hook_patterns.mean_shot_length),
                    text_on_screen = COALESCE(excluded.text_on_screen, hook_patterns.text_on_screen),
                    note = excluded.note,
                    source_note = excluded.source_note,
                    pacing_notes = excluded.pacing_notes,
                    visual_beats_json = excluded.visual_beats_json,
                    source_tags_json = excluded.source_tags_json,
                    depth = excluded.depth
                """,
                (
                    persisted.id,
                    persisted.pattern,
                    persisted.video_id,
                    persisted.channel,
                    persisted.intent,
                    persisted.first_cut_s,
                    persisted.words_first_3s,
                    persisted.cuts_per_minute,
                    persisted.mean_shot_length,
                    tos_val,
                    persisted.note,
                    persisted.source_note,
                    persisted.created,
                    persisted.pacing_notes,
                    json.dumps(list(persisted.visual_beats), ensure_ascii=False),
                    json.dumps(list(persisted.source_tags), ensure_ascii=False),
                    persisted.depth,
                ),
            )
            row = db.execute("SELECT * FROM hook_patterns WHERE video_id = ?", (entry.video_id,)).fetchone()
        assert row is not None
        return self._row_to_entry(row)

    def record_from_watch(
        self,
        watch_result: WatchResult,
        *,
        opening_text: str = "",
        words_first_3s: int | None = None,
        text_on_screen: bool | None = None,
        source_tags: Sequence[str] = (),
        visual_beats: Sequence[str] | None = None,
        pacing_notes: str | None = None,
        note: str | None = None,
        created: str | None = None,
    ) -> HookEntry:
        """Extract a structural ``HookEntry`` from a ``WatchResult`` and persist it."""
        entry = build_hook_entry_from_watch(
            watch_result,
            opening_text=opening_text,
            words_first_3s=words_first_3s,
            text_on_screen=text_on_screen,
            source_tags=source_tags,
            visual_beats=visual_beats,
            pacing_notes=pacing_notes,
            note=note,
            created=created,
        )
        return self.upsert(entry)

    def get(self, entry_id: str, *, caller: Caller = VISITOR) -> HookEntry | None:
        """Fetch one private Hook Library entry by ID (owner only)."""
        _require_owner(caller)
        with self._db() as db:
            row = db.execute("SELECT * FROM hook_patterns WHERE id = ?", (entry_id,)).fetchone()
        return self._row_to_entry(row) if row is not None else None

    def get_by_video_id(self, video_id: str, *, caller: Caller = VISITOR) -> HookEntry | None:
        """Fetch one private Hook Library entry by ``video_id`` (owner only)."""
        _require_owner(caller)
        with self._db() as db:
            row = db.execute("SELECT * FROM hook_patterns WHERE video_id = ?", (video_id,)).fetchone()
        return self._row_to_entry(row) if row is not None else None

    def list_entries(
        self,
        *,
        caller: Caller = VISITOR,
        pattern: str | None = None,
        tag: str | None = None,
        limit: int = 100,
    ) -> list[HookEntry]:
        """List owner-private Hook Library entries with optional pattern or tag filter."""
        _require_owner(caller)
        if pattern is not None and pattern not in VALID_HOOK_PATTERNS:
            raise HookLibraryError(f"unknown hook pattern {pattern!r}")
        lim = max(1, min(int(limit), 500))
        with self._db() as db:
            if pattern is not None:
                rows = db.execute(
                    "SELECT * FROM hook_patterns WHERE pattern = ? ORDER BY created DESC, rowid DESC LIMIT ?",
                    (pattern, lim),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM hook_patterns ORDER BY created DESC, rowid DESC LIMIT ?",
                    (lim,),
                ).fetchall()
        entries = [self._row_to_entry(r) for r in rows]
        if tag:
            norm_tag = tag.strip().lower()
            entries = [e for e in entries if norm_tag in e.source_tags]
        return entries

    def export_json(self, output_path: Path, *, caller: Caller = VISITOR) -> Path:
        """Export owner-private Hook Library entries to JSON (owner only)."""
        _require_owner(caller)
        entries = self.list_entries(caller=caller, limit=500)
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "sdt.hook-library/1",
            "visibility": "owner",
            "count": len(entries),
            "entries": [e.to_dict() for e in entries],
        }
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return target

    def public_stats(self) -> dict[str, Any]:
        """Return sanitized aggregate structural statistics ONLY (safe for public telemetry).

        NEVER exposes video IDs, channel names, intents, notes, or vault note paths.
        """
        with self._db() as db:
            rows = db.execute(
                "SELECT pattern, first_cut_s, words_first_3s, cuts_per_minute, mean_shot_length FROM hook_patterns"
            ).fetchall()

        dist: dict[str, int] = {}
        first_cuts: list[float] = []
        w3_list: list[int] = []
        cpm_list: list[float] = []
        shot_list: list[float] = []

        for row in rows:
            pat = str(row["pattern"])
            dist[pat] = dist.get(pat, 0) + 1
            if row["first_cut_s"] is not None:
                first_cuts.append(float(row["first_cut_s"]))
            if row["words_first_3s"] is not None:
                w3_list.append(int(row["words_first_3s"]))
            if row["cuts_per_minute"] is not None and float(row["cuts_per_minute"]) > 0:
                cpm_list.append(float(row["cuts_per_minute"]))
            if row["mean_shot_length"] is not None and float(row["mean_shot_length"]) > 0:
                shot_list.append(float(row["mean_shot_length"]))

        if cpm_list:
            med_cpm = round(float(statistics.median(cpm_list)), 2)
            band_min = round(max(6.0, med_cpm * 0.7), 2)
            band_max = round(min(45.0, max(band_min + 6.0, med_cpm * 1.35)), 2)
        else:
            med_cpm = None
            band_min = DEFAULT_PACING_BAND["min_cuts_per_min"]
            band_max = DEFAULT_PACING_BAND["max_cuts_per_min"]

        med_first_cut = round(float(statistics.median(first_cuts)), 2) if first_cuts else None
        target_first_cut = (
            min(2.0, max(0.5, med_first_cut))
            if med_first_cut is not None
            else DEFAULT_PACING_BAND["target_first_cut_s"]
        )

        return {
            "audience": "public",
            "total_patterns": len(rows),
            "pattern_distribution": dict(sorted(dist.items())),
            "median_first_cut_s": med_first_cut,
            "median_words_first_3s": int(round(statistics.median(w3_list))) if w3_list else None,
            "median_cuts_per_minute": med_cpm,
            "median_mean_shot_length_s": round(float(statistics.median(shot_list)), 2) if shot_list else None,
            "recommended_pacing_band": {
                "min_cuts_per_min": band_min,
                "max_cuts_per_min": band_max,
                "target_first_cut_s": round(target_first_cut, 2),
            },
        }

    def recommend_for_studio(
        self,
        *,
        preferred_patterns: Sequence[HookPatternType] = (
            "demo-first",
            "bold-number",
            "question",
            "in-medias-res",
            "promise",
        ),
        tag: str | None = None,
    ) -> dict[str, Any]:
        """Return a sanitized structural blueprint for Studio-Cam ``brag-plan.md``.

        Uses ONLY aggregate counts, pacing numbers, and generic beat tags — never copies
        private video titles, channel names, or watch history into public trailer plans.
        """
        stats = self.public_stats()
        dist: Mapping[str, int] = stats["pattern_distribution"]

        # Optional tag-scoped pattern frequency (counts only, no private metadata).
        tag_counts: dict[str, int] = {}
        beat_counts: dict[str, int] = {}
        with self._db() as db:
            rows = db.execute("SELECT pattern, visual_beats_json, source_tags_json FROM hook_patterns").fetchall()
        norm_tag = tag.strip().lower() if tag else None
        for row in rows:
            tags = [str(t).lower() for t in json.loads(row["source_tags_json"] or "[]")]
            if norm_tag and norm_tag not in tags:
                continue
            pat = str(row["pattern"])
            tag_counts[pat] = tag_counts.get(pat, 0) + 1
            for beat in json.loads(row["visual_beats_json"] or "[]"):
                b = str(beat)
                beat_counts[b] = beat_counts.get(b, 0) + 1

        effective_dist = tag_counts if tag_counts else dict(dist)

        chosen_pattern: HookPatternType = "demo-first"
        best_count = -1
        for pat in preferred_patterns:
            cnt = int(effective_dist.get(pat, 0))
            if cnt > best_count:
                best_count = cnt
                chosen_pattern = pat
        if best_count <= 0 and effective_dist:
            top_pat = sorted(effective_dist.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            if top_pat in VALID_HOOK_PATTERNS:
                chosen_pattern = top_pat  # type: ignore[assignment]

        top_beats = [
            b for b, _ in sorted(beat_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        ] or [f"opening:{chosen_pattern}", "fast-first-cut-under-2s", "on-screen-headline-under-2s"]

        pacing_band = stats["recommended_pacing_band"]
        sample_size = sum(effective_dist.values())
        rationale = (
            f"Selected '{chosen_pattern}' hook pattern from {sample_size} Hook Library structural "
            f"sample(s); target first beat <= {pacing_band['target_first_cut_s']}s and "
            f"{pacing_band['min_cuts_per_min']}-{pacing_band['max_cuts_per_min']} cuts/min."
            if sample_size > 0
            else (
                f"Default '{chosen_pattern}' hook pattern (Hook Library empty); target first beat "
                f"<= {pacing_band['target_first_cut_s']}s and "
                f"{pacing_band['min_cuts_per_min']}-{pacing_band['max_cuts_per_min']} cuts/min."
            )
        )
        return {
            "pattern": chosen_pattern,
            "target_first_cut_s": pacing_band["target_first_cut_s"],
            "pacing_band": {
                "min_cuts_per_min": pacing_band["min_cuts_per_min"],
                "max_cuts_per_min": pacing_band["max_cuts_per_min"],
            },
            "visual_beats": top_beats,
            "sample_size": sample_size,
            "rationale": rationale,
        }
