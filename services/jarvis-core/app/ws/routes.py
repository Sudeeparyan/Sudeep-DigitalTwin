"""FastAPI WebSocket ``/v1/jarvis/ws`` and health routes (SDT-JRV-005).

Auto-discovered by ``app.core.launcher`` via ``register(app)``:
- ``GET /v1/jarvis/ws/health`` — voice WebSocket health & policy metadata
- ``WS  /v1/jarvis/ws`` — push-to-talk audio/text streaming, 5-viseme frames,
  live captions, Q14 owner-clone guard, public 10 req/min token-bucket rate limiter,
  and F-15 Audio-Description Mode.
"""
from __future__ import annotations

import json
import secrets
from typing import Any

from fastapi import APIRouter, FastAPI, Request, WebSocket, WebSocketDisconnect

from ..core.owner import Caller, bearer_matches, is_loopback
from .visemes import ALL_VISEMES
from .voice import (
    PUBLIC_MAX_AUDIO_BYTES,
    PUBLIC_RATE_LIMIT_PER_MIN,
    VoiceService,
    describe_spatial_scene,
)

router = APIRouter(prefix="/v1/jarvis", tags=["voice-ws"])


def _ensure_service(app: FastAPI) -> VoiceService:
    svc = getattr(app.state, "jarvis_voice_service", None)
    if svc is None:
        svc = VoiceService(
            limit_per_min=PUBLIC_RATE_LIMIT_PER_MIN,
            router=getattr(app.state, "jarvis_router", None),
            owner_memory=getattr(app.state, "jarvis_memory", None),
            public_memory=getattr(app.state, "jarvis_public_memory", None),
        )
        app.state.jarvis_voice_service = svc
    return svc


def _ws_caller_for(websocket: WebSocket) -> tuple[Caller, str]:
    """Resolve authenticated loopback owner vs public visitor for a WebSocket handshake."""
    client_host = websocket.client.host if websocket.client else "anonymous"
    as_visitor = websocket.query_params.get("as_visitor", "").strip().lower() in ("1", "true", "yes")
    owner_token = getattr(websocket.app.state, "jarvis_owner_token", None)

    token_ok = False
    if owner_token:
        auth_header = websocket.headers.get("authorization")
        qp_token = websocket.query_params.get("token", "").strip()
        if bearer_matches(auth_header, owner_token):
            token_ok = True
        elif qp_token and secrets.compare_digest(qp_token.encode(), owner_token.encode()):
            token_ok = True

    is_owner = (not as_visitor) and is_loopback(client_host) and token_ok
    caller = Caller(owner=True, via="ws-owner") if is_owner else Caller(owner=False, via="ws-visitor")
    client_key = websocket.headers.get("x-forwarded-for", "").split(",")[0].strip() or client_host
    return caller, client_key


def register(app: FastAPI, service: VoiceService | None = None) -> VoiceService:
    """Attach ``VoiceService`` to ``app.state`` and mount ``/v1/jarvis/ws`` routes."""
    if service is not None:
        app.state.jarvis_voice_service = service
    elif getattr(app.state, "jarvis_voice_service", None) is None:
        app.state.jarvis_voice_service = VoiceService(
            limit_per_min=PUBLIC_RATE_LIMIT_PER_MIN,
            router=getattr(app.state, "jarvis_router", None),
            owner_memory=getattr(app.state, "jarvis_memory", None),
            public_memory=getattr(app.state, "jarvis_public_memory", None),
        )
    app.include_router(router)
    return app.state.jarvis_voice_service


@router.get("/ws/health")
def ws_health(request: Request) -> dict[str, Any]:
    """Return WebSocket voice subsystem health and active policy bounds."""
    return _ensure_service(request.app).health_snapshot()


@router.websocket("/ws")
async def jarvis_voice_ws(websocket: WebSocket) -> None:
    """Bi-directional push-to-talk voice, viseme, caption, and F-15 narration stream."""
    svc = _ensure_service(websocket.app)
    caller, client_key = _ws_caller_for(websocket)
    await websocket.accept()
    svc.connection_opened()

    audio_buffer = bytearray()
    active_profile = "synthetic_preset"
    active_zone = "command-nexus"
    active_audio_description = False

    initial_policy = svc.resolve_policy(caller, active_profile)
    await websocket.send_json({
        "type": "ready",
        "caller": "owner" if caller.owner else "visitor",
        "voice_policy": initial_policy.to_dict(),
        "rate_limit": {
            "limit_per_min": svc.rate_limiter.limit_per_min,
            "remaining": svc.rate_limiter.limit_per_min,
            "enforced": not caller.owner,
        },
        "visemes": list(ALL_VISEMES),
        "audio_description_supported": True,
    })

    try:
        while True:
            raw = await websocket.receive()
            msg_type = raw.get("type")
            if msg_type == "websocket.disconnect":
                break

            # Binary push-to-talk audio chunk
            chunk_bytes = raw.get("bytes")
            if chunk_bytes is not None:
                if not caller.owner and (len(audio_buffer) + len(chunk_bytes) > PUBLIC_MAX_AUDIO_BYTES):
                    audio_buffer.clear()
                    await websocket.send_json({
                        "type": "error",
                        "code": "audio_payload_too_large",
                        "max_bytes": PUBLIC_MAX_AUDIO_BYTES,
                        "message": "Public audio buffer exceeded maximum duration cap.",
                    })
                    continue
                audio_buffer.extend(chunk_bytes)
                continue

            raw_text = raw.get("text")
            if raw_text is None:
                continue

            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "code": "invalid_json",
                    "message": "Expected a valid JSON object frame.",
                })
                continue

            if not isinstance(payload, dict):
                await websocket.send_json({
                    "type": "error",
                    "code": "invalid_message",
                    "message": "WebSocket frame must be a JSON object.",
                })
                continue

            kind = str(payload.get("type") or "").strip().lower()

            if kind == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if kind == "set_voice_profile":
                req_profile = str(payload.get("voice_profile") or "synthetic_preset")
                decision = svc.resolve_policy(caller, req_profile)
                active_profile = decision.effective_profile
                if not decision.allowed and decision.denial_code:
                    await websocket.send_json({
                        "type": "policy_denied",
                        "code": decision.denial_code,
                        "requested_profile": decision.requested_profile,
                        "effective_profile": decision.effective_profile,
                        "clone_permitted": False,
                        "badge": decision.badge,
                        "message": decision.reason,
                    })
                await websocket.send_json({"type": "voice_policy", **decision.to_dict()})
                continue

            if kind == "audio_start":
                audio_buffer.clear()
                if "zone" in payload and payload["zone"]:
                    active_zone = str(payload["zone"])
                if "audio_description" in payload:
                    active_audio_description = bool(payload["audio_description"])
                if "voice_profile" in payload and payload["voice_profile"]:
                    decision = svc.resolve_policy(caller, str(payload["voice_profile"]))
                    active_profile = decision.effective_profile
                    if not decision.allowed and decision.denial_code:
                        await websocket.send_json({
                            "type": "policy_denied",
                            "code": decision.denial_code,
                            "requested_profile": decision.requested_profile,
                            "effective_profile": decision.effective_profile,
                            "clone_permitted": False,
                            "badge": decision.badge,
                            "message": decision.reason,
                        })
                await websocket.send_json({
                    "type": "ptt_ack",
                    "state": "listening",
                    "zone": active_zone,
                    "audio_description": active_audio_description,
                })
                continue

            if kind in ("audio_end", "utterance", "text", "describe_scene"):
                rl = svc.check_rate_limit(caller, client_key)
                if not rl.allowed:
                    audio_buffer.clear()
                    await websocket.send_json({
                        "type": "rate_limited",
                        "code": "public_rate_limit_exceeded",
                        "limit_per_min": rl.limit_per_min,
                        "remaining": rl.remaining,
                        "retry_after_s": round(rl.retry_after_s, 3),
                        "message": (
                            f"Public voice rate limit exceeded ({rl.limit_per_min} requests/min). "
                            f"Retry in {rl.retry_after_s:.1f}s."
                        ),
                    })
                    continue

                zone = str(payload.get("zone") or active_zone)
                nearby = payload.get("nearby") if isinstance(payload.get("nearby"), list) else []
                focus = str(payload["focus"]) if payload.get("focus") else None
                requested_profile = str(payload.get("voice_profile") or active_profile)

                if kind == "describe_scene":
                    policy = svc.resolve_policy(caller, requested_profile)
                    if not policy.allowed and policy.denial_code:
                        await websocket.send_json({
                            "type": "policy_denied",
                            "code": policy.denial_code,
                            "requested_profile": policy.requested_profile,
                            "effective_profile": policy.effective_profile,
                            "clone_permitted": False,
                            "badge": policy.badge,
                            "message": policy.reason,
                        })
                    await websocket.send_json({"type": "voice_policy", **policy.to_dict()})
                    desc = describe_spatial_scene(
                        zone,
                        nearby=nearby,
                        focus=focus,
                        audience=policy.caller_mode,
                    )
                    await websocket.send_json(desc)
                    await websocket.send_json({
                        "type": "viseme",
                        "seq": 0,
                        "start_ms": 0,
                        "end_ms": desc["duration_ms"],
                        "frames": desc["visemes"],
                    })
                    await websocket.send_json({
                        "type": "caption",
                        "seq": 0,
                        "speaker": "Audio Description (F-15)",
                        "text": desc["text"],
                        "is_final": True,
                    })
                    await websocket.send_json({
                        "type": "done",
                        "engine": "audio_description_f15",
                        "total_tokens": 1,
                        "total_visemes": len(desc["visemes"]),
                        "duration_ms": desc["duration_ms"],
                        "audio_description": True,
                        "voice_policy": policy.to_dict(),
                        "rate_limit": rl.to_dict(),
                    })
                    continue

                audio_desc = bool(
                    payload.get("audio_description")
                    if "audio_description" in payload
                    else active_audio_description
                )

                if kind == "audio_end":
                    transcript = svc.transcribe_audio_bytes(
                        bytes(audio_buffer),
                        transcript_hint=payload.get("transcript_hint"),
                        caller=caller,
                    )
                    audio_buffer.clear()
                    await websocket.send_json(transcript)
                    prompt_text = str(transcript["text"] or "Status check.")
                else:
                    prompt_text = str(payload.get("text") or "").strip()
                    if not prompt_text:
                        await websocket.send_json({
                            "type": "error",
                            "code": "empty_utterance",
                            "message": "Utterance text must not be empty.",
                        })
                        continue

                for frame in svc.stream_reply_frames(
                    prompt_text,
                    caller=caller,
                    requested_profile=requested_profile,
                    audio_description=audio_desc,
                    zone=zone,
                    nearby=nearby,
                    focus=focus,
                ):
                    if frame.get("type") == "done":
                        frame = {**frame, "rate_limit": rl.to_dict()}
                    await websocket.send_json(frame)
                continue

            await websocket.send_json({
                "type": "error",
                "code": "unknown_message_type",
                "message": f"Unsupported WebSocket message type: {kind!r}",
            })
    except WebSocketDisconnect:
        pass
    finally:
        svc.connection_closed()
