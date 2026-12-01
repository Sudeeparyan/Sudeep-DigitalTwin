"""FastAPI routes for the Dual Persona Engine under ``/v1/jarvis/persona`` (SDT-JRV-003).

- ``POST /v1/jarvis/persona/ask``: ask either ``twin`` (first-person Sudeep Digital Twin) or ``copilot``
  (third-person Jarvis Strategic Co-Pilot), inheriting the owner/visitor boundary and scoped memory index.
- ``GET /v1/jarvis/persona/profile``: visitor-safe public profile vs owner-extended profile with vault
  calibration and decision-ledger summary.
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..core.api import Attempt, Source, caller_for, recall_for, sources_of
from ..providers.errors import NoTierAvailable
from .engine import PersonaEngine, PersonaMode, guard_visitor_prompt

router = APIRouter(prefix="/v1/jarvis/persona", tags=["persona"])


class PersonaAskIn(BaseModel):
    mode: PersonaMode = "twin"
    prompt: str = Field(min_length=1, max_length=20_000)
    policy: Literal["quick", "deep", "research", "background"] = "quick"
    max_tokens: int = Field(default=1024, ge=16, le=8192)
    as_visitor: bool = False
    use_memory: bool = True


class PersonaAskOut(BaseModel):
    mode: PersonaMode
    answer: str
    tier: str
    model: str
    policy: str
    caller: Literal["owner", "visitor"]
    guardrail_triggered: bool = False
    guardrail_category: str | None = None
    owner_calibrated: bool = False
    ledger_warnings: list[str] = Field(default_factory=list)
    attempts: list[Attempt] = Field(default_factory=list)
    usage: dict = Field(default_factory=dict)
    sources: list[Source] = Field(default_factory=list)


def _engine_for(request: Request) -> PersonaEngine:
    st = request.app.state
    engine = getattr(st, "jarvis_persona", None)
    if engine is None:
        settings = getattr(st, "jarvis_settings", None)
        vault_root = settings.vault if settings is not None else None
        engine = PersonaEngine(vault_root=vault_root)
        st.jarvis_persona = engine
    return engine


def register(app) -> None:
    """Attach the PersonaEngine to ``app.state`` and mount ``/v1/jarvis/persona`` routes."""
    settings = getattr(app.state, "jarvis_settings", None)
    vault_root = settings.vault if settings is not None else None
    app.state.jarvis_persona = PersonaEngine(vault_root=vault_root)
    app.include_router(router)


@router.post("/ask", response_model=PersonaAskOut)
def ask_persona(body: PersonaAskIn, request: Request) -> PersonaAskOut:
    caller = caller_for(request, body.as_visitor)
    engine = _engine_for(request)

    # Enforce visitor guardrail before memory recall or model routing so blocked prompts touch nothing.
    guardrail = guard_visitor_prompt(body.prompt, body.mode, caller)
    if guardrail.blocked:
        return PersonaAskOut(
            mode=body.mode,
            answer=guardrail.refusal,
            tier="guardrail",
            model="persona-guardrail",
            policy=body.policy,
            caller="owner" if caller.owner else "visitor",
            guardrail_triggered=True,
            guardrail_category=guardrail.category,
            owner_calibrated=False,
            ledger_warnings=[],
            attempts=[],
            usage={},
            sources=[],
        )

    hits = recall_for(request, caller, body.prompt) if body.use_memory else []
    bundle = engine.prepare(mode=body.mode, prompt=body.prompt, caller=caller, hits=hits)

    try:
        result = request.app.state.jarvis_router.generate(
            bundle.messages,
            model=f"sdt/{body.policy}",
            max_tokens=body.max_tokens,
            jarvis_caller=caller,
        )
    except NoTierAvailable as exc:
        raise HTTPException(
            503,
            detail={
                "message": str(exc),
                "attempts": [{"tier": t, "reason": r} for t, r in exc.attempts],
            },
        ) from None

    framed = engine.frame_answer(str(result.get("content") or ""), bundle)
    return PersonaAskOut(
        mode=body.mode,
        answer=framed,
        tier=str(result["tier"]),
        model=str(result.get("model") or ""),
        policy=str(result["policy"]),
        caller=bundle.caller_scope,
        guardrail_triggered=False,
        guardrail_category=None,
        owner_calibrated=bundle.owner_calibrated,
        ledger_warnings=[w.to_line() for w in bundle.ledger_warnings],
        attempts=[Attempt(tier=t, reason=r) for t, r in result["attempts"]],
        usage=result.get("usage") or {},
        sources=sources_of(bundle.hits),
    )


@router.get("/profile")
def get_profile(request: Request, as_visitor: bool = False) -> dict:
    caller = caller_for(request, as_visitor)
    return _engine_for(request).get_profile(caller)
