"""Tests for tools/skills/brag_gate.py (offline: `gh` is mocked)."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import brag_gate as g  # noqa: E402

OWNER = {"login": "Sudeeparyan"}


class TestDecide(unittest.TestCase):

    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"SDT_OWNER_LOGIN": ""})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_public_original_allowed(self):
        g.decide("Sudeeparyan/DSA", {"isFork": False, "isPrivate": False, "visibility": "PUBLIC", "owner": OWNER})

    def test_fork_refused(self):
        with self.assertRaisesRegex(g.Refused, "fork"):
            g.decide("Sudeeparyan/brag", {"isFork": True, "isPrivate": False, "visibility": "PUBLIC", "owner": OWNER})

    def test_private_refused(self):
        with self.assertRaisesRegex(g.Refused, "private"):
            g.decide("Sudeeparyan/x", {"isFork": False, "isPrivate": True, "visibility": "PRIVATE", "owner": OWNER})

    def test_internal_refused(self):
        with self.assertRaisesRegex(g.Refused, "private"):
            g.decide("Sudeeparyan/x", {"isFork": False, "isPrivate": False, "visibility": "INTERNAL", "owner": OWNER})

    def test_other_owner_refused(self):
        with self.assertRaisesRegex(g.Refused, "belongs to"):
            g.decide("someone/x", {"isFork": False, "isPrivate": False, "visibility": "PUBLIC",
                                   "owner": {"login": "someone"}})

    def test_names(self):
        self.assertEqual(g.full_name("DSA"), "Sudeeparyan/DSA")
        self.assertEqual(g.full_name("https://github.com/Sudeeparyan/DSA.git"), "Sudeeparyan/DSA")
        for bad in ("../x", "-x", "a b", "a/b/c"):
            with self.assertRaises(g.Refused):
                g.full_name(bad)

    def test_paths_stay_in_desks_and_media(self):
        clone_dir, out_dir = g.paths("Sudeeparyan/DSA")
        self.assertEqual(clone_dir.parent, g.REPO_ROOT / "_desks" / "studio")
        self.assertEqual(out_dir.parent.parent, g.REPO_ROOT / "media" / "trailers")

    def test_check_uses_gh_result(self):
        fork = {"name": "brag", "isFork": True, "isPrivate": False, "visibility": "PUBLIC", "owner": OWNER}
        with mock.patch.object(g, "gh_view", return_value=fork):
            self.assertEqual(g.main(["check", "brag"]), 1)


if __name__ == "__main__":
    unittest.main()
