"""The 30-question recall eval (SDT-JRV-002 done-when: >= 90%).

The questions in ``fixtures/recall_eval.json`` were written by a separate agent that read the fictional fixture vault
but never saw the search code; 23 of the 30 deliberately use other words than the note. A question counts as recalled
when its note is among the top 5 results, the notes an answer is given. The first run, before any tuning, scored
28/30 (93%) with keyword search only; this test guards that floor.
"""
from __future__ import annotations

import json

import pytest

from app.memory.service import Memory

from conftest import FIXTURES

EVAL = json.loads((FIXTURES / "recall_eval.json").read_text(encoding="utf-8"))
FLOOR = 0.90


def test_the_eval_is_what_it_claims():
    qs = EVAL["questions"]
    assert EVAL["schema"] == "sdt.recall-eval/1" and len(qs) == 30
    assert [q["id"] for q in qs] == [f"q{i:02d}" for i in range(1, 31)]
    for q in qs:
        note = (FIXTURES / "vault" / q["expect"]).read_text(encoding="utf-8").lower()
        assert all(s.lower() in note for s in q["answer_contains"]), q["id"]


@pytest.fixture(scope="module")
def ranked(tmp_path_factory):
    import shutil

    from app.core.settings import Settings

    root = tmp_path_factory.mktemp("recall")
    shutil.copytree(FIXTURES / "vault", root / "vault")
    s = Settings(home=root / "home", vault=root / "vault", embed_model="", memory_sync_s=0)
    s.ensure_home()
    m = Memory(s)
    m.sync()
    out = {}
    for q in EVAL["questions"]:
        hits = [h.rel for h in m.search(q["question"], 5)]
        out[q["id"]] = hits.index(q["expect"]) + 1 if q["expect"] in hits else 0
    m.close()
    return out


def test_recall_at_5_meets_the_floor(ranked):
    recalled = sum(1 for r in ranked.values() if r)
    missed = sorted(q for q, r in ranked.items() if not r)
    assert recalled / len(ranked) >= FLOOR, f"recall@5 {recalled}/{len(ranked)}; missed {missed}"


def test_most_answers_are_the_first_hit(ranked):
    assert sum(1 for r in ranked.values() if r == 1) >= 24  # first run: 25/30 at rank 1
