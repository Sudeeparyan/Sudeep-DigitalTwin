"""SDT: regression tests for the /watch defects measured in SDT-RES-010 (fixed by SDT-OPS-009).

Synthetic videos only: a "clock" video whose brightness encodes its own timestamp (so a wrong
frame label is visible), a clip with a cut every second, and a slide-like clip with two cuts.
"""
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPT_DIR))

import frames  # noqa: E402
import watch  # noqa: E402
from hook import analyse_hook  # noqa: E402
from transcribe import parse_vtt  # noqa: E402

HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, capture_output=True)


def _clock(path: Path, seconds: int = 100) -> Path:
    """Luma = 16 + 2*second: the picture says which second it is."""
    _ffmpeg("-f", "lavfi", "-i", f"nullsrc=s=64x64:d={seconds}:r=10,format=gray,geq=lum='16+2*floor(N/10)'",
            "-pix_fmt", "gray", "-c:v", "ffv1", str(path))
    return path


def _shown_second(jpg: str) -> int:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", jpg, "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return round((sum(raw) / len(raw) - 16) / 2)


def _blocks(path: Path, seconds: int, expr: str, rate: int = 5) -> Path:
    """Flat grey video whose brightness follows expr (a geq expression of T), to make hard cuts."""
    _ffmpeg("-f", "lavfi", "-i", f"nullsrc=s=64x64:d={seconds}:r={rate},format=gray,geq=lum='{expr}'",
            "-pix_fmt", "yuv420p", str(path))
    return path


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="watch-res010-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not available")
class TestFrameLabels(Base):
    """RES-010 §4.1: a frame labelled t must show second t (before: 4 s and 9 s late)."""

    def test_uniform_frames_show_their_labelled_time(self):
        video = _clock(self.tmp / "clock.mkv")
        for fps in (0.1, 0.05):
            got = frames.extract(str(video), self.tmp / f"u{int(fps * 100)}", fps=fps, resolution=64, max_frames=5)
            for f in got:
                self.assertLessEqual(abs(_shown_second(f["path"]) - f["timestamp_seconds"]), 1,
                                     f"fps {fps}: labelled {f['timestamp_seconds']}")

    def test_extract_at_exact_times(self):
        video = _clock(self.tmp / "clock.mkv")
        got = frames.extract_at(str(video), self.tmp / "at", [(0.0, False), (33.0, False), (71.0, True)], resolution=64)
        self.assertEqual([_shown_second(f["path"]) for f in got], [0, 33, 71])


class TestPickTimes(unittest.TestCase):

    def test_many_cuts_cover_the_whole_video(self):  # RES-010 §4.2: was 0-39 s of 90 s
        picked = frames.pick_times([float(i) for i in range(1, 90)], 0.0, 90.0, 40)
        times = [t for t, _ in picked]
        self.assertLessEqual(len(times), 40)
        self.assertEqual(times[0], 0.0)
        self.assertGreater(times[-1], 85.0)
        self.assertLess(max(b - a for a, b in zip(times, times[1:] + [90.0])), 6.0)

    def test_few_cuts_get_no_long_holes(self):  # RES-010 §4.2: was an 8-minute hole in a 15-minute tutorial
        cuts = [30.0, 60.0, 100.0, 190.0, 200.0, 692.0, 700.0, 710.0, 720.0, 800.0, 830.0, 840.0]
        picked = frames.pick_times(cuts, 0.0, 878.0, 40)
        times = [t for t, _ in picked]
        self.assertLessEqual(len(times), 40)
        max_gap = max(b - a for a, b in zip(times, times[1:] + [878.0]))
        self.assertLessEqual(max_gap, max(frames.MIN_MAX_GAP_SECONDS, 2 * 878 / 40) + 0.01)
        self.assertTrue(all(c in times for c in cuts[:5]), "the real cuts are kept")

    def test_near_duplicate_cuts_collapse(self):
        times = [t for t, _ in frames.pick_times([5.0, 5.1, 5.3, 6.0], 0.0, 20.0, 40)]
        self.assertEqual(times, [0.0, 5.0, 6.0])


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not available")
class TestSceneCoverage(Base):

    def test_cut_every_second_is_spread_over_the_video(self):
        video = _blocks(self.tmp / "busy.mp4", 90, "if(mod(floor(T),2),235,16)")
        self.assertGreater(len(frames.detect_scenes(str(video))), 80)
        got = frames.extract_scene_change(str(video), self.tmp / "f", resolution=64, max_frames=40)
        times = [f["timestamp_seconds"] for f in got]
        self.assertLessEqual(len(times), 40)
        self.assertGreater(times[-1], 85.0, times)

    def test_slides_with_two_cuts_still_get_frames_everywhere(self):
        video = _blocks(self.tmp / "slides.mp4", 150, "if(lt(T,5),40,if(lt(T,10),200,120))")
        got = frames.extract_scene_change(str(video), self.tmp / "f", resolution=64, max_frames=40, uniform_fallback_min=2)
        times = [f["timestamp_seconds"] for f in got]
        self.assertLessEqual(max(b - a for a, b in zip(times, times[1:] + [150.0])), 30.01, times)


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not available")
class TestShortVideoSelfReview(Base):
    """RES-010 §7: gate 2 on a 20 s video had no hook microscope, no frame 0 and no pacing."""

    def test_hook_runs_on_a_20_second_video(self):
        video = _blocks(self.tmp / "short.mp4", 20, "if(lt(T,3),30,if(lt(T,11),220,90))")
        result = analyse_hook(str(video), self.tmp / "h", full_video_duration=20.0, local_model=None)
        self.assertTrue(result["ran"])
        self.assertEqual(result["frames"][0]["timestamp_seconds"], 0.0)
        self.assertGreaterEqual(len(result["frames"]), 18)

    def test_deep_report_has_frame_zero_hook_and_pacing(self):
        video = _blocks(self.tmp / "short.mp4", 20, "if(lt(T,3),30,if(lt(T,11),220,90))")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            watch.main([str(video), "--depth", "deep", "--start", "0", "--end", "20", "--no-whisper",
                        "--out-dir", str(self.tmp / "w")])
        text = (self.tmp / "w" / "report.md").read_text(encoding="utf-8")
        self.assertIn("(t=00:00)", out.getvalue())
        self.assertIn("- Frames: ", text.split("## Hook microscope")[1].split("##")[0])
        self.assertIn("- Shots: 3", text)

    def test_deep_default_budget(self):
        self.assertEqual(watch.DEPTH_DEFAULTS["deep"]["max_frames"], 12)


ROLLING = """WEBVTT
Kind: captions

00:00:00.560 --> 00:00:02.869 align:start position:0%

hello<00:00:00.840><c> Salt</c><00:00:01.079><c> Lake</c><00:00:01.280><c> City</c>

00:00:02.869 --> 00:00:02.879 align:start position:0%
hello Salt Lake City


00:00:02.879 --> 00:00:05.030 align:start position:0%
hello Salt Lake City
with<00:00:03.080><c> that</c>

00:00:05.030 --> 00:00:05.040 align:start position:0%
with that


00:00:05.040 --> 00:00:08.000 align:start position:0%
with that
one<00:00:06.040><c> more</c><00:00:06.520><c> thing</c>
"""

HAND_MADE = """WEBVTT

00:00:01.000 --> 00:00:02.000
Row, row, row your boat

00:00:02.000 --> 00:00:03.000
Row, row, row your boat
gently down the stream
"""


class TestCaptions(Base):
    """RES-010 §4.3: auto captions came through about twice."""

    def test_rolling_auto_captions_appear_once(self):
        p = self.tmp / "auto.vtt"
        p.write_text(ROLLING, encoding="utf-8")
        segs = parse_vtt(str(p))
        self.assertEqual([s["text"] for s in segs], ["hello Salt Lake City", "with that", "one more thing"])
        self.assertEqual(segs[0]["end"], 2.88)

    def test_hand_made_captions_are_not_trimmed(self):
        p = self.tmp / "manual.vtt"
        p.write_text(HAND_MADE, encoding="utf-8")
        text = " ".join(s["text"] for s in parse_vtt(str(p)))
        self.assertIn("gently down the stream", text)
        self.assertEqual(text.count("Row, row, row your boat"), 1)  # upstream prefix merge, unchanged


if __name__ == "__main__":
    unittest.main()
