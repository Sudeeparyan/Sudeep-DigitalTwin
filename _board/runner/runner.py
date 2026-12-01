#!/usr/bin/env python3
"""Always-On Builder Workforce supervisor loop (SDT-OPS-007).

Reads ``_board/state.json`` and coordinates builder lanes through ``_board/board.py``:
- Enforces ``IMPLEMENTATION: ON`` (R0), ``RUNNER: ON`` stop switch, and Inbox ``stopped all``.
- Enforces R22 owner-only subscription CLI gate (refuses visitor/public mode).
- Always skips ``owner`` tasks (``for == 'owner'`` or ``*-OWN-*``).
- Enforces night-shift task filtering (``01:00–06:00``: ``RES``, ``QA``, ``GEN``, ``DOC``, ``BLD``, ``IMG``).
- Reaps stale/crashed leases safely without touching ``owner`` or ``merged``/``done`` tasks.
- Handles quota / 429 / Claude CLI ``rate_limit_event`` via ``QuotaBackoffManager``
  (clean lane switch ``claude -> gemini -> sonnet`` or clean sleep until reset).
- Enforces R7 two-strike stop rule (escalates via ``board.py block`` after two identical failures).
- Writes one-line intention notes on claim (F-07) and records deduplicated lessons under ``_board/lessons/``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _board.runner.backoff import (  # noqa: E402
    DEFAULT_LANES,
    BackoffDecision,
    QuotaBackoffManager,
    QuotaSignal,
    parse_quota_signal,
    parse_timestamp,
)
from _board.runner.leases import (  # noqa: E402
    DEFAULT_SILENT_SECONDS,
    DEFAULT_TTL_SECONDS,
    LeaseStore,
    ReapReport,
    format_iso,
    is_owner_task,
    parse_iso,
    reap_stale_leases,
    utc_now,
)
from _board.runner.lessons import Lesson, LessonStore, normalize_slug  # noqa: E402

POOLS: dict[str, set[str]] = {
    "any-gemini": {"gemini"},
    "any-worker": {"gemini", "sonnet"},
}
NIGHT_SAFE_AREAS: frozenset[str] = frozenset({"RES", "QA", "GEN", "DOC", "BLD", "IMG"})
DEFAULT_NIGHT_START_HOUR = 1
DEFAULT_NIGHT_END_HOUR = 6
DEFAULT_INTERVAL_S = 300.0
MIN_INTERVAL_S = 5.0
TWO_STRIKE_LIMIT = 2

_TASK_AREA_RE = re.compile(r"^[A-Z]+-([A-Z]+)-\d+")
_IMPL_SWITCH_RE = re.compile(r"`?IMPLEMENTATION\s*:\s*(ON|OFF)\b", re.I)
_RUNNER_SWITCH_RE = re.compile(r"`?RUNNER\s*:\s*(ON|OFF)\b", re.I)
_INBOX_START = "<!-- inbox -->"
_INBOX_END = "<!-- /inbox -->"
_STOPPED_ALL_RE = re.compile(r"^\s*-\s*\[\s*\]\s*stopped\s+all\b", re.I | re.M)


class BoardCommandError(RuntimeError):
    """Raised when ``_board/board.py`` exits with a non-zero status code."""


@dataclass(frozen=True)
class SwitchStatus:
    implementation_on: bool
    runner_on: bool
    inbox_stopped_all: bool
    reason: str

    @property
    def can_run(self) -> bool:
        return self.implementation_on and self.runner_on and not self.inbox_stopped_all


def read_switches(tasks_md: Path, board_md: Path | None = None) -> SwitchStatus:
    """Read R0 ``IMPLEMENTATION`` and ``RUNNER`` switches from ``TASKS.md`` plus Inbox ``stopped all``."""
    if not tasks_md.is_file():
        return SwitchStatus(
            implementation_on=False,
            runner_on=False,
            inbox_stopped_all=False,
            reason=f"TASKS.md not found at {tasks_md.name}",
        )
    text = tasks_md.read_text(encoding="utf-8-sig")
    impl_match = _IMPL_SWITCH_RE.search(text)
    runner_match = _RUNNER_SWITCH_RE.search(text)
    impl_on = bool(impl_match and impl_match.group(1).upper() == "ON")
    runner_on = bool(runner_match and runner_match.group(1).upper() == "ON")

    inbox_stopped = False
    if board_md is not None and board_md.is_file():
        board_text = board_md.read_text(encoding="utf-8-sig")
        start = board_text.find(_INBOX_START)
        end = board_text.find(_INBOX_END)
        if 0 <= start < end:
            inbox_body = board_text[start + len(_INBOX_START) : end]
            inbox_stopped = bool(_STOPPED_ALL_RE.search(inbox_body))

    if not impl_on:
        reason = "IMPLEMENTATION is OFF in TASKS.md (R0)"
    elif not runner_on:
        reason = "RUNNER is OFF in TASKS.md (stop switch)"
    elif inbox_stopped:
        reason = "Inbox contains '- [ ] stopped all'"
    else:
        reason = "switches ON"
    return SwitchStatus(
        implementation_on=impl_on,
        runner_on=runner_on,
        inbox_stopped_all=inbox_stopped,
        reason=reason,
    )


def task_area(task_id: str) -> str:
    m = _TASK_AREA_RE.match(task_id.strip().upper())
    return m.group(1) if m else ""


def is_night_shift(
    now: datetime,
    *,
    start_hour: int = DEFAULT_NIGHT_START_HOUR,
    end_hour: int = DEFAULT_NIGHT_END_HOUR,
) -> bool:
    hour = now.hour
    if start_hour < end_hour:
        return start_hour <= hour < end_hour
    if start_hour > end_hour:
        return hour >= start_hour or hour < end_hour
    return False


def is_night_safe(task: dict[str, Any]) -> bool:
    area = task_area(str(task.get("id") or ""))
    if area in NIGHT_SAFE_AREAS:
        return True
    tags = {str(t).strip().lower() for t in (task.get("tags") or [])}
    return "night-safe" in tags


def touches_overlap(paths_a: Sequence[str], paths_b: Sequence[str]) -> bool:
    norm_a = [p.strip().replace("\\", "/").strip("/") for p in paths_a if p.strip()]
    norm_b = [p.strip().replace("\\", "/").strip("/") for p in paths_b if p.strip()]
    for x in norm_a:
        for y in norm_b:
            if x == y or x.startswith(y + "/") or y.startswith(x + "/"):
                return True
    return False


def _read_text_retry(path: Path, tries: int = 80, wait: float = 0.025) -> str:
    for attempt in range(tries):
        try:
            return path.read_text(encoding="utf-8-sig")
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(wait)
    raise AssertionError("unreachable")


class BoardClient:
    """Wrapper around ``_board/board.py`` so all board mutations respect locking and invariants."""

    def __init__(
        self,
        board_root: Path,
        *,
        board_py: Path | None = None,
        python_exe: str | None = None,
        no_git: bool = False,
    ) -> None:
        self.board_root = Path(board_root).resolve()
        self.board_py = Path(board_py) if board_py else (self.board_root / "_board" / "board.py")
        if not self.board_py.is_file():
            # Fallback to the workspace's own _board/board.py when BOARD_ROOT is an isolated temp dir.
            self.board_py = Path(__file__).resolve().parents[1] / "board.py"
        self.python_exe = python_exe or sys.executable
        self.no_git = no_git

    @property
    def state_path(self) -> Path:
        return self.board_root / "_board" / "state.json"

    @property
    def done_archive_path(self) -> Path:
        return self.board_root / "_board" / "done.md"

    def load_state(self) -> dict[str, Any]:
        if not self.state_path.is_file():
            raise FileNotFoundError(f"Board state not found at {self.state_path.name}")
        return json.loads(_read_text_retry(self.state_path))

    def archived_ids(self) -> set[str]:
        if not self.done_archive_path.is_file():
            return set()
        ids: set[str] = set()
        for line in self.done_archive_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("| "):
                parts = [p.strip() for p in line.split("|")]
                if len(parts) > 1 and parts[1] and parts[1] != "ID" and not set(parts[1]) <= {"-"}:
                    ids.add(parts[1])
        return ids

    def run(self, *args: str, now: datetime | None = None) -> str:
        env = dict(os.environ)
        env["BOARD_ROOT"] = str(self.board_root)
        env["PYTHONIOENCODING"] = "utf-8"
        if self.no_git:
            env["BOARD_NO_GIT"] = "1"
        if now is not None:
            env["BOARD_NOW"] = now.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")
        proc = subprocess.run(
            [self.python_exe, str(self.board_py), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=60,
        )
        output = (proc.stdout + proc.stderr).strip()
        if proc.returncode != 0:
            raise BoardCommandError(f"board.py {' '.join(args)} exited {proc.returncode}: {output}")
        return output

    def claim_next(self, agent: str, *, now: datetime | None = None) -> str:
        return self.run("next", "--as", agent, now=now)

    def claim_specific(self, task_id: str, agent: str, *, now: datetime | None = None) -> str:
        return self.run("set", task_id, f"for={agent}", "state=doing", now=now)

    def note(self, task_id: str, text: str, agent: str, *, now: datetime | None = None) -> str:
        return self.run("note", task_id, text, "--as", agent, now=now)

    def pause(
        self,
        agent: str,
        until_hhmm: str,
        text: str | None = None,
        *,
        now: datetime | None = None,
    ) -> str:
        args = ["pause", "--as", agent, "--until", until_hhmm]
        if text:
            args.append(text)
        return self.run(*args, now=now)

    def block(self, task_id: str, reason: str, agent: str, *, now: datetime | None = None) -> str:
        return self.run("block", task_id, reason, "--as", agent, now=now)

    def reclaim_stale(self, task_id: str, reason: str, *, now: datetime | None = None) -> str:
        note = f"reclaimed stale lease: {reason}"[:160]
        return self.run("set", task_id, "state=ready", f"note={note}", now=now)


class TwoStrikeTracker:
    """Enforces AGENTS.md R7: stop and escalate after two identical consecutive failures."""

    def __init__(self, state_path: Path | None = None, limit: int = TWO_STRIKE_LIMIT) -> None:
        self.state_path = Path(state_path) if state_path else None
        self.limit = max(2, int(limit))
        self._strikes: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if not self.state_path or not self.state_path.exists():
            return
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._strikes = {str(k): dict(v) for k, v in data.items() if isinstance(v, dict)}
        except (OSError, json.JSONDecodeError):
            self._strikes = {}

    def _save(self) -> None:
        if not self.state_path:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_name(f"{self.state_path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(self._strikes, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, self.state_path)

    @staticmethod
    def signature(command: str, error: str) -> str:
        norm = f"{' '.join(command.split()).lower()}||{' '.join(error.split()).lower()}"
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]

    def record_failure(self, task_id: str, command: str, error: str) -> int:
        key = task_id.strip().upper()
        sig = self.signature(command, error)
        prev = self._strikes.get(key)
        if prev and prev.get("signature") == sig:
            count = int(prev.get("count", 1)) + 1
        else:
            count = 1
        self._strikes[key] = {
            "signature": sig,
            "count": count,
            "command": command[:160],
            "error": error[:160],
        }
        self._save()
        return count

    def reset(self, task_id: str) -> None:
        key = task_id.strip().upper()
        if key in self._strikes:
            del self._strikes[key]
            self._save()

    def strikes_for(self, task_id: str) -> int:
        return int(self._strikes.get(task_id.strip().upper(), {}).get("count", 0))


@dataclass(frozen=True)
class DispatchContext:
    task_id: str
    title: str
    agent: str
    resumed: bool
    resume_step: str | None
    intention: str
    branch: str | None
    lessons: tuple[Lesson, ...]
    agent_lessons_md: str
    dry_run: bool


@dataclass(frozen=True)
class ExecutionResult:
    status: str  # "completed" | "checkpointed" | "quota_exhausted" | "failed" | "dry_run"
    summary: str
    command: str = ""
    error: str = ""
    raw_output: str = ""
    quota_signal: QuotaSignal | None = None
    lesson_slug: str | None = None
    lesson_rule: str | None = None


@dataclass
class DispatchRecord:
    agent: str
    task_id: str
    action: str  # "planned" | "resumed" | "claimed" | "completed" | "checkpointed" | "quota_backoff" | "retry_pending" | "blocked_r7"
    intention: str
    resume_step: str | None = None
    detail: str = ""
    switched_to_lane: str | None = None


@dataclass
class CycleReport:
    timestamp: str
    dry_run: bool
    owner_mode: bool
    night_shift: bool
    halted: bool = False
    halt_reason: str = ""
    reap: ReapReport | None = None
    dispatches: list[DispatchRecord] = field(default_factory=list)
    skipped_owner: list[str] = field(default_factory=list)
    skipped_night_shift: list[str] = field(default_factory=list)
    backoff_decision: BackoffDecision | None = None
    sleep_seconds: float = 0.0
    wake_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "dry_run": self.dry_run,
            "owner_mode": self.owner_mode,
            "night_shift": self.night_shift,
            "halted": self.halted,
            "halt_reason": self.halt_reason,
            "reap": self.reap.to_dict() if self.reap else None,
            "dispatches": [asdict(d) for d in self.dispatches],
            "skipped_owner": list(self.skipped_owner),
            "skipped_night_shift": list(self.skipped_night_shift),
            "backoff_decision": asdict(self.backoff_decision) if self.backoff_decision else None,
            "sleep_seconds": self.sleep_seconds,
            "wake_at": self.wake_at,
        }


@dataclass
class RunnerConfig:
    board_root: Path
    tasks_md: Path | None = None
    board_md: Path | None = None
    runtime_dir: Path | None = None
    lessons_dir: Path | None = None
    agents: tuple[str, ...] = DEFAULT_LANES
    max_parallel: int = 1
    dry_run: bool = False
    owner_mode: bool = True
    lease_ttl_seconds: int = DEFAULT_TTL_SECONDS
    silent_seconds: int = DEFAULT_SILENT_SECONDS
    night_start_hour: int = DEFAULT_NIGHT_START_HOUR
    night_end_hour: int = DEFAULT_NIGHT_END_HOUR
    interval_seconds: float = DEFAULT_INTERVAL_S
    no_git: bool = False
    check_pid: bool = False

    def resolved_tasks_md(self) -> Path:
        return Path(self.tasks_md) if self.tasks_md else (self.board_root / "TASKS.md")

    def resolved_board_md(self) -> Path:
        return Path(self.board_md) if self.board_md else (self.board_root / "BOARD.md")

    def resolved_runtime_dir(self) -> Path:
        return Path(self.runtime_dir) if self.runtime_dir else (self.board_root / "_board" / "runner" / ".runtime")

    def resolved_lessons_dir(self) -> Path:
        return Path(self.lessons_dir) if self.lessons_dir else (self.board_root / "_board" / "lessons")


def _default_dry_executor(ctx: DispatchContext) -> ExecutionResult:
    return ExecutionResult(
        status="dry_run" if ctx.dry_run else "checkpointed",
        summary=(
            f"dry-run planned {ctx.task_id} for {ctx.agent}"
            if ctx.dry_run
            else f"resume here: claimed {ctx.task_id} ({ctx.intention}); ready for agent step"
        ),
    )


def _task_finished(state: dict[str, Any], tid: str, archived: set[str]) -> bool:
    if tid in archived or any(d.get("id") == tid for d in state.get("done", [])):
        return True
    return any(t.get("id") == tid and t.get("state") in ("done", "dropped") for t in state.get("tasks", []))


def _task_held(state: dict[str, Any], agent_info: dict[str, Any], task: dict[str, Any], now: datetime) -> bool:
    holds = state.get("holds") or {}
    kind = agent_info.get("kind")
    for tag in task.get("tags") or []:
        until = parse_iso(holds.get(f"{kind}:{tag}"))
        if until is not None and now < until:
            return True
    return False


def _agent_can_take(agent_name: str, agent_info: dict[str, Any], task: dict[str, Any]) -> bool:
    who = task.get("for")
    if who == agent_name:
        return True
    return bool(who in POOLS and agent_info.get("kind") in POOLS[who])


def build_intention(task: dict[str, Any], agent: str, *, resumed: bool = False) -> str:
    tid = task.get("id", "UNKNOWN")
    title = " ".join(str(task.get("title") or "").split())[:90]
    verb = "resume" if resumed else "execute"
    return f"intention: {agent} will {verb} {tid} ({title}) and run required verification"


class WorkforceSupervisor:
    """Always-On Builder Workforce supervisor."""

    def __init__(
        self,
        config: RunnerConfig,
        *,
        board: BoardClient | None = None,
        leases: LeaseStore | None = None,
        backoff: QuotaBackoffManager | None = None,
        lessons: LessonStore | None = None,
        strikes: TwoStrikeTracker | None = None,
        executor: Callable[[DispatchContext], ExecutionResult] | None = None,
        pid_alive_fn: Callable[[int], bool] | None = None,
    ) -> None:
        self.config = config
        runtime_dir = config.resolved_runtime_dir()
        self.board = board or BoardClient(config.board_root, no_git=config.no_git)
        self.leases = leases or LeaseStore(
            runtime_dir / "leases", default_ttl_seconds=config.lease_ttl_seconds
        )
        self.backoff = backoff or QuotaBackoffManager(
            lanes=config.agents or DEFAULT_LANES,
            state_path=None if config.dry_run else (runtime_dir / "backoff.json"),
        )
        self.lessons = lessons or LessonStore(config.resolved_lessons_dir())
        self.strikes = strikes or TwoStrikeTracker(
            state_path=None if config.dry_run else (runtime_dir / "strikes.json")
        )
        self.executor = executor or _default_dry_executor
        self.pid_alive_fn = pid_alive_fn

    def _select_task_for_agent(
        self,
        state: dict[str, Any],
        agent_name: str,
        *,
        now: datetime,
        night_mode: bool,
        archived: set[str],
        busy_touches: list[list[str]],
        claimed_ids: set[str],
        skipped_owner: list[str],
        skipped_night: list[str],
    ) -> tuple[dict[str, Any] | None, bool, bool]:
        """Return ``(task, is_resume, is_top_ready)`` for ``agent_name``."""
        agents = state.get("agents") or {}
        agent_info = agents.get(agent_name)
        if not agent_info:
            return None, False, False

        # 1. Resume existing doing/paused task held by this agent first.
        for task in state.get("tasks", []):
            tid = str(task.get("id") or "")
            if is_owner_task(task):
                continue
            if task.get("holder") == agent_name and task.get("state") in ("doing", "paused"):
                if tid in claimed_ids:
                    continue
                if night_mode and not is_night_safe(task):
                    if tid not in skipped_night:
                        skipped_night.append(tid)
                    return None, False, False
                if _task_held(state, agent_info, task, now):
                    return None, False, False
                return task, True, True

        # 2. Pick next eligible ready task in priority order.
        first_eligible_seen = False
        for task in state.get("tasks", []):
            tid = str(task.get("id") or "")
            if tid in claimed_ids:
                continue
            if is_owner_task(task):
                if task.get("state") == "ready" and tid not in skipped_owner:
                    skipped_owner.append(tid)
                continue
            if task.get("state") != "ready":
                continue
            if not _agent_can_take(agent_name, agent_info, task):
                continue
            if not all(_task_finished(state, n, archived) for n in (task.get("needs") or [])):
                continue
            if _task_held(state, agent_info, task, now):
                continue

            is_top = not first_eligible_seen
            first_eligible_seen = True

            if night_mode and not is_night_safe(task):
                if tid not in skipped_night:
                    skipped_night.append(tid)
                continue

            t_touches = list(task.get("touches") or [])
            if any(touches_overlap(t_touches, existing) for existing in busy_touches):
                continue

            return task, False, is_top

        return None, False, False

    def run_once(self, *, now: datetime | None = None) -> CycleReport:
        current = (now or utc_now()).astimezone(timezone.utc)
        night_mode = is_night_shift(
            current,
            start_hour=self.config.night_start_hour,
            end_hour=self.config.night_end_hour,
        )
        report = CycleReport(
            timestamp=format_iso(current),
            dry_run=self.config.dry_run,
            owner_mode=self.config.owner_mode,
            night_shift=night_mode,
        )

        # Gate 1: R0 IMPLEMENTATION + RUNNER stop switch + Inbox "stopped all".
        switches = read_switches(
            self.config.resolved_tasks_md(), self.config.resolved_board_md()
        )
        if not switches.can_run:
            report.halted = True
            report.halt_reason = switches.reason
            return report

        # Gate 2: R22 owner-only subscription CLI boundary.
        if not self.config.owner_mode:
            report.halted = True
            report.halt_reason = "R22: builder CLIs are strictly owner-only (visitor/public mode refused)"
            return report

        # Load state snapshot via board interface.
        state = self.board.load_state()
        archived = self.board.archived_ids()

        # Reap stale/crashed leases safely before scheduling new work.
        reap_report = reap_stale_leases(
            state,
            self.leases,
            now=current,
            silent_seconds=self.config.silent_seconds,
            check_pid=self.config.check_pid,
            pid_alive_fn=self.pid_alive_fn,
            dry_run=self.config.dry_run,
            reclaim_fn=(
                None
                if self.config.dry_run
                else lambda task, reason: self.board.reclaim_stale(
                    str(task["id"]), reason, now=current
                )
            ),
        )
        report.reap = reap_report
        if reap_report.reclaimed and not self.config.dry_run:
            state = self.board.load_state()

        # Refresh backoff timers.
        self.backoff.refresh(now=current)

        known_agents = state.get("agents") or {}
        candidate_lanes = tuple(
            a for a in (self.config.agents or DEFAULT_LANES) if a in known_agents and a != "owner"
        )
        if not candidate_lanes:
            report.halted = True
            report.halt_reason = "no known builder agents configured on the board"
            return report

        # Check if all candidate lanes are currently backing off.
        initial_decision = self.backoff.next_decision(
            candidate_lanes=candidate_lanes, now=current
        )
        report.backoff_decision = initial_decision
        if initial_decision.action == "sleep":
            report.sleep_seconds = initial_decision.sleep_seconds
            report.wake_at = initial_decision.wake_at
            return report

        # Track touches of already-active tasks so parallel dispatches stay disjoint.
        busy_touches: list[list[str]] = [
            list(t.get("touches") or [])
            for t in state.get("tasks", [])
            if t.get("state") in ("doing", "paused") and t.get("touches")
        ]
        claimed_ids: set[str] = set()
        max_parallel = max(1, int(self.config.max_parallel))
        dispatched_count = 0

        # Evaluate candidate lanes in priority order, switching cleanly past backed-off lanes.
        for lane in candidate_lanes:
            if dispatched_count >= max_parallel:
                break
            if not self.backoff.is_available(lane, now=current):
                continue

            task, is_resume, is_top_ready = self._select_task_for_agent(
                state,
                lane,
                now=current,
                night_mode=night_mode,
                archived=archived,
                busy_touches=busy_touches,
                claimed_ids=claimed_ids,
                skipped_owner=report.skipped_owner,
                skipped_night=report.skipped_night_shift,
            )
            if task is None:
                continue

            tid = str(task["id"])
            claimed_ids.add(tid)
            if task.get("touches"):
                busy_touches.append(list(task["touches"]))

            resume_step = str(task.get("note") or "") if is_resume else None
            intention = build_intention(task, lane, resumed=is_resume)
            agent_lessons = tuple(self.lessons.read_for_agent(lane, limit=15))
            agent_lessons_md = self.lessons.read_agent_markdown(lane)

            ctx = DispatchContext(
                task_id=tid,
                title=str(task.get("title") or ""),
                agent=lane,
                resumed=is_resume,
                resume_step=resume_step,
                intention=intention,
                branch=task.get("branch"),
                lessons=agent_lessons,
                agent_lessons_md=agent_lessons_md,
                dry_run=self.config.dry_run,
            )

            if self.config.dry_run:
                report.dispatches.append(
                    DispatchRecord(
                        agent=lane,
                        task_id=tid,
                        action="planned",
                        intention=intention,
                        resume_step=resume_step,
                        detail="resumed from paused/doing" if is_resume else "eligible ready task",
                    )
                )
                dispatched_count += 1
                continue

            # Claim or resume through board.py interface.
            if is_resume or is_top_ready:
                self.board.claim_next(lane, now=current)
            else:
                self.board.claim_specific(tid, lane, now=current)

            # Write one-line intention on new claim (F-07); preserve resume note when resuming.
            if not is_resume:
                self.board.note(tid, intention, lane, now=current)

            # Acquire / refresh heartbeat lease.
            self.leases.acquire(
                tid,
                lane,
                ttl_seconds=self.config.lease_ttl_seconds,
                branch=task.get("branch"),
                intention=intention,
                metadata={"resume_step": resume_step} if resume_step else None,
                now=current,
            )

            result = self.executor(ctx)
            dispatched_count += 1

            if result.status == "completed":
                self.backoff.record_success(lane)
                self.strikes.reset(tid)
                self.leases.release(tid, agent=lane)
                self.lessons.record(
                    task_id=tid,
                    slug=result.lesson_slug or normalize_slug(f"{lane}-completed"),
                    agent=lane,
                    event="merge",
                    summary=result.summary or f"Completed {tid}",
                    rule=result.lesson_rule or "Keep checkpoint notes concise and verify before merge.",
                    tags=[task_area(tid).lower() or "ops"],
                    now=current,
                )
                report.dispatches.append(
                    DispatchRecord(
                        agent=lane,
                        task_id=tid,
                        action="completed",
                        intention=intention,
                        resume_step=resume_step,
                        detail=result.summary,
                    )
                )
            elif result.status == "checkpointed":
                self.backoff.record_success(lane)
                note_text = result.summary if "resume here" in result.summary.lower() else f"resume here: {result.summary}"
                self.board.note(tid, note_text, lane, now=current)
                self.leases.heartbeat(tid, lane, now=current, metadata={"last_step": note_text})
                report.dispatches.append(
                    DispatchRecord(
                        agent=lane,
                        task_id=tid,
                        action="resumed" if is_resume else "checkpointed",
                        intention=intention,
                        resume_step=resume_step,
                        detail=note_text,
                    )
                )
            elif result.status == "quota_exhausted":
                sig = result.quota_signal or parse_quota_signal(result.raw_output or result.error, now=current)
                if sig is None or not sig.is_rate_limited:
                    sig = QuotaSignal(is_rate_limited=True, status_code=429, reason=result.error or "quota exhausted")
                lane_state = self.backoff.record_quota_hit(lane, sig, now=current)
                reset_dt = parse_timestamp(lane_state.reset_at, now=current)
                until_hhmm = reset_dt.strftime("%H:%M") if reset_dt else current.strftime("%H:%M")
                pause_note = (
                    resume_step
                    if resume_step and "resume here" in resume_step.lower()
                    else f"resume here: quota backoff until {until_hhmm} UTC ({sig.reason})"
                )
                self.board.pause(lane, until_hhmm, pause_note, now=current)
                self.leases.heartbeat(
                    tid,
                    lane,
                    now=current,
                    status="paused",
                    resume_at=reset_dt,
                    metadata={"quota_reason": sig.reason},
                )
                decision = self.backoff.next_decision(
                    current_lane=lane, candidate_lanes=candidate_lanes, now=current
                )
                report.backoff_decision = decision
                if decision.action == "sleep":
                    report.sleep_seconds = decision.sleep_seconds
                    report.wake_at = decision.wake_at
                report.dispatches.append(
                    DispatchRecord(
                        agent=lane,
                        task_id=tid,
                        action="quota_backoff",
                        intention=intention,
                        resume_step=resume_step,
                        detail=f"paused until {until_hhmm} UTC; {decision.reason}",
                        switched_to_lane=decision.lane if decision.action == "switch_lane" else None,
                    )
                )
                # Allow switching cleanly to another ready lane in the same cycle if capacity allows.
                if decision.action == "switch_lane" and dispatched_count >= max_parallel:
                    # Do not count a paused/quota-rejected dispatch against active parallel capacity.
                    dispatched_count -= 1
            elif result.status == "failed":
                cmd = result.command or "worker-step"
                err = result.error or result.summary or "unknown error"
                strikes = self.strikes.record_failure(tid, cmd, err)
                slug = result.lesson_slug or normalize_slug(f"{cmd}-{err[:36]}")
                self.lessons.record(
                    task_id=tid,
                    slug=slug,
                    agent=lane,
                    event="failure" if strikes >= self.strikes.limit else "retry",
                    summary=f"{cmd} failed (strike {strikes}): {err}"[:220],
                    rule=result.lesson_rule or f"Inspect failure before re-running {cmd} (R7).",
                    tags=[task_area(tid).lower() or "ops", "r7"],
                    now=current,
                )
                if strikes >= self.strikes.limit:
                    block_reason = f"R7 two-strike stop: {cmd} failed twice with: {err}"[:160]
                    self.board.block(tid, block_reason, lane, now=current)
                    self.leases.release(tid, agent=lane)
                    report.dispatches.append(
                        DispatchRecord(
                            agent=lane,
                            task_id=tid,
                            action="blocked_r7",
                            intention=intention,
                            resume_step=resume_step,
                            detail=block_reason,
                        )
                    )
                else:
                    self.board.note(tid, f"resume here: retry after strike 1 ({err[:100]})", lane, now=current)
                    self.leases.heartbeat(tid, lane, now=current, metadata={"strike": strikes})
                    report.dispatches.append(
                        DispatchRecord(
                            agent=lane,
                            task_id=tid,
                            action="retry_pending",
                            intention=intention,
                            resume_step=resume_step,
                            detail=f"strike {strikes}/{self.strikes.limit}: {err[:120]}",
                        )
                    )

            # Refresh state snapshot for next lane in this cycle.
            state = self.board.load_state()

        # If nothing ran and all lanes are now backing off, record clean sleep.
        if not report.dispatches and report.sleep_seconds == 0.0:
            decision = self.backoff.next_decision(candidate_lanes=candidate_lanes, now=current)
            report.backoff_decision = decision
            if decision.action == "sleep":
                report.sleep_seconds = decision.sleep_seconds
                report.wake_at = decision.wake_at

        return report

    def run_forever(
        self,
        *,
        sleep_fn: Callable[[float], None] = time.sleep,
        now_fn: Callable[[], datetime] = utc_now,
        max_cycles: int | None = None,
    ) -> list[CycleReport]:
        reports: list[CycleReport] = []
        cycles = 0
        while max_cycles is None or cycles < max_cycles:
            report = self.run_once(now=now_fn())
            reports.append(report)
            cycles += 1
            if report.halted:
                break
            if max_cycles is not None and cycles >= max_cycles:
                break
            wait_s = max(MIN_INTERVAL_S, self.config.interval_seconds, report.sleep_seconds)
            sleep_fn(wait_s)
        return reports


def _format_human_report(report: CycleReport) -> str:
    lines = [
        f"runner cycle @ {report.timestamp} (dry_run={report.dry_run}, "
        f"owner_mode={report.owner_mode}, night_shift={report.night_shift})"
    ]
    if report.halted:
        lines.append(f"  HALTED: {report.halt_reason}")
        return "\n".join(lines)
    if report.reap:
        lines.append(
            f"  leases: reclaimed={len(report.reap.reclaimed)}, "
            f"skipped={len(report.reap.skipped)}, orphans_cleaned={len(report.reap.cleaned_orphans)}"
        )
    if report.skipped_owner:
        lines.append(f"  skipped owner tasks: {', '.join(report.skipped_owner)}")
    if report.skipped_night_shift:
        lines.append(f"  skipped night-shift tasks: {', '.join(report.skipped_night_shift)}")
    if report.dispatches:
        for d in report.dispatches:
            extra = f" -> switch={d.switched_to_lane}" if d.switched_to_lane else ""
            lines.append(f"  [{d.agent}] {d.action} {d.task_id}: {d.detail or d.intention}{extra}")
    elif report.sleep_seconds > 0:
        lines.append(
            f"  sleeping {int(report.sleep_seconds)}s until {report.wake_at} "
            f"({report.backoff_decision.reason if report.backoff_decision else 'backoff'})"
        )
    else:
        lines.append("  idle: no eligible builder tasks ready")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="runner.py",
        description="Always-On Builder Workforce supervisor loop (SDT-OPS-007).",
    )
    ap.add_argument("--once", action="store_true", help="Run one supervisor cycle and exit.")
    ap.add_argument("--dry-run", action="store_true", help="Plan actions without mutating board state.")
    ap.add_argument(
        "--agent",
        action="append",
        dest="agents",
        help="Target builder agent lane (repeatable; default: claude, gemini, sonnet).",
    )
    ap.add_argument("--max-parallel", type=int, default=1, help="Max builder lanes dispatched per cycle.")
    ap.add_argument("--board-root", type=Path, default=None, help="Repository root containing _board/.")
    ap.add_argument("--tasks-md", type=Path, default=None, help="Path to TASKS.md switch file.")
    ap.add_argument("--interval-s", type=float, default=DEFAULT_INTERVAL_S, help="Loop interval seconds.")
    ap.add_argument("--lease-ttl-s", type=int, default=DEFAULT_TTL_SECONDS, help="Lease heartbeat TTL seconds.")
    ap.add_argument("--silent-s", type=int, default=DEFAULT_SILENT_SECONDS, help="Silent threshold seconds.")
    ap.add_argument("--night-start", type=int, default=DEFAULT_NIGHT_START_HOUR, help="Night shift start hour (UTC).")
    ap.add_argument("--night-end", type=int, default=DEFAULT_NIGHT_END_HOUR, help="Night shift end hour (UTC).")
    ap.add_argument("--now", default=None, help="Optional UTC ISO-8601 timestamp override for simulation.")
    ap.add_argument("--no-git", action="store_true", help="Set BOARD_NO_GIT=1 when invoking board.py.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--owner-mode", action="store_true", help="Explicitly run in owner mode (R22).")
    mode.add_argument("--visitor-mode", action="store_true", help="Simulate visitor/public mode (refused by R22).")
    ap.add_argument("--json", action="store_true", dest="as_json", help="Print JSON summary.")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    args = build_arg_parser().parse_args(list(argv) if argv is not None else None)
    board_root = (
        args.board_root.resolve()
        if args.board_root
        else Path(os.environ.get("BOARD_ROOT") or Path(__file__).resolve().parents[2]).resolve()
    )
    owner_mode = not args.visitor_mode and os.environ.get("SDT_PUBLIC_MODE", "0") != "1"
    if args.owner_mode:
        owner_mode = True

    config = RunnerConfig(
        board_root=board_root,
        tasks_md=args.tasks_md,
        agents=tuple(args.agents) if args.agents else DEFAULT_LANES,
        max_parallel=max(1, args.max_parallel),
        dry_run=args.dry_run,
        owner_mode=owner_mode,
        lease_ttl_seconds=args.lease_ttl_s,
        silent_seconds=args.silent_s,
        night_start_hour=args.night_start,
        night_end_hour=args.night_end,
        interval_seconds=max(MIN_INTERVAL_S, args.interval_s),
        no_git=args.no_git,
    )
    supervisor = WorkforceSupervisor(config)
    now_dt = parse_timestamp(args.now) if args.now else None

    if args.once or args.dry_run:
        report = supervisor.run_once(now=now_dt)
        if args.as_json:
            print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        else:
            print(_format_human_report(report))
        return 0

    reports = supervisor.run_forever()
    if args.as_json:
        print(json.dumps([r.to_dict() for r in reports], indent=2, sort_keys=True))
    elif reports:
        print(_format_human_report(reports[-1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
