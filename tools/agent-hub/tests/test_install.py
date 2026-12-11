"""Tests for `hub.py install` (SDT-HUB-006): hub skills into another project, project scope, with a lock file.

Run: uv run --no-project --with pyyaml==6.0.3 python -m unittest discover -s tools/agent-hub/tests
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hub  # noqa: E402
import install  # noqa: E402

LICENCE = "MIT License\n\nCopyright (c) 2026 Example\n"
GOOD = "---\nname: {name}\ndescription: Does {name} well. Use when testing.\n---\n\n# {name}\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="hub-install-"))
        self.hub = self.tmp / "hub"
        self.files = {
            "tools/agent-hub/packs.json": json.dumps({"packs": [
                {"prefix": ".agents/skills/video/", "id": "video", "origin": "sdt", "upstream": None, "commit": None, "licence": None},
                {"prefix": ".agents/skills/video/cut/", "id": "video", "origin": "upstream", "upstream": "ex/cut",
                 "commit": "abc123abc123", "licence": "MIT", "licence_file": ".agents/skills/video/LICENSES/cut.LICENSE"},
            ]}),
            "tools/agent-hub/agents.json": json.dumps({"agents": []}),
            ".agents/skills/video/LICENSES/cut.LICENSE": LICENCE,
            ".agents/skills/video/cut/SKILL.md": GOOD.format(name="cut"),
            ".agents/skills/video/cut/LICENSE": LICENCE,
            ".agents/skills/video/cut/scripts/cut.py": "print('cut')\n",
            ".agents/skills/video/cut/inner/SKILL.md": GOOD.format(name="inner"),  # nested: its own skill
            ".agents/skills/video/cut/inner/LICENSE": LICENCE,
            ".agents/skills/video/router/SKILL.md": GOOD.format(name="router"),
            ".agents/skills/video/local/SKILL.md": "---\nname: local\ndescription: Needs ../x. Use when testing.\n"
                                                    "---\nRead ../../shared.md\n",
            ".agents/skills/video/repo-only/SKILL.md": "---\nname: repo-only\ndescription: Hub only. Use when testing.\n"
                                                        "metadata:\n  internal: true\n---\n",
        }
        self.write_hub()
        self.project = self.tmp / "project"
        (self.project / ".git").mkdir(parents=True)
        (self.project / install.INPUTS).write_text(json.dumps(
            {"schema": "sdt.hub-inputs/1", "project": "Studio", "packs": ["video"],
             "dest": [".claude/skills", ".agents/skills"]}), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_hub(self):
        for rel, content in self.files.items():
            p = self.hub / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")

    def run_install(self, packs=(), names=(), check=False, update=False, dests=None):
        errors, skills, _ = hub.analyse(self.hub, sorted(self.files))
        self.assertEqual(errors, [])
        with mock.patch.object(install, "hub_commit", return_value="feedc0ffee12"):
            return install.run(self.hub, skills, sorted(self.files), self.project, list(packs), list(names),
                               dests, check, update)


class TestInstall(Base):
    def test_installs_the_inputs_with_lock_and_report(self):
        code, text = self.run_install()
        self.assertEqual(code, 0, text)
        for dest in (".claude/skills", ".agents/skills"):
            root = self.project / dest
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["cut", "hub-lock.json", "inner", "router"])
            self.assertTrue((root / "cut/LICENSE").is_file())
            self.assertTrue((root / "cut/scripts/cut.py").is_file())
            self.assertFalse((root / "cut/inner").exists())  # nested skill installed on its own, not inside cut
            lock = json.loads((root / install.LOCK).read_text(encoding="utf-8"))
            self.assertEqual(lock["hub_commit"], "feedc0ffee12")
            self.assertEqual((lock["skills"]["cut"]["upstream"], lock["skills"]["cut"]["commit"]), ("ex/cut", "abc123abc123"))
            self.assertEqual(lock["skills"]["cut"]["hash"], install.files_hash(install.installed_entries(root / "cut")))
        self.assertNotIn("local", text)
        report = (self.project / install.REPORT).read_text(encoding="utf-8")
        self.assertIn("[ex/cut](https://github.com/ex/cut) | `abc123abc123` | MIT | `cut`, `inner` |", report)
        self.assertIn("## How to develop with these inputs", report)

    def test_second_run_changes_nothing_and_check_is_green(self):
        self.run_install()
        code, text = self.run_install()
        self.assertIn("installed 0, updated 0, unchanged 6", text)
        self.assertEqual(self.run_install(check=True)[0], 0)

    def test_hub_change_needs_update(self):
        self.run_install()
        self.files[".agents/skills/video/router/SKILL.md"] = GOOD.format(name="router") + "\nBetter.\n"
        self.write_hub()
        code, text = self.run_install(check=True)
        self.assertEqual(code, 1)
        self.assertIn("update    .claude/skills/router", text)
        with self.assertRaisesRegex(SystemExit, "newer version"):
            self.run_install()
        self.run_install(update=True)
        self.assertIn("Better.", (self.project / ".claude/skills/router/SKILL.md").read_text(encoding="utf-8"))

    def test_local_edit_is_never_overwritten(self):
        self.run_install()
        edited = self.project / ".claude/skills/cut/SKILL.md"
        edited.write_text(edited.read_text(encoding="utf-8") + "\nMy tweak.\n", encoding="utf-8")
        self.assertIn("edited", self.run_install(check=True)[1])
        with self.assertRaisesRegex(SystemExit, "edited by hand"):
            self.run_install(update=True)
        self.assertIn("My tweak.", edited.read_text(encoding="utf-8"))

    def test_projects_own_skill_is_a_conflict(self):
        own = self.project / ".claude/skills/router"
        own.mkdir(parents=True)
        (own / "SKILL.md").write_text("mine\n", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "its own skill with this name"):
            self.run_install()
        self.assertEqual((own / "SKILL.md").read_text(encoding="utf-8"), "mine\n")
        self.assertFalse((self.project / ".claude/skills/cut").exists())  # all or nothing

    def test_repo_only_and_non_portable_skills_stay_in_the_hub(self):
        with self.assertRaisesRegex(SystemExit, "repo-only .works only inside the hub"):
            self.run_install(names=["repo-only"])
        with self.assertRaisesRegex(SystemExit, "local .refers to files outside"):
            self.run_install(names=["local"])
        with self.assertRaisesRegex(SystemExit, "not in the hub catalog: nope"):
            self.run_install(names=["nope"])

    def test_targets_are_projects_only(self):
        (self.tmp / "plain").mkdir()
        with self.assertRaisesRegex(SystemExit, "not a git project"):
            install.check_project(self.tmp / "plain", self.hub)
        with self.assertRaisesRegex(SystemExit, "into itself"):
            install.check_project(self.hub, self.hub)
        fake_home = self.tmp / "home"
        (fake_home / ".claude" / "skills").mkdir(parents=True)
        with mock.patch.object(Path, "home", return_value=fake_home):
            for target in (fake_home, fake_home / ".claude", fake_home / ".claude" / "skills"):
                with self.assertRaisesRegex(SystemExit, "project scope only"):
                    install.check_project(target, self.hub)
        with self.assertRaisesRegex(SystemExit, "inside the project"):
            self.run_install(packs=["video"], dests=["../elsewhere"])

    def test_missing_inputs_file_explains_itself(self):
        (self.project / install.INPUTS).unlink()
        with self.assertRaisesRegex(SystemExit, "hub-inputs.json is missing"):
            self.run_install()


class TestCli(unittest.TestCase):
    def test_real_hub_refuses_to_install_into_itself(self):
        root = Path(__file__).resolve().parents[3]
        r = subprocess.run([sys.executable, str(root / "tools/agent-hub/hub.py"), "install", "--into", str(root),
                            "--skill", "watch"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("into itself", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
