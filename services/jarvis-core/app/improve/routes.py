"""Safe Self-Improvement Loop HTTP routes & service wiring (SDT-JRV-008, R16/R22/R23).

Auto-discovered by ``app.core.launcher`` via ``register(app)`` under ``/v1/jarvis/improve``:
- Owner-only (``401`` missing/bad token, ``403`` visitor/remote):
  - ``GET  /v1/jarvis/improve/status``
  - ``POST /v1/jarvis/improve/propose``
  - ``POST /v1/jarvis/improve/evaluate``
  - ``POST /v1/jarvis/improve/canary/tick``
  - ``POST /v1/jarvis/improve/rollback``
  - ``GET  /v1/jarvis/improve/report/friday``
- Public sanitized summary (counts and aggregate metrics only, zero private content):
  - ``GET  /v1/jarvis/improve/public-summary``
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated, Any, Callable, Literal, Mapping

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from ..agents.approval_tray import APPROVAL_TRAY_DB, ApprovalTray
from ..core.api import caller_for
from ..core.owner import Caller, bearer_matches
from ..core.settings import REPO_ROOT
from .canary import CanaryMonitor, CanaryTelemetry, CanaryThresholds
from .fence import ApprovalMode, FenceViolationError, HarnessProposal, SafetyFence
from .gate import (
    DEFAULT_CANARIES_PATH,
    DEFAULT_EVALS_DIR,
    EvaluationGate,
    GateConfig,
    GateDecision,
    SplitEvalSnapshot,
    SplitEvaluator,
)
from .registry import (
    HARNESS_REGISTRY_DB,
    EvalSummary,
    HarnessNotFoundError,
    HarnessRegistry,
    RegistryError,
)
from .report import FridayReportGenerator

router = APIRouter(prefix="/v1/jarvis/improve", tags=["improve"])


class ImproveService:
    """Facade wiring SafetyFence, HarnessRegistry, EvaluationGate, CanaryMonitor, Report & ApprovalTray."""

    def __init__(
        self,
        *,
        home_dir: Path,
        repo_root: Path = REPO_ROOT,
        evals_dir: Path = DEFAULT_EVALS_DIR,
        canaries_path: Path | None = DEFAULT_CANARIES_PATH,
        approval_tray: ApprovalTray | None = None,
        owner_daily_cap_usd: float = 0.0,
        owner_claude_reserve: float = 0.8,
        gate_config: GateConfig | None = None,
        canary_thresholds: CanaryThresholds | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.home_dir = Path(home_dir)
        self.improve_dir = self.home_dir / "improve"
        self.improve_dir.mkdir(parents=True, exist_ok=True)
        self.clock = clock

        self.registry = HarnessRegistry(self.improve_dir / HARNESS_REGISTRY_DB, clock=clock)
        self.fence = SafetyFence(
            repo_root=repo_root,
            jarvis_home=self.home_dir,
            audit_log_path=self.improve_dir / "fence_violations.jsonl",
            on_violation=self.registry.record_fence_violation,
            owner_daily_cap_usd=owner_daily_cap_usd,
            owner_claude_reserve=owner_claude_reserve,
            clock=clock,
        )
        self.approval_tray = approval_tray or ApprovalTray(self.home_dir / APPROVAL_TRAY_DB, clock=clock)
        self.gate = EvaluationGate(
            registry=self.registry,
            fence=self.fence,
            approval_tray=self.approval_tray,
            evals_dir=evals_dir,
            canaries_path=canaries_path,
            config=gate_config,
        )
        self.canary = CanaryMonitor(
            self.registry,
            clock=clock,
            thresholds=canary_thresholds,
            lessons_dir=self.improve_dir / "lessons",
        )
        self.reporter = FridayReportGenerator(self.registry, clock=clock)


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class ProposalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: str = Field(min_length=1, max_length=40)
    kind: str = Field(min_length=1, max_length=40)
    change_summary: str = Field(min_length=1, max_length=500)
    target_paths: list[str] = Field(min_length=1)
    payload: dict[str, Any] = Field(default_factory=dict)
    target_suite: str = Field(default="recall", max_length=40)
    target_metric: str = Field(default="recall_at_5", max_length=80)
    subtype: str | None = Field(default=None, max_length=40)
    declared_approval: ApprovalMode | None = None
    before_tools: list[str] = Field(default_factory=list)
    after_tools: list[str] = Field(default_factory=list)
    as_visitor: bool = False

    def to_proposal(self) -> HarnessProposal:
        return HarnessProposal(
            agent=self.agent,
            kind=self.kind,
            change_summary=self.change_summary,
            target_paths=tuple(self.target_paths),
            payload=dict(self.payload),
            target_suite=self.target_suite,
            target_metric=self.target_metric,
            subtype=self.subtype,
            declared_approval=self.declared_approval,
            before_tools=tuple(self.before_tools),
            after_tools=tuple(self.after_tools),
        )


class FixtureSplitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suites: dict[str, dict[str, float]]
    cost_usd: float = 0.0
    tokens: int = 1000
    p95_latency_ms: float = 100.0
    privacy_pass: bool = True


class FixtureEvalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_dev: FixtureSplitIn
    candidate_dev: FixtureSplitIn
    baseline_holdout: FixtureSplitIn
    candidate_holdout: FixtureSplitIn


class EvaluateIn(ProposalIn):
    fixture_eval: FixtureEvalIn | None = None


class CanaryTickIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: str | None = Field(default=None, max_length=40)
    telemetry: dict[str, dict[str, Any]] = Field(default_factory=dict)
    now_ts: float | None = None
    as_visitor: bool = False


class RollbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: str = Field(min_length=1, max_length=40)
    to_version: int | None = Field(default=None, ge=1)
    reason: str = Field(default="manual owner rollback", min_length=1, max_length=300)
    as_visitor: bool = False


def _fixture_evaluator(fx: FixtureEvalIn) -> SplitEvaluator:
    def _eval(
        proposal: HarnessProposal | None,
        split: Literal["dev", "holdout"],
        suites: tuple[str, ...],
    ) -> SplitEvalSnapshot:
        if split == "dev":
            src = fx.baseline_dev if proposal is None else fx.candidate_dev
        else:
            src = fx.baseline_holdout if proposal is None else fx.candidate_holdout
        return SplitEvalSnapshot(
            split=split,
            suites={k: dict(v) for k, v in src.suites.items()},
            cost_usd=src.cost_usd,
            tokens=src.tokens,
            p95_latency_ms=src.p95_latency_ms,
            privacy_pass=src.privacy_pass,
        )

    return _eval


# ---------------------------------------------------------------------------
# Auth & app-state wiring (matches app/agents/routes.py fail-closed pattern)
# ---------------------------------------------------------------------------


def _ensure_service(app: FastAPI) -> ImproveService:
    svc = getattr(app.state, "jarvis_improve_service", None)
    if svc is None:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is None:
            raise HTTPException(503, detail="improvement service is not configured")
        wf = getattr(app.state, "jarvis_operator_workforce", None)
        tray = getattr(wf, "approval_tray", None) if wf is not None else None
        svc = ImproveService(
            home_dir=settings.home.resolve(),
            approval_tray=tray,
            owner_daily_cap_usd=settings.daily_cap_usd,
            owner_claude_reserve=settings.claude_reserve,
        )
        app.state.jarvis_improve_service = svc
    return svc


def _require_owner(
    request: Request,
    *,
    as_visitor: bool = False,
) -> tuple[Caller, ImproveService]:
    owner_token = getattr(request.app.state, "jarvis_owner_token", None)
    if owner_token:
        auth_header = request.headers.get("authorization")
        if not auth_header or not bearer_matches(auth_header, owner_token):
            raise HTTPException(401, detail="missing or invalid authorization token")

    qp_visitor = request.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    caller = caller_for(request, as_visitor=as_visitor or qp_visitor)
    if not caller.owner:
        raise HTTPException(403, detail="owner only")
    return caller, _ensure_service(request.app)


def _owner_guard(request: Request) -> tuple[Caller, ImproveService]:
    """Dependency guard executed BEFORE body validation so unauthorized callers always get 401/403."""
    return _require_owner(request)


def register(app: FastAPI, service: ImproveService | None = None) -> ImproveService | None:
    """Attach ``ImproveService`` to ``app.state`` and mount ``/v1/jarvis/improve`` routes."""
    if service is not None:
        app.state.jarvis_improve_service = service
    elif getattr(app.state, "jarvis_improve_service", None) is None:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is not None:
            wf = getattr(app.state, "jarvis_operator_workforce", None)
            tray = getattr(wf, "approval_tray", None) if wf is not None else None
            app.state.jarvis_improve_service = ImproveService(
                home_dir=settings.home.resolve(),
                approval_tray=tray,
                owner_daily_cap_usd=settings.daily_cap_usd,
                owner_claude_reserve=settings.claude_reserve,
            )
    app.include_router(router)
    return getattr(app.state, "jarvis_improve_service", None)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/public-summary")
def get_public_summary(request: Request) -> dict[str, Any]:
    """Public-safe sanitized summary (counts and aggregate metrics ONLY, zero private content)."""
    svc = _ensure_service(request.app)
    return svc.registry.public_summary()


@router.get("/status")
def get_improve_status(
    request: Request,
    _guard: tuple[Caller, ImproveService] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only operational status of the self-improvement loop."""
    _, svc = _require_owner(request, as_visitor=as_visitor)
    status = svc.registry.status_summary()
    status["approval_tray_pending"] = svc.approval_tray.pending_count()
    return status


@router.post("/propose")
def propose_harness_change(
    request: Request,
    body: ProposalIn = Body(...),
    _guard: tuple[Caller, ImproveService] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only proposal intake: validates against SafetyFence and records a ``proposed`` entry."""
    _, svc = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    proposal = body.to_proposal()
    try:
        fence_decision = svc.fence.validate_proposal(proposal)
    except FenceViolationError as exc:
        raise HTTPException(
            403,
            detail={
                "error": "fence_violation",
                "rule": exc.rule,
                "target": exc.target,
                "reason": exc.reason,
            },
        ) from None

    ev_placeholder = EvalSummary(
        target_metric=proposal.target_metric,
        before=0.0,
        after=0.0,
        suites_worse=0,
        privacy_pass=True,
        cost_delta_pct=0.0,
        target_suite=proposal.target_suite,
    )
    version_rec = svc.registry.record_candidate(
        agent=proposal.normalized_agent(),
        kind=fence_decision.kind,
        change_summary=proposal.change_summary,
        approval=fence_decision.approval,
        status="proposed",
        target_paths=fence_decision.normalized_paths,
        config=dict(proposal.payload),
        eval_summary=ev_placeholder,
        reason="proposed_awaiting_evaluation",
    )
    return {
        "fence": fence_decision.to_dict(),
        "version": version_rec.to_dict(),
    }


@router.post("/evaluate")
def evaluate_harness_change(
    request: Request,
    body: EvaluateIn = Body(...),
    _guard: tuple[Caller, ImproveService] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only two-metric gate evaluation: adopts into canary, queues owner tray, or rejects."""
    _, svc = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    proposal = body.to_proposal()
    evaluator = _fixture_evaluator(body.fixture_eval) if body.fixture_eval is not None else None
    try:
        decision: GateDecision = svc.gate.evaluate(proposal, evaluator=evaluator, raise_on_fence=True)
    except FenceViolationError as exc:
        raise HTTPException(
            403,
            detail={
                "error": "fence_violation",
                "rule": exc.rule,
                "target": exc.target,
                "reason": exc.reason,
            },
        ) from None
    return decision.to_dict()


@router.post("/canary/tick")
def tick_canary_window(
    request: Request,
    body: CanaryTickIn | None = Body(default=None),
    _guard: tuple[Caller, ImproveService] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only tick of active 24h canary monitors (auto-rollback on regression or promote stable)."""
    body_visitor = body.as_visitor if body is not None else False
    _, svc = _require_owner(request, as_visitor=as_visitor or body_visitor)
    tel_map: Mapping[str, CanaryTelemetry] = {
        k: CanaryTelemetry.from_dict(v) for k, v in (body.telemetry.items() if body is not None else ())
    }
    results = svc.canary.tick(
        telemetry_by_agent=tel_map,
        agent=body.agent if body is not None else None,
        now_ts=body.now_ts if body is not None else None,
    )
    return {
        "count": len(results),
        "results": [r.to_dict() for r in results],
    }


@router.post("/rollback")
def rollback_harness(
    request: Request,
    body: RollbackIn = Body(...),
    _guard: tuple[Caller, ImproveService] = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only one-command manual rollback to previous known-good harness version."""
    _, svc = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    try:
        restored, record = svc.registry.rollback(
            body.agent,
            to_version=body.to_version,
            trigger_id="MANUAL",
            reason=body.reason,
        )
    except HarnessNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except RegistryError as exc:
        raise HTTPException(409, detail=str(exc)) from None
    return {
        "restored": restored.to_dict(),
        "rollback": record.to_dict(),
    }


@router.get("/report/friday")
def get_friday_report(
    request: Request,
    _guard: tuple[Caller, ImproveService] = Depends(_owner_guard),
    window_days: Annotated[int, Query(ge=1, le=90)] = 7,
    format: Annotated[Literal["json", "markdown"], Query()] = "json",
    as_visitor: bool = False,
) -> Any:
    """Owner-only Friday Improvement Report (JSON with Markdown, or raw Markdown)."""
    _, svc = _require_owner(request, as_visitor=as_visitor)
    rep = svc.reporter.generate(window_days=window_days)
    if format == "markdown":
        return PlainTextResponse(rep.markdown, media_type="text/markdown; charset=utf-8")
    return rep.to_dict()
