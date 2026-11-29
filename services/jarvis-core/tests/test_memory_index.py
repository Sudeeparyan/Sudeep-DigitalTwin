"""Indexing and search: sync, changes, removal, graph links, and the vector half when an embedder answers."""
from __future__ import annotations

import numpy as np
import pytest

from app.memory.index import query_terms
from app.memory.service import Memory


@pytest.fixture
def memory(settings):
    m = Memory(settings)
    m.sync()
    yield m
    m.close()


def rels(hits):
    return [h.rel for h in hits]


def test_first_sync_indexes_every_note_and_the_public_ones_twice(settings):
    m = Memory(settings)
    first = m.sync()
    assert first["indexed"] == 34 and first["public"] == 22 and first["errors"] == []
    again = m.sync()
    assert again["indexed"] == 0 and again["unchanged"] == 34
    st = m.status()
    assert st["owner"]["notes"] == 34 and st["public"]["notes"] == 22
    assert st["owner"]["search"] == "keyword (BM25)"
    assert st["public"]["by_folder"].keys() <= {"01-projects", "02-areas", "03-resources", "04-archive", "maps"}
    m.close()


def test_search_finds_the_note_and_cites_its_path(memory):
    hits = memory.search("tomato bed moisture probe", 5)
    assert hits[0].rel == "01-projects/garden-sensor.md" and hits[0].title == "Garden soil sensor"
    assert "moisture" in hits[0].text.lower() and hits[0].score > 0
    d = hits[0].to_dict()
    assert d["path"] == "01-projects/garden-sensor.md" and "text" not in d


def test_a_question_with_no_matching_words_returns_nothing_not_the_newest_notes(memory):
    assert memory.search("zzqv xxyq", 5) == []          # HybridSearch's recency fallback is dropped
    assert memory.search("what is the", 5) == []       # only stopwords


def test_query_terms_drop_question_words_but_keep_numbers():
    assert query_terms("What did I decide about the 10 km goal?") == ["decide", "10", "km", "goal"]


def test_an_edited_note_is_reindexed_and_old_words_stop_matching(memory, vault):
    p = vault / "03-resources" / "espresso.md"
    p.write_text(p.read_text(encoding="utf-8").replace("setting 12", "setting 9 for the zanzibar roast"),
                 encoding="utf-8")
    assert memory.sync()["indexed"] == 1
    assert rels(memory.search("zanzibar roast", 3))[0] == "03-resources/espresso.md"


def test_a_deleted_note_leaves_both_indexes(memory, vault):
    (vault / "03-resources" / "sourdough.md").unlink()
    out = memory.sync()
    assert out["removed"] == 1
    assert "03-resources/sourdough.md" not in rels(memory.search("sourdough hydration dutch oven", 5))
    assert "03-resources/sourdough.md" not in rels(memory.public_view.search("sourdough hydration dutch oven", 5))


def test_graph_links_backlinks_and_shared_tags(memory):
    hit = memory.search("ESP32 tomato bed", 1)[0]
    assert hit.rel == "01-projects/garden-sensor.md"
    assert {"path": "01-projects/home-lab.md", "title": "Home lab server"} in hit.related["links"]
    assert {"path": "01-projects/home-lab.md", "title": "Home lab server"} in hit.related["backlinks"]
    career = memory.search("forward-deployed engineer target role", 1)[0]
    assert career.rel == "02-areas/career.md"
    assert {"path": "maps/career-moc.md", "title": "Career map"} in career.related["same_tags"]
    assert any(r["path"] == "maps/career-moc.md" for r in career.related["backlinks"])


def test_public_graph_never_points_at_owner_notes(memory):
    hit = memory.public_view.search("lighthouse habit tracker streaks", 1)[0]
    assert hit.rel == "01-projects/lighthouse-app.md"
    linked = {r["path"] for group in hit.related.values() for r in group}
    assert linked and all(not p.startswith(("daily/", "people/", "00-inbox/")) for p in linked)
    assert "03-resources/japanese-study.md" not in linked  # owner-only resource, even though learning links to it


class FakeEmbedder:
    """Bag-of-letters vectors: meaningless but deterministic, enough to prove the vector half runs."""

    model_version = "fake:letters"

    def __init__(self):
        self.calls = 0

    def embed(self, text):
        self.calls += 1
        v = np.zeros(26, dtype=np.float32)
        for ch in text.lower():
            if "a" <= ch <= "z":
                v[ord(ch) - 97] += 1
        return v.tobytes()


def test_with_an_embedder_chunks_carry_vectors_and_search_is_hybrid(settings):
    emb = FakeEmbedder()
    m = Memory(settings, embedder=emb)
    m.sync()
    st = m.status()["owner"]
    assert st["search"] == "hybrid (BM25 + vectors)" and st["embedded_chunks"] == st["chunks"] > 0
    before = emb.calls
    hits = m.search("garden sensor battery", 3)
    assert emb.calls == before + 1 and "01-projects/garden-sensor.md" in rels(hits)
    assert any(h.score > 0 for h in hits)
    m.close()


def test_when_an_embedder_appears_later_every_note_is_re_embedded(settings):
    clock = [0.0]
    found = [None]
    m = Memory(settings, probe=lambda s: found[0], clock=lambda: clock[0])
    assert m.sync()["indexed"] == 34 and m.status()["owner"]["embedded_chunks"] == 0
    found[0] = FakeEmbedder()
    clock[0] = 60.0
    assert m.sync()["indexed"] == 0          # not re-probed yet: a closed port is slow on Windows
    clock[0] = 700.0
    assert m.sync()["indexed"] == 34          # re-probed, found, everything re-embedded
    st = m.status()
    assert st["owner"]["embedded_chunks"] == st["owner"]["chunks"]
    assert st["public"]["embedded_chunks"] == st["public"]["chunks"]
    m.close()
