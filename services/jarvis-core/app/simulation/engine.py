"""Self-Simulation Engine — 5 modes, 3 branches, Pre-Mortem Shield & Prediction Receipts (SDT-SIM-002).

Implements pure domain counterfactual simulation (AGENTS.md R13) grounded in the owner's
Decision & Mistake Ledger (``app.ledger.shield``) and persisted as strictly schema-valid
``sdt.prediction-receipt/1`` records in ``<JARVIS_HOME>/simulation.sqlite3`` (AGENTS.md R20).

Design references:
- ``docs/plans/08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md`` (§2, §4, §6, §7)
- ``packages/world-data/schema/prediction-receipt.schema.json`` (ADR-008, ADR-012)
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import random
import re
import sqlite3
import sys
import time
from datetime import date as calendar_date
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Literal, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..core.settings import REPO_ROOT
from ..ledger.shield import (
    ANTI_PATTERNS,
    PreMortemReport,
    check_premortem,
    detect_antipatterns,
)
from ..ledger.store import DecisionLedgerStore, VALID_DOMAINS

RECEIPT_CONTRACT_PY = REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "prediction_receipt.py"
SCHEMA_ID = "sdt.prediction-receipt/1"
SIMULATION_DB = "simulation.sqlite3"

SimulationMode = Literal[
    "decision_tree",
    "career_pivot",
    "project_bet",
    "habit_drift",
    "pre_mortem",
]
ReceiptMode = Literal["fork", "premortem", "conversation", "bandwidth", "architecture"]
BranchName = Literal["optimistic", "realistic", "failure_mode"]
CouncilAgent = Literal["twin", "critic", "strategist", "chair"]
CouncilTier = Literal["local", "claude", "antigravity", "api"]

SIMULATION_MODES: tuple[str, ...] = (
    "decision_tree",
    "career_pivot",
    "project_bet",
    "habit_drift",
    "pre_mortem",
)
RECEIPT_MODES: tuple[str, ...] = (
    "fork",
    "premortem",
    "conversation",
    "bandwidth",
    "architecture",
)
BRANCH_NAMES: tuple[BranchName, ...] = ("optimistic", "realistic", "failure_mode")

MODE_TO_RECEIPT_MODE: dict[str, ReceiptMode] = {
    "decision_tree": "fork",
    "career_pivot": "fork",
    "project_bet": "architecture",
    "habit_drift": "bandwidth",
    "pre_mortem": "premortem",
    # Canonical sdt.prediction-receipt/1 mode names accepted directly as aliases.
    "fork": "fork",
    "premortem": "premortem",
    "conversation": "conversation",
    "bandwidth": "bandwidth",
    "architecture": "architecture",
}

_RECEIPT_ALIAS_TO_ENGINE_MODE: dict[str, SimulationMode] = {
    "fork": "career_pivot",
    "premortem": "pre_mortem",
    "conversation": "decision_tree",
    "bandwidth": "habit_drift",
    "architecture": "project_bet",
}

_DEFAULT_DOMAIN_BY_MODE: dict[str, str | None] = {
    "decision_tree": None,
    "career_pivot": "career",
    "project_bet": "product",
    "habit_drift": "time",
    "pre_mortem": None,
    "fork": "career",
    "premortem": None,
    "conversation": "people",
    "bandwidth": "time",
    "architecture": "architecture",
}

# Prior probability weights (optimistic, realistic, failure_mode) per mode before shield & context adjustments.
_MODE_BASE_WEIGHTS: dict[str, tuple[float, float, float]] = {
    "decision_tree": (0.28, 0.50, 0.22),
    "career_pivot": (0.26, 0.49, 0.25),
    "project_bet": (0.25, 0.48, 0.27),
    "habit_drift": (0.24, 0.46, 0.30),
    "pre_mortem": (0.20, 0.44, 0.36),
}

_MODE_EFFORT_MULTIPLIERS: dict[str, tuple[float, float, float]] = {
    # (optimistic_mult, realistic_mult, failure_mode_mult) relative to base horizon effort
    "decision_tree": (0.90, 1.00, 1.30),
    "career_pivot": (0.95, 1.05, 1.35),
    "project_bet": (0.85, 1.10, 1.45),
    "habit_drift": (0.80, 1.00, 1.35),
    "pre_mortem": (0.90, 1.05, 1.40),
}

_ANTI_PATTERN_LABELS: dict[str, str] = {p.name: p.label for p in ANTI_PATTERNS}

DISCLAIMER_TEXT = (
    "Structured scenario and pre-mortem analysis grounded in your Decision & Mistake Ledger — "
    "not an oracle or guarantee. You always make the final decision."
)

_RFC3339_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})$"
)

_DDL = """
CREATE TABLE IF NOT EXISTS simulation_runs (
    receipt_id      TEXT PRIMARY KEY,
    created_at      TEXT NOT NULL,
    simulation_mode TEXT NOT NULL,
    receipt_mode    TEXT NOT NULL CHECK (receipt_mode IN ('fork', 'premortem', 'conversation', 'bandwidth', 'architecture')),
    seed            INTEGER NOT NULL CHECK (seed >= 0),
    question        TEXT NOT NULL,
    decision_id     TEXT,
    confidence      REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    resolved_at     TEXT,
    brier           REAL,
    receipt_json    TEXT NOT NULL,
    simulation_json TEXT NOT NULL,
    created_ts      REAL NOT NULL,
    updated_ts      REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_simulation_runs_created ON simulation_runs(created_at DESC, receipt_id DESC);
CREATE INDEX IF NOT EXISTS idx_simulation_runs_mode ON simulation_runs(simulation_mode, receipt_mode);
CREATE INDEX IF NOT EXISTS idx_simulation_runs_resolved ON simulation_runs(resolved_at);
"""


class SimulationError(ValueError):
    """Raised on invalid simulation configuration, mode, or persistence errors."""


class ReceiptNotFoundError(LookupError):
    """Raised when a requested ``receipt_id`` does not exist in ``simulation.sqlite3``."""


# ---------------------------------------------------------------------------
# Generated sdt.prediction-receipt/1 contract loader & validators (R20)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def contract() -> ModuleType:
    """Load the generated ``sdt.prediction-receipt/1`` Pydantic v2 contract module."""
    mod_name = "sdt_world_data_prediction_receipt"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, RECEIPT_CONTRACT_PY)
    if spec is None or spec.loader is None:
        raise ImportError(f"prediction_receipt contract not found at {RECEIPT_CONTRACT_PY}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def receipt_model():
    return contract().PredictionReceipt


def parse_rfc3339(ts: str) -> datetime:
    """Validate and parse an RFC 3339 timestamp with explicit timezone offset."""
    if not isinstance(ts, str) or not _RFC3339_RE.match(ts):
        raise SimulationError(f"invalid RFC 3339 timestamp {ts!r}")
    normalized = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise SimulationError(f"invalid RFC 3339 timestamp {ts!r}: {exc}") from None


def format_rfc3339(dt: datetime) -> str:
    """Format a timezone-aware datetime as canonical UTC RFC 3339 (YYYY-MM-DDTHH:MM:SSZ)."""
    utc = dt.astimezone(timezone.utc) if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_receipt(data: Any):
    """Validate a mapping or ``PredictionReceipt`` strictly against ``sdt.prediction-receipt/1``."""
    ReceiptCls = receipt_model()
    if isinstance(data, ReceiptCls):
        receipt = data
    else:
        receipt = ReceiptCls.model_validate(data)
    parse_rfc3339(receipt.created_at)
    if receipt.outcome.resolved_at is not None:
        parse_rfc3339(receipt.outcome.resolved_at)
    for pred in receipt.predictions:
        try:
            calendar_date.fromisoformat(pred.resolves_on)
        except ValueError as exc:
            raise SimulationError(
                f"invalid calendar date {pred.resolves_on!r} in prediction {pred.id!r}: {exc}"
            ) from None
    return receipt


def receipt_to_dict(receipt: Any) -> dict[str, Any]:
    """Serialize a validated ``PredictionReceipt`` to plain JSON-ready dict with ``schema`` alias."""
    return validate_receipt(receipt).model_dump(mode="json", by_alias=True)


# ---------------------------------------------------------------------------
# Pure domain models for 3-branch simulation output
# ---------------------------------------------------------------------------


class BranchMilestone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step: int = Field(..., ge=1)
    week: int = Field(..., ge=1)
    target_date: str = Field(..., pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    deliverable: str = Field(..., min_length=1, max_length=240)
    success_metric: str = Field(..., min_length=1, max_length=240)


class EffortCost(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_hours: float = Field(..., ge=0.0)
    weekly_hours: float = Field(..., ge=0.0)
    horizon_days: int = Field(..., ge=1)
    burnout_risk: Literal["low", "medium", "high"]
    reversibility: Literal["high", "medium", "low"]


class SimulationBranch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: BranchName
    label: str
    agent: CouncilAgent
    chrono_color: Literal["emerald", "blue", "amber"]
    probability: float = Field(..., gt=0.0, lt=1.0)
    summary: str
    assumptions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    guardrails: list[str] = Field(default_factory=list)
    milestones: list[BranchMilestone] = Field(default_factory=list, min_length=2)
    effort_cost: EffortCost


class SimulationResult(BaseModel):
    """Complete output of one deterministic 3-branch self-simulation run."""

    model_config = ConfigDict(extra="forbid")

    receipt_id: str = Field(..., pattern=r"^R-[0-9]{8}-[0-9]{2}$")
    created_at: str
    mode: str
    receipt_mode: ReceiptMode
    seed: int = Field(..., ge=0)
    question: str
    horizon_days: int = Field(..., ge=1, le=365)
    weekly_hours: float = Field(..., gt=0.0)
    domain: str | None = None
    tags: list[str] = Field(default_factory=list)
    decision_id: str | None = Field(default=None, pattern=r"^D-[0-9]{8}-[0-9]{2}$")
    intentions: list[str] = Field(..., min_length=3)
    assumptions: list[str] = Field(..., min_length=1)
    branches: list[SimulationBranch] = Field(..., min_length=3, max_length=3)
    premortem_shield: PreMortemReport
    week1_experiment: str
    synthesis: str
    disclaimer: str
    receipt: dict[str, Any]


# ---------------------------------------------------------------------------
# Pure helper functions (R13)
# ---------------------------------------------------------------------------


def _normalize_mode(mode: str) -> tuple[str, SimulationMode, ReceiptMode]:
    """Validate ``mode`` and return ``(public_mode, engine_mode, receipt_mode)``."""
    cleaned = (mode or "").strip().lower()
    if cleaned not in MODE_TO_RECEIPT_MODE:
        allowed = ", ".join(SIMULATION_MODES)
        raise SimulationError(f"unknown simulation mode {mode!r}; expected one of: {allowed}")
    receipt_mode = MODE_TO_RECEIPT_MODE[cleaned]
    engine_mode: SimulationMode = (
        cleaned  # type: ignore[assignment]
        if cleaned in SIMULATION_MODES
        else _RECEIPT_ALIAS_TO_ENGINE_MODE[cleaned]
    )
    return cleaned, engine_mode, receipt_mode


def _derive_seed(question: str, mode: str, options: Sequence[str]) -> int:
    payload = f"{mode}|{question.strip()}|{'|'.join(o.strip() for o in options)}".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    return int(digest[:8], 16)


def _slugify(text: str, max_len: int = 60) -> str:
    raw = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    raw = re.sub(r"-{2,}", "-", raw)
    if not raw:
        raw = "item"
    return raw[:max_len].rstrip("-") or "item"


def _truncate(text: str, limit: int) -> str:
    s = re.sub(r"\s+", " ", (text or "").strip())
    if len(s) <= limit:
        return s
    return s[: max(1, limit - 3)].rstrip() + "..."


def _compute_branch_probabilities(
    engine_mode: SimulationMode,
    shield: PreMortemReport,
    detected_patterns: set[str],
    weekly_hours: float,
    horizon_days: int,
    rng: random.Random,
) -> tuple[float, float, float]:
    """Compute strictly normalized probabilities ``(p_opt, p_real, p_fail)`` summing to ``1.0``.

    Allocates integer basis points (out of 10,000) so floating-point sums remain conserved at 1.0,
    and clamps every branch inside ``[0.08, 0.72]`` for epistemic honesty (never 0% or 100%).
    """
    w_opt, w_real, w_fail = _MODE_BASE_WEIGHTS[engine_mode]

    # Pre-Mortem Mistake Shield adjustment: historical repeat traps shift mass to failure_mode.
    top_shield_score = shield.warnings[0].score if shield.warnings else 0.0
    if shield.risk_level == "high":
        shift = 0.14 + 0.06 * top_shield_score
        w_fail += shift
        w_opt -= shift * 0.65
        w_real -= shift * 0.35
    elif shield.risk_level == "medium":
        shift = 0.07 + 0.04 * top_shield_score
        w_fail += shift
        w_opt -= shift * 0.60
        w_real -= shift * 0.40
    elif shield.risk_level == "low":
        w_fail += 0.03
        w_opt -= 0.02
        w_real -= 0.01
    else:
        # Clear shield slightly rewards realistic execution, without becoming overconfident.
        w_real += 0.02
        w_opt += 0.01
        w_fail -= 0.03

    # Additional anti-pattern / overload / long-horizon stress adjustments.
    if detected_patterns:
        pattern_bump = min(0.10, 0.03 * len(detected_patterns))
        w_fail += pattern_bump
        w_opt -= pattern_bump * 0.6
        w_real -= pattern_bump * 0.4

    if weekly_hours > 40.0:
        overload = min(0.08, (weekly_hours - 40.0) * 0.003)
        w_fail += overload
        w_opt -= overload * 0.5
        w_real -= overload * 0.5

    if horizon_days >= 180:
        w_opt -= 0.02
        w_fail += 0.02

    # Small deterministic seeded jitter (±0.015) so different seeds explore nearby trajectories reproducibly.
    w_opt += rng.uniform(-0.015, 0.015)
    w_fail += rng.uniform(-0.015, 0.015)

    # Clamp before normalization to keep all 3 branches meaningful and non-degenerate.
    w_opt = max(0.08, min(0.45, w_opt))
    w_real = max(0.25, min(0.68, w_real))
    w_fail = max(0.10, min(0.65, w_fail))

    total = w_opt + w_real + w_fail
    bp_opt = max(800, int(round((w_opt / total) * 10_000)))
    bp_real = max(2000, int(round((w_real / total) * 10_000)))
    bp_fail = 10_000 - bp_opt - bp_real

    # Guarantee failure_mode stays >= 0.08 even after integer rounding.
    if bp_fail < 800:
        deficit = 800 - bp_fail
        bp_fail = 800
        if bp_real - deficit >= 2000:
            bp_real -= deficit
        else:
            bp_opt = max(800, bp_opt - deficit)
            bp_real = 10_000 - bp_opt - bp_fail

    p_opt = bp_opt / 10_000.0
    p_real = bp_real / 10_000.0
    p_fail = (10_000 - bp_opt - bp_real) / 10_000.0
    return (float(p_opt), float(p_real), float(p_fail))


def _mode_templates(
    engine_mode: SimulationMode,
    question: str,
    options: Sequence[str],
    horizon_days: int,
    weekly_hours: float,
) -> dict[str, Any]:
    """Return mode-specific narratives, milestone deliverables, assumptions, and Week-1 experiment."""
    short_q = _truncate(question, 110)
    opt_a = options[0] if len(options) >= 1 else "Primary path"
    opt_b = options[1] if len(options) >= 2 else "Hedged fallback path"
    weeks = max(1, round(horizon_days / 7))

    if engine_mode == "decision_tree":
        return {
            "intentions": [
                "Realistic Twin (twin): model actual execution velocity and decision-tree branch trade-offs.",
                "Pre-Mortem Critic (critic): surface hidden assumptions, irreversible doors, and historical repeat mistakes.",
                "Jarvis Strategist (strategist): optimize expected value across options with explicit kill criteria.",
                "Scenario Chair (chair): synthesize all 3 branches and emit falsifiable predictions for Brier scoring.",
            ],
            "assumptions": [
                f"Decision horizon is {horizon_days} days (~{weeks} weeks) at {weekly_hours:.1f} hrs/week capacity.",
                f"Options under comparison: {opt_a} vs. {opt_b}.",
                "Early validation gates can reverse course before sunk cost locks in.",
            ],
            "optimistic_summary": (
                f"De-risked highest-EV path for '{short_q}': executes '{opt_a}' behind an explicit Week-1 "
                "validation gate, keeps reversible checkpoints, and compounds leverage without scope sprawl."
            ),
            "realistic_summary": (
                f"Baseline trajectory for '{short_q}': steady progress on '{opt_a}' with one mid-horizon "
                "re-scoping adjustment and moderate integration overhead."
            ),
            "failure_summary": (
                f"Failure mode for '{short_q}': commits prematurely without kill criteria, underestimates "
                "downstream glue work, and slips past the {horizon_days}-day checkpoint."
            ).format(horizon_days=horizon_days),
            "milestones": {
                "optimistic": [
                    (0.18, f"Run reversible spike validating '{opt_a}' core hypothesis", "Written go/no-go scorecard with >= 80% gate pass"),
                    (0.55, "Deliver end-to-end thin vertical slice with automated verification", "Zero critical regressions and on-budget hours"),
                    (1.00, "Complete target milestone and log decision outcome receipt", "All primary KPIs achieved within timebox"),
                ],
                "realistic": [
                    (0.22, f"Baseline prototype for '{opt_a}' and document trade-offs vs '{opt_b}'", "Working baseline reviewed against constraints"),
                    (0.65, "Resolve integration edge cases and trim non-essential scope", "Core deliverables verified with 15% buffer"),
                    (1.00, "Ship scoped outcome and capture post-decision calibration notes", "Primary goal met with minor deferred stretch items"),
                ],
                "failure_mode": [
                    (0.25, "Scope expands across parallel branches before first checkpoint clears", "Planned hours exceed actual throughput by > 30%"),
                    (0.70, "Unplanned glue work forces skipped validation or late-night crunch", "Missed milestone review and rising defect rate"),
                    (1.00, "Decision stalls or requires costly rollback/rework", "Kill criteria triggered after sunk-cost drift"),
                ],
            },
            "week1_experiment": (
                f"Timebox 4 hours in Week 1 to test the riskiest assumption of '{opt_a}' with explicit "
                "pass/fail kill criteria before committing full bandwidth."
            ),
            "reversibility": ("high", "medium", "low"),
        }

    if engine_mode == "career_pivot":
        return {
            "intentions": [
                "Realistic Twin (twin): project real weekly interview/build momentum alongside current commitments.",
                "Pre-Mortem Critic (critic): flag runway strain, unfocused applications, and burnout traps.",
                "Jarvis Strategist (strategist): align pivot sequence with North-Star career goals and proof-of-work leverage.",
                "Scenario Chair (chair): weigh upside, downside, and reversible Week-1 tests across 3 branches.",
            ],
            "assumptions": [
                f"Career rollout spans {horizon_days} days with {weekly_hours:.1f} hrs/week dedicated deep work.",
                "Targeted proof-of-work artifacts outperform generic high-volume applications.",
                "Pipeline feedback loops take 2-6 weeks from outreach to technical loops.",
            ],
            "optimistic_summary": (
                f"High-leverage pivot for '{short_q}': pairs focused target-role prep with one concrete, "
                "verifiable flagship artifact that accelerates senior technical callbacks."
            ),
            "realistic_summary": (
                f"Steady career transition for '{short_q}': builds consistent weekly outreach and interview "
                "reps with predictable conversion after initial calibration."
            ),
            "failure_summary": (
                f"Stalled pivot for '{short_q}': fragments energy across unfocused side quests and untimed "
                "tool exploration, eroding interview readiness and confidence."
            ),
            "milestones": {
                "optimistic": [
                    (0.20, "Ship flagship proof-of-work case study and lock target company shortlist", "8+ tailored applications and 1 verified portfolio artifact"),
                    (0.55, "Convert technical screens into system-design / live architecture loops", ">= 25% screen-to-onsite conversion with calm pacing"),
                    (1.00, "Reach final-round offers aligned with target level and scope", "At least 1 strong offer or clear benchmark data"),
                ],
                "realistic": [
                    (0.25, "Refresh positioning docs and begin steady weekly outreach cadence", "5 tailored applications/week and structured prep log"),
                    (0.65, "Iterate interview pitch from first two recruiter/technical debriefs", "Measurable improvement in mock and live loop clarity"),
                    (1.00, "Maintain active late-stage pipeline with preserved energy reserves", "Multiple active final-stage loops without burnout"),
                ],
                "failure_mode": [
                    (0.30, "Rabbit-hole on unaligned side projects delays first application batch", "Fewer than 3 targeted submissions in first 3 weeks"),
                    (0.70, "Cramming right before technical rounds reduces live Q&A sharpness", "Repeated early-round rejections from fatigue or drift"),
                    (1.00, "Pivot loses momentum and defaults back to status quo", "Zero final loops reached by horizon end"),
                ],
            },
            "week1_experiment": (
                "Send 6 tailored target-role applications in Week 1 and timebox 6 hours to one concise "
                "problem-architecture-metrics case study; measure response signal before expanding scope."
            ),
            "reversibility": ("high", "high", "medium"),
        }

    if engine_mode == "project_bet":
        return {
            "intentions": [
                "Realistic Twin (twin): size real engineering throughput including auth, deployment, and test glue.",
                "Pre-Mortem Critic (critic): catch over-scoping, big-bang rewrites, and skipped evals before coding.",
                "Jarvis Strategist (strategist): narrow scope to the highest-signal vertical slice with automated gates.",
                "Scenario Chair (chair): quantify delivery odds, hour budgets, and falsifiable ship milestones.",
            ],
            "assumptions": [
                f"Project bet runs {horizon_days} days at {weekly_hours:.1f} hrs/week engineering capacity.",
                "Integration, auth, and deployment glue typically require 2-3x initial naive estimates.",
                "Shipping one verified vertical slice beats running multiple half-finished prototypes.",
            ],
            "optimistic_summary": (
                f"Disciplined vertical-slice win for '{short_q}': spikes risky integration glue first, "
                "locks scope to one crisp MVP, and ships with green automated tests and privacy gates."
            ),
            "realistic_summary": (
                f"Pragmatic MVP delivery for '{short_q}': ships core functionality within budget after "
                "deferring secondary polish features to a follow-up milestone."
            ),
            "failure_summary": (
                f"Over-scoped project stall for '{short_q}': expands features mid-sprint, underestimates "
                "integration glue, and misses ship criteria with untested debt."
            ),
            "milestones": {
                "optimistic": [
                    (0.20, "Spike hardest integration/contract boundary and freeze MVP scope", "Passing end-to-end contract test on minimal slice"),
                    (0.60, "Complete core feature loop with CI verification and eval harness", "100% test pass rate and zero privacy/budget violations"),
                    (1.00, "Ship production-ready MVP with documented metrics and rollback", "Live demo verified with real measured telemetry"),
                ],
                "realistic": [
                    (0.25, "Implement core domain logic and schema contracts first", "Unit test suite green on pure domain layer"),
                    (0.65, "Wire integration endpoints and defer nice-to-have polish items", "Core user flow verified end-to-end"),
                    (1.00, "Deliver working v1 release with follow-up backlog captured", "Shipped v1 within +15% of hour budget"),
                ],
                "failure_mode": [
                    (0.25, "Parallel feature additions dilute focus before core slice works", "WIP count > 2 with zero merged end-to-end flow"),
                    (0.70, "Integration glue & auth surprises trigger rushed workarounds", "Skipped tests and mounting regression failures"),
                    (1.00, "Project sits at 70% done with no deployable artifact", "Missed release window and sunk-cost frustration"),
                ],
            },
            "week1_experiment": (
                "Build and verify the thinnest end-to-end vertical slice in Week 1 (including integration "
                "glue and one automated test) before adding any secondary feature."
            ),
            "reversibility": ("high", "medium", "low"),
        }

    if engine_mode == "habit_drift":
        return {
            "intentions": [
                "Realistic Twin (twin): compare planned schedule against trailing sustainable deep-work capacity.",
                "Pre-Mortem Critic (critic): detect sleep erosion, context-switching drag, and Friday crunch drift.",
                "Jarvis Strategist (strategist): enforce sustainable daily blocks, explicit deferrals, and buffers.",
                "Scenario Chair (chair): calibrate habit adherence odds and define an immediate Week-1 reset check.",
            ],
            "assumptions": [
                f"Cadence window is {horizon_days} days with target commitment of {weekly_hours:.1f} hrs/week.",
                "Context switching and sleep deficit compound nonlinearly into late-week misses.",
                "A protected 20% schedule buffer outperforms 100%-packed task queues.",
            ],
            "optimistic_summary": (
                f"Compounding habit lock-in for '{short_q}': protects fixed deep-work blocks, caps active "
                "WIP, preserves 7+ hours of sleep, and hits weekly streaks effortlessly."
            ),
            "realistic_summary": (
                f"Stable cadence for '{short_q}': maintains ~80% habit adherence with one planned recovery "
                "reset when external deadlines spike."
            ),
            "failure_summary": (
                f"Drift & burnout spiral for '{short_q}': over-commits Monday queue, bleeds focus into "
                "reactive notifications, and slips into late-night crunch by week's end."
            ),
            "milestones": {
                "optimistic": [
                    (0.20, "Lock daily protected deep-work block and mute reactive alerts", ">= 5/7 days hitting planned start time"),
                    (0.60, "Complete mid-horizon audit: actual vs planned hours within 10%", "Zero all-nighters and >= 85% task completion"),
                    (1.00, "Sustain full-horizon streak with documented energy & output lift", "Consistent weekly velocity without fatigue"),
                ],
                "realistic": [
                    (0.25, "Trim top-3 weekly priorities and defer low-leverage tasks", "Queue fits realistic trailing throughput"),
                    (0.65, "Run Wednesday mid-week scope rebalance when interruptions occur", "Core deliverables protected; secondary items deferred"),
                    (1.00, "Close horizon with steady baseline adherence and clean backlog", ">= 75% planned blocks completed cleanly"),
                ],
                "failure_mode": [
                    (0.25, "Over-packed schedule leaves zero recovery buffer", "Mid-week slippage exceeds 25% of planned hours"),
                    (0.70, "Late-night catch-up sessions erode sleep and code quality", "Fatigue-driven errors and broken daily habit streak"),
                    (1.00, "Habit abandons under crunch and requires full restart", "Streak broken for > 7 consecutive days"),
                ],
            },
            "week1_experiment": (
                "Track actual vs. planned focused hours for the first 5 days and enforce a hard stop "
                "by 22:00 with a Wednesday evening scope trim if completion drops below 80%."
            ),
            "reversibility": ("high", "high", "medium"),
        }

    # engine_mode == "pre_mortem"
    return {
        "intentions": [
            "Pre-Mortem Critic (critic): assume the plan failed at horizon end and trace concrete causal chains.",
            "Realistic Twin (twin): ground failure odds in historical Decision & Mistake Ledger patterns.",
            "Jarvis Strategist (strategist): convert every surfaced failure mode into a mandatory Week-1 guardrail.",
            "Scenario Chair (chair): rank failure probability, baseline resilience, and mitigated upside.",
        ],
        "assumptions": [
            f"Pre-mortem assumes it is {horizon_days} days from now and reviews why '{short_q}' could fail.",
            "Unmitigated historical mistake patterns tend to repeat under deadline pressure.",
            "Installing cheap guardrails in Week 1 eliminates the highest-severity failure paths.",
        ],
        "optimistic_summary": (
            f"Guardrail-hardened execution for '{short_q}': enforces every Pre-Mortem Mistake Shield "
            "rule up front, runs automated verification gates, and neutralizes repeat failure traps."
        ),
        "realistic_summary": (
            f"Partial-mitigation baseline for '{short_q}': avoids catastrophic failure via core checks "
            "but absorbs minor schedule friction from residual edge cases."
        ),
        "failure_summary": (
            f"Unmitigated pre-mortem collapse for '{short_q}': repeats known historical blind spots, "
            "skips verification under pressure, and triggers a preventable post-mortem."
        ),
        "milestones": {
            "optimistic": [
                (0.15, "Install all mandatory Mistake Shield guardrails and rollback switch", "100% of cited historical rules codified as checks"),
                (0.55, "Run adversarial failure drill / chaos check before commitment", "Zero unmitigated high-severity risks remain"),
                (1.00, "Complete commitment cleanly with zero repeat-mistake incidents", "Verified delivery + green post-horizon review"),
            ],
            "realistic": [
                (0.20, "Address top 2 failure modes with lightweight verification checklists", "Top historical traps visibly mitigated"),
                (0.60, "Catch and contain one mid-horizon edge case before user impact", "Contained recovery within budgeted buffer"),
                (1.00, "Deliver outcome with documented lessons for ledger calibration", "No severe outage or irreversible regret"),
            ],
            "failure_mode": [
                (0.20, "Proceed without enforcing Mistake Shield guardrails to save time", "Known historical anti-pattern active in plan"),
                (0.65, "Compounding risk triggers cascading delay or production incident", "Unplanned firefighting consumes > 35% of horizon"),
                (1.00, "Post-mortem confirms a previously documented mistake repeated", "High-regret failure matching ledger history"),
            ],
        },
        "week1_experiment": (
            "Run a 2-hour Week-1 pre-mortem guardrail drill: convert every Mistake Shield warning into "
            "an automated or written checklist gate and verify failure rollback before full commitment."
        ),
        "reversibility": ("high", "medium", "low"),
    }


def _build_milestones(
    specs: Sequence[tuple[float, str, str]],
    start_date: calendar_date,
    horizon_days: int,
) -> list[BranchMilestone]:
    milestones: list[BranchMilestone] = []
    for idx, (frac, deliverable, metric) in enumerate(specs, start=1):
        offset_days = max(1, min(horizon_days, int(round(horizon_days * frac))))
        target = start_date + timedelta(days=offset_days)
        week_num = max(1, (offset_days + 6) // 7)
        milestones.append(
            BranchMilestone(
                step=idx,
                week=week_num,
                target_date=target.isoformat(),
                deliverable=_truncate(deliverable, 240),
                success_metric=_truncate(metric, 240),
            )
        )
    return milestones


def _burnout_level(weekly_hours: float, branch: BranchName) -> Literal["low", "medium", "high"]:
    effective = weekly_hours * (0.9 if branch == "optimistic" else 1.0 if branch == "realistic" else 1.35)
    if effective >= 42.0 or (branch == "failure_mode" and effective >= 30.0):
        return "high"
    if effective >= 26.0 or branch == "failure_mode":
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# SQLite persistence for sdt.prediction-receipt/1 & simulation runs
# ---------------------------------------------------------------------------


class SimulationStore:
    """Owner-private SQLite store at ``<JARVIS_HOME>/simulation.sqlite3``.

    Stores every simulation's schema-valid ``sdt.prediction-receipt/1`` record plus full 3-branch
    simulation output. Uses per-operation connections (safe on Windows) and ``PRAGMA secure_delete = ON``.
    """

    def __init__(self, path: Path, *, clock: Callable[[], float] = time.time) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with self._db() as db:
            db.executescript(_DDL)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout = 30000")
        db.execute("PRAGMA secure_delete = ON")
        return db

    @contextlib.contextmanager
    def _db(self):
        db = self._connect()
        try:
            yield db
        finally:
            db.close()

    def next_receipt_id(self, date_str: str) -> str:
        """Allocate the next sequential ``R-YYYYMMDD-NN`` receipt ID for ``date_str``."""
        try:
            parsed = calendar_date.fromisoformat(date_str)
        except ValueError as exc:
            raise SimulationError(f"invalid date {date_str!r}: {exc}") from None
        prefix = f"R-{parsed.strftime('%Y%m%d')}-"
        with self._db() as db:
            rows = db.execute(
                "SELECT receipt_id FROM simulation_runs WHERE receipt_id LIKE ? ORDER BY receipt_id DESC",
                (prefix + "%",),
            ).fetchall()
        used = {
            int(r["receipt_id"].rsplit("-", 1)[1])
            for r in rows
            if r["receipt_id"].startswith(prefix)
        }
        for seq in range(1, 100):
            if seq not in used:
                return f"{prefix}{seq:02d}"
        raise SimulationError(f"maximum 99 prediction receipts reached for date {date_str}")

    def save_run(self, result: SimulationResult):
        """Validate ``result.receipt`` against ``sdt.prediction-receipt/1`` and persist atomically."""
        validated = validate_receipt(result.receipt)
        receipt_dict = receipt_to_dict(validated)
        now = float(self.clock())
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    """
                    INSERT INTO simulation_runs (
                        receipt_id, created_at, simulation_mode, receipt_mode, seed, question,
                        decision_id, confidence, resolved_at, brier, receipt_json, simulation_json,
                        created_ts, updated_ts
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        receipt_dict["receipt_id"],
                        receipt_dict["created_at"],
                        result.mode,
                        receipt_dict["mode"],
                        int(receipt_dict["seed"]),
                        receipt_dict["question"],
                        receipt_dict["decision_id"],
                        float(receipt_dict["confidence"]),
                        receipt_dict["outcome"]["resolved_at"],
                        receipt_dict["outcome"]["brier"],
                        json.dumps(receipt_dict, ensure_ascii=False),
                        json.dumps(result.model_dump(mode="json"), ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                db.execute("COMMIT")
            except sqlite3.IntegrityError:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise SimulationError(f"receipt_id {receipt_dict['receipt_id']} already exists") from None
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return validated

    def get_receipt(self, receipt_id: str):
        """Fetch and validate one ``PredictionReceipt`` by ``receipt_id``, or ``None``."""
        with self._db() as db:
            row = db.execute(
                "SELECT receipt_json FROM simulation_runs WHERE receipt_id = ?",
                (receipt_id,),
            ).fetchone()
        if row is None:
            return None
        return validate_receipt(json.loads(row["receipt_json"]))

    def get_run(self, receipt_id: str) -> dict[str, Any] | None:
        """Fetch the full saved simulation JSON for ``receipt_id``, or ``None``."""
        with self._db() as db:
            row = db.execute(
                "SELECT simulation_json, receipt_json FROM simulation_runs WHERE receipt_id = ?",
                (receipt_id,),
            ).fetchone()
        if row is None:
            return None
        sim = json.loads(row["simulation_json"])
        sim["receipt"] = json.loads(row["receipt_json"])
        return sim

    def list_receipts(
        self,
        *,
        mode: str | None = None,
        resolved: bool | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Any]:
        """List validated ``PredictionReceipt`` records ordered newest-first."""
        clauses: list[str] = []
        params: list[Any] = []
        if mode is not None:
            cleaned = mode.strip().lower()
            if cleaned not in MODE_TO_RECEIPT_MODE:
                raise SimulationError(f"unknown mode filter {mode!r}")
            clauses.append("(simulation_mode = ? OR receipt_mode = ?)")
            params.extend([cleaned, cleaned])
        if resolved is True:
            clauses.append("resolved_at IS NOT NULL")
        elif resolved is False:
            clauses.append("resolved_at IS NULL")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT receipt_json FROM simulation_runs {where} ORDER BY created_at DESC, receipt_id DESC"
        with self._db() as db:
            rows = db.execute(sql, params).fetchall()
        receipts = [validate_receipt(json.loads(r["receipt_json"])) for r in rows]
        start = max(0, int(offset))
        end = start + max(0, int(limit))
        return receipts[start:end]

    def update_receipt_outcome(self, receipt_id: str, outcome_payload: Mapping[str, Any]):
        """Atomically update a receipt's ``outcome`` block after strict schema validation."""
        now = float(self.clock())
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    "SELECT receipt_json, simulation_json FROM simulation_runs WHERE receipt_id = ?",
                    (receipt_id,),
                ).fetchone()
                if row is None:
                    db.execute("ROLLBACK")
                    raise ReceiptNotFoundError(f"receipt_id {receipt_id} not found")
                raw_receipt = json.loads(row["receipt_json"])
                raw_receipt["outcome"] = dict(outcome_payload)
                validated = validate_receipt(raw_receipt)
                receipt_dict = receipt_to_dict(validated)
                raw_sim = json.loads(row["simulation_json"])
                raw_sim["receipt"] = receipt_dict
                db.execute(
                    """
                    UPDATE simulation_runs
                    SET resolved_at = ?, brier = ?, receipt_json = ?, simulation_json = ?, updated_ts = ?
                    WHERE receipt_id = ?
                    """,
                    (
                        receipt_dict["outcome"]["resolved_at"],
                        receipt_dict["outcome"]["brier"],
                        json.dumps(receipt_dict, ensure_ascii=False),
                        json.dumps(raw_sim, ensure_ascii=False),
                        now,
                        receipt_id,
                    ),
                )
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return validated

    def delete_receipt(self, receipt_id: str, *, purge: bool = False) -> bool:
        """Delete one receipt; when ``purge=True``, vacuums SQLite to erase freed pages (R12a)."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("DELETE FROM simulation_runs WHERE receipt_id = ?", (receipt_id,))
            db.execute("COMMIT")
            deleted = cur.rowcount > 0
            if deleted and purge:
                db.execute("VACUUM")
        return deleted

    def count(self) -> int:
        with self._db() as db:
            row = db.execute("SELECT COUNT(*) FROM simulation_runs").fetchone()
        return int(row[0])


# ---------------------------------------------------------------------------
# Self-Simulation Engine
# ---------------------------------------------------------------------------


class SelfSimulationEngine:
    """5-mode, 3-branch counterfactual Self-Simulation Engine with Pre-Mortem Shield & receipts.

    Can run purely in memory (``store=None``) or persist every run automatically to
    ``<JARVIS_HOME>/simulation.sqlite3`` (``store=SimulationStore(...)``).
    """

    def __init__(
        self,
        *,
        store: SimulationStore | None = None,
        ledger_store: DecisionLedgerStore | None = None,
        ledger_entries: Sequence[Any] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.store = store
        self.ledger_store = ledger_store
        self._ledger_entries = list(ledger_entries) if ledger_entries is not None else None
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _run_shield(
        self,
        proposal_text: str,
        domain: str | None,
        tags: Sequence[str],
        *,
        ledger_store: DecisionLedgerStore | None = None,
        ledger_entries: Sequence[Any] | None = None,
    ) -> PreMortemReport:
        active_entries = ledger_entries if ledger_entries is not None else self._ledger_entries
        active_store = ledger_store if ledger_store is not None else self.ledger_store
        if active_entries is not None:
            return check_premortem(
                proposal_text,
                domain=domain,
                tags=tags,
                k=5,
                entries=active_entries,
            )
        if active_store is not None:
            return check_premortem(
                proposal_text,
                domain=domain,
                tags=tags,
                k=5,
                store=active_store,
            )
        return check_premortem(
            proposal_text,
            domain=domain,
            tags=tags,
            k=5,
            entries=[],
        )

    def simulate(
        self,
        question: str,
        *,
        mode: str = "decision_tree",
        horizon_days: int = 30,
        weekly_hours: float = 20.0,
        options: Sequence[str] = (),
        context: str | None = None,
        domain: str | None = None,
        tags: Sequence[str] = (),
        decision_id: str | None = None,
        seed: int | None = None,
        council_tiers: Mapping[str, CouncilTier] | None = None,
        ledger_store: DecisionLedgerStore | None = None,
        ledger_entries: Sequence[Any] | None = None,
        persist: bool = True,
    ) -> SimulationResult:
        """Run a deterministic 3-branch simulation across any of the 5 modes."""
        cleaned_question = (question or "").strip()
        if not cleaned_question:
            raise SimulationError("question must be a non-empty string")
        if horizon_days < 1 or horizon_days > 365:
            raise SimulationError(f"horizon_days must be in [1, 365], got {horizon_days}")
        if weekly_hours <= 0.0 or weekly_hours > 100.0:
            raise SimulationError(f"weekly_hours must be in (0, 100], got {weekly_hours}")
        if domain is not None and domain not in VALID_DOMAINS:
            raise SimulationError(f"unknown domain {domain!r}; expected one of {', '.join(VALID_DOMAINS)}")
        if decision_id is not None and not re.match(r"^D-[0-9]{8}-[0-9]{2}$", decision_id):
            raise SimulationError(f"decision_id must match D-YYYYMMDD-NN, got {decision_id!r}")

        public_mode, engine_mode, receipt_mode = _normalize_mode(mode)
        effective_domain = domain if domain is not None else _DEFAULT_DOMAIN_BY_MODE.get(public_mode)
        norm_tags = [t.strip().lower() for t in tags if t and t.strip()]
        norm_options = [o.strip() for o in options if o and o.strip()]

        run_seed = int(seed) if seed is not None else _derive_seed(cleaned_question, public_mode, norm_options)
        if run_seed < 0:
            raise SimulationError(f"seed must be >= 0, got {run_seed}")
        rng = random.Random(run_seed)

        now_dt = self._clock()
        created_at = format_rfc3339(now_dt)
        start_date = now_dt.astimezone(timezone.utc).date() if now_dt.tzinfo else now_dt.date()
        resolves_on = (start_date + timedelta(days=horizon_days)).isoformat()

        # 1. Automatic Pre-Mortem Mistake Shield cross-check (app.ledger.shield).
        shield_parts = [cleaned_question]
        if context:
            shield_parts.append(context.strip())
        if norm_options:
            shield_parts.append(" ".join(norm_options))
        proposal_blob = " ".join(shield_parts)
        shield_report = self._run_shield(
            proposal_blob,
            domain=effective_domain,
            tags=norm_tags,
            ledger_store=ledger_store,
            ledger_entries=ledger_entries,
        )
        detected_patterns = detect_antipatterns(proposal_blob, extra_tags=norm_tags)

        # 2. Compute strictly conserved 3-branch probabilities (sum == 1.0).
        p_opt, p_real, p_fail = _compute_branch_probabilities(
            engine_mode,
            shield_report,
            detected_patterns,
            weekly_hours=float(weekly_hours),
            horizon_days=horizon_days,
            rng=rng,
        )

        # 3. Build mode templates, effort costs, milestones, risks, and shield mitigations.
        tmpl = _mode_templates(engine_mode, cleaned_question, norm_options, horizon_days, float(weekly_hours))
        horizon_weeks = horizon_days / 7.0
        base_hours = max(2.0, round(horizon_weeks * float(weekly_hours), 1))
        m_opt, m_real, m_fail = _MODE_EFFORT_MULTIPLIERS[engine_mode]

        opt_hours = float(round(base_hours * m_opt, 1))
        real_hours = float(round(base_hours * m_real, 1))
        fail_hours = float(round(base_hours * m_fail, 1))

        shield_mitigations = [m.check for m in shield_report.mandatory_mitigations]
        shield_risks = [
            _truncate(
                f"[{w.decision_id}] {w.title} (severity={w.severity}): "
                f"{w.mistake_root_cause or w.explanation}",
                300,
            )
            for w in shield_report.warnings
        ]
        pattern_risks = [
            f"Detected anti-pattern: {_ANTI_PATTERN_LABELS.get(p, p)}"
            for p in sorted(detected_patterns)
        ]

        failure_risks = list(dict.fromkeys(shield_risks + pattern_risks))
        if not failure_risks:
            failure_risks = [
                f"Execution drift or underestimated integration overhead over the {horizon_days}-day window."
            ]

        opt_guardrails = list(dict.fromkeys(shield_mitigations + [tmpl["week1_experiment"]]))
        real_guardrails = list(dict.fromkeys(shield_mitigations[:2] + [
            "Run weekly Friday calibration check-in comparing actual hours against prediction receipt."
        ]))
        fail_guardrails = list(dict.fromkeys(shield_mitigations + [
            "Abort or re-scope immediately if Week-1 validation gate fails."
        ]))

        rev_opt, rev_real, rev_fail = tmpl["reversibility"]

        branches = [
            SimulationBranch(
                name="optimistic",
                label="Jarvis-Guided Optimal Path",
                agent="strategist",
                chrono_color="emerald",
                probability=p_opt,
                summary=tmpl["optimistic_summary"],
                assumptions=list(tmpl["assumptions"]) + [
                    "All Mistake Shield guardrails are enforced before committing full effort."
                    if shield_mitigations
                    else "Scope stays strictly locked to the Week-1 validated slice."
                ],
                risks=[
                    "Requires strict scope discipline; slipping guardrails degrades toward baseline or failure."
                ],
                guardrails=opt_guardrails,
                milestones=_build_milestones(tmpl["milestones"]["optimistic"], start_date, horizon_days),
                effort_cost=EffortCost(
                    total_hours=opt_hours,
                    weekly_hours=float(round(opt_hours / max(1.0 / 7.0, horizon_weeks), 1)),
                    horizon_days=horizon_days,
                    burnout_risk=_burnout_level(weekly_hours, "optimistic"),
                    reversibility=rev_opt,
                ),
            ),
            SimulationBranch(
                name="realistic",
                label="Realistic Sudeep Baseline",
                agent="twin",
                chrono_color="blue",
                probability=p_real,
                summary=tmpl["realistic_summary"],
                assumptions=list(tmpl["assumptions"]),
                risks=failure_risks[:2],
                guardrails=real_guardrails,
                milestones=_build_milestones(tmpl["milestones"]["realistic"], start_date, horizon_days),
                effort_cost=EffortCost(
                    total_hours=real_hours,
                    weekly_hours=float(round(real_hours / max(1.0 / 7.0, horizon_weeks), 1)),
                    horizon_days=horizon_days,
                    burnout_risk=_burnout_level(weekly_hours, "realistic"),
                    reversibility=rev_real,
                ),
            ),
            SimulationBranch(
                name="failure_mode",
                label="Pre-Mortem Failure Mode",
                agent="critic",
                chrono_color="amber",
                probability=p_fail,
                summary=tmpl["failure_summary"],
                assumptions=[
                    "Historical blind spots or unchecked scope creep go unmitigated under time pressure."
                ],
                risks=failure_risks,
                guardrails=fail_guardrails,
                milestones=_build_milestones(tmpl["milestones"]["failure_mode"], start_date, horizon_days),
                effort_cost=EffortCost(
                    total_hours=fail_hours,
                    weekly_hours=float(round(fail_hours / max(1.0 / 7.0, horizon_weeks), 1)),
                    horizon_days=horizon_days,
                    burnout_risk=_burnout_level(weekly_hours, "failure_mode"),
                    reversibility=rev_fail,
                ),
            ),
        ]

        # 4. Allocate receipt_id and build strictly schema-valid sdt.prediction-receipt/1 payload.
        if self.store is not None and persist:
            receipt_id = self.store.next_receipt_id(start_date.isoformat())
        else:
            receipt_id = f"R-{start_date.strftime('%Y%m%d')}-{(run_seed % 99) + 1:02d}"

        mode_slug = _slugify(engine_mode, max_len=24)
        p_hit_core = float(round(min(0.95, max(0.05, p_opt + p_real)), 4))
        p_stretch = float(round(min(0.95, max(0.05, p_opt)), 4))
        p_trap = float(round(min(0.95, max(0.05, p_fail)), 4))

        predictions = [
            {
                "id": f"{mode_slug}-core-milestone-hit",
                "statement": _truncate(
                    f"Core baseline or optimal milestone for '{cleaned_question}' is achieved by {resolves_on}.",
                    300,
                ),
                "probability": p_hit_core,
                "expected_hours": float(real_hours),
                "resolves_on": resolves_on,
            },
            {
                "id": f"{mode_slug}-optimal-path-achieved",
                "statement": _truncate(
                    f"Optimal de-risked path finishes within {opt_hours:.1f} hours with all guardrails intact.",
                    300,
                ),
                "probability": p_stretch,
                "expected_hours": float(opt_hours),
                "resolves_on": resolves_on,
            },
            {
                "id": f"{mode_slug}-failure-mode-triggered",
                "statement": _truncate(
                    f"Unmitigated failure mode triggers significant delay, rework, or rollback before {resolves_on}.",
                    300,
                ),
                "probability": p_trap,
                "expected_hours": float(fail_hours),
                "resolves_on": resolves_on,
            },
        ]

        # Confidence reflects clarity of baseline signal (penalized when high-risk historical warnings fire).
        raw_conf = 0.72 - (0.14 if shield_report.risk_level == "high" else 0.06 if shield_report.risk_level == "medium" else 0.0)
        if shield_report.checked_entries > 0:
            raw_conf += 0.06  # Grounded in owner's real ledger history
        confidence = float(round(min(0.90, max(0.35, raw_conf)), 4))

        tier_map: dict[str, CouncilTier] = {
            "twin": "local",
            "critic": "local",
            "strategist": "local",
            "chair": "local",
        }
        if council_tiers:
            for agent_key, tier_val in council_tiers.items():
                if agent_key in tier_map:
                    tier_map[agent_key] = tier_val

        council = [
            {"agent": "twin", "tier": tier_map["twin"]},
            {"agent": "critic", "tier": tier_map["critic"]},
            {"agent": "strategist", "tier": tier_map["strategist"]},
            {"agent": "chair", "tier": tier_map["chair"]},
        ]

        predicted_risks_clean = [_truncate(r, 300) for r in failure_risks[:10]]

        receipt_payload: dict[str, Any] = {
            "schema": SCHEMA_ID,
            "receipt_id": receipt_id,
            "created_at": created_at,
            "mode": receipt_mode,
            "seed": int(run_seed),
            "question": _truncate(cleaned_question, 600),
            "decision_id": decision_id,
            "council": council,
            "predictions": predictions,
            "predicted_risks": predicted_risks_clean,
            "confidence": confidence,
            "outcome": {
                "resolved_at": None,
                "results": [],
                "brier": None,
            },
        }
        # Strict validation against generated sdt.prediction-receipt/1 Pydantic model (R20).
        validated_receipt = validate_receipt(receipt_payload)
        receipt_dict = receipt_to_dict(validated_receipt)

        shield_summary = (
            f"Pre-Mortem Shield flagged {len(shield_report.warnings)} historical match(es) "
            f"(risk={shield_report.risk_level}; top={shield_report.warnings[0].decision_id})."
            if shield_report.warnings
            else f"Pre-Mortem Shield checked {shield_report.checked_entries} ledger entry/entries with risk={shield_report.risk_level}."
        )
        synthesis = (
            f"[{public_mode}] Realistic baseline carries {p_real:.0%} weight (~{real_hours:.1f}h), "
            f"optimal guided path {p_opt:.0%} (~{opt_hours:.1f}h), and failure mode {p_fail:.0%} "
            f"(~{fail_hours:.1f}h). {shield_summary} Start with the Week-1 test before locking full scope."
        )

        result = SimulationResult(
            receipt_id=receipt_id,
            created_at=created_at,
            mode=public_mode,
            receipt_mode=receipt_mode,
            seed=run_seed,
            question=cleaned_question,
            horizon_days=horizon_days,
            weekly_hours=float(weekly_hours),
            domain=effective_domain,
            tags=norm_tags,
            decision_id=decision_id,
            intentions=list(tmpl["intentions"]),
            assumptions=list(tmpl["assumptions"]),
            branches=branches,
            premortem_shield=shield_report,
            week1_experiment=tmpl["week1_experiment"],
            synthesis=synthesis,
            disclaimer=DISCLAIMER_TEXT,
            receipt=receipt_dict,
        )

        if self.store is not None and persist:
            self.store.save_run(result)

        return result
