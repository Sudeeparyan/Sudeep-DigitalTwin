"""Outcome resolver, Brier scoring, and weekly calibration analytics (SDT-SIM-002, ADR-008).

Pure domain calibration math (AGENTS.md R13):
- Brier score: ``mean((p - y)^2)`` across resolved predictions (lower is better; 0.0 = perfect,
  0.25 = coin-flip baseline, 1.0 = maximally wrong).
- Weekly ISO-week Brier rollup tracking whether the Digital Twin's calibration improves over time.
- Reliability / calibration buckets measuring predicted probability vs. observed outcome frequency
  and Expected Calibration Error (ECE).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date as calendar_date
from datetime import datetime, timezone
from typing import Any, Literal, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from .engine import (
    ReceiptNotFoundError,
    SimulationError,
    SimulationStore,
    format_rfc3339,
    parse_rfc3339,
    receipt_to_dict,
    validate_receipt,
)


class CalibrationError(SimulationError):
    """Raised when resolving a prediction receipt or computing calibration fails validation."""


class CalibrationBucket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bucket_index: int = Field(..., ge=0)
    label: str
    lower: float = Field(..., ge=0.0, le=1.0)
    upper: float = Field(..., ge=0.0, le=1.0)
    count: int = Field(..., ge=0)
    mean_predicted: float | None = Field(default=None, ge=0.0, le=1.0)
    observed_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    calibration_gap: float | None = Field(default=None, ge=0.0, le=1.0)
    brier: float | None = Field(default=None, ge=0.0, le=1.0)


class WeeklyBrierPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    iso_week: str = Field(..., pattern=r"^[0-9]{4}-W[0-9]{2}$")
    week_start: str = Field(..., pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    resolved_receipts: int = Field(..., ge=1)
    resolved_predictions: int = Field(..., ge=1)
    brier_score: float = Field(..., ge=0.0, le=1.0)


class CalibrationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_receipts: int = Field(..., ge=0)
    resolved_receipts: int = Field(..., ge=0)
    unresolved_receipts: int = Field(..., ge=0)
    resolved_predictions: int = Field(..., ge=0)
    overall_brier: float | None = Field(default=None, ge=0.0, le=1.0)
    expected_calibration_error: float | None = Field(default=None, ge=0.0, le=1.0)
    trend: Literal["improving", "worsening", "flat", "insufficient_data"]
    weekly: list[WeeklyBrierPoint] = Field(default_factory=list)
    buckets: list[CalibrationBucket] = Field(default_factory=list)
    by_mode: dict[str, float] = Field(default_factory=dict)


def _coerce_outcome(value: bool | int | float) -> float:
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)) and value in (0, 1, 0.0, 1.0):
        return float(value)
    raise CalibrationError(f"outcome must be boolean or 0/1, got {value!r}")


def compute_brier_score(pairs: Sequence[tuple[float, bool | int | float]]) -> float:
    """Compute exact Brier score ``mean((p - y)^2)`` over ``(probability, outcome)`` pairs."""
    if not pairs:
        raise CalibrationError("cannot compute Brier score on empty sequence")
    total_sq_err = 0.0
    for prob_raw, outcome_raw in pairs:
        if isinstance(prob_raw, bool) or not isinstance(prob_raw, (int, float)):
            raise CalibrationError(f"probability must be numeric in [0, 1], got {prob_raw!r}")
        p = float(prob_raw)
        if not (0.0 <= p <= 1.0):
            raise CalibrationError(f"probability out of range [0, 1]: {p}")
        y = _coerce_outcome(outcome_raw)
        total_sq_err += (p - y) ** 2
    return float(total_sq_err / len(pairs))


def _prediction_outcome_pairs(receipt_dict: Mapping[str, Any]) -> list[tuple[float, float]]:
    pred_probs = {
        str(p["id"]): float(p["probability"])
        for p in receipt_dict.get("predictions", [])
    }
    outcome = receipt_dict.get("outcome") or {}
    pairs: list[tuple[float, float]] = []
    for item in outcome.get("results", []):
        pid = str(item["prediction_id"])
        if pid not in pred_probs:
            raise CalibrationError(f"result references unknown prediction_id {pid!r}")
        pairs.append((pred_probs[pid], 1.0 if bool(item["happened"]) else 0.0))
    return pairs


def brier_for_receipt(receipt: Any) -> float | None:
    """Return the exact Brier score for a validated ``PredictionReceipt``, or ``None`` if unresolved."""
    doc = receipt_to_dict(receipt)
    pairs = _prediction_outcome_pairs(doc)
    if not pairs:
        return None
    return compute_brier_score(pairs)


def resolve_receipt(
    store: SimulationStore,
    receipt_id: str,
    results: Sequence[Mapping[str, Any] | tuple[str, bool]],
    *,
    resolved_at: str | None = None,
):
    """Resolve falsifiable predictions on ``receipt_id``, compute Brier score, and persist."""
    existing = store.get_receipt(receipt_id)
    if existing is None:
        raise ReceiptNotFoundError(f"receipt_id {receipt_id} not found")
    if not results:
        raise CalibrationError("results must contain at least one prediction outcome")

    doc = receipt_to_dict(existing)
    pred_probs = {str(p["id"]): float(p["probability"]) for p in doc["predictions"]}

    normalized_results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    pairs: list[tuple[float, bool]] = []

    for raw in results:
        if isinstance(raw, Mapping):
            if "prediction_id" not in raw or "happened" not in raw:
                raise CalibrationError("each result mapping requires 'prediction_id' and 'happened'")
            pid = str(raw["prediction_id"])
            happened_raw = raw["happened"]
        elif isinstance(raw, tuple) and len(raw) == 2:
            pid = str(raw[0])
            happened_raw = raw[1]
        else:
            raise CalibrationError(f"unsupported result entry: {raw!r}")

        if not isinstance(happened_raw, bool):
            raise CalibrationError(f"'happened' for {pid!r} must be a boolean, got {happened_raw!r}")
        if pid not in pred_probs:
            raise CalibrationError(
                f"unknown prediction_id {pid!r} for receipt {receipt_id}; expected one of {sorted(pred_probs)}"
            )
        if pid in seen_ids:
            raise CalibrationError(f"duplicate prediction_id {pid!r} in resolution payload")
        seen_ids.add(pid)
        normalized_results.append({"prediction_id": pid, "happened": happened_raw})
        pairs.append((pred_probs[pid], happened_raw))

    if resolved_at is None:
        ts = format_rfc3339(datetime.now(timezone.utc))
    else:
        parse_rfc3339(resolved_at)
        ts = resolved_at

    brier = float(round(compute_brier_score(pairs), 6))
    outcome_payload = {
        "resolved_at": ts,
        "results": normalized_results,
        "brier": brier,
    }
    return store.update_receipt_outcome(receipt_id, outcome_payload)


def build_calibration_report(
    receipts: Sequence[Any],
    *,
    num_buckets: int = 5,
) -> CalibrationReport:
    """Compute overall Brier score, weekly ISO-week series, ECE, and reliability buckets."""
    if num_buckets < 2 or num_buckets > 20:
        raise CalibrationError(f"num_buckets must be in [2, 20], got {num_buckets}")

    docs = [receipt_to_dict(validate_receipt(r)) for r in receipts]
    total_receipts = len(docs)

    all_pairs: list[tuple[float, float]] = []
    mode_pairs: dict[str, list[tuple[float, float]]] = defaultdict(list)
    weekly_pairs: dict[str, list[tuple[float, float]]] = defaultdict(list)
    weekly_receipt_counts: dict[str, int] = defaultdict(int)
    bucket_pairs: list[list[tuple[float, float]]] = [[] for _ in range(num_buckets)]

    resolved_receipts = 0
    for doc in docs:
        outcome = doc["outcome"]
        resolved_at = outcome.get("resolved_at")
        pairs = _prediction_outcome_pairs(doc)
        if not resolved_at or not pairs:
            continue
        resolved_receipts += 1
        dt = parse_rfc3339(resolved_at).astimezone(timezone.utc)
        iso_year, iso_week, _ = dt.isocalendar()
        week_key = f"{iso_year:04d}-W{iso_week:02d}"
        weekly_receipt_counts[week_key] += 1
        mode_key = str(doc["mode"])

        for p, y in pairs:
            all_pairs.append((p, y))
            mode_pairs[mode_key].append((p, y))
            weekly_pairs[week_key].append((p, y))
            idx = min(num_buckets - 1, int(p * num_buckets))
            bucket_pairs[idx].append((p, y))

    unresolved_receipts = total_receipts - resolved_receipts
    resolved_predictions = len(all_pairs)
    overall_brier = round(compute_brier_score(all_pairs), 6) if all_pairs else None

    buckets: list[CalibrationBucket] = []
    ece_weighted = 0.0
    width = 1.0 / num_buckets
    for idx in range(num_buckets):
        lo = round(idx * width, 4)
        hi = round(1.0 if idx == num_buckets - 1 else (idx + 1) * width, 4)
        label = f"{lo:.2f}-{hi:.2f}"
        entries = bucket_pairs[idx]
        if entries:
            mean_p = sum(p for p, _ in entries) / len(entries)
            obs_rate = sum(y for _, y in entries) / len(entries)
            gap = abs(mean_p - obs_rate)
            b_brier = compute_brier_score(entries)
            ece_weighted += (len(entries) / resolved_predictions) * gap
            buckets.append(
                CalibrationBucket(
                    bucket_index=idx,
                    label=label,
                    lower=lo,
                    upper=hi,
                    count=len(entries),
                    mean_predicted=round(mean_p, 6),
                    observed_rate=round(obs_rate, 6),
                    calibration_gap=round(gap, 6),
                    brier=round(b_brier, 6),
                )
            )
        else:
            buckets.append(
                CalibrationBucket(
                    bucket_index=idx,
                    label=label,
                    lower=lo,
                    upper=hi,
                    count=0,
                    mean_predicted=None,
                    observed_rate=None,
                    calibration_gap=None,
                    brier=None,
                )
            )

    weekly: list[WeeklyBrierPoint] = []
    for week_key in sorted(weekly_pairs.keys()):
        year_str, wk_str = week_key.split("-W")
        monday = calendar_date.fromisocalendar(int(year_str), int(wk_str), 1).isoformat()
        pairs_w = weekly_pairs[week_key]
        weekly.append(
            WeeklyBrierPoint(
                iso_week=week_key,
                week_start=monday,
                resolved_receipts=weekly_receipt_counts[week_key],
                resolved_predictions=len(pairs_w),
                brier_score=round(compute_brier_score(pairs_w), 6),
            )
        )

    if len(weekly) < 2:
        trend: Literal["improving", "worsening", "flat", "insufficient_data"] = "insufficient_data"
    else:
        delta = weekly[-1].brier_score - weekly[0].brier_score
        if delta <= -0.005:
            trend = "improving"
        elif delta >= 0.005:
            trend = "worsening"
        else:
            trend = "flat"

    by_mode = {
        mode_k: round(compute_brier_score(pairs_m), 6)
        for mode_k, pairs_m in sorted(mode_pairs.items())
    }

    return CalibrationReport(
        total_receipts=total_receipts,
        resolved_receipts=resolved_receipts,
        unresolved_receipts=unresolved_receipts,
        resolved_predictions=resolved_predictions,
        overall_brier=overall_brier,
        expected_calibration_error=round(ece_weighted, 6) if resolved_predictions else None,
        trend=trend,
        weekly=weekly,
        buckets=buckets,
        by_mode=by_mode,
    )


def calibration_report_for_store(
    store: SimulationStore,
    *,
    num_buckets: int = 5,
) -> CalibrationReport:
    """Build a calibration report across all prediction receipts stored in ``store``."""
    receipts = store.list_receipts(limit=100_000, offset=0)
    return build_calibration_report(receipts, num_buckets=num_buckets)
