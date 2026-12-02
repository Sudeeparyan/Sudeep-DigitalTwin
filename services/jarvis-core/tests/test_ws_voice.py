"""End-to-end tests for /v1/jarvis/ws voice streaming, 5-viseme generation, Q14 voice-clone policy,
public token-bucket rate limits, and F-15 Audio-Description Mode (SDT-JRV-005).
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.launcher import build_app
from app.core.owner import Caller
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier
from app.ws import (
    ALL_VISEMES,
    PUBLIC_RATE_LIMIT_PER_MIN,
    PUBLIC_SYNTHETIC_BADGE,
    VRM_VISEMES,
    TokenBucketRateLimiter,
    VoiceService,
    chunk_visemes,
    describe_spatial_scene,
    evaluate_voice_policy,
    sample_viseme_weights,
    text_to_visemes,
)
from conftest import FakeEngine

LOOPBACK = ("127.0.0.1", 50000)
PUBLIC_CLIENT = ("203.0.113.55", 50000)


class FakeMonoClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _test_tiers(reply_text: str = "Command Nexus telemetry nominal and under 100 draw calls."):
    def _factory(_settings, _ledger):
        return [
            Tier(LOCAL, FakeEngine(LOCAL, reply_text), lambda p: f"local-{p}"),
            Tier(CLAUDE, FakeEngine(CLAUDE, reply_text), lambda p: f"claude-{p}"),
            Tier(AGY, FakeEngine(AGY, reply_text), lambda p: f"agy-{p}"),
            Tier(CLOUD, FakeEngine(CLOUD, reply_text), lambda p: f"cloud-{p}"),
        ]

    return _factory


def _drain_until_done(ws, *, max_frames: int = 128) -> list[dict]:
    frames: list[dict] = []
    for _ in range(max_frames):
        msg = ws.receive_json()
        frames.append(msg)
        if msg.get("type") in ("done", "rate_limited", "error"):
            break
    return frames


def test_viseme_timeline_monotonic_and_vrm_bounded():
    frames = text_to_visemes("Hello Jarvis, open the Repo Archipelago!")
    assert len(frames) >= 8
    assert frames[-1].viseme == "sil"
    assert frames[-1].amplitude == 0.0

    prev_end = 0
    seen_vowels: set[str] = set()
    for frame in frames:
        assert frame.viseme in ALL_VISEMES
        assert frame.t_ms >= prev_end
        assert frame.duration_ms > 0
        assert 0.0 <= frame.amplitude <= 1.0
        assert set(frame.weights.keys()) == set(VRM_VISEMES)
        for w in frame.weights.values():
            assert 0.0 <= w <= 1.0
        if frame.viseme in VRM_VISEMES:
            seen_vowels.add(frame.viseme)
        prev_end = frame.t_ms + frame.duration_ms

    # Ensure multiple distinct VRM mouth shapes are activated
    assert len(seen_vowels) >= 4

    # Sampling at mid-utterance yields active [0..1] weights; after end returns silence
    mid_weights = sample_viseme_weights(frames, frames[1].t_ms + 5)
    assert set(mid_weights.keys()) == set(VRM_VISEMES)
    assert all(0.0 <= v <= 1.0 for v in mid_weights.values())
    assert sample_viseme_weights(frames, prev_end + 500) == {k: 0.0 for k in VRM_VISEMES}

    # Chunked streaming preserves monotonic timestamps across chunks
    c1, end1 = chunk_visemes("Hello world", start_ms=0)
    c2, end2 = chunk_visemes("from Jarvis", start_ms=end1, append_closing_silence=True)
    assert c1 and c2
    assert c2[0].t_ms >= end1
    assert end2 > end1
    assert c2[-1].viseme == "sil"


def test_q14_voice_policy_and_token_bucket_unit():
    visitor = Caller(owner=False, via="ws-visitor")
    owner = Caller(owner=True, via="ws-owner")

    # Visitor requesting owner clone is strictly denied (Q14)
    denied = evaluate_voice_policy(visitor, "owner_clone", owner_clone_enabled=True)
    assert denied.allowed is False
    assert denied.clone_permitted is False
    assert denied.effective_profile == "synthetic_preset"
    assert denied.denial_code == "owner_clone_forbidden_in_public_mode"
    assert denied.badge == PUBLIC_SYNTHETIC_BADGE

    # Visitor requesting captions_only is allowed with clone locked
    caps = evaluate_voice_policy(visitor, "captions_only", owner_clone_enabled=True)
    assert caps.allowed is True
    assert caps.clone_permitted is False
    assert caps.effective_profile == "captions_only"

    # Owner requires explicit opt-in flag
    owner_locked = evaluate_voice_policy(owner, "owner_clone", owner_clone_enabled=False)
    assert owner_locked.allowed is False
    assert owner_locked.denial_code == "owner_clone_opt_in_required"
    assert owner_locked.effective_profile == "synthetic_preset"

    owner_opt_in = evaluate_voice_policy(owner, "owner_clone", owner_clone_enabled=True)
    assert owner_opt_in.allowed is True
    assert owner_opt_in.clone_permitted is True
    assert owner_opt_in.effective_profile == "owner_clone"

    # Token bucket enforces 10 req/min and refills over time
    clock = FakeMonoClock()
    limiter = TokenBucketRateLimiter(limit_per_min=PUBLIC_RATE_LIMIT_PER_MIN, clock=clock)
    for i in range(PUBLIC_RATE_LIMIT_PER_MIN):
        res = limiter.consume("203.0.113.55")
        assert res.allowed is True
        assert res.remaining == PUBLIC_RATE_LIMIT_PER_MIN - 1 - i

    blocked = limiter.consume("203.0.113.55")
    assert blocked.allowed is False
    assert blocked.remaining == 0
    assert blocked.retry_after_s > 0

    clock.advance(7.0)
    recovered = limiter.consume("203.0.113.55")
    assert recovered.allowed is True


def test_ws_health_and_end_to_end_streaming_frames(settings):
    app = build_app(settings, tiers=_test_tiers(), memory=False)
    token = app.state.jarvis_owner_token
    client = TestClient(app, client=PUBLIC_CLIENT)

    # Health route auto-registered by launcher.py
    health_res = client.get("/v1/jarvis/ws/health", headers={"Authorization": f"Bearer {token}"})
    assert health_res.status_code == 200
    health = health_res.json()
    assert health["status"] == "ok"
    assert health["ws_path"] == "/v1/jarvis/ws"
    assert health["public_rate_limit_per_min"] == 10
    assert health["public_clone_allowed"] is False
    assert health["audio_description_supported"] is True
    assert health["visemes"] == list(ALL_VISEMES)

    # Public visitor WebSocket stream end-to-end (tokens + visemes + captions + done)
    with client.websocket_connect("/v1/jarvis/ws") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "ready"
        assert ready["caller"] == "visitor"
        assert ready["voice_policy"]["clone_permitted"] is False
        assert ready["voice_policy"]["badge"] == PUBLIC_SYNTHETIC_BADGE
        assert ready["rate_limit"]["enforced"] is True

        ws.send_json({"type": "utterance", "text": "Check Command Nexus draw calls", "zone": "command-nexus"})
        frames = _drain_until_done(ws)

    types = [f["type"] for f in frames]
    assert "voice_policy" in types
    assert "token" in types
    assert "viseme" in types
    assert "caption" in types
    assert "emotion" in types
    assert types[-1] == "done"

    token_frames = [f for f in frames if f["type"] == "token"]
    viseme_frames = [f for f in frames if f["type"] == "viseme"]
    caption_frames = [f for f in frames if f["type"] == "caption"]
    done_frame = frames[-1]

    assert len(token_frames) >= 2
    assert len(viseme_frames) == len(token_frames)
    assert caption_frames[-1]["is_final"] is True
    assert "draw calls" in caption_frames[-1]["text"].lower()
    assert done_frame["total_visemes"] > 0
    assert done_frame["voice_policy"]["clone_permitted"] is False

    # Validate every viseme frame payload
    for vf in viseme_frames:
        assert vf["end_ms"] >= vf["start_ms"]
        for entry in vf["frames"]:
            assert entry["viseme"] in ALL_VISEMES
            assert 0.0 <= entry["amplitude"] <= 1.0
            assert set(entry["weights"].keys()) == set(VRM_VISEMES)
            assert all(0.0 <= val <= 1.0 for val in entry["weights"].values())


def test_ws_ptt_binary_audio_flow_offline_fallback(settings):
    # Force offline fallback by making router unavailable
    app = build_app(settings, tiers=_test_tiers(), memory=False)
    app.state.jarvis_voice_service.router = None
    client = TestClient(app, client=PUBLIC_CLIENT)

    with client.websocket_connect("/v1/jarvis/ws") as ws:
        _ = ws.receive_json()  # ready
        ws.send_json({"type": "audio_start", "zone": "repo-archipelago"})
        ack = ws.receive_json()
        assert ack["type"] == "ptt_ack"
        assert ack["state"] == "listening"

        # Send synthetic PCM/Opus bytes
        ws.send_bytes(b"\x00\x01\x02\x03" * 256)
        ws.send_json({
            "type": "audio_end",
            "transcript_hint": "Tell me about the Repo Archipelago",
            "zone": "repo-archipelago",
        })
        transcript = ws.receive_json()
        assert transcript["type"] == "transcript"
        assert transcript["local_only"] is True
        assert transcript["bytes_received"] == 1024
        assert "Repo Archipelago" in transcript["text"]

        frames = _drain_until_done(ws)

    assert frames[-1]["type"] == "done"
    assert frames[-1]["engine"] == "offline_local_fallback"
    final_caption = [f for f in frames if f["type"] == "caption"][-1]
    assert "archipelago" in final_caption["text"].lower()


def test_ws_public_rate_limit_enforced_after_10_requests(settings):
    clock = FakeMonoClock(500.0)
    app = build_app(settings, tiers=_test_tiers("Short status reply."), memory=False)
    app.state.jarvis_voice_service = VoiceService(
        limit_per_min=PUBLIC_RATE_LIMIT_PER_MIN,
        clock=clock,
        router=app.state.jarvis_router,
    )
    client = TestClient(app, client=PUBLIC_CLIENT)

    with client.websocket_connect("/v1/jarvis/ws") as ws:
        _ = ws.receive_json()  # ready

        # First 10 requests succeed
        for idx in range(PUBLIC_RATE_LIMIT_PER_MIN):
            ws.send_json({"type": "utterance", "text": f"Ping number {idx + 1}"})
            frames = _drain_until_done(ws)
            assert frames[-1]["type"] == "done"
            assert frames[-1]["rate_limit"]["remaining"] == PUBLIC_RATE_LIMIT_PER_MIN - 1 - idx

        # 11th request MUST return explicit rate_limited frame
        ws.send_json({"type": "utterance", "text": "Request 11 should be limited"})
        limited = ws.receive_json()
        assert limited["type"] == "rate_limited"
        assert limited["code"] == "public_rate_limit_exceeded"
        assert limited["limit_per_min"] == 10
        assert limited["remaining"] == 0
        assert limited["retry_after_s"] > 0

        # After waiting 7 seconds (1+ token refilled), request succeeds again
        clock.advance(7.0)
        ws.send_json({"type": "utterance", "text": "Request after refill"})
        recovered = _drain_until_done(ws)
        assert recovered[-1]["type"] == "done"


def test_ws_visitor_voice_clone_denied_q14_and_owner_gate(settings):
    app = build_app(settings, tiers=_test_tiers("Synthetic voice response."), memory=False)
    # Even when owner has Q14 enabled locally, visitors MUST STILL be denied
    app.state.jarvis_voice_service = VoiceService(
        owner_clone_enabled=True,
        router=app.state.jarvis_router,
    )
    token = app.state.jarvis_owner_token

    # 1. Public visitor attempts owner_clone via set_voice_profile AND utterance
    visitor_client = TestClient(app, client=PUBLIC_CLIENT)
    with visitor_client.websocket_connect("/v1/jarvis/ws") as ws:
        _ = ws.receive_json()  # ready
        ws.send_json({"type": "set_voice_profile", "voice_profile": "owner_clone"})
        denial = ws.receive_json()
        assert denial["type"] == "policy_denied"
        assert denial["code"] == "owner_clone_forbidden_in_public_mode"
        assert denial["effective_profile"] == "synthetic_preset"
        assert denial["clone_permitted"] is False
        assert denial["badge"] == PUBLIC_SYNTHETIC_BADGE

        policy_frame = ws.receive_json()
        assert policy_frame["type"] == "voice_policy"
        assert policy_frame["effective_profile"] == "synthetic_preset"
        assert policy_frame["clone_permitted"] is False

        # Also attempt inline during utterance
        ws.send_json({
            "type": "utterance",
            "text": "Speak in owner clone voice",
            "voice_profile": "voicebox",
        })
        frames = _drain_until_done(ws)
        denials = [f for f in frames if f["type"] == "policy_denied"]
        assert len(denials) == 1
        assert denials[0]["code"] == "owner_clone_forbidden_in_public_mode"
        assert frames[-1]["voice_policy"]["effective_profile"] == "synthetic_preset"
        assert frames[-1]["voice_policy"]["clone_permitted"] is False

    # 2. Authenticated loopback owner with Q14 opt-in is granted owner_clone
    owner_client = TestClient(app, client=LOOPBACK)
    with owner_client.websocket_connect(
        "/v1/jarvis/ws",
        headers={"Authorization": f"Bearer {token}"},
    ) as ws:
        ready = ws.receive_json()
        assert ready["caller"] == "owner"
        assert ready["rate_limit"]["enforced"] is False

        ws.send_json({"type": "set_voice_profile", "voice_profile": "owner_clone"})
        policy_frame = ws.receive_json()
        assert policy_frame["type"] == "voice_policy"
        assert policy_frame["allowed"] is True
        assert policy_frame["effective_profile"] == "owner_clone"
        assert policy_frame["clone_permitted"] is True


def test_ws_audio_description_mode_f15_and_privacy_boundary(settings):
    app = build_app(settings, tiers=_test_tiers("Ready to guide you."), memory=False)
    client = TestClient(app, client=PUBLIC_CLIENT)

    # Pure helper check: privacy-vault in public mode states sealed status with zero private paths
    secret_marker = "_".join(("private", "vault"))
    pub_vault_desc = describe_spatial_scene(
        "privacy-vault",
        nearby=[f"Vault Door ({secret_marker}/notes.md)"],
        audience="public",
    )
    assert pub_vault_desc["feature"] == "F-15"
    assert "sealed" in pub_vault_desc["text"].lower()
    assert secret_marker not in pub_vault_desc["text"].lower()
    assert len(pub_vault_desc["visemes"]) > 0

    with client.websocket_connect("/v1/jarvis/ws") as ws:
        _ = ws.receive_json()  # ready

        # Direct describe_scene command
        ws.send_json({
            "type": "describe_scene",
            "zone": "command-nexus",
            "nearby": ["Jarvis-Prime", "Telemetry Console"],
            "focus": "Repo Portal",
        })
        frames = _drain_until_done(ws)
        desc_frames = [f for f in frames if f["type"] == "audio_description"]
        assert len(desc_frames) == 1
        assert desc_frames[0]["feature"] == "F-15"
        assert desc_frames[0]["zone"] == "command-nexus"
        assert "Command Nexus" in desc_frames[0]["text"]
        assert "Jarvis-Prime" in desc_frames[0]["text"]
        assert len(desc_frames[0]["visemes"]) > 0
        assert frames[-1]["type"] == "done"
        assert frames[-1]["audio_description"] is True

        # Utterance with audio_description=True emits F-15 narration alongside streamed reply
        ws.send_json({
            "type": "utterance",
            "text": "Where am I?",
            "audio_description": True,
            "zone": "career-odyssey",
        })
        reply_frames = _drain_until_done(ws)
        assert any(f["type"] == "audio_description" and f["feature"] == "F-15" for f in reply_frames)
        assert any(f["type"] == "token" for f in reply_frames)
        assert any(f["type"] == "viseme" for f in reply_frames)
        assert reply_frames[-1]["type"] == "done"
        assert reply_frames[-1]["audio_description"] is True
