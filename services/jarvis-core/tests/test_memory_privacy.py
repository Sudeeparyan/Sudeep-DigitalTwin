"""The public index cannot return owner chunks (SDT-JRV-002 done-when; R16, R25).

Canary notes carry a unique word each. Every one of them is owner-only by the rule (inbox, daily, people, unmarked,
marked something other than public, malformed front matter), some even claiming ``visibility: public``. None may come
back from a public search, and none of their words may sit anywhere in the public index file, its write-ahead log or
its shared-memory file, including after a public note is made private again or deleted. A positive control proves the
byte check sees text that *is* public.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.launcher import build_app
from app.memory.service import PUBLIC_INDEX, Memory
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier

from conftest import FakeEngine

CANARIES = {
    "00-inbox/canary-inbox.md": ("qzinboxcanary", "visibility: public\n"),
    "00-inbox/watched/some-video/canary-watch.md": ("qzwatchcanary", "visibility: public\n"),
    "daily/2026-01-01.md": ("qzdailycanary", "visibility: public\n"),
    "people/canary-person.md": ("qzpeoplecanary", "visibility: public\n"),
    "03-resources/canary-unmarked.md": ("qzunmarkedcanary", ""),
    "03-resources/canary-private.md": ("qzprivatecanary", "visibility: private\n"),
    "02-areas/canary-in-body.md": ("qzbodycanary", ""),
}


def plant(vault: Path) -> None:
    for rel, (word, extra) in CANARIES.items():
        p = vault / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        body = f"Secret {word} detail.\n" + ("visibility: public\n" if rel.endswith("in-body.md") else "")
        p.write_text(f"---\ntitle: Canary {word}\ntype: resource\ntags: [{word}]\n{extra}---\n# Canary\n\n{body}",
                     encoding="utf-8")
    broken = vault / "01-projects" / "canary-malformed.md"
    broken.write_text("---\nvisibility: public\ntitle: no closing fence\n\nSecret qzmalformedcanary detail.\n",
                      encoding="utf-8")


ALL_WORDS = [w for w, _ in CANARIES.values()] + ["qzmalformedcanary"]


def public_bytes(home: Path) -> bytes:
    out = b""
    for suffix in ("", "-wal", "-shm"):
        p = home / (PUBLIC_INDEX + suffix)
        if p.exists():
            out += p.read_bytes()
    return out


@pytest.fixture
def planted(settings, vault):
    plant(vault)
    m = Memory(settings)
    m.sync()
    yield m
    m.close()


def test_every_canary_is_found_by_the_owner(planted):
    for word in ALL_WORDS:
        assert planted.search(word, 5), word


def stem(word: str) -> bytes:
    """The word minus its last letter: matches the raw text and FTS5's porter-stemmed term ("...canary" -> "...canari")."""
    return word[:-1].encode()


@pytest.mark.parametrize("word", ALL_WORDS)
def test_no_canary_comes_back_from_a_public_search(planted, word):
    assert planted.public_view.search(word, 20) == []
    for hit in planted.public_view.search(f"Canary secret {word} detail", 20):
        assert hit.rel not in CANARIES and word not in (hit.text + hit.title).lower()


def test_no_canary_word_is_anywhere_in_the_public_file(planted, settings):
    data = public_bytes(settings.home).lower()
    assert b"lighthouse" in data and b"tomato" in data   # positive control: public text is visible to this check
    for word in ALL_WORDS:
        assert stem(word) not in data, word


def _flip(vault: Path, public: bool) -> Path:
    p = vault / "03-resources" / "flip.md"
    p.write_text("---\ntitle: Flip note\ntype: resource\ntags: [flip]\n" + ("visibility: public\n" if public else "")
                 + "---\n# Flip note\n\nThe qzflipcanary plan.\n", encoding="utf-8")
    return p


def test_a_note_made_private_again_leaves_no_trace_in_the_public_file(settings, vault):
    m = Memory(settings)
    _flip(vault, public=True)
    m.sync()
    assert m.public_view.search("qzflipcanary", 5)[0].rel == "03-resources/flip.md"
    assert stem("qzflipcanary") in public_bytes(settings.home)      # positive control
    _flip(vault, public=False)
    out = m.sync()
    assert out["made_private"] == 1 and m.public_view.search("qzflipcanary", 5) == []
    assert m.search("qzflipcanary", 5)[0].rel == "03-resources/flip.md"   # still the owner's
    assert stem("qzflipcanary") not in public_bytes(settings.home)
    m.close()


def test_a_deleted_public_note_leaves_no_trace_in_the_public_file(settings, vault):
    m = Memory(settings)
    p = _flip(vault, public=True)
    m.sync()
    assert stem("qzflipcanary") in public_bytes(settings.home)
    p.unlink()
    m.sync()
    assert stem("qzflipcanary") not in public_bytes(settings.home)
    m.close()


def test_the_visitor_object_holds_only_the_public_index(planted):
    view = planted.public_view
    held = [v for v in vars(view).values() if hasattr(v, "search")]
    assert held == [planted.public] and planted.owner not in vars(view).values()


# ---------------------------------------------------------------- over HTTP
@pytest.fixture
def app(settings, vault):
    plant(vault)
    engines = {n: FakeEngine(n) for n in (LOCAL, CLAUDE, AGY, CLOUD)}
    application = build_app(settings, tiers=lambda s, ledger: [Tier(n, e, lambda policy, n=n: n)
                                                               for n, e in engines.items()])
    yield application
    application.state.jarvis_memory.close()


def test_a_visitor_search_never_touches_the_owner_index(app):
    token = app.state.jarvis_owner_token

    def boom(*a, **k):
        raise AssertionError("the visitor path reached the owner index")

    app.state.jarvis_memory.owner.search = boom
    for client, headers, params in [
        (TestClient(app, client=("100.64.0.7", 5)), {"Authorization": f"Bearer {token}"}, {}),  # token, not loopback
        (TestClient(app, client=("127.0.0.1", 5)), {"Authorization": f"Bearer {token}"}, {"as_visitor": "true"}),
    ]:
        for word in ALL_WORDS:
            r = client.get("/v1/jarvis/memory/search", params={"q": word, **params}, headers=headers)
            assert r.status_code == 200 and r.json() == {"scope": "public", "query": word, "hits": []}
        r = client.get("/v1/jarvis/memory/search", params={"q": "sourdough hydration", **params}, headers=headers)
        assert r.json()["hits"][0]["path"] == "03-resources/sourdough.md"


def test_visitors_cannot_capture_sync_or_send_voice(app):
    token = app.state.jarvis_owner_token
    away = TestClient(app, client=("100.64.0.7", 5))
    h = {"Authorization": f"Bearer {token}"}
    assert away.post("/v1/jarvis/memory/capture", json={"text": "x"}, headers=h).status_code == 403
    assert away.post("/v1/jarvis/memory/sync", headers=h).status_code == 403
    assert away.post("/v1/jarvis/memory/voice", content=b"x", headers={**h, "content-type": "audio/wav"}).status_code == 403
    assert TestClient(app).post("/v1/jarvis/memory/capture", json={"text": "x"}).status_code == 401
    assert TestClient(app).get("/v1/jarvis/memory/search", params={"q": "x"}).status_code == 401
