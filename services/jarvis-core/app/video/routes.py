"""Video Memory HTTP routes under ``/v1/jarvis/video`` (SDT-JRV-011; doc 14 §4, AGENTS.md R25).

- Capture, queue, watch, and selective Takeout import are **owner-only** (HTTP 403 for visitors
  or non-loopback requests).
- ``GET /v1/jarvis/video/recall`` checks the caller's index: the owner searches ``owner_index``
  and receives timestamped ``youtu.be/<id>?t=<seconds>`` moments; visitors (or ``as_visitor=true``)
  search ONLY ``public_index`` and never see unpromoted watch notes.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from ..core.api import caller_for
from ..core.budget import BudgetExceeded
from ..core.owner import Caller
from .service import VideoMemoryService
from .transcriber import CloudWhisperForbidden, TranscriptionError

router = APIRouter(prefix="/v1/jarvis/video", tags=["video"])


class VideoCaptureIn(BaseModel):
    url: str = Field(min_length=8, max_length=1000)
    intent: str = Field(default="", max_length=500)
    depth: Literal["skim", "watch", "deep"] = "skim"
    title: str = Field(default="", max_length=300)
    channel: str = Field(default="", max_length=200)


class WatchIn(BaseModel):
    source: str = Field(min_length=1, max_length=1000)
    depth: Literal["skim", "watch", "deep"] | None = None
    intent: str = Field(default="", max_length=500)
    start: str | float | None = None
    end: str | float | None = None
    title: str | None = Field(default=None, max_length=300)
    channel: str | None = Field(default=None, max_length=200)
    captions_path: str | None = Field(default=None, max_length=1000)
    captions_text: str | None = Field(default=None, max_length=500_000)
    captions_format: Literal["vtt", "srt"] = "vtt"
    duration_s: float | None = Field(default=None, ge=0)
    max_frames: int | None = Field(default=None, ge=1, le=40)
    resolution: int | None = Field(default=None, ge=128, le=1920)
    allow_cloud_whisper: bool = False
    cloud_backend: Literal["groq", "openai"] | None = None
    tags: list[str] = Field(default_factory=list, max_length=15)


class TakeoutImportIn(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    include_ids: list[str] = Field(default_factory=list, max_length=500)
    depth: Literal["skim", "watch", "deep"] = "skim"
    intent: str = Field(default="", max_length=500)


def _service(request: Request) -> VideoMemoryService:
    svc = getattr(request.app.state, "jarvis_video", None)
    if svc is None:
        settings = getattr(request.app.state, "jarvis_settings", None)
        if settings is None:
            raise HTTPException(503, detail="video memory service is not configured")
        svc = VideoMemoryService(
            settings,
            memory=getattr(request.app.state, "jarvis_memory", None),
            public_memory=getattr(request.app.state, "jarvis_public_memory", None),
            ledger=getattr(request.app.state, "jarvis_ledger", None),
        )
        request.app.state.jarvis_video = svc
    return svc


def _require_owner(request: Request) -> tuple[Caller, VideoMemoryService]:
    caller = caller_for(request)
    if not caller.owner:
        raise HTTPException(403, detail="owner only")
    return caller, _service(request)


@router.post("/capture", status_code=201)
def capture_video_url(body: VideoCaptureIn, request: Request) -> dict[str, Any]:
    caller, svc = _require_owner(request)
    try:
        item = svc.capture_url(
            body.url,
            intent=body.intent,
            depth=body.depth,
            title=body.title,
            channel=body.channel,
            caller=caller,
        )
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    return item.to_dict()


@router.get("/queue")
def list_video_queue(
    request: Request,
    status: Annotated[str | None, Query(max_length=32)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    caller, svc = _require_owner(request)
    items = svc.list_queue(status=status, limit=limit, caller=caller)
    return {"count": len(items), "items": [it.to_dict() for it in items]}


@router.post("/watch", status_code=201)
def watch_video(body: WatchIn, request: Request) -> dict[str, Any]:
    caller, svc = _require_owner(request)
    try:
        res = svc.watch(
            body.source,
            depth=body.depth,
            intent=body.intent,
            start=body.start,
            end=body.end,
            title=body.title,
            channel=body.channel,
            captions_path=body.captions_path,
            captions_text=body.captions_text,
            captions_format=body.captions_format,
            duration_s=body.duration_s,
            max_frames=body.max_frames,
            resolution=body.resolution,
            allow_cloud_whisper=body.allow_cloud_whisper,
            cloud_backend=body.cloud_backend,
            tags=body.tags,
            caller=caller,
        )
    except CloudWhisperForbidden as exc:
        raise HTTPException(403, detail=str(exc)) from None
    except BudgetExceeded as exc:
        raise HTTPException(402, detail=str(exc)) from None
    except FileNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except (ValueError, TranscriptionError) as exc:
        raise HTTPException(422, detail=str(exc)) from None
    return res.to_dict()


@router.post("/takeout")
def import_takeout(body: TakeoutImportIn, request: Request) -> dict[str, Any]:
    caller, svc = _require_owner(request)
    try:
        return svc.import_takeout(
            body.path,
            body.include_ids,
            depth=body.depth,
            intent=body.intent,
            caller=caller,
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from None


@router.get("/recall")
def recall_video(
    request: Request,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    k: Annotated[int, Query(ge=1, le=20)] = 5,
    as_visitor: bool = False,
) -> dict[str, Any]:
    caller = caller_for(request, as_visitor)
    svc = _service(request)
    moments = svc.recall(q, caller=caller, k=k)
    return {
        "scope": "owner" if caller.owner else "public",
        "query": q,
        "moments": [m.to_dict() for m in moments],
    }


def register(app) -> None:
    """Attach :class:`VideoMemoryService` and mount ``/v1/jarvis/video`` (called by ``launcher.build_app``)."""
    settings = getattr(app.state, "jarvis_settings", None)
    if settings is not None and getattr(app.state, "jarvis_video", None) is None:
        memory = getattr(app.state, "jarvis_memory", None)
        if memory is not None:
            app.state.jarvis_video = VideoMemoryService(
                settings,
                memory=memory,
                public_memory=getattr(app.state, "jarvis_public_memory", None),
                ledger=getattr(app.state, "jarvis_ledger", None),
            )
    app.include_router(router)
