"""Tests for board.py. Run:  python -m unittest test_board -v   (from ai_world\\_board)

Every test works in a new temporary folder (BOARD_ROOT), never on the real board, with a fixed clock (BOARD_NOW).
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD_PY = HERE / "board.py"


class BoardCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "_board").mkdir()
        (self.root / "AI_KnowledgeBuilder" / "briefs").mkdir(parents=True)
        for i in range(10):
            (self.root / "AI_KnowledgeBuilder" / "briefs" / f"T{i}.md").write_text("brief", encoding="utf-8")
        self.clock = "2026-11-22 12:00"
        self.git = False
        self.ok("init")
        # The tests' own stand-in AIs, besides the default team (claude, gemini, sonnet): kimi is a second worker of
        # the small-task kind, and gemini2, gemini3 and gemini4 more Gemini desks, for the races and takeovers.
        self.ok("agent", "kimi", "kind=sonnet", "desk=_desks/kimi", "ports=8036")
        for i, n in enumerate(("gemini2", "gemini3", "gemini4")):
            self.ok("agent", n, "kind=gemini", f"desk=_desks/{n}", f"ports={8031 + 2 * i}")

    def tearDown(self):
        self.tmp.cleanup()

    def run_board(self, *args, clock=None):
        env = dict(os.environ, BOARD_ROOT=str(self.root), BOARD_NOW=clock or self.clock, PYTHONIOENCODING="utf-8")
        if not self.git:
            env["BOARD_NO_GIT"] = "1"
        r = subprocess.run([sys.executable, str(BOARD_PY), *args], capture_output=True, text=True, env=env,
                           encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def ok(self, *args, **kw):
        code, out = self.run_board(*args, **kw)
        self.assertEqual(code, 0, f"{args}: {out}")
        return out

    def refused(self, *args, code=2, **kw):
        c, out = self.run_board(*args, **kw)
        self.assertEqual(c, code, f"{args}: {out}")
        return out

    def state(self):
        return json.loads((self.root / "_board" / "state.json").read_text(encoding="utf-8"))

    def task(self, tid):
        return next(t for t in self.state()["tasks"] if t["id"] == tid)

    def board(self):
        return (self.root / "BOARD.md").read_text(encoding="utf-8")

    def add(self, tid, who="any-gemini", **kw):
        args = ["add", tid, "--app", "App 1", "--title", f"task {tid}", "--brief", f"briefs/{tid}.md", "--for", who]
        for k, v in kw.items():
            args += [f"--{k}", v]
        return self.ok(*args)


class Basics(BoardCase):
    def test_init_refuses_twice(self):
        self.refused("init")

    def test_full_cycle_with_review(self):
        self.add("T1", "kimi")
        out = self.ok("next", "--as", "kimi")
        self.assertIn("T1", out)
        self.assertIn("lane/kimi/T1", out)
        self.assertIn(str(self.root / "_desks" / "kimi" / "AI_KnowledgeBuilder"), out)
        self.assertIn("8036", out)  # the stand-in kimi's port (setUp)
        self.ok("note", "T1", "resume here: step 2", "--as", "kimi")
        self.assertEqual(self.task("T1")["note"], "resume here: step 2")
        self.ok("done", "T1", "--as", "kimi", "--pr", "https://example.invalid/pr/1")
        self.assertEqual(self.task("T1")["state"], "review")
        self.ok("review", "T1", "fix", "the label is wrong")
        st = self.state()
        self.assertEqual([t["id"] for t in st["tasks"]], ["T1-FIX1"])
        self.assertEqual(st["tasks"][0]["for"], "kimi")
        self.assertEqual(st["tasks"][0]["state"], "ready")
        self.assertIn("sent back as T1-FIX1", st["done"][0]["result"])
        self.assertIn("T1-FIX1", self.ok("next", "--as", "kimi"))
        self.ok("done", "T1-FIX1", "--as", "kimi")
        self.ok("review", "T1-FIX1", "merged")
        self.assertEqual(self.state()["tasks"], [])
        self.assertIn("| T1-FIX1 |", self.board())

    def test_order_is_the_lists_order_and_pools_by_kind(self):
        self.add("T1", "any-gemini")
        self.add("T2", "kimi")
        self.add("T3", "any-worker")
        self.assertIn("T2", self.ok("next", "--as", "kimi"))  # T1 is for Gemini only
        self.assertIn("T1", self.ok("next", "--as", "gemini2"))  # first from the top
        self.assertIn("T3", self.ok("next", "--as", "gemini3"))
        self.assertIn("Nothing is ready", self.ok("next", "--as", "gemini4"))

    def test_needs_wait_for_finished_tasks(self):
        self.add("T1", "claude")
        self.add("T2", "kimi", needs="T1")
        self.assertIn("Nothing is ready", self.ok("next", "--as", "kimi"))
        self.ok("set", "T1", "state=review")
        self.ok("review", "T1", "merged")
        self.assertIn("T2", self.ok("next", "--as", "kimi"))

    def test_same_task_again_until_done(self):
        self.add("T1", "kimi")
        self.add("T2", "kimi")
        self.assertIn("T1", self.ok("next", "--as", "kimi"))
        self.assertIn("Go on with your task", self.ok("next", "--as", "kimi"))
        self.assertIn("T1", self.ok("next", "--as", "kimi"))

    def test_idle_never_stops_and_alerts_claude_once(self):
        for _ in range(8):
            out = self.ok("next", "--as", "kimi")
            self.assertIn("Do not stop", out)
            self.assertNotIn("Stop now", out)
        self.assertEqual(self.board().count("kimi has had nothing ready for 30 minutes"), 1)
        self.add("T1", "kimi")
        self.assertIn("T1", self.ok("next", "--as", "kimi"))

    def test_area_picks_the_ai(self):
        for area, who in (("MACH", "claude"), ("IMG", "any-gemini"), ("RES", "any-gemini"), ("GEN", "any-gemini"),
                          ("QA", "sonnet"), ("UI", "sonnet"), ("GAME", "sonnet"), ("DOC", "claude")):
            self.assertIn(f"for {who})", self.ok("add", "--app", "App 1", "--area", area, "--title", area))
        self.assertIn("for gemini3)", self.ok("add", "--app", "App 1", "--area", "QA", "--title", "x",
                                              "--for", "gemini3"))

    def test_retire_takes_an_ai_off_only_when_it_has_no_open_tasks(self):
        self.add("T1", "gemini3")
        self.assertIn("open tasks are still gemini3's: T1", self.refused("retire", "gemini3"))
        self.ok("give", "T1", "gemini2")
        self.ok("retire", "gemini3")
        self.assertNotIn("**gemini3**", self.board())
        self.refused("next", "--as", "gemini3")
        self.assertIn("gemini3", self.state()["retired"])
        self.refused("retire", "claude")

    def test_show_lists_the_ais_whole_queue(self):
        self.add("T1", "kimi")
        self.add("T2", "any-worker")
        self.add("T3", "kimi", needs="T1")
        self.ok("set", "T3", "state=todo")
        out = self.ok("show", "--as", "kimi")
        self.assertIn("1. T1", out)
        self.assertIn("2. T2", out)
        self.assertIn("- T3", out)
        self.assertIn("[needs T1]", out)

    def test_note_on_someone_elses_task_is_refused(self):
        self.add("T1", "gemini2")
        self.ok("next", "--as", "gemini2")
        self.refused("note", "T1", "x", "--as", "gemini3", code=3)

    def test_refusal_names_the_holder_not_the_for_field(self):
        # Planted: the old message said "it is any-gemini's now" (the task's `for`), not who holds it.
        self.add("T1", "any-gemini")
        self.ok("next", "--as", "gemini2")
        out = self.refused("note", "T1", "x", "--as", "gemini3", code=3)
        self.assertIn("it is gemini2's now", out)
        self.assertNotIn("any-gemini's", out)

    def test_note_on_a_task_nobody_holds_says_so(self):
        # Planted: the old message told the AI to rescue its commits from a task no one had taken.
        self.add("T1", "gemini2")
        out = self.refused("note", "T1", "x", "--as", "gemini3", code=3)
        self.assertIn("not held by anyone", out)
        self.assertNotIn("rescue", out)

    def test_lead_may_note_a_task_nobody_holds_but_never_a_workers(self):
        # Planted: claude could not note its own planned task (25 Nov: "not yours any more (it is claude's now)").
        self.add("T1", "claude")
        self.ok("note", "T1", "build plan written", "--as", "claude")
        self.assertEqual(self.task("T1")["note"], "build plan written")
        self.add("T2", "gemini2")
        self.ok("next", "--as", "gemini2")
        self.ok("note", "T2", "resume here: step 2", "--as", "gemini2")
        self.refused("note", "T2", "overwrite", "--as", "claude", code=3)  # a worker's resume note stays its own
        self.assertEqual(self.task("T2")["note"], "resume here: step 2")
        self.refused("note", "T2", "x", "--as", "kimi", code=3)  # a worker may not note a task it does not hold

    def test_unknown_values_refused(self):
        self.refused("add", "X", "--app", "App 9", "--title", "x")
        self.refused("add", "X", "--app", "App 1", "--title", "x", "--for", "nobody")
        self.add("T1")
        self.refused("add", "T1", "--app", "App 1", "--title", "again")
        self.refused("set", "T1", "colour=red")
        self.refused("set", "T1", "base=main")
        self.refused("pause", "--as", "kimi", "--until", "soon")

    def test_a_task_can_start_from_another_pushed_branch(self):
        self.add("T1", "kimi")
        self.ok("set", "T1", "base=origin/task/VG-NLE-FIX-10")
        out = self.ok("next", "--as", "kimi")
        self.assertIn("made from origin/task/VG-NLE-FIX-10", out)
        self.assertIn("git switch -c lane/kimi/T1 origin/task/VG-NLE-FIX-10", out)
        self.assertNotIn("origin/main", out)

    def test_check_finds_missing_brief_and_low_work(self):
        self.ok("add", "X1", "--app", "App 1", "--title", "x", "--brief", "briefs/none.md", "--for", "kimi")
        self.ok("agent", "kimi", "state=idle")
        code, out = self.run_board("check")
        self.assertEqual(code, 1)
        self.assertIn("X1: ready for a worker, but its brief", out)
        self.assertIn("kimi is running with only", out)

    def test_ids_are_made_per_app_and_area_and_never_reused(self):
        mk = ["add", "--app", "App 1", "--area", "IMG", "--title", "pictures", "--for", "claude"]
        self.assertIn("added KB-IMG-001", self.ok(*mk))
        self.assertIn("added KB-IMG-002", self.ok(*mk))
        self.assertIn("added AW-GAME-001", self.ok("add", "--app", "App 2", "--area", "GAME", "--title", "g"))
        self.assertIn("added OPS-OPS-001", self.ok("add", "--app", "all", "--area", "OPS", "--title", "o"))
        self.ok("drop", "KB-IMG-002")
        self.ok("set", "KB-IMG-002", "state=review")
        self.ok("review", "KB-IMG-002", "merged")
        self.assertIn("added KB-IMG-003", self.ok(*mk))
        self.assertIn("--area must be one of", self.refused("add", "--app", "App 1", "--area", "XX", "--title", "x"))
        self.refused("add", "--app", "App 1", "--title", "no area, no id")
        self.refused("add", "bad id!", "--app", "App 1", "--title", "x")

    def test_milestones_count_open_and_merged(self):
        self.ok("milestone", "KB-M6", "--app", "App 1", "--title", "Style-B pictures for every topic")
        self.refused("add", "--app", "App 1", "--area", "IMG", "--title", "x", "--ms", "KB-M9")
        self.ok("add", "--app", "App 1", "--area", "IMG", "--title", "a", "--for", "claude", "--ms", "KB-M6")
        self.ok("add", "--app", "App 1", "--area", "IMG", "--title", "b", "--for", "claude", "--ms", "KB-M6")
        self.assertIn("| KB-M6 | App 1 | Style-B pictures for every topic | 2 | 0 | open |", self.board())
        self.ok("review", "KB-IMG-001", "merged")
        self.assertIn("| KB-M6 | App 1 | Style-B pictures for every topic | 1 | 1 | open |", self.board())

    def test_check_warns_when_parallel_tasks_touch_the_same_files(self):
        self.add("T1", "kimi", touches="ui/src/v2")
        self.add("T2", "gemini2", touches="ui/src/v2/topic/TopicV2.tsx, docs")
        self.add("T3", "gemini3", touches="tools")
        out = self.run_board("check")[1]
        self.assertIn("T1 and T2 may run at the same time but both change ui/src/v2", out)
        self.assertNotIn("T3", out.split("both change")[0] if "T3 and" not in out else "T3 and")
        self.ok("set", "T2", "needs=T1")
        self.assertNotIn("both change", self.run_board("check")[1])

    def test_all_apps_tasks_are_only_claudes_or_the_owners(self):
        out = self.refused("add", "--app", "all", "--area", "QA", "--title", "x")  # QA would default to kimi
        self.assertIn("only claude or owner", out)
        self.refused("add", "X1", "--app", "all", "--title", "x", "--for", "any-worker")
        self.ok("add", "X2", "--app", "all", "--title", "x", "--for", "claude")
        self.assertIn("only claude or owner", self.refused("give", "X2", "kimi"))
        self.ok("give", "X2", "owner")

    def test_new_ai_can_be_added(self):
        self.ok("agent", "gemini5", "kind=gemini", "desk=_desks/gemini5", "ports=8035")
        self.add("T1")
        self.assertIn("T1", self.ok("next", "--as", "gemini5"))


class Takeover(BoardCase):
    def start(self):
        self.add("T1", "gemini2")
        self.ok("next", "--as", "gemini2", clock="2026-11-22 12:00")

    def test_no_takeover_before_silence(self):
        self.start()
        out = self.ok("next", "--as", "gemini3", clock="2026-11-22 12:59")
        self.assertIn("Nothing is ready", out)
        self.assertEqual(self.task("T1")["holder"], "gemini2")

    def test_takeover_after_60_minutes_of_silence(self):
        self.start()
        out = self.ok("next", "--as", "gemini3", clock="2026-11-22 13:00")
        self.assertIn("taken over from gemini2", out)
        t = self.task("T1")
        self.assertEqual((t["holder"], t["claim"], t["branch"]), ("gemini3", 2, "lane/gemini3/T1"))
        self.assertIn("origin/lane/gemini2/T1", out)  # the new branch starts from the old one
        back = self.ok("next", "--as", "gemini2", clock="2026-11-22 13:05")
        self.assertIn("TAKEN OVER", back)
        self.refused("note", "T1", "x", "--as", "gemini2", code=3, clock="2026-11-22 13:06")
        self.refused("done", "T1", "--as", "gemini2", code=3, clock="2026-11-22 13:06")

    def test_takeover_30_minutes_after_a_pause(self):
        self.start()
        self.ok("pause", "--as", "gemini2", "--until", "15:00", "stopped at step 3", clock="2026-11-22 12:10")
        self.assertIn("Nothing is ready", self.ok("next", "--as", "gemini3", clock="2026-11-22 12:39"))
        out = self.ok("next", "--as", "gemini3", clock="2026-11-22 12:40")
        self.assertIn("taken over", out)
        self.assertIn("stopped at step 3", out)

    def test_owner_stopped_then_30_minutes(self):
        self.start()
        self.ok("stopped", "gemini2", "--by", "owner", clock="2026-11-22 12:05")
        self.assertIn("taken over", self.ok("next", "--as", "gemini4", clock="2026-11-22 12:30"))

    def test_never_across_kinds(self):
        self.start()
        self.assertIn("Nothing is ready", self.ok("next", "--as", "kimi", clock="2026-11-22 15:00"))

    def test_quota_hold_stops_image_work_for_the_whole_kind(self):
        self.add("P1", "any-gemini", tags="image")
        self.add("P2", "any-gemini", tags="image")
        self.add("T9", "any-gemini")
        self.ok("next", "--as", "gemini2")
        self.ok("pause", "--as", "gemini2", "--until", "15:35", "--quota", "image", clock="2026-11-22 12:10")
        self.assertIn("T9", self.ok("next", "--as", "gemini3", clock="2026-11-22 12:11"))  # P2 waits: no quota
        self.assertIn("Nothing is ready", self.ok("next", "--as", "gemini4", clock="2026-11-22 12:50"))
        self.assertIn("P2",self.ok("next", "--as", "gemini4", clock="2026-11-22 15:35"))  # after the reset

    def test_image_quota_gives_other_work_then_the_picture_task_back(self):
        self.add("P1", "any-gemini", tags="image")
        self.add("T9", "any-gemini")
        self.assertIn("P1", self.ok("next", "--as", "gemini2", clock="2026-11-22 12:00"))
        out = self.ok("pause", "--as", "gemini2", "--until", "15:35", "--quota", "image", "done 2-01 to 2-05",
                      clock="2026-11-22 12:10")
        self.assertIn("P1 waits for the image quota", out)
        self.assertIn("T9", self.ok("next", "--as", "gemini2", clock="2026-11-22 12:11"))
        self.ok("done", "T9", "--as", "gemini2", clock="2026-11-22 12:30")
        self.assertIn("Nothing is ready", self.ok("next", "--as", "gemini2", clock="2026-11-22 12:31"))
        back = self.ok("next", "--as", "gemini2", clock="2026-11-22 15:35")
        self.assertIn("P1", back)
        self.assertIn("origin/lane/gemini2/P1", back)
        self.assertIn("done 2-01 to 2-05", back)
        self.assertEqual(self.task("P1")["branch"], "lane/gemini2/P1")

    def test_next_sets_aside_a_held_task_from_an_old_style_pause(self):
        self.add("P1", "any-gemini", tags="image")
        self.add("T9", "any-gemini")
        self.ok("next", "--as", "gemini2", clock="2026-11-22 12:00")
        self.ok("pause", "--as", "gemini2", "--until", "15:35", clock="2026-11-22 12:10")  # a whole-limit pause
        self.assertIn("P1", self.ok("next", "--as", "gemini2", clock="2026-11-22 12:20"))  # no hold: it resumes
        # the image tool alone runs out, reported by an older board.py: the task is still held as "paused"
        st = self.state()
        st["holds"]["gemini:image"] = "2026-11-22 15:35"
        next(t for t in st["tasks"] if t["id"] == "P1")["state"] = "paused"
        (self.root / "_board" / "state.json").write_text(json.dumps(st), encoding="utf-8")
        out = self.ok("next", "--as", "gemini2", clock="2026-11-22 12:30")
        self.assertIn("P1 waits", out)
        self.assertIn("T9", out)
        back = self.ok("next", "--as", "gemini2", clock="2026-11-22 15:40")
        self.assertIn("Go on with your task", back)  # it still holds T9 until T9 is done
        self.ok("done", "T9", "--as", "gemini2", clock="2026-11-22 15:41")
        self.assertIn("origin/lane/gemini2/P1", self.ok("next", "--as", "gemini2", clock="2026-11-22 15:42"))

    def test_owner_give_moves_a_running_task(self):
        self.start()
        self.ok("give", "T1", "gemini4", "--by", "owner")
        t = self.task("T1")
        self.assertEqual((t["for"], t["state"], t["holder"]), ("gemini4", "ready", None))
        out = self.ok("next", "--as", "gemini4")
        self.assertIn("origin/lane/gemini2/T1", out)
        self.assertIn("TAKEN OVER", self.ok("next", "--as", "gemini2"))


class FileSafety(BoardCase):
    def test_inbox_survives_and_commands_run(self):
        self.add("T1", "any-gemini")
        self.add("T2", "any-gemini")
        text = self.board().replace("<!-- inbox -->\n- [ ] ",
                                    "<!-- inbox -->\n- [ ] Make the 1-08 thumbnails next\n- [ ] top T2\n"
                                    "- [ ] give T1 kimi\n- [ ] give T1 nobody")
        (self.root / "BOARD.md").write_text(text, encoding="utf-8")
        self.ok("refresh")
        b = self.board()
        self.assertIn("- [ ] Make the 1-08 thumbnails next", b)
        self.assertIn("- [x] top T2", b)
        self.assertIn("- [x] give T1 kimi", b)
        self.assertIn("- [!] give T1 nobody", b)
        st = self.state()
        self.assertEqual([t["id"] for t in st["tasks"]], ["T2", "T1"])
        self.assertEqual(self.task("T1")["for"], "kimi")
        self.ok("refresh")
        self.assertEqual(self.board().count("- [x] top T2"), 1)

    def test_stale_save_cannot_undo_a_claim(self):
        self.add("T1", "any-gemini")
        stale = self.board()  # an editor holds this copy
        self.ok("next", "--as", "gemini2")
        stale = stale.replace("<!-- inbox -->\n- [ ] ", "<!-- inbox -->\n- [ ] a new idea")
        (self.root / "BOARD.md").write_text(stale, encoding="utf-8")  # the editor saves over it
        self.ok("refresh")
        self.assertEqual(self.task("T1")["holder"], "gemini2")
        b = self.board()
        self.assertIn("- [ ] a new idea", b)
        self.assertIn("hand edit outside the Inbox was undone", b)
        self.assertEqual(len(list((self.root / "_board" / "rejected").iterdir())), 1)

    def test_refresh_leaves_the_file_alone_when_nothing_changed(self):
        self.add("T1", "kimi")
        path = self.root / "BOARD.md"
        os.utime(path, (1_000_000_000, 1_000_000_000))
        self.ok("refresh", clock="2026-11-22 12:07")
        self.assertEqual(path.stat().st_mtime, 1_000_000_000)
        self.ok("next", "--as", "kimi", clock="2026-11-22 12:08")
        self.assertNotEqual(path.stat().st_mtime, 1_000_000_000)

    def test_garbage_board_still_serves(self):
        self.add("T1", "kimi")
        (self.root / "BOARD.md").write_text("\x00 nothing useful", encoding="utf-8")
        self.assertIn("T1", self.ok("next", "--as", "kimi"))
        self.assertIn("<!-- inbox -->", self.board())

    def test_crlf_and_bom_board_is_read(self):
        text = self.board().replace("<!-- inbox -->\n- [ ] ", "<!-- inbox -->\n- [ ] hello")
        text = "﻿" + text.replace("\n", "\r\n")
        (self.root / "BOARD.md").write_bytes(text.encode("utf-8"))
        self.ok("refresh")
        self.assertIn("- [ ] hello", self.board())
        self.assertNotIn("was undone", self.board())

    def test_pipe_in_text_does_not_break_the_table(self):
        self.ok("add", "T1", "--app", "App 1", "--title", "a | b", "--for", "claude")
        self.assertIn("a / b", self.board())

    def test_ask_and_answer(self):
        self.ok("ask", "Pick a design", "--app", "App 1", "--unblocks", "T5")
        self.assertIn("| Q1 | App 1 | Pick a design | T5 |", self.board())
        self.ok("answer", "Q1", "design B")
        self.assertNotIn("| Q1 |", self.board())

    def test_done_rows_move_out_after_a_day(self):
        self.add("T1", "claude")
        self.ok("review", "T1", "merged")
        self.ok("refresh", clock="2026-11-23 12:01")
        self.assertNotIn("| T1 |", self.board())
        self.assertIn("| T1 |", (self.root / "_board" / "done.md").read_text(encoding="utf-8"))
        self.refused("add", "T1", "--app", "App 1", "--title", "again")


class Races(BoardCase):
    def test_eight_ais_three_tasks_fifty_rounds(self):
        names = ["gemini", "gemini2", "gemini3", "gemini4"] + [f"g{i}" for i in range(5, 9)]
        for n in names[4:]:
            self.ok("agent", n, "kind=gemini")
        for rnd in range(50 if os.environ.get("BOARD_LONG") else 5):
            ids = [f"R{rnd}a", f"R{rnd}b", f"R{rnd}c"]
            for i in ids:
                self.ok("add", i, "--app", "App 1", "--title", i, "--brief", "briefs/T1.md", "--for", "any-gemini")
            with ThreadPoolExecutor(len(names)) as ex:
                outs = list(ex.map(lambda n: self.run_board("next", "--as", n), names))
            self.assertTrue(all(c == 0 for c, _ in outs), outs)
            holders = {t["id"]: t["holder"] for t in self.state()["tasks"] if t["id"] in ids}
            self.assertEqual(sorted(holders), ids)
            self.assertEqual(len(set(holders.values())), 3, holders)
            for i, h in holders.items():
                self.ok("done", i, "--as", h)
                self.ok("review", i, "merged")
        self.assertEqual(self.run_board("audit")[0], 0)

    def test_killed_lock_holder_blocks_nobody(self):
        holder = subprocess.Popen([sys.executable, "-c", (
            "import sys,time,os; sys.path.insert(0, r'%s'); os.environ['BOARD_ROOT']=r'%s'\n"
            "import board\nwith board.locked():\n    print('held', flush=True); time.sleep(60)") % (HERE, self.root)],
            stdout=subprocess.PIPE, text=True, env=dict(os.environ, BOARD_ROOT=str(self.root)))
        self.assertEqual(holder.stdout.readline().strip(), "held")
        holder.kill()
        holder.wait()
        self.ok("refresh")

    @unittest.skipUnless(os.name == "nt", "Windows file-sharing rules")
    def test_a_read_waits_while_another_program_holds_the_state(self):
        # SDT-OPS-010: in CI one of eight racing AIs crashed with PermissionError reading state.json while another
        # swapped it in. Here a real second process opens state.json with no sharing for a second (as a swap, an
        # editor or an antivirus scan does for a moment); board.py must wait for it, not crash.
        hold = (
            "import ctypes, sys, time\nfrom ctypes import wintypes\n"
            "k = ctypes.WinDLL('kernel32', use_last_error=True)\n"
            "k.CreateFileW.restype = wintypes.HANDLE\n"
            "k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,"
            " wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]\n"
            "h = k.CreateFileW(sys.argv[1], 0x80000000, 0, None, 3, 0x80, None)\n"  # read access, share nothing
            "if h is None or h == wintypes.HANDLE(-1).value: raise SystemExit(ctypes.get_last_error())\n"
            "print('held', flush=True); time.sleep(1.0); k.CloseHandle(h)\n")
        state = self.root / "_board" / "state.json"
        holder = subprocess.Popen([sys.executable, "-c", hold, str(state)], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "held")
            with self.assertRaises(PermissionError):  # control: the file really is unreadable right now
                state.read_text(encoding="utf-8")
            code, out = self.run_board("show")
        finally:
            holder.wait(timeout=30)
            holder.stdout.close()
        self.assertEqual(code, 0, out)
        self.assertNotIn("Traceback", out)


class GitChecks(BoardCase):
    """done checks the branch is pushed and has a RESULT.md, in a real (local) git repository."""

    def g(self, cwd, *args):
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_done_needs_a_pushed_branch_with_result(self):
        self.git = True
        remote = self.root / "remote.git"
        self.g(self.root, "init", "-q", "--bare", "-b", "main", str(remote))
        seed = self.root / "seed"
        self.g(self.root, "clone", "-q", str(remote), str(seed))
        (seed / "a.txt").write_text("a", encoding="utf-8")
        self.g(seed, "add", ".")
        self.g(seed, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a")
        self.g(seed, "push", "-q", "origin", "HEAD:main")
        desk = self.root / "_desks" / "kimi" / "AI_KnowledgeBuilder"
        self.g(self.root, "clone", "-q", str(remote), str(desk))
        self.add("T1", "kimi")
        self.ok("next", "--as", "kimi")
        self.g(desk, "switch", "-q", "-c", "lane/kimi/T1", "origin/main")
        (desk / "x.txt").write_text("x", encoding="utf-8")
        self.g(desk, "add", ".")
        self.g(desk, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")
        self.assertIn("is not pushed", self.refused("done", "T1", "--as", "kimi"))
        self.g(desk, "push", "-q", "origin", "lane/kimi/T1")
        self.assertIn("no RESULT.md", self.refused("done", "T1", "--as", "kimi"))
        (desk / "RESULT.md").write_text("r", encoding="utf-8")
        self.g(desk, "add", ".")
        self.g(desk, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "r")
        self.g(desk, "push", "-q", "origin", "lane/kimi/T1")
        self.ok("done", "T1", "--as", "kimi")
        self.assertEqual(self.task("T1")["state"], "review")


class Rename(BoardCase):
    def test_default_team_is_claude_gemini_sonnet(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            env = dict(os.environ, BOARD_ROOT=tmp.name, BOARD_NOW=self.clock, PYTHONIOENCODING="utf-8")
            (Path(tmp.name) / "_board").mkdir()
            subprocess.run([sys.executable, str(BOARD_PY), "init"], env=env, capture_output=True, check=True)
            st = json.loads((Path(tmp.name) / "_board" / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(list(st["agents"]), ["claude", "gemini", "sonnet"])
        finally:
            tmp.cleanup()

    def setup_renamed(self):
        # gemini2 holds T1 (doing) and has T2 named for it; T3 is for any Gemini. Then the owner's rename, onto a
        # name an earlier, retired AI once had.
        self.ok("retire", "gemini")
        self.add("T1", "gemini2")
        self.add("T2", "gemini2")
        self.add("T3", "any-gemini")
        self.ok("next", "--as", "gemini2")
        self.place = list(self.state()["agents"]).index("gemini2")
        out = self.ok("rename", "gemini2", "gemini")
        self.assertIn("T1", out)
        self.assertIn("T2", out)

    def test_tasks_and_the_running_one_go_with_the_name(self):
        self.setup_renamed()
        st = self.state()
        self.assertNotIn("gemini2", st["agents"])
        self.assertEqual(list(st["agents"]).index("gemini"), self.place)  # same place in the table
        t1, t2 = self.task("T1"), self.task("T2")
        self.assertEqual((t1["holder"], t1["for"], t1["state"]), ("gemini", "gemini", "doing"))
        self.assertEqual(t1["branch"], "lane/gemini2/T1")  # a branch already made keeps its name
        self.assertEqual(t2["for"], "gemini")
        self.assertEqual(st["aliases"], {"gemini2": "gemini"})
        self.assertTrue(any(k.startswith("gemini@") for k in st["retired"]))  # the earlier gemini is kept
        self.assertIn("gemini2 is now called gemini", self.board())
        _, out = self.run_board("check")  # (it may still ask for more ready work for gemini: not a problem here)
        self.assertNotIn("gemini2", out)
        self.assertNotIn("not an AI", out)

    def test_old_name_still_works_and_is_told_the_new_one(self):
        self.setup_renamed()
        out = self.ok("note", "T1", "resume here: step 2", "--as", "gemini2")
        self.assertIn("is now called 'gemini'", out)
        self.assertEqual(self.task("T1")["note"], "resume here: step 2")
        self.ok("done", "T1", "--as", "gemini2")
        out = self.ok("next", "--as", "gemini2")
        self.assertIn("is now called 'gemini'", out)
        self.assertIn("lane/gemini/T2", out)  # the next task gets a branch with the new name
        self.assertEqual(self.task("T2")["holder"], "gemini")

    def test_desk_moves_only_between_tasks(self):
        self.setup_renamed()
        self.ok("agent", "gemini", "desk_next=_desks/gemini-new")
        self.assertEqual(self.state()["agents"]["gemini"]["desk"], "_desks/gemini2")
        out = self.ok("next", "--as", "gemini")  # still doing T1: no move yet
        self.assertNotIn("DESK HAS MOVED", out)
        self.assertEqual(self.state()["agents"]["gemini"]["desk"], "_desks/gemini2")
        self.ok("done", "T1", "--as", "gemini")
        out = self.ok("next", "--as", "gemini")
        self.assertIn("DESK HAS MOVED", out)
        self.assertIn("gemini-new", out)
        a = self.state()["agents"]["gemini"]
        self.assertEqual((a["desk"], a.get("desk_next")), ("_desks/gemini-new", None))
        self.assertNotIn("DESK HAS MOVED", self.ok("next", "--as", "gemini"))  # told once

    def test_refusals(self):
        self.setup_renamed()
        self.assertIn("lead", self.refused("rename", "claude", "boss"))
        self.assertIn("already", self.refused("rename", "gemini3", "gemini"))
        self.assertIn("cannot be a name", self.refused("rename", "gemini3", "claude"))
        self.assertIn("cannot be a name", self.refused("rename", "gemini3", "Gemini 3"))
        self.assertIn("no AI called", self.refused("rename", "nobody", "x"))
        self.refused("note", "T1", "x", "--as", "nobody")


class LeadHoldsSeveral(BoardCase):
    """Claude (the lead) may hold several tasks; letting go of one must not show it idle while it holds another
    (found 22 Nov: blocking VG-NLE-FIX-10 showed claude idle although it still held AW-MACH-003)."""

    def hold(self, *ids):
        for tid in ids:
            self.add(tid, "claude")
            self.ok("set", tid, "state=doing")

    def claude(self):
        return self.state()["agents"]["claude"]

    def test_blocking_one_shows_the_other(self):
        self.hold("T1", "T2")
        self.ok("set", "T2", "state=blocked", "note=paused by the owner")
        self.assertEqual((self.claude()["task"], self.claude()["state"]), ("T1", "working"))
        row = next(x for x in self.board().splitlines() if x.startswith("| **claude** |"))
        self.assertIn("| working | T1:", row)  # the "who is doing what" row names it

    def test_review_and_drop_show_the_other_then_idle(self):
        self.hold("T1", "T2")
        self.ok("review", "T2", "merged")
        self.assertEqual(self.claude()["task"], "T1")
        self.ok("drop", "T1")
        self.assertEqual((self.claude()["task"], self.claude()["state"]), (None, "idle"))

    def test_a_worker_still_goes_idle(self):
        self.add("T1", "sonnet")
        self.ok("next", "--as", "sonnet")
        self.ok("set", "T1", "state=blocked")
        self.assertEqual(self.state()["agents"]["sonnet"]["state"], "idle")


if __name__ == "__main__":
    unittest.main()
