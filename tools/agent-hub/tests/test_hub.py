"""Tests for the Agent Hub audit and catalog (SDT-HUB-001). Fixtures are tiny temporary repos.

Run: uv run --no-project --with pyyaml==6.0.3 python -m unittest discover -s tools/agent-hub/tests
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hub  # noqa: E402

LICENCE = "MIT License\n\nCopyright (c) 2026 Example\n"
GOOD = "---\nname: {name}\ndescription: Does {name} well. Use when testing.\n---\n\n# {name}\n"


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.files: dict[str, str | bytes] = {
            "tools/agent-hub/packs.json": json.dumps({"packs": [
                {"prefix": ".agents/skills/up/", "id": "up", "origin": "upstream", "upstream": "ex/up", "commit": "abc1234",
                 "licence": "MIT", "licence_file": ".agents/skills/up/LICENSES/up.LICENSE"},
                {"prefix": ".agents/skills/own/", "id": "own", "origin": "sdt", "upstream": None, "commit": None, "licence": None},
            ]}),
            "tools/agent-hub/agents.json": json.dumps({"agents": [
                {"id": "bot", "robot": "Bot", "workforce": "builders", "role": "tests", "status": "active",
                 "skills": ["alpha"], "built_by": ["SDT-HUB-001"], "definition": None}]}),
            "TASKS.md": "| `SDT-HUB-001` |\n",
            ".agents/SKILL_ROUTER.md": "## Router: area -> skills\n\n| **OPS** (x) | `up/alpha/SKILL.md` | when |\n| | `own/beta/SKILL.md` | when |\n",
            ".agents/skills/up/LICENSES/up.LICENSE": LICENCE,
            ".agents/skills/up/alpha/SKILL.md": GOOD.format(name="alpha"),
            ".agents/skills/up/alpha/LICENSE": LICENCE,
            ".agents/skills/own/beta/SKILL.md": GOOD.format(name="beta"),
        }

    def tearDown(self):
        self.tmp.cleanup()

    def run_audit(self):
        for rel, content in self.files.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content if isinstance(content, bytes) else content.encode())
        return hub.analyse(self.root, sorted(self.files))

    def assert_error(self, fragment):
        errors, _, _ = self.run_audit()
        self.assertTrue(any(fragment in e for e in errors), f"expected {fragment!r} in {errors}")


class TestAudit(Fixture):
    def test_clean_fixture_passes(self):
        errors, skills, robots = self.run_audit()
        self.assertEqual(errors, [])
        self.assertEqual([s["name"] for s in skills], ["alpha", "beta"])
        self.assertEqual(skills[0]["areas"], ["OPS"])
        self.assertEqual(skills[0]["robots"], ["bot"])
        self.assertTrue(skills[0]["portable"])
        self.assertEqual(skills[1]["areas"], ["OPS"])

    def test_duplicate_yaml_key_is_unloadable(self):  # the real blender-director bug
        self.files[".agents/skills/own/beta/SKILL.md"] = "---\nname: beta\nmetadata:\n  role: a\n  role: b\ndescription: x\n---\n"
        self.assert_error("duplicate key 'role'")

    def test_unquoted_colon_is_unloadable(self):  # the real sdt-ship bug
        self.files[".agents/skills/own/beta/SKILL.md"] = "---\nname: beta\ndescription: Use when done: verify.\n---\n"
        self.assert_error("unloadable frontmatter")

    def test_missing_description(self):
        self.files[".agents/skills/own/beta/SKILL.md"] = "---\nname: beta\n---\n"
        self.assert_error("missing description")

    def test_duplicate_name(self):
        self.files[".agents/skills/own/beta/SKILL.md"] = GOOD.format(name="alpha")
        self.assert_error("duplicate skill name")

    def test_missing_licence_inside_skill_folder(self):
        del self.files[".agents/skills/up/alpha/LICENSE"]
        self.assert_error("without its LICENSE")

    def test_changed_licence(self):
        self.files[".agents/skills/up/alpha/LICENSE"] = "All rights reserved\n"
        self.assert_error("differs from the pack's")

    def test_crlf_licence_is_equal(self):
        self.files[".agents/skills/up/alpha/LICENSE"] = LICENCE.replace("\n", "\r\n").encode()
        errors, _, _ = self.run_audit()
        self.assertEqual(errors, [])

    def test_frontmatter_hooks(self):
        self.files[".agents/skills/own/beta/SKILL.md"] = "---\nname: beta\ndescription: x\nhooks:\n  Stop: []\n---\n"
        self.assert_error("declares hooks")

    def test_hook_folder_and_plugin_manifest(self):
        self.files[".agents/skills/own/beta/hooks/run.sh"] = "echo\n"
        self.files[".claude/plugin.json"] = "{}\n"
        errors, _, _ = self.run_audit()
        self.assertTrue(any("hook or plugin folder" in e for e in errors), errors)
        self.assertTrue(any("plugin manifest" in e for e in errors), errors)

    def test_hook_events_in_json_but_not_video_hook_data(self):
        self.files[".agents/skills/own/beta/hooks.json"] = json.dumps({"note": "21 video hook formulas", "rules": []})
        errors, _, _ = self.run_audit()
        self.assertEqual(errors, [])
        self.files[".agents/skills/own/beta/settings.json"] = '{"hooks": {"PreToolUse": []}}'
        self.assert_error("hook events")

    def test_binary_file(self):
        self.files[".agents/skills/own/beta/tool.bin"] = b"\x7fELF\0\0"
        self.assert_error("binary file")

    def test_media_must_match_its_name(self):  # docs/plans/16 §5
        self.files[".agents/skills/own/beta/look.png"] = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"
        self.files[".agents/skills/own/beta/beep.mp3"] = b"ID3\x04\0\0\0\0\0\0"
        errors, _, _ = self.run_audit()
        self.assertEqual(errors, [])
        self.files[".agents/skills/own/beta/fake.png"] = b"MZ\x90\0\x03\0"  # an executable named like a picture
        self.assert_error("fake.png: binary file")

    def test_router_to_missing_skill(self):
        self.files[".agents/SKILL_ROUTER.md"] += "| | `own/gamma/SKILL.md` | when |\n"
        self.assert_error("routes to a missing skill")

    def test_unknown_loadout_skill_and_task(self):
        data = json.loads(self.files["tools/agent-hub/agents.json"])
        data["agents"][0]["skills"].append("nope")
        data["agents"][0]["built_by"] = ["SDT-XYZ-999"]
        self.files["tools/agent-hub/agents.json"] = json.dumps(data)
        errors, _, _ = self.run_audit()
        self.assertTrue(any("unknown skill 'nope'" in e for e in errors), errors)
        self.assertTrue(any("unknown task SDT-XYZ-999" in e for e in errors), errors)

    def test_no_provenance(self):
        self.files[".agents/skills/stray/s/SKILL.md"] = GOOD.format(name="stray")
        self.assert_error("no provenance entry")

    def test_flags_portability_scripts_internal(self):
        self.files[".agents/skills/own/beta/SKILL.md"] = (
            "---\nname: beta\ndescription: x\nmetadata:\n  internal: true\n---\nSee ../shared.md\n")
        self.files[".agents/skills/own/beta/helper.py"] = "print()\n"
        self.files[".agents/skills/own/beta/references/setup.md"] = "run `npm install -g thing`\n"
        errors, skills, _ = self.run_audit()
        self.assertEqual(errors, [])
        beta = next(s for s in skills if s["name"] == "beta")
        self.assertEqual((beta["internal"], beta["portable"], beta["scripts"], beta["flags"]),
                         (True, False, 1, ["global-install-text"]))


class TestCatalog(Fixture):
    def test_outputs_are_deterministic_and_escape_tables(self):
        self.files[".agents/skills/own/beta/SKILL.md"] = "---\nname: beta\ndescription: a | b <tag>. Second.\n---\n"
        errors, skills, robots = self.run_audit()
        first, second = hub.outputs(skills, robots), hub.outputs(skills, robots)
        self.assertEqual(first, second)
        md = first[hub.MARKDOWN]
        self.assertIn("a \\| b &lt;tag>.", md)
        self.assertNotIn("Second.", md)


class TestUntracked(Fixture):
    def test_untracked_skill_files_are_reported(self):
        self.run_audit()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", ".agents/skills/own/beta/SKILL.md"], cwd=self.root, check=True)
        new = hub.untracked_skill_files(self.root)
        self.assertIn(".agents/skills/up/alpha/SKILL.md", new)
        self.assertNotIn(".agents/skills/own/beta/SKILL.md", new)


class TestPublicText(Fixture):
    def test_vault_folder_names_are_reworded_for_the_public_catalog(self):
        self.files[".agents/skills/own/beta/SKILL.md"] = "---\nname: beta\ndescription: Writes into `00-inbox/`. Reads 00-inbox/ too.\n---\n"
        errors, skills, _ = self.run_audit()
        self.assertEqual(errors, [])
        beta = next(s for s in skills if s["name"] == "beta")
        self.assertEqual(beta["description"], "Writes into the inbox. Reads the inbox too.")


class TestCliParsing(unittest.TestCase):
    SAMPLE = ("\x1b[36m◇\x1b[0m  Found \x1b[32m2\x1b[0m skills\n│\n│  Available Skills\n│\n│    alpha\n│\n"
              "│      Description line that must not count.\n│\n│    beta-two\n│\n│      Other.\n")

    def test_parses_names_and_count(self):
        count, names = hub.parse_cli_list(self.SAMPLE)
        self.assertEqual((count, names), (2, ["alpha", "beta-two"]))


class TestRealRepo(unittest.TestCase):
    """The real stored skills pass, and the committed catalog matches the contract and the files."""

    def test_repo_audit_is_clean(self):
        errors, skills, robots = hub.analyse(hub.ROOT)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(skills), 93)
        self.assertEqual(len(robots), 13)
        self.assertEqual(sorted(s["name"] for s in skills if s["internal"]),
                         ["brag-slim", "find-skills", "repo-radar", "sdt-qa", "sdt-review", "sdt-security-audit", "sdt-ship",
                          "watch"])


if __name__ == "__main__":
    unittest.main()
