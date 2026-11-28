# Task Brief — `SDT-OPS-007`: Always-On Builder Runner

- **Task ID:** `SDT-OPS-007`
- **Milestone:** `SDT-M1`
- **Assigned Agent:** `claude`
- **Prerequisite:** `SDT-OPS-001` and `SDT-RES-003` merged
- **Allowed `touches`:** `_board/runner/`, `_board/lessons/`, `docs/runbooks/always-on-workforce.md`

---

## Goal
Keep the builder agents working across the 5-hour usage resets without anyone typing "continue", as designed in [13 §4.1](../13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md), reusing the `ai_world` resume loop.

## Steps
1. Write the runner prompt in `_board/runner/resume.md`: read `TASKS.md` (`IMPLEMENTATION` and `RUNNER` lines), stop if either is `OFF`; otherwise continue the claimed task from its `resume here` note, or take `board.py next`.
2. Add the runbook: how the owner starts it (`/loop 30m` with that prompt in a dedicated Claude Code window), how long a loop job lives (7 days), how to restart it, and how to stop it.
3. Create `_board/lessons/<agent>.md` for `claude`, `gemini`, `sonnet`, seeded with the traps from `ai_world` (`AI_World/APP_PLAN.md` §10.2). Each agent reads its file when claiming a task.
4. Define the night-shift task kinds (research, tests, evals, docs, asset bakes) and make the runner skip others between 01:00 and 06:00.
5. On claim, the runner writes a one-line **intention** to the board note before starting (F-07).

## Verification ("Done when")
- A simulated pause (mark the agent `paused`, then resume) continues from the last ticked step.
- With `RUNNER: OFF`, the next firing stops without doing work.
- During the night window, a `WLD` task is skipped and a `RES` task is taken.
- The owner runs the runbook once and notes the result on the board.
