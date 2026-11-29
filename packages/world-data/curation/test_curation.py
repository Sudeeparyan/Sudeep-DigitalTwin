"""Repo curation check (SDT-DATA-003).

repos.curation.yaml must validate against the generated Pydantic model RepoCuration (from
schema/repo-curation.schema.json) and must match the repo tables of doc 11 exactly: one entry per
repo name in sections 3-4, no duplicates, flagships = the 12 labs in section 6, and peer projects
(section 5 H6) carry no personal names in their captions.

Run: uv run --no-project --with pyyaml==6.0.3 --with pydantic==2.14.4 python -m unittest discover -s packages/world-data/curation
"""
from __future__ import annotations

import copy
import importlib.util
import re
import sys
import unittest
from pathlib import Path

import yaml
from pydantic import ValidationError

CURATION = Path(__file__).resolve().parent
PKG = CURATION.parent
REPO = PKG.parents[1]
DOC = REPO / "docs" / "plans" / "11-GITHUB-REPO-INVENTORY.md"
YAML_FILE = CURATION / "repos.curation.yaml"
GEN_PY = PKG / "generated" / "py"

# Personal first names that occur in peer-project repo names (doc 11 section 5 H6).
PERSON_NAME_TOKENS = {"vinay", "diwaker", "masthan", "mukesh", "prabha", "pradeep", "sudeep"}


def _load_generated():
    spec = importlib.util.spec_from_file_location(
        "sdt_world_data", GEN_PY / "__init__.py", submodule_search_locations=[str(GEN_PY)]
    )
    pkg = importlib.util.module_from_spec(spec)
    sys.modules["sdt_world_data"] = pkg
    spec.loader.exec_module(pkg)
    return pkg


_load_generated()
from sdt_world_data.repo_curation import RepoCuration  # noqa: E402

LINK = re.compile(r"\[`([^`]+)`\]\(https://github\.com/")


def doc_sections():
    """Return (original names, fork names, flagship names) parsed from doc 11."""
    originals, forks, flagships = [], [], []
    section = None
    in_flagship_table = False
    for line in DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith("## 3."):
            section = "orig"
        elif line.startswith("## 4."):
            section = "fork"
        elif line.startswith("## 5."):
            section = None
        elif line.startswith("## 6."):
            section = None
            in_flagship_table = True
        elif line.startswith("## 7."):
            in_flagship_table = False
        if section and line.startswith("|"):
            m = LINK.search(line)
            if m:
                (originals if section == "orig" else forks).append(m.group(1))
        if in_flagship_table and line.startswith("|"):
            m = re.search(r"\| `([^`]+)` \|", line)
            if m:
                flagships.append(m.group(1))
    return originals, forks, flagships


def load_yaml():
    return yaml.safe_load(YAML_FILE.read_text(encoding="utf-8"))


class TestRepoCuration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.data = load_yaml()
        cls.doc_originals, cls.doc_forks, cls.doc_flagships = doc_sections()

    def test_schema_valid(self):
        model = RepoCuration.model_validate(self.data)
        self.assertEqual(len(model.entries), len(self.data["entries"]))

    def test_one_entry_per_doc_repo(self):
        yaml_names = [e["name"] for e in self.data["entries"]]
        doc_names = self.doc_originals + self.doc_forks
        self.assertEqual(len(doc_names), len(set(doc_names)), "doc 11 itself lists a repo twice")
        self.assertEqual(sorted(yaml_names), sorted(doc_names))
        self.assertEqual(len(yaml_names), len(doc_names))

    def test_no_duplicate_names(self):
        names = [e["name"] for e in self.data["entries"]]
        self.assertEqual(len(names), len(set(names)))

    def test_kinds_match_doc_sections(self):
        by_kind = {"original": set(), "fork": set()}
        for e in self.data["entries"]:
            by_kind[e["kind"]].add(e["name"])
        self.assertEqual(by_kind["original"], set(self.doc_originals))
        self.assertEqual(by_kind["fork"], set(self.doc_forks))

    def test_flagships_are_the_twelve_labs(self):
        self.assertEqual(len(self.doc_flagships), 12)
        flagged = {e["name"] for e in self.data["entries"] if e["flagship"]}
        self.assertEqual(flagged, set(self.doc_flagships))

    def test_unknown_verdict_fails(self):
        fork = next(e for e in self.data["entries"] if e["kind"] == "fork")
        bad = copy.deepcopy(self.data)
        bad["entries"] = [dict(fork, verdict="maybe")]
        with self.assertRaises(ValidationError):
            RepoCuration.model_validate(bad)

    def test_original_with_verdict_fails(self):
        original = next(e for e in self.data["entries"] if e["kind"] == "original")
        bad = copy.deepcopy(self.data)
        bad["entries"] = [dict(original, verdict="vendor")]
        with self.assertRaises(ValidationError):
            RepoCuration.model_validate(bad)

    def test_anonymous_entries_have_no_personal_names_in_captions(self):
        anonymous = [e for e in self.data["entries"] if e["anonymous"]]
        self.assertGreaterEqual(len(anonymous), 10)
        checked = set()
        for e in anonymous:
            name_tokens = {t.lower() for t in re.split(r"[-_.]", e["name"])} & PERSON_NAME_TOKENS
            checked |= name_tokens
            caption_tokens = set(re.findall(r"[a-z]+", (e["top_feature"] + " " + e["place"]).lower()))
            with self.subTest(repo=e["name"]):
                self.assertFalse(caption_tokens & name_tokens, f"name in caption of {e['name']}")
        # the check must not be vacuous: the peer repos really carry names in their repo names
        self.assertTrue({"vinay", "masthan", "pradeep", "sudeep"} <= checked)

    def test_counts_are_reported(self):
        originals = [e for e in self.data["entries"] if e["kind"] == "original"]
        forks = [e for e in self.data["entries"] if e["kind"] == "fork"]
        print(f"\noriginals={len(originals)} forks={len(forks)} total={len(self.data['entries'])}")
        self.assertEqual(len(originals), 97)


if __name__ == "__main__":
    unittest.main()
