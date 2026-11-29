"""Knowledge Vault routes under ``/v1/jarvis/memory`` (SDT-JRV-002).

Capture, voice and sync write to the owner's vault: owner only. Search answers everyone, from the caller's own index:
the owner searches the whole vault, a visitor (or the owner with ``as_visitor``) only the public index.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..core.api import caller_for
from ..ingest.voice import MAX_AUDIO_BYTES, suffix_for
from .vault import TAG, VaultError

router = APIRouter(prefix="/v1/jarvis/memory", tags=["memory"])


class CaptureIn(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)
    title: str | None = Field(default=None, max_length=120)
    tags: list[Annotated[str, Field(pattern=TAG)]] = Field(default_factory=list, max_length=10)


def _owner_memory(request: Request):
    if not caller_for(request).owner:
        raise HTTPException(403, detail="owner only")
    memory = getattr(request.app.state, "jarvis_memory", None)
    if memory is None:
        raise HTTPException(503, detail="the knowledge vault is not open")
    return memory


@router.post("/capture", status_code=201)
def capture(body: CaptureIn, request: Request) -> dict:
    memory = _owner_memory(request)
    try:
        return memory.capture(body.text, title=body.title, tags=body.tags, source="jarvis-api")
    except VaultError as e:
        raise HTTPException(422, detail=str(e)) from None


@router.post("/voice")
async def voice(request: Request, title: Annotated[str | None, Query(max_length=120)] = None):
    """Send the recording as the request body with an ``audio/*`` content type (webm, ogg, mp3, m4a, wav, flac)."""
    memory = _owner_memory(request)
    suffix = suffix_for(request.headers.get("content-type"))
    if suffix is None:
        raise HTTPException(415, detail="send the recording with an audio content type (webm, ogg, mp3, m4a, wav, flac)")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_AUDIO_BYTES:
        raise HTTPException(413, detail="recording too large")
    data = bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data) > MAX_AUDIO_BYTES:
            raise HTTPException(413, detail="recording too large")
    try:
        out = await run_in_threadpool(memory.capture_voice, bytes(data), suffix, title=title)
    except ValueError as e:
        raise HTTPException(422, detail=str(e)) from None
    return JSONResponse(out, status_code=201 if out["transcribed"] else 202)


@router.get("/search")
def search(request: Request, q: Annotated[str, Query(min_length=1, max_length=500)],
           k: Annotated[int, Query(ge=1, le=20)] = 5, as_visitor: bool = False) -> dict:
    caller = caller_for(request, as_visitor)
    st = request.app.state
    memory = getattr(st, "jarvis_memory", None) if caller.owner else getattr(st, "jarvis_public_memory", None)
    if memory is None:
        raise HTTPException(503, detail="the knowledge vault is not open")
    hits = memory.search(q, k)
    return {"scope": "owner" if caller.owner else "public", "query": q, "hits": [h.to_dict() for h in hits]}


@router.post("/sync")
def sync(request: Request) -> dict:
    return _owner_memory(request).sync()
