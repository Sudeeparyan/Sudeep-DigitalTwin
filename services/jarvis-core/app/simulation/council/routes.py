"""Owner-only Multi-Tier Council & `machine.events.json` HTTP routes (SDT-SIM-003, R16, R20, R22).

Mounted under `/v1/jarvis/simulation`:
- `POST /v1/jarvis/simulation/council` — runs multi-tier Council Mode with blind peer rankings,
  deterministic seeded RNG, and Chairman Synthesis.
- `POST /v1/jarvis/simulation/council/export-events` — exports a Council run (or runs Council
  from request inputs) into a strictly schema-valid `sdt.machine-events/1` JSON document.

Auth guard (defense in depth):
- Missing or invalid `Authorization: Bearer <owner_token>` -> `401 Unauthorized`
- Non-loopback client or `as_visitor=true` (query param or body) -> `403 Forbidden`

Exports `router` and `register(app)` cleanly so the Coordinator can wire it into the app
without this module mutating `launcher.py` or `app/simulation/routes.py`.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ...core.api import caller_for
from ...core.owner import Caller, bearer_matches
from ...ledger.store import LEDGER_DB, DecisionLedgerStore
from .council import CouncilError, CouncilRunner, CouncilRunResult
from .exporter import (
    MachineEventsExportError,
    export_council_events,
    serialize_machine_events,
)

Domain = Literal["career", "architecture", "time", "study", "product", "people"]
BackendMode = Literal["fixture", "router"]

router = APIRouter(prefix="/v1/jarvis/simulation", tags=["simulation-council"])


class CouncilRunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=2000)
    mode: str = Field(default="decision_tree", min_length=1, max_length=40)
    options: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=10)
    context: str | None = Field(default=None, max_length=4000)
    domain: Domain | None = None
    tags: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=20)
    seed: int | None = Field(default=None, ge=0)
    tiers: list[Annotated[str, Field(max_length=40)]] | None = Field(default=None, min_length=2, max_length=8)
    chair_tier: str | None = Field(default=None, max_length=40)
    backend: BackendMode = "fixture"
    switches: dict[str, Any] = Field(default_factory=dict)
    as_visitor: bool = False


class CouncilExportEventsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    council_result: CouncilRunResult | None = None
    question: str | None = Field(default=None, min_length=1, max_length=2000)
    mode: str = Field(default="decision_tree", min_length=1, max_length=40)
    options: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=10)
    context: str | None = Field(default=None, max_length=4000)
    domain: Domain | None = None
    tags: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=20)
    seed: int | None = Field(default=None, ge=0)
    tiers: list[Annotated[str, Field(max_length=40)]] | None = Field(default=None, min_length=2, max_length=8)
    chair_tier: str | None = Field(default=None, max_length=40)
    backend: BackendMode = "fixture"
    switches: dict[str, Any] = Field(default_factory=dict)
    machine: str = Field(default="council-chamber", max_length=80, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    as_visitor: bool = False


def _ensure_runner(app: FastAPI) -> CouncilRunner:
    runner = getattr(app.state, "jarvis_council_runner", None)
    jarvis_router = getattr(app.state, "jarvis_router", None)
    ledger_store = getattr(app.state, "jarvis_decision_ledger", None)
    settings = getattr(app.state, "jarvis_settings", None)
    if ledger_store is None and settings is not None:
        ledger_store = DecisionLedgerStore(settings.home.resolve() / LEDGER_DB)
        app.state.jarvis_decision_ledger = ledger_store

    if runner is None:
        runner = CouncilRunner(router=jarvis_router, ledger_store=ledger_store)
        app.state.jarvis_council_runner = runner
    else:
        if runner.router is None and jarvis_router is not None:
            runner.router = jarvis_router
        if runner.ledger_store is None and ledger_store is not None:
            runner.ledger_store = ledger_store
    return runner


def _require_owner(request: Request, *, as_visitor: bool = False) -> tuple[Caller, CouncilRunner]:
    owner_token = getattr(request.app.state, "jarvis_owner_token", None)
    if not owner_token or not bearer_matches(request.headers.get("authorization"), owner_token):
        raise HTTPException(401, detail="missing or invalid bearer token")
    qp_visitor = request.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    caller = caller_for(request, as_visitor=as_visitor or qp_visitor)
    if not caller.owner:
        raise HTTPException(403, detail="owner only")
    return caller, _ensure_runner(request.app)


def register(app: FastAPI) -> None:
    """Attach a `CouncilRunner` to `app.state` and mount the Council routes idempotently."""
    _ensure_runner(app)
    existing_paths = {getattr(route, "path", None) for route in app.routes}
    if "/v1/jarvis/simulation/council" not in existing_paths:
        app.include_router(router)


@router.post("/council", response_model=CouncilRunResult)
def run_council_route(
    body: CouncilRunIn,
    request: Request,
    as_visitor: bool = False,
) -> CouncilRunResult:
    """Run multi-tier Council Mode with blind peer rankings and Chairman Synthesis."""
    caller, runner = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    try:
        return runner.run(
            body.question,
            mode=body.mode,
            options=body.options,
            context=body.context,
            domain=body.domain,
            tags=body.tags,
            seed=body.seed,
            tiers=body.tiers,
            chair_tier=body.chair_tier,
            backend=body.backend,
            switches=body.switches,
            caller=caller,
        )
    except (CouncilError, ValidationError) as exc:
        raise HTTPException(422, detail=str(exc)) from None


@router.post("/council/export-events")
def export_council_events_route(
    body: CouncilExportEventsIn,
    request: Request,
    as_visitor: bool = False,
) -> Response:
    """Export a Council run into canonical byte-deterministic `sdt.machine-events/1` JSON."""
    caller, runner = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    try:
        if body.council_result is not None:
            result = body.council_result
        elif body.question is not None:
            result = runner.run(
                body.question,
                mode=body.mode,
                options=body.options,
                context=body.context,
                domain=body.domain,
                tags=body.tags,
                seed=body.seed,
                tiers=body.tiers,
                chair_tier=body.chair_tier,
                backend=body.backend,
                switches=body.switches,
                caller=caller,
            )
        else:
            raise HTTPException(422, detail="provide either 'council_result' or 'question'")

        doc = export_council_events(result, machine=body.machine)
        raw_json = serialize_machine_events(doc)
        return Response(content=raw_json, media_type="application/json")
    except HTTPException:
        raise
    except (CouncilError, MachineEventsExportError, ValidationError) as exc:
        raise HTTPException(422, detail=str(exc)) from None
