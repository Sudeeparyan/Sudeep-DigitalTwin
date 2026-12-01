"""Privacy Vault HTTP routes under ``/v1/jarvis/privacy`` (SDT-PRV-001).

Endpoints:
- ``GET  /v1/jarvis/privacy/doors``            — public door metadata (``sdt.vault-door/1``; never secrets)
- ``POST /v1/jarvis/privacy/webauthn/challenge`` — issue single-use 32-byte WebAuthn challenge
- ``POST /v1/jarvis/privacy/webauthn/register``  — verify & register a P-256 passkey credential
- ``POST /v1/jarvis/privacy/webauthn/verify``    — verify ES256 assertion, issue scoped unlock session
- ``GET  /v1/jarvis/privacy/rooms/{room_id}``    — decrypt & stream room (active passkey session required)
- ``POST /v1/jarvis/privacy/rooms/{room_id}/lock``  — seal room immediately (active passkey session required)
- ``POST /v1/jarvis/privacy/rooms/{room_id}/erase`` — crypto-erase room (active passkey session required)
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

from ..core.api import caller_for
from .service import InvalidRoomIdError, PrivacyVaultService, RoomNotFoundError
from .vault_crypto import VaultCryptoError, VaultErasedError
from .webauthn import (
    SESSION_TOKEN_PREFIX,
    WebAuthnChallengeError,
    WebAuthnError,
    WebAuthnFlagsError,
    WebAuthnOriginError,
    WebAuthnReplayError,
    WebAuthnSessionError,
    WebAuthnSignatureError,
)

SESSION_COOKIE = "sdt_vault_session"
SESSION_HEADER = "x-vault-session"

router = APIRouter(prefix="/v1/jarvis/privacy", tags=["privacy"])


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class ChallengeIn(BaseModel):
    kind: Literal["assertion", "registration"] = "assertion"
    room_id: str | None = Field(default=None, max_length=80)


class VerifyAssertionIn(BaseModel):
    credential_id: str = Field(min_length=1, max_length=512)
    client_data_json: str = Field(min_length=1, max_length=16_384)
    authenticator_data: str = Field(min_length=1, max_length=16_384)
    signature: str = Field(min_length=1, max_length=1024)
    room_id: str | None = Field(default=None, max_length=80)


class RegisterPasskeyIn(BaseModel):
    client_data_json: str = Field(min_length=1, max_length=16_384)
    attestation_object: str | None = Field(default=None, max_length=32_768)
    authenticator_data: str | None = Field(default=None, max_length=16_384)
    label: str = Field(default="owner-passkey", min_length=1, max_length=80)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _service(request: Request) -> PrivacyVaultService:
    svc = getattr(request.app.state, "jarvis_privacy", None)
    if svc is None:
        raise HTTPException(503, detail="privacy vault service is not initialized")
    return svc


def _extract_session_token(request: Request) -> str | None:
    """Extract the passkey unlock session token from header, HttpOnly cookie, or Bearer (never owner API key)."""
    hdr = request.headers.get(SESSION_HEADER)
    if hdr and hdr.strip():
        return hdr.strip()
    cookie = request.cookies.get(SESSION_COOKIE)
    if cookie and cookie.strip():
        return cookie.strip()
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        candidate = auth[7:].strip()
        if candidate.startswith(f"{SESSION_TOKEN_PREFIX}."):
            return candidate
    return None


def _raise_for_webauthn_error(exc: WebAuthnError) -> None:
    if isinstance(exc, (WebAuthnOriginError, WebAuthnFlagsError, WebAuthnReplayError)):
        raise HTTPException(403, detail=str(exc)) from None
    if isinstance(exc, WebAuthnSessionError):
        msg = str(exc)
        status = 403 if "does not authorize room" in msg else 401
        raise HTTPException(status, detail=msg) from None
    if isinstance(exc, (WebAuthnChallengeError, WebAuthnSignatureError)):
        raise HTTPException(401, detail=str(exc)) from None
    raise HTTPException(401, detail=str(exc)) from None


def _set_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/doors")
def list_doors(request: Request) -> dict:
    """Return public door metadata (``sdt.vault-door/1``). Never returns encrypted or secret room contents."""
    svc = _service(request)
    token = _extract_session_token(request)
    return svc.get_doors(session_token=token)


@router.post("/webauthn/challenge")
def create_challenge(body: ChallengeIn, request: Request, response: Response) -> dict:
    """Issue a single-use, time-bounded 32-byte WebAuthn challenge."""
    svc = _service(request)
    if body.kind == "registration" and hasattr(request.app.state, "jarvis_owner_token"):
        if not caller_for(request).owner:
            raise HTTPException(403, detail="owner clearance required for passkey registration")
    _set_no_store(response)
    try:
        return svc.issue_challenge(kind=body.kind, room_id=body.room_id)
    except InvalidRoomIdError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except WebAuthnError as exc:
        _raise_for_webauthn_error(exc)


@router.post("/webauthn/register", status_code=201)
def register_passkey(body: RegisterPasskeyIn, request: Request, response: Response) -> dict:
    """Verify a WebAuthn ES256 registration ceremony and store the passkey public key."""
    svc = _service(request)
    if hasattr(request.app.state, "jarvis_owner_token") and not caller_for(request).owner:
        raise HTTPException(403, detail="owner clearance required for passkey registration")
    _set_no_store(response)
    try:
        cred = svc.verify_registration(
            client_data_json=body.client_data_json,
            attestation_object=body.attestation_object,
            authenticator_data=body.authenticator_data,
            label=body.label,
        )
    except WebAuthnError as exc:
        _raise_for_webauthn_error(exc)
    return {
        "credential_id": cred.credential_id,
        "label": cred.label,
        "sign_count": cred.sign_count,
        "registered": True,
    }


@router.post("/webauthn/verify")
def verify_assertion(body: VerifyAssertionIn, request: Request, response: Response) -> dict:
    """Verify a WebAuthn ES256 assertion and issue a short-lived scoped unlock session."""
    svc = _service(request)
    _set_no_store(response)
    try:
        session = svc.verify_assertion(
            credential_id=body.credential_id,
            client_data_json=body.client_data_json,
            authenticator_data=body.authenticator_data,
            signature=body.signature,
            room_id=body.room_id,
        )
    except InvalidRoomIdError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except WebAuthnError as exc:
        _raise_for_webauthn_error(exc)

    max_age = max(1, int(session.expires_at - session.issued_at))
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session.token,
        max_age=max_age,
        httponly=True,
        samesite="strict",
        secure=(request.url.scheme == "https"),
        path="/v1/jarvis/privacy",
    )
    return {
        "unlocked": True,
        "session_id": session.session_id,
        "session_token": session.token,
        "credential_id": session.credential_id,
        "rooms": list(session.rooms),
        "expires_at": session.expires_at,
        "sign_count": session.sign_count,
    }


@router.get("/rooms/{room_id}")
def get_room(room_id: str, request: Request, response: Response) -> dict:
    """Decrypt and return a vault room's contents. Requires a valid active passkey unlock session."""
    svc = _service(request)
    _set_no_store(response)
    token = _extract_session_token(request)
    try:
        return svc.read_room(room_id, session_token=token)
    except InvalidRoomIdError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except WebAuthnError as exc:
        _raise_for_webauthn_error(exc)
    except VaultErasedError as exc:
        raise HTTPException(410, detail=str(exc)) from None
    except RoomNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from None
    except VaultCryptoError as exc:
        raise HTTPException(500, detail=f"vault decryption failed: {exc}") from None


@router.post("/rooms/{room_id}/lock")
def lock_room(room_id: str, request: Request, response: Response) -> dict:
    """Seal a vault room immediately across active unlock sessions."""
    svc = _service(request)
    _set_no_store(response)
    token = _extract_session_token(request)
    try:
        return svc.lock_room(room_id, session_token=token)
    except InvalidRoomIdError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except WebAuthnError as exc:
        _raise_for_webauthn_error(exc)


@router.post("/rooms/{room_id}/erase")
def erase_room(room_id: str, request: Request, response: Response) -> dict:
    """Cryptographically erase a vault room (ADR-009 / AGENTS.md R12a)."""
    svc = _service(request)
    _set_no_store(response)
    token = _extract_session_token(request)
    try:
        receipt = svc.erase_room(room_id, session_token=token)
    except InvalidRoomIdError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    except WebAuthnError as exc:
        _raise_for_webauthn_error(exc)
    return {
        "room_id": receipt.room_id,
        "vault_id": receipt.vault_id,
        "erased": True,
        "erased_at": receipt.erased_at,
        "status": receipt.status,
    }


def register(app: FastAPI, service: PrivacyVaultService | None = None) -> PrivacyVaultService:
    """Register the Privacy Vault service and routes on ``app`` (called automatically by ``launcher.py``)."""
    existing = getattr(app.state, "jarvis_privacy", None)
    if service is not None:
        svc = service
    elif existing is not None:
        svc = existing
    else:
        settings = getattr(app.state, "jarvis_settings", None)
        if settings is None:
            raise RuntimeError("register() requires either an explicit service or app.state.jarvis_settings")
        svc = PrivacyVaultService.from_settings(settings)
    app.state.jarvis_privacy = svc
    app.include_router(router)
    return svc
