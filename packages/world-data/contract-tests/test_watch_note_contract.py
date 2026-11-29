"""SDT-DATA-004: the /watch skill writes notes that satisfy the WatchNote contract.

Runs the real report.py + vault.py from .claude/skills/watch/scripts on a fictional video,
stages the note into a temporary vault, parses its YAML frontmatter and validates it with the
generated Pydantic model and the reference validator. If the skill and the contract drift
apart, this fails.
"""
from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from jsonschema import Draft202012Validator

from test_roundtrip import SCHEMAS, model_for  # noqa: F401  (also loads generated/py)

REPO = Path(__file__).resolve().parents[3]
WATCH_SCRIPTS = REPO / ".claude" / "skills" / "watch" / "scripts"


class _NoTimestamps(yaml.SafeLoader):
    """YAML 1.1 turns 2026-11-28 into a date; the contract keeps dates as strings."""


_NoTimestamps.yaml_implicit_resolvers = {
    k: [r for r in v if r[0] != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def _frontmatter(note: Path) -> dict:
    text = note.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, "note has no frontmatter"
    return yaml.load(m.group(1), Loader=_NoTimestamps)


@unittest.skipUnless(WATCH_SCRIPTS.is_dir(), "watch skill not present")
class TestWatchNoteContract(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(WATCH_SCRIPTS))
        cls.report = importlib.import_module("report")
        cls.vault = importlib.import_module("vault")

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sdt-watchnote-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _stage(self, title, source, video_id, depth, frames):
        work = self.tmp / "work"
        (work / "frames").mkdir(parents=True)
        all_frames = []
        for i in range(frames):
            p = work / "frames" / f"frame_{i + 1:04d}.jpg"
            p.write_bytes(b"\xff\xd8\xff\xd9")
            all_frames.append({"index": i, "timestamp_seconds": float(i * 5), "path": str(p)})
        report = self.report.write_report(
            out_path=work / "report.md", source=source, title=title, duration_seconds=754.0,
            intent="how timestamps help recall: a test", transcript_segments=[{"start": 0, "end": 2, "text": "hi"}],
            transcript_source="captions", all_frames=all_frames, hero_frames=all_frames[:5],
            pacing={"shot_count": 0}, hook={"ran": False, "skipped_reason": depth},
            depth=depth, video_id=video_id, channel="Example Channel",
            source_url=source if source.startswith("http") else None,
        )
        text = re.sub(r"<!-- pending Claude fill:.*?-->", "filled", report.read_text(encoding="utf-8"))
        report.write_text(text, encoding="utf-8")
        with mock.patch.dict(os.environ, {"WATCH_VAULT_DIR": str(self.tmp / "vault")}):
            return self.vault.stage(report, self.tmp / "vault", today="2026-11-29")

    def _check(self, note: Path):
        data = _frontmatter(note)
        model_for("watch-note").model_validate(data)
        errors = list(Draft202012Validator(SCHEMAS["watch-note"]).iter_errors(data))
        self.assertEqual(errors, [], errors[0].message if errors else "")
        return data

    def test_youtube_skim_note(self):
        data = self._check(self._stage("Example: talk #1", "https://www.youtube.com/watch?v=AAAAAAAAAAA",
                                       "AAAAAAAAAAA", "skim", 0))
        self.assertEqual(data["hero_frames"], [])
        self.assertEqual(data["title"], "Example: talk #1")  # quoted by report.py, so YAML keeps it a string

    def test_local_watch_note_with_hero_frames(self):
        data = self._check(self._stage("screen recording", str(self.tmp / "clip.mp4"), "local:0123456789ab", "watch", 8))
        self.assertEqual(data["source_url"], "")
        self.assertLessEqual(len(data["hero_frames"]), 6)
        self.assertTrue(all(h.startswith("hero-") for h in data["hero_frames"]))


if __name__ == "__main__":
    unittest.main()
