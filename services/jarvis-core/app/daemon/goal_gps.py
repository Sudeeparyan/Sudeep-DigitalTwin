"""Pure Goal-GPS scoring, streak tracking, drift detection, and briefing synthesis (SDT-JRV-004, R13).

Computes:
- Goal alignment score (0.0-100.0) from trailing 7-day priority focus, active P0/P1 momentum,
  and leading-metric / checkpoint progress.
- Global and per-goal progress streaks.
- Goal-drift detection:
  * Active P0 goals with ``>= 3`` consecutive zero-progress days (``high`` severity).
  * Active P1 goals with ``>= 5`` consecutive zero-progress days (``medium`` severity).
  * Scope creep when ``>= 50%`` of trailing 7-day logged effort goes to low-priority
    (``P2``/``P3``/``unaligned``) tasks while active P0/P1 goals are lagging.
- Morning Briefing, Evening Check-In, and Weekly Review reports enriched with Pre-Mortem Shield
  tips from ``app.ledger.shield`` and optional Brier calibration snapshots from ``app.simulation``.
"""
from __future__ import annotations

from datetime import date as calendar_date
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from .store import (
    BriefingRecord,
    CheckInRecord,
    DaemonStore,
    DriftAlertRecord,
    DriftKind,
    DriftSeverity,
    StoredGoal,
    format_iso,
)

P0_STALL_DAYS = 3
P1_STALL_DAYS = 5
SCOPE_CREEP_WINDOW_DAYS = 7
SCOPE_CREEP_MIN_EVENTS = 2
SCOPE_CREEP_RATIO = 0.50

PRIORITY_WEIGHTS: dict[str, float] = {
    "P0": 3.0,
    "P1": 2.0,
    "P2": 1.0,
    "P3": 0.5,
    "unaligned": 0.0,
}


class GoalMomentum(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal_id: str
    title: str
    priority: str
    horizon: str
    status: str
    deadline: str | None = None
    stalled_days: int = Field(..., ge=0)
    current_streak_days: int = Field(..., ge=0)
    longest_streak_days: int = Field(..., ge=0)
    last_progress_date: str | None = None
    progress_7d_delta: float = 0.0
    minutes_7d: int = 0
    metric_completion: float = Field(..., ge=0.0, le=1.0)
    checkpoint_completion: float = Field(..., ge=0.0, le=1.0)


class DriftFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert_key: str
    kind: DriftKind
    goal_id: str | None = None
    severity: DriftSeverity
    stalled_days: int = Field(default=0, ge=0)
    message: str
    recommended_action: str


class PreMortemTip(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["decision_ledger", "anti_goal", "drift_guard"]
    decision_id: str | None = None
    severity: Literal["high", "medium", "low"]
    rule: str
    tip: str


class DriftSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    as_of: str
    alignment_score: float = Field(..., ge=0.0, le=100.0)
    global_streak_days: int = Field(..., ge=0)
    longest_global_streak_days: int = Field(..., ge=0)
    high_priority_share_7d: float = Field(..., ge=0.0, le=1.0)
    low_priority_share_7d: float = Field(..., ge=0.0, le=1.0)
    active_alerts: list[DriftAlertRecord] = Field(default_factory=list)
    resolved_alerts_count: int = Field(default=0, ge=0)
    goals: list[GoalMomentum] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Pure Domain Calculations (AGENTS.md R13)
# ---------------------------------------------------------------------------


def _goal_metric_completion(goal: Mapping[str, Any]) -> float:
    metrics = goal.get("leading_metrics") or []
    if not metrics:
        return 0.0
    ratios: list[float] = []
    for m in metrics:
        target = float(m.get("target") or 0.0)
        current = m.get("current")
        if target <= 0 or current is None:
            ratios.append(0.0)
        else:
            ratios.append(max(0.0, min(1.0, float(current) / target)))
    return round(sum(ratios) / len(ratios), 4)


def _goal_checkpoint_completion(goal: Mapping[str, Any]) -> float:
    checkpoints = goal.get("checkpoints") or []
    if not checkpoints:
        return 0.0
    done = sum(1 for cp in checkpoints if bool(cp.get("done")))
    return round(done / len(checkpoints), 4)


def _consecutive_streak(dates: Sequence[calendar_date], as_of: calendar_date) -> tuple[int, int]:
    """Return ``(current_streak_days, longest_streak_days)`` for sorted unique progress dates <= ``as_of``."""
    unique = sorted({d for d in dates if d <= as_of})
    if not unique:
        return 0, 0

    longest = 1
    run = 1
    for i in range(1, len(unique)):
        if (unique[i] - unique[i - 1]).days == 1:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 1

    # Current streak holds if progress was logged today or yesterday (day still in progress).
    last = unique[-1]
    if (as_of - last).days > 1:
        return 0, longest

    current = 1
    idx = len(unique) - 1
    while idx > 0 and (unique[idx] - unique[idx - 1]).days == 1:
        current += 1
        idx -= 1
    return current, longest


def stalled_days_for_goal(
    goal: StoredGoal,
    checkins: Sequence[CheckInRecord],
    as_of: calendar_date,
) -> tuple[int, calendar_date | None]:
    """Compute consecutive zero-progress calendar days for ``goal`` as of ``as_of``."""
    if goal.status != "active":
        return 0, None

    goal_checkins = [
        c for c in checkins
        if c.goal_id == goal.id and calendar_date.fromisoformat(c.checkin_date) <= as_of
    ]
    progress_dates = [
        calendar_date.fromisoformat(c.checkin_date)
        for c in goal_checkins
        if c.progress_delta > 0
    ]
    if progress_dates:
        last_progress = max(progress_dates)
        return max(0, (as_of - last_progress).days), last_progress

    # No progress ever logged yet: count elapsed days since goal creation or explicit zero-progress days.
    days_since_created = max(0, (as_of - goal.created_date).days)
    explicit_zero_dates = {
        calendar_date.fromisoformat(c.checkin_date)
        for c in goal_checkins
        if c.progress_delta <= 0
    }
    return max(days_since_created, len(explicit_zero_dates)), None


def compute_goal_momentum(
    goals: Sequence[StoredGoal],
    checkins: Sequence[CheckInRecord],
    as_of: calendar_date,
) -> list[GoalMomentum]:
    """Compute per-goal streak, stalled days, trailing 7-day output, and completion ratios."""
    window_start = as_of - timedelta(days=SCOPE_CREEP_WINDOW_DAYS - 1)
    result: list[GoalMomentum] = []
    for item in goals:
        stalled, last_prog = stalled_days_for_goal(item, checkins, as_of)
        prog_dates = [
            calendar_date.fromisoformat(c.checkin_date)
            for c in checkins
            if c.goal_id == item.id and c.progress_delta > 0 and calendar_date.fromisoformat(c.checkin_date) <= as_of
        ]
        cur_streak, best_streak = _consecutive_streak(prog_dates, as_of)
        recent = [
            c for c in checkins
            if c.goal_id == item.id
            and window_start <= calendar_date.fromisoformat(c.checkin_date) <= as_of
        ]
        result.append(
            GoalMomentum(
                goal_id=item.id,
                title=item.title,
                priority=item.priority,
                horizon=item.horizon,
                status=item.status,
                deadline=item.goal.get("deadline"),
                stalled_days=stalled,
                current_streak_days=cur_streak,
                longest_streak_days=best_streak,
                last_progress_date=last_prog.isoformat() if last_prog is not None else None,
                progress_7d_delta=round(sum(c.progress_delta for c in recent), 4),
                minutes_7d=sum(c.minutes_spent for c in recent),
                metric_completion=_goal_metric_completion(item.goal),
                checkpoint_completion=_goal_checkpoint_completion(item.goal),
            )
        )
    return result


def compute_priority_shares(
    checkins: Sequence[CheckInRecord],
    as_of: calendar_date,
    *,
    window_days: int = SCOPE_CREEP_WINDOW_DAYS,
) -> tuple[float, float, int, int]:
    """Return ``(high_priority_share, low_priority_share, total_events, total_minutes)`` over trailing window."""
    window_start = as_of - timedelta(days=max(1, window_days) - 1)
    recent = [
        c for c in checkins
        if window_start <= calendar_date.fromisoformat(c.checkin_date) <= as_of
    ]
    if not recent:
        return 0.0, 0.0, 0, 0

    total_minutes = sum(c.minutes_spent for c in recent)
    use_minutes = total_minutes > 0

    high_effort = 0.0
    low_effort = 0.0
    for c in recent:
        effort = float(c.minutes_spent) if use_minutes else 1.0
        if c.task_priority in ("P0", "P1"):
            high_effort += effort
        else:
            low_effort += effort

    total_effort = high_effort + low_effort
    if total_effort <= 0:
        return 0.0, 0.0, len(recent), total_minutes
    return (
        round(high_effort / total_effort, 4),
        round(low_effort / total_effort, 4),
        len(recent),
        total_minutes,
    )


def compute_alignment_score(
    goals: Sequence[StoredGoal],
    momentum: Sequence[GoalMomentum],
    checkins: Sequence[CheckInRecord],
    as_of: calendar_date,
) -> float:
    """Compute a 0.0-100.0 Goal Alignment Score for active goals as of ``as_of``."""
    active_goals = [g for g in goals if g.status == "active"]
    if not active_goals:
        return 100.0

    high_share, low_share, recent_events, _ = compute_priority_shares(checkins, as_of)
    mom_by_id = {m.goal_id: m for m in momentum}

    # 1. Momentum score (weighted across active P0/P1/P2/P3 goals; stalled days decay smoothly).
    weighted_momentum_sum = 0.0
    weight_total = 0.0
    completion_scores: list[float] = []
    for g in active_goals:
        w = PRIORITY_WEIGHTS.get(g.priority, 1.0)
        m = mom_by_id[g.id]
        threshold = P0_STALL_DAYS if g.priority == "P0" else (P1_STALL_DAYS if g.priority == "P1" else 7)
        if m.stalled_days == 0:
            health = 1.0
        elif m.stalled_days >= threshold:
            health = max(0.0, 0.25 - 0.08 * (m.stalled_days - threshold))
        else:
            health = 1.0 - (0.65 * (m.stalled_days / threshold))
        weighted_momentum_sum += w * health
        weight_total += w

        has_metrics = bool(g.goal.get("leading_metrics"))
        has_cps = bool(g.goal.get("checkpoints"))
        if has_metrics and has_cps:
            completion_scores.append(0.5 * m.metric_completion + 0.5 * m.checkpoint_completion)
        elif has_metrics:
            completion_scores.append(m.metric_completion)
        elif has_cps:
            completion_scores.append(m.checkpoint_completion)

    momentum_ratio = (weighted_momentum_sum / weight_total) if weight_total > 0 else 0.0
    completion_ratio = (sum(completion_scores) / len(completion_scores)) if completion_scores else 0.0

    # 2. Priority focus score (if no check-ins logged yet, default to momentum_ratio so day-0 isn't penalized unfairly).
    focus_ratio = high_share if recent_events > 0 else momentum_ratio

    # Penalty when explicit scope creep dominates recent effort.
    creep_penalty = 10.0 * max(0.0, low_share - SCOPE_CREEP_RATIO) if recent_events >= SCOPE_CREEP_MIN_EVENTS else 0.0

    raw = (45.0 * focus_ratio) + (35.0 * momentum_ratio) + (20.0 * completion_ratio) - creep_penalty
    return round(max(0.0, min(100.0, raw)), 2)


def detect_drift_findings(
    goals: Sequence[StoredGoal],
    momentum: Sequence[GoalMomentum],
    checkins: Sequence[CheckInRecord],
    as_of: calendar_date,
) -> list[DriftFinding]:
    """Pure goal-drift detector: flags P0/P1 stalls and low-priority scope creep."""
    findings: list[DriftFinding] = []
    mom_by_id = {m.goal_id: m for m in momentum}
    active_high: list[tuple[StoredGoal, GoalMomentum]] = []

    for g in goals:
        if g.status != "active":
            continue
        m = mom_by_id[g.id]
        if g.priority in ("P0", "P1"):
            active_high.append((g, m))

        if g.priority == "P0" and m.stalled_days >= P0_STALL_DAYS:
            findings.append(
                DriftFinding(
                    alert_key=f"stall:{g.id}",
                    kind="goal_stall",
                    goal_id=g.id,
                    severity="high",
                    stalled_days=m.stalled_days,
                    message=(
                        f"P0 goal '{g.title}' ({g.id}) has {m.stalled_days} consecutive zero-progress days "
                        f"(threshold: {P0_STALL_DAYS}d)."
                    ),
                    recommended_action=(
                        f"Schedule a protected 60-minute deep-work block today on '{g.title}' and log a measurable "
                        "checkpoint before starting any P2/P3 tasks."
                    ),
                )
            )
        elif g.priority == "P1" and m.stalled_days >= P1_STALL_DAYS:
            findings.append(
                DriftFinding(
                    alert_key=f"stall:{g.id}",
                    kind="goal_stall",
                    goal_id=g.id,
                    severity="medium",
                    stalled_days=m.stalled_days,
                    message=(
                        f"P1 goal '{g.title}' ({g.id}) has {m.stalled_days} consecutive zero-progress days "
                        f"(threshold: {P1_STALL_DAYS}d)."
                    ),
                    recommended_action=(
                        f"Advance one leading metric or checkpoint on '{g.title}' within the next 24 hours "
                        "or explicitly defer it."
                    ),
                )
            )

    high_share, low_share, recent_events, total_minutes = compute_priority_shares(checkins, as_of)
    lagging_high = [m for _, m in active_high if m.stalled_days >= 1]
    if (
        active_high
        and (recent_events >= SCOPE_CREEP_MIN_EVENTS or total_minutes >= 60)
        and low_share >= SCOPE_CREEP_RATIO
        and (lagging_high or low_share > high_share)
    ):
        pct = round(low_share * 100.0, 1)
        severity: DriftSeverity = "high" if low_share >= 0.70 or any(m.stalled_days >= P0_STALL_DAYS for m in lagging_high) else "medium"
        findings.append(
            DriftFinding(
                alert_key="scope_creep:active",
                kind="scope_creep",
                goal_id=lagging_high[0].goal_id if lagging_high else active_high[0][0].id,
                severity=severity,
                stalled_days=max((m.stalled_days for m in lagging_high), default=0),
                message=(
                    f"Scope creep detected: {pct}% of trailing {SCOPE_CREEP_WINDOW_DAYS}-day effort went to "
                    f"P2/P3/unaligned work while {len(active_high)} active P0/P1 goal(s) need focus."
                ),
                recommended_action=(
                    "Freeze P2/P3 and unaligned side-quests until active P0 goals log positive progress today."
                ),
            )
        )

    return findings


def collect_premortem_tips(
    goals: Sequence[StoredGoal],
    findings: Sequence[DriftFinding],
    *,
    ledger_store: Any | None = None,
    max_tips: int = 4,
) -> list[PreMortemTip]:
    """Gather Pre-Mortem Shield guardrails from the Decision Ledger, anti-goals, and active drift."""
    tips: list[PreMortemTip] = []
    seen_rules: set[str] = set()

    # 1. Cross-check the owner's Decision & Mistake Ledger via app.ledger.shield when available.
    if ledger_store is not None:
        try:
            from ..ledger.shield import check_premortem

            parts: list[str] = []
            tags: list[str] = []
            for g in goals:
                if g.status == "active" and g.priority in ("P0", "P1"):
                    parts.append(f"{g.title}: {g.goal.get('why_it_matters', '')}")
            for f in findings:
                parts.append(f.message)
                if f.kind == "scope_creep":
                    tags.extend(["scope-creep", "parallel-work", "focus"])
                elif f.kind == "goal_stall":
                    tags.extend(["focus", "mvp", "execution"])

            proposal = " | ".join(parts).strip() or "Weekly goal execution and focus plan"
            report = check_premortem(proposal, tags=tags, k=max_tips, store=ledger_store, min_score=0.14)
            for warning in report.warnings:
                rule = (warning.rule_for_next_time or warning.mandatory_check).strip()
                if not rule or rule in seen_rules:
                    continue
                seen_rules.add(rule)
                tips.append(
                    PreMortemTip(
                        source="decision_ledger",
                        decision_id=warning.decision_id,
                        severity=warning.severity,
                        rule=rule,
                        tip=f"Pre-Mortem Shield [{warning.decision_id}]: {rule}",
                    )
                )
        except Exception:
            # Never fail a briefing if the optional ledger store is unavailable.
            pass

    # 2. Surface anti-goals from active P0/P1 goals as hard boundaries.
    for g in goals:
        if len(tips) >= max_tips:
            break
        if g.status != "active" or g.priority not in ("P0", "P1"):
            continue
        for anti in g.goal.get("anti_goals") or []:
            rule = f"Do not sacrifice: {anti}"
            if rule in seen_rules:
                continue
            seen_rules.add(rule)
            tips.append(
                PreMortemTip(
                    source="anti_goal",
                    decision_id=None,
                    severity="medium",
                    rule=rule,
                    tip=f"Anti-goal guardrail ({g.id}): protect '{anti}' while pushing '{g.title}'.",
                )
            )
            if len(tips) >= max_tips:
                break

    # 3. Fallback drift-guard tip if no ledger or anti-goal rules matched yet.
    if not tips and findings:
        first = findings[0]
        tips.append(
            PreMortemTip(
                source="drift_guard",
                decision_id=None,
                severity=first.severity,
                rule=first.recommended_action,
                tip=f"Pre-Mortem Shield: {first.recommended_action}",
            )
        )
    elif not tips:
        tips.append(
            PreMortemTip(
                source="drift_guard",
                decision_id=None,
                severity="low",
                rule="Finish the top P0 checkpoint before opening new side tasks.",
                tip="Pre-Mortem Shield: Finish the top P0 checkpoint before opening new side tasks.",
            )
        )

    return tips[:max_tips]


# ---------------------------------------------------------------------------
# Stateful Goal-GPS Engine (Store + Optional Ledger & Simulation Calibration)
# ---------------------------------------------------------------------------


class GoalGpsEngine:
    """Orchestrates drift reconciliation and Morning / Evening / Weekly report generation."""

    def __init__(
        self,
        store: DaemonStore,
        *,
        ledger_store: Any | None = None,
        simulation_store: Any | None = None,
    ) -> None:
        self.store = store
        self.ledger_store = ledger_store
        self.simulation_store = simulation_store

    def evaluate_drift(self, as_of: datetime | None = None, *, sync_store: bool = True) -> DriftSnapshot:
        """Compute alignment, streaks, and drift as of ``as_of``; optionally reconcile SQLite drift alerts."""
        now_dt = datetime.now(timezone.utc) if as_of is None else as_of
        ref_date = now_dt.date()
        goals = self.store.list_goals()
        checkins = self.store.list_checkins(until_date=ref_date.isoformat(), limit=2000)

        momentum = compute_goal_momentum(goals, checkins, ref_date)
        high_share, low_share, _, _ = compute_priority_shares(checkins, ref_date)
        alignment = compute_alignment_score(goals, momentum, checkins, ref_date)
        findings = detect_drift_findings(goals, momentum, checkins, ref_date)

        # Global streak counts any day with positive progress toward an active goal.
        active_ids = {g.id for g in goals if g.status == "active"}
        global_prog_dates = [
            calendar_date.fromisoformat(c.checkin_date)
            for c in checkins
            if c.progress_delta > 0 and (c.goal_id in active_ids or c.task_priority in ("P0", "P1"))
        ]
        global_streak, longest_global = _consecutive_streak(global_prog_dates, ref_date)

        resolved_count = 0
        if sync_store:
            active_keys = {f.alert_key for f in findings}
            for f in findings:
                self.store.upsert_drift_alert(
                    alert_key=f.alert_key,
                    kind=f.kind,
                    goal_id=f.goal_id,
                    severity=f.severity,
                    stalled_days=f.stalled_days,
                    message=f.message,
                    recommended_action=f.recommended_action,
                    now=now_dt,
                )
            for existing in self.store.list_drift_alerts(active_only=True):
                if existing.alert_key not in active_keys:
                    if self.store.resolve_drift_alert(existing.alert_key, now=now_dt):
                        resolved_count += 1
            active_alerts = self.store.list_drift_alerts(active_only=True)
        else:
            now_iso = format_iso(now_dt)
            active_alerts = [
                DriftAlertRecord(
                    id=0,
                    alert_key=f.alert_key,
                    kind=f.kind,
                    goal_id=f.goal_id,
                    severity=f.severity,
                    status="active",
                    stalled_days=f.stalled_days,
                    message=f.message,
                    recommended_action=f.recommended_action,
                    detected_at=now_iso,
                    updated_at=now_iso,
                    resolved_at=None,
                )
                for f in findings
            ]

        return DriftSnapshot(
            as_of=format_iso(now_dt),
            alignment_score=alignment,
            global_streak_days=global_streak,
            longest_global_streak_days=longest_global,
            high_priority_share_7d=high_share,
            low_priority_share_7d=low_share,
            active_alerts=active_alerts,
            resolved_alerts_count=resolved_count,
            goals=momentum,
        )

    def _calibration_snapshot(self) -> dict[str, Any] | None:
        if self.simulation_store is None:
            return None
        try:
            from ..simulation.calibration import calibration_report_for_store

            report = calibration_report_for_store(self.simulation_store)
            return {
                "resolved_receipts": report.resolved_receipts,
                "overall_brier": report.overall_brier,
                "trend": report.trend,
            }
        except Exception:
            return None

    def generate_morning_briefing(
        self,
        as_of: datetime,
        *,
        scheduled_for: datetime | None = None,
    ) -> tuple[BriefingRecord, bool]:
        """Generate and idempotently persist the daily Morning Briefing for ``as_of.date()``."""
        period_key = as_of.date().isoformat()
        existing = self.store.get_briefing("morning_briefing", period_key)
        if existing is not None:
            return existing, False

        snapshot = self.evaluate_drift(as_of, sync_store=True)
        goals = self.store.list_goals()
        findings = [
            DriftFinding(
                alert_key=a.alert_key,
                kind=a.kind,
                goal_id=a.goal_id,
                severity=a.severity,
                stalled_days=a.stalled_days,
                message=a.message,
                recommended_action=a.recommended_action,
            )
            for a in snapshot.active_alerts
        ]
        tips = collect_premortem_tips(goals, findings, ledger_store=self.ledger_store, max_tips=3)
        top_priorities = [
            {
                "goal_id": m.goal_id,
                "title": m.title,
                "priority": m.priority,
                "deadline": m.deadline,
                "stalled_days": m.stalled_days,
                "metric_completion": m.metric_completion,
            }
            for m in snapshot.goals
            if m.status == "active"
        ][:3]

        north_star = self.store.get_north_star()
        drift_clause = (
            f"{len(snapshot.active_alerts)} active drift alert(s) require immediate correction."
            if snapshot.active_alerts
            else "No active goal drift detected."
        )
        focus_names = ", ".join(p["title"] for p in top_priorities) or "Define an active P0 goal"
        summary = (
            f"Morning Briefing ({period_key}) | Alignment {snapshot.alignment_score:.1f}/100 | "
            f"Streak {snapshot.global_streak_days}d | Top Focus: {focus_names}. {drift_clause}"
        )
        payload = {
            "north_star": north_star,
            "date": period_key,
            "alignment_score": snapshot.alignment_score,
            "global_streak_days": snapshot.global_streak_days,
            "top_priorities": top_priorities,
            "drift_alerts": [a.model_dump(mode="json") for a in snapshot.active_alerts],
            "premortem_tips": [t.model_dump(mode="json") for t in tips],
        }
        return self.store.save_briefing(
            kind="morning_briefing",
            period_key=period_key,
            scheduled_for=format_iso(scheduled_for or as_of),
            generated_at=format_iso(as_of),
            alignment_score=snapshot.alignment_score,
            summary=summary,
            payload=payload,
        )

    def generate_evening_checkin(
        self,
        as_of: datetime,
        *,
        scheduled_for: datetime | None = None,
    ) -> tuple[BriefingRecord, bool]:
        """Generate and idempotently persist the daily Evening Check-In for ``as_of.date()``."""
        period_key = as_of.date().isoformat()
        existing = self.store.get_briefing("evening_checkin", period_key)
        if existing is not None:
            return existing, False

        snapshot = self.evaluate_drift(as_of, sync_store=True)
        today_checkins = self.store.list_checkins(since_date=period_key, until_date=period_key, limit=200)
        minutes_today = sum(c.minutes_spent for c in today_checkins)
        progressed_ids = sorted({c.goal_id for c in today_checkins if c.goal_id and c.progress_delta > 0})
        untouched_p0 = [
            m.goal_id
            for m in snapshot.goals
            if m.status == "active" and m.priority == "P0" and m.goal_id not in progressed_ids
        ]

        summary = (
            f"Evening Check-In ({period_key}) | {len(today_checkins)} log(s), {minutes_today} min | "
            f"Alignment {snapshot.alignment_score:.1f}/100 | Streak {snapshot.global_streak_days}d | "
            f"Untouched P0 goals: {len(untouched_p0)}."
        )
        payload = {
            "date": period_key,
            "alignment_score": snapshot.alignment_score,
            "global_streak_days": snapshot.global_streak_days,
            "checkins_today": len(today_checkins),
            "minutes_today": minutes_today,
            "progressed_goal_ids": progressed_ids,
            "untouched_p0_goal_ids": untouched_p0,
            "drift_alerts": [a.model_dump(mode="json") for a in snapshot.active_alerts],
        }
        return self.store.save_briefing(
            kind="evening_checkin",
            period_key=period_key,
            scheduled_for=format_iso(scheduled_for or as_of),
            generated_at=format_iso(as_of),
            alignment_score=snapshot.alignment_score,
            summary=summary,
            payload=payload,
        )

    def generate_weekly_review(
        self,
        as_of: datetime,
        *,
        scheduled_for: datetime | None = None,
    ) -> tuple[BriefingRecord, bool]:
        """Generate and idempotently persist the Weekly Review for the ISO week of ``as_of``."""
        iso_year, iso_week, _ = as_of.date().isocalendar()
        period_key = f"{iso_year}-W{iso_week:02d}"
        existing = self.store.get_briefing("weekly_review", period_key)
        if existing is not None:
            return existing, False

        snapshot = self.evaluate_drift(as_of, sync_store=True)
        goals = self.store.list_goals()
        week_end = as_of.date()
        week_start = week_end - timedelta(days=6)
        week_checkins = self.store.list_checkins(
            since_date=week_start.isoformat(),
            until_date=week_end.isoformat(),
            limit=2000,
        )

        minutes_by_priority: dict[str, int] = {"P0": 0, "P1": 0, "P2": 0, "P3": 0, "unaligned": 0}
        checkins_by_priority: dict[str, int] = {"P0": 0, "P1": 0, "P2": 0, "P3": 0, "unaligned": 0}
        for c in week_checkins:
            minutes_by_priority[c.task_priority] = minutes_by_priority.get(c.task_priority, 0) + c.minutes_spent
            checkins_by_priority[c.task_priority] = checkins_by_priority.get(c.task_priority, 0) + 1

        all_alerts = self.store.list_drift_alerts(active_only=False)
        findings = [
            DriftFinding(
                alert_key=a.alert_key,
                kind=a.kind,
                goal_id=a.goal_id,
                severity=a.severity,
                stalled_days=a.stalled_days,
                message=a.message,
                recommended_action=a.recommended_action,
            )
            for a in snapshot.active_alerts
        ]
        tips = collect_premortem_tips(goals, findings, ledger_store=self.ledger_store, max_tips=4)
        calibration = self._calibration_snapshot()

        summary = (
            f"Weekly Review ({period_key}, {week_start.isoformat()}..{week_end.isoformat()}) | "
            f"Alignment {snapshot.alignment_score:.1f}/100 | "
            f"P0/P1 Share {snapshot.high_priority_share_7d * 100:.0f}% | "
            f"Active Drift Alerts: {len(snapshot.active_alerts)} | "
            f"Total Logs: {len(week_checkins)}."
        )
        payload = {
            "iso_week": period_key,
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            "north_star": self.store.get_north_star(),
            "alignment_score": snapshot.alignment_score,
            "global_streak_days": snapshot.global_streak_days,
            "longest_global_streak_days": snapshot.longest_global_streak_days,
            "high_priority_share_7d": snapshot.high_priority_share_7d,
            "low_priority_share_7d": snapshot.low_priority_share_7d,
            "total_checkins": len(week_checkins),
            "minutes_by_priority": minutes_by_priority,
            "checkins_by_priority": checkins_by_priority,
            "goals": [m.model_dump(mode="json") for m in snapshot.goals],
            "active_drift_alerts": [a.model_dump(mode="json") for a in snapshot.active_alerts],
            "resolved_drift_alerts": [a.model_dump(mode="json") for a in all_alerts if a.status == "resolved"],
            "premortem_tips": [t.model_dump(mode="json") for t in tips],
            "calibration": calibration,
        }
        return self.store.save_briefing(
            kind="weekly_review",
            period_key=period_key,
            scheduled_for=format_iso(scheduled_for or as_of),
            generated_at=format_iso(as_of),
            alignment_score=snapshot.alignment_score,
            summary=summary,
            payload=payload,
        )
