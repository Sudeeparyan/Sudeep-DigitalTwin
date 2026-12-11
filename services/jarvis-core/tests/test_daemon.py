"""Tests for the 24/7 Goal-GPS Daemon: 7-day simulated clock, drift detection, sdt.goals/1 & owner-only API (SDT-JRV-004).

Covers:
1. Strict ``sdt.goals/1`` contract validation (imports official valid example, rejects invalid
   horizons, bad IDs, extra fields, and impossible calendar dates).
2. Full 7-day simulated-clock run (``Europe/Dublin``, 49 ticks across Mon-Sun) proving:
   - Exactly 7 daily Morning Briefings (08:00), 7 Evening Check-Ins (21:00), and 1 Weekly Review
     (Sunday 18:00) fire with zero duplicates.
   - Planted P0 goal drift fires after 3 consecutive zero-progress days (plus scope-creep detection
     and Decision Ledger Pre-Mortem Shield citations) and clears immediately once progress is logged.
   - Weekly review includes 7-day priority effort breakdown, streaks, resolved drift history,
     Pre-Mortem Shield tips, and optional Brier calibration snapshot.
3. Clean continuous-loop shutdown (``run_forever`` + ``stop_event``) and ``--once`` CLI mode.
4. Owner-only HTTP enforcement (``401`` missing/bad token, ``403`` visitor/non-loopback,
   ``200``/``201`` loopback owner) on every ``/v1/jarvis/daemon/*`` route auto-discovered by
   ``app.core.launcher.build_app`` plus zero public-index leakage.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.launcher import build_app
from app.core.settings import REPO_ROOT
from app.daemon import (
    DAEMON_DB,
    JOB_EVENING_CHECKIN,
    JOB_MORNING_BRIEFING,
    JOB_WEEKLY_REVIEW,
    P0_STALL_DAYS,
    P1_STALL_DAYS,
    SCHEMA_ID,
    DaemonError,
    DaemonStore,
    GoalGpsEngine,
    GoalGpsScheduler,
    validate_goal,
    validate_goals_document,
)
from app.daemon.scheduler import main as scheduler_cli_main
from app.ledger import LEDGER_DB, DecisionLedgerStore
from app.memory.service import PUBLIC_INDEX
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier

from conftest import FakeEngine

DUBLIN = ZoneInfo("Europe/Dublin")
LOOPBACK = ("127.0.0.1", 50000)
REMOTE_CLIENT = ("203.0.113.42", 50000)
EXAMPLES_DIR = REPO_ROOT / "packages" / "world-data" / "schema" / "examples"


class FakeClock:
    """Mutable timezone-aware clock for deterministic multi-day simulations."""

    def __init__(self, start: datetime) -> None:
        self.current = start

    def __call__(self) -> datetime:
        return self.current

    def set(self, dt: datetime) -> None:
        self.current = dt

    def advance(self, **kwargs) -> datetime:
        self.current = self.current + timedelta(**kwargs)
        return self.current


def make_goal(
    goal_id: str,
    *,
    horizon: str = "6m",
    title: str = "Ship Digital World M1",
    why_it_matters: str = "Deliver a playable 3D Digital Twin portfolio milestone.",
    deadline: str | None = "2027-02-01",
    status: str = "active",
    visibility: str = "owner",
    metric_target: float = 10.0,
    metric_current: float | None = 0.0,
    anti_goals: list[str] | None = None,
) -> dict:
    return {
        "id": goal_id,
        "horizon": horizon,
        "title": title,
        "why_it_matters": why_it_matters,
        "deadline": deadline,
        "status": status,
        "visibility": visibility,
        "leading_metrics": [
            {
                "name": "Shipped milestones",
                "unit": "milestones",
                "target": metric_target,
                "current": metric_current,
            }
        ],
        "anti_goals": ["Sleep under 7 hours"] if anti_goals is None else anti_goals,
        "dependencies": [],
        "checkpoints": [
            {
                "id": "cp-core",
                "title": "Core loop verified end-to-end",
                "done": False,
                "date": None,
            }
        ],
    }


def _build_test_tiers():
    def _tiers(_settings, _ledger):
        return [
            Tier(LOCAL, FakeEngine("local", "ok"), lambda _p: "local-test"),
            Tier(CLAUDE, FakeEngine("claude", "ok"), lambda _p: "claude-test"),
            Tier(AGY, FakeEngine("agy", "ok"), lambda _p: "agy-test"),
            Tier(CLOUD, FakeEngine("cloud", "ok"), lambda _p: "cloud-test"),
        ]

    return _tiers


# ---------------------------------------------------------------------------
# 1. Contract Validation (sdt.goals/1)
# ---------------------------------------------------------------------------


def test_goals_schema_validation_and_roundtrip(tmp_path: Path) -> None:
    store = DaemonStore(tmp_path / DAEMON_DB)

    valid_raw = json.loads((EXAMPLES_DIR / "goals.valid.json").read_text(encoding="utf-8").replace("\r\n", "\n"))
    stored = store.import_goals_document(valid_raw)
    assert len(stored) == len(valid_raw["goals"])
    assert stored[0].id == "world-m1"
    assert stored[0].priority == "P0"  # default for 6m horizon

    exported = store.export_goals_document()
    validated_doc = validate_goals_document(exported)
    assert validated_doc.schema_ == SCHEMA_ID
    assert exported["schema"] == "sdt.goals/1"
    assert exported["north_star"] == valid_raw["north_star"]
    assert exported["goals"][0]["id"] == "world-m1"

    # Official invalid fixture must fail validation.
    invalid_raw = json.loads(
        (EXAMPLES_DIR / "goals.invalid-unknown-horizon.json").read_text(encoding="utf-8").replace("\r\n", "\n")
    )
    with pytest.raises(ValidationError):
        store.import_goals_document(invalid_raw)

    # Extra unknown properties on a Goal must be rejected (extra="forbid").
    bad_extra = make_goal("extra-field-goal")
    bad_extra["unexpected_key"] = "forbidden"
    with pytest.raises(ValidationError):
        store.upsert_goal(bad_extra)

    # Invalid ID pattern must fail validation.
    bad_id = make_goal("UPPERCASE_BAD")
    with pytest.raises(ValidationError):
        validate_goal(bad_id)

    # Impossible calendar date must fail validation.
    bad_date = make_goal("bad-deadline", deadline="2026-02-30")
    with pytest.raises(DaemonError):
        store.upsert_goal(bad_date)


# ---------------------------------------------------------------------------
# 2. Full 7-Day Simulated-Clock Verification (Drift + Recovery + Zero Dupes)
# ---------------------------------------------------------------------------


def test_seven_day_simulated_clock_briefings_drift_and_recovery(tmp_path: Path) -> None:
    store = DaemonStore(tmp_path / DAEMON_DB)

    # Seed Decision & Mistake Ledger so Pre-Mortem Shield enriches briefings with real citations.
    ledger = DecisionLedgerStore(tmp_path / LEDGER_DB)
    ledger.add(
        {
            "decision_id": "D-20260910-01",
            "date": "2026-09-10",
            "domain": "product",
            "title": "Parallel side-project scope creep stalled active MVP",
            "options_considered": [
                "Finish active P0 MVP before starting side tasks",
                "Work on three side apps in parallel",
            ],
            "what_i_chose": "Split focus across three side tasks while P0 MVP stalled.",
            "assumptions_made": ["Context switching into low-priority tasks would not hurt P0 delivery"],
            "actual_outcome": "P0 milestone missed deadline by four weeks.",
            "mistake_root_cause": "Over-scoping and parallel work sprawl into low-priority tasks.",
            "rule_for_next_time": "Freeze low-priority side quests until the active P0 milestone ships.",
            "tags": ["scope-creep", "parallel-work", "focus", "mvp"],
        }
    )

    # Monday 2026-12-07 06:00 Europe/Dublin -> Sunday 2026-12-13 23:00 Europe/Dublin (7 full days).
    monday = datetime(2026, 12, 7, 6, 0, tzinfo=DUBLIN)
    clock = FakeClock(monday)

    # Seed P0 and P1 goals on Monday morning.
    p0_goal = store.upsert_goal(
        make_goal("ship-world-m1", horizon="6m", title="Ship Digital World M1"),
        priority="P0",
        now=monday,
    )
    p1_goal = store.upsert_goal(
        make_goal("fde-playbook", horizon="1y", title="Complete FDE Interview Playbook"),
        priority="P1",
        now=monday,
    )
    assert p0_goal.priority == "P0"
    assert p1_goal.priority == "P1"

    gps = GoalGpsEngine(store, ledger_store=ledger)
    scheduler = GoalGpsScheduler(store, gps, tz="Europe/Dublin", clock=clock)

    # Check-in schedule per day index (0=Mon .. 6=Sun):
    # - Day 0 (Mon): Strong P0 + P1 progress -> no drift.
    # - Day 1 (Tue): Zero progress on P0 (1d stalled).
    # - Day 2 (Wed): Zero progress on P0 (2d stalled) + low-priority P3 busywork.
    # - Day 3 (Thu): Zero progress on P0 (3d stalled -> DRIFT!) + unaligned busywork (-> SCOPE CREEP!).
    # - Day 4 (Fri): P0 progress logged -> P0 stall drift IMMEDIATELY CLEARS!
    # - Day 5 (Sat): P0 + P1 progress logged -> alignment & streak climb.
    # - Day 6 (Sun): P0 progress logged -> Sunday 18:00 Weekly Review fires cleanly.
    tick_hours = (7, 8, 9, 12, 18, 21, 22)  # 7 ticks/day = 49 ticks total (stress-tests idempotency)

    drift_detected_on_day3 = False
    scope_creep_detected_on_day3 = False
    drift_cleared_on_day4 = False
    day3_alignment = 100.0
    day5_alignment = 0.0

    for day_offset in range(7):
        day_dt = monday + timedelta(days=day_offset)
        day_str = day_dt.date().isoformat()

        # Log planned activity before 08:00 morning briefing on each day.
        if day_offset == 0:
            store.log_checkin(
                checkin_date=day_str,
                goal_id="ship-world-m1",
                task_title="Build core avatar movement loop",
                progress_delta=2.0,
                minutes_spent=90,
                now=day_dt.replace(hour=7, minute=15),
            )
            store.log_checkin(
                checkin_date=day_str,
                goal_id="fde-playbook",
                task_title="Draft RAG evaluation rubric",
                progress_delta=1.0,
                minutes_spent=45,
                now=day_dt.replace(hour=7, minute=30),
            )
        elif day_offset == 2:
            store.log_checkin(
                checkin_date=day_str,
                goal_id=None,
                task_title="Tweak terminal color theme",
                task_priority="P3",
                progress_delta=0.0,
                minutes_spent=120,
                now=day_dt.replace(hour=7, minute=15),
            )
        elif day_offset == 3:
            store.log_checkin(
                checkin_date=day_str,
                goal_id=None,
                task_title="Browse unrelated side-project ideas",
                task_priority="unaligned",
                progress_delta=0.0,
                minutes_spent=150,
                now=day_dt.replace(hour=7, minute=15),
            )
        elif day_offset == 4:
            # Break the 3-day P0 stall on Friday!
            store.log_checkin(
                checkin_date=day_str,
                goal_id="ship-world-m1",
                task_title="Ship Zone 1 instancing & verify draw calls",
                progress_delta=2.0,
                minutes_spent=180,
                now=day_dt.replace(hour=7, minute=20),
            )
        elif day_offset == 5:
            store.log_checkin(
                checkin_date=day_str,
                goal_id="ship-world-m1",
                task_title="Polish HUD controls and mobile layout",
                progress_delta=1.5,
                minutes_spent=150,
                now=day_dt.replace(hour=7, minute=20),
            )
            store.log_checkin(
                checkin_date=day_str,
                goal_id="fde-playbook",
                task_title="Practice live architecture walkthrough",
                progress_delta=1.0,
                minutes_spent=90,
                now=day_dt.replace(hour=7, minute=40),
            )
        elif day_offset == 6:
            store.log_checkin(
                checkin_date=day_str,
                goal_id="ship-world-m1",
                task_title="Run full Playwright + privacy QA pass",
                progress_delta=1.0,
                minutes_spent=120,
                now=day_dt.replace(hour=7, minute=20),
            )

        for hour in tick_hours:
            clock.set(day_dt.replace(hour=hour, minute=0))
            res = scheduler.tick()

            # Before 08:00: no morning briefing may fire.
            if hour == 7:
                assert JOB_MORNING_BRIEFING not in res.fired_jobs
                assert JOB_EVENING_CHECKIN not in res.fired_jobs
                assert JOB_WEEKLY_REVIEW not in res.fired_jobs
            # Exactly at 08:00: morning briefing fires once.
            elif hour == 8:
                assert JOB_MORNING_BRIEFING in res.fired_jobs
            # Subsequent ticks after 08:00 must NEVER double-fire morning briefing.
            elif hour > 8:
                assert JOB_MORNING_BRIEFING not in res.fired_jobs

            # Sunday 18:00: weekly review fires once and never on other days or later Sunday ticks.
            if day_offset == 6 and hour == 18:
                assert JOB_WEEKLY_REVIEW in res.fired_jobs
            else:
                assert JOB_WEEKLY_REVIEW not in res.fired_jobs

            # Exactly at 21:00: evening check-in fires once; 22:00 must skip.
            if hour == 21:
                assert JOB_EVENING_CHECKIN in res.fired_jobs
            else:
                assert JOB_EVENING_CHECKIN not in res.fired_jobs

            if day_offset == 3 and hour == 8:
                active = store.list_drift_alerts(active_only=True)
                p0_alerts = [a for a in active if a.kind == "goal_stall" and a.goal_id == "ship-world-m1"]
                creep_alerts = [a for a in active if a.kind == "scope_creep"]
                assert len(p0_alerts) == 1
                assert p0_alerts[0].severity == "high"
                assert p0_alerts[0].stalled_days == P0_STALL_DAYS
                assert len(creep_alerts) == 1
                drift_detected_on_day3 = True
                scope_creep_detected_on_day3 = True
                day3_alignment = res.alignment_score

                # Verify Day 3 Morning Briefing includes the drift alert + Pre-Mortem Shield citation.
                thu_briefing = store.get_briefing("morning_briefing", day_str)
                assert thu_briefing is not None
                assert len(thu_briefing.payload["drift_alerts"]) >= 2
                tips = thu_briefing.payload["premortem_tips"]
                assert any(t["decision_id"] == "D-20260910-01" for t in tips)

            if day_offset == 4 and hour == 8:
                active = store.list_drift_alerts(active_only=True)
                assert not any(a.alert_key == "stall:ship-world-m1" for a in active)
                all_alerts = store.list_drift_alerts(active_only=False)
                resolved_p0 = [a for a in all_alerts if a.alert_key == "stall:ship-world-m1"]
                assert len(resolved_p0) == 1
                assert resolved_p0[0].status == "resolved"
                assert resolved_p0[0].resolved_at is not None
                drift_cleared_on_day4 = True

            if day_offset == 5 and hour == 8:
                day5_alignment = res.alignment_score

    # Assert all 7-day milestones occurred as expected.
    assert drift_detected_on_day3 is True
    assert scope_creep_detected_on_day3 is True
    assert drift_cleared_on_day4 is True
    assert day5_alignment > day3_alignment

    # Assert exact idempotent briefing counts across 49 ticks over 7 days.
    mornings = store.list_briefings(kind="morning_briefing", limit=50)
    evenings = store.list_briefings(kind="evening_checkin", limit=50)
    weeklies = store.list_briefings(kind="weekly_review", limit=50)

    assert len(mornings) == 7
    assert len({b.period_key for b in mornings}) == 7
    assert len(evenings) == 7
    assert len({b.period_key for b in evenings}) == 7
    assert len(weeklies) == 1
    assert weeklies[0].period_key == "2026-W50"

    # Weekly review payload verification.
    w_payload = weeklies[0].payload
    assert w_payload["total_checkins"] == 8
    assert w_payload["minutes_by_priority"]["P0"] == 540
    assert w_payload["minutes_by_priority"]["P1"] == 135
    assert w_payload["minutes_by_priority"]["P3"] == 120
    assert w_payload["minutes_by_priority"]["unaligned"] == 150
    assert w_payload["global_streak_days"] == 3  # Fri + Sat + Sun consecutive progress days
    assert len(w_payload["resolved_drift_alerts"]) >= 1
    assert len(w_payload["premortem_tips"]) >= 1

    # Verify leading_metrics[0].current incremented with logged progress_delta (2 + 2 + 1.5 + 1 = 6.5).
    updated_p0 = store.get_goal("ship-world-m1")
    assert updated_p0 is not None
    assert updated_p0.goal["leading_metrics"][0]["current"] == pytest.approx(6.5)
    # Re-validate entire exported document against sdt.goals/1.
    validate_goals_document(store.export_goals_document())


def test_p1_goal_five_day_stall_detection(tmp_path: Path) -> None:
    store = DaemonStore(tmp_path / DAEMON_DB)
    start = datetime(2026, 12, 1, 8, 0, tzinfo=DUBLIN)
    store.upsert_goal(make_goal("p1-study", horizon="1y", title="Finish Distributed Systems Notes"), priority="P1", now=start)

    gps = GoalGpsEngine(store)
    # Day 4 (4 elapsed days < P1_STALL_DAYS=5): no stall alert yet.
    snap4 = gps.evaluate_drift(start + timedelta(days=P1_STALL_DAYS - 1), sync_store=True)
    assert snap4.active_alerts == []

    # Day 5 (5 elapsed days == P1_STALL_DAYS): medium severity stall alert triggers.
    snap5 = gps.evaluate_drift(start + timedelta(days=P1_STALL_DAYS), sync_store=True)
    assert len(snap5.active_alerts) == 1
    assert snap5.active_alerts[0].severity == "medium"
    assert snap5.active_alerts[0].stalled_days == P1_STALL_DAYS


# ---------------------------------------------------------------------------
# 3. Continuous Loop Clean Shutdown & --once CLI Mode
# ---------------------------------------------------------------------------


def test_scheduler_continuous_loop_clean_shutdown_and_once_cli(tmp_path: Path, monkeypatch, capsys) -> None:
    home = tmp_path / "jarvis-home"
    home.mkdir(parents=True, exist_ok=True)
    store = DaemonStore(home / DAEMON_DB)
    gps = GoalGpsEngine(store)
    clock = FakeClock(datetime(2026, 12, 7, 8, 5, tzinfo=DUBLIN))
    scheduler = GoalGpsScheduler(store, gps, tz="Europe/Dublin", clock=clock, poll_interval_s=0.02)

    # Continuous loop stops cleanly via stop_event from another thread.
    stop_event = threading.Event()
    tick_results = []

    def _on_tick(res) -> None:
        tick_results.append(res)
        if len(tick_results) >= 2:
            stop_event.set()

    worker = threading.Thread(
        target=scheduler.run_forever,
        kwargs={"stop_event": stop_event, "on_tick": _on_tick},
        daemon=True,
    )
    worker.start()
    worker.join(timeout=3.0)
    assert not worker.is_alive()
    assert len(tick_results) == 2
    # Morning briefing fired on tick 1 and was idempotently skipped on tick 2.
    assert JOB_MORNING_BRIEFING in tick_results[0].fired_jobs
    assert JOB_MORNING_BRIEFING not in tick_results[1].fired_jobs

    # CLI --once mode against isolated JARVIS_HOME.
    cli_home = tmp_path / "cli-home"
    cli_vault = tmp_path / "cli-vault"
    cli_vault.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("JARVIS_HOME", str(cli_home))
    monkeypatch.setenv("JARVIS_VAULT", str(cli_vault))
    rc = scheduler_cli_main(["--once"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["timezone"] == "Europe/Dublin"
    assert "alignment_score" in out


# ---------------------------------------------------------------------------
# 4. Owner-Only HTTP API Enforcement & Zero Public Leakage
# ---------------------------------------------------------------------------


def test_daemon_http_routes_owner_only_and_end_to_end(settings, monkeypatch) -> None:
    # The routes build their scheduler lazily on the real clock. Pin "now" to the day this test describes
    # (its drift query uses as_of=2026-12-07T10:00Z); unpinned, the 2026-12-07 check-in looked stale from
    # 2026-12-11 on and the test failed by calendar date alone (SDT-JRV-004-FIX1).
    from app.daemon import scheduler as daemon_scheduler

    monkeypatch.setattr(daemon_scheduler, "_utc_now", lambda: datetime(2026, 12, 7, 10, 0, tzinfo=ZoneInfo("UTC")))
    app = build_app(settings, tiers=_build_test_tiers(), memory=True, watch=False)
    token = app.state.jarvis_owner_token
    auth_headers = {"Authorization": f"Bearer {token}"}
    bad_headers = {"Authorization": "Bearer wrong-token-value"}

    owner_client = TestClient(app, client=LOOPBACK)
    remote_client = TestClient(app, client=REMOTE_CLIENT)

    endpoints: list[tuple[str, str, dict | None]] = [
        ("GET", "/v1/jarvis/daemon/status", None),
        ("GET", "/v1/jarvis/daemon/goals", None),
        ("POST", "/v1/jarvis/daemon/goals", make_goal("visitor-blocked")),
        ("POST", "/v1/jarvis/daemon/checkins", {"checkin_date": "2026-12-07", "task_title": "Test"}),
        ("POST", "/v1/jarvis/daemon/tick", {"at": "2026-12-07T08:00:00+00:00"}),
        ("GET", "/v1/jarvis/daemon/briefings", None),
        ("GET", "/v1/jarvis/daemon/drift", None),
    ]

    # 1. Every daemon endpoint rejects missing/wrong token (401), as_visitor=true (403), and remote caller (403).
    for method, path, body in endpoints:
        r_no_auth = owner_client.request(method, path, json=body)
        assert r_no_auth.status_code == 401, f"{method} {path} without token returned {r_no_auth.status_code}"

        r_bad_auth = owner_client.request(method, path, headers=bad_headers, json=body)
        assert r_bad_auth.status_code == 401, f"{method} {path} with wrong token returned {r_bad_auth.status_code}"

        r_visitor_qp = owner_client.request(method, f"{path}?as_visitor=true", headers=auth_headers, json=body)
        assert r_visitor_qp.status_code == 403, f"{method} {path}?as_visitor=true returned {r_visitor_qp.status_code}"

        r_remote = remote_client.request(method, path, headers=auth_headers, json=body)
        assert r_remote.status_code == 403, f"{method} {path} from remote IP returned {r_remote.status_code}"

    # 2. Loopback owner full end-to-end flow.
    status_res = owner_client.get("/v1/jarvis/daemon/status", headers=auth_headers)
    assert status_res.status_code == 200
    assert status_res.json()["timezone"] == "Europe/Dublin"

    # Reject invalid sdt.goals/1 payload with 422.
    invalid_goal = make_goal("invalid-horizon-goal", horizon="10y")
    r_invalid = owner_client.post("/v1/jarvis/daemon/goals", headers=auth_headers, json=invalid_goal)
    assert r_invalid.status_code == 422

    # Upsert valid P0 goal.
    p0_payload = make_goal("owner-secret-goal", title="Private FDE Prep Milestone", visibility="owner")
    p0_payload["priority"] = "P0"
    r_create = owner_client.post("/v1/jarvis/daemon/goals", headers=auth_headers, json=p0_payload)
    assert r_create.status_code == 201
    assert r_create.json()["schema"] == "sdt.goals/1"
    assert r_create.json()["stored"]["priority"] == "P0"

    r_list = owner_client.get("/v1/jarvis/daemon/goals", headers=auth_headers)
    assert r_list.status_code == 200
    assert r_list.json()["count"] == 1
    assert r_list.json()["goals"][0]["goal"]["id"] == "owner-secret-goal"

    # Tick at 08:00 and re-tick at 09:00 on same day -> morning briefing fires once, never twice.
    r_tick1 = owner_client.post(
        "/v1/jarvis/daemon/tick",
        headers=auth_headers,
        json={"at": "2026-12-07T08:05:00+00:00"},
    )
    assert r_tick1.status_code == 200
    assert JOB_MORNING_BRIEFING in r_tick1.json()["fired_jobs"]

    r_tick2 = owner_client.post(
        "/v1/jarvis/daemon/tick",
        headers=auth_headers,
        json={"at": "2026-12-07T09:30:00+00:00"},
    )
    assert r_tick2.status_code == 200
    assert JOB_MORNING_BRIEFING not in r_tick2.json()["fired_jobs"]

    r_briefings = owner_client.get("/v1/jarvis/daemon/briefings", headers=auth_headers)
    assert r_briefings.status_code == 200
    assert r_briefings.json()["count"] == 1
    assert r_briefings.json()["briefings"][0]["kind"] == "morning_briefing"

    # Log progress and inspect drift endpoint.
    r_checkin = owner_client.post(
        "/v1/jarvis/daemon/checkins",
        headers=auth_headers,
        json={
            "checkin_date": "2026-12-07",
            "goal_id": "owner-secret-goal",
            "task_title": "Complete mock FDE system design",
            "progress_delta": 1.0,
            "minutes_spent": 60,
        },
    )
    assert r_checkin.status_code == 201
    assert r_checkin.json()["active_drift_count"] == 0

    r_drift = owner_client.get("/v1/jarvis/daemon/drift?as_of=2026-12-07T10:00:00Z", headers=auth_headers)
    assert r_drift.status_code == 200
    assert r_drift.json()["active_alerts"] == []
    assert r_drift.json()["global_streak_days"] == 1

    # 3. Verify daemon DB lives in JARVIS_HOME and zero owner goal strings leak into PUBLIC_INDEX.
    assert (settings.home / DAEMON_DB).exists()
    pub_db = settings.home / PUBLIC_INDEX
    if pub_db.exists():
        raw_bytes = pub_db.read_bytes()
        assert b"owner-secret-goal" not in raw_bytes
        assert b"Private FDE Prep Milestone" not in raw_bytes
