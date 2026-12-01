"""Owner-only Decision & Mistake Ledger & Pre-Mortem Shield HTTP routes (SDT-SIM-001, R16, R20, R22).

Mounted under ``/v1/jarvis/ledger`` so OpenJarvis's bearer-token middleware protects every route
(401 without valid token), and ``caller_for(request)`` enforces loopback owner access (403 for
remote callers or ``as_visitor=true``). Ledger data is never exposed on any visitor route.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..core.api import caller_for
from .shield import PreMortemReport, check_premortem
from .store import (
    LEDGER_DB,
    SCHEMA_ID,
    DecisionLedgerStore,
    DuplicateEntryError,
    LedgerError,
    entry_to_dict,
)

Domain = Literal["career", "architecture", "time", "study", "product", "people"]

router = APIRouter(prefix="/v1/jarvis/ledger", tags=["ledger"])


class EntryCreateIn(BaseModel):
    """Input payload for ``POST /v1/jarvis/ledger/entries``.

    Matches ``sdt.decision-ledger/1`` ``Entry`` strictly (``extra="forbid"``). ``decision_id`` may
    be omitted to auto-allocate the next ``D-YYYYMMDD-NN`` for ``date``.
    """

    model_config = ConfigDict(extra="forbid")

    decision_id: str | None = Field(default=None, pattern=r"^D-[0-9]{8}-[0-9]{2}$")
    date: str = Field(..., pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    domain: Domain
    title: str = Field(..., min_length=1, max_length=160)
    options_considered: list[Annotated[str, Field(max_length=300)]] = Field(..., min_length=1)
    what_i_chose: str = Field(..., max_length=600)
    assumptions_made: list[Annotated[str, Field(max_length=300)]] = Field(default_factory=list)
    actual_outcome: str | None = Field(default=None, max_length=1000)
    mistake_root_cause: str | None = Field(default=None, max_length=600)
    rule_for_next_time: str | None = Field(default=None, max_length=300)
    tags: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list)


class PreMortemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal: str = Field(..., min_length=1, max_length=10_000)
    domain: Domain | None = None
    tags: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=20)
    k: int = Field(default=5, ge=1, le=20)


def _owner_ledger(request: Request, *, as_visitor: bool = False) -> DecisionLedgerStore:
    qp_visitor = request.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    if not caller_for(request, as_visitor=as_visitor or qp_visitor).owner:
        raise HTTPException(403, detail="owner only")
    store = getattr(request.app.state, "jarvis_decision_ledger", None)
    if store is None:
        settings = getattr(request.app.state, "jarvis_settings", None)
        if settings is None:
            raise HTTPException(503, detail="decision ledger is not configured")
        store = DecisionLedgerStore(settings.home.resolve() / LEDGER_DB)
        request.app.state.jarvis_decision_ledger = store
    return store


def register(app: FastAPI) -> None:
    """Attach the SQLite ledger store to ``app.state`` and mount ``/v1/jarvis/ledger`` routes."""
    settings = getattr(app.state, "jarvis_settings", None)
    if settings is not None and getattr(app.state, "jarvis_decision_ledger", None) is None:
        app.state.jarvis_decision_ledger = DecisionLedgerStore(settings.home.resolve() / LEDGER_DB)
    app.include_router(router)


@router.get("/entries")
def list_entries(
    request: Request,
    domain: Domain | None = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    has_mistake: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Return owner-private ledger entries in canonical ``sdt.decision-ledger/1`` envelope format."""
    store = _owner_ledger(request, as_visitor=as_visitor)
    entries = store.list_entries(domain=domain, tag=tag, has_mistake=has_mistake, limit=limit, offset=offset)
    return {"schema": SCHEMA_ID, "entries": [entry_to_dict(e) for e in entries]}


@router.get("/entries/{decision_id}")
def get_entry(decision_id: str, request: Request, as_visitor: bool = False) -> dict[str, Any]:
    """Fetch a single owner-private ledger entry by ``decision_id``."""
    store = _owner_ledger(request, as_visitor=as_visitor)
    entry = store.get(decision_id)
    if entry is None:
        raise HTTPException(404, detail=f"decision_id {decision_id} not found")
    return entry_to_dict(entry)


@router.post("/entries", status_code=201)
def create_entry(
    body: EntryCreateIn,
    request: Request,
    upsert: bool = False,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Validate and record a decision/mistake entry into the owner-private ledger."""
    store = _owner_ledger(request, as_visitor=as_visitor)
    payload = body.model_dump()
    try:
        if payload["decision_id"] is None:
            payload["decision_id"] = store.next_decision_id(payload["date"])
        saved = store.add(payload, upsert=upsert)
    except DuplicateEntryError as exc:
        raise HTTPException(409, detail=str(exc)) from None
    except (ValidationError, LedgerError) as exc:
        raise HTTPException(422, detail=str(exc)) from None
    return entry_to_dict(saved)


@router.post("/import")
def import_entries(
    payload: dict[str, Any],
    request: Request,
    replace: bool = False,
    as_visitor: bool = False,
) -> dict[str, int]:
    """Validate and import a ``sdt.decision-ledger/1`` JSON document."""
    store = _owner_ledger(request, as_visitor=as_visitor)
    try:
        return store.import_ledger(payload, replace=replace)
    except (ValidationError, LedgerError) as exc:
        raise HTTPException(422, detail=str(exc)) from None


@router.post("/premortem", response_model=PreMortemReport)
def premortem(body: PreMortemIn, request: Request, as_visitor: bool = False) -> PreMortemReport:
    """Run the Pre-Mortem Mistake Shield against the owner's historical Decision & Mistake Ledger."""
    store = _owner_ledger(request, as_visitor=as_visitor)
    return check_premortem(
        body.proposal,
        domain=body.domain,
        tags=body.tags,
        k=body.k,
        store=store,
    )
