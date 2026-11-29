# Result — `SDT-OPS-010`: Board Reads Survive a Concurrent Write on Windows

- **Agent:** `claude` (lead, Opus 5.5) · **Date:** 2026-11-29 · **Branch:** `task/SDT-OPS-010`
- **Found by:** the end-to-end re-check the owner asked for. CI on `main` at `76b9c67` failed in the board job.

## What failed

`test_board.Races.test_eight_ais_three_tasks_fifty_rounds` starts 8 AIs calling `board.py next` at once. One of
them crashed with `PermissionError` reading `_board/state.json`. On Windows a reader that opens the file while
another process swaps it in (`replace_text`, `os.replace`) is refused for a few milliseconds. `load_state()` only
handled bad JSON, and `resolve_name()` reads the state outside the lock, so the error became a traceback. The
earlier runs had passed by luck. The same thing can happen to real AIs that run the board at the same time, or
when an editor or antivirus holds the file for a moment.

The `ports: �` in that CI log is not a second bug. The runner wrote an em dash (`—`, the board's "none") in cp1252
and the log viewer showed it as `�`.

## What changed

| Path | What |
|---|---|
| `_board/board.py` | New `read_text_retry()`: on `PermissionError` it tries again every 50 ms for up to 10 s, then refuses with a message (exit 2) instead of a traceback. `load_state()` uses it. The header now records this second change from the `ai_world` copy |
| `_board/test_board.py` | `test_a_read_waits_while_another_program_holds_the_state` (Windows only, like CI's board job): a real second process opens `state.json` with no sharing for one second, a control read proves the file is really unreadable, then `board.py show` must succeed |
| `README.md`, `AGENTS.md`, `TASKS.md`, `CLAUDE.md`, `docs/plans/00` | Stale ranges: questions are `Q1`–`Q23` (not `Q1`–`Q10`/`Q14`), rules `R0`–`R26` (not `R22`); `CLAUDE.md` says `sonnet-worker.md` comes with `SDT-HUB-003` |

## Checks (real output)

```text
new test WITH the fix                       -> Ran 1 test ... OK
new test on main's board.py (control)       -> PermissionError: [Errno 13] ... state.json   FAILED (failures=1)
python -m unittest test_board test_config   -> see the commit's CI run (54 tests)
BOARD_LONG=1 ... test_board.Races           -> 50 rounds of 8 racing AIs
```

## Not changed

The owner's other project (`ai_world`) has the same `board.py` and the same race; it is outside this repo and was
not touched.
