"""Clock-injectable, timezone-aware 24/7 Goal-GPS Daemon Scheduler (SDT-JRV-004).

Schedules owner-only background Goal-GPS triggers in ``Europe/Dublin`` (configurable):
- Daily Morning Briefing at ``08:00`` (idempotent per calendar day ``YYYY-MM-DD``)
- Daily Evening Check-In at ``21:00`` (idempotent per calendar day ``YYYY-MM-DD``)
- Weekly Review on Sunday at ``18:00`` (idempotent per ISO week ``YYYY-Www``)
- Continuous goal-drift reconciliation on every tick

Supports ``--once`` single-tick execution and continuous ``run_forever()`` loop with
instant clean shutdown via ``threading.Event`` / ``SIGINT`` / ``SIGTERM``.
"""
from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from datetime import datetime, time, timezone
from typing import Any, Callable, Sequence
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

from ..core.settings import Settings
from .goal_gps import GoalGpsEngine
from .store import DAEMON_DB, BriefingRecord, DaemonStore, format_iso

JOB_MORNING_BRIEFING = "morning_briefing"
JOB_EVENING_CHECKIN = "evening_checkin"
JOB_WEEKLY_REVIEW = "weekly_review"


class TickResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tick_at: str
    timezone: str
    fired_jobs: list[str] = Field(default_factory=list)
    skipped_jobs: list[str] = Field(default_factory=list)
    briefings_created: list[BriefingRecord] = Field(default_factory=list)
    alignment_score: float = Field(..., ge=0.0, le=100.0)
    active_drift_count: int = Field(..., ge=0)
    resolved_drift_count: int = Field(default=0, ge=0)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_zone(dt: datetime, zone: ZoneInfo) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(zone)


class GoalGpsScheduler:
    """Clock-injectable Goal-GPS daemon ticker with per-day / per-week idempotency."""

    def __init__(
        self,
        store: DaemonStore,
        gps: GoalGpsEngine,
        *,
        tz: str = "Europe/Dublin",
        clock: Callable[[], datetime] | None = None,
        morning_hour: int = 8,
        morning_minute: int = 0,
        evening_hour: int = 21,
        evening_minute: int = 0,
        weekly_weekday: int = 6,  # Monday=0 .. Sunday=6
        weekly_hour: int = 18,
        weekly_minute: int = 0,
        poll_interval_s: float = 30.0,
    ) -> None:
        self.store = store
        self.gps = gps
        self.tz_name = tz
        self.zone = ZoneInfo(tz)
        self.clock: Callable[[], datetime] = clock or _utc_now
        self.morning_time = time(morning_hour, morning_minute)
        self.evening_time = time(evening_hour, evening_minute)
        self.weekly_weekday = int(weekly_weekday)
        self.weekly_time = time(weekly_hour, weekly_minute)
        self.poll_interval_s = max(0.01, float(poll_interval_s))
        self._stop_event = threading.Event()
        self._running = False

    def now(self) -> datetime:
        """Current time from the injected clock, normalized to the scheduler's timezone."""
        return _to_zone(self.clock(), self.zone)

    def _scheduled_dt(self, local_now: datetime, at_time: time) -> datetime:
        return datetime.combine(local_now.date(), at_time, tzinfo=self.zone)

    def tick(self, at: datetime | None = None) -> TickResult:
        """Run one idempotent daemon tick at ``at`` (or ``self.now()``)."""
        local_now = _to_zone(at, self.zone) if at is not None else self.now()
        day_key = local_now.date().isoformat()
        iso_year, iso_week, _ = local_now.date().isocalendar()
        week_key = f"{iso_year}-W{iso_week:02d}"

        fired_jobs: list[str] = []
        skipped_jobs: list[str] = []
        briefings_created: list[BriefingRecord] = []

        # Reconcile drift state on every tick so alerts trigger and clear promptly.
        snapshot = self.gps.evaluate_drift(local_now, sync_store=True)

        # 1. Daily Morning Briefing (08:00 local, once per calendar day).
        if local_now.time() >= self.morning_time:
            if self.store.has_run(JOB_MORNING_BRIEFING, day_key):
                skipped_jobs.append(f"{JOB_MORNING_BRIEFING}:{day_key}")
            else:
                sched_dt = self._scheduled_dt(local_now, self.morning_time)
                briefing, created = self.gps.generate_morning_briefing(local_now, scheduled_for=sched_dt)
                recorded = self.store.record_run(
                    JOB_MORNING_BRIEFING,
                    day_key,
                    fired_at=format_iso(local_now),
                    status="ok",
                    detail={"briefing_id": briefing.id, "alignment_score": briefing.alignment_score},
                )
                if recorded and created:
                    fired_jobs.append(JOB_MORNING_BRIEFING)
                    briefings_created.append(briefing)
                else:
                    skipped_jobs.append(f"{JOB_MORNING_BRIEFING}:{day_key}")

        # 2. Weekly Review (Sunday 18:00 local, once per ISO week).
        if local_now.weekday() == self.weekly_weekday and local_now.time() >= self.weekly_time:
            if self.store.has_run(JOB_WEEKLY_REVIEW, week_key):
                skipped_jobs.append(f"{JOB_WEEKLY_REVIEW}:{week_key}")
            else:
                sched_dt = self._scheduled_dt(local_now, self.weekly_time)
                briefing, created = self.gps.generate_weekly_review(local_now, scheduled_for=sched_dt)
                recorded = self.store.record_run(
                    JOB_WEEKLY_REVIEW,
                    week_key,
                    fired_at=format_iso(local_now),
                    status="ok",
                    detail={"briefing_id": briefing.id, "alignment_score": briefing.alignment_score},
                )
                if recorded and created:
                    fired_jobs.append(JOB_WEEKLY_REVIEW)
                    briefings_created.append(briefing)
                else:
                    skipped_jobs.append(f"{JOB_WEEKLY_REVIEW}:{week_key}")

        # 3. Daily Evening Check-In (21:00 local, once per calendar day).
        if local_now.time() >= self.evening_time:
            if self.store.has_run(JOB_EVENING_CHECKIN, day_key):
                skipped_jobs.append(f"{JOB_EVENING_CHECKIN}:{day_key}")
            else:
                sched_dt = self._scheduled_dt(local_now, self.evening_time)
                briefing, created = self.gps.generate_evening_checkin(local_now, scheduled_for=sched_dt)
                recorded = self.store.record_run(
                    JOB_EVENING_CHECKIN,
                    day_key,
                    fired_at=format_iso(local_now),
                    status="ok",
                    detail={"briefing_id": briefing.id, "alignment_score": briefing.alignment_score},
                )
                if recorded and created:
                    fired_jobs.append(JOB_EVENING_CHECKIN)
                    briefings_created.append(briefing)
                else:
                    skipped_jobs.append(f"{JOB_EVENING_CHECKIN}:{day_key}")

        self.store.set_meta("last_tick_at", format_iso(local_now), now=local_now)
        return TickResult(
            tick_at=format_iso(local_now),
            timezone=self.tz_name,
            fired_jobs=fired_jobs,
            skipped_jobs=skipped_jobs,
            briefings_created=briefings_created,
            alignment_score=snapshot.alignment_score,
            active_drift_count=len(snapshot.active_alerts),
            resolved_drift_count=snapshot.resolved_alerts_count,
        )

    def run_once(self, at: datetime | None = None) -> TickResult:
        """Execute a single tick (``--once`` mode)."""
        return self.tick(at=at)

    def request_stop(self) -> None:
        """Signal the continuous loop to terminate cleanly."""
        self._stop_event.set()

    def run_forever(
        self,
        *,
        stop_event: threading.Event | None = None,
        max_ticks: int | None = None,
        on_tick: Callable[[TickResult], None] | None = None,
    ) -> int:
        """Run continuous ticks until stopped or ``max_ticks`` is reached. Returns tick count."""
        event = stop_event if stop_event is not None else self._stop_event
        event.clear()
        self._running = True
        ticks = 0
        try:
            while not event.is_set():
                result = self.tick()
                ticks += 1
                if on_tick is not None:
                    on_tick(result)
                if max_ticks is not None and ticks >= max_ticks:
                    break
                if event.wait(timeout=self.poll_interval_s):
                    break
        finally:
            self._running = False
        return ticks

    def status(self, at: datetime | None = None) -> dict[str, Any]:
        """Return daemon health, schedule configuration, and live alignment summary."""
        local_now = _to_zone(at, self.zone) if at is not None else self.now()
        snapshot = self.gps.evaluate_drift(local_now, sync_store=False)
        counts = self.store.stats()
        return {
            "running": self._running,
            "timezone": self.tz_name,
            "now": format_iso(local_now),
            "last_tick_at": self.store.get_meta("last_tick_at"),
            "north_star": self.store.get_north_star(),
            "schedule": {
                "morning_briefing": self.morning_time.strftime("%H:%M"),
                "evening_checkin": self.evening_time.strftime("%H:%M"),
                "weekly_review": {
                    "weekday": self.weekly_weekday,
                    "day_name": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[self.weekly_weekday],
                    "time": self.weekly_time.strftime("%H:%M"),
                },
            },
            "alignment_score": snapshot.alignment_score,
            "global_streak_days": snapshot.global_streak_days,
            "counts": counts,
        }


def build_scheduler_from_settings(
    settings: Settings,
    *,
    clock: Callable[[], datetime] | None = None,
    poll_interval_s: float = 30.0,
) -> GoalGpsScheduler:
    """Create a standalone ``GoalGpsScheduler`` wired to ``<JARVIS_HOME>/daemon.sqlite3``."""
    home = settings.ensure_home().resolve()
    store = DaemonStore(home / DAEMON_DB)

    ledger_store = None
    simulation_store = None
    try:
        from ..ledger.store import LEDGER_DB, DecisionLedgerStore

        ledger_path = home / LEDGER_DB
        if ledger_path.exists():
            ledger_store = DecisionLedgerStore(ledger_path)
    except Exception:
        ledger_store = None

    try:
        from ..simulation.engine import SIMULATION_DB, SimulationStore

        sim_path = home / SIMULATION_DB
        if sim_path.exists():
            simulation_store = SimulationStore(sim_path)
    except Exception:
        simulation_store = None

    gps = GoalGpsEngine(store, ledger_store=ledger_store, simulation_store=simulation_store)
    return GoalGpsScheduler(store, gps, tz=settings.timezone, clock=clock, poll_interval_s=poll_interval_s)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint: ``python -m app.daemon.scheduler [--once] [--interval 30]``."""
    parser = argparse.ArgumentParser(prog="python -m app.daemon.scheduler", description="24/7 Goal-GPS Daemon")
    parser.add_argument("--once", action="store_true", help="Run a single tick and exit.")
    parser.add_argument("--interval", type=float, default=30.0, help="Poll interval in seconds for continuous loop.")
    parser.add_argument("--max-ticks", type=int, default=None, help="Optional max tick count before exiting.")
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    scheduler = build_scheduler_from_settings(settings, poll_interval_s=args.interval)

    if args.once:
        res = scheduler.run_once()
        print(json.dumps(res.model_dump(mode="json"), indent=2))
        return 0

    stop_event = threading.Event()

    def _handle_signal(_signum: int, _frame: Any) -> None:
        stop_event.set()
        scheduler.request_stop()

    for sig in (signal.SIGINT, getattr(signal, "SIGTERM", None)):
        if sig is not None:
            try:
                signal.signal(sig, _handle_signal)
            except (ValueError, OSError):
                pass

    scheduler.run_forever(stop_event=stop_event, max_ticks=args.max_ticks)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
