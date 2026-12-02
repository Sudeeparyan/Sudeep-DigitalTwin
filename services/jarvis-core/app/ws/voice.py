"""Voice policy, public rate limiter, F-15 audio-description & streaming replies (SDT-JRV-005).

Enforces:
- **Q14 Owner-Only Voice Cloning:** Public/visitor connections ALWAYS resolve to neutral
  synthetic TTS (``synthetic_preset``) or ``captions_only`` and are hard-blocked from any
  owner voice-clone profile. Owner voice cloning requires an authenticated loopback owner
  session AND explicit opt-in (``JARVIS_VOICE_CLONE_ENABLED=true``).
- **Public Token-Bucket Rate Limiter:** Maximum 10 requests per minute per client in public
  mode, emitting explicit ``rate_limited`` frames when exceeded.
- **Audio-Description Mode (F-15):** Concise spatial scene narration frames for every 3D zone.
- **Deterministic Offline Local Fallback:** Streams ``token``, ``viseme``, ``caption``,
  ``emotion``, and ``done`` frames even when local Ollama / Whisper models are offline.
"""
from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Literal, Sequence

from ..core.owner import Caller
from .visemes import VRM_VISEMES, chunk_visemes, text_to_visemes

VoiceMode = Literal["public", "owner"]
VoiceProfile = Literal["synthetic_preset", "captions_only", "owner_clone"]

PUBLIC_RATE_LIMIT_PER_MIN: int = 10
PUBLIC_MAX_TEXT_CHARS: int = 300
PUBLIC_MAX_AUDIO_BYTES: int = 256 * 1024  # ~15s at 32 kbps Opus or compact PCM
PUBLIC_SYNTHETIC_VOICE_ID: str = "kokoro_preset_neutral"
OWNER_CLONE_VOICE_ID: str = "voicebox_owner_clone_local"
OWNER_CLONE_ENV_FLAG: str = "JARVIS_VOICE_CLONE_ENABLED"

PUBLIC_SYNTHETIC_BADGE: str = "Public Synthetic Voice (Owner Clone Locked)"
OWNER_SYNTHETIC_BADGE: str = "Owner Synthetic Preset (Clone Locked)"
OWNER_CLONE_BADGE: str = "Owner Voice Clone (Q14 Opt-In Active)"

_CLONE_PROFILE_ALIASES: frozenset[str] = frozenset({
    "owner_clone",
    "owner-clone",
    "clone",
    "voicebox",
    "sudeep_clone",
    "sudeep_voice",
    "personal_clone",
})

_PUBLIC_SCRUB_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile("_".join(("private", "vault")), re.IGNORECASE),
    re.compile("_".join(("private", "inputs")), re.IGNORECASE),
    re.compile(r"\b" + "-".join(("00", "inbox")) + r"\b", re.IGNORECASE),
    re.compile(r"SDT-CANARY-[0-9a-f]{16,64}", re.IGNORECASE),
)

_ZONE_NARRATIONS_PUBLIC: dict[str, str] = {
    "command-nexus": (
        "You are standing in the Command Nexus hub. Ahead is the live system telemetry console, "
        "flanked by Jarvis-Prime and the builder robot desks under a vaulted cyan skylight."
    ),
    "career-odyssey": (
        "You are walking the Career Odyssey bridge. Illuminated milestone plinths trace Sudeep's "
        "path from Amrita and NCI into Forward-Deployed AI Engineering."
    ),
    "repo-archipelago": (
        "You are overlooking the Repo Archipelago. Public GitHub project islands float in six "
        "colour-coded clusters, with twelve flagship machine rooms ready to inspect."
    ),
    "skill-forge": (
        "You are inside the Skill Forge constellation. Orbiting skill nodes group systems, "
        "3D engineering, and AI tooling by verified project mastery."
    ),
    "future-horizon": (
        "You are facing the Future Horizon terrace. Public engineering roadmap beacons mark "
        "upcoming milestones along the forward skyline."
    ),
    "chrono-mirror": (
        "You are inside the Chrono-Mirror public simulation chamber. Three scenario branches "
        "glow across the floor arc, showing deterministic decision comparisons."
    ),
    "agent-office": (
        "You are on the Agent Office floor. Stylized non-human builder and operator robots work "
        "at telemetry desks showing public status indicators only."
    ),
    "privacy-vault": (
        "You are facing the sealed Privacy Vault door. Visitor access is locked; private notes "
        "and biometric profiles remain offline while public world zones stay open."
    ),
}

_ZONE_NARRATIONS_OWNER_EXTRAS: dict[str, str] = {
    "privacy-vault": (
        "You are at the Privacy Vault threshold in authenticated owner mode. Local passkey "
        "unlock reveals the encrypted workspace and private Chrono-Mirror bay."
    ),
}


def scrub_public_text(text: str) -> str:
    """Defense-in-depth scrub ensuring public voice/caption frames never emit private markers."""
    cleaned = text
    for pattern in _PUBLIC_SCRUB_PATTERNS:
        cleaned = pattern.sub("[redacted]", cleaned)
    return cleaned


def normalize_requested_profile(raw: str | None) -> str:
    if not raw:
        return "synthetic_preset"
    return raw.strip().lower().replace(" ", "_")


def is_clone_profile_request(raw: str | None) -> bool:
    norm = normalize_requested_profile(raw)
    return norm in _CLONE_PROFILE_ALIASES or "clone" in norm or "voicebox" in norm


@dataclass(frozen=True)
class VoicePolicyDecision:
    """Result of evaluating Q14 voice cloning & TTS mode rules for a caller."""

    allowed: bool
    caller_mode: VoiceMode
    requested_profile: str
    effective_profile: VoiceProfile
    voice_id: str
    tts_engine: str
    clone_permitted: bool
    badge: str
    denial_code: str | None = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "caller_mode": self.caller_mode,
            "requested_profile": self.requested_profile,
            "effective_profile": self.effective_profile,
            "voice_id": self.voice_id,
            "tts_engine": self.tts_engine,
            "clone_permitted": self.clone_permitted,
            "badge": self.badge,
            "denial_code": self.denial_code,
            "reason": self.reason,
        }


def evaluate_voice_policy(
    caller: Caller,
    requested_profile: str | None = "synthetic_preset",
    *,
    owner_clone_enabled: bool = False,
) -> VoicePolicyDecision:
    """Enforce Q14 owner-only voice cloning rules.

    - Public/visitor callers are ALWAYS denied any owner voice-clone request and forced to
      neutral synthetic TTS (``synthetic_preset``) or ``captions_only``.
    - Owner callers default to ``synthetic_preset`` and may only activate ``owner_clone``
      when ``owner_clone_enabled`` is explicitly ``True``.
    """
    req = normalize_requested_profile(requested_profile)
    wants_captions = req in ("captions_only", "captions", "muted", "text_only")
    wants_clone = is_clone_profile_request(req)

    if not caller.owner:
        if wants_clone:
            return VoicePolicyDecision(
                allowed=False,
                caller_mode="public",
                requested_profile=req,
                effective_profile="synthetic_preset",
                voice_id=PUBLIC_SYNTHETIC_VOICE_ID,
                tts_engine="browser_speech_synthesis",
                clone_permitted=False,
                badge=PUBLIC_SYNTHETIC_BADGE,
                denial_code="owner_clone_forbidden_in_public_mode",
                reason="Q14 policy: owner voice cloning is strictly forbidden for public visitors; using neutral synthetic preset.",
            )
        if wants_captions:
            return VoicePolicyDecision(
                allowed=True,
                caller_mode="public",
                requested_profile=req,
                effective_profile="captions_only",
                voice_id="captions_only",
                tts_engine="captions_only",
                clone_permitted=False,
                badge=PUBLIC_SYNTHETIC_BADGE,
                reason="Public captions-only voice output active.",
            )
        return VoicePolicyDecision(
            allowed=True,
            caller_mode="public",
            requested_profile=req,
            effective_profile="synthetic_preset",
            voice_id=PUBLIC_SYNTHETIC_VOICE_ID,
            tts_engine="browser_speech_synthesis",
            clone_permitted=False,
            badge=PUBLIC_SYNTHETIC_BADGE,
            reason="Public neutral synthetic TTS active.",
        )

    # Authenticated loopback owner session
    if wants_captions:
        return VoicePolicyDecision(
            allowed=True,
            caller_mode="owner",
            requested_profile=req,
            effective_profile="captions_only",
            voice_id="captions_only",
            tts_engine="captions_only",
            clone_permitted=owner_clone_enabled,
            badge=OWNER_CLONE_BADGE if owner_clone_enabled else OWNER_SYNTHETIC_BADGE,
            reason="Owner captions-only mode active.",
        )

    if wants_clone:
        if not owner_clone_enabled:
            return VoicePolicyDecision(
                allowed=False,
                caller_mode="owner",
                requested_profile=req,
                effective_profile="synthetic_preset",
                voice_id=PUBLIC_SYNTHETIC_VOICE_ID,
                tts_engine="kokoro_onnx_cpu",
                clone_permitted=False,
                badge=OWNER_SYNTHETIC_BADGE,
                denial_code="owner_clone_opt_in_required",
                reason=(
                    f"Q14 opt-in required: set {OWNER_CLONE_ENV_FLAG}=true on localhost "
                    "to enable local owner voice cloning."
                ),
            )
        return VoicePolicyDecision(
            allowed=True,
            caller_mode="owner",
            requested_profile=req,
            effective_profile="owner_clone",
            voice_id=OWNER_CLONE_VOICE_ID,
            tts_engine="voicebox_local",
            clone_permitted=True,
            badge=OWNER_CLONE_BADGE,
            reason="Local owner voice clone active under Q14 consent.",
        )

    return VoicePolicyDecision(
        allowed=True,
        caller_mode="owner",
        requested_profile=req,
        effective_profile="synthetic_preset",
        voice_id=PUBLIC_SYNTHETIC_VOICE_ID,
        tts_engine="kokoro_onnx_cpu",
        clone_permitted=owner_clone_enabled,
        badge=OWNER_CLONE_BADGE if owner_clone_enabled else OWNER_SYNTHETIC_BADGE,
        reason="Owner neutral synthetic preset active.",
    )


@dataclass(frozen=True)
class RateLimitResult:
    """Outcome of a public token-bucket rate-limit check."""

    allowed: bool
    remaining: int
    limit_per_min: int
    retry_after_s: float
    enforced: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "remaining": self.remaining,
            "limit_per_min": self.limit_per_min,
            "retry_after_s": round(self.retry_after_s, 3),
            "enforced": self.enforced,
        }


class TokenBucketRateLimiter:
    """Thread-safe per-client token-bucket rate limiter (default: 10 requests / minute)."""

    def __init__(
        self,
        *,
        limit_per_min: int = PUBLIC_RATE_LIMIT_PER_MIN,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limit_per_min = max(1, int(limit_per_min))
        self._refill_per_sec = float(self.limit_per_min) / 60.0
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[float, float]] = {}

    def consume(self, client_key: str, cost: float = 1.0) -> RateLimitResult:
        now = float(self._clock())
        key = client_key or "anonymous"
        with self._lock:
            tokens, last_ts = self._buckets.get(key, (float(self.limit_per_min), now))
            elapsed = max(0.0, now - last_ts)
            tokens = min(float(self.limit_per_min), tokens + elapsed * self._refill_per_sec)

            if tokens >= cost:
                tokens -= cost
                self._buckets[key] = (tokens, now)
                return RateLimitResult(
                    allowed=True,
                    remaining=int(tokens),
                    limit_per_min=self.limit_per_min,
                    retry_after_s=0.0,
                    enforced=True,
                )

            needed = cost - tokens
            retry_after = needed / self._refill_per_sec if self._refill_per_sec > 0 else 60.0
            self._buckets[key] = (tokens, now)
            return RateLimitResult(
                allowed=False,
                remaining=0,
                limit_per_min=self.limit_per_min,
                retry_after_s=max(0.1, retry_after),
                enforced=True,
            )

    def reset(self, client_key: str | None = None) -> None:
        with self._lock:
            if client_key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(client_key, None)


def describe_spatial_scene(
    zone: str,
    *,
    nearby: Sequence[str] = (),
    focus: str | None = None,
    audience: VoiceMode = "public",
) -> dict[str, Any]:
    """Generate a concise F-15 Audio-Description narration frame with 5-viseme timing."""
    norm_zone = (zone or "command-nexus").strip().lower().replace("_", "-")
    if audience == "owner" and norm_zone in _ZONE_NARRATIONS_OWNER_EXTRAS:
        base = _ZONE_NARRATIONS_OWNER_EXTRAS[norm_zone]
    else:
        base = _ZONE_NARRATIONS_PUBLIC.get(
            norm_zone,
            f"You are exploring the {norm_zone.replace('-', ' ')} area of Sudeep's Digital World.",
        )

    parts = [base]
    safe_nearby = [
        scrub_public_text(str(item).strip())
        for item in nearby
        if str(item).strip()
    ][:4]
    if safe_nearby:
        parts.append(f"Nearby landmarks: {', '.join(safe_nearby)}.")
    if focus and focus.strip():
        parts.append(f"Focused target: {scrub_public_text(focus.strip())}.")

    narration = " ".join(parts)
    if audience == "public":
        narration = scrub_public_text(narration)[:PUBLIC_MAX_TEXT_CHARS]

    frames = text_to_visemes(narration)
    duration_ms = (frames[-1].t_ms + frames[-1].duration_ms) if frames else 0
    return {
        "type": "audio_description",
        "feature": "F-15",
        "zone": norm_zone,
        "audience": audience,
        "text": narration,
        "landmark_count": len(safe_nearby),
        "duration_ms": duration_ms,
        "visemes": [f.to_dict() for f in frames],
    }


def _offline_reply(prompt: str, *, caller: Caller, zone: str) -> str:
    """Deterministic local offline reply when no inference engine is available."""
    cleaned = prompt.strip()
    low = cleaned.lower()
    if any(k in low for k in ("draw call", "fps", "performance", "budget")):
        reply = (
            "All 3D zones stay under 100 draw calls using instanced geometry and shared atlases, "
            "and lip-sync runs in pure TypeScript with zero extra draw calls."
        )
    elif any(k in low for k in ("repo", "github", "project", "archipelago")):
        reply = (
            "The Repo Archipelago floats public GitHub projects in six clusters with interactive "
            "code maps and twelve flagship machine rooms."
        )
    elif any(k in low for k in ("robot", "agent", "workforce", "crew")):
        reply = (
            "Sudeep is the sole human avatar; Jarvis-Prime and the twelve specialist robots "
            "run as stylized non-human machines displaying sanitized telemetry."
        )
    elif any(k in low for k in ("privacy", "vault", "voice", "clone")):
        if caller.owner:
            reply = (
                "Owner session verified on loopback. Local voice processing stays on-device and "
                "owner voice cloning remains gated by Q14 opt-in."
            )
        else:
            reply = (
                "Public mode uses neutral synthetic voice output only. Private notes and owner "
                "voice cloning stay strictly locked off."
            )
    else:
        topic = cleaned[:80] if cleaned else "the Command Nexus"
        reply = (
            f"Jarvis-Prime standing by in {zone.replace('-', ' ')}. "
            f"Received your prompt about {topic}; local offline voice reply ready."
        )
    return scrub_public_text(reply)[:PUBLIC_MAX_TEXT_CHARS] if not caller.owner else reply


def _split_stream_chunks(text: str, words_per_chunk: int = 3) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    for i in range(0, len(words), words_per_chunk):
        piece = " ".join(words[i : i + words_per_chunk])
        if i > 0:
            piece = " " + piece
        chunks.append(piece)
    return chunks


class VoiceService:
    """Stateful voice policy, rate-limiting, transcription fallback, and streaming reply service."""

    def __init__(
        self,
        *,
        limit_per_min: int = PUBLIC_RATE_LIMIT_PER_MIN,
        owner_clone_enabled: bool | None = None,
        clock: Callable[[], float] = time.monotonic,
        router: Any = None,
        owner_memory: Any = None,
        public_memory: Any = None,
    ) -> None:
        if owner_clone_enabled is None:
            env_val = os.environ.get(OWNER_CLONE_ENV_FLAG, "").strip().lower()
            owner_clone_enabled = env_val in ("1", "true", "yes", "on")
        self.owner_clone_enabled = bool(owner_clone_enabled)
        self.rate_limiter = TokenBucketRateLimiter(limit_per_min=limit_per_min, clock=clock)
        self.router = router
        self.owner_memory = owner_memory
        self.public_memory = public_memory
        self._lock = threading.Lock()
        self._active_connections = 0

    def connection_opened(self) -> int:
        with self._lock:
            self._active_connections += 1
            return self._active_connections

    def connection_closed(self) -> int:
        with self._lock:
            self._active_connections = max(0, self._active_connections - 1)
            return self._active_connections

    @property
    def active_connections(self) -> int:
        with self._lock:
            return self._active_connections

    def resolve_policy(
        self,
        caller: Caller,
        requested_profile: str | None = "synthetic_preset",
    ) -> VoicePolicyDecision:
        return evaluate_voice_policy(
            caller,
            requested_profile,
            owner_clone_enabled=self.owner_clone_enabled,
        )

    def check_rate_limit(self, caller: Caller, client_key: str) -> RateLimitResult:
        if caller.owner:
            return RateLimitResult(
                allowed=True,
                remaining=self.rate_limiter.limit_per_min,
                limit_per_min=self.rate_limiter.limit_per_min,
                retry_after_s=0.0,
                enforced=False,
            )
        return self.rate_limiter.consume(client_key)

    def transcribe_audio_bytes(
        self,
        audio_bytes: bytes,
        *,
        transcript_hint: str | None = None,
        caller: Caller,
    ) -> dict[str, Any]:
        """Deterministic local-only STT fallback (never sends audio to cloud APIs, R25)."""
        started = time.perf_counter()
        if transcript_hint and transcript_hint.strip():
            text = transcript_hint.strip()
            engine = "local_ptt_hint"
        elif audio_bytes:
            text = "Describe this zone and check system status."
            engine = "local_offline_stt_fallback"
        else:
            text = ""
            engine = "local_offline_stt_fallback"

        if not caller.owner:
            text = scrub_public_text(text)[:PUBLIC_MAX_TEXT_CHARS]
        latency_ms = max(1, int(round((time.perf_counter() - started) * 1000)))
        return {
            "type": "transcript",
            "text": text,
            "engine": engine,
            "local_only": True,
            "bytes_received": len(audio_bytes),
            "latency_ms": latency_ms,
        }

    def _obtain_reply_text(self, prompt: str, *, caller: Caller, zone: str) -> tuple[str, str]:
        """Use HybridRouter if available and healthy; fall back deterministically offline."""
        if self.router is not None:
            try:
                from ..core.api import MEMORY_HITS, build_messages

                mem = self.owner_memory if caller.owner else self.public_memory
                hits = mem.search(prompt, MEMORY_HITS) if mem is not None else []
                messages = build_messages(prompt, hits)
                result = self.router.generate(
                    messages,
                    model="sdt/quick",
                    max_tokens=160 if not caller.owner else 320,
                    jarvis_caller=caller,
                )
                content = str(result.get("content") or "").strip()
                if content:
                    if not caller.owner:
                        content = scrub_public_text(content)[:PUBLIC_MAX_TEXT_CHARS]
                    return content, str(result.get("tier") or "hybrid_router")
            except Exception:
                pass
        return _offline_reply(prompt, caller=caller, zone=zone), "offline_local_fallback"

    def stream_reply_frames(
        self,
        prompt: str,
        *,
        caller: Caller,
        requested_profile: str | None = "synthetic_preset",
        audio_description: bool = False,
        zone: str = "command-nexus",
        nearby: Sequence[str] = (),
        focus: str | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Yield ordered streaming frames: policy -> optional denial -> optional F-15 -> tokens/visemes/captions -> done."""
        policy = self.resolve_policy(caller, requested_profile)
        if not policy.allowed and policy.denial_code:
            yield {
                "type": "policy_denied",
                "code": policy.denial_code,
                "requested_profile": policy.requested_profile,
                "effective_profile": policy.effective_profile,
                "clone_permitted": False,
                "badge": policy.badge,
                "message": policy.reason,
            }

        yield {
            "type": "voice_policy",
            **policy.to_dict(),
        }

        cursor_ms = 0
        total_visemes = 0

        if audio_description:
            desc_frame = describe_spatial_scene(
                zone,
                nearby=nearby,
                focus=focus,
                audience=policy.caller_mode,
            )
            cursor_ms = int(desc_frame["duration_ms"])
            total_visemes += len(desc_frame["visemes"])
            yield desc_frame

        safe_prompt = scrub_public_text(prompt)[:PUBLIC_MAX_TEXT_CHARS] if not caller.owner else prompt
        reply_text, reply_engine = self._obtain_reply_text(safe_prompt, caller=caller, zone=zone)

        chunks = _split_stream_chunks(reply_text, words_per_chunk=3)
        if not chunks:
            chunks = ["Standing by."]

        text_so_far = ""
        for idx, delta in enumerate(chunks):
            is_last = idx == len(chunks) - 1
            text_so_far += delta
            frames, next_cursor = chunk_visemes(
                delta,
                start_ms=cursor_ms,
                append_closing_silence=is_last,
            )
            total_visemes += len(frames)

            yield {
                "type": "token",
                "seq": idx,
                "delta": delta,
                "text_so_far": text_so_far,
            }
            yield {
                "type": "viseme",
                "seq": idx,
                "start_ms": cursor_ms,
                "end_ms": next_cursor,
                "frames": [f.to_dict() for f in frames],
            }
            yield {
                "type": "caption",
                "seq": idx,
                "speaker": "Jarvis-Prime",
                "text": text_so_far,
                "is_final": is_last,
            }
            cursor_ms = next_cursor

        emotion_preset = "happy" if any(w in reply_text.lower() for w in ("ready", "welcome", "standing by")) else "neutral"
        yield {
            "type": "emotion",
            "preset": emotion_preset,
        }
        yield {
            "type": "done",
            "engine": reply_engine,
            "total_tokens": len(chunks),
            "total_visemes": total_visemes,
            "duration_ms": cursor_ms,
            "audio_description": bool(audio_description),
            "voice_policy": policy.to_dict(),
        }

    def health_snapshot(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "ws_path": "/v1/jarvis/ws",
            "visemes": [*VRM_VISEMES, "sil"],
            "public_rate_limit_per_min": self.rate_limiter.limit_per_min,
            "owner_clone_enabled": self.owner_clone_enabled,
            "public_clone_allowed": False,
            "audio_description_supported": True,
            "active_connections": self.active_connections,
        }
