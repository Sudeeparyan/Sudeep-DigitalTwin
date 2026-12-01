# Result — `SDT-OPS-007`: Always-On Builder Workforce Runner, Leases, Backoff & Lessons Store

- **Task ID:** `SDT-OPS-007` · **Milestone:** `SDT-M1` · **Branch:** `task/SDT-OPS-007-w2`
- **Brief:** [SDT-OPS-007](../plans/briefs/SDT-OPS-007.md) · **Design:** [13 — The Always-On, Self-Improving Agent Workforce](../plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) (§2–§4) · [RES-003 CLI Bridges](../research/RES-003-cli-bridges.md) · `AGENTS.md` R0, R4, R7, R16, R17, R21, R22

---

## Done-When Summary

| Criterion | Result |
|---|---|
| Lease heartbeat & stale-lease reaper (`_board/runner/leases.py`) | Atomic per-task heartbeat files (`sdt.runner-lease/1`, 30-min default TTL), ownership enforcement (`LeaseOwnershipError`), active quota pause grace window (full TTL measured from `max(heartbeat_at, resume_at)`), crashed PID / expired TTL / silent-window reaping, and unconditional protection of `owner` tasks (`for == "owner"`, `SDT-OWN-*`) and `merged` / `done` / `review` / `dropped` tasks. |
| Quota / 429 backoff state machine (`_board/runner/backoff.py`) | Parses Claude CLI `rate_limit_event` (`status="rejected"`, `rateLimitType="five_hour"`, `resetsAt` epoch seconds — matching live `SDT-RES-003` capture), `result.api_error_status == 429`, `RESOURCE_EXHAUSTED`, and HTTP `Retry-After` (delta seconds, RFC-7231 HTTP-date, ISO-8601, `HH:MM` UTC); switches lanes cleanly (`claude -> gemini -> sonnet`) or sleeps cleanly until reset with exponential fallback (`60s -> 900s`) and minimum safety floor (zero tight-loop hammering). |
| Builder workforce supervisor (`_board/runner/runner.py`, `resume.md`) | Dry-runnable CLI (`--once`, `--dry-run`, `--agent`, `--max-parallel`, `--visitor-mode`, `--json`) interacting strictly through `_board/board.py`; enforces `IMPLEMENTATION: ON` (R0), `RUNNER: ON` stop switch, Inbox `- [ ] stopped all`, R22 owner-only gate, R7 two-strike stop rule (`board.py block`), F-07 one-line intention notes on claim, night-shift filtering (`01:00–06:00`: `RES`/`QA`/`GEN`/`DOC`/`BLD`/`IMG` allowed, `WLD` skipped), and disjoint `touches` scheduling. |
| Cross-agent lessons store (`_board/runner/lessons.py`, `_board/lessons/`) | Structured `entries.jsonl` (`sdt.lesson/1`) deduplicated by `(task_id, slug)` with occurrence counter, 180-day / 200-entry retention pruning (seed entries exempt), R16 privacy guard rejecting local paths / emails / API keys, seeded `README.md` + `claude.md` / `gemini.md` / `sonnet.md` + 5 permanent seed entries. |
| Runbook (`docs/runbooks/always-on-workforce.md`) | Documents `/loop 30m` setup with `_board/runner/resume.md`, 7-day loop lifetime, restart & stop switches, CLI usage, night shift, leases, backoff, R7/R22 guardrails, and weekly maintenance. |
| Automated pytest suite (`_board/runner/tests`) | **15 passed (100%)** in `10.16s` covering leases, reaper safety, live `SDT-RES-003` NDJSON parsing, lane switching, clean sleep, lessons dedupe/retention/privacy, stop switches, R22 refusal, night-shift filtering, quota pause/resume from last step, R7 two-strike stop, parallel disjoint `touches`, and CLI `--once --dry-run --json`. |
| Privacy scan (`R16`/`R21`) | `node scripts/privacy-scan.mjs _board/runner _board/lessons docs/runbooks/always-on-workforce.md docs/results/SDT-OPS-007.md`: **0 findings (PASS)**. |

---

## Deliverables Created

| Path | Summary |
|---|---|
| `_board/runner/__init__.py` | Public package exports for `leases`, `backoff`, and `lessons`. |
| `_board/runner/leases.py` | `LeaseRecord`, `LeaseStore`, `reap_stale_leases`, PID/TTL/pause-window checks, and owner/merged task protection. |
| `_board/runner/backoff.py` | `QuotaSignal`, `parse_quota_signal`, `parse_retry_after`, `QuotaBackoffManager`, lane switching, and persisted cooldown state. |
| `_board/runner/lessons.py` | `Lesson`, `LessonStore`, `(task_id, slug)` deduplication, retention pruning, and R16 privacy validation. |
| `_board/runner/runner.py` | `WorkforceSupervisor`, `BoardClient`, `TwoStrikeTracker`, `read_switches`, night-shift & `touches` filters, and CLI entrypoint. |
| `_board/runner/resume.md` | Dedicated Claude Code `/loop 30m` resume prompt checking `IMPLEMENTATION` / `RUNNER` / Inbox switches, night shift, lessons, and intention notes. |
| `_board/runner/tests/test_runner.py` | 15 unit & integration tests running against isolated temporary `BOARD_ROOT` workspaces initialized via real `_board/board.py`. |
| `_board/lessons/README.md` | Documents `sdt.lesson/1` schema, `(task_id, slug)` deduplication, retention policy, and privacy rules. |
| `_board/lessons/entries.jsonl` | Seeded cross-agent structured lessons (5 permanent `seed` records). |
| `_board/lessons/claude.md` | Seeded operational traps for `claude` (Opus lead). |
| `_board/lessons/gemini.md` | Seeded operational traps for `gemini` (Antigravity worker). |
| `_board/lessons/sonnet.md` | Seeded operational traps for `sonnet` (Sonnet/Haiku worker). |
| `docs/runbooks/always-on-workforce.md` | Operator runbook for starting, supervising, restarting, and stopping the always-on builder workforce. |
| `docs/results/SDT-OPS-007.md` | Task result report and verification evidence (this file). |

---

## Verification Evidence

### 1. Pytest Suite (`_board/runner/tests`)

```text
$ .venv/Scripts/python.exe -B -m pytest _board/runner/tests -v -p no:cacheprovider
_board/runner/tests/test_runner.py::test_lease_acquire_heartbeat_ownership_and_release PASSED [  6%]
_board/runner/tests/test_runner.py::test_reaper_reclaims_expired_and_crashed_pid_but_protects_owner_and_merged PASSED [ 13%]
_board/runner/tests/test_runner.py::test_reaper_respects_active_pause_window_and_dry_run PASSED [ 20%]
_board/runner/tests/test_runner.py::test_parse_live_claude_cli_rate_limit_event_ndjson PASSED [ 26%]
_board/runner/tests/test_runner.py::test_parse_retry_after_formats PASSED [ 33%]
_board/runner/tests/test_runner.py::test_backoff_lane_switching_and_clean_sleep_no_tight_loop PASSED [ 40%]
_board/runner/tests/test_runner.py::test_lessons_deduplication_retention_and_privacy PASSED [ 46%]
_board/runner/tests/test_runner.py::test_runner_halts_on_runner_off_impl_off_inbox_stopped_all_and_r22 PASSED [ 53%]
_board/runner/tests/test_runner.py::test_runner_skips_owner_tasks_and_enforces_night_shift_window PASSED [ 60%]
_board/runner/tests/test_runner.py::test_runner_quota_pause_lane_switch_and_resume_from_last_step PASSED [ 66%]
_board/runner/tests/test_runner.py::test_runner_r7_two_strike_stop_blocks_task_and_deduplicates_lesson PASSED [ 73%]
_board/runner/tests/test_runner.py::test_runner_max_parallel_and_disjoint_touches PASSED [ 80%]
_board/runner/tests/test_runner.py::test_runner_reaps_crashed_lease_and_cli_dry_run_once_json PASSED [ 86%]
_board/runner/tests/test_runner.py::test_runner_run_forever_sleeps_cleanly_when_all_lanes_backing_off PASSED [ 93%]
_board/runner/tests/test_runner.py::test_seeded_repo_lessons_store_loads_cleanly PASSED [100%]

15 passed in 10.16s
```

### 2. Live CLI Dry-Run Smoke Check (Against Repo `TASKS.md` with `RUNNER: OFF`)

```text
$ .venv/Scripts/python.exe -B -m _board.runner.runner --once --dry-run --json
{
  "backoff_decision": null,
  "dispatches": [],
  "dry_run": true,
  "halt_reason": "RUNNER is OFF in TASKS.md (stop switch)",
  "halted": true,
  "night_shift": false,
  "owner_mode": true,
  "reap": null,
  "skipped_night_shift": [],
  "skipped_owner": [],
  "sleep_seconds": 0.0,
  "timestamp": "2026-12-01T22:54:25Z",
  "wake_at": null
}
```

### 3. Privacy Scan (`R16`/`R21`)

```text
$ node scripts/privacy-scan.mjs _board/runner _board/lessons docs/runbooks/always-on-workforce.md docs/results/SDT-OPS-007.md
privacy-scan: PASS, 14 file(s) scanned in _board/runner, _board/lessons, docs/runbooks/always-on-workforce.md, docs/results/SDT-OPS-007.md, 0 findings, 0 allowlisted.
```
