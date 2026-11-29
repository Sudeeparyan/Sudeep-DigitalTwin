"""The vault on disk: SecondBrain parsing, the visibility rule, capture, and where a vault may live (SDT-JRV-002)."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.core.settings import REPO_ROOT
from app.memory import vault as vault_mod
from app.memory.notes import OWNER, PUBLIC, brain, read_note, visibility_of
from app.memory.vault import Vault, VaultError, check_location, slugify


def test_the_parser_is_the_vendored_secondbrain_engine():
    b = brain()
    assert b.__file__.replace("\\", "/").endswith("vendor/SecondBrain/scripts/brain.py")
    assert "00-inbox" in b.NOTE_DIRS and "README.md" in b.SKIP_NAMES


def test_a_note_reads_like_secondbrain_reads_it(vault):
    note = read_note(vault, vault / "01-projects" / "lighthouse-app.md")
    assert note.rel == "01-projects/lighthouse-app.md" and note.folder == "01-projects"
    assert note.title == "Lighthouse habit app" and note.type == "project"
    assert note.tags == ("mobile", "side-project") and note.links == ("learning", "react-three-fiber")
    assert note.created == "2026-09-02" and note.visibility == PUBLIC and len(note.digest) == 64
    assert not note.body.startswith("---")


@pytest.mark.parametrize("folder,meta,expected", [
    ("03-resources", {"visibility": "public"}, PUBLIC),
    ("03-resources", {"visibility": " Public "}, PUBLIC),
    ("03-resources", {}, OWNER),                              # not marked: owner-only
    ("03-resources", {"visibility": "private"}, OWNER),
    ("03-resources", {"visibility": ["public"]}, OWNER),      # a list is not the word "public"
    ("00-inbox", {"visibility": "public"}, OWNER),            # R16: inbox, daily and people never go public
    ("daily", {"visibility": "public"}, OWNER),
    ("people", {"visibility": "public"}, OWNER),
])
def test_visibility_rule(folder, meta, expected):
    assert visibility_of(folder, meta) == expected


def test_malformed_front_matter_is_owner_only(vault):
    p = vault / "03-resources" / "broken.md"
    p.write_text("---\nvisibility public\ntitle: [unclosed\n# no closing fence\nbody", encoding="utf-8")
    assert read_note(vault, p).visibility == OWNER


def test_only_notes_in_note_folders_are_listed(vault):
    (vault / "templates").mkdir()
    (vault / "templates" / "project.md").write_text("# template", encoding="utf-8")
    (vault / ".obsidian").mkdir()
    (vault / ".obsidian" / "x.md").write_text("# hidden", encoding="utf-8")
    (vault / "03-resources" / ".draft.md").write_text("# hidden draft", encoding="utf-8")
    (vault / "03-resources" / "notes.txt").write_text("not markdown", encoding="utf-8")
    rels = {p.relative_to(vault).as_posix() for p in Vault(vault).note_paths()}
    assert len(rels) == 34 and "README.md" not in rels
    assert not any(r.startswith(("templates/", ".obsidian/")) or "/." in r or r.endswith(".txt") for r in rels)


def test_capture_follows_the_secondbrain_capture_skill(vault):
    v = Vault(vault)
    now = datetime(2026, 11, 29, 9, 5, tzinfo=ZoneInfo("Europe/Dublin"))
    path = v.capture("Buy a second soil probe.\nThe herb box needs one.", tags=["garden"], source="jarvis-cli", now=now)
    assert path.relative_to(vault).as_posix() == "00-inbox/2026-11-29-0905-buy-a-second-soil-probe.md"
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\ntitle: Buy a second soil probe.\ntype: capture\nstatus: active\ntags: [garden]\n"
                           "created: 2026-11-29\nupdated: 2026-11-29\ncaptured_at: 2026-11-29T09:05:00+00:00\n"
                           "source: jarvis-cli\n---\n")
    assert "The herb box needs one." in text and "organize-inbox" in text
    note = read_note(vault, path)
    assert note.type == "capture" and note.visibility == OWNER and note.tags == ("garden",)
    # the same minute and title again: a new file, never an overwrite
    again = v.capture("Buy a second soil probe.", now=now)
    assert again.name == "2026-11-29-0905-buy-a-second-soil-probe-2.md"
    assert "The herb box needs one." in path.read_text(encoding="utf-8")
    assert not list((vault / "00-inbox").glob(".*.tmp"))


def test_capture_keeps_a_title_on_one_line_and_refuses_bad_tags(vault):
    v = Vault(vault)
    path = v.capture("body", title="line one\nline two: [x]")
    assert read_note(vault, path).title == "line one line two: [x"
    with pytest.raises(VaultError, match="tag"):
        v.capture("x", tags=["Bad Tag"])
    with pytest.raises(VaultError, match="nothing"):
        v.capture("   ")


def test_slugify():
    assert slugify("Idea: a VOICE journal!") == "idea-a-voice-journal"
    assert slugify("???") == "capture"
    assert len(slugify("word " * 40)) <= 48


def test_a_vault_inside_the_repo_must_be_git_ignored(tmp_path, monkeypatch):
    assert check_location(tmp_path) == tmp_path.resolve()                          # outside the repo: fine
    with pytest.raises(VaultError, match="git does not ignore"):
        check_location(REPO_ROOT / "services" / "jarvis-core" / "tests" / "fixtures" / "vault")
    assert check_location(REPO_ROOT / "private_vault" / "SecondBrain")             # the real, git-ignored vault
    monkeypatch.setattr(vault_mod.shutil, "which", lambda name: None)              # no git: cannot prove it, refuse
    with pytest.raises(VaultError):
        check_location(REPO_ROOT / "private_vault" / "SecondBrain")
