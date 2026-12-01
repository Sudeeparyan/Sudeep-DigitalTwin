"""Comprehensive unit & integration tests for the Always-On Builder Workforce runner (SDT-OPS-007)."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from _board.runner.backoff import (
    QuotaBackoffManager,
    QuotaSignal,
    parse_quota_signal,
    parse_retry_after,
)
from _board.runner.leases import (
    LeaseOwnershipError,
    LeaseStore,
    reap_stale_leases,
)
from _board.runner.lessons import LessonPrivacyError, LessonStore, normalize_slug
from _board.runner.runner import (
    BoardClient,
    DispatchContext,
    ExecutionResult,
    RunnerConfig,
    WorkforceSupervisor,
    main as runner_main,
    read_switches,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
BOARD_CONFIG_SRC = REPO_ROOT / "_board" / "config.json"


def _utc(year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)


def _init_temp_workspace(
    tmp_path: Path,
    *,
    impl_on: bool = True,
    runner_on: bool = True,
    inbox_text: str = "- [ ] ",
    now: datetime | None = None,
) -> tuple[Path, BoardClient]:
    """Create an isolated temporary BOARD_ROOT initialized via real _board/board.py."""
    board_dir = tmp_path / "_board"
    board_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(BOARD_CONFIG_SRC, board_dir / "config.json")

    lessons_dir = board_dir / "lessons"
    lessons_dir.mkdir(parents=True, exist_ok=True)
    (lessons_dir / "claude.md").write_text("# Seeded claude lessons\n- Use capital C:\\.\n", encoding="utf-8")
    (lessons_dir / "gemini.md").write_text("# Seeded gemini lessons\n- Robot assets only.\n", encoding="utf-8")
    (lessons_dir / "sonnet.md").write_text("# Seeded sonnet lessons\n- Check 3 viewports.\n", encoding="utf-8")

    tasks_md = tmp_path / "TASKS.md"
    tasks_md.write_text(
        f"# TASKS\n\n`IMPLEMENTATION: {'ON' if impl_on else 'OFF'}`\n\n`RUNNER: {'ON' if runner_on else 'OFF'}`\n",
        encoding="utf-8",
    )

    client = BoardClient(tmp_path, no_git=True)
    init_time = now or _utc(2026, 12, 1, 12, 0)
    client.run("init", now=init_time)

    if inbox_text != "- [ ] ":
        board_md = tmp_path / "BOARD.md"
        text = board_md.read_text(encoding="utf-8")
        text = text.replace("<!-- inbox -->\n- [ ] \n<!-- /inbox -->", f"<!-- inbox -->\n{inbox_text}\n<!-- /inbox -->")
        board_md.write_text(text, encoding="utf-8")

    return tmp_path, client


# ---------------------------------------------------------------------------
# 1. Lease heartbeat & stale-lease reaper tests
# ---------------------------------------------------------------------------


def test_lease_acquire_heartbeat_ownership_and_release(tmp_path: Path) -> None:
    store = LeaseStore(tmp_path / "leases", default_ttl_seconds=600)
    t0 = _utc(2026, 12, 1, 10, 0)
    rec = store.acquire("SDT-OPS-011", "claude", pid=4242, intention="intention: run check", now=t0)
    assert rec.task_id == "SDT-OPS-011"
    assert rec.agent == "claude"
    assert rec.ttl_seconds == 600

    # Healthy within TTL
    stale, reason = store.is_stale(rec, now=t0 + timedelta(minutes=5))
    assert not stale
    assert reason == "healthy"

    # Another agent cannot heartbeat or release without force
    with pytest.raises(LeaseOwnershipError):
        store.heartbeat("SDT-OPS-011", "sonnet", now=t0 + timedelta(minutes=5))
    with pytest.raises(LeaseOwnershipError):
        store.release("SDT-OPS-011", agent="sonnet")

    # Owner cannot have runner leases acquired
    with pytest.raises(LeaseOwnershipError):
        store.acquire("SDT-OWN-001", "owner", now=t0)

    # Holder refreshes heartbeat
    updated = store.heartbeat("SDT-OPS-011", "claude", now=t0 + timedelta(minutes=8), metadata={"step": 2})
    assert updated.metadata["step"] == 2
    assert not store.is_stale(updated, now=t0 + timedelta(minutes=15))[0]

    assert store.release("SDT-OPS-011", agent="claude") is True
    assert store.get("SDT-OPS-011") is None


def test_reaper_reclaims_expired_and_crashed_pid_but_protects_owner_and_merged(tmp_path: Path) -> None:
    store = LeaseStore(tmp_path / "leases", default_ttl_seconds=1800)
    t0 = _utc(2026, 12, 1, 10, 0)
    t_now = _utc(2026, 12, 1, 10, 45)  # 45m later (> 30m TTL)

    # Expired heartbeat lease
    store.acquire("SDT-QA-010", "sonnet", pid=1001, now=t0)
    # Fresh heartbeat, but dead PID
    store.acquire("SDT-RES-012", "gemini", pid=2002, now=t_now - timedelta(minutes=2))
    # Healthy active lease
    store.acquire("SDT-OPS-015", "claude", pid=3003, now=t_now - timedelta(minutes=2))
    # Orphaned lease pointing to a merged/done task
    store.acquire("SDT-OPS-001", "claude", pid=9999, now=t0)

    state = {
        "agents": {
            "claude": {"kind": "lead", "state": "working", "seen": "2026-12-01 10:43"},
            "gemini": {"kind": "gemini", "state": "working", "seen": "2026-12-01 10:43"},
            "sonnet": {"kind": "sonnet", "state": "working", "seen": "2026-12-01 10:00"},
        },
        "tasks": [
            {"id": "SDT-QA-010", "for": "sonnet", "holder": "sonnet", "state": "doing"},
            {"id": "SDT-RES-012", "for": "gemini", "holder": "gemini", "state": "doing"},
            {"id": "SDT-OPS-015", "for": "claude", "holder": "claude", "state": "doing"},
            {"id": "SDT-OWN-001", "for": "owner", "holder": None, "state": "ready"},
            {"id": "SDT-OWN-009", "for": "owner", "holder": "owner", "state": "doing"},
            {"id": "SDT-WLD-001", "for": "claude", "holder": None, "state": "merged"},
            {"id": "SDT-DATA-001", "for": "sonnet", "holder": None, "state": "review"},
        ],
        "done": [
            {"id": "SDT-OPS-001", "title": "Board", "by": "claude", "finished": "2026-12-01 09:00", "result": "merged"}
        ],
    }

    reclaimed_ids: list[str] = []
    report = reap_stale_leases(
        state,
        store,
        now=t_now,
        check_pid=True,
        pid_alive_fn=lambda pid: pid == 3003,
        dry_run=False,
        reclaim_fn=lambda task, _reason: reclaimed_ids.append(task["id"]),
    )

    assert sorted(reclaimed_ids) == ["SDT-QA-010", "SDT-RES-012"]
    assert {r.task_id for r in report.reclaimed} == {"SDT-QA-010", "SDT-RES-012"}
    assert "SDT-OPS-001" in report.cleaned_orphans
    assert store.get("SDT-OPS-001") is None
    assert store.get("SDT-QA-010") is None
    assert store.get("SDT-RES-012") is None
    # Healthy lease untouched
    assert store.get("SDT-OPS-015") is not None
    # Owner & merged/review tasks never reclaimed
    assert "SDT-OWN-001" not in reclaimed_ids
    assert "SDT-OWN-009" not in reclaimed_ids
    assert "SDT-WLD-001" not in reclaimed_ids
    assert "SDT-DATA-001" not in reclaimed_ids


def test_reaper_respects_active_pause_window_and_dry_run(tmp_path: Path) -> None:
    store = LeaseStore(tmp_path / "leases", default_ttl_seconds=600)
    t0 = _utc(2026, 12, 1, 10, 0)
    resume_at = _utc(2026, 12, 1, 14, 0)

    store.acquire("SDT-OPS-020", "claude", pid=111, now=t0)
    store.heartbeat("SDT-OPS-020", "claude", status="paused", resume_at=resume_at, now=t0)

    state = {
        "agents": {"claude": {"kind": "lead", "state": "paused", "pause_until": "14:00", "stop_at": "2026-12-01 10:00"}},
        "tasks": [{"id": "SDT-OPS-020", "for": "claude", "holder": "claude", "state": "paused"}],
        "done": [],
    }

    # Before resume_at -> protected even though heartbeat is 2 hours old
    report_before = reap_stale_leases(state, store, now=_utc(2026, 12, 1, 12, 0), dry_run=False)
    assert report_before.reclaimed == []
    assert store.get("SDT-OPS-020") is not None

    # After resume_at with dry_run=True -> reported as reclaimable without deleting lease
    report_dry = reap_stale_leases(state, store, now=_utc(2026, 12, 1, 14, 15), dry_run=True)
    assert [r.task_id for r in report_dry.reclaimed] == ["SDT-OPS-020"]
    assert report_dry.reclaimed[0].reclaimed_on_board is False
    assert store.get("SDT-OPS-020") is not None


# ---------------------------------------------------------------------------
# 2. Quota / 429 backoff state machine tests (SDT-RES-003 protocol)
# ---------------------------------------------------------------------------


def test_parse_live_claude_cli_rate_limit_event_ndjson() -> None:
    """Matches exact live rejected NDJSON shape captured in SDT-RES-003."""
    now = _utc(2026, 12, 1, 11, 0)
    resets_epoch = int((now + timedelta(hours=1, minutes=30)).timestamp())
    ndjson = "\n".join(
        [
            json.dumps({"type": "system", "subtype": "init", "apiKeySource": "none", "tools": []}),
            json.dumps(
                {
                    "type": "rate_limit_event",
                    "rate_limit_info": {
                        "status": "rejected",
                        "resetsAt": resets_epoch,
                        "rateLimitType": "five_hour",
                        "unifiedWindows": {
                            "five_hour": {"utilization": 1.02, "resetsAt": resets_epoch, "status": "rejected"},
                            "seven_day": {"utilization": 0.13, "resetsAt": resets_epoch + 86400, "status": "allowed"},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": True,
                    "api_error_status": 429,
                    "result": "You've hit your 5-hour limit",
                }
            ),
        ]
    )

    sig = parse_quota_signal(ndjson, now=now)
    assert sig is not None
    assert sig.is_rate_limited is True
    assert sig.window == "five_hour"
    assert sig.utilization == pytest.approx(1.02)
    assert sig.resets_at == datetime.fromtimestamp(resets_epoch, tz=timezone.utc)
    assert sig.status_code == 429


def test_parse_retry_after_formats() -> None:
    now = _utc(2026, 12, 1, 12, 0)

    dt_sec, secs = parse_retry_after("120", now=now)
    assert secs == pytest.approx(120.0)
    assert dt_sec == _utc(2026, 12, 1, 12, 2)

    dt_http, secs_http = parse_retry_after("Tue, 01 Dec 2026 12:15:00 GMT", now=now)
    assert dt_http == _utc(2026, 12, 1, 12, 15)
    assert secs_http == pytest.approx(900.0)

    sig = parse_quota_signal("HTTP 429 RESOURCE_EXHAUSTED", headers={"Retry-After": "90"}, status_code=429, now=now)
    assert sig is not None
    assert sig.is_rate_limited is True
    assert sig.resets_at == _utc(2026, 12, 1, 12, 1, 30)


def test_backoff_lane_switching_and_clean_sleep_no_tight_loop(tmp_path: Path) -> None:
    now = _utc(2026, 12, 1, 12, 0)
    mgr = QuotaBackoffManager(
        state_path=tmp_path / "backoff.json",
        base_backoff_s=60.0,
        min_sleep_s=5.0,
        reset_buffer_s=5.0,
    )

    # 1. claude hits five_hour quota -> switches cleanly to gemini
    claude_reset = now + timedelta(minutes=30)
    mgr.record_quota_hit("claude", QuotaSignal(True, resets_at=claude_reset, window="five_hour", reason="5h limit"), now=now)
    dec1 = mgr.next_decision(current_lane="claude", now=now)
    assert dec1.action == "switch_lane"
    assert dec1.lane == "gemini"
    assert dec1.sleep_seconds == 0.0

    # 2. gemini hits Retry-After 600s -> switches cleanly to sonnet
    mgr.record_quota_hit("gemini", QuotaSignal(True, retry_after_s=600.0, reason="429"), now=now)
    dec2 = mgr.next_decision(current_lane="gemini", now=now)
    assert dec2.action == "switch_lane"
    assert dec2.lane == "sonnet"

    # 3. sonnet hits 429 with NO timestamp -> exponential 60s fallback; all lanes exhausted -> clean sleep
    mgr.record_quota_hit("sonnet", QuotaSignal(True, reason="429 no header"), now=now)
    dec3 = mgr.next_decision(current_lane="sonnet", now=now)
    assert dec3.action == "sleep"
    assert dec3.lane is None
    assert dec3.sleep_seconds == pytest.approx(60.0)  # sonnet resets earliest (60s < 605s < 1805s)

    # 4. Persistence across restarts keeps cooldown intact
    reloaded = QuotaBackoffManager(state_path=tmp_path / "backoff.json")
    assert not reloaded.is_available("claude", now=now + timedelta(minutes=10))
    assert reloaded.is_available("sonnet", now=now + timedelta(seconds=65))

    # 5. Past resetsAt timestamp never causes a 0-second tight loop
    stale_sig = QuotaSignal(True, resets_at=now - timedelta(minutes=5), reason="skewed clock")
    reloaded.record_quota_hit("sonnet", stale_sig, now=now + timedelta(seconds=65))
    dec4 = reloaded.next_decision(candidate_lanes=("sonnet",), now=now + timedelta(seconds=65))
    assert dec4.action == "sleep"
    assert dec4.sleep_seconds >= 60.0


# ---------------------------------------------------------------------------
# 3. Cross-agent lessons store tests
# ---------------------------------------------------------------------------


def test_lessons_deduplication_retention_and_privacy(tmp_path: Path) -> None:
    store = LessonStore(tmp_path / "lessons")
    t0 = _utc(2026, 12, 1, 10, 0)

    # Seed entry
    seed_entry, created_seed = store.record(
        task_id="SEED-WIN-001",
        slug="capital-drive-letter",
        agent="all",
        event="seed",
        summary="Lowercase drive letters break Vite proxy.",
        rule="Always run Vite from uppercase C:\\.",
        tags=["windows", "vite"],
        now=t0 - timedelta(days=400),
    )
    assert created_seed is True
    assert seed_entry.occurrences == 1

    # Record failure lesson twice with different casing -> deduplicated by (task_id, slug)
    l1, created1 = store.record(
        task_id="sdt-ops-007",
        slug="Pytest Cache Lock!",
        agent="claude",
        event="retry",
        summary="Pytest cache conflicted across parallel runs.",
        rule="Pass -p no:cacheprovider in CI.",
        tags=["pytest"],
        now=t0,
    )
    l2, created2 = store.record(
        task_id="SDT-OPS-007",
        slug="pytest-cache-lock",
        agent="claude",
        event="failure",
        summary="Pytest cache conflicted twice across parallel runs.",
        rule="Pass -p no:cacheprovider in CI.",
        tags=["windows"],
        now=t0 + timedelta(minutes=5),
    )
    assert created1 is True
    assert created2 is False
    assert l1.dedupe_key == l2.dedupe_key == ("SDT-OPS-007", "pytest-cache-lock")
    assert l2.occurrences == 2
    assert l2.tags == ["pytest", "windows"]
    assert len(store.load_all()) == 2

    # Agent query includes own + shared ("all")
    claude_lessons = store.read_for_agent("claude")
    assert {l.task_id for l in claude_lessons} == {"SEED-WIN-001", "SDT-OPS-007"}
    gemini_lessons = store.read_for_agent("gemini")
    assert {l.task_id for l in gemini_lessons} == {"SEED-WIN-001"}

    # Prune drops old regular entries (>180 days) but preserves seed entries
    store.record(
        task_id="SDT-OLD-001",
        slug="ancient-failure",
        agent="sonnet",
        event="failure",
        summary="Old failure.",
        rule="Old rule.",
        now=t0 - timedelta(days=250),
    )
    removed = store.prune(now=t0, max_age_days=180)
    assert removed == 1
    remaining_ids = {l.task_id for l in store.load_all()}
    assert remaining_ids == {"SEED-WIN-001", "SDT-OPS-007"}

    # Privacy guard blocks local Windows user paths and emails
    with pytest.raises(LessonPrivacyError):
        store.record(
            task_id="SDT-OPS-007",
            slug="bad-path",
            agent="claude",
            event="failure",
            summary="Failed in C:\\" + "Users\\alice\\Desktop\\repo",
            rule="Never leak local paths.",
            now=t0,
        )
    with pytest.raises(LessonPrivacyError):
        store.record(
            task_id="SDT-OPS-007",
            slug="bad-email",
            agent="claude",
            event="failure",
            summary="Contact admin" + "@example.org for access.",
            rule="Never store emails.",
            now=t0,
        )
    assert normalize_slug("  Hello, World!! 123 ") == "hello-world-123"


# ---------------------------------------------------------------------------
# 4. Workforce supervisor integration tests
# ---------------------------------------------------------------------------


def test_runner_halts_on_runner_off_impl_off_inbox_stopped_all_and_r22(tmp_path: Path) -> None:
    now = _utc(2026, 12, 1, 14, 0)

    # (a) RUNNER: OFF
    root_a, client_a = _init_temp_workspace(tmp_path / "a", impl_on=True, runner_on=False, now=now)
    client_a.run("add", "SDT-OPS-011", "--app", "SDT", "--title", "Runner smoke", "--for", "claude", now=now)
    called = []
    sup_a = WorkforceSupervisor(
        RunnerConfig(board_root=root_a, no_git=True),
        executor=lambda ctx: called.append(ctx) or ExecutionResult("completed", "done"),
    )
    rep_a = sup_a.run_once(now=now)
    assert rep_a.halted is True
    assert "RUNNER is OFF" in rep_a.halt_reason
    assert called == []
    assert client_a.load_state()["tasks"][0]["state"] == "ready"

    # (b) IMPLEMENTATION: OFF
    root_b, _ = _init_temp_workspace(tmp_path / "b", impl_on=False, runner_on=True, now=now)
    rep_b = WorkforceSupervisor(RunnerConfig(board_root=root_b, no_git=True)).run_once(now=now)
    assert rep_b.halted is True
    assert "IMPLEMENTATION is OFF" in rep_b.halt_reason

    # (c) Inbox "- [ ] stopped all"
    root_c, _ = _init_temp_workspace(tmp_path / "c", impl_on=True, runner_on=True, inbox_text="- [ ] stopped all", now=now)
    sw = read_switches(root_c / "TASKS.md", root_c / "BOARD.md")
    assert sw.can_run is False
    rep_c = WorkforceSupervisor(RunnerConfig(board_root=root_c, no_git=True)).run_once(now=now)
    assert rep_c.halted is True
    assert "stopped all" in rep_c.halt_reason

    # (d) R22 visitor/public mode refused
    root_d, _ = _init_temp_workspace(tmp_path / "d", impl_on=True, runner_on=True, now=now)
    rep_d = WorkforceSupervisor(RunnerConfig(board_root=root_d, owner_mode=False, no_git=True)).run_once(now=now)
    assert rep_d.halted is True
    assert "R22" in rep_d.halt_reason


def test_runner_skips_owner_tasks_and_enforces_night_shift_window(tmp_path: Path) -> None:
    night_time = _utc(2026, 12, 1, 2, 30)  # Inside 01:00–06:00 night window
    day_time = _utc(2026, 12, 1, 14, 0)    # Outside night window

    root, client = _init_temp_workspace(tmp_path, impl_on=True, runner_on=True, now=night_time)
    client.run("add", "SDT-OWN-001", "--app", "SDT", "--title", "Owner questions", "--for", "owner", now=night_time)
    client.run("add", "SDT-WLD-002", "--app", "SDT", "--title", "Command Nexus 3D", "--for", "claude", now=night_time)
    client.run("add", "SDT-RES-011", "--app", "SDT", "--title", "Night research spike", "--for", "claude", now=night_time)

    dispatched: list[str] = []
    sup = WorkforceSupervisor(
        RunnerConfig(board_root=root, agents=("claude",), no_git=True),
        executor=lambda ctx: dispatched.append(ctx.task_id) or ExecutionResult("completed", f"finished {ctx.task_id}"),
    )

    # Night shift: OWN skipped, WLD skipped, RES claimed & executed
    rep_night = sup.run_once(now=night_time)
    assert rep_night.night_shift is True
    assert "SDT-OWN-001" in rep_night.skipped_owner
    assert "SDT-WLD-002" in rep_night.skipped_night_shift
    assert dispatched == ["SDT-RES-011"]

    # Confirm WLD stayed ready and OWN stayed untouched
    tasks = {t["id"]: t for t in client.load_state()["tasks"]}
    assert tasks["SDT-OWN-001"]["state"] == "ready"
    assert tasks["SDT-WLD-002"]["state"] == "ready"

    # Mark RES done so claude can pick up WLD during daytime
    client.run("review", "SDT-RES-011", "merged", "night spike merged", now=day_time)

    rep_day = sup.run_once(now=day_time)
    assert rep_day.night_shift is False
    assert dispatched == ["SDT-RES-011", "SDT-WLD-002"]


def test_runner_quota_pause_lane_switch_and_resume_from_last_step(tmp_path: Path) -> None:
    t0 = _utc(2026, 12, 1, 10, 0)
    t1 = _utc(2026, 12, 1, 10, 30)
    resets_at = _utc(2026, 12, 1, 12, 30)
    t2 = _utc(2026, 12, 1, 12, 35)  # After resets_at + buffer

    root, client = _init_temp_workspace(tmp_path, impl_on=True, runner_on=True, now=t0)
    client.run("add", "SDT-OPS-011", "--app", "SDT", "--title", "Core supervisor", "--for", "claude", now=t0)
    client.run("add", "SDT-RES-012", "--app", "SDT", "--title", "Research backup lane", "--for", "gemini", now=t0)

    seen_contexts: list[DispatchContext] = []
    claude_calls = {"n": 0}

    def fake_executor(ctx: DispatchContext) -> ExecutionResult:
        seen_contexts.append(ctx)
        if ctx.agent == "claude":
            claude_calls["n"] += 1
            if claude_calls["n"] == 1:
                return ExecutionResult(
                    status="checkpointed",
                    summary="resume here: step 1 done; next: step 2",
                )
            if claude_calls["n"] == 2:
                # Simulated live Claude CLI rate_limit_event rejection
                raw = json.dumps(
                    {
                        "type": "rate_limit_event",
                        "rate_limit_info": {
                            "status": "rejected",
                            "resetsAt": int(resets_at.timestamp()),
                            "rateLimitType": "five_hour",
                        },
                    }
                )
                return ExecutionResult(status="quota_exhausted", summary="hit 5h limit", raw_output=raw)
            return ExecutionResult(status="completed", summary="completed step 2 after reset")
        return ExecutionResult(status="completed", summary="gemini completed research while claude rested")

    sup = WorkforceSupervisor(
        RunnerConfig(board_root=root, agents=("claude", "gemini"), max_parallel=1, no_git=True),
        executor=fake_executor,
    )

    # Cycle 1: claude claims SDT-OPS-011, writes intention, checkpoints step 1
    rep1 = sup.run_once(now=t0)
    assert len(rep1.dispatches) == 1
    assert rep1.dispatches[0].action == "checkpointed"
    assert seen_contexts[0].resumed is False
    assert "intention:" in seen_contexts[0].intention
    assert "Seeded claude lessons" in seen_contexts[0].agent_lessons_md

    # Cycle 2: claude hits rate_limit_event -> pauses via board.py, switches cleanly to gemini in same cycle
    rep2 = sup.run_once(now=t1)
    assert [d.agent for d in rep2.dispatches] == ["claude", "gemini"]
    assert rep2.dispatches[0].action == "quota_backoff"
    assert rep2.dispatches[0].switched_to_lane == "gemini"
    assert rep2.dispatches[1].action == "completed"
    assert rep2.dispatches[1].task_id == "SDT-RES-012"

    st_paused = client.load_state()
    assert st_paused["agents"]["claude"]["state"] == "paused"
    ops_task = next(t for t in st_paused["tasks"] if t["id"] == "SDT-OPS-011")
    assert ops_task["state"] == "paused"
    assert "step 1 done" in (ops_task.get("note") or "")

    # Cycle 3 (after resets_at): claude wakes and resumes from last ticked step
    rep3 = sup.run_once(now=t2)
    assert len(rep3.dispatches) == 1
    assert rep3.dispatches[0].agent == "claude"
    assert rep3.dispatches[0].action == "completed"
    claude_resume_ctx = seen_contexts[-1]
    assert claude_resume_ctx.resumed is True
    assert claude_resume_ctx.resume_step is not None
    assert "step 1 done" in claude_resume_ctx.resume_step

    # Merge lesson recorded in _board/lessons/entries.jsonl
    recorded = sup.lessons.read_for_agent("claude", event="merge")
    assert any(l.task_id == "SDT-OPS-011" for l in recorded)


def test_runner_r7_two_strike_stop_blocks_task_and_deduplicates_lesson(tmp_path: Path) -> None:
    t0 = _utc(2026, 12, 1, 14, 0)
    root, client = _init_temp_workspace(tmp_path, impl_on=True, runner_on=True, now=t0)
    client.run("add", "SDT-QA-020", "--app", "SDT", "--title", "Flaky check", "--for", "sonnet", now=t0)

    def failing_executor(_ctx: DispatchContext) -> ExecutionResult:
        return ExecutionResult(
            status="failed",
            summary="pytest failed",
            command="pytest tests/test_x.py",
            error="AssertionError: expected 0 draw calls delta",
            lesson_slug="draw-call-regression",
        )

    sup = WorkforceSupervisor(
        RunnerConfig(board_root=root, agents=("sonnet",), no_git=True),
        executor=failing_executor,
    )

    # Strike 1 -> retry pending
    rep1 = sup.run_once(now=t0)
    assert rep1.dispatches[0].action == "retry_pending"
    assert client.load_state()["tasks"][0]["state"] == "doing"

    # Strike 2 (exact same command + error) -> R7 stop & board.py block
    rep2 = sup.run_once(now=t0 + timedelta(minutes=5))
    assert rep2.dispatches[0].action == "blocked_r7"
    st = client.load_state()
    assert st["tasks"][0]["state"] == "blocked"
    assert "R7 two-strike stop" in (st["tasks"][0]["note"] or "")
    assert sup.leases.get("SDT-QA-020") is None

    # Lesson deduplicated to 1 entry with occurrences == 2
    matching = [l for l in sup.lessons.load_all() if l.task_id == "SDT-QA-020" and l.slug == "draw-call-regression"]
    assert len(matching) == 1
    assert matching[0].occurrences == 2


def test_runner_max_parallel_and_disjoint_touches(tmp_path: Path) -> None:
    t0 = _utc(2026, 12, 1, 14, 0)
    root, client = _init_temp_workspace(tmp_path, impl_on=True, runner_on=True, now=t0)
    client.run(
        "add", "SDT-OPS-030", "--app", "SDT", "--title", "Runner module",
        "--for", "claude", "--touches", "_board/runner", now=t0,
    )
    # Overlaps _board/runner -> must NOT be dispatched in parallel with SDT-OPS-030
    client.run(
        "add", "SDT-QA-030", "--app", "SDT", "--title", "Runner tests overlap",
        "--for", "sonnet", "--touches", "_board/runner/tests", now=t0,
    )
    # Disjoint touches -> CAN run in parallel with SDT-OPS-030
    client.run(
        "add", "SDT-RES-030", "--app", "SDT", "--title", "Disjoint research",
        "--for", "gemini", "--touches", "docs/research/res30.md", now=t0,
    )

    sup = WorkforceSupervisor(
        RunnerConfig(board_root=root, agents=("claude", "sonnet", "gemini"), max_parallel=2, dry_run=True, no_git=True),
    )
    rep = sup.run_once(now=t0)
    assert [(d.agent, d.task_id) for d in rep.dispatches] == [
        ("claude", "SDT-OPS-030"),
        ("gemini", "SDT-RES-030"),
    ]


def test_runner_reaps_crashed_lease_and_cli_dry_run_once_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    t0 = _utc(2026, 12, 1, 10, 0)
    t_stale = _utc(2026, 12, 1, 11, 0)  # 60m later (> 30m TTL)

    root, client = _init_temp_workspace(tmp_path, impl_on=True, runner_on=True, now=t0)
    client.run("add", "SDT-QA-040", "--app", "SDT", "--title", "Stale worker task", "--for", "sonnet", now=t0)
    client.run("add", "SDT-OWN-040", "--app", "SDT", "--title", "Owner task", "--for", "owner", now=t0)
    client.run("next", "--as", "sonnet", now=t0)

    # Plant an expired lease file for sonnet's crashed run
    runtime_dir = root / "_board" / "runner" / ".runtime"
    leases = LeaseStore(runtime_dir / "leases", default_ttl_seconds=1800)
    leases.acquire("SDT-QA-040", "sonnet", pid=99999, now=t0)

    # 1. CLI --once --dry-run --json reports stale lease without mutating state.json
    before_state = (root / "_board" / "state.json").read_text(encoding="utf-8")
    exit_code = runner_main(
        [
            "--once",
            "--dry-run",
            "--agent",
            "sonnet",
            "--max-parallel",
            "1",
            "--board-root",
            str(root),
            "--now",
            "2026-12-01T11:00:00Z",
            "--no-git",
            "--json",
        ]
    )
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["dry_run"] is True
    assert payload["reap"]["reclaimed"][0]["task_id"] == "SDT-QA-040"
    assert (root / "_board" / "state.json").read_text(encoding="utf-8") == before_state

    # 2. Live cycle reclaims stale lease via board.py and re-dispatches cleanly without touching SDT-OWN-040
    sup = WorkforceSupervisor(
        RunnerConfig(board_root=root, agents=("sonnet",), no_git=True),
        executor=lambda ctx: ExecutionResult("completed", f"recovered {ctx.task_id}"),
    )
    rep = sup.run_once(now=t_stale)
    assert rep.reap is not None
    assert [r.task_id for r in rep.reap.reclaimed] == ["SDT-QA-040"]
    assert rep.dispatches[0].task_id == "SDT-QA-040"
    assert rep.dispatches[0].action == "completed"
    tasks_after = {t["id"]: t for t in client.load_state()["tasks"]}
    assert tasks_after["SDT-OWN-040"]["state"] == "ready"


def test_runner_run_forever_sleeps_cleanly_when_all_lanes_backing_off(tmp_path: Path) -> None:
    t0 = _utc(2026, 12, 1, 14, 0)
    root, client = _init_temp_workspace(tmp_path, impl_on=True, runner_on=True, now=t0)
    client.run("add", "SDT-OPS-050", "--app", "SDT", "--title", "Quota sleep check", "--for", "claude", now=t0)

    backoff = QuotaBackoffManager(lanes=("claude",), min_sleep_s=5.0, reset_buffer_s=5.0)
    backoff.record_quota_hit(
        "claude",
        QuotaSignal(True, resets_at=t0 + timedelta(minutes=15), window="five_hour", reason="5h limit"),
        now=t0,
    )
    slept: list[float] = []
    sup = WorkforceSupervisor(
        RunnerConfig(board_root=root, agents=("claude",), interval_seconds=60.0, no_git=True),
        backoff=backoff,
    )
    reports = sup.run_forever(sleep_fn=slept.append, now_fn=lambda: t0, max_cycles=2)
    assert len(reports) == 2
    assert len(slept) == 1
    assert slept[0] == pytest.approx(905.0)  # 15m + 5s buffer; no tight-loop hammering


def test_seeded_repo_lessons_store_loads_cleanly() -> None:
    store = LessonStore(REPO_ROOT / "_board" / "lessons")
    entries = store.load_all()
    assert len(entries) >= 5
    keys = [e.dedupe_key for e in entries]
    assert len(keys) == len(set(keys))
    for agent in ("claude", "gemini", "sonnet"):
        assert len(store.read_agent_markdown(agent)) > 40
        assert len(store.read_for_agent(agent)) >= 2

