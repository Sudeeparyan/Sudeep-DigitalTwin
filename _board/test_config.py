"""Tests for the Sudeep-DigitalTwin settings in config.json (SDT-OPS-001). Run from _board:  python -m unittest test_config -v

Each test copies the real config.json into a new temporary BOARD_ROOT, so the real board is never touched.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD_PY = HERE / "board.py"


class ConfigCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "_board").mkdir()
        shutil.copy(HERE / "config.json", self.root / "_board" / "config.json")
        (self.root / "docs" / "plans" / "briefs").mkdir(parents=True)
        (self.root / "docs" / "plans" / "briefs" / "SDT-QA-001.md").write_text("brief", encoding="utf-8")
        self.ok("init")

    def tearDown(self):
        self.tmp.cleanup()

    def run_board(self, *args):
        env = dict(os.environ, BOARD_ROOT=str(self.root), BOARD_NOW="2026-11-28 12:00", PYTHONIOENCODING="utf-8",
                   BOARD_NO_GIT="1")
        r = subprocess.run([sys.executable, str(BOARD_PY), *args], capture_output=True, text=True, env=env,
                           encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def ok(self, *args):
        code, out = self.run_board(*args)
        self.assertEqual(code, 0, f"{args}: {out}")
        return out

    def refused(self, *args):
        code, out = self.run_board(*args)
        self.assertEqual(code, 2, f"{args}: {out}")
        return out

    def state(self):
        return json.loads((self.root / "_board" / "state.json").read_text(encoding="utf-8"))

    def test_one_app_and_team(self):
        st = self.state()
        self.assertEqual(list(st["apps"]), ["SDT"])
        self.assertEqual(set(st["agents"]), {"claude", "gemini", "sonnet"})
        self.assertEqual(st["agents"]["sonnet"]["desk"], "_desks/sonnet/Sudeep-DigitalTwin")

    def test_ids_use_the_sdt_prefix(self):
        self.assertIn("added SDT-WLD-001", self.ok("add", "--app", "SDT", "--area", "WLD", "--title", "world"))
        self.assertIn("added SDT-WLD-002", self.ok("add", "--app", "SDT", "--area", "WLD", "--title", "more"))
        self.assertIn("--area must be one of", self.refused("add", "--app", "SDT", "--area", "CUR", "--title", "x"))

    def test_area_routing_matches_tasks_md(self):
        for area, who in (("JRV", "claude"), ("PRV", "claude"), ("QA", "sonnet"), ("DATA", "sonnet"),
                          ("RES", "any-gemini"), ("BLD", "any-gemini"), ("OWN", "owner")):
            self.ok("add", "--app", "SDT", "--area", area, "--title", area)
            t = next(t for t in self.state()["tasks"] if t["title"] == area)
            self.assertEqual(t["for"], who, area)

    def test_worker_desk_and_brief_paths(self):
        self.ok("add", "SDT-QA-001", "--app", "SDT", "--title", "privacy scan",
                "--brief", "docs/plans/briefs/SDT-QA-001.md", "--for", "sonnet")
        out = self.ok("next", "--as", "sonnet")
        self.assertIn("SDT-QA-001", out)
        self.assertIn(str(Path("_desks/sonnet/Sudeep-DigitalTwin")), out.replace("/", os.sep))
        self.assertIn("lane/sonnet/SDT-QA-001", out)


if __name__ == "__main__":
    unittest.main()
