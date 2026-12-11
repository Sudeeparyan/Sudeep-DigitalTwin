"""Tests for Repo Radar (SDT-HUB-005). Offline: GitHub answers are fixtures.

Run: uv run --no-project --with pyyaml==6.0.3 python -m unittest discover -s tools/agent-hub/tests
"""
from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import radar  # noqa: E402

MIT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n"
AGPL = "GNU AFFERO GENERAL PUBLIC LICENSE\nVersion 3\n"
NEEDS = {"needs": [
    {"id": "video", "label": "Video", "weight": 3, "keywords": ["video", "caption", "render"]},
    {"id": "harness", "label": "Harness", "weight": 3, "keywords": ["review", "eval"]},
]}
AS_OF = dt.date(2026, 12, 11)


def node(name, private=False, parent=None, oid="a" * 40, stars=10):
    n = {"nameWithOwner": name, "isPrivate": private, "stargazerCount": stars, "pushedAt": "2026-12-01T00:00:00Z",
         "description": f"{name} things", "licenseInfo": {"spdxId": "MIT"}, "primaryLanguage": None,
         "repositoryTopics": {"nodes": []}, "defaultBranchRef": {"name": "main", "target": {"oid": oid}}}
    if parent is not None:
        n["parent"] = parent
    return n


class TestSources(unittest.TestCase):
    def test_private_repos_never_leave_the_fetch(self):
        pages = {
            "stars": {"user": {"starredRepositories": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "edges": [
                {"starredAt": "2026-12-06T10:00:00Z", "node": node("ex/public")},
                {"starredAt": "2026-12-05T10:00:00Z", "node": node("ex/secret", private=True)}]}}},
            "own": {"user": {"repositories": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": [
                node("me/app"), node("me/hidden", private=True),
                node("me/fork", parent=node("up/lib")), node("me/fork2", parent=node("up/closed", private=True))]}}},
        }
        with mock.patch.object(radar, "graphql", side_effect=lambda q, **kw: pages["stars" if "starred" in q else "own"]):
            src = radar.fetch_sources("me")
        everything = repr(src)
        self.assertNotIn("secret", everything)
        self.assertNotIn("hidden", everything)
        self.assertNotIn("up/closed", everything)
        self.assertEqual([s["repo"] for s in src["stars"]], ["ex/public"])
        self.assertEqual(src["stars"][0]["starred_at"], "2026-12-06")
        self.assertEqual({o["repo"]: o["fork_of"] for o in src["own"]}, {"me/app": None, "me/fork": "up/lib", "me/fork2": None})

    def test_targets_read_upstreams_and_skip_the_hub_itself(self):
        src = {"login": "me", "hub_repo": "me/hub",
               "stars": [{"repo": "ex/a", "starred_at": "2026-12-01"}, {"repo": "me/starred-own", "starred_at": "2026-12-01"}],
               "own": [{"repo": "me/app"}, {"repo": "me/hub"}, {"repo": "me/fork", "parent": {"repo": "ex/a"}}]}
        rows = {t["repo"]: t["why"] for t in radar.scan_targets(src)}
        self.assertEqual(rows, {"ex/a": ["fork", "star"], "me/app": ["own"]})
        self.assertEqual([t["repo"] for t in radar.scan_targets(src, "stars")], ["ex/a"])


class TestTree(unittest.TestCase):
    def test_classify(self):
        found = radar.classify_tree([
            "skills/cut/SKILL.md", "node_modules/x/SKILL.md", "tests/fixtures/y/SKILL.md",
            ".claude/agents/critic.md", ".claude/commands/ship.md", "hooks/hooks.json",
            ".claude-plugin/plugin.json", ".mcp.json", "AGENTS.md", "README.md"])
        self.assertEqual(found["skills"], ["skills/cut/SKILL.md"])
        self.assertEqual(found["agents"], [".claude/agents/critic.md"])
        self.assertEqual(found["commands"], [".claude/commands/ship.md"])
        self.assertEqual(found["hooks"], ["hooks/hooks.json"])
        self.assertEqual(found["plugins"], [".claude-plugin/plugin.json"])
        self.assertEqual(found["mcp"], [".mcp.json"])
        self.assertEqual(found["instructions"], ["AGENTS.md"])

    def test_agent_library_candidates(self):
        library = [f"engineering/agent-{i}.md" for i in range(12)] + ["docs/guide.md", "README.md", "design/README.md"]
        self.assertEqual(len(radar.agent_collection_candidates(library, has_skills=False)), 12)
        self.assertEqual(radar.agent_collection_candidates(library, has_skills=True), [])
        self.assertEqual(radar.agent_collection_candidates(library[:5], has_skills=False), [])  # too few to be a library
        self.assertEqual(radar.agent_collection_candidates(["agents/critic.md", "agents/README.md"], True), ["agents/critic.md"])

    def test_parse_meta_is_lenient(self):
        self.assertEqual(radar.parse_meta("---\nname: cut\ndescription: Cuts video. Use when: editing.\n---\n"),
                         {"name": "cut", "description": "Cuts video. Use when: editing."})
        self.assertEqual(radar.parse_meta("# Title only\n")["description"], "Title only")

    def test_readme_digest_skips_badges_and_headings(self):
        text = "# Tool\n\n[![ci](x)](y)\n<p align=center>logo</p>\n\nMakes videos from HTML.\nFast.\n\n## Install\n"
        self.assertEqual(radar.readme_digest(text), "Makes videos from HTML. Fast.")


class TestLicence(unittest.TestCase):
    def test_routes_follow_the_intake_gate(self):
        self.assertEqual(radar.licence_verdict("MIT", MIT)["route"], "adopt")
        self.assertEqual(radar.licence_verdict("AGPL-3.0", AGPL)["route"], "pattern")
        self.assertEqual(radar.licence_verdict("NOASSERTION", AGPL)["route"], "pattern")
        self.assertEqual(radar.licence_verdict("MIT", "")["route"], "unknown")  # no text the gate could check
        self.assertEqual(radar.licence_verdict(None, "Some custom licence")["route"], "unknown")


class TestGapAndScore(unittest.TestCase):
    ours = [{"name": "watch", "text": "watch Watch a video like an editor and remember it", "upstream": "ex/watch",
             "path": ".claude/skills/watch/SKILL.md"},
            {"name": "code-review", "text": "code-review Review a diff for bugs", "upstream": None,
             "path": ".agents/skills/x/code-review/SKILL.md"}]

    def test_same_skill_same_upstream_is_have(self):
        self.assertEqual(radar.gap({"name": "watch", "description": "x"}, "ex/watch", self.ours)["status"], "have")

    def test_same_name_elsewhere_is_overlap(self):
        self.assertEqual(radar.gap({"name": "watch", "description": "x"}, "other/repo", self.ours)["status"], "overlap")

    def test_similar_text_is_overlap_and_unrelated_is_new(self):
        g = radar.gap({"name": "diff-review", "description": "Review a diff for bugs"}, "o/r", self.ours)
        self.assertEqual((g["status"], g["nearest"]), ("overlap", ".agents/skills/x/code-review/SKILL.md"))
        self.assertEqual(radar.gap({"name": "papercraft", "description": "Pop-up paper scenes"}, "o/r", self.ours)["status"], "new")

    def test_scores(self):
        cap = {"name": "captions", "description": "Burn captions into a video and render it", "status": "new", "route": "adopt"}
        s, needs = radar.score(cap, {"stars": 99, "starred_at": "2026-12-01"}, NEEDS["needs"], AS_OF)
        self.assertEqual(needs, {"video": 9})
        self.assertGreater(s, 9)  # quality and freshness lift it
        self.assertEqual(radar.score({**cap, "status": "have"}, {}, NEEDS["needs"], AS_OF)[0], 0)
        pattern = radar.score({**cap, "route": "pattern"}, {"stars": 99}, NEEDS["needs"], AS_OF)[0]
        self.assertLess(pattern, radar.score(cap, {"stars": 99}, NEEDS["needs"], AS_OF)[0])
        self.assertEqual(radar.score({**cap, "name": "x", "description": "nothing relevant"}, {}, NEEDS["needs"], AS_OF), (0.0, {}))

    def test_keywords_match_at_word_start_only(self):
        self.assertEqual(radar.need_scores("prereview of evaluation", NEEDS["needs"]), {"harness": 3})


class TestHarvest(unittest.TestCase):
    def test_harvest_dedupes_mirrors_ranks_and_reports(self):
        src = {"login": "me", "hub_repo": "me/hub",
               "stars": [{"repo": "ex/vid", "starred_at": "2026-12-10", "stars": 500, "description": "video tool",
                          "licence": "MIT", "topics": []}],
               "own": [{"repo": "me/app", "description": "", "topics": []}]}
        item = {"kind": "skill", "name": "cut", "description": "Cut a video and render captions"}
        scans = [
            {"repo": "ex/vid", "oid": "b" * 40, "counts": {"skills": 2, "agents": 0, "commands": 0, "hooks": 0, "mcp": 0},
             "items": [{**item, "path": "skills/cut/SKILL.md"}, {**item, "path": ".claude/skills/cut/SKILL.md"}],
             "readme": "Makes video.", "licence": {"spdx": "MIT", "route": "adopt"}},
            {"repo": "me/app", "oid": "c" * 40, "counts": {"skills": 1, "agents": 0, "commands": 0, "hooks": 0, "mcp": 0},
             "items": [{"kind": "skill", "name": "eval-it", "description": "Eval and review", "path": "SKILL.md"}],
             "readme": "", "licence": {"spdx": "none", "route": "unknown"}},
        ]
        h = radar.harvest(src, scans, {"skills": []}, [], NEEDS, AS_OF)
        self.assertEqual([(c["name"], c["path"]) for c in h["capabilities"]],
                         [("cut", "skills/cut/SKILL.md"), ("eval-it", "SKILL.md")])
        self.assertEqual(h["capabilities"][1]["route"], "own")  # the owner's own unlicensed repo is theirs to reuse
        new = radar.new_stars(src, {"stars": []})
        md = radar.render(h, {"needs": NEEDS["needs"]},
                          {"picks": [{"repo": "ex/vid", "need": "video", "route": "adopt",
                                      "skills": [{"name": "cut", "rename": "cut-video"}], "why": "a|b"}]},
                          new, [{"upstream": "ex/vid"}])
        self.assertIn("## New stars since the last harvest", md)
        self.assertIn("`cut-video` (was `cut`)", md)
        self.assertIn("a\\|b", md)  # table cells are escaped
        self.assertIn("| adopted |", md)
        self.assertEqual(radar.new_stars(src, {"stars": ["ex/vid"]}), [])


class TestWithheld(unittest.TestCase):
    """Q13 / R16: peer projects marked anonymous are read for the counts but never named anywhere."""

    def test_peer_projects_and_their_upstreams_are_never_named(self):
        src = {"login": "me", "hub_repo": "me/hub",
               "stars": [{"repo": "friend/joint-thesis", "starred_at": "2026-12-10", "description": "", "licence": None}],
               "own": [{"repo": "me/Friend-Name-Project", "description": "x", "topics": []},
                       {"repo": "me/joint-fork", "fork_of": "friend/joint-thesis", "parent": {"repo": "friend/joint-thesis"}}]}
        curation = {"entries": [{"name": "Friend-Name-Project", "anonymous": True, "kind": "original"},
                                {"name": "joint-fork", "anonymous": True, "kind": "fork"}]}
        src["withheld"] = sorted(radar.withheld_repos(src, curation))
        self.assertEqual(src["withheld"], ["friend/joint-thesis", "me/Friend-Name-Project", "me/joint-fork"])
        scans = [{"repo": r, "oid": "d" * 40, "counts": {"skills": 1, "agents": 0, "commands": 0, "hooks": 0, "mcp": 0},
                  "items": [{"kind": "skill", "name": "x", "description": "video render", "path": "SKILL.md"}],
                  "readme": "", "licence": {"spdx": "MIT", "route": "adopt"}}
                 for r in ("friend/joint-thesis", "me/Friend-Name-Project")]
        h = radar.harvest(src, scans, {"skills": []}, [], NEEDS, AS_OF)
        md = radar.render(h, NEEDS, None, radar.new_stars(src, {}), [])
        for name in ("joint-thesis", "Friend-Name-Project", "friend/"):
            self.assertNotIn(name, md)
            self.assertNotIn(name, repr(h))
        self.assertIn("2 peer project(s) read but not named (Q13)", md)
        self.assertEqual(radar.new_stars(src, {}), [])


if __name__ == "__main__":
    unittest.main()
