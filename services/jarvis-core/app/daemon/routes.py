"""Owner-only 24/7 Goal-GPS Daemon HTTP routes (SDT-JRV-004, R16, R20, R22).

Mounted under ``/v1/jarvis/daemon`` so OpenJarvis's bearer-token middleware enforces ``401``
without a valid token, and ``caller_for(request)`` enforces loopback owner-only access (``403``
for remote callers or ``as_visitor=true``). Registered automatically by ``app.core.launcher``
via ``register(app)``.
"""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..core.api import caller_for
from .goal_gps import DriftSnapshot, GoalGpsEngine
from .scheduler import GoalGpsScheduler, TickResult
from .store import (
    DAEMON_DB,
    SCHEMA_ID,
    BriefingKind,
    DaemonError,
    DaemonStore,
    GoalNotFoundError,
    Priority,
    TaskPriority,
)

router = APIRouter(prefix="/v1/jarvis/daemon", tags=["daemon"])


class TickIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at: str | None = Field(default=None, description="Optional ISO-8601 timestamp for simulated or catch-up ticks.")
    as_visitor: bool = False


class CheckInIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checkin_date: str = Field(..., pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    task_title: str = Field(..., min_length=1, max_length=200)
    goal_id: str | None = Field(default=None, max_length=80)
    task_priority: TaskPriority | None = None
    progress_delta: float = Field(default=0.0, ge=0.0)
    minutes_spent: int = Field(default=0, ge=0)
    notes: str = Field(default="", max_length=1000)
    update_metric: bool = True
    as_visitor: bool = False


def _ensure_daemon(app: FastAPI) -> tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler]:
    settings = getattr(app.state, "jarvis_settings", None)
    store = getattr(app.state, "jarvis_daemon_store", None)
    if store is None:
        if settings is None:
            raise HTTPException(503, detail="daemon store is not configured")
        store = DaemonStore(settings.home.resolve() / DAEMON_DB)
        app.state.jarvis_daemon_store = store

    ledger_store = getattr(app.state, "jarvis_decision_ledger", None)
    simulation_store = getattr(app.state, "jarvis_simulation_store", None)

    gps = getattr(app.state, "jarvis_daemon_gps", None)
    if gps is None:
        gps = GoalGpsEngine(store, ledger_store=ledger_store, simulation_store=simulation_store)
        app.state.jarvis_daemon_gps = gps
    else:
        if gps.ledger_store is None and ledger_store is not None:
            gps.ledger_store = ledger_store
        if gps.simulation_store is None and simulation_store is not None:
            gps.simulation_store = simulation_store

    scheduler = getattr(app.state, "jarvis_daemon_scheduler", None)
    if scheduler is None:
        tz = settings.timezone if settings is not None else "Europe/Dublin"
        scheduler = GoalGpsScheduler(store, gps, tz=tz)
        app.state.jarvis_daemon_scheduler = scheduler

    return store, gps, scheduler


def _require_owner(
    request: Request,
    *,
    as_visitor: bool = False,
) -> tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler]:
    qp_visitor = request.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    if not caller_for(request, as_visitor=as_visitor or qp_visitor).owner:
        raise HTTPException(403, detail="owner only")
    return _ensure_daemon(request.app)


def _owner_guard(request: Request) -> tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler]:
    """Dependency guard executed before request body validation so visitors always get 403."""
    return _require_owner(request)


def _parse_optional_iso(raw: str | None) -> datetime | None:
    if raw is None or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError as exc:
        raise HTTPException(422, detail=f"invalid ISO timestamp {raw!r}: {exc}") from None


def register(app: FastAPI) -> None:
    """Attach the SQLite daemon store, Goal-GPS engine, and scheduler to ``app.state`` and mount routes."""
    settings = getattr(app.state, "jarvis_settings", None)
    if settings is not None:
        _ensure_daemon(app)
    app.include_router(router)


@router.get("/status")
def get_daemon_status(
    request: Request,
    deps: tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Return owner-private Goal-GPS daemon health, schedule, and live alignment summary."""
    _, _, scheduler = _require_owner(request, as_visitor=as_visitor)
    return scheduler.status()


@router.get("/goals")
def list_daemon_goals(
    request: Request,
    deps: tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler] = Depends(_owner_guard),
    status: Annotated[str | None, Query(max_length=20)] = None,
    priority: Annotated[Priority | None, Query()] = None,
    visibility: Annotated[str | None, Query(max_length=20)] = None,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """List owner-private ``sdt.goals/1`` goals with daemon priorities."""
    store, _, _ = _require_owner(request, as_visitor=as_visitor)
    items = store.list_goals(status=status, priority=priority, visibility=visibility)
    return {
        "schema": SCHEMA_ID,
        "north_star": store.get_north_star(),
        "count": len(items),
        "goals": [item.model_dump(mode="json") for item in items],
    }


@router.post("/goals", status_code=201)
def upsert_daemon_goal(
    request: Request,
    payload: dict[str, Any] = Body(...),
    deps: tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Create or update a strictly validated ``sdt.goals/1`` goal in ``daemon.sqlite3``."""
    body_visitor = bool(payload.get("as_visitor", False)) if isinstance(payload, dict) else False
    store, _, scheduler = _require_owner(request, as_visitor=as_visitor or body_visitor)

    data = dict(payload)
    data.pop("as_visitor", None)
    north_star = data.pop("north_star", None)
    priority = data.pop("priority", None)
    goal_body = data.pop("goal", None) if "goal" in data else data
    if "goal" in payload and data:
        raise HTTPException(422, detail=f"unexpected top-level fields: {sorted(data)}")

    now_dt = scheduler.now()
    try:
        if north_star is not None:
            store.set_north_star(str(north_star), now=now_dt)
        stored = store.upsert_goal(goal_body, priority=priority, now=now_dt)
    except (DaemonError, ValidationError) as exc:
        raise HTTPException(422, detail=str(exc)) from None

    return {
        "schema": SCHEMA_ID,
        "north_star": store.get_north_star(),
        "stored": stored.model_dump(mode="json"),
    }


@router.post("/checkins", status_code=201)
def create_daemon_checkin(
    body: CheckInIn,
    request: Request,
    deps: tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Log a daily progress check-in and reconcile goal drift immediately."""
    store, gps, scheduler = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    now_dt = scheduler.now()
    try:
        record = store.log_checkin(
            checkin_date=body.checkin_date,
            task_title=body.task_title,
            goal_id=body.goal_id,
            task_priority=body.task_priority,
            progress_delta=body.progress_delta,
            minutes_spent=body.minutes_spent,
            notes=body.notes,
            update_metric=body.update_metric,
            now=now_dt,
        )
    except GoalNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except DaemonError as exc:
        raise HTTPException(422, detail=str(exc)) from None

    snapshot = gps.evaluate_drift(now_dt, sync_store=True)
    return {
        "checkin": record.model_dump(mode="json"),
        "alignment_score": snapshot.alignment_score,
        "active_drift_count": len(snapshot.active_alerts),
    }


@router.post("/tick", response_model=TickResult)
def trigger_daemon_tick(
    request: Request,
    body: TickIn | None = Body(default=None),
    deps: tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> TickResult:
    """Execute one idempotent Goal-GPS scheduler tick (optionally at an injected ISO timestamp)."""
    body_visitor = body.as_visitor if body is not None else False
    _, _, scheduler = _require_owner(request, as_visitor=as_visitor or body_visitor)
    at_dt = _parse_optional_iso(body.at if body is not None else None)
    return scheduler.tick(at=at_dt)


@router.get("/briefings")
def list_daemon_briefings(
    request: Request,
    deps: tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler] = Depends(_owner_guard),
    kind: Annotated[BriefingKind | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """List owner-private Morning Briefings, Evening Check-Ins, and Weekly Reviews."""
    store, _, _ = _require_owner(request, as_visitor=as_visitor)
    items = store.list_briefings(kind=kind, limit=limit)
    return {
        "count": len(items),
        "briefings": [b.model_dump(mode="json") for b in items],
    }


@router.get("/drift", response_model=DriftSnapshot)
def get_daemon_drift(
    request: Request,
    deps: tuple[DaemonStore, GoalGpsEngine, GoalGpsScheduler] = Depends(_owner_guard),
    as_of: Annotated[str | None, Query(max_length=40)] = None,
    sync: bool = True,
    as_visitor: bool = False,
) -> DriftSnapshot:
    """Return current goal-drift alerts, alignment score, streaks, and per-goal momentum."""
    _, gps, scheduler = _require_owner(request, as_visitor=as_visitor)
    ref_dt = _parse_optional_iso(as_of) or scheduler.now()
    return gps.evaluate_drift(ref_dt, sync_store=sync)
