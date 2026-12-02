"""FastAPI routes for Reel-Scout & Studio-Cam video agents (SDT-JRV-012; doc 14 §6–7, R16/R25).

Exposes ``register(app)`` and ``register_video_agent_routes(app)`` cleanly without modifying
``app/agents/routes.py``.

Owner-only endpoints (``401`` missing/invalid token, ``403`` visitor/remote):
- ``POST /v1/jarvis/reel-scout/run``      — Run 01:00 nightly skim job (supports ``force``)
- ``GET  /v1/jarvis/reel-scout/status``   — Schedule, budget, and queue status
- ``GET  /v1/jarvis/reel-scout/briefing`` — Morning briefing digest of overnight skims
- ``GET  /v1/jarvis/reel-scout/hooks``    — Owner-private Hook Library entries
- ``POST /v1/jarvis/studio/release``      — Trigger Brag Studio job for a public non-fork release
- ``POST /v1/jarvis/studio/publish``      — Hard-gated dry-run publish (requires Approval Tray approval)
- ``GET  /v1/jarvis/studio/jobs``         — List Studio-Cam jobs & self-watch metrics
- ``GET  /v1/jarvis/studio/audits``       — List publish audit records
- ``GET  /v1/jarvis/studio/status``       — Budget, hook blueprint, and pending approvals

Public-safe sanitized telemetry:
- ``GET  /v1/jarvis/reel-scout/hooks/stats`` — Aggregate structural pattern stats ONLY (zero watch history).
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from ...core.api import caller_for
from ...core.owner import Caller, bearer_matches
from ...video.service import VideoMemoryService
from ..reel_scout.hooks import (
    HOOK_LIBRARY_DB,
    HookLibrary,
    HookLibraryError,
    HookLibraryOwnerOnlyError,
)
from ..reel_scout.job import BlockedUrlError, ReelScoutJob
from .job import (
    DEFAULT_OWNER_LOGIN,
    PublishApprovalError,
    ReleaseEvent,
    RepoEligibilityError,
    StudioBudgetExceededError,
    StudioCamJob,
)

reel_scout_router = APIRouter(prefix="/v1/jarvis/reel-scout", tags=["reel-scout"])
studio_router = APIRouter(prefix="/v1/jarvis/studio", tags=["studio"])


class ReelScoutRunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    force: bool = False
    as_visitor: bool = False


class StudioReleaseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo: str = Field(min_length=1, max_length=100)
    release_tag: str = Field(default="v1.0.0", min_length=1, max_length=60)
    owner: str = Field(default=DEFAULT_OWNER_LOGIN, max_length=80)
    visibility: str = Field(default="public", max_length=20)
    is_fork: bool = False
    owner_authored: bool = True
    private: bool = False
    kind: str = Field(default="original", max_length=20)
    upstream: str | None = Field(default=None, max_length=200)
    url: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=500)
    language: str = Field(default="Python", max_length=60)
    languages: dict[str, int] = Field(default_factory=dict)
    stars: int = Field(default=0, ge=0)
    forks: int = Field(default=0, ge=0)
    dirs: list[str] = Field(default_factory=list, max_length=30)
    key_files: list[str] = Field(default_factory=list, max_length=30)
    format: Literal["landscape", "vertical", "square"] = "landscape"
    tags: list[str] = Field(default_factory=list, max_length=15)
    max_retries: int = Field(default=2, ge=0, le=2)
    as_visitor: bool = False


class StudioPublishIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_item_id: str = Field(min_length=1, max_length=80)
    dry_run: bool = True
    release_tag: str | None = Field(default=None, max_length=40)
    as_visitor: bool = False


def _ensure_hook_library(app: FastAPI) -> HookLibrary:
    lib = getattr(app.state, "jarvis_hook_library", None)
    if lib is None:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is None:
            raise HTTPException(503, detail="hook library is not configured")
        lib = HookLibrary(settings.home.resolve() / HOOK_LIBRARY_DB)
        app.state.jarvis_hook_library = lib
    return lib


def _ensure_reel_scout(app: FastAPI) -> ReelScoutJob:
    job = getattr(app.state, "jarvis_reel_scout", None)
    if job is None:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is None:
            raise HTTPException(503, detail="reel-scout is not configured")
        video_svc = getattr(app.state, "jarvis_video", None)
        if video_svc is None:
            video_svc = VideoMemoryService(
                settings,
                memory=getattr(app.state, "jarvis_memory", None),
                public_memory=getattr(app.state, "jarvis_public_memory", None),
                ledger=getattr(app.state, "jarvis_ledger", None),
            )
            app.state.jarvis_video = video_svc
        job = ReelScoutJob(
            video_service=video_svc,
            hook_library=_ensure_hook_library(app),
            tz=settings.timezone,
        )
        app.state.jarvis_reel_scout = job
    return job


def _ensure_studio_cam(app: FastAPI) -> StudioCamJob:
    job = getattr(app.state, "jarvis_studio_cam", None)
    if job is None:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is None:
            raise HTTPException(503, detail="studio-cam is not configured")
        wf = getattr(app.state, "jarvis_operator_workforce", None)
        tray = wf.approval_tray if wf is not None else None
        job = StudioCamJob(
            home_dir=settings.home.resolve(),
            approval_tray=tray,
            hook_library=_ensure_hook_library(app),
            tz=settings.timezone,
        )
        app.state.jarvis_studio_cam = job
    return job


def _require_owner(request: Request, *, as_visitor: bool = False) -> Caller:
    owner_token = getattr(request.app.state, "jarvis_owner_token", None)
    if owner_token:
        auth_header = request.headers.get("authorization")
        if not auth_header or not bearer_matches(auth_header, owner_token):
            raise HTTPException(401, detail="missing or invalid authorization token")
    qp_visitor = request.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    caller = caller_for(request, as_visitor=as_visitor or qp_visitor)
    if not caller.owner:
        raise HTTPException(403, detail="owner only")
    return caller


def _owner_guard(request: Request) -> Caller:
    return _require_owner(request)


# ------------------------------------------------------------------ Reel-Scout Routes


@reel_scout_router.get("/hooks/stats")
def get_public_hook_stats(request: Request) -> dict[str, Any]:
    """Public-safe sanitized structural hook statistics ONLY (no private watch history)."""
    return _ensure_hook_library(request.app).public_stats()


@reel_scout_router.get("/hooks")
def list_hook_entries(
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    pattern: Annotated[str | None, Query(max_length=40)] = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only listing of private Hook Library entries."""
    caller = _require_owner(request, as_visitor=as_visitor)
    try:
        entries = _ensure_hook_library(request.app).list_entries(
            caller=caller,
            pattern=pattern,
            tag=tag,
            limit=limit,
        )
    except HookLibraryOwnerOnlyError as exc:
        raise HTTPException(403, detail=str(exc)) from None
    except HookLibraryError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    return {
        "count": len(entries),
        "entries": [e.to_dict() for e in entries],
    }


@reel_scout_router.get("/status")
def get_reel_scout_status(
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only Reel-Scout schedule, queue, and daily budget status."""
    _require_owner(request, as_visitor=as_visitor)
    return _ensure_reel_scout(request.app).status()


@reel_scout_router.get("/briefing")
def get_reel_scout_briefing(
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    day: Annotated[str | None, Query(max_length=16)] = None,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only morning briefing digest prepared by the 01:00 nightly skim."""
    caller = _require_owner(request, as_visitor=as_visitor)
    return _ensure_reel_scout(request.app).get_briefing_digest(day=day, caller=caller)


@reel_scout_router.post("/run")
def run_reel_scout(
    request: Request,
    body: ReelScoutRunIn | None = Body(default=None),
    _guard: Caller = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only trigger for Reel-Scout 01:00 nightly skim job."""
    body_visitor = body.as_visitor if body is not None else False
    caller = _require_owner(request, as_visitor=as_visitor or body_visitor)
    try:
        res = _ensure_reel_scout(request.app).run_nightly_skim(
            force=body.force if body is not None else False,
            caller=caller,
        )
    except BlockedUrlError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except PermissionError as exc:
        raise HTTPException(403, detail=str(exc)) from None
    return res.to_dict()


# ------------------------------------------------------------------ Studio-Cam Routes


@studio_router.get("/status")
def get_studio_status(
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only Studio-Cam budget, Hook Library blueprint, and pending approval count."""
    _require_owner(request, as_visitor=as_visitor)
    return _ensure_studio_cam(request.app).status()


@studio_router.get("/jobs")
def list_studio_jobs(
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only list of Studio-Cam render jobs and self-watch scores."""
    caller = _require_owner(request, as_visitor=as_visitor)
    items = _ensure_studio_cam(request.app).list_jobs(caller=caller, limit=limit)
    return {"count": len(items), "jobs": items}


@studio_router.get("/audits")
def list_studio_audits(
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only list of Studio-Cam publish audit records."""
    caller = _require_owner(request, as_visitor=as_visitor)
    items = _ensure_studio_cam(request.app).list_audits(caller=caller, limit=limit)
    return {"count": len(items), "audits": items}


@studio_router.post("/release", status_code=201)
def trigger_studio_release(
    body: StudioReleaseIn,
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only release trigger: R25 repo check -> render -> self-watch -> Approval Tray item."""
    caller = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    event = ReleaseEvent.from_mapping(body.model_dump(exclude={"max_retries", "as_visitor"}))
    try:
        res = _ensure_studio_cam(request.app).run_for_release(
            event,
            max_retries=body.max_retries,
            caller=caller,
        )
    except RepoEligibilityError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except StudioBudgetExceededError as exc:
        raise HTTPException(429, detail=str(exc)) from None
    except PermissionError as exc:
        raise HTTPException(403, detail=str(exc)) from None
    return res.to_dict()


@studio_router.post("/publish")
def publish_studio_trailer(
    body: StudioPublishIn,
    request: Request,
    _guard: Caller = Depends(_owner_guard),
    as_visitor: bool = False,
) -> dict[str, Any]:
    """Owner-only publish endpoint; hard-blocked unless Approval Tray item is explicitly approved."""
    caller = _require_owner(request, as_visitor=as_visitor or body.as_visitor)
    try:
        res = _ensure_studio_cam(request.app).publish_trailer(
            body.approval_item_id,
            caller=caller,
            dry_run=body.dry_run,
            release_tag=body.release_tag,
        )
    except PublishApprovalError as exc:
        raise HTTPException(403, detail=str(exc)) from None
    return res.to_dict()


def register_video_agent_routes(
    app: FastAPI,
    *,
    reel_scout: ReelScoutJob | None = None,
    studio_cam: StudioCamJob | None = None,
    hook_library: HookLibrary | None = None,
) -> dict[str, Any]:
    """Mount ``/v1/jarvis/reel-scout/*`` and ``/v1/jarvis/studio/*`` cleanly on ``app``."""
    if hook_library is not None:
        app.state.jarvis_hook_library = hook_library
    if reel_scout is not None:
        app.state.jarvis_reel_scout = reel_scout
        if getattr(app.state, "jarvis_hook_library", None) is None:
            app.state.jarvis_hook_library = reel_scout.hook_library
    if studio_cam is not None:
        app.state.jarvis_studio_cam = studio_cam
        if getattr(app.state, "jarvis_hook_library", None) is None:
            app.state.jarvis_hook_library = studio_cam.hook_library

    app.include_router(reel_scout_router)
    app.include_router(studio_router)
    return {
        "hook_library": getattr(app.state, "jarvis_hook_library", None),
        "reel_scout": getattr(app.state, "jarvis_reel_scout", None),
        "studio_cam": getattr(app.state, "jarvis_studio_cam", None),
    }


def register(
    app: FastAPI,
    *,
    reel_scout: ReelScoutJob | None = None,
    studio_cam: StudioCamJob | None = None,
    hook_library: HookLibrary | None = None,
) -> dict[str, Any]:
    """Auto-discovery entrypoint compatible with ``app.core.launcher``."""
    return register_video_agent_routes(
        app,
        reel_scout=reel_scout,
        studio_cam=studio_cam,
        hook_library=hook_library,
    )
