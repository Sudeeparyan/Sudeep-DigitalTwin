"""Owner-only Self-Simulation & Calibration HTTP routes (SDT-SIM-002, R16, R20, R22).

Mounted under ``/v1/jarvis/simulation`` so OpenJarvis's bearer-token middleware enforces ``401``
without a valid token, and ``caller_for(request)`` enforces loopback owner-only access (``403``
for remote callers or ``as_visitor=true``). Registered automatically by ``app.core.launcher`` via
``register(app)``.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..core.api import caller_for
from ..ledger.store import LEDGER_DB, DecisionLedgerStore
from .calibration import (
    CalibrationError,
    CalibrationReport,
    calibration_report_for_store,
    resolve_receipt,
)
from .engine import (
    SCHEMA_ID,
    SIMULATION_DB,
    ReceiptNotFoundError,
    SelfSimulationEngine,
    SimulationError,
    SimulationResult,
    SimulationStore,
    receipt_to_dict,
)

Domain = Literal["career", "architecture", "time", "study", "product", "people"]
ModeInput = Literal[
    "decision_tree",
    "career_pivot",
    "project_bet",
    "habit_drift",
    "pre_mortem",
    "fork",
    "premortem",
    "conversation",
    "bandwidth",
    "architecture",
]

router = APIRouter(prefix="/v1/jarvis/simulation", tags=["simulation"])


class SimulationRunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=2000)
    mode: ModeInput = "decision_tree"
    horizon_days: int = Field(default=30, ge=1, le=365)
    weekly_hours: float = Field(default=20.0, gt=0.0, le=100.0)
    options: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=10)
    context: str | None = Field(default=None, max_length=4000)
    domain: Domain | None = None
    tags: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=20)
    decision_id: str | None = Field(default=None, pattern=r"^D-[0-9]{8}-[0-9]{2}$")
    seed: int | None = Field(default=None, ge=0)
    as_visitor: bool = False


class PredictionOutcomeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prediction_id: str = Field(..., min_length=1, max_length=80)
    happened: bool


class ResolveReceiptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    results: list[PredictionOutcomeIn] = Field(..., min_length=1)
    resolved_at: str | None = None
    as_visitor: bool = False


def _ensure_stores(app: FastAPI) -> tuple[SimulationStore, DecisionLedgerStore | None, SelfSimulationEngine]:
    settings = getattr(app.state, "jarvis_settings", None)
    sim_store = getattr(app.state, "jarvis_simulation_store", None)
    if sim_store is None:
        if settings is None:
            raise HTTPException(503, detail="simulation store is not configured")
        sim_store = SimulationStore(settings.home.resolve() / SIMULATION_DB)
        app.state.jarvis_simulation_store = sim_store

    ledger_store = getattr(app.state, "jarvis_decision_ledger", None)
    if ledger_store is None and settings is not None:
        ledger_store = DecisionLedgerStore(settings.home.resolve() / LEDGER_DB)
        app.state.jarvis_decision_ledger = ledger_store

    engine = getattr(app.state, "jarvis_simulation_engine", None)
    if engine is None:
        engine = SelfSimulationEngine(store=sim_store, ledger_store=ledger_store)
        app.state.jarvis_simulation_engine = engine
    elif engine.ledger_store is None and ledger_store is not None:
        engine.ledger_store = ledger_store
    return sim_store, ledger_store, engine


def _require_owner(request: Request, *, as_visitor: bool = False) -> tuple[SimulationStore, SelfSimulationEngine]:
    qp_visitor = request.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    if not caller_for(request, as_visitor=as_visitor or qp_visitor).owner:
        raise HTTPException(403, detail="owner only")
    sim_store, _, engine = _ensure_stores(request.app)
    return sim_store, engine


def register(app: FastAPI) -> None:
    """Attach the SQLite simulation store & engine to ``app.state`` and mount routes."""
    settings = getattr(app.state, "jarvis_settings", None)
    if settings is not None:
        _ensure_stores(app)
    app.include_router(router)


@router.post("/run", response_model=SimulationResult, status_code=201)
def run_simulation(body: SimulationRunIn, request: Request, as_visitor: bool = False) -> SimulationResult:
    """Run a 3-branch simulation across any of the 5 modes and persist its prediction receipt."""
    _, engine = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    try:
        return engine.simulate(
            body.question,
            mode=body.mode,
            horizon_days=body.horizon_days,
            weekly_hours=body.weekly_hours,
            options=body.options,
            context=body.context,
            domain=body.domain,
            tags=body.tags,
            decision_id=body.decision_id,
            seed=body.seed,
            persist=True,
        )
    except (SimulationError, ValidationError) as exc:
        raise HTTPException(422, detail=str(exc)) from None


@router.get("/receipts")
def list_receipts(
    request: Request,
    mode: Annotated[str | None, Query(max_length=40)] = None,
    resolved: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """List owner-private ``sdt.prediction-receipt/1`` records ordered newest-first."""
    store, _ = _require_owner(request, as_visitor=as_visitor)
    try:
        items = store.list_receipts(mode=mode, resolved=resolved, limit=limit, offset=offset)
    except SimulationError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    return {
        "schema": SCHEMA_ID,
        "count": len(items),
        "receipts": [receipt_to_dict(r) for r in items],
    }


@router.get("/receipts/{receipt_id}")
def get_receipt(receipt_id: str, request: Request, as_visitor: bool = False) -> dict[str, Any]:
    """Fetch a single owner-private ``sdt.prediction-receipt/1`` record by ``receipt_id``."""
    store, _ = _require_owner(request, as_visitor=as_visitor)
    receipt = store.get_receipt(receipt_id)
    if receipt is None:
        raise HTTPException(404, detail=f"receipt_id {receipt_id} not found")
    return receipt_to_dict(receipt)


@router.post("/receipts/{receipt_id}/resolve")
def resolve_receipt_route(
    receipt_id: str,
    body: ResolveReceiptIn,
    request: Request,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Resolve falsifiable predictions on ``receipt_id`` and record its Brier score."""
    store, _ = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    try:
        updated = resolve_receipt(
            store,
            receipt_id,
            [{"prediction_id": r.prediction_id, "happened": r.happened} for r in body.results],
            resolved_at=body.resolved_at,
        )
    except ReceiptNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except (CalibrationError, SimulationError, ValidationError) as exc:
        raise HTTPException(422, detail=str(exc)) from None
    return receipt_to_dict(updated)


@router.get("/calibration", response_model=CalibrationReport)
def get_calibration(
    request: Request,
    buckets: Annotated[int, Query(ge=2, le=20)] = 5,
    as_visitor: bool = False,
) -> CalibrationReport:
    """Return weekly Brier scores, ECE, and reliability buckets across resolved receipts."""
    store, _ = _require_owner(request, as_visitor=as_visitor)
    try:
        return calibration_report_for_store(store, num_buckets=buckets)
    except CalibrationError as exc:
        raise HTTPException(422, detail=str(exc)) from None


def register(app: Any) -> None:
    """Register both simulation and council sub-routers on the FastAPI app."""
    app.include_router(router)
    from .council.routes import router as council_router

    app.include_router(council_router)
