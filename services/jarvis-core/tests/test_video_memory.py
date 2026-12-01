"""Offline tests for the Video Memory Service (SDT-JRV-011; doc 14 §4, AGENTS.md R16/R20/R25).

Covers:
- VTT / SRT parsing & YouTube rolling auto-caption deduplication
- Real ``ffmpeg -f lavfi -i testsrc=duration=4:size=320x180:rate=10`` clip processing for Watch & Deep
- Strict Pydantic ``WatchNote`` contract validation (packages/world-data/generated/py/watch_note.py)
- Dedupe by ``video_id`` appending ``## Angle: <intent>`` instead of duplicating notes
- ``video_url`` capture queue & selective Google Takeout ``watch-history.json`` import
- 10-question timestamped recall eval citing exact ``https://youtu.be/<id>?t=<sec>`` links
- Network-mock R25 gate proving ZERO external audio upload without ``allow_cloud_whisper=True`` + owner + budget
- Privacy isolation proving ``public_index`` and visitor recall NEVER return any watch note chunk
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
from app.memory.notes import OWNER, read_note
from app.memory.service import PUBLIC_INDEX, Memory
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier
from app.video import transcriber as transcriber_mod
from app.video.service import VideoMemoryService, parse_watch_frontmatter, watch_note_model
from app.video.transcriber import (
    CloudWhisperForbidden,
    Transcriber,
    parse_srt_text,
    parse_vtt_text,
)
from conftest import FakeEngine

OWNER_CALLER = Caller(owner=True, via="test-owner")
LOOPBACK = ("127.0.0.1", 50000)
REMOTE = ("100.64.0.7", 50000)


# ------------------------------------------------------------------ Fixtures

ROLLING_YOUTUBE_VTT = """WEBVTT
Kind: captions
Language: en

00:00:01.000 --> 00:00:03.200 align:start position:0%
Welcome to<00:00:01.400><c> our</c><00:00:01.800><c> retrieval</c><00:00:02.200><c> workshop</c>

00:00:03.200 --> 00:00:06.000 align:start position:0%
Welcome to our retrieval workshop
Hybrid search<00:00:04.100><c> fuses</c><00:00:04.500><c> BM25</c><00:00:05.000><c> and</c><00:00:05.400><c> vectors</c>

00:00:06.000 --> 00:00:09.000 align:start position:0%
Hybrid search fuses BM25 and vectors
Reciprocal rank<00:00:07.200><c> fusion</c><00:00:07.800><c> uses</c><00:00:08.200><c> k=60</c>
"""

SAMPLE_SRT = """1
00:00:00,500 --> 00:00:03,000
<i>First</i> step: configure &amp; verify checkpoints.

2
00:00:03,000 --> 00:00:06,500
First step: configure &amp; verify checkpoints.
Second step: keep audio local by default.
"""


@pytest.fixture(scope="module")
def testsrc_clip(tmp_path_factory) -> Path:
    """Real synthetic 4-second video clip generated offline via ffmpeg testsrc."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("ffmpeg not installed on PATH")
    out = tmp_path_factory.mktemp("video-clip") / "testsrc_demo.mp4"
    res = subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=duration=4:size=320x180:rate=10",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(out),
        ],
        capture_output=True, text=True,
    )
    assert res.returncode == 0 and out.is_file() and out.stat().st_size > 0, res.stderr
    return out


@pytest.fixture
def video_env(settings):
    memory = Memory(settings)
    memory.sync()
    ledger = DailyLedger(settings.home / "budget.sqlite3", cap_usd=0.0, tz=settings.timezone)
    svc = VideoMemoryService(settings, memory=memory, ledger=ledger)
    yield svc, memory, ledger
    memory.close()


# ------------------------------------------------------------------ 1. VTT / SRT parsing

def test_parse_vtt_deduplicates_rolling_youtube_auto_captions():
    segs = parse_vtt_text(ROLLING_YOUTUBE_VTT)
    texts = [s["text"] for s in segs]
    assert texts == [
        "Welcome to our retrieval workshop",
        "Hybrid search fuses BM25 and vectors",
        "Reciprocal rank fusion uses k=60",
    ]
    assert segs[0]["start"] == 1.0
    assert segs[1]["start"] == 3.2
    assert segs[2]["start"] == 6.0


def test_parse_srt_strips_tags_unescapes_and_dedupes():
    segs = parse_srt_text(SAMPLE_SRT)
    assert [s["text"] for s in segs] == [
        "First step: configure & verify checkpoints.",
        "Second step: keep audio local by default.",
    ]
    assert segs[0]["start"] == 0.5 and segs[1]["start"] == 3.0


# ------------------------------------------------------------------ 2. Cloud Whisper R25 gate (network mock)

def test_cloud_whisper_zero_network_upload_without_flag_owner_and_budget(tmp_path, settings, monkeypatch):
    """Network-mock proof: ZERO external upload occurs unless allow_cloud_whisper=True, owner, and budget pass."""
    audio = tmp_path / "sample.mp3"
    audio.write_bytes(b"ID3" + b"\x00" * 128)

    network_calls: list[Any] = []

    def fail_if_called(*args, **kwargs):
        network_calls.append((args, kwargs))
        raise AssertionError("forbidden network upload attempted!")

    monkeypatch.setattr(transcriber_mod, "urlopen", fail_if_called)
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-token-001")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-token-001")

    ledger_zero = DailyLedger(settings.home / "budget-zero.sqlite3", cap_usd=0.0, tz=settings.timezone)
    tr_zero = Transcriber(settings=settings, ledger=ledger_zero, enable_local_whisper=False)

    # Case A: default allow_cloud_whisper=False -> zero upload, returns source='none'.
    res = tr_zero.transcribe(audio_path=audio, duration_s=30.0, caller=OWNER_CALLER)
    assert res.source == "none" and res.cloud_used is False and network_calls == []

    # Case B: direct transcribe_cloud with allow_cloud_whisper=False -> raises CloudWhisperForbidden, zero upload.
    with pytest.raises(CloudWhisperForbidden):
        tr_zero.transcribe_cloud(audio, allow_cloud_whisper=False, caller=OWNER_CALLER, duration_s=30.0)
    assert network_calls == []

    # Case C: allow_cloud_whisper=True but VISITOR -> raises CloudWhisperForbidden, zero upload.
    with pytest.raises(CloudWhisperForbidden):
        tr_zero.transcribe(audio_path=audio, duration_s=30.0, allow_cloud_whisper=True, caller=VISITOR)
    assert network_calls == []

    # Case D: allow_cloud_whisper=True + OWNER, but daily_cap_usd == 0 -> raises BudgetExceeded, zero upload.
    with pytest.raises(BudgetExceeded):
        tr_zero.transcribe(audio_path=audio, duration_s=30.0, allow_cloud_whisper=True, caller=OWNER_CALLER)
    assert network_calls == []

    # Case E: allow_cloud_whisper=True + OWNER + positive budget -> permitted and billed to DailyLedger.
    ledger_ok = DailyLedger(settings.home / "budget-ok.sqlite3", cap_usd=1.0, tz=settings.timezone)
    uploaded: list[tuple[str, str]] = []

    def fake_post(endpoint: str, api_key: str, model: str, path: Path, word_timestamps: bool) -> dict[str, Any]:
        uploaded.append((endpoint, model))
        return {"duration": 60.0, "segments": [{"start": 0.0, "end": 4.0, "text": "Authorized cloud transcript."}]}

    tr_ok = Transcriber(settings=settings, ledger=ledger_ok, cloud_poster=fake_post, enable_local_whisper=False)
    ok_res = tr_ok.transcribe(audio_path=audio, duration_s=60.0, allow_cloud_whisper=True, caller=OWNER_CALLER)
    assert ok_res.cloud_used is True
    assert ok_res.source == "whisper (groq, cloud)"
    assert ok_res.segments[0]["text"] == "Authorized cloud transcript."
    assert len(uploaded) == 1 and ledger_ok.spent_today() > 0


def test_captions_first_and_local_whisper_fallback(tmp_path, settings):
    audio = tmp_path / "local.mp3"
    audio.write_bytes(b"ID3" + b"\x00" * 64)
    local_calls: list[Path] = []

    def fake_local(path: Path, *, model: str, word_timestamps: bool):
        local_calls.append(path)
        return [{"start": 0.0, "end": 3.0, "text": "Transcribed locally on CPU."}], f"local whisper ({model}, cpu/int8)", []

    tr = Transcriber(settings=settings, local_runner=fake_local)

    # Captions exist -> local Whisper must not even run.
    c_res = tr.transcribe(captions_text=ROLLING_YOUTUBE_VTT, audio_path=audio, caller=OWNER_CALLER)
    assert c_res.source == "captions" and c_res.local_used is False and local_calls == []

    # No captions -> local Whisper runs, cloud never runs.
    l_res = tr.transcribe(audio_path=audio, caller=OWNER_CALLER)
    assert l_res.local_used is True and l_res.cloud_used is False
    assert l_res.source == "local whisper (base, cpu/int8)"
    assert len(local_calls) == 1


# ------------------------------------------------------------------ 3. Skim / Watch / Deep + WatchNote schema

def test_skim_writes_schema_valid_watch_note_in_owner_inbox(video_env, vault, tmp_path):
    svc, _, _ = video_env
    vtt = tmp_path / "talk.vtt"
    vtt.write_text(ROLLING_YOUTUBE_VTT, encoding="utf-8")

    res = svc.watch(
        "https://www.youtube.com/watch?v=SkimTest123",
        depth="skim",
        intent="understand hybrid retrieval fusion",
        title="Hybrid Retrieval: BM25 + Vectors",
        channel="Systems Lab",
        captions_path=vtt,
        duration_s=125.0,
        caller=OWNER_CALLER,
        now=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
    )
    assert res.depth == "skim"
    assert res.visibility == OWNER
    assert res.deduped is False
    assert res.frame_count == 0
    assert res.hero_frames == []
    assert res.note_path.startswith("00-inbox/watched/")
    assert res.note_path.endswith("-2026-12-01.md")

    note_file = vault / res.note_path
    assert note_file.is_file()
    assert (vault / res.transcript_path).is_file()

    # Validate parsed YAML frontmatter against generated Pydantic WatchNote (R20).
    fm, _, body = parse_watch_frontmatter(note_file)
    validated = watch_note_model().model_validate(fm)
    assert validated.video_id == "SkimTest123"
    assert validated.depth == "skim"
    assert validated.transcript_source == "captions"
    assert validated.hero_frames == []
    assert "visibility: owner" in body
    assert "visibility: public" not in note_file.read_text(encoding="utf-8")
    assert read_note(vault, note_file).visibility == OWNER


def test_watch_and_deep_with_real_ffmpeg_testsrc_clip(video_env, vault, testsrc_clip, tmp_path):
    svc, _, _ = video_env
    vtt = tmp_path / "clip.vtt"
    vtt.write_text(
        "WEBVTT\n\n"
        "00:00:00.200 --> 00:00:01.800\nWhy do draw calls spike on mobile WebGL?\n\n"
        "00:00:01.800 --> 00:00:03.800\nInstancedMesh merges two hundred islands into one draw call.\n",
        encoding="utf-8",
    )

    # Watch depth on real ffmpeg clip.
    watch_res = svc.watch(
        str(testsrc_clip),
        depth="watch",
        intent="check hero webp thumbnails",
        title="Synthetic Testsrc Clip",
        captions_path=vtt,
        caller=OWNER_CALLER,
        now=datetime(2026, 12, 1, 11, 0, tzinfo=timezone.utc),
    )
    assert watch_res.depth == "watch"
    assert 1 <= watch_res.frame_count <= 40
    assert 1 <= len(watch_res.hero_frames) <= 6
    assert all(h.startswith("hero-") and h.endswith(".webp") for h in watch_res.hero_frames)

    note_file = vault / watch_res.note_path
    for hero in watch_res.hero_frames:
        assert (note_file.parent / hero).is_file()
    fm, _, _ = parse_watch_frontmatter(note_file)
    validated = watch_note_model().model_validate(fm)
    assert validated.depth == "watch" and validated.source_url == ""

    # Deep depth on a second copy (distinct bytes -> distinct local video_id) with focus range + 0-10s hook.
    deep_clip = tmp_path / "deep_copy.mp4"
    deep_clip.write_bytes(testsrc_clip.read_bytes() + b"\x00")
    deep_res = svc.watch(
        str(deep_clip),
        depth="deep",
        intent="inspect 0-10s hook and focused range",
        start=1.0,
        end=3.5,
        title="Synthetic Deep Clip",
        captions_path=vtt,
        caller=OWNER_CALLER,
        now=datetime(2026, 12, 1, 11, 5, tzinfo=timezone.utc),
    )
    assert deep_res.depth == "deep"
    assert deep_res.hook["ran"] is True
    assert deep_res.hook["frame_count"] >= 1
    assert deep_res.hook["hook_pattern"] == "question"
    assert deep_res.hook["word_count"] >= 8
    assert 1 <= len(deep_res.hero_frames) <= 6

    deep_fm, _, deep_body = parse_watch_frontmatter(vault / deep_res.note_path)
    watch_note_model().model_validate(deep_fm)
    assert "## Hook microscope (0-10s)" in deep_body
    assert "Focus range:" in deep_body


# ------------------------------------------------------------------ 4. Dedupe by video_id

def test_rewatch_same_video_id_appends_angle_without_duplicate(video_env, vault):
    svc, _, _ = video_env
    url = "https://www.youtube.com/watch?v=DedupeId001"

    first = svc.watch(
        url, depth="skim", intent="initial architecture overview", title="Distributed Consensus",
        captions_text=ROLLING_YOUTUBE_VTT, duration_s=90.0, caller=OWNER_CALLER,
        now=datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc),
    )
    second = svc.watch(
        url, depth="skim", intent="compare quorum latency tradeoffs", title="Distributed Consensus",
        captions_text=ROLLING_YOUTUBE_VTT, duration_s=90.0, caller=OWNER_CALLER,
        now=datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc),
    )

    assert second.deduped is True
    assert second.note_path == first.note_path
    watched_dirs = list((vault / "00-inbox" / "watched").iterdir())
    assert len(watched_dirs) == 1

    note_file = vault / first.note_path
    fm, _, body = parse_watch_frontmatter(note_file)
    watch_note_model().model_validate(fm)
    assert fm["updated"] == "2026-12-02"
    assert "## Angle: compare quorum latency tradeoffs" in body


# ------------------------------------------------------------------ 5. Queue + Selective Takeout import

def test_capture_queue_and_selective_takeout_import(video_env, tmp_path):
    svc, _, _ = video_env
    item = svc.capture_url(
        "https://www.youtube.com/watch?v=QueueVid001",
        intent="check benchmark numbers",
        depth="skim",
        caller=OWNER_CALLER,
    )
    assert item.capture_type == "video_url" and item.video_id == "QueueVid001" and item.status == "queued"

    # Re-queuing same video_id dedupes the active queue row.
    item2 = svc.capture_url(
        "https://youtu.be/QueueVid001",
        intent="updated intent",
        depth="watch",
        caller=OWNER_CALLER,
    )
    assert item2.id == item.id and item2.intent == "updated intent" and item2.depth == "watch"

    # Google Takeout watch-history.json fixture with 5 videos.
    takeout = tmp_path / "watch-history.json"
    takeout.write_text(json.dumps([
        {"title": "Watched Alpha RAG Talk", "titleUrl": "https://www.youtube.com/watch?v=TakeoutA001",
         "subtitles": [{"name": "AI Lab"}], "time": "2026-11-20T18:00:00.000Z"},
        {"title": "Watched Beta Shader Deep Dive", "titleUrl": "https://www.youtube.com/watch?v=TakeoutB002",
         "subtitles": [{"name": "Graphics Club"}], "time": "2026-11-21T19:00:00.000Z"},
        {"title": "Watched Gamma Passkey Auth", "titleUrl": "https://www.youtube.com/watch?v=TakeoutC003",
         "subtitles": [{"name": "SecOps"}], "time": "2026-11-22T20:00:00.000Z"},
        {"title": "Watched Delta Cooking", "titleUrl": "https://www.youtube.com/watch?v=TakeoutD004",
         "subtitles": [{"name": "Kitchen"}], "time": "2026-11-23T21:00:00.000Z"},
        {"title": "Watched Epsilon Music", "titleUrl": "https://www.youtube.com/watch?v=TakeoutE005",
         "subtitles": [{"name": "Sounds"}], "time": "2026-11-24T22:00:00.000Z"},
    ]), encoding="utf-8")

    # Never imports all automatically: empty or wildcard selection imports ZERO.
    empty = svc.import_takeout(takeout, include_ids=[], caller=OWNER_CALLER)
    assert empty["queued_count"] == 0 and empty["skipped_count"] == 5

    wildcard = svc.import_takeout(takeout, include_ids=["*", "all"], caller=OWNER_CALLER)
    assert wildcard["queued_count"] == 0 and wildcard["skipped_count"] == 5

    # Only explicitly selected IDs are imported.
    picked = svc.import_takeout(takeout, include_ids=["TakeoutA001", "TakeoutC003"], caller=OWNER_CALLER)
    assert picked["queued_count"] == 2 and picked["skipped_count"] == 3
    assert {it["video_id"] for it in picked["imported"]} == {"TakeoutA001", "TakeoutC003"}


# ------------------------------------------------------------------ 6. 10-question timestamped recall eval

EVAL_VIDEOS = [
    {
        "video_id": "RagEvalVid1",
        "url": "https://www.youtube.com/watch?v=RagEvalVid1",
        "title": "Production Hybrid RAG Architecture",
        "channel": "Retrieval Engineering",
        "duration_s": 420.0,
        "vtt": (
            "WEBVTT\n\n"
            "00:00:18.000 --> 00:00:26.000\n"
            "Never split fenced markdown code blocks when chunking technical notes.\n\n"
            "00:01:32.000 --> 00:01:41.000\n"
            "Reciprocal rank fusion blends BM25 keyword scores with cosine similarity using constant k equals sixty.\n\n"
            "00:03:05.000 --> 00:03:15.000\n"
            "SQLite secure_delete pragma plus vacuum ensures deleted private paragraphs leave zero bytes on disk.\n\n"
            "00:05:12.000 --> 00:05:22.000\n"
            "Always benchmark recall at five on thirty unseen paraphrase questions before tweaking embeddings.\n"
        ),
    },
    {
        "video_id": "WebGlBudg02",
        "url": "https://www.youtube.com/watch?v=WebGlBudg02",
        "title": "Keeping Three.js Worlds Under 100 Draw Calls",
        "channel": "Shader Craft",
        "duration_s": 360.0,
        "vtt": (
            "WEBVTT\n\n"
            "00:00:42.000 --> 00:00:52.000\n"
            "Pack every island trailer poster into one shared texture atlas to avoid extra draw calls.\n\n"
            "00:02:15.000 --> 00:02:25.000\n"
            "Only the nearest island within twelve meters mounts the single shared HTML video element.\n\n"
            "00:04:10.000 --> 00:04:20.000\n"
            "Low power battery mode disables live video playback and shows static WebP posters instead.\n"
        ),
    },
    {
        "video_id": "LocalWhsp03",
        "url": "https://www.youtube.com/watch?v=LocalWhsp03",
        "title": "Local Whisper and Passkey Privacy Gates",
        "channel": "Privacy First AI",
        "duration_s": 300.0,
        "vtt": (
            "WEBVTT\n\n"
            "00:00:25.000 --> 00:00:35.000\n"
            "Faster-whisper small quantized to int8_float16 runs at zero point zero nine real time factor on GTX 1650.\n\n"
            "00:01:50.000 --> 00:02:02.000\n"
            "WebAuthn ES256 hardware passkeys unlock the envelope encryption key without storing passwords.\n\n"
            "00:03:40.000 --> 00:03:52.000\n"
            "Cloud audio transcription must stay locked unless the owner explicitly flips the per-video flag and daily cap permits.\n"
        ),
    },
]

RECALL_EVAL_QUESTIONS = [
    ("q01", "How should fenced markdown code blocks be handled during chunking?", "RagEvalVid1", 18),
    ("q02", "What constant does reciprocal rank fusion use to blend BM25 and cosine similarity?", "RagEvalVid1", 92),
    ("q03", "How does SQLite secure_delete and vacuum prevent deleted private bytes from remaining?", "RagEvalVid1", 185),
    ("q04", "How many unseen paraphrase questions should recall at five be benchmarked on?", "RagEvalVid1", 312),
    ("q05", "How do we pack island trailer posters into one shared texture atlas?", "WebGlBudg02", 42),
    ("q06", "Within how many meters does the nearest island mount the shared HTML video element?", "WebGlBudg02", 135),
    ("q07", "What does low power battery mode show instead of live video playback?", "WebGlBudg02", 250),
    ("q08", "What real time factor does faster-whisper int8_float16 achieve on GTX 1650?", "LocalWhsp03", 25),
    ("q09", "How do WebAuthn ES256 hardware passkeys unlock envelope encryption without passwords?", "LocalWhsp03", 110),
    ("q10", "When is cloud audio transcription allowed with the per-video flag and daily cap?", "LocalWhsp03", 220),
]


def test_ten_question_timestamped_recall_eval(video_env):
    """10-question recall eval: every answer cites the exact video_id and exact ?t=<sec> link."""
    svc, _, _ = video_env
    for v in EVAL_VIDEOS:
        svc.watch(
            v["url"],
            depth="skim",
            intent="eval indexing",
            title=v["title"],
            channel=v["channel"],
            captions_text=v["vtt"],
            duration_s=v["duration_s"],
            caller=OWNER_CALLER,
            now=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
        )

    assert len(RECALL_EVAL_QUESTIONS) == 10
    hits_exact = 0
    for qid, question, expected_vid, expected_sec in RECALL_EVAL_QUESTIONS:
        moments = svc.recall(question, caller=OWNER_CALLER, k=5)
        assert moments, f"{qid}: no moments returned"
        top = moments[0]
        expected_url = f"https://youtu.be/{expected_vid}?t={expected_sec}"
        assert top.video_id == expected_vid, f"{qid}: got {top.video_id}, expected {expected_vid}"
        assert top.timestamp_s == expected_sec, f"{qid}: got t={top.timestamp_s}s, expected t={expected_sec}s"
        assert top.url == expected_url, f"{qid}: got {top.url}, expected {expected_url}"
        hits_exact += 1

    assert hits_exact == 10


# ------------------------------------------------------------------ 7. Privacy isolation & FastAPI HTTP routes

@pytest.fixture
def api_app(settings):
    engines = {n: FakeEngine(n) for n in (LOCAL, CLAUDE, AGY, CLOUD)}
    app = build_app(
        settings,
        tiers=lambda s, ledger: [Tier(n, e, lambda policy, n=n: n) for n, e in engines.items()],
    )
    yield app, {"Authorization": f"Bearer {app.state.jarvis_owner_token}"}
    app.state.jarvis_memory.close()


def _public_index_bytes(home: Path) -> bytes:
    out = b""
    for suffix in ("", "-wal", "-shm"):
        p = home / (PUBLIC_INDEX + suffix)
        if p.exists():
            out += p.read_bytes()
    return out


def test_public_index_never_returns_watch_note_and_routes_enforce_owner_403(api_app, settings):
    app, owner_hdr = api_app
    owner_client = TestClient(app, client=LOOPBACK)
    visitor_client = TestClient(app, client=REMOTE)
    anon_client = TestClient(app, client=LOOPBACK)

    canary = "qzvideomemorycanary"
    vtt = f"WEBVTT\n\n00:01:15.000 --> 00:01:22.000\nPrivate note mentions {canary} architecture secret.\n"

    # Owner watches video via HTTP route.
    r = owner_client.post(
        "/v1/jarvis/video/watch",
        headers=owner_hdr,
        json={
            "source": "https://www.youtube.com/watch?v=PrivCanary1",
            "depth": "skim",
            "intent": "privacy boundary verification",
            "title": "Owner Private Watch Note",
            "captions_text": vtt,
            "duration_s": 100.0,
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["visibility"] == "owner"
    watch_note_model().model_validate(body["frontmatter"])

    # Full memory sync to prove syncing never promotes a watch note into public_index.
    app.state.jarvis_memory.sync()

    # Owner recall finds exact timestamped deep link.
    own_recall = owner_client.get(
        "/v1/jarvis/video/recall", params={"q": canary}, headers=owner_hdr
    )
    assert own_recall.status_code == 200
    own_data = own_recall.json()
    assert own_data["scope"] == "owner" and len(own_data["moments"]) == 1
    assert own_data["moments"][0]["url"] == "https://youtu.be/PrivCanary1?t=75"

    # Visitor recall (remote client OR owner with as_visitor=true) NEVER sees the watch note!
    for client, params in [
        (visitor_client, {"q": canary}),
        (owner_client, {"q": canary, "as_visitor": "true"}),
    ]:
        vis_recall = client.get("/v1/jarvis/video/recall", params=params, headers=owner_hdr)
        assert vis_recall.status_code == 200
        assert vis_recall.json() == {"scope": "public", "query": canary, "moments": []}

    # Public index itself has ZERO hits AND ZERO raw/stemmed bytes of the canary!
    assert app.state.jarvis_public_memory.search(canary, 20) == []
    assert canary[:-1].encode() not in _public_index_bytes(settings.home).lower()

    # All capture / queue / watch / takeout routes are owner-only (HTTP 403 for visitors, 401 without token).
    assert visitor_client.post(
        "/v1/jarvis/video/capture", headers=owner_hdr, json={"url": "https://youtu.be/PrivCanary1"}
    ).status_code == 403
    assert visitor_client.get("/v1/jarvis/video/queue", headers=owner_hdr).status_code == 403
    assert visitor_client.post(
        "/v1/jarvis/video/watch", headers=owner_hdr, json={"source": "https://youtu.be/PrivCanary1"}
    ).status_code == 403
    assert visitor_client.post(
        "/v1/jarvis/video/takeout", headers=owner_hdr, json={"path": "watch-history.json", "include_ids": []}
    ).status_code == 403

    assert anon_client.post("/v1/jarvis/video/capture", json={"url": "https://youtu.be/PrivCanary1"}).status_code == 401
    assert anon_client.get("/v1/jarvis/video/recall", params={"q": canary}).status_code == 401

    # Owner capture + queue over HTTP works cleanly.
    cap = owner_client.post(
        "/v1/jarvis/video/capture",
        headers=owner_hdr,
        json={"url": "https://www.youtube.com/watch?v=QueueHttp01", "intent": "later skim"},
    )
    assert cap.status_code == 201 and cap.json()["capture_type"] == "video_url"
    q_list = owner_client.get("/v1/jarvis/video/queue", headers=owner_hdr)
    assert q_list.status_code == 200 and q_list.json()["count"] == 1


def test_visitor_recall_never_touches_owner_index_and_cloud_http_respects_budget(
    api_app, testsrc_clip, tmp_path, monkeypatch
):
    app, owner_hdr = api_app
    owner_client = TestClient(app, client=LOOPBACK)
    visitor_client = TestClient(app, client=REMOTE)

    # Rig owner.search to explode if a visitor recall ever reaches it.
    def boom(*args, **kwargs):
        raise AssertionError("visitor recall touched owner_index!")

    monkeypatch.setattr(app.state.jarvis_memory.owner, "search", boom)
    r_vis = visitor_client.get("/v1/jarvis/video/recall", params={"q": "anything"}, headers=owner_hdr)
    assert r_vis.status_code == 200 and r_vis.json() == {"scope": "public", "query": "anything", "moments": []}
    r_as_vis = owner_client.get(
        "/v1/jarvis/video/recall", params={"q": "anything", "as_visitor": "true"}, headers=owner_hdr
    )
    assert r_as_vis.status_code == 200 and r_as_vis.json()["moments"] == []

    # HTTP /watch with allow_cloud_whisper=True when daily_cap_usd=0 returns 402 and makes ZERO network calls.
    monkeypatch.setattr(transcriber_mod, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("uploaded!")))
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-token-002")
    app.state.jarvis_video.transcriber.enable_local_whisper = False
    r_cloud = owner_client.post(
        "/v1/jarvis/video/watch",
        headers=owner_hdr,
        json={
            "source": str(testsrc_clip),
            "depth": "watch",
            "title": "No Captions Budget Refused",
            "allow_cloud_whisper": True,
        },
    )
    assert r_cloud.status_code == 402

    # HTTP /takeout selective import works for owner.
    takeout = tmp_path / "takeout.json"
    takeout.write_text(json.dumps([
        {"title": "Watched Select Me", "titleUrl": "https://www.youtube.com/watch?v=HttpTake001",
         "subtitles": [{"name": "Channel"}], "time": "2026-11-29T10:00:00Z"},
        {"title": "Watched Skip Me", "titleUrl": "https://www.youtube.com/watch?v=HttpTake002",
         "subtitles": [{"name": "Channel"}], "time": "2026-11-29T11:00:00Z"},
    ]), encoding="utf-8")
    r_takeout = owner_client.post(
        "/v1/jarvis/video/takeout",
        headers=owner_hdr,
        json={"path": str(takeout), "include_ids": ["HttpTake001"]},
    )
    assert r_takeout.status_code == 200
    assert r_takeout.json()["queued_count"] == 1 and r_takeout.json()["skipped_count"] == 1


def test_cloud_whisper_releases_budget_reservation_on_upload_failure(tmp_path, settings, monkeypatch):
    audio = tmp_path / "fail.mp3"
    audio.write_bytes(b"ID3" + b"\x00" * 64)
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-token-003")
    ledger = DailyLedger(settings.home / "budget-fail.sqlite3", cap_usd=1.0, tz=settings.timezone)

    def broken_post(*args, **kwargs):
        raise RuntimeError("simulated upstream 503")

    tr = Transcriber(settings=settings, ledger=ledger, cloud_poster=broken_post, enable_local_whisper=False)
    with pytest.raises(RuntimeError, match="simulated upstream 503"):
        tr.transcribe(audio_path=audio, duration_s=120.0, allow_cloud_whisper=True, caller=OWNER_CALLER)
    assert ledger.spent_today() == 0.0

