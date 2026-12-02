"""Owner-only SQLite persistence for the 24/7 Goal-GPS Daemon (SDT-JRV-004, R16, R20).

Stores validated goals (``sdt.goals/1`` via ``packages/world-data/generated/py/goals.py``),
daily progress check-ins, morning/evening/weekly briefings, goal-drift alerts, and idempotent
scheduler run logs in ``<JARVIS_HOME>/daemon.sqlite3``. Strictly owner-private: never indexed
into the public memory view and never exposed to visitor callers.
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import sqlite3
import sys
from datetime import date as calendar_date
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any, Literal, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from ..core.settings import REPO_ROOT

GOALS_CONTRACT_PY = REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "goals.py"
SCHEMA_ID = "sdt.goals/1"
DAEMON_DB = "daemon.sqlite3"
DEFAULT_NORTH_STAR = "Ship the Digital World and land an FDE role."

Priority = Literal["P0", "P1", "P2", "P3"]
TaskPriority = Literal["P0", "P1", "P2", "P3", "unaligned"]
BriefingKind = Literal["morning_briefing", "evening_checkin", "weekly_review"]
DriftKind = Literal["goal_stall", "scope_creep", "anti_goal_risk"]
DriftSeverity = Literal["high", "medium", "low"]
DriftStatus = Literal["active", "resolved"]

VALID_PRIORITIES: tuple[str, ...] = ("P0", "P1", "P2", "P3")
VALID_TASK_PRIORITIES: tuple[str, ...] = ("P0", "P1", "P2", "P3", "unaligned")
HORIZON_DEFAULT_PRIORITY: dict[str, Priority] = {"6m": "P0", "1y": "P1", "3y": "P2"}

_DDL = """
CREATE TABLE IF NOT EXISTS daemon_meta (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS goals (
    goal_id      TEXT PRIMARY KEY,
    priority     TEXT NOT NULL CHECK (priority IN ('P0', 'P1', 'P2', 'P3')),
    horizon      TEXT NOT NULL CHECK (horizon IN ('6m', '1y', '3y')),
    status       TEXT NOT NULL CHECK (status IN ('active', 'done', 'dropped')),
    visibility   TEXT NOT NULL CHECK (visibility IN ('public', 'owner')),
    deadline     TEXT,
    payload_json TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_goals_status_priority ON goals(status, priority);

CREATE TABLE IF NOT EXISTS daily_checkins (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    checkin_date   TEXT NOT NULL,
    goal_id        TEXT,
    task_title     TEXT NOT NULL,
    task_priority  TEXT NOT NULL CHECK (task_priority IN ('P0', 'P1', 'P2', 'P3', 'unaligned')),
    progress_delta REAL NOT NULL DEFAULT 0.0,
    minutes_spent  INTEGER NOT NULL DEFAULT 0,
    notes          TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_checkins_date_goal ON daily_checkins(checkin_date DESC, goal_id);

CREATE TABLE IF NOT EXISTS briefings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    kind            TEXT NOT NULL CHECK (kind IN ('morning_briefing', 'evening_checkin', 'weekly_review')),
    period_key      TEXT NOT NULL,
    scheduled_for   TEXT NOT NULL,
    generated_at    TEXT NOT NULL,
    alignment_score REAL NOT NULL,
    summary         TEXT NOT NULL,
    payload_json    TEXT NOT NULL,
    UNIQUE(kind, period_key)
);
CREATE INDEX IF NOT EXISTS idx_briefings_kind_gen ON briefings(kind, generated_at DESC);

CREATE TABLE IF NOT EXISTS drift_alerts (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_key          TEXT NOT NULL UNIQUE,
    kind               TEXT NOT NULL CHECK (kind IN ('goal_stall', 'scope_creep', 'anti_goal_risk')),
    goal_id            TEXT,
    severity           TEXT NOT NULL CHECK (severity IN ('high', 'medium', 'low')),
    status             TEXT NOT NULL CHECK (status IN ('active', 'resolved')),
    stalled_days       INTEGER NOT NULL DEFAULT 0,
    message            TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    detected_at        TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    resolved_at        TEXT
);
CREATE INDEX IF NOT EXISTS idx_drift_status ON drift_alerts(status, severity);

CREATE TABLE IF NOT EXISTS scheduler_runs (
    job_name    TEXT NOT NULL,
    period_key  TEXT NOT NULL,
    fired_at    TEXT NOT NULL,
    status      TEXT NOT NULL,
    detail_json TEXT NOT NULL,
    PRIMARY KEY (job_name, period_key)
);
"""


class DaemonError(ValueError):
    """Base error for invalid Goal-GPS daemon operations or schema violations."""


class GoalNotFoundError(DaemonError):
    """Raised when referencing a ``goal_id`` that does not exist in the daemon store."""


def format_iso(dt: datetime | None = None) -> str:
    """Format a timezone-aware datetime as ISO-8601 (defaults to UTC now)."""
    value = datetime.now(timezone.utc) if dt is None else dt
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def parse_calendar_date(raw: str, *, field_name: str = "date") -> calendar_date:
    """Validate and parse an exact ``YYYY-MM-DD`` calendar date."""
    if not isinstance(raw, str) or len(raw) != 10:
        raise DaemonError(f"invalid {field_name} {raw!r}: expected YYYY-MM-DD")
    try:
        return calendar_date.fromisoformat(raw)
    except ValueError as exc:
        raise DaemonError(f"invalid {field_name} {raw!r}: {exc}") from None


@lru_cache(maxsize=1)
def contract() -> ModuleType:
    """Load the generated ``sdt.goals/1`` Pydantic v2 contract module (AGENTS.md R20)."""
    mod_name = "sdt_world_data_goals"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, GOALS_CONTRACT_PY)
    if spec is None or spec.loader is None:
        raise ImportError(f"goals contract not found at {GOALS_CONTRACT_PY}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def goal_model():
    return contract().Goal


def goals_document_model():
    return contract().Goals


def _validate_goal_dates(goal: Any) -> None:
    if goal.deadline is not None:
        parse_calendar_date(goal.deadline, field_name="deadline")
    for cp in goal.checkpoints:
        if cp.date is not None:
            parse_calendar_date(cp.date, field_name=f"checkpoint[{cp.id}].date")


def validate_goal(data: Any):
    """Validate a mapping or ``Goal`` instance against ``sdt.goals/1``."""
    GoalCls = goal_model()
    goal = data if isinstance(data, GoalCls) else GoalCls.model_validate(data)
    _validate_goal_dates(goal)
    return goal


def validate_goals_document(data: Any):
    """Validate a mapping or ``Goals`` document against ``sdt.goals/1``."""
    GoalsCls = goals_document_model()
    doc = data if isinstance(data, GoalsCls) else GoalsCls.model_validate(data)
    for goal in doc.goals:
        _validate_goal_dates(goal)
    return doc


def goal_to_dict(goal: Any) -> dict[str, Any]:
    """Serialize a validated ``Goal`` into a plain JSON-ready dict (zero extra fields)."""
    return validate_goal(goal).model_dump(mode="json")


def goals_document_to_dict(doc: Any) -> dict[str, Any]:
    """Serialize a validated ``Goals`` document with ``schema: 'sdt.goals/1'``."""
    return validate_goals_document(doc).model_dump(mode="json", by_alias=True)


class StoredGoal(BaseModel):
    """Validated ``sdt.goals/1`` goal paired with owner-only daemon scheduling metadata."""

    model_config = ConfigDict(extra="forbid")

    goal: dict[str, Any]
    priority: Priority
    created_at: str
    updated_at: str

    @property
    def id(self) -> str:
        return str(self.goal["id"])

    @property
    def title(self) -> str:
        return str(self.goal["title"])

    @property
    def status(self) -> str:
        return str(self.goal["status"])

    @property
    def horizon(self) -> str:
        return str(self.goal["horizon"])

    @property
    def visibility(self) -> str:
        return str(self.goal["visibility"])

    @property
    def created_date(self) -> calendar_date:
        return calendar_date.fromisoformat(self.created_at[:10])


class CheckInRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    checkin_date: str
    goal_id: str | None = None
    task_title: str
    task_priority: TaskPriority
    progress_delta: float = 0.0
    minutes_spent: int = 0
    notes: str = ""
    created_at: str


class BriefingRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    kind: BriefingKind
    period_key: str
    scheduled_for: str
    generated_at: str
    alignment_score: float = Field(..., ge=0.0, le=100.0)
    summary: str
    payload: dict[str, Any]


class DriftAlertRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    alert_key: str
    kind: DriftKind
    goal_id: str | None = None
    severity: DriftSeverity
    status: DriftStatus
    stalled_days: int = Field(default=0, ge=0)
    message: str
    recommended_action: str
    detected_at: str
    updated_at: str
    resolved_at: str | None = None


class DaemonStore:
    """SQLite persistence for the 24/7 Goal-GPS daemon (``<JARVIS_HOME>/daemon.sqlite3``)."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_DDL)
            now_iso = format_iso()
            conn.execute(
                "INSERT OR IGNORE INTO daemon_meta (key, value, updated_at) VALUES (?, ?, ?)",
                ("north_star", DEFAULT_NORTH_STAR, now_iso),
            )

    @contextlib.contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA busy_timeout = 30000")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def close(self) -> None:
        """Connections are opened per transaction; kept for interface symmetry."""

    # ------------------------------------------------------------------
    # Meta
    # ------------------------------------------------------------------

    def get_meta(self, key: str, default: str | None = None) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM daemon_meta WHERE key = ?", (key,)).fetchone()
            return str(row["value"]) if row is not None else default

    def set_meta(self, key: str, value: str, *, now: datetime | None = None) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO daemon_meta (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, format_iso(now)),
            )

    def get_north_star(self) -> str:
        return self.get_meta("north_star", DEFAULT_NORTH_STAR) or DEFAULT_NORTH_STAR

    def set_north_star(self, text: str, *, now: datetime | None = None) -> str:
        cleaned = text.strip()
        if not cleaned or len(cleaned) > 300:
            raise DaemonError("north_star must be between 1 and 300 characters")
        self.set_meta("north_star", cleaned, now=now)
        return cleaned

    # ------------------------------------------------------------------
    # Goals (strictly validated against sdt.goals/1)
    # ------------------------------------------------------------------

    def upsert_goal(
        self,
        goal_data: Mapping[str, Any] | Any,
        *,
        priority: Priority | None = None,
        now: datetime | None = None,
    ) -> StoredGoal:
        """Validate ``goal_data`` against ``sdt.goals/1`` and persist it."""
        validated = validate_goal(goal_data)
        payload = validated.model_dump(mode="json")
        prio: Priority = priority if priority is not None else HORIZON_DEFAULT_PRIORITY[validated.horizon]
        if prio not in VALID_PRIORITIES:
            raise DaemonError(f"invalid priority {prio!r}: expected one of {VALID_PRIORITIES}")

        ts = format_iso(now)
        payload_json = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT created_at FROM goals WHERE goal_id = ?",
                (validated.id,),
            ).fetchone()
            created_at = str(existing["created_at"]) if existing is not None else ts
            conn.execute(
                """
                INSERT INTO goals (
                    goal_id, priority, horizon, status, visibility, deadline,
                    payload_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(goal_id) DO UPDATE SET
                    priority = excluded.priority,
                    horizon = excluded.horizon,
                    status = excluded.status,
                    visibility = excluded.visibility,
                    deadline = excluded.deadline,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (
                    validated.id,
                    prio,
                    validated.horizon,
                    validated.status,
                    validated.visibility,
                    validated.deadline,
                    payload_json,
                    created_at,
                    ts,
                ),
            )
        return StoredGoal(goal=payload, priority=prio, created_at=created_at, updated_at=ts)

    def import_goals_document(
        self,
        doc_data: Mapping[str, Any] | Any,
        *,
        priorities: Mapping[str, Priority] | None = None,
        now: datetime | None = None,
    ) -> list[StoredGoal]:
        """Validate a full ``sdt.goals/1`` document and upsert its north star and goals."""
        doc = validate_goals_document(doc_data)
        self.set_north_star(doc.north_star, now=now)
        prio_map = priorities or {}
        stored: list[StoredGoal] = []
        for g in doc.goals:
            stored.append(self.upsert_goal(g, priority=prio_map.get(g.id), now=now))
        return stored

    def _row_to_goal(self, row: sqlite3.Row) -> StoredGoal:
        raw = json.loads(row["payload_json"])
        validated = validate_goal(raw)
        return StoredGoal(
            goal=validated.model_dump(mode="json"),
            priority=row["priority"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_goal(self, goal_id: str) -> StoredGoal | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM goals WHERE goal_id = ?", (goal_id,)).fetchone()
            return self._row_to_goal(row) if row is not None else None

    def list_goals(
        self,
        *,
        status: str | None = None,
        priority: str | None = None,
        visibility: str | None = None,
    ) -> list[StoredGoal]:
        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if priority is not None:
            clauses.append("priority = ?")
            params.append(priority)
        if visibility is not None:
            clauses.append("visibility = ?")
            params.append(visibility)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = (
            f"SELECT * FROM goals {where} "
            "ORDER BY CASE priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 ELSE 3 END, "
            "COALESCE(deadline, '9999-12-31') ASC, goal_id ASC"
        )
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_goal(r) for r in rows]

    def export_goals_document(self, *, visibility: str | None = None) -> dict[str, Any]:
        """Export stored goals as a strictly validated ``sdt.goals/1`` document."""
        items = self.list_goals(visibility=visibility)
        raw_doc = {
            "schema": SCHEMA_ID,
            "north_star": self.get_north_star(),
            "goals": [item.goal for item in items],
        }
        return goals_document_to_dict(raw_doc)

    # ------------------------------------------------------------------
    # Daily Check-ins & Progress
    # ------------------------------------------------------------------

    def log_checkin(
        self,
        *,
        checkin_date: str,
        task_title: str,
        goal_id: str | None = None,
        task_priority: TaskPriority | None = None,
        progress_delta: float = 0.0,
        minutes_spent: int = 0,
        notes: str = "",
        update_metric: bool = True,
        now: datetime | None = None,
    ) -> CheckInRecord:
        parse_calendar_date(checkin_date, field_name="checkin_date")
        title = task_title.strip()
        if not title or len(title) > 200:
            raise DaemonError("task_title must be between 1 and 200 characters")
        if minutes_spent < 0:
            raise DaemonError("minutes_spent cannot be negative")
        if progress_delta < 0:
            raise DaemonError("progress_delta cannot be negative")

        linked_goal: StoredGoal | None = None
        if goal_id is not None:
            linked_goal = self.get_goal(goal_id)
            if linked_goal is None:
                raise GoalNotFoundError(f"goal_id {goal_id!r} not found")

        effective_priority: TaskPriority
        if task_priority is not None:
            effective_priority = task_priority
        elif linked_goal is not None:
            effective_priority = linked_goal.priority
        else:
            effective_priority = "unaligned"

        if effective_priority not in VALID_TASK_PRIORITIES:
            raise DaemonError(f"invalid task_priority {effective_priority!r}")

        ts = format_iso(now)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO daily_checkins (
                    checkin_date, goal_id, task_title, task_priority,
                    progress_delta, minutes_spent, notes, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    checkin_date,
                    goal_id,
                    title,
                    effective_priority,
                    float(progress_delta),
                    int(minutes_spent),
                    notes.strip(),
                    ts,
                ),
            )
            row_id = int(cur.lastrowid)

        # Keep the first leading metric current value in sync when positive progress is logged.
        if update_metric and linked_goal is not None and progress_delta > 0:
            metrics = linked_goal.goal.get("leading_metrics") or []
            if metrics:
                updated_goal = dict(linked_goal.goal)
                updated_metrics = [dict(m) for m in metrics]
                cur_val = updated_metrics[0].get("current")
                base = 0.0 if cur_val is None else float(cur_val)
                updated_metrics[0]["current"] = round(base + float(progress_delta), 4)
                updated_goal["leading_metrics"] = updated_metrics
                self.upsert_goal(updated_goal, priority=linked_goal.priority, now=now)

        return CheckInRecord(
            id=row_id,
            checkin_date=checkin_date,
            goal_id=goal_id,
            task_title=title,
            task_priority=effective_priority,
            progress_delta=float(progress_delta),
            minutes_spent=int(minutes_spent),
            notes=notes.strip(),
            created_at=ts,
        )

    def list_checkins(
        self,
        *,
        since_date: str | None = None,
        until_date: str | None = None,
        goal_id: str | None = None,
        limit: int = 500,
    ) -> list[CheckInRecord]:
        clauses: list[str] = []
        params: list[Any] = []
        if since_date is not None:
            parse_calendar_date(since_date, field_name="since_date")
            clauses.append("checkin_date >= ?")
            params.append(since_date)
        if until_date is not None:
            parse_calendar_date(until_date, field_name="until_date")
            clauses.append("checkin_date <= ?")
            params.append(until_date)
        if goal_id is not None:
            clauses.append("goal_id = ?")
            params.append(goal_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM daily_checkins {where} ORDER BY checkin_date DESC, id DESC LIMIT ?"
        params.append(max(1, int(limit)))
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [
                CheckInRecord(
                    id=int(r["id"]),
                    checkin_date=r["checkin_date"],
                    goal_id=r["goal_id"],
                    task_title=r["task_title"],
                    task_priority=r["task_priority"],
                    progress_delta=float(r["progress_delta"]),
                    minutes_spent=int(r["minutes_spent"]),
                    notes=r["notes"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]

    # ------------------------------------------------------------------
    # Briefings (idempotent per kind + period_key)
    # ------------------------------------------------------------------

    def _row_to_briefing(self, row: sqlite3.Row) -> BriefingRecord:
        return BriefingRecord(
            id=int(row["id"]),
            kind=row["kind"],
            period_key=row["period_key"],
            scheduled_for=row["scheduled_for"],
            generated_at=row["generated_at"],
            alignment_score=float(row["alignment_score"]),
            summary=row["summary"],
            payload=json.loads(row["payload_json"]),
        )

    def save_briefing(
        self,
        *,
        kind: BriefingKind,
        period_key: str,
        scheduled_for: str,
        generated_at: str,
        alignment_score: float,
        summary: str,
        payload: Mapping[str, Any],
    ) -> tuple[BriefingRecord, bool]:
        """Persist a briefing idempotently per ``(kind, period_key)``. Returns ``(record, created)``."""
        payload_json = json.dumps(dict(payload), sort_keys=True, ensure_ascii=False)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO briefings (
                    kind, period_key, scheduled_for, generated_at,
                    alignment_score, summary, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    kind,
                    period_key,
                    scheduled_for,
                    generated_at,
                    round(float(alignment_score), 2),
                    summary,
                    payload_json,
                ),
            )
            created = cur.rowcount > 0
            row = conn.execute(
                "SELECT * FROM briefings WHERE kind = ? AND period_key = ?",
                (kind, period_key),
            ).fetchone()
            assert row is not None
            return self._row_to_briefing(row), created

    def get_briefing(self, kind: BriefingKind, period_key: str) -> BriefingRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM briefings WHERE kind = ? AND period_key = ?",
                (kind, period_key),
            ).fetchone()
            return self._row_to_briefing(row) if row is not None else None

    def list_briefings(
        self,
        *,
        kind: BriefingKind | None = None,
        limit: int = 50,
    ) -> list[BriefingRecord]:
        if kind is not None:
            sql = "SELECT * FROM briefings WHERE kind = ? ORDER BY generated_at DESC, id DESC LIMIT ?"
            params: Sequence[Any] = (kind, max(1, int(limit)))
        else:
            sql = "SELECT * FROM briefings ORDER BY generated_at DESC, id DESC LIMIT ?"
            params = (max(1, int(limit)),)
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_briefing(r) for r in rows]

    # ------------------------------------------------------------------
    # Drift Alerts
    # ------------------------------------------------------------------

    def _row_to_drift(self, row: sqlite3.Row) -> DriftAlertRecord:
        return DriftAlertRecord(
            id=int(row["id"]),
            alert_key=row["alert_key"],
            kind=row["kind"],
            goal_id=row["goal_id"],
            severity=row["severity"],
            status=row["status"],
            stalled_days=int(row["stalled_days"]),
            message=row["message"],
            recommended_action=row["recommended_action"],
            detected_at=row["detected_at"],
            updated_at=row["updated_at"],
            resolved_at=row["resolved_at"],
        )

    def upsert_drift_alert(
        self,
        *,
        alert_key: str,
        kind: DriftKind,
        goal_id: str | None,
        severity: DriftSeverity,
        stalled_days: int,
        message: str,
        recommended_action: str,
        now: datetime | None = None,
    ) -> DriftAlertRecord:
        ts = format_iso(now)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT detected_at, status FROM drift_alerts WHERE alert_key = ?",
                (alert_key,),
            ).fetchone()
            detected_at = (
                str(existing["detected_at"])
                if existing is not None and existing["status"] == "active"
                else ts
            )
            conn.execute(
                """
                INSERT INTO drift_alerts (
                    alert_key, kind, goal_id, severity, status, stalled_days,
                    message, recommended_action, detected_at, updated_at, resolved_at
                )
                VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?, ?, NULL)
                ON CONFLICT(alert_key) DO UPDATE SET
                    kind = excluded.kind,
                    goal_id = excluded.goal_id,
                    severity = excluded.severity,
                    status = 'active',
                    stalled_days = excluded.stalled_days,
                    message = excluded.message,
                    recommended_action = excluded.recommended_action,
                    detected_at = ?,
                    updated_at = excluded.updated_at,
                    resolved_at = NULL
                """,
                (
                    alert_key,
                    kind,
                    goal_id,
                    severity,
                    int(stalled_days),
                    message,
                    recommended_action,
                    detected_at,
                    ts,
                    detected_at,
                ),
            )
            row = conn.execute(
                "SELECT * FROM drift_alerts WHERE alert_key = ?",
                (alert_key,),
            ).fetchone()
            assert row is not None
            return self._row_to_drift(row)

    def resolve_drift_alert(self, alert_key: str, *, now: datetime | None = None) -> bool:
        ts = format_iso(now)
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE drift_alerts
                SET status = 'resolved', updated_at = ?, resolved_at = ?
                WHERE alert_key = ? AND status = 'active'
                """,
                (ts, ts, alert_key),
            )
            return cur.rowcount > 0

    def list_drift_alerts(self, *, active_only: bool = False) -> list[DriftAlertRecord]:
        where = "WHERE status = 'active'" if active_only else ""
        sql = (
            f"SELECT * FROM drift_alerts {where} "
            "ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END, "
            "CASE severity WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, "
            "updated_at DESC, id DESC"
        )
        with self._connect() as conn:
            rows = conn.execute(sql).fetchall()
            return [self._row_to_drift(r) for r in rows]

    # ------------------------------------------------------------------
    # Scheduler Run Ledger (idempotency guard)
    # ------------------------------------------------------------------

    def has_run(self, job_name: str, period_key: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM scheduler_runs WHERE job_name = ? AND period_key = ?",
                (job_name, period_key),
            ).fetchone()
            return row is not None

    def record_run(
        self,
        job_name: str,
        period_key: str,
        *,
        fired_at: str,
        status: str = "ok",
        detail: Mapping[str, Any] | None = None,
    ) -> bool:
        """Atomically record a scheduled job run. Returns ``True`` if newly recorded, ``False`` if duplicate."""
        detail_json = json.dumps(dict(detail or {}), sort_keys=True, ensure_ascii=False)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO scheduler_runs (job_name, period_key, fired_at, status, detail_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (job_name, period_key, fired_at, status, detail_json),
            )
            return cur.rowcount > 0

    def list_runs(self, *, job_name: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        if job_name is not None:
            sql = "SELECT * FROM scheduler_runs WHERE job_name = ? ORDER BY fired_at DESC LIMIT ?"
            params: Sequence[Any] = (job_name, max(1, int(limit)))
        else:
            sql = "SELECT * FROM scheduler_runs ORDER BY fired_at DESC LIMIT ?"
            params = (max(1, int(limit)),)
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [
                {
                    "job_name": r["job_name"],
                    "period_key": r["period_key"],
                    "fired_at": r["fired_at"],
                    "status": r["status"],
                    "detail": json.loads(r["detail_json"]),
                }
                for r in rows
            ]

    def stats(self) -> dict[str, int]:
        with self._connect() as conn:
            goals_total = int(conn.execute("SELECT COUNT(*) FROM goals").fetchone()[0])
            goals_active = int(conn.execute("SELECT COUNT(*) FROM goals WHERE status = 'active'").fetchone()[0])
            checkins_total = int(conn.execute("SELECT COUNT(*) FROM daily_checkins").fetchone()[0])
            briefings_total = int(conn.execute("SELECT COUNT(*) FROM briefings").fetchone()[0])
            drift_active = int(conn.execute("SELECT COUNT(*) FROM drift_alerts WHERE status = 'active'").fetchone()[0])
            runs_total = int(conn.execute("SELECT COUNT(*) FROM scheduler_runs").fetchone()[0])
        return {
            "goals_total": goals_total,
            "goals_active": goals_active,
            "checkins_total": checkins_total,
            "briefings_total": briefings_total,
            "drift_active": drift_active,
            "runs_total": runs_total,
        }

    def purge_all(self) -> None:
        """Delete all owner daemon state (supports R12a crypto-erase / reset)."""
        with self._connect() as conn:
            for table in ("daily_checkins", "briefings", "drift_alerts", "scheduler_runs", "goals", "daemon_meta"):
                conn.execute(f"DELETE FROM {table}")
            conn.execute(
                "INSERT INTO daemon_meta (key, value, updated_at) VALUES (?, ?, ?)",
                ("north_star", DEFAULT_NORTH_STAR, format_iso()),
            )
