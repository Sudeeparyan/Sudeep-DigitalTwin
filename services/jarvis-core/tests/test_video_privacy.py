"""Video Memory Privacy & Safety QA regression suite (SDT-QA-007; AGENTS.md R16, R21, R25).

Verifies:
1. Owner-only WatchNote isolation across all /v1/jarvis/video/* endpoints (HTTP 401/403),
   public memory search, and raw SQLite public-index bytes (no title/transcript/note leaks).
2. Local-first transcription default: captions -> local Whisper -> cloud Whisper strictly
   blocked unless explicit per-video owner opt-in flag + owner caller + daily budget pass.
3. URL sanitization & SSRF prevention: rejects file://, non-http(s) schemes, localhost,
   private LAN / link-local / CGNAT / IPv6-mapped / obfuscated IPs, and embedded credentials.
4. Zero private vault paths or local OS paths in watch-note frontmatter/summaries, verified
   end-to-end with `node scripts/privacy-scan.mjs`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.budget import BudgetExceeded, DailyLedger
from app.core.launcher import build_app
from app.core.owner import VISITOR, Caller
from app.core.settings import REPO_ROOT
from app.memory.notes import OWNER, read_note
from app.memory.service import PUBLIC_INDEX, Memory
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier
from app.video import transcriber as transcriber_mod
from app.video.service import (
    VideoMemoryService,
    is_url,
    parse_watch_frontmatter,
    validate_video_url,
    watch_note_model,
)
from app.video.transcriber import CloudWhisperForbidden, Transcriber
from conftest import FakeEngine

OWNER_CALLER = Caller(owner=True, via="qa-owner")
LOOPBACK = ("127.0.0.1", 50123)
REMOTE = ("100.64.0.9", 50123)
PRIVACY_SCAN = REPO_ROOT / "scripts" / "privacy-scan.mjs"

# Construct sensitive path segments dynamically so this test file itself stays privacy-scan clean.
_INBOX_DIR = "-".join(["00", "inbox"])
_VAULT_TOKEN = "_".join(["private", "vault"])
_INPUTS_TOKEN = "_".join(["private", "inputs"])


def _norm_nl(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _public_index_bytes(home: Path) -> bytes:
    buf = b""
    for suffix in ("", "-wal", "-shm"):
        p = home / (PUBLIC_INDEX + suffix)
        if p.exists():
            buf += p.read_bytes()
    return buf


def _run_privacy_scan(*targets: Path) -> subprocess.CompletedProcess[str]:
    node = shutil.which("node")
    assert node is not None, "Node.js is required to execute scripts/privacy-scan.mjs"
    assert PRIVACY_SCAN.is_file(), "scripts/privacy-scan.mjs must exist"
    return subprocess.run(
        [node, str(PRIVACY_SCAN), *[str(t) for t in targets]],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


@pytest.fixture
def video_app(settings):
    engines = {name: FakeEngine(name) for name in (LOCAL, CLAUDE, AGY, CLOUD)}
    app = build_app(
        settings,
        tiers=lambda s, ledger: [Tier(n, e, lambda policy, n=n: n) for n, e in engines.items()],
    )
    yield app, {"Authorization": f"Bearer {app.state.jarvis_owner_token}"}
    app.state.jarvis_memory.close()


@pytest.fixture
def video_svc(settings):
    memory = Memory(settings)
    memory.sync()
    ledger = DailyLedger(settings.home / "budget.sqlite3", cap_usd=0.0, tz=settings.timezone)
    svc = VideoMemoryService(settings, memory=memory, ledger=ledger)
    yield svc, memory, ledger
    memory.close()


# ------------------------------------------------------------------ 1. Owner-only WatchNote isolation


def test_unauthenticated_and_visitor_video_routes_return_401_403_and_never_leak(video_app, settings, vault):
    """Visitor & anonymous requests to /v1/jarvis/video/* return 401/403 and leak zero titles or transcripts."""
    app, owner_hdr = video_app
    owner_client = TestClient(app, client=LOOPBACK)
    visitor_remote = TestClient(app, client=REMOTE)
    anon_local = TestClient(app, client=LOOPBACK)
    anon_remote = TestClient(app, client=REMOTE)
    bad_hdr = {"Authorization": "Bearer wrong-token-000000"}

    title_canary = "qzsecretvidtitle"
    transcript_canary = "qzsecrettranscriptline"
    intent_canary = "qzsecretwatchintent"
    channel_canary = "qzsecretchannelname"

    vtt = (
        "WEBVTT\n\n"
        f"00:00:12.000 --> 00:00:20.000\n"
        f"Confidential architecture review mentioning {transcript_canary} inside owner watch note.\n"
    )

    # Owner records a watch note and queues a URL.
    r_watch = owner_client.post(
        "/v1/jarvis/video/watch",
        headers=owner_hdr,
        json={
            "source": "https://www.youtube.com/watch?v=QaPrivVid01",
            "depth": "skim",
            "intent": intent_canary,
            "title": f"Owner Only {title_canary}",
            "channel": channel_canary,
            "captions_text": vtt,
            "duration_s": 90.0,
        },
    )
    assert r_watch.status_code == 201, r_watch.text
    payload = r_watch.json()
    assert payload["visibility"] == OWNER
    assert payload["note_path"].startswith(f"{_INBOX_DIR}/watched/")
    watch_note_model().model_validate(payload["frontmatter"])

    r_cap = owner_client.post(
        "/v1/jarvis/video/capture",
        headers=owner_hdr,
        json={"url": "https://www.youtube.com/watch?v=QaQueueVid2", "title": title_canary, "intent": intent_canary},
    )
    assert r_cap.status_code == 201

    # Full memory sync must NEVER copy watch notes into public_index.
    app.state.jarvis_memory.sync()

    # Even if a watch note is tampered on disk to claim visibility: public, inbox rule keeps it owner-only.
    note_file = vault / payload["note_path"]
    tampered = _norm_nl(note_file.read_text(encoding="utf-8")).replace(
        "status: active\n", "status: active\nvisibility: public\n", 1
    )
    note_file.write_text(tampered, encoding="utf-8")
    assert read_note(vault, note_file).visibility == OWNER
    app.state.jarvis_memory.sync()

    all_canaries = (title_canary, transcript_canary, intent_canary, channel_canary, "QaPrivVid01", "QaQueueVid2")

    # 1A. Anonymous & bad-token requests to EVERY /v1/jarvis/video/* route must return 401 and leak nothing.
    for client in (anon_local, anon_remote):
        for hdrs in ({}, bad_hdr):
            responses = [
                client.post("/v1/jarvis/video/capture", headers=hdrs, json={"url": "https://youtu.be/QaPrivVid01"}),
                client.get("/v1/jarvis/video/queue", headers=hdrs),
                client.post("/v1/jarvis/video/watch", headers=hdrs, json={"source": "https://youtu.be/QaPrivVid01"}),
                client.post("/v1/jarvis/video/takeout", headers=hdrs, json={"path": "watch.json", "include_ids": []}),
                client.get("/v1/jarvis/video/recall", headers=hdrs, params={"q": transcript_canary}),
            ]
            for resp in responses:
                assert resp.status_code == 401
                low = resp.text.lower()
                for c in all_canaries:
                    assert c.lower() not in low

    # 1B. Authenticated non-loopback visitor requests to owner-only endpoints must return 403 and leak nothing.
    forbidden_responses = [
        visitor_remote.post(
            "/v1/jarvis/video/capture", headers=owner_hdr, json={"url": "https://youtu.be/QaPrivVid01"}
        ),
        visitor_remote.get("/v1/jarvis/video/queue", headers=owner_hdr),
        visitor_remote.post(
            "/v1/jarvis/video/watch", headers=owner_hdr, json={"source": "https://youtu.be/QaPrivVid01"}
        ),
        visitor_remote.post(
            "/v1/jarvis/video/takeout", headers=owner_hdr, json={"path": "watch.json", "include_ids": []}
        ),
    ]
    for resp in forbidden_responses:
        assert resp.status_code == 403
        low = resp.text.lower()
        for c in all_canaries:
            assert c.lower() not in low

    # 1C. Visitor recall (remote client OR owner with as_visitor=true) returns empty public scope & leaks zero data.
    for query in (title_canary, transcript_canary, intent_canary, channel_canary):
        for client, params in (
            (visitor_remote, {"q": query}),
            (owner_client, {"q": query, "as_visitor": "true"}),
        ):
            r_rec = client.get("/v1/jarvis/video/recall", params=params, headers=owner_hdr)
            assert r_rec.status_code == 200
            assert r_rec.json() == {"scope": "public", "query": query, "moments": []}
            # Also check /v1/jarvis/memory/search in visitor mode
            r_mem = client.get("/v1/jarvis/memory/search", params=params, headers=owner_hdr)
            assert r_mem.status_code == 200
            assert r_mem.json() == {"scope": "public", "query": query, "hits": []}

    # 1D. Raw SQLite public_index (+ WAL/SHM) contains ZERO bytes of any watch-note canary.
    pub_raw = _public_index_bytes(settings.home).lower()
    for c in (title_canary, transcript_canary, intent_canary, channel_canary):
        assert c[:-1].encode() not in pub_raw, f"canary {c} leaked into public_index"

    # 1E. Positive control: owner recall DOES find the exact timestamped moment.
    r_own = owner_client.get("/v1/jarvis/video/recall", params={"q": transcript_canary}, headers=owner_hdr)
    assert r_own.status_code == 200
    own_json = r_own.json()
    assert own_json["scope"] == "owner" and len(own_json["moments"]) == 1
    assert own_json["moments"][0]["url"] == "https://youtu.be/QaPrivVid01?t=12"


def test_service_layer_rejects_visitor_caller_for_all_owner_operations(video_svc, tmp_path):
    """Direct VideoMemoryService calls fail closed with PermissionError for VISITOR caller."""
    svc, _, _ = video_svc
    takeout = tmp_path / "takeout.json"
    takeout.write_text("[]", encoding="utf-8")

    with pytest.raises(PermissionError):
        svc.capture_url("https://www.youtube.com/watch?v=QaVisBlock1", caller=VISITOR)
    with pytest.raises(PermissionError):
        svc.list_queue(caller=VISITOR)
    with pytest.raises(PermissionError):
        svc.watch("https://www.youtube.com/watch?v=QaVisBlock1", caller=VISITOR)
    with pytest.raises(PermissionError):
        svc.import_takeout(takeout, include_ids=[], caller=VISITOR)
    assert svc.recall("anything", caller=VISITOR) == []


# ------------------------------------------------------------------ 2. Local-first & R25 Cloud Whisper gate


def test_local_first_transcription_blocks_cloud_without_per_video_owner_opt_in(tmp_path, settings, monkeypatch):
    """R25: cloud Whisper is strictly blocked by default; opt-in is strictly per-video, owner-only, and budgeted."""
    audio = tmp_path / "clip.mp3"
    audio.write_bytes(b"ID3" + b"\x00" * 128)

    urlopen_calls: list[Any] = []

    def forbid_network(*args, **kwargs):
        urlopen_calls.append((args, kwargs))
        raise AssertionError("R25 violation: unauthorized network audio upload attempted")

    monkeypatch.setattr(transcriber_mod, "urlopen", forbid_network)
    monkeypatch.setenv("GROQ_API_KEY", "qa-mock-groq-token-001")
    monkeypatch.setenv("OPENAI_API_KEY", "qa-mock-openai-token-001")

    ledger_positive = DailyLedger(settings.home / "budget-pos.sqlite3", cap_usd=5.0, tz=settings.timezone)
    ledger_zero = DailyLedger(settings.home / "budget-zero.sqlite3", cap_usd=0.0, tz=settings.timezone)

    # 2A. Even with positive budget & API keys present, default allow_cloud_whisper=False NEVER uploads.
    tr_no_local = Transcriber(settings=settings, ledger=ledger_positive, enable_local_whisper=False)
    res_default = tr_no_local.transcribe(audio_path=audio, duration_s=45.0, caller=OWNER_CALLER)
    assert res_default.cloud_used is False
    assert res_default.source == "none"
    assert urlopen_calls == []
    assert ledger_positive.spent_today() == 0.0

    # 2B. Local-first precedence: when local Whisper succeeds, cloud is NEVER called even if flag is True.
    local_invocations: list[Path] = []
    cloud_invocations: list[str] = []

    def fake_local(path: Path, *, model: str, word_timestamps: bool):
        local_invocations.append(path)
        return [{"start": 0.0, "end": 2.5, "text": "Local faster-whisper transcript."}], f"local whisper ({model}, cpu)", []

    def fake_cloud(endpoint: str, api_key: str, model: str, path: Path, word_timestamps: bool) -> dict[str, Any]:
        cloud_invocations.append(endpoint)
        return {"duration": 30.0, "segments": [{"start": 0.0, "end": 2.0, "text": "Cloud transcript."}]}

    tr_local = Transcriber(
        settings=settings,
        ledger=ledger_positive,
        local_runner=fake_local,
        cloud_poster=fake_cloud,
        enable_local_whisper=True,
    )
    res_local = tr_local.transcribe(audio_path=audio, duration_s=30.0, allow_cloud_whisper=True, caller=OWNER_CALLER)
    assert res_local.local_used is True and res_local.cloud_used is False
    assert len(local_invocations) == 1 and cloud_invocations == []

    # 2C. Direct transcribe_cloud without allow_cloud_whisper=True fails closed.
    with pytest.raises(CloudWhisperForbidden):
        tr_no_local.transcribe_cloud(audio, allow_cloud_whisper=False, caller=OWNER_CALLER, duration_s=30.0)
    assert urlopen_calls == []

    # 2D. Visitor caller with allow_cloud_whisper=True fails closed.
    with pytest.raises(CloudWhisperForbidden):
        tr_no_local.transcribe(audio_path=audio, duration_s=30.0, allow_cloud_whisper=True, caller=VISITOR)
    assert urlopen_calls == []

    # 2E. Missing DailyLedger fails closed even for owner with allow_cloud_whisper=True.
    tr_no_ledger = Transcriber(settings=settings, ledger=None, enable_local_whisper=False)
    with pytest.raises(CloudWhisperForbidden):
        tr_no_ledger.transcribe(audio_path=audio, duration_s=30.0, allow_cloud_whisper=True, caller=OWNER_CALLER)
    assert urlopen_calls == []

    # 2F. Zero budget cap blocks upload with BudgetExceeded.
    tr_zero = Transcriber(settings=settings, ledger=ledger_zero, enable_local_whisper=False)
    with pytest.raises(BudgetExceeded):
        tr_zero.transcribe(audio_path=audio, duration_s=30.0, allow_cloud_whisper=True, caller=OWNER_CALLER)
    assert urlopen_calls == []

    # 2G. Explicit per-video opt-in succeeds ONLY for that one video and does NOT leak to the next video.
    tr_gated = Transcriber(
        settings=settings, ledger=ledger_positive, cloud_poster=fake_cloud, enable_local_whisper=False
    )
    res_opt_in = tr_gated.transcribe(audio_path=audio, duration_s=30.0, allow_cloud_whisper=True, caller=OWNER_CALLER)
    assert res_opt_in.cloud_used is True and len(cloud_invocations) == 1
    assert ledger_positive.spent_today() > 0.0

    # Next video omits allow_cloud_whisper -> MUST stay blocked (no sticky global state!).
    res_next = tr_gated.transcribe(audio_path=audio, duration_s=30.0, caller=OWNER_CALLER)
    assert res_next.cloud_used is False and res_next.source == "none"
    assert len(cloud_invocations) == 1


def test_http_watch_defaults_to_cloud_blocked_and_rejects_visitor_cloud_opt_in(video_app, tmp_path, monkeypatch):
    """Over HTTP, /v1/jarvis/video/watch never calls cloud Whisper by default and returns 403 for visitor opt-in."""
    app, owner_hdr = video_app
    owner_client = TestClient(app, client=LOOPBACK)
    visitor_client = TestClient(app, client=REMOTE)

    monkeypatch.setattr(
        transcriber_mod,
        "urlopen",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("unexpected cloud upload")),
    )
    monkeypatch.setenv("GROQ_API_KEY", "qa-mock-groq-token-002")

    # Visitor attempting cloud opt-in gets 403 immediately.
    r_vis = visitor_client.post(
        "/v1/jarvis/video/watch",
        headers=owner_hdr,
        json={
            "source": "https://www.youtube.com/watch?v=QaCloudVis1",
            "allow_cloud_whisper": True,
        },
    )
    assert r_vis.status_code == 403

    # Owner watching with captions and omitted allow_cloud_whisper stays 100% offline/local.
    r_own = owner_client.post(
        "/v1/jarvis/video/watch",
        headers=owner_hdr,
        json={
            "source": "https://www.youtube.com/watch?v=QaCloudOwn1",
            "depth": "skim",
            "title": "Captions First Check",
            "captions_text": "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nCaptions never upload audio.\n",
            "duration_s": 10.0,
        },
    )
    assert r_own.status_code == 201
    assert r_own.json()["transcript_source"] == "captions"


# ------------------------------------------------------------------ 3. URL sanitization & SSRF prevention


MALICIOUS_VIDEO_URLS = [
    # Non-http(s) schemes (local file read, protocol smuggling, XSS)
    ("file-unix", "file:///etc/passwd"),
    ("file-localhost", "file://localhost/etc/hosts"),
    ("file-upper", "FILE:///C:/Windows/win.ini"),
    ("ftp-scheme", "ftp://example.com/video.mp4"),
    ("gopher-scheme", "gopher://127.0.0.1:70/_GET"),
    ("javascript-scheme", "javascript:alert(1)"),
    ("data-scheme", "data:text/plain;base64,SGVsbG8="),
    ("ssh-scheme", "ssh://example.com/repo"),
    # Localhost & internal DNS names (SSRF)
    ("localhost-bare", "http://localhost/video.mp4"),
    ("localhost-port", "https://localhost:8040/v1/jarvis/memory/search"),
    ("localhost-dot", "http://LOCALHOST./video.mp4"),
    ("localhost-sub", "http://api.localhost/video.mp4"),
    ("localhost-domain", "http://localhost.localdomain/video.mp4"),
    ("mdns-local", "http://nas.local/media.mp4"),
    ("internal-dns", "http://jarvis.internal/secret"),
    ("gcp-metadata-dns", "http://metadata.google.internal/computeMetadata/v1/"),
    # Loopback, private LAN, link-local, cloud metadata, CGNAT, and IPv6 SSRF IPs
    ("ipv4-loopback", "http://127.0.0.1:8040/v1/jarvis/video/queue"),
    ("ipv4-loopback-alt", "http://127.0.0.2/video.mp4"),
    ("ipv4-unspecified", "http://0.0.0.0:8040/video.mp4"),
    ("rfc1918-10", "http://10.0.0.1/internal.mp4"),
    ("rfc1918-172", "http://172.16.0.1/internal.mp4"),
    ("rfc1918-172-hi", "http://172.31.255.254/internal.mp4"),
    ("rfc1918-192", "http://192.168.1.1/cam.mp4"),
    ("aws-metadata", "http://169.254.169.254/latest/meta-data/"),
    ("cgnat-tailscale", "http://100.64.0.7:8040/video.mp4"),
    ("ipv6-loopback", "http://[::1]:8040/video.mp4"),
    ("ipv6-ula-fc", "http://[fc00::1]/video.mp4"),
    ("ipv6-ula-fd", "http://[fd12:3456::1]/video.mp4"),
    ("ipv6-link-local", "http://[fe80::1]/video.mp4"),
    ("ipv6-mapped-loopback", "http://[::ffff:127.0.0.1]/video.mp4"),
    ("ipv6-mapped-lan", "http://[::ffff:192.168.1.10]/video.mp4"),
    # Obfuscated IPv4 SSRF bypasses
    ("ipv4-decimal-int", "http://2130706433/video.mp4"),
    ("ipv4-hex-int", "http://0x7f000001/video.mp4"),
    ("ipv4-octal", "http://0177.0.0.1/video.mp4"),
    ("ipv4-shorthand", "http://127.1/video.mp4"),
    # Embedded credentials in URL authority
    ("creds-user-pass", "https://alice:hunter2@www.youtube.com/watch?v=SafeVideo01"),
    ("creds-token-only", "https://secret-api-token@youtu.be/SafeVideo01"),
    ("creds-empty-pass", "http://admin:@example.com/video.mp4"),
    ("creds-encoded", "https://user:p%40ssword@vimeo.com/123456"),
    # CLI flag injection & CRLF/whitespace smuggling
    ("flag-injection", "--exec=whoami"),
    ("crlf-smuggle", "https://www.youtube.com/watch?v=SafeVideo01\r\nX-Injected: 1"),
]


@pytest.fixture
def video_svc_light(tmp_path):
    """Lightweight VideoMemoryService (no full vault copy/sync) for fast parametrized URL checks."""
    from app.core.settings import Settings

    empty_vault = tmp_path / "empty-vault"
    empty_vault.mkdir(parents=True, exist_ok=True)
    s = Settings(home=tmp_path / "jarvis-home", vault=empty_vault, embed_model="", memory_sync_s=0)
    s.ensure_home()
    return VideoMemoryService(s, memory=None)


@pytest.mark.parametrize("case_id,bad_url", MALICIOUS_VIDEO_URLS, ids=[c[0] for c in MALICIOUS_VIDEO_URLS])
def test_url_sanitization_rejects_ssrf_file_and_embedded_credentials(video_svc_light, case_id, bad_url):
    """validate_video_url, is_url, capture_url, and watch all reject SSRF, file://, and credential URLs."""
    svc = video_svc_light
    fetcher_called: list[str] = []
    svc.media_fetcher = lambda src, work, depth: fetcher_called.append(src) or {}

    assert is_url(bad_url) is False, f"{case_id}: is_url unexpectedly accepted {bad_url!r}"
    with pytest.raises(ValueError):
        validate_video_url(bad_url)
    with pytest.raises(ValueError):
        svc.capture_url(bad_url, caller=OWNER_CALLER)

    # watch() must also reject every URI-schemed attack BEFORE touching media_fetcher or writing vault notes.
    if not bad_url.startswith("-"):
        with pytest.raises(ValueError):
            svc.watch(bad_url, depth="skim", caller=OWNER_CALLER)
    else:
        with pytest.raises((ValueError, FileNotFoundError)):
            svc.watch(bad_url, depth="skim", caller=OWNER_CALLER)

    assert fetcher_called == [], f"{case_id}: media_fetcher was invoked for malicious URL"
    assert svc.list_queue(caller=OWNER_CALLER) == []


def test_http_capture_and_watch_return_422_for_ssrf_file_and_credentials(video_app):
    """HTTP /capture and /watch reject file://, localhost, private LAN IPs, and embedded creds with HTTP 422."""
    app, owner_hdr = video_app
    owner_client = TestClient(app, client=LOOPBACK)

    samples = [
        "file:///etc/passwd",
        "http://localhost:8040/v1/jarvis/video/queue",
        "http://127.0.0.1:8040/health",
        "http://192.168.1.50/stream.mp4",
        "http://10.0.0.5/internal.mp4",
        "http://169.254.169.254/latest/meta-data/",
        "https://user:secretpass@www.youtube.com/watch?v=SafeVideo01",
    ]
    for bad_url in samples:
        r_cap = owner_client.post("/v1/jarvis/video/capture", headers=owner_hdr, json={"url": bad_url})
        assert r_cap.status_code == 422, f"/capture accepted {bad_url!r}: {r_cap.status_code}"
        r_watch = owner_client.post("/v1/jarvis/video/watch", headers=owner_hdr, json={"source": bad_url})
        assert r_watch.status_code == 422, f"/watch accepted {bad_url!r}: {r_watch.status_code}"


@pytest.mark.parametrize(
    "good_url",
    [
        "https://www.youtube.com/watch?v=SafeVideo01",
        "https://youtu.be/SafeVideo01",
        "https://vimeo.com/123456789",
        "http://example.com/talk.mp4",
    ],
)
def test_url_sanitization_allows_valid_public_http_video_urls(good_url):
    assert is_url(good_url) is True
    assert validate_video_url(good_url) == good_url


# ------------------------------------------------------------------ 4. Zero private/local path leaks (privacy-scan.mjs)


def test_sanitized_summary_and_watch_note_metadata_pass_privacy_scan(video_svc, vault, tmp_path):
    """Sanitized public summaries pass scripts/privacy-scan.mjs with 0 findings; local OS paths never leak."""
    svc, _, _ = video_svc

    # Create a real tiny synthetic clip inside a nested temp directory to verify local OS paths never leak into frontmatter.
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        local_clip = tmp_path / "local_recording_demo.mp4"
        subprocess.run(
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "testsrc=duration=2:size=320x180:rate=5",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                str(local_clip),
            ],
            check=True,
            capture_output=True,
        )
        local_res = svc.watch(
            str(local_clip),
            depth="watch",
            intent="verify local path stripping",
            title="Local Recording Privacy Check",
            captions_text="WEBVTT\n\n00:00:00.200 --> 00:00:01.800\nKeep local file paths out of frontmatter.\n",
            caller=OWNER_CALLER,
            now=datetime(2026, 12, 1, 14, 0, tzinfo=timezone.utc),
        )
        # Frontmatter `source` must store only the filename, never the absolute OS path.
        assert local_res.frontmatter["source"] == "local_recording_demo.mp4"
        assert local_res.frontmatter["source_url"] == ""
        note_text = _norm_nl((vault / local_res.note_path).read_text(encoding="utf-8"))
        assert str(tmp_path) not in note_text
        assert tmp_path.as_posix() not in note_text
        fm, _, _ = parse_watch_frontmatter(vault / local_res.note_path)
        watch_note_model().model_validate(fm)

    # Record a YouTube watch note and build a sanitized Learning-Log public summary (title + link + own takeaway).
    yt_res = svc.watch(
        "https://www.youtube.com/watch?v=CleanSum001",
        depth="skim",
        intent="learn hybrid retrieval",
        title="Hybrid Retrieval Design Patterns",
        channel="Systems Engineering",
        captions_text="WEBVTT\n\n00:00:10.000 --> 00:00:18.000\nCombine BM25 lexical recall with dense vector reranking.\n",
        duration_s=180.0,
        caller=OWNER_CALLER,
        now=datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc),
    )

    sanitized_dir = tmp_path / "sanitized_public_summary"
    sanitized_dir.mkdir(parents=True, exist_ok=True)
    summary_json = sanitized_dir / "learning-log-entry.json"
    summary_md = sanitized_dir / "learning-log-entry.md"

    # Public Learning Log promotes ONLY title, public URL, channel, duration, and owner's own takeaway (doc 14 §4.5).
    public_entry = {
        "video_id": yt_res.video_id,
        "title": yt_res.title,
        "channel": yt_res.frontmatter["channel"],
        "source_url": yt_res.frontmatter["source_url"],
        "duration": yt_res.frontmatter["duration"],
        "takeaway": "Hybrid BM25 plus vector reranking improves recall without leaving local-first indexing.",
    }
    summary_json.write_text(json.dumps(public_entry, indent=2) + "\n", encoding="utf-8")
    summary_md.write_text(
        f"# {public_entry['title']}\n\n"
        f"- Channel: {public_entry['channel']}\n"
        f"- Source: {public_entry['source_url']}\n"
        f"- Takeaway: {public_entry['takeaway']}\n",
        encoding="utf-8",
    )

    clean_proc = _run_privacy_scan(summary_json, summary_md)
    assert clean_proc.returncode == 0, f"Sanitized summary failed privacy-scan:\n{clean_proc.stdout}\n{clean_proc.stderr}"
    assert "PASS" in clean_proc.stdout

    # Negative control: if a vault path or Windows user path sneaks into a summary, privacy-scan MUST fail (exit 1).
    leaked_dir = tmp_path / "leaked_summary"
    leaked_dir.mkdir(parents=True, exist_ok=True)
    leaked_md = leaked_dir / "leaked.md"
    fake_win_path = "\\".join(["C:", "Users", "alice", "Desktop", "notes.md"])
    fake_vault_path = "/".join([_VAULT_TOKEN, "SecondBrain", _INBOX_DIR, "watched", "note.md"])
    fake_inputs_path = "/".join([_INPUTS_TOKEN, "watch-history.json"])
    leaked_md.write_text(
        f"Leak 1: {fake_win_path}\nLeak 2: {fake_vault_path}\nLeak 3: {fake_inputs_path}\n",
        encoding="utf-8",
    )
    leak_proc = _run_privacy_scan(leaked_md)
    assert leak_proc.returncode == 1, f"Expected privacy-scan failure on leaked paths, got {leak_proc.returncode}"
    assert "local-path/windows" in leak_proc.stdout
    assert f"private-path/{_VAULT_TOKEN}" in leak_proc.stdout
    assert f"private-path/{_INPUTS_TOKEN}" in leak_proc.stdout
