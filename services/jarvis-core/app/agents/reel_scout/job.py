"""Reel-Scout 01:00 nightly skim job, queue processor, budget cap, and briefing digest (SDT-JRV-012).

Implements the Reel-Scout operator robot (doc 14 §6, AGENTS.md R16/R18/R25):
- Runs on the **01:00 Europe/Dublin** nightly skim schedule (before the 07:30/08:00 morning
  briefing), with an injected clock and fixture caption/transcript provider for 100% offline tests.
- Dequeues queued URLs from ``VideoMemoryService.queue`` in FIFO order.
- Re-validates every URL with ``validate_video_url`` (SSRF / private-IP / non-http(s) protection).
- Enforces per-day video count and token budgets cleanly: excess items remain ``queued`` for the
  next day without erroring or losing work.
- Runs local-first note extraction via ``app.video.service.VideoMemoryService``
  (``allow_cloud_whisper=False``, R25), writing owner-private watch notes into the owner vault
  inbox and updating ``HookLibrary``.
- Produces a concise owner-only morning briefing digest ("N videos skimmed overnight; M look
  worth a Watch").
"""
from __future__ import annotations

import contextlib
import json
import re
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime, time as dt_time, timezone
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Sequence
from zoneinfo import ZoneInfo

from ...core.owner import VISITOR, Caller
from ...video.service import (
    Depth,
    QueueItem,
    VideoMemoryService,
    WatchResult,
    validate_video_url,
)
from ...video.transcriber import parse_srt_text, parse_vtt_text
from .hooks import HOOK_LIBRARY_DB, HookEntry, HookLibrary

REEL_SCOUT_DB = "reel_scout.sqlite3"
DEFAULT_SCHEDULE_HOUR = 1
DEFAULT_SCHEDULE_MINUTE = 0
DEFAULT_DAILY_VIDEO_CAP = 10
DEFAULT_DAILY_TOKEN_CAP = 40_000
DEFAULT_CLOUD_USD_CAP = 0.0
ESTIMATED_BASE_TOKENS_PER_VIDEO = 1_500

# Keywords indicating visuals matter (slides, code, demo, architecture) -> suggest a deeper Watch.
_WORTH_WATCH_RE = re.compile(
    r"\b(code|slide|slides|demo|architecture|diagram|benchmark|walkthrough|terminal|live|visual|ui|shader|chart)\b",
    re.IGNORECASE,
)


class ReelScoutError(Exception):
    """Base error for Reel-Scout operations."""


class BlockedUrlError(ValueError, ReelScoutError):
    """Raised when a URL fails SSRF / scheme / private-network validation."""


@dataclass(frozen=True)
class CaptionFixture:
    """Offline caption/transcript payload returned by an injected fixture provider."""

    captions_text: str | None = None
    captions_path: Path | str | None = None
    captions_format: Literal["vtt", "srt"] = "vtt"
    title: str | None = None
    channel: str | None = None
    duration_s: float | None = None
    tags: tuple[str, ...] = ()
    text_on_screen: bool | None = None
    visual_beats: tuple[str, ...] = ()


CaptionProvider = Callable[[QueueItem], CaptionFixture | Mapping[str, Any] | None]


def _coerce_datetime(clock: Callable[[], datetime | float], zone: ZoneInfo) -> datetime:
    raw = clock()
    if isinstance(raw, datetime):
        dt = raw if raw.tzinfo is not None else raw.replace(tzinfo=timezone.utc)
        return dt.astimezone(zone)
    return datetime.fromtimestamp(float(raw), tz=timezone.utc).astimezone(zone)


def _to_zone(at: datetime, zone: ZoneInfo) -> datetime:
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return at.astimezone(zone)


def _estimate_skim_tokens(captions_text: str | None, segment_count: int = 0) -> int:
    if captions_text:
        words = len(re.findall(r"\S+", captions_text))
        # Rough deterministic token estimate (~1.35 tokens/word + summary prompt overhead).
        return max(ESTIMATED_BASE_TOKENS_PER_VIDEO, int(round(words * 1.35)) + 900)
    return ESTIMATED_BASE_TOKENS_PER_VIDEO + max(0, segment_count) * 45


def _extract_opening_from_captions(
    captions_text: str | None,
    captions_format: str = "vtt",
) -> tuple[str, int | None]:
    """Return opening transcript text (0-10s) and word count in the first 3 seconds."""
    if not captions_text:
        return "", None
    segs = (
        parse_srt_text(captions_text)
        if captions_format == "srt"
        else parse_vtt_text(captions_text)
    )
    if not segs:
        return "", None
    opening_segs = [s for s in segs if float(s.get("start", 0.0)) < 10.0]
    first_3s_segs = [s for s in segs if float(s.get("start", 0.0)) < 3.0]
    opening_text = " ".join(str(s.get("text", "")).strip() for s in opening_segs).strip()
    first_3s_text = " ".join(str(s.get("text", "")).strip() for s in first_3s_segs).strip()
    w3 = len(re.findall(r"\b\w+(?:'\w+)?\b", first_3s_text)) if first_3s_text else 0
    return opening_text, w3


def _looks_worth_watch(title: str, captions_text: str | None, segment_count: int) -> tuple[bool, str]:
    corpus = f"{title} {captions_text or ''}"
    hits = sorted({m.group(0).lower() for m in _WORTH_WATCH_RE.finditer(corpus)})
    if hits:
        return True, f"Visual cues mentioned ({', '.join(hits[:4])}); recommend Watch depth."
    if segment_count >= 12:
        return True, f"Dense transcript ({segment_count} segments); candidate for Watch depth."
    return False, "Captions cover key points cleanly at Skim depth."


@dataclass(frozen=True)
class SkimItemOutcome:
    queue_id: int
    video_id: str
    url: str
    status: Literal["done", "blocked", "failed", "deferred"]
    note_path: str = ""
    hook_id: str = ""
    hook_pattern: str = ""
    worth_watch: bool = False
    recommendation: str = ""
    estimated_tokens: int = 0
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "queue_id": self.queue_id,
            "video_id": self.video_id,
            "url": self.url,
            "status": self.status,
            "note_path": self.note_path,
            "hook_id": self.hook_id,
            "hook_pattern": self.hook_pattern,
            "worth_watch": self.worth_watch,
            "recommendation": self.recommendation,
            "estimated_tokens": self.estimated_tokens,
            "error": self.error,
        }


@dataclass(frozen=True)
class ReelScoutRunResult:
    day: str
    ran_at: str
    timezone: str
    scheduled: bool
    skipped_reason: str | None
    processed_count: int
    deferred_count: int
    blocked_count: int
    failed_count: int
    worth_watch_count: int
    halted_by_budget: bool
    briefing_summary: str
    outcomes: tuple[SkimItemOutcome, ...] = field(default_factory=tuple)
    budget: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "ran_at": self.ran_at,
            "timezone": self.timezone,
            "scheduled": self.scheduled,
            "skipped_reason": self.skipped_reason,
            "processed_count": self.processed_count,
            "deferred_count": self.deferred_count,
            "blocked_count": self.blocked_count,
            "failed_count": self.failed_count,
            "worth_watch_count": self.worth_watch_count,
            "halted_by_budget": self.halted_by_budget,
            "briefing_summary": self.briefing_summary,
            "outcomes": [o.to_dict() for o in self.outcomes],
            "budget": dict(self.budget),
        }


class ReelScoutJob:
    """Reel-Scout 01:00 nightly skim scheduler & video intake processor (doc 14 §6, R18/R25)."""

    agent_id = "reel_scout"
    telemetry_id = "reel-scout"
    robot_name = "Reel-Scout"

    def __init__(
        self,
        *,
        video_service: VideoMemoryService,
        hook_library: HookLibrary | None = None,
        state_db_path: Path | None = None,
        tz: str = "Europe/Dublin",
        clock: Callable[[], datetime | float] | None = None,
        schedule_hour: int = DEFAULT_SCHEDULE_HOUR,
        schedule_minute: int = DEFAULT_SCHEDULE_MINUTE,
        daily_video_cap: int = DEFAULT_DAILY_VIDEO_CAP,
        daily_token_cap: int = DEFAULT_DAILY_TOKEN_CAP,
        cloud_usd_cap: float = DEFAULT_CLOUD_USD_CAP,
        caption_provider: CaptionProvider | None = None,
    ) -> None:
        self.video_service = video_service
        home_dir = video_service.settings.home.resolve()
        self.hook_library = hook_library or HookLibrary(home_dir / HOOK_LIBRARY_DB)
        self.state_db_path = Path(state_db_path) if state_db_path is not None else (home_dir / REEL_SCOUT_DB)
        self.state_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.tz_name = tz
        self.zone = ZoneInfo(tz)
        self.clock: Callable[[], datetime | float] = clock or time.time
        self.schedule_time = dt_time(int(schedule_hour), int(schedule_minute))
        self.daily_video_cap = max(0, int(daily_video_cap))
        self.daily_token_cap = max(0, int(daily_token_cap))
        self.cloud_usd_cap = max(0.0, float(cloud_usd_cap))
        self.caption_provider = caption_provider
        self._state: Literal["idle", "working", "done", "paused"] = "idle"
        self._last_run_at: str | None = None
        self._init_db()

    def _init_db(self) -> None:
        with self._db() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS reel_scout_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    day TEXT NOT NULL,
                    videos INTEGER NOT NULL DEFAULT 0,
                    tokens INTEGER NOT NULL DEFAULT 0,
                    cloud_usd REAL NOT NULL DEFAULT 0.0,
                    video_id TEXT NOT NULL DEFAULT '',
                    ts TEXT NOT NULL
                )
                """
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_rs_usage_day ON reel_scout_usage (day)")
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS reel_scout_runs (
                    day TEXT PRIMARY KEY,
                    ran_at TEXT NOT NULL,
                    processed_count INTEGER NOT NULL,
                    deferred_count INTEGER NOT NULL,
                    blocked_count INTEGER NOT NULL,
                    failed_count INTEGER NOT NULL,
                    worth_watch_count INTEGER NOT NULL,
                    halted_by_budget INTEGER NOT NULL,
                    briefing_summary TEXT NOT NULL,
                    outcomes_json TEXT NOT NULL
                )
                """
            )

    @contextlib.contextmanager
    def _db(self):
        conn = sqlite3.connect(self.state_db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def now(self, at: datetime | None = None) -> datetime:
        return _to_zone(at, self.zone) if at is not None else _coerce_datetime(self.clock, self.zone)

    def enqueue_url(
        self,
        url: str,
        *,
        intent: str = "",
        depth: Depth = "skim",
        title: str = "",
        channel: str = "",
        caller: Caller = VISITOR,
    ) -> QueueItem:
        """Validate URL (SSRF protection) and enqueue for the 01:00 nightly skim (owner only)."""
        if not caller.owner:
            raise PermissionError("Reel-Scout URL capture is owner-only (R25)")
        try:
            safe_url = validate_video_url(url)
        except ValueError as exc:
            raise BlockedUrlError(str(exc)) from None
        return self.video_service.capture_url(
            safe_url,
            intent=intent,
            depth=depth,
            title=title,
            channel=channel,
            caller=caller,
        )

    def _usage_totals(self, day: str) -> tuple[int, int, float]:
        with self._db() as db:
            row = db.execute(
                """
                SELECT COALESCE(SUM(videos), 0), COALESCE(SUM(tokens), 0), COALESCE(SUM(cloud_usd), 0.0)
                FROM reel_scout_usage
                WHERE day = ?
                """,
                (day,),
            ).fetchone()
        return int(row[0]), int(row[1]), float(row[2])

    def _record_usage(self, day: str, *, videos: int, tokens: int, video_id: str, ts_iso: str) -> None:
        with self._db() as db:
            db.execute(
                """
                INSERT INTO reel_scout_usage (day, videos, tokens, cloud_usd, video_id, ts)
                VALUES (?, ?, ?, 0.0, ?, ?)
                """,
                (day, int(videos), int(tokens), video_id, ts_iso),
            )

    def budget_status(self, at: datetime | None = None) -> dict[str, Any]:
        local_now = self.now(at)
        day = local_now.date().isoformat()
        used_videos, used_tokens, used_usd = self._usage_totals(day)
        exhausted = (used_videos >= self.daily_video_cap) or (used_tokens >= self.daily_token_cap)
        return {
            "agent_id": self.agent_id,
            "day": day,
            "timezone": self.tz_name,
            "videos_used": used_videos,
            "daily_video_cap": self.daily_video_cap,
            "videos_remaining": max(0, self.daily_video_cap - used_videos),
            "tokens_used": used_tokens,
            "daily_token_cap": self.daily_token_cap,
            "tokens_remaining": max(0, self.daily_token_cap - used_tokens),
            "cloud_usd_used": round(used_usd, 6),
            "cloud_usd_cap": round(self.cloud_usd_cap, 6),
            "exhausted": exhausted,
        }

    def has_run_for_day(self, day: str) -> bool:
        with self._db() as db:
            row = db.execute("SELECT 1 FROM reel_scout_runs WHERE day = ?", (day,)).fetchone()
        return row is not None

    def is_due(self, at: datetime | None = None) -> bool:
        """True when local time >= 01:00 and the nightly skim has not run yet for today."""
        local_now = self.now(at)
        day = local_now.date().isoformat()
        return local_now.time() >= self.schedule_time and not self.has_run_for_day(day)

    def _resolve_caption_fixture(self, item: QueueItem) -> CaptionFixture:
        if self.caption_provider is None:
            return CaptionFixture()
        raw = self.caption_provider(item)
        if raw is None:
            return CaptionFixture()
        if isinstance(raw, CaptionFixture):
            return raw
        if isinstance(raw, Mapping):
            return CaptionFixture(
                captions_text=raw.get("captions_text"),
                captions_path=raw.get("captions_path"),
                captions_format=raw.get("captions_format", "vtt"),
                title=raw.get("title"),
                channel=raw.get("channel"),
                duration_s=raw.get("duration_s"),
                tags=tuple(raw.get("tags") or ()),
                text_on_screen=raw.get("text_on_screen"),
                visual_beats=tuple(raw.get("visual_beats") or ()),
            )
        raise ReelScoutError(f"unsupported caption fixture type: {type(raw).__name__}")

    def _queued_fifo(self, limit: int = 200) -> list[QueueItem]:
        """Return queued items in FIFO order (oldest captured URL processed first)."""
        items = self.video_service.queue.list(status="queued", limit=limit)
        return sorted(items, key=lambda it: it.id)

    def run_nightly_skim(
        self,
        *,
        at: datetime | None = None,
        force: bool = False,
        caller: Caller = Caller(owner=True, via="reel-scout-daemon"),
    ) -> ReelScoutRunResult:
        """Execute the 01:00 nightly skim job (idempotent per local day unless ``force=True``).

        - Blocks non-owner callers.
        - Enforces 01:00 schedule gate unless ``force=True``.
        - Re-validates every queued URL for SSRF/private-network safety.
        - Halts cleanly when daily video or token caps are reached, leaving remaining items ``queued``.
        - Never uploads audio to cloud Whisper (``allow_cloud_whisper=False``, R25).
        """
        if not caller.owner:
            raise PermissionError("Reel-Scout nightly skim is owner-only (R25)")

        local_now = self.now(at)
        day = local_now.date().isoformat()
        ran_at = local_now.isoformat(timespec="seconds")

        if not force:
            if local_now.time() < self.schedule_time:
                return ReelScoutRunResult(
                    day=day,
                    ran_at=ran_at,
                    timezone=self.tz_name,
                    scheduled=False,
                    skipped_reason=(
                        f"before_schedule ({local_now.strftime('%H:%M')} < {self.schedule_time.strftime('%H:%M')})"
                    ),
                    processed_count=0,
                    deferred_count=len(self._queued_fifo()),
                    blocked_count=0,
                    failed_count=0,
                    worth_watch_count=0,
                    halted_by_budget=False,
                    briefing_summary="Nightly skim not due yet.",
                    outcomes=(),
                    budget=self.budget_status(local_now),
                )
            if self.has_run_for_day(day):
                return ReelScoutRunResult(
                    day=day,
                    ran_at=ran_at,
                    timezone=self.tz_name,
                    scheduled=False,
                    skipped_reason=f"already_ran:{day}",
                    processed_count=0,
                    deferred_count=len(self._queued_fifo()),
                    blocked_count=0,
                    failed_count=0,
                    worth_watch_count=0,
                    halted_by_budget=False,
                    briefing_summary=f"Nightly skim already completed for {day}.",
                    outcomes=(),
                    budget=self.budget_status(local_now),
                )

        self._state = "working"
        queued_items = self._queued_fifo()
        outcomes: list[SkimItemOutcome] = []
        processed = 0
        deferred = 0
        blocked = 0
        failed = 0
        worth_watch_count = 0
        halted_by_budget = False

        for idx, item in enumerate(queued_items):
            # 1. Defense-in-depth SSRF / private URL check BEFORE touching budget or fetchers.
            try:
                safe_url = validate_video_url(item.url)
            except ValueError as exc:
                msg = f"SSRF/private URL blocked: {exc}"
                self.video_service.queue.mark(item.id, "blocked", error=msg)
                blocked += 1
                outcomes.append(
                    SkimItemOutcome(
                        queue_id=item.id,
                        video_id=item.video_id,
                        url=item.url,
                        status="blocked",
                        error=msg,
                    )
                )
                continue

            # 2. Resolve offline fixture captions (if configured) to estimate token cost.
            fixture = self._resolve_caption_fixture(item)
            est_tokens = _estimate_skim_tokens(fixture.captions_text)

            # 3. Check daily video & token caps BEFORE processing this item.
            used_videos, used_tokens, _ = self._usage_totals(day)
            if (used_videos + 1 > self.daily_video_cap) or (used_tokens + est_tokens > self.daily_token_cap):
                halted_by_budget = True
                for rem in queued_items[idx:]:
                    # Validate remaining items stay cleanly queued (do not mutate their status).
                    deferred += 1
                    outcomes.append(
                        SkimItemOutcome(
                            queue_id=rem.id,
                            video_id=rem.video_id,
                            url=rem.url,
                            status="deferred",
                            error="deferred: daily Reel-Scout budget cap reached",
                        )
                    )
                break

            # 4. Process item via local-first VideoMemoryService (allow_cloud_whisper=False, R25).
            self.video_service.queue.mark(item.id, "processing")
            try:
                watch_result: WatchResult = self.video_service.watch(
                    safe_url,
                    depth=item.depth or "skim",
                    intent=item.intent or "nightly skim",
                    title=fixture.title or item.title or None,
                    channel=fixture.channel or item.channel or None,
                    captions_text=fixture.captions_text,
                    captions_path=fixture.captions_path,
                    captions_format=fixture.captions_format,
                    duration_s=fixture.duration_s,
                    allow_cloud_whisper=False,  # Hard R25 invariant: never upload audio automatically.
                    allow_local_whisper=True,
                    tags=fixture.tags,
                    caller=caller,
                    now=local_now,
                )
                actual_tokens = _estimate_skim_tokens(fixture.captions_text, watch_result.segment_count)
                self._record_usage(day, videos=1, tokens=actual_tokens, video_id=watch_result.video_id, ts_iso=ran_at)
                self.video_service.queue.mark(item.id, "done", note_path=watch_result.note_path)

                opening_text, w3 = _extract_opening_from_captions(
                    fixture.captions_text,
                    fixture.captions_format,
                )
                hook_entry: HookEntry = self.hook_library.record_from_watch(
                    watch_result,
                    opening_text=opening_text,
                    words_first_3s=w3,
                    text_on_screen=fixture.text_on_screen,
                    source_tags=fixture.tags,
                    visual_beats=fixture.visual_beats if fixture.visual_beats else None,
                    created=day,
                )
                worth, rec = _looks_worth_watch(
                    watch_result.title,
                    fixture.captions_text,
                    watch_result.segment_count,
                )
                if worth:
                    worth_watch_count += 1
                processed += 1
                outcomes.append(
                    SkimItemOutcome(
                        queue_id=item.id,
                        video_id=watch_result.video_id,
                        url=safe_url,
                        status="done",
                        note_path=watch_result.note_path,
                        hook_id=hook_entry.id,
                        hook_pattern=hook_entry.pattern,
                        worth_watch=worth,
                        recommendation=rec,
                        estimated_tokens=actual_tokens,
                    )
                )
            except Exception as exc:  # noqa: BLE001 - isolate single-video failures so queue continues
                self.video_service.queue.mark(item.id, "failed", error=str(exc))
                failed += 1
                outcomes.append(
                    SkimItemOutcome(
                        queue_id=item.id,
                        video_id=item.video_id,
                        url=safe_url,
                        status="failed",
                        error=str(exc)[:300],
                    )
                )

        summary_parts = [f"{processed} video(s) skimmed overnight"]
        if worth_watch_count:
            summary_parts.append(f"{worth_watch_count} look(s) worth a Watch")
        if deferred:
            summary_parts.append(f"{deferred} deferred by daily budget cap")
        if blocked:
            summary_parts.append(f"{blocked} blocked by URL safety filter")
        briefing_summary = "; ".join(summary_parts) + "."

        budget_snap = self.budget_status(local_now)
        self._state = "paused" if halted_by_budget else "done"
        self._last_run_at = ran_at

        with self._db() as db:
            db.execute(
                """
                INSERT INTO reel_scout_runs (
                    day, ran_at, processed_count, deferred_count, blocked_count,
                    failed_count, worth_watch_count, halted_by_budget,
                    briefing_summary, outcomes_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(day) DO UPDATE SET
                    ran_at = excluded.ran_at,
                    processed_count = excluded.processed_count,
                    deferred_count = excluded.deferred_count,
                    blocked_count = excluded.blocked_count,
                    failed_count = excluded.failed_count,
                    worth_watch_count = excluded.worth_watch_count,
                    halted_by_budget = excluded.halted_by_budget,
                    briefing_summary = excluded.briefing_summary,
                    outcomes_json = excluded.outcomes_json
                """,
                (
                    day,
                    ran_at,
                    processed,
                    deferred,
                    blocked,
                    failed,
                    worth_watch_count,
                    1 if halted_by_budget else 0,
                    briefing_summary,
                    json.dumps([o.to_dict() for o in outcomes], ensure_ascii=False),
                ),
            )

        return ReelScoutRunResult(
            day=day,
            ran_at=ran_at,
            timezone=self.tz_name,
            scheduled=True,
            skipped_reason=None,
            processed_count=processed,
            deferred_count=deferred,
            blocked_count=blocked,
            failed_count=failed,
            worth_watch_count=worth_watch_count,
            halted_by_budget=halted_by_budget,
            briefing_summary=briefing_summary,
            outcomes=tuple(outcomes),
            budget=budget_snap,
        )

    def tick(self, *, at: datetime | None = None, caller: Caller = Caller(owner=True, via="reel-scout-daemon")) -> ReelScoutRunResult:
        """Scheduler-friendly tick: runs the 01:00 nightly skim once per calendar day."""
        return self.run_nightly_skim(at=at, force=False, caller=caller)

    def get_briefing_digest(
        self,
        *,
        day: str | None = None,
        caller: Caller = VISITOR,
    ) -> dict[str, Any]:
        """Return the owner-only morning briefing digest prepared by the 01:00 skim."""
        if not caller.owner:
            raise PermissionError("Reel-Scout morning briefing digest is owner-only (R25)")
        target_day = day or self.now().date().isoformat()
        with self._db() as db:
            row = db.execute("SELECT * FROM reel_scout_runs WHERE day = ?", (target_day,)).fetchone()
        if row is None:
            return {
                "day": target_day,
                "ready": False,
                "briefing_summary": f"No overnight Reel-Scout run recorded for {target_day}.",
                "processed_count": 0,
                "worth_watch_count": 0,
                "deferred_count": len(self._queued_fifo()),
                "items": [],
            }
        outcomes = json.loads(row["outcomes_json"] or "[]")
        return {
            "day": str(row["day"]),
            "ready": True,
            "ran_at": str(row["ran_at"]),
            "briefing_summary": str(row["briefing_summary"]),
            "processed_count": int(row["processed_count"]),
            "worth_watch_count": int(row["worth_watch_count"]),
            "deferred_count": int(row["deferred_count"]),
            "blocked_count": int(row["blocked_count"]),
            "halted_by_budget": bool(int(row["halted_by_budget"])),
            "items": outcomes,
        }

    def status(self, *, at: datetime | None = None) -> dict[str, Any]:
        local_now = self.now(at)
        queued = self._queued_fifo()
        return {
            "agent_id": self.agent_id,
            "telemetry_id": self.telemetry_id,
            "robot": self.robot_name,
            "state": self._state,
            "schedule": f"{self.schedule_time.strftime('%H:%M')} {self.tz_name}",
            "now": local_now.isoformat(timespec="seconds"),
            "is_due": self.is_due(local_now),
            "last_run_at": self._last_run_at,
            "queued_count": len(queued),
            "budget": self.budget_status(local_now),
            "hook_library_stats": self.hook_library.public_stats(),
        }
