"""Operator Agent Workforce & Approval Tray HTTP routes (SDT-JRV-007, R16/R18/R22/R23).

Auto-discovered by ``app.core.launcher`` via ``register(app)`` under ``/v1/jarvis/agents``:
- Owner-only (``401`` missing/bad token, ``403`` visitor/remote):
  - ``GET  /v1/jarvis/agents/roster``
  - ``POST /v1/jarvis/agents/{agent_id}/run``
  - ``GET  /v1/jarvis/agents/approvals``
  - ``POST /v1/jarvis/agents/approvals/{item_id}/approve``
  - ``POST /v1/jarvis/agents/approvals/{item_id}/reject``
  - ``GET  /v1/jarvis/agents/budgets``
- Public-safe sanitized telemetry (``sdt.agent-telemetry/1``, ``audience: "public"``, ``task: null``):
  - ``GET  /v1/jarvis/agents/telemetry``
"""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from ..core.api import caller_for
from ..core.owner import Caller, bearer_matches
from .approval_tray import (
    ApprovalNotFoundError,
    ApprovalOwnerOnlyError,
    ApprovalStateError,
    ApprovalStatus,
    ApprovalTrayError,
)
from .operators import OperatorWorkforce
from .policy import (
    AgentBudgetExceededError,
    ApprovalRequiredError,
    ToolNotAllowedError,
    UnknownOperatorError,
    normalize_agent_id,
)

router = APIRouter(prefix="/v1/jarvis/agents", tags=["agents"])


class RunAgentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixture: dict[str, Any] | None = None
    as_visitor: bool = False


class ApprovalDecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_note: str = Field(default="", max_length=500)
    as_visitor: bool = False


def _ensure_workforce(app: FastAPI) -> OperatorWorkforce:
    wf = getattr(app.state, "jarvis_operator_workforce", None)
    if wf is None:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is None:
            raise HTTPException(503, detail="operator workforce is not configured")
        wf = OperatorWorkforce(home_dir=settings.home.resolve(), tz=settings.timezone)
        app.state.jarvis_operator_workforce = wf
    return wf


def _require_owner(
    request: Request,
    *,
    as_visitor: bool = False,
) -> tuple[Caller, OperatorWorkforce]:
    owner_token = getattr(request.app.state, "jarvis_owner_token", None)
    if owner_token:
        auth_header = request.headers.get("authorization")
        if not auth_header or not bearer_matches(auth_header, owner_token):
            raise HTTPException(401, detail="missing or invalid authorization token")

    qp_visitor = request.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    caller = caller_for(request, as_visitor=as_visitor or qp_visitor)
    if not caller.owner:
        raise HTTPException(403, detail="owner only")
    return caller, _ensure_workforce(request.app)


def _owner_guard(request: Request) -> tuple[Caller, OperatorWorkforce]:
    """Dependency guard executed before body validation so visitors always get 401/403."""
    return _require_owner(request)


def register(app: FastAPI, workforce: OperatorWorkforce | None = None) -> OperatorWorkforce | None:
    """Attach the OperatorWorkforce to ``app.state`` and mount ``/v1/jarvis/agents`` routes."""
    if workforce is not None:
        app.state.jarvis_operator_workforce = workforce
    elif getattr(app.state, "jarvis_operator_workforce", None) is None:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is not None:
            app.state.jarvis_operator_workforce = OperatorWorkforce(
                home_dir=settings.home.resolve(),
                tz=settings.timezone,
            )
    app.include_router(router)
    return getattr(app.state, "jarvis_operator_workforce", None)


@router.get("/telemetry")
def get_sanitized_telemetry(request: Request) -> dict[str, Any]:
    """Public-safe sanitized ``sdt.agent-telemetry/1`` feed.

    Returns generic robot states and fuel counters only (``audience: "public"``, ``task: null``
    for every agent). NEVER exposes private notes, drafts, alerts, or owner-only task titles.
    """
    wf = _ensure_workforce(request.app)
    return wf.telemetry_snapshot(audience="public")


@router.get("/roster")
def get_operator_roster(
    request: Request,
    _guard: tuple[Caller, OperatorWorkforce] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only roster of the 6 Operator Agents, MCP allowlists, schedules, and budgets."""
    _, wf = _require_owner(request, as_visitor=as_visitor)
    items = wf.roster()
    return {
        "count": len(items),
        "agents": items,
    }


@router.post("/{agent_id}/run")
def run_operator_agent(
    agent_id: str,
    request: Request,
    body: RunAgentIn | None = Body(default=None),
    _guard: tuple[Caller, OperatorWorkforce] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only trigger for an Operator Agent's deterministic morning job."""
    body_visitor = body.as_visitor if body is not None else False
    _, wf = _require_owner(request, as_visitor=as_visitor or body_visitor)
    try:
        result = wf.run_agent(agent_id, fixture=body.fixture if body is not None else None)
    except UnknownOperatorError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except AgentBudgetExceededError as exc:
        raise HTTPException(429, detail=str(exc)) from None
    except (ToolNotAllowedError, ApprovalRequiredError) as exc:
        raise HTTPException(403, detail=str(exc)) from None
    return result.to_dict()


@router.get("/approvals")
def list_approvals(
    request: Request,
    _guard: tuple[Caller, OperatorWorkforce] = Depends(_owner_guard),
    status: Annotated[ApprovalStatus | None, Query()] = None,
    agent_id: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only listing of Approval Tray drafts."""
    caller, wf = _require_owner(request, as_visitor=as_visitor)
    normalized_agent: str | None = None
    if agent_id:
        try:
            normalized_agent = normalize_agent_id(agent_id)
        except UnknownOperatorError as exc:
            raise HTTPException(404, detail=str(exc)) from None
    try:
        items = wf.approval_tray.list_items(
            caller=caller,
            status=status,
            agent_id=normalized_agent,
            limit=limit,
        )
    except ApprovalOwnerOnlyError as exc:
        raise HTTPException(403, detail=str(exc)) from None
    except ApprovalTrayError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    return {
        "count": len(items),
        "items": [it.to_dict() for it in items],
    }


@router.post("/approvals/{item_id}/approve")
def approve_draft(
    item_id: str,
    request: Request,
    body: ApprovalDecisionIn | None = Body(default=None),
    _guard: tuple[Caller, OperatorWorkforce] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only approval of a pending Approval Tray draft."""
    body_visitor = body.as_visitor if body is not None else False
    caller, wf = _require_owner(request, as_visitor=as_visitor or body_visitor)
    note = body.decision_note if body is not None else ""
    try:
        item = wf.approval_tray.approve(item_id, caller=caller, decision_note=note)
    except ApprovalOwnerOnlyError as exc:
        raise HTTPException(403, detail=str(exc)) from None
    except ApprovalNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except ApprovalStateError as exc:
        raise HTTPException(409, detail=str(exc)) from None
    return item.to_dict()


@router.post("/approvals/{item_id}/reject")
def reject_draft(
    item_id: str,
    request: Request,
    body: ApprovalDecisionIn | None = Body(default=None),
    _guard: tuple[Caller, OperatorWorkforce] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only rejection of a pending Approval Tray draft."""
    body_visitor = body.as_visitor if body is not None else False
    caller, wf = _require_owner(request, as_visitor=as_visitor or body_visitor)
    note = body.decision_note if body is not None else ""
    try:
        item = wf.approval_tray.reject(item_id, caller=caller, decision_note=note)
    except ApprovalOwnerOnlyError as exc:
        raise HTTPException(403, detail=str(exc)) from None
    except ApprovalNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except ApprovalStateError as exc:
        raise HTTPException(409, detail=str(exc)) from None
    return item.to_dict()


@router.get("/budgets")
def get_agent_budgets(
    request: Request,
    _guard: tuple[Caller, OperatorWorkforce] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only per-agent daily budget breakdown (tokens, tool calls, cloud USD)."""
    _, wf = _require_owner(request, as_visitor=as_visitor)
    return wf.budgets.summary()
