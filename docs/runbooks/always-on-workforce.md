# Runbook — Always-On Builder Workforce (`SDT-OPS-007`)

- **Task:** `SDT-OPS-007` (`SDT-M1`)
- **Design:** [13 — The Always-On, Self-Improving Agent Workforce](../plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md) (§2–§4) · [RES-003 CLI Bridges](../research/RES-003-cli-bridges.md) · `AGENTS.md` R0, R4, R7, R16, R21, R22
- **Code:** `_board/runner/` (`runner.py`, `leases.py`, `backoff.py`, `lessons.py`, `resume.md`), `_board/lessons/`

---

## 1. Architecture Overview

The Always-On Builder Workforce keeps `claude` (Opus lead), `gemini` (Antigravity worker), and `sonnet` (Sonnet/Haiku worker) progressing safely across 5-hour usage resets without manual babysitting:

| Component | Path | Responsibility |
|---|---|---|
| **Supervisor Loop** | `_board/runner/runner.py` | Dry-runnable orchestrator (`--once`, `--dry-run`, `--agent`, `--max-parallel`) that reads `_board/state.json`, executes all mutations through `_board/board.py`, enforces R0/R7/R22, writes one-line intentions (F-07), and enforces night-shift rules. |
| **Lease Heartbeats & Reaper** | `_board/runner/leases.py` | Writes atomic per-task heartbeat files (30-min default TTL) and reaps crashed/expired worker leases safely without ever touching `owner` tasks or `merged` / `done` / `review` tasks. |
| **Quota / 429 Backoff** | `_board/runner/backoff.py` | Parses Claude CLI `rate_limit_event` (`status="rejected"`, `resetsAt`, `five_hour` — verified live in `SDT-RES-003`) and HTTP `Retry-After` headers; switches lanes (`claude -> gemini -> sonnet`) or sleeps cleanly until reset without tight-loop hammering. |
| **Cross-Agent Lessons** | `_board/runner/lessons.py`, `_board/lessons/` | Records short factual lessons after failure, retry, review fix, or merge in `_board/lessons/entries.jsonl` (`sdt.lesson/1`, deduplicated by `(task_id, slug)`), plus seeded per-agent guides (`claude.md`, `gemini.md`, `sonnet.md`). |
| **Resume Prompt** | `_board/runner/resume.md` | Prompt template for a dedicated owner Claude Code `/loop 30m` session. |

---

## 2. Pre-Flight Checklist (Owner Only — R22)

Before enabling the always-on runner:

1. **Owner workstation only (R22):** Subscription CLIs (`claude`, `agy`) are strictly for owner use on the owner's machine. Never run the builder runner in public/visitor mode (`--visitor-mode` and `SDT_PUBLIC_MODE=1` are rejected automatically).
2. **Board clean:** Run `python _board/board.py check` and verify `check: fine`.
3. **Switches verified:** Check lines 7 and 11 of `TASKS.md`:
   - `IMPLEMENTATION: ON (...)`
   - `RUNNER: ON` (flip from `OFF` to `ON` only when ready to start unattended cycles).
4. **Dry-run preview:** Confirm the supervisor sees the expected queue without mutating board state:

```powershell
# Stay in uppercase C:\... on Windows PowerShell (R17)
.venv\Scripts\python.exe -m _board.runner.runner --once --dry-run --json
```

---

## 3. Starting the `/loop 30m` Resume Runner (Claude Code)

1. Open a dedicated Claude Code window in the repository root (`C:\...`).
2. Paste or load the prompt from `_board/runner/resume.md`.
3. Schedule the recurring loop inside Claude Code:

```text
/loop 30m Follow _board/runner/resume.md for agent claude. Stop immediately if IMPLEMENTATION or RUNNER is OFF in TASKS.md or if BOARD.md Inbox has '- [ ] stopped all'.
```

### Loop Lifetime & Restarting

- **7-day lifetime:** Claude Code `/loop` jobs automatically expire after **7 days** (or when the Claude Code window is closed or restarted).
- **Restarting cleanly:** Open a fresh dedicated Claude Code window, run `python -m _board.runner.runner --once --dry-run` to confirm any crashed leases are visible, and re-register `/loop 30m` with `_board/runner/resume.md`. Because every step checkpoints via `board.py note <ID> "resume here: ..."`, restarting loses at most one step.

---

## 4. Running the Python Supervisor CLI Directly

Useful for scripted health checks, stale-lease inspection, or local supervised cycles:

```powershell
# 1. Inspect queue, switches, and stale leases without touching _board/state.json:
.venv\Scripts\python.exe -m _board.runner.runner --once --dry-run

# 2. Restrict to one lane (e.g. sonnet) with structured JSON output:
.venv\Scripts\python.exe -m _board.runner.runner --once --dry-run --agent sonnet --json

# 3. Allow up to 2 disjoint parallel lanes in one cycle:
.venv\Scripts\python.exe -m _board.runner.runner --once --dry-run --max-parallel 2

# 4. Verify R22 owner-only gate blocks visitor/public mode:
.venv\Scripts\python.exe -m _board.runner.runner --once --dry-run --visitor-mode
```

---

## 5. Stopping the Workforce Immediately

Use **either** stop switch — the runner checks both at the very start of every cycle before touching any task or spawning any agent:

1. **Primary switch (`TASKS.md` line 11):** Change `RUNNER: ON` back to `RUNNER: OFF`.
2. **Board Inbox command (`BOARD.md`):** Add `- [ ] stopped all` inside `<!-- inbox --> ... <!-- /inbox -->`.
3. **Full implementation freeze (R0):** Change `IMPLEMENTATION: ON` to `IMPLEMENTATION: OFF` in `TASKS.md`.

In Claude Code, you can also cancel the active `/loop` job inside the dedicated window.

---

## 6. Night-Shift Policy (`01:00–06:00`)

Between `01:00` and `06:00` (configurable via `--night-start` / `--night-end`), the supervisor restricts unattended claims to low-risk areas:

- **Allowed overnight:** `RES` (research), `QA` (tests & audits), `GEN` (evals & datasets), `DOC` (docs), `BLD` / `IMG` (asset bakes), and tasks explicitly tagged `night-safe`.
- **Skipped until `06:00`:** `WLD`, `AVT`, `MOB`, `JRV`, `SIM`, `PRV`, `OPS`, `HUB`, `UI`, `DATA`, `REPO`.
- **Never auto-claimed (day or night):** `owner` tasks (`for: owner` or `SDT-OWN-*`). Merges still require `claude`'s review; deploys still require the owner.

---

## 7. Quota Backoff, Leases & Two-Strike Guardrails

- **Quota / 429 backoff (`backoff.py`):**
  - When Claude CLI emits `rate_limit_event` (`status="rejected"`, `resetsAt=<epoch>`) or HTTP `429` / `Retry-After`, the supervisor pauses the lane via `board.py pause --as <agent> --until <HH:MM>` and stores the exact wake timestamp plus a 5-second safety buffer.
  - Multi-lane runs switch cleanly along `claude -> gemini -> sonnet`.
  - When all configured lanes are backing off, the supervisor sleeps cleanly until the earliest `reset_at` (minimum 5-second floor, exponential fallback `60s -> 120s -> 240s -> 480s -> 900s` when no reset timestamp is supplied).
- **Lease heartbeats & reaper (`leases.py`):**
  - Active dispatches hold a heartbeat file (default TTL 30 minutes).
  - Expired heartbeats, exited worker PIDs (when `--check-pid` is enabled), or silent tasks older than 60 minutes without an active pause window are safely reclaimed back to `ready` via `board.py set <ID> state=ready`.
  - `owner` tasks and `done` / `merged` / `review` / `dropped` tasks are unconditionally protected.
- **Two-strike stop rule (R7):**
  - If the exact same `(command, error)` fails twice on a task, the runner stops retrying, records a deduplicated lesson in `_board/lessons/entries.jsonl`, releases the lease, and escalates via `board.py block`.

---

## 8. Cross-Agent Lessons & Weekly Maintenance

- Agents read `_board/lessons/<agent>.md` and recent matching rows in `_board/lessons/entries.jsonl` before editing code.
- Lessons are deduplicated by `(task_id, slug)` and validated against R16 privacy rules before writing.
- During Friday `/retro`, prune expired non-seed lessons (`LessonStore.prune()`, 180-day window, 200-entry cap) and verify with:

```powershell
.venv\Scripts\python.exe -m pytest _board/runner/tests -q -p no:cacheprovider
node scripts/privacy-scan.mjs _board/runner _board/lessons docs/runbooks/always-on-workforce.md
```
