"""Heartbeat lease tracking and safe stale-lease reaping (SDT-OPS-007).

Each active worker lease is persisted as an atomic JSON file under a runtime
directory (default ``_board/runner/.leases``). The stale-lease reaper reclaims
crashed or heartbeat-expired tasks safely through a caller-supplied reclaim
callback (which delegates to ``_board/board.py``) and NEVER touches ``owner``
tasks or ``merged`` / ``done`` / ``dropped`` / ``review`` tasks.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

SCHEMA_VERSION = "sdt.runner-lease/1"
DEFAULT_TTL_SECONDS = 1800  # 30 minutes (matches board.py QUIET window)
DEFAULT_SILENT_SECONDS = 3600  # 60 minutes (matches board.py SILENT window)
PROTECTED_STATES = frozenset({"done", "merged", "dropped", "review"})
REAPABLE_STATES = frozenset({"doing", "paused"})

_SAFE_ID_RE = re.compile(r"[^A-Za-z0-9._-]+")
_TASK_AREA_RE = re.compile(r"^[A-Z]+-([A-Z]+)-\d+")


class LeaseOwnershipError(RuntimeError):
    """Raised when an agent attempts to heartbeat or release another agent's lease."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def format_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = value.strip()
    if not raw:
        return None
    # Support both ISO-8601 UTC and board.py "%Y-%m-%d %H:%M" timestamps.
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{time.monotonic_ns()}.tmp")
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    tmp.write_text(text, encoding="utf-8", newline="\n")
    for _ in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05)
    tmp.unlink(missing_ok=True)
    raise PermissionError(f"Could not atomically write lease file {path.name}")


def _read_json_retry(path: Path, tries: int = 40, wait: float = 0.02) -> dict[str, Any] | None:
    for attempt in range(tries):
        try:
            if not path.exists():
                return None
            return json.loads(path.read_text(encoding="utf-8"))
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(wait)
        except json.JSONDecodeError:
            return None
    return None


def is_pid_alive(pid: int) -> bool:
    """Best-effort local OS check for whether ``pid`` is still running."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == STILL_ACTIVE
            return False
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def is_owner_task(task: dict[str, Any]) -> bool:
    """Return True if a task belongs to the human owner and must never be touched."""
    if task.get("for") == "owner" or task.get("holder") == "owner":
        return True
    tid = str(task.get("id") or "")
    match = _TASK_AREA_RE.match(tid)
    return bool(match and match.group(1) == "OWN")


def is_protected_task(task: dict[str, Any], done_ids: set[str] | None = None) -> tuple[bool, str]:
    """Return (True, reason) if a task must never be reaped or modified."""
    tid = str(task.get("id") or "")
    if is_owner_task(task):
        return True, "owner task (protected)"
    state = str(task.get("state") or "").lower()
    if state in PROTECTED_STATES:
        return True, f"state={state} (protected)"
    if done_ids and tid in done_ids:
        return True, "already in done/merged archive (protected)"
    if state not in REAPABLE_STATES:
        return True, f"state={state} (not held)"
    return False, ""


@dataclass
class LeaseRecord:
    task_id: str
    agent: str
    pid: int
    started_at: str
    heartbeat_at: str
    ttl_seconds: int = DEFAULT_TTL_SECONDS
    branch: str | None = None
    intention: str | None = None
    status: str = "active"
    resume_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    schema: str = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LeaseRecord:
        return cls(
            task_id=str(data["task_id"]),
            agent=str(data["agent"]),
            pid=int(data.get("pid", 0)),
            started_at=str(data["started_at"]),
            heartbeat_at=str(data["heartbeat_at"]),
            ttl_seconds=int(data.get("ttl_seconds", DEFAULT_TTL_SECONDS)),
            branch=data.get("branch"),
            intention=data.get("intention"),
            status=str(data.get("status", "active")),
            resume_at=data.get("resume_at"),
            metadata=dict(data.get("metadata") or {}),
            schema=str(data.get("schema", SCHEMA_VERSION)),
        )


@dataclass
class ReapedLease:
    task_id: str
    previous_holder: str
    reason: str
    reclaimed_on_board: bool


@dataclass
class SkippedLease:
    task_id: str
    reason: str


@dataclass
class ReapReport:
    checked_at: str
    dry_run: bool
    reclaimed: list[ReapedLease] = field(default_factory=list)
    skipped: list[SkippedLease] = field(default_factory=list)
    cleaned_orphans: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "checked_at": self.checked_at,
            "dry_run": self.dry_run,
            "reclaimed": [asdict(r) for r in self.reclaimed],
            "skipped": [asdict(s) for s in self.skipped],
            "cleaned_orphans": list(self.cleaned_orphans),
        }


class LeaseStore:
    """File-backed heartbeat lease store (one JSON file per leased task)."""

    def __init__(self, leases_dir: Path, default_ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self.leases_dir = Path(leases_dir)
        self.default_ttl_seconds = max(1, int(default_ttl_seconds))

    def lease_path(self, task_id: str) -> Path:
        safe = _SAFE_ID_RE.sub("_", task_id.strip())
        if not safe:
            raise ValueError("task_id must be non-empty")
        return self.leases_dir / f"{safe}.lease.json"

    def acquire(
        self,
        task_id: str,
        agent: str,
        *,
        pid: int | None = None,
        ttl_seconds: int | None = None,
        branch: str | None = None,
        intention: str | None = None,
        resume_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> LeaseRecord:
        if agent == "owner":
            raise LeaseOwnershipError("Runner never acquires leases for 'owner'")
        ts = format_iso(now or utc_now())
        record = LeaseRecord(
            task_id=task_id,
            agent=agent,
            pid=os.getpid() if pid is None else int(pid),
            started_at=ts,
            heartbeat_at=ts,
            ttl_seconds=max(1, int(ttl_seconds or self.default_ttl_seconds)),
            branch=branch,
            intention=intention,
            status="active",
            resume_at=format_iso(resume_at) if resume_at else None,
            metadata=dict(metadata or {}),
        )
        _atomic_write_json(self.lease_path(task_id), record.to_dict())
        return record

    def get(self, task_id: str) -> LeaseRecord | None:
        data = _read_json_retry(self.lease_path(task_id))
        if not data:
            return None
        try:
            return LeaseRecord.from_dict(data)
        except (KeyError, TypeError, ValueError):
            return None

    def heartbeat(
        self,
        task_id: str,
        agent: str,
        *,
        now: datetime | None = None,
        status: str | None = None,
        intention: str | None = None,
        resume_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> LeaseRecord:
        existing = self.get(task_id)
        if existing is None:
            return self.acquire(
                task_id,
                agent,
                intention=intention,
                resume_at=resume_at,
                metadata=metadata,
                now=now,
            )
        if existing.agent != agent:
            raise LeaseOwnershipError(
                f"Lease for {task_id} is held by {existing.agent}, not {agent}"
            )
        existing.heartbeat_at = format_iso(now or utc_now())
        if status is not None:
            existing.status = status
        if intention is not None:
            existing.intention = intention
        if resume_at is not None:
            existing.resume_at = format_iso(resume_at)
        if metadata:
            existing.metadata.update(metadata)
        _atomic_write_json(self.lease_path(task_id), existing.to_dict())
        return existing

    def release(self, task_id: str, *, agent: str | None = None, force: bool = False) -> bool:
        path = self.lease_path(task_id)
        if not path.exists():
            return False
        if agent is not None and not force:
            existing = self.get(task_id)
            if existing is not None and existing.agent != agent:
                raise LeaseOwnershipError(
                    f"Lease for {task_id} is held by {existing.agent}, not {agent}"
                )
        path.unlink(missing_ok=True)
        return True

    def list_leases(self) -> list[LeaseRecord]:
        if not self.leases_dir.is_dir():
            return []
        records: list[LeaseRecord] = []
        for path in sorted(self.leases_dir.glob("*.lease.json")):
            data = _read_json_retry(path)
            if not data:
                continue
            try:
                records.append(LeaseRecord.from_dict(data))
            except (KeyError, TypeError, ValueError):
                continue
        return records

    def is_stale(
        self,
        record: LeaseRecord,
        *,
        now: datetime | None = None,
        check_pid: bool = False,
        pid_alive_fn: Callable[[int], bool] | None = None,
    ) -> tuple[bool, str]:
        current = (now or utc_now()).astimezone(timezone.utc)
        hb = parse_iso(record.heartbeat_at)
        if hb is None:
            return True, "malformed heartbeat timestamp"

        effective_hb = hb
        if record.status == "paused" and record.resume_at:
            resume_dt = parse_iso(record.resume_at)
            if resume_dt is not None:
                if current < resume_dt:
                    return False, f"paused until {record.resume_at}"
                # Give the waking agent a full TTL grace period after resume_at before reaping.
                if resume_dt > effective_hb:
                    effective_hb = resume_dt

        age_s = (current - effective_hb).total_seconds()
        if age_s > record.ttl_seconds:
            return True, f"heartbeat expired ({int(age_s)}s > {record.ttl_seconds}s TTL)"

        if check_pid and record.pid > 0 and record.status == "active":
            alive_check = pid_alive_fn or is_pid_alive
            if not alive_check(record.pid):
                return True, f"worker pid {record.pid} is no longer running"

        return False, "healthy"


def _pause_window_active(agent_info: dict[str, Any], now: datetime) -> bool:
    """Return True if board agent metadata declares a future pause_until HH:MM UTC."""
    if agent_info.get("state") != "paused":
        return False
    pause_until = str(agent_info.get("pause_until") or "").strip()
    if not re.fullmatch(r"\d{1,2}:\d{2}", pause_until):
        return False
    h, m = map(int, pause_until.split(":"))
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return False
    stop_at = parse_iso(agent_info.get("stop_at")) or now
    end = stop_at.replace(hour=h, minute=m, second=0, microsecond=0)
    if end <= stop_at:
        end += timedelta(days=1)
    return now < end


def reap_stale_leases(
    state: dict[str, Any],
    lease_store: LeaseStore,
    *,
    now: datetime | None = None,
    silent_seconds: int = DEFAULT_SILENT_SECONDS,
    check_pid: bool = False,
    pid_alive_fn: Callable[[int], bool] | None = None,
    dry_run: bool = False,
    reclaim_fn: Callable[[dict[str, Any], str], None] | None = None,
) -> ReapReport:
    """Inspect active leases and board state; safely reclaim crashed or expired tasks.

    Safety invariants:
    - Never touches ``owner`` tasks (``for == 'owner'``, ``holder == 'owner'``, or ``*-OWN-*``).
    - Never touches ``merged``, ``done``, ``dropped``, or ``review`` tasks.
    - Cleans up orphaned lease files pointing to already-finished or unheld tasks
      without altering board state.
    """
    current = (now or utc_now()).astimezone(timezone.utc)
    report = ReapReport(checked_at=format_iso(current), dry_run=dry_run)

    tasks_by_id: dict[str, dict[str, Any]] = {
        str(t["id"]): t for t in state.get("tasks", []) if t.get("id")
    }
    done_ids: set[str] = {
        str(d["id"]) for d in state.get("done", []) if d.get("id")
    }
    agents: dict[str, dict[str, Any]] = state.get("agents", {})
    leases_by_task: dict[str, LeaseRecord] = {
        rec.task_id: rec for rec in lease_store.list_leases()
    }

    # 1. Clean up orphaned lease files (task finished, merged, missing, or no longer held).
    for tid, rec in list(leases_by_task.items()):
        task = tasks_by_id.get(tid)
        if task is None or tid in done_ids:
            if not dry_run:
                lease_store.release(tid, force=True)
            report.cleaned_orphans.append(tid)
            continue
        protected, reason = is_protected_task(task, done_ids)
        if protected:
            # Never touch the board task; only clean a stale lease file if the task is finished.
            if str(task.get("state") or "").lower() in PROTECTED_STATES and not dry_run:
                lease_store.release(tid, force=True)
                report.cleaned_orphans.append(tid)
            else:
                report.skipped.append(SkippedLease(task_id=tid, reason=reason))
            continue

    # 2. Evaluate all tasks currently listed on the board.
    for task in state.get("tasks", []):
        tid = str(task.get("id") or "")
        if not tid:
            continue

        protected, reason = is_protected_task(task, done_ids)
        if protected:
            if task.get("holder") or tid in leases_by_task or is_owner_task(task):
                report.skipped.append(SkippedLease(task_id=tid, reason=reason))
            continue

        holder = str(task.get("holder") or "")
        if not holder:
            report.skipped.append(SkippedLease(task_id=tid, reason="no holder recorded"))
            continue

        agent_info = agents.get(holder, {})
        rec = leases_by_task.get(tid)
        stale = False
        stale_reason = ""

        if rec is not None:
            stale, stale_reason = lease_store.is_stale(
                rec, now=current, check_pid=check_pid, pid_alive_fn=pid_alive_fn
            )
            if not stale:
                report.skipped.append(SkippedLease(task_id=tid, reason=stale_reason))
                continue
        else:
            # No lease file on disk: respect active pause window, otherwise fall back to board silent window.
            if task.get("state") == "paused" and _pause_window_active(agent_info, current):
                report.skipped.append(
                    SkippedLease(task_id=tid, reason="active quota pause window")
                )
                continue
            seen_dt = parse_iso(agent_info.get("seen")) or parse_iso(agent_info.get("since"))
            if seen_dt is None:
                report.skipped.append(
                    SkippedLease(task_id=tid, reason="no lease file and no seen timestamp")
                )
                continue
            quiet_s = (current - seen_dt).total_seconds()
            if quiet_s <= silent_seconds:
                report.skipped.append(
                    SkippedLease(
                        task_id=tid,
                        reason=f"within silent window ({int(quiet_s)}s <= {silent_seconds}s)",
                    )
                )
                continue
            stale = True
            stale_reason = f"no heartbeat file and silent for {int(quiet_s)}s (> {silent_seconds}s)"

        if stale:
            reclaimed_on_board = False
            if not dry_run:
                if reclaim_fn is not None:
                    reclaim_fn(task, stale_reason)
                    reclaimed_on_board = True
                if rec is not None:
                    lease_store.release(tid, force=True)
            report.reclaimed.append(
                ReapedLease(
                    task_id=tid,
                    previous_holder=holder,
                    reason=stale_reason,
                    reclaimed_on_board=reclaimed_on_board,
                )
            )

    return report
