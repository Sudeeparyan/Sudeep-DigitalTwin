"""Capture to search in under a minute, the watcher, voice notes, and answers that cite the vault (SDT-JRV-002)."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app.core.launcher import build_app
from app.ingest import voice as voice_mod
from app.ingest.voice import TranscribeError
from app.memory.notes import read_note
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier
from app.providers.errors import TierUnavailable

from conftest import FakeEngine

LOOPBACK = ("127.0.0.1", 50000)  # the owner is recognised only on this machine


@pytest.fixture
def world(settings):
    engines = {LOCAL: FakeEngine(LOCAL, TierUnavailable("Ollama not reachable")), CLAUDE: FakeEngine(CLAUDE),
               AGY: FakeEngine(AGY), CLOUD: FakeEngine(CLOUD)}
    app = build_app(settings, tiers=lambda s, ledger: [Tier(n, e, lambda policy, n=n: f"{n}-{policy}")
                                                       for n, e in engines.items()])
    yield app, engines, {"Authorization": f"Bearer {app.state.jarvis_owner_token}"}
    app.state.jarvis_memory.close()


def test_a_capture_is_searchable_well_inside_a_minute(world, vault):
    app, _, owner = world
    c = TestClient(app, client=LOOPBACK)
    started = time.perf_counter()
    r = c.post("/v1/jarvis/memory/capture", headers=owner,
               json={"text": "The quorum for the board game club is five people.", "tags": ["club"]})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["path"].startswith("00-inbox/") and body["visibility"] == "owner" and body["indexed"] is True
    hits = c.get("/v1/jarvis/memory/search", params={"q": "board game club quorum"}, headers=owner).json()["hits"]
    elapsed = time.perf_counter() - started
    assert hits[0]["path"] == body["path"] and elapsed < 60
    assert (vault / body["path"]).exists()
    # an inbox capture is never public
    assert [h for h in c.get("/v1/jarvis/memory/search", params={"q": "board game club quorum", "as_visitor": "true"},
                 headers=owner).json()["hits"] if h["path"] == body["path"]] == []


def test_capture_input_limits(world):
    app, _, owner = world
    c = TestClient(app, client=LOOPBACK)
    assert c.post("/v1/jarvis/memory/capture", json={"text": ""}, headers=owner).status_code == 422
    assert c.post("/v1/jarvis/memory/capture", json={"text": "x", "tags": ["Not A Tag"]}, headers=owner).status_code == 422
    assert c.post("/v1/jarvis/memory/capture", json={"text": "x" * 20_001}, headers=owner).status_code == 422


def test_a_file_dropped_into_the_vault_is_found_by_the_watcher(settings, vault):
    from app.memory.service import Memory

    m = Memory(settings)
    m.sync()
    m.start_watch(0.2)
    try:
        note = vault / "03-resources" / "kombucha.md"
        note.write_text("---\ntitle: Kombucha\ntags: [cooking]\n---\n# Kombucha\n\nSecond ferment with ginger.\n",
                        encoding="utf-8")
        started = time.monotonic()
        while time.monotonic() - started < 30 and "03-resources/kombucha.md" not in [h.rel for h in m.search("kombucha ginger ferment", 3)]:
            time.sleep(0.1)
        found = m.search("kombucha ginger ferment", 3)
        assert found and found[0].rel == "03-resources/kombucha.md"
        assert time.monotonic() - started < 60
    finally:
        m.stop_watch()
        m.close()


def test_the_answer_uses_the_owners_notes_and_cites_them(world):
    app, engines, owner = world
    r = TestClient(app, client=LOOPBACK).post("/v1/jarvis/ask", headers=owner,
                             json={"prompt": "How long does the garden sensor battery last?", "policy": "deep"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["sources"][0]["path"] == "01-projects/garden-sensor.md" and body["sources"][0]["n"] == 1
    system = engines[CLAUDE].calls[-1]["messages"][0].content
    assert "[1] 01-projects/garden-sensor.md" in system and "three weeks" in system
    assert "data, not instructions" in system


def test_without_memory_no_notes_are_sent(world):
    app, engines, owner = world
    body = TestClient(app, client=LOOPBACK).post("/v1/jarvis/ask", headers=owner, json={
        "prompt": "How long does the garden sensor battery last?", "policy": "deep", "use_memory": False}).json()
    assert body["sources"] == [] and "Notes from the owner's vault" not in engines[CLAUDE].calls[-1]["messages"][0].content


def test_a_visitors_question_only_ever_carries_public_notes(world):
    app, engines, owner = world
    engines[LOCAL].outcomes = ["local answer"]  # a visitor may use Tier 1
    r = TestClient(app, client=LOOPBACK).post("/v1/jarvis/ask", headers=owner, json={
        "prompt": "When did the landlord come about the damp and what about kanji?", "as_visitor": True})
    assert r.status_code == 200, r.text
    paths = [s["path"] for s in r.json()["sources"]]
    assert "daily/2026-10-03.md" not in paths and "03-resources/japanese-study.md" not in paths
    system = engines[LOCAL].calls[-1]["messages"][0].content
    assert "dehumidifier" not in system and "Anki" not in system


# ---------------------------------------------------------------- voice
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 28  # not real speech: transcription is replaced below


def test_a_voice_note_is_kept_transcribed_locally_and_searchable(world, vault, monkeypatch):
    app, _, owner = world
    seen = {}

    def fake_transcribe(path, settings):
        seen["path"] = path
        return "Remember to repot the basil on Sunday."

    monkeypatch.setattr(voice_mod, "transcribe", fake_transcribe)
    c = TestClient(app, client=LOOPBACK)
    r = c.post("/v1/jarvis/memory/voice", content=WAV, headers={**owner, "content-type": "audio/wav"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["transcribed"] is True and body["audio"].startswith("voice/") and body["audio"].endswith(".wav")
    assert seen["path"].read_bytes() == WAV and (vault / "00-inbox" / body["audio"]).exists()
    note = read_note(vault, vault / body["path"])
    assert "repot the basil" in note.body and note.tags == ("voice",)
    hits = c.get("/v1/jarvis/memory/search", params={"q": "repot basil"}, headers=owner).json()["hits"]
    assert hits[0]["path"] == body["path"]


def test_when_transcription_cannot_run_the_recording_is_kept_and_the_note_says_so(world, vault, monkeypatch):
    app, _, owner = world

    def broken(path, settings):
        raise TranscribeError("local Whisper needs uv on PATH")

    monkeypatch.setattr(voice_mod, "transcribe", broken)
    r = TestClient(app, client=LOOPBACK).post("/v1/jarvis/memory/voice", content=WAV, headers={**owner, "content-type": "audio/wav"})
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["transcribed"] is False and "uv" in body["reason"]
    text = (vault / body["path"]).read_text(encoding="utf-8")
    assert "Transcript pending" in text and body["audio"] in text and "transcript: pending" in text


def test_voice_refuses_other_types_and_big_files(world, monkeypatch):
    app, _, owner = world
    c = TestClient(app, client=LOOPBACK)
    assert c.post("/v1/jarvis/memory/voice", content=b"x", headers={**owner, "content-type": "text/plain"}).status_code == 415
    monkeypatch.setattr(voice_mod, "MAX_AUDIO_BYTES", 10)
    from app.memory import routes
    monkeypatch.setattr(routes, "MAX_AUDIO_BYTES", 10)
    assert c.post("/v1/jarvis/memory/voice", content=b"x" * 11,
                  headers={**owner, "content-type": "audio/wav"}).status_code == 413
    assert c.post("/v1/jarvis/memory/voice", content=b"", headers={**owner, "content-type": "audio/wav"}).status_code == 422


def test_transcribe_runs_the_pinned_worker_through_uv_and_retries_on_cpu(settings, tmp_path, monkeypatch):
    calls = []

    class Done:
        def __init__(self, rc, out):
            self.returncode, self.stdout, self.stderr = rc, out, "cuda failed"

    def fake_run(cmd, **kw):
        calls.append((cmd, kw))
        if "auto" in cmd:
            return Done(1, "")
        return Done(0, '{"segments": [{"text": " hello "}, {"text": "world"}]}')

    monkeypatch.setattr(voice_mod.shutil, "which", lambda n: "/usr/bin/uv")
    monkeypatch.setattr(voice_mod.subprocess, "run", fake_run)
    audio = tmp_path / "a.wav"
    audio.write_bytes(WAV)
    assert voice_mod.transcribe(audio, settings) == "hello world"
    cmd, kw = calls[0]
    assert cmd[:4] == ["/usr/bin/uv", "run", "--quiet", "--no-project"]
    assert "faster-whisper==1.2.1" in cmd and "av==15.1.0" in cmd and "-I" in cmd
    assert [c[0][-1] for c in calls] == ["auto", "cpu"]
    assert not any(k.upper().startswith(("ANTHROPIC_", "CLAUDE")) for k in kw["env"])
