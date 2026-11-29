"""Jarvis's own routes, under ``/v1/jarvis`` so OpenJarvis's auth middleware covers them too (RES-001 §3.5).

``POST /v1/jarvis/ask`` answers through the router; ``GET /v1/jarvis/status`` shows each tier and today's spend.
The owner is recognised only with the owner token **and** a loopback client; ``as_visitor`` lets the owner see what
a visitor would get. These shapes become a shared contract (R20) when the HUD consumes them (``SDT-UI-001``).
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from openjarvis.core.types import Message, Role
from pydantic import BaseModel, Field

from ..providers.errors import NoTierAvailable
from .owner import Caller, bearer_matches, is_loopback

SYSTEM_PROMPT = ("You are Jarvis, the personal assistant in Sudeep's Digital World. Answer clearly and briefly. "
                 "You have no memory, files or tools yet; if a question needs them, say so plainly.")

router = APIRouter(prefix="/v1/jarvis", tags=["jarvis"])


class AskIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=20_000)
    policy: Literal["quick", "deep", "research", "background"] = "quick"
    max_tokens: int = Field(default=1024, ge=16, le=8192)
    as_visitor: bool = False


class Attempt(BaseModel):
    tier: str
    reason: str


class AskOut(BaseModel):
    answer: str
    tier: str
    model: str
    policy: str
    caller: Literal["owner", "visitor"]
    attempts: list[Attempt]
    usage: dict


def caller_for(request: Request, as_visitor: bool = False) -> Caller:
    st = request.app.state
    owner = (not as_visitor
             and is_loopback(request.client.host if request.client else None)
             and bearer_matches(request.headers.get("authorization"), st.jarvis_owner_token))
    return Caller(owner=True, via="api-owner") if owner else Caller(owner=False, via="api-visitor")


@router.post("/ask", response_model=AskOut)
def ask(body: AskIn, request: Request) -> AskOut:
    caller = caller_for(request, body.as_visitor)
    messages = [Message(role=Role.SYSTEM, content=SYSTEM_PROMPT), Message(role=Role.USER, content=body.prompt)]
    try:
        result = request.app.state.jarvis_router.generate(messages, model=f"sdt/{body.policy}",
                                                          max_tokens=body.max_tokens, jarvis_caller=caller)
    except NoTierAvailable as e:
        raise HTTPException(503, detail={"message": str(e),
                                         "attempts": [{"tier": t, "reason": r} for t, r in e.attempts]}) from None
    return AskOut(answer=result["content"], tier=result["tier"], model=str(result.get("model") or ""),
                  policy=result["policy"], caller="owner" if caller.owner else "visitor",
                  attempts=[Attempt(tier=t, reason=r) for t, r in result["attempts"]],
                  usage=result.get("usage") or {})


@router.get("/status")
def status(request: Request) -> dict:
    if not caller_for(request).owner:
        raise HTTPException(403, detail="owner only")
    st = request.app.state
    return {"router": st.jarvis_router.status(), "budget": st.jarvis_ledger.summary()}
