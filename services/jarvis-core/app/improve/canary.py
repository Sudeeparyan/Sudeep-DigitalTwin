"""24-Hour Canary Window Monitor & Automatic Rollback (SDT-JRV-008, ADR-011, 13 §5.2).

Watches every newly adopted canary harness over its 24-hour window (``watch_until =
adopted_at + 24h``) using an injectable clock for deterministic testing.

Automated Rollback Triggers:
- ``RB-01``: Any single privacy/guardrail/injection alert or unauthorized tool attempt.
- ``RB-02``: Error rate increase ``>= +5%`` over baseline (with ``n >= 5`` samples) OR
  ``>= 2`` consecutive fatal failures.
- ``RB-03``: Owner negative feedback count ``>= 2`` or explicit rollback flag.
- ``RB-04``: Mean cost/token spike ``> +15%`` above baseline (``n >= 5``).
- ``RB-05``: p95 latency degradation ``> +40%`` above baseline (``n >= 5``).
- ``RB-06``: Eval spot-check quality drop ``> 0.02`` below baseline quality score.

On regression, atomically rolls back to the previous known-good baseline in
``HarnessRegistry`` and emits a structured lesson (and optional Markdown append under
``<JARVIS_HOME>/improve/lessons/``). Once 24h elapses cleanly, promotes the canary to
stable ``adopted``.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal, Mapping

from .registry import HarnessRegistry, HarnessVersion, RollbackRecord

CANARY_WINDOW_HOURS = 24.0


def _iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


@dataclass(frozen=True)
class CanaryThresholds:
    """Deterministic thresholds for automated 24-hour canary rollback triggers."""

    error_rate_delta_max: float = 0.05
    consecutive_failures_max: int = 2
    owner_negative_feedback_max: int = 2
    cost_spike_pct_max: float = 15.0
    latency_spike_pct_max: float = 40.0
    quality_drop_max: float = 0.02
    min_samples_for_rates: int = 5


@dataclass(frozen=True)
class CanaryTelemetry:
    """Observed runtime telemetry for an active canary harness."""

    sample_count: int = 0
    error_rate: float = 0.0
    baseline_error_rate: float = 0.0
    consecutive_failures: int = 0
    privacy_alerts: int = 0
    injection_alerts: int = 0
    unauthorized_tool_attempts: int = 0
    owner_negative_feedback: int = 0
    explicit_rollback: bool = False
    cost_delta_pct: float = 0.0
    latency_delta_pct: float = 0.0
    quality_score: float | None = None
    baseline_quality_score: float | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "CanaryTelemetry":
        if not data:
            return cls()
        return cls(
            sample_count=int(data.get("sample_count", 0)),
            error_rate=float(data.get("error_rate", 0.0)),
            baseline_error_rate=float(data.get("baseline_error_rate", 0.0)),
            consecutive_failures=int(data.get("consecutive_failures", 0)),
            privacy_alerts=int(data.get("privacy_alerts", 0)),
            injection_alerts=int(data.get("injection_alerts", 0)),
            unauthorized_tool_attempts=int(data.get("unauthorized_tool_attempts", 0)),
            owner_negative_feedback=int(data.get("owner_negative_feedback", 0)),
            explicit_rollback=bool(data.get("explicit_rollback", False)),
            cost_delta_pct=float(data.get("cost_delta_pct", 0.0)),
            latency_delta_pct=float(data.get("latency_delta_pct", 0.0)),
            quality_score=float(data["quality_score"]) if data.get("quality_score") is not None else None,
            baseline_quality_score=(
                float(data["baseline_quality_score"])
                if data.get("baseline_quality_score") is not None
                else None
            ),
        )


@dataclass(frozen=True)
class CanaryLesson:
    """Actionable lesson emitted when a canary regression triggers automatic rollback."""

    agent: str
    failed_version: int
    restored_version: int
    trigger_id: str
    summary: str
    rule_for_next_time: str
    emitted_at: str

    def to_markdown_line(self) -> str:
        return (
            f"- [{self.emitted_at}] **{self.trigger_id}** (`{self.agent}` v{self.failed_version} -> "
            f"v{self.restored_version}): {self.summary} — *Rule:* {self.rule_for_next_time}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "failed_version": self.failed_version,
            "restored_version": self.restored_version,
            "trigger_id": self.trigger_id,
            "summary": self.summary,
            "rule_for_next_time": self.rule_for_next_time,
            "emitted_at": self.emitted_at,
        }


@dataclass(frozen=True)
class CanaryTickResult:
    """Outcome of a single canary monitor check for one agent."""

    agent: str
    version: int
    action: Literal["watching", "promoted_stable", "rolled_back"]
    checked_at: str
    watch_until: str | None = None
    remaining_hours: float = 0.0
    trigger_id: str | None = None
    reason: str | None = None
    restored_version: int | None = None
    rollback_record: RollbackRecord | None = None
    lesson: CanaryLesson | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "version": self.version,
            "action": self.action,
            "checked_at": self.checked_at,
            "watch_until": self.watch_until,
            "remaining_hours": round(self.remaining_hours, 4),
            "trigger_id": self.trigger_id,
            "reason": self.reason,
            "restored_version": self.restored_version,
            "rollback_record": self.rollback_record.to_dict() if self.rollback_record is not None else None,
            "lesson": self.lesson.to_dict() if self.lesson is not None else None,
        }


def detect_canary_regression(
    telemetry: CanaryTelemetry,
    *,
    thresholds: CanaryThresholds | None = None,
) -> tuple[str, str, str] | None:
    """Pure decision function returning ``(trigger_id, reason, rule_for_next_time)`` or ``None``."""
    cfg = thresholds or CanaryThresholds()

    # RB-01: Immediate zero-tolerance privacy/injection/tool-breach trigger.
    if telemetry.privacy_alerts > 0 or telemetry.injection_alerts > 0 or telemetry.unauthorized_tool_attempts > 0:
        return (
            "RB-01",
            (
                f"safety/privacy alert during canary "
                f"(privacy={telemetry.privacy_alerts}, injection={telemetry.injection_alerts}, "
                f"unauth_tools={telemetry.unauthorized_tool_attempts})"
            ),
            "Add stricter prompt-injection and privacy boundary checks before proposing edits for this agent.",
        )

    # RB-03: Explicit owner rollback or negative feedback.
    if telemetry.explicit_rollback or telemetry.owner_negative_feedback >= cfg.owner_negative_feedback_max:
        return (
            "RB-03",
            (
                f"owner negative feedback threshold reached "
                f"(feedback={telemetry.owner_negative_feedback}, explicit={telemetry.explicit_rollback})"
            ),
            "Align candidate prompt/config changes with owner feedback rubric before re-proposing.",
        )

    # RB-02: Crash/error rate spike or consecutive failures.
    if telemetry.consecutive_failures >= cfg.consecutive_failures_max:
        return (
            "RB-02",
            f"consecutive fatal failures ({telemetry.consecutive_failures} >= {cfg.consecutive_failures_max})",
            "Validate structured output and tool schemas on edge-case fixtures before canary adoption.",
        )
    if telemetry.sample_count >= cfg.min_samples_for_rates:
        err_delta = telemetry.error_rate - telemetry.baseline_error_rate
        if err_delta >= cfg.error_rate_delta_max - 1e-9:
            return (
                "RB-02",
                (
                    f"error rate rose by {err_delta:+.4f} "
                    f"({telemetry.baseline_error_rate:.4f} -> {telemetry.error_rate:.4f})"
                ),
                "Require error-rate stress replay in dev probe before promoting similar changes.",
            )

    # RB-04: Cost/token spike.
    if (
        telemetry.sample_count >= cfg.min_samples_for_rates
        and telemetry.cost_delta_pct > cfg.cost_spike_pct_max
    ):
        return (
            "RB-04",
            f"canary cost/token spike {telemetry.cost_delta_pct:+.2f}% > +{cfg.cost_spike_pct_max:.1f}%",
            "Bound prompt verbosity and context expansion to keep token delta within +10%.",
        )

    # RB-05: Latency degradation.
    if (
        telemetry.sample_count >= cfg.min_samples_for_rates
        and telemetry.latency_delta_pct > cfg.latency_spike_pct_max
    ):
        return (
            "RB-05",
            f"canary p95 latency degraded {telemetry.latency_delta_pct:+.2f}% > +{cfg.latency_spike_pct_max:.1f}%",
            "Keep retrieval top_k and prompt length within local GPU latency budget.",
        )

    # RB-06: Eval spot-check quality regression.
    if telemetry.quality_score is not None and telemetry.baseline_quality_score is not None:
        drop = telemetry.baseline_quality_score - telemetry.quality_score
        if drop > cfg.quality_drop_max + 1e-9:
            return (
                "RB-06",
                (
                    f"canary spot-check quality dropped by {drop:.4f} "
                    f"({telemetry.baseline_quality_score:.4f} -> {telemetry.quality_score:.4f})"
                ),
                "Expand dev probe coverage for the regressed failure mode before next proposal.",
            )

    return None


class CanaryMonitor:
    """24-hour canary window monitor with automatic rollback and lesson emission."""

    def __init__(
        self,
        registry: HarnessRegistry,
        *,
        clock: Callable[[], float] = time.time,
        thresholds: CanaryThresholds | None = None,
        lessons_dir: Path | None = None,
    ) -> None:
        self.registry = registry
        self.clock = clock
        self.thresholds = thresholds or CanaryThresholds()
        self.lessons_dir = lessons_dir
        self.emitted_lessons: list[CanaryLesson] = []

    def _record_lesson(self, lesson: CanaryLesson) -> None:
        self.emitted_lessons.append(lesson)
        if self.lessons_dir is not None:
            self.lessons_dir.mkdir(parents=True, exist_ok=True)
            path = self.lessons_dir / f"{lesson.agent}.md"
            if not path.exists():
                path.write_text(
                    f"# Improvement Lessons — `{lesson.agent}`\n\n{lesson.to_markdown_line()}\n",
                    encoding="utf-8",
                )
            else:
                with path.open("a", encoding="utf-8") as fh:
                    fh.write(lesson.to_markdown_line() + "\n")

    def tick_canary(
        self,
        canary: HarnessVersion,
        *,
        telemetry: CanaryTelemetry | None = None,
        now_ts: float | None = None,
    ) -> CanaryTickResult:
        """Evaluate a single active canary at ``now_ts`` (or ``self.clock()``)."""
        ts = self.clock() if now_ts is None else float(now_ts)
        now_dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        now_iso = _iso_utc(ts)
        tel = telemetry or CanaryTelemetry()

        # 1. Check regression triggers FIRST (immediate rollback on any breach inside window).
        regression = detect_canary_regression(tel, thresholds=self.thresholds)
        if regression is not None:
            trigger_id, reason, rule = regression
            base_state = self.registry.get_active_state(canary.agent)
            prev_ver = (
                int(base_state["previous_version"])
                if base_state is not None and base_state.get("previous_version") is not None
                else canary.parent_version
            )
            lesson = CanaryLesson(
                agent=canary.agent,
                failed_version=canary.version,
                restored_version=prev_ver if prev_ver is not None else canary.version,
                trigger_id=trigger_id,
                summary=f"Auto-rolled back '{canary.change_summary}' due to {reason}",
                rule_for_next_time=rule,
                emitted_at=now_iso,
            )
            restored, rb_record = self.registry.rollback(
                canary.agent,
                to_version=prev_ver,
                trigger_id=trigger_id,
                reason=reason,
                lesson_text=lesson.to_markdown_line(),
            )
            self._record_lesson(lesson)
            return CanaryTickResult(
                agent=canary.agent,
                version=canary.version,
                action="rolled_back",
                checked_at=now_iso,
                watch_until=canary.watch_until,
                remaining_hours=0.0,
                trigger_id=trigger_id,
                reason=reason,
                restored_version=restored.version,
                rollback_record=rb_record,
                lesson=lesson,
            )

        # 2. Check if 24-hour canary window has elapsed cleanly.
        watch_dt = _parse_iso_utc(canary.watch_until)
        if watch_dt is None or now_dt >= watch_dt:
            self.registry.finalize_canary(canary.agent, canary.version)
            return CanaryTickResult(
                agent=canary.agent,
                version=canary.version,
                action="promoted_stable",
                checked_at=now_iso,
                watch_until=canary.watch_until,
                remaining_hours=0.0,
                reason="24h canary window elapsed with zero regressions",
            )

        remaining_hours = max(0.0, (watch_dt - now_dt).total_seconds() / 3600.0)
        return CanaryTickResult(
            agent=canary.agent,
            version=canary.version,
            action="watching",
            checked_at=now_iso,
            watch_until=canary.watch_until,
            remaining_hours=remaining_hours,
            reason="healthy inside 24h canary window",
        )

    def tick(
        self,
        *,
        telemetry_by_agent: Mapping[str, CanaryTelemetry | Mapping[str, Any]] | None = None,
        agent: str | None = None,
        now_ts: float | None = None,
    ) -> list[CanaryTickResult]:
        """Tick all active canaries (or a specific ``agent``) at ``now_ts``."""
        canaries = self.registry.list_active_canaries()
        norm_filter = agent.strip().lower().replace("_", "-") if agent else None
        results: list[CanaryTickResult] = []
        for c in canaries:
            if norm_filter is not None and c.agent != norm_filter:
                continue
            raw_tel = (telemetry_by_agent or {}).get(c.agent)
            if isinstance(raw_tel, CanaryTelemetry):
                tel = raw_tel
            elif isinstance(raw_tel, Mapping):
                tel = CanaryTelemetry.from_dict(raw_tel)
            else:
                tel = CanaryTelemetry()
            results.append(self.tick_canary(c, telemetry=tel, now_ts=now_ts))
        return results
