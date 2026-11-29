"""SDT: tests for the Sudeep-DigitalTwin adaptations of /watch (SDT-OPS-008).

Covers: vault path resolution and the git-ignore guard, `--depth skim` yt-dlp arguments
(no video download), the R25 gate (no request to a Whisper endpoint without
--cloud-whisper, with a positive control), staging into the vault, and dedupe by video ID.
Offline: yt-dlp and the network are mocked; ffmpeg makes the test clips.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPT_DIR))

import download  # noqa: E402
import vault  # noqa: E402
import watch  # noqa: E402
import whisper  # noqa: E402
from report import _yaml_scalar  # noqa: E402

HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None

VTT = """WEBVTT

00:00:00.000 --> 00:00:02.000
Hello from the captions.

00:00:02.000 --> 00:00:05.000
Retrieval keeps the timestamp.
"""


def _clip(path: Path, seconds: int = 31) -> Path:
    """A small test video with a tone, so there is audio a transcriber could upload."""
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=160x120:rate=5:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
    ], check=True, capture_output=True)
    return path


def _quiet(fn, *a, **kw):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return fn(*a, **kw)


class TestVaultPath(unittest.TestCase):

    def test_default_is_private_vault_in_repo(self):
        with mock.patch.dict(os.environ, {"WATCH_VAULT_DIR": ""}):
            v = vault.vault_dir()
        self.assertEqual(v, vault.REPO_ROOT / "private_vault" / "SecondBrain")
        self.assertTrue((vault.REPO_ROOT / "AGENTS.md").is_file(), "REPO_ROOT should be the repo")

    def test_env_override(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"WATCH_VAULT_DIR": d}):
            self.assertEqual(vault.vault_dir(), Path(d).resolve())

    def test_default_vault_is_git_ignored(self):
        if shutil.which("git") is None:
            self.skipTest("git not available")
        self.assertTrue(vault.is_git_ignored(vault.DEFAULT_VAULT))

    def test_refuses_tracked_folder_in_repo(self):
        if shutil.which("git") is None:
            self.skipTest("git not available")
        with self.assertRaises(SystemExit):
            vault.ensure_private(vault.REPO_ROOT / "docs")

    def test_slugify(self):
        self.assertEqual(vault.slugify("Me at the Zoo: 2005!", "2026-11-28"), "me-at-the-zoo-2005-2026-11-28")
        self.assertEqual(vault.slugify("日本語", "2026-11-28"), "video-2026-11-28")
        self.assertLessEqual(len(vault.slugify("x" * 200, "2026-11-28")), 60 + 11)

    def test_video_key(self):
        self.assertEqual(vault.video_key("https://youtu.be/jNQXAC9IVRw?t=3"), "jNQXAC9IVRw")
        self.assertEqual(download.youtube_id("https://www.youtube.com/shorts/jNQXAC9IVRw"), "jNQXAC9IVRw")
        self.assertEqual(vault.video_key("local:abc123"), "local:abc123")


class TestSkimArguments(unittest.TestCase):

    def test_skim_never_downloads_video(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(download.subprocess, "run") as run,                 mock.patch.object(download, "ytdlp_cmd", return_value=["yt-dlp"]):
            run.return_value = subprocess.CompletedProcess([], 0)
            _quiet(download.download_captions, "https://youtu.be/jNQXAC9IVRw", Path(d))
            cmd = run.call_args[0][0]
        for flag in ("--skip-download", "--write-subs", "--write-auto-subs", "--write-info-json"):
            self.assertIn(flag, cmd)
        self.assertNotIn("-f", cmd, "skim must not pick a video format")
        self.assertNotIn("--merge-output-format", cmd)
        self.assertEqual(cmd[-2:], ["--", "https://youtu.be/jNQXAC9IVRw"])

    def test_ytdlp_lookup_order(self):
        def which(*present):
            return lambda name: f"/bin/{name}" if name in present else None
        with mock.patch.object(download.shutil, "which", which("yt-dlp", "uvx")):
            self.assertEqual(download.ytdlp_cmd(), ["yt-dlp"])
        with mock.patch.object(download.shutil, "which", which("uvx", "node")):
            self.assertEqual(download.ytdlp_cmd(),
                             ["uvx", "--from", f"yt-dlp[default]=={download.YTDLP_PIN}", "yt-dlp",
                              "--js-runtimes", "node"])
        with mock.patch.object(download.shutil, "which", which()), self.assertRaises(SystemExit):
            download.ytdlp_cmd()

    def test_url_defaults_to_skim(self):
        with tempfile.TemporaryDirectory() as d:
            sub = Path(d) / "video.en.vtt"
            sub.write_text(VTT, encoding="utf-8")
            fake = {"video_path": None, "subtitle_path": str(sub), "downloaded": False,
                    "info": {"title": "T", "duration": 5, "id": "jNQXAC9IVRw", "extractor": "Youtube",
                             "url": "https://www.youtube.com/watch?v=jNQXAC9IVRw", "channel": "c"}}
            with mock.patch.object(watch, "download_captions", return_value=fake) as cap, \
                    mock.patch.object(watch, "download") as full:
                _quiet(watch.main, ["https://youtu.be/jNQXAC9IVRw", "--out-dir", d])
            cap.assert_called_once()
            full.assert_not_called()
            text = (Path(d) / "report.md").read_text(encoding="utf-8")
        self.assertIn("depth: skim", text)
        self.assertIn("video_id: jNQXAC9IVRw", text)
        self.assertIn("transcript_source: captions", text)
        self.assertIn("Retrieval keeps the timestamp.", text)

    def test_skim_rejects_local_file(self):
        with self.assertRaises(SystemExit):
            _quiet(watch.main, ["some-file.mp4", "--depth", "skim"])


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not available")
class TestCloudGate(unittest.TestCase):
    """R25: no audio leaves the machine unless --cloud-whisper was given for this video."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="watch-sdt-"))
        cls.video = _clip(cls.tmp / "clip.mp4")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def tearDown(self):
        whisper.allow_cloud(False)

    def _run(self, *extra):
        out = Path(tempfile.mkdtemp(dir=self.tmp))
        env = {"GROQ_API_KEY": "test-key-not-real", "OPENAI_API_KEY": "test-key-not-real"}
        fake = mock.MagicMock()
        fake.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"segments": [{"start": 0, "end": 1, "text": "uploaded"}],
             "words": [{"word": "uploaded", "start": 0, "end": 1}]}
        ).encode()
        with mock.patch.dict(os.environ, env), mock.patch.object(whisper, "urlopen", fake):
            _quiet(watch.main, [str(self.video), "--depth", "deep", "--local-whisper", "off",
                                "--out-dir", str(out), *extra])
        return fake, (out / "report.md").read_text(encoding="utf-8")

    def test_no_upload_without_flag(self):
        fake, text = self._run()
        fake.assert_not_called()
        self.assertIn("transcript_source: none", text)

    def test_no_upload_with_no_whisper_even_if_flag(self):
        fake, _ = self._run("--cloud-whisper", "--no-whisper")
        fake.assert_not_called()

    def test_positive_control_flag_uploads(self):
        """Proves the mock would catch an upload: with the flag, the request does happen."""
        fake, text = self._run("--cloud-whisper")
        self.assertGreaterEqual(fake.call_count, 1)
        self.assertIn("cloud", text)

    def test_post_refuses_when_gate_closed(self):
        whisper.allow_cloud(False)
        audio = self.tmp / "a.mp3"
        audio.write_bytes(b"\x00" * 16)
        with mock.patch.object(whisper, "urlopen") as fake, self.assertRaises(SystemExit):
            whisper.transcribe_audio(audio, backend="groq", api_key="test-key-not-real")
        fake.assert_not_called()

    def test_key_lookup_ignores_cwd_dotenv(self):
        d = Path(tempfile.mkdtemp(dir=self.tmp))
        (d / ".env").write_text("GROQ_API_KEY=from-project-env\n", encoding="utf-8")
        old = Path.cwd()
        try:
            os.chdir(d)
            with mock.patch.dict(os.environ, {"GROQ_API_KEY": "", "OPENAI_API_KEY": ""}), \
                    mock.patch.object(Path, "home", return_value=d / "nohome"):
                self.assertEqual(whisper.load_api_key(), (None, None))
        finally:
            os.chdir(old)


class TestStage(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="watch-stage-"))
        self.vault = self.tmp / "vault"  # outside the repo: allowed, the owner chose it
        frames = self.tmp / "work" / "frames"
        frames.mkdir(parents=True)
        for n in ("frame_0001.jpg", "frame_0002.jpg"):
            (frames / n).write_bytes(b"\xff\xd8\xff\xd9")  # not a real image: forces the copy path

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _report(self, intent="first question", pending=False, vid="jNQXAC9IVRw"):
        f = self.tmp / "work" / "frames"
        body = "<!-- pending Claude fill: x -->" if pending else "- It says hello at [00:01]."
        text = (
            "---\ntitle: \"Me at the zoo: test\"\ntype: resource\nstatus: active\ntags: [watched, video]\n"
            f"created: 2026-11-28\nupdated: 2026-11-28\nsource: https://youtu.be/{vid}\n"
            f"source_url: https://youtu.be/{vid}\nvideo_id: {vid}\nchannel: jawed\nduration: 00:19\n"
            f"duration_s: 19\nwatched_at: 2026-11-28T10:00:00+00:00\nintent: {intent}\ndepth: watch\n"
            "hero_frames: [frame_0001.jpg, frame_0002.jpg]\ntranscript_source: captions\n---\n\n"
            f"# Me at the zoo\n\n## TL;DR\n\n{body}\n\n## Transcript\n\n```\n[00:01] hello\n```\n\n"
            f"## All frames\n\n* `{f / 'frame_0001.jpg'}` (t=00:00)\n* `{f / 'frame_0002.jpg'}` (t=00:05)\n"
        )
        p = self.tmp / "work" / "report.md"
        p.write_text(text, encoding="utf-8")
        return p

    def test_stage_writes_note_and_hero_frames(self):
        note = vault.stage(self._report(), self.vault, today="2026-11-28")
        self.assertEqual(note.parent.parent, self.vault / "00-inbox" / "watched")
        self.assertEqual(note.parent.name, "me-at-the-zoo-test-2026-11-28")
        heroes = sorted(p.name for p in note.parent.iterdir() if p.name.startswith("hero-"))
        self.assertEqual(len(heroes), 2)
        text = note.read_text(encoding="utf-8")
        self.assertIn(f"hero_frames: [{', '.join(heroes)}]", text)
        self.assertNotIn("## All frames", text)
        self.assertIn("![[" + heroes[0] + "]]", text)
        self.assertEqual(vault.find("https://youtu.be/jNQXAC9IVRw", self.vault), note)

    def test_refuses_unfilled_report(self):
        with self.assertRaises(SystemExit):
            vault.stage(self._report(pending=True), self.vault)

    def test_second_watch_adds_angle_not_duplicate(self):
        first = vault.stage(self._report(), self.vault, today="2026-11-28")
        again = vault.stage(self._report(intent="second question"), self.vault, today="2026-11-29")
        self.assertEqual(first, again)
        self.assertEqual(len(list((self.vault / "00-inbox" / "watched").iterdir())), 1)
        text = again.read_text(encoding="utf-8")
        self.assertIn("## Angle: second question (2026-11-29, watch)", text)
        self.assertIn("updated: 2026-11-29", text)

    def test_hero_frames_capped_at_six(self):
        self.assertEqual(vault.MAX_HERO, 6)


class TestYamlQuoting(unittest.TestCase):

    def test_quotes_only_when_needed(self):
        self.assertEqual(_yaml_scalar("studying hook patterns"), "studying hook patterns")
        self.assertEqual(_yaml_scalar("https://youtu.be/x"), "https://youtu.be/x")
        self.assertEqual(_yaml_scalar("A: B"), '"A: B"')
        self.assertEqual(_yaml_scalar("yes"), '"yes"')
        self.assertEqual(_yaml_scalar("#1 tip"), '"#1 tip"')
        self.assertEqual(_yaml_scalar(""), '""')
        self.assertEqual(_yaml_scalar("12:34"), '"12:34"')   # YAML 1.1 would read 754
        self.assertEqual(_yaml_scalar("1:02:03"), '"1:02:03"')
        self.assertEqual(_yaml_scalar("42"), '"42"')


if __name__ == "__main__":
    unittest.main()
