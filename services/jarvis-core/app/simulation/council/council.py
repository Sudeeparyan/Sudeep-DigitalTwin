"""Multi-Tier Council Mode & Seeded Deterministic Execution (SDT-SIM-003, F-60, F-61).

Implements pure domain multi-agent council deliberation (AGENTS.md R13):
1. **Intention First (F-61):** every panelist announces its explicit intention and assumptions
   before reasoning.
2. **Multi-Tier Panelists (F-60):** Realistic Twin (`local-openjarvis`), Pre-Mortem Critic
   (`claude-cli`), and Jarvis Strategist (`antigravity-cli`) answer independently across
   distinct router tiers (or via a 100% deterministic offline/CI `fixture` backend).
3. **Blind Peer Ranking:** panelist answers are anonymized with seeded blind labels
   (`Response A`, `Response B`, `Response C`) stripped of model/tier/role identifiers; each
   panelist scores and ranks the other blinded responses.
4. **Chairman Synthesis:** aggregates blind peer rankings with deterministic seeded
   tie-breaking, computes an inter-reviewer consensus score, surfaces explicit dissenting
   risk callouts, and synthesizes actionable guidance.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
from dataclasses import dataclass
from typing import Any, Literal, Mapping, Protocol, Sequence

from openjarvis.core.types import Message, Role
from pydantic import BaseModel, ConfigDict, Field

from ...core.owner import Caller
from ...ledger.shield import ANTI_PATTERNS, PreMortemReport, check_premortem, detect_antipatterns
from ...ledger.store import VALID_DOMAINS, DecisionLedgerStore
from ...providers.errors import TierQuotaExhausted, TierRefused, TierUnavailable
from ...providers.hybrid_router import AGY, CLAUDE, LOCAL, OWNER_ONLY, HybridRouterEngine
from ..engine import DISCLAIMER_TEXT

CouncilTierName = Literal["local-openjarvis", "claude-cli", "antigravity-cli", "fixture"]
AgreementLevel = Literal["strong", "moderate", "split"]
RiskSeverity = Literal["high", "medium", "low"]

COUNCIL_TIERS: tuple[CouncilTierName, ...] = (
    "local-openjarvis",
    "claude-cli",
    "antigravity-cli",
    "fixture",
)

_TIER_ALIASES: dict[str, CouncilTierName] = {
    "local-openjarvis": "local-openjarvis",
    "local": "local-openjarvis",
    "openjarvis": "local-openjarvis",
    "ollama": "local-openjarvis",
    "claude-cli": "claude-cli",
    "claude_cli": "claude-cli",
    "claude": "claude-cli",
    "antigravity-cli": "antigravity-cli",
    "antigravity_cli": "antigravity-cli",
    "antigravity": "antigravity-cli",
    "agy": "antigravity-cli",
    "fixture": "fixture",
    "deterministic": "fixture",
    "offline": "fixture",
}

_COUNCIL_TIER_TO_ROUTER: dict[CouncilTierName, str | None] = {
    "local-openjarvis": LOCAL,
    "claude-cli": CLAUDE,
    "antigravity-cli": AGY,
    "fixture": None,
}

_ANTI_PATTERN_LABELS: dict[str, str] = {p.name: p.label for p in ANTI_PATTERNS}

_BLIND_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class CouncilError(ValueError):
    """Raised on invalid Council configuration, tier selection, or auth violation."""


# ---------------------------------------------------------------------------
# Pure domain models (R13)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PanelistSpec:
    """Definition of one panelist seat in the multi-tier council."""

    panelist_id: str
    role: str
    tier: CouncilTierName
    policy: str
    focus: str


DEFAULT_PANELISTS: tuple[PanelistSpec, ...] = (
    PanelistSpec(
        panelist_id="twin",
        role="Realistic Sudeep Twin",
        tier="local-openjarvis",
        policy="quick",
        focus="actual execution velocity, bandwidth realism, and concrete delivery trade-offs",
    ),
    PanelistSpec(
        panelist_id="critic",
        role="Pre-Mortem Critic",
        tier="claude-cli",
        policy="deep",
        focus="historical failure modes, blind spots, hidden coupling, and irreversible risks",
    ),
    PanelistSpec(
        panelist_id="strategist",
        role="Jarvis Strategist",
        tier="antigravity-cli",
        policy="research",
        focus="North-Star leverage, reversible Week-1 experiments, and risk-adjusted expected value",
    ),
)

DEFAULT_CHAIR_TIER: CouncilTierName = "claude-cli"


class PanelistAnswer(BaseModel):
    """Independent Stage-1 response from one council panelist."""

    model_config = ConfigDict(extra="forbid")

    panelist_id: str = Field(..., min_length=1, max_length=40)
    role: str = Field(..., min_length=1, max_length=80)
    tier: CouncilTierName
    executed_via: str = Field(..., min_length=1, max_length=40)
    blind_label: str = Field(..., min_length=1, max_length=32)
    intention: str = Field(..., min_length=1, max_length=400)
    assumptions: list[str] = Field(..., min_length=1)
    answer: str = Field(..., min_length=1, max_length=4000)
    risks: list[str] = Field(default_factory=list)
    guardrails: list[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    tokens: int = Field(..., ge=0)
    ms: int = Field(..., ge=0)


class BlindSubmission(BaseModel):
    """Anonymized response payload shown to peer reviewers (zero model/tier/role leakage)."""

    model_config = ConfigDict(extra="forbid")

    blind_label: str = Field(..., min_length=1, max_length=32)
    intention: str = Field(..., min_length=1, max_length=400)
    assumptions: list[str] = Field(default_factory=list)
    answer: str = Field(..., min_length=1, max_length=4000)
    risks: list[str] = Field(default_factory=list)
    guardrails: list[str] = Field(default_factory=list)


class PeerReview(BaseModel):
    """Stage-2 blind peer ranking emitted by one reviewer over anonymized peer responses."""

    model_config = ConfigDict(extra="forbid")

    reviewer_id: str = Field(..., min_length=1, max_length=40)
    reviewer_tier: CouncilTierName
    executed_via: str = Field(..., min_length=1, max_length=40)
    blind_ranking: list[str] = Field(..., min_length=1)
    scores: dict[str, float] = Field(..., min_length=1)
    critique: str = Field(..., min_length=1, max_length=1200)
    dissent_flags: list[str] = Field(default_factory=list)
    tokens: int = Field(..., ge=0)
    ms: int = Field(..., ge=0)


class RankedAnswer(BaseModel):
    """Aggregated post-peer-review ranking entry."""

    model_config = ConfigDict(extra="forbid")

    rank: int = Field(..., ge=1)
    panelist_id: str = Field(..., min_length=1, max_length=40)
    role: str = Field(..., min_length=1, max_length=80)
    tier: CouncilTierName
    blind_label: str = Field(..., min_length=1, max_length=32)
    mean_peer_score: float = Field(..., ge=0.0, le=10.0)
    borda_points: int = Field(..., ge=0)
    tie_break_rank: int = Field(..., ge=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    answer: str = Field(..., min_length=1, max_length=4000)


class DissentingRisk(BaseModel):
    """Explicit minority or pre-mortem risk preserved by the Chairman."""

    model_config = ConfigDict(extra="forbid")

    source_panelist_id: str = Field(..., min_length=1, max_length=40)
    blind_label: str = Field(..., min_length=1, max_length=32)
    severity: RiskSeverity
    risk: str = Field(..., min_length=1, max_length=400)
    mitigation: str = Field(..., min_length=1, max_length=400)


class ChairmanSynthesis(BaseModel):
    """Stage-3 Chairman Synthesis combining ranked answers, consensus, and dissenting risks."""

    model_config = ConfigDict(extra="forbid")

    chair_tier: CouncilTierName
    executed_via: str = Field(..., min_length=1, max_length=40)
    winner_panelist_id: str = Field(..., min_length=1, max_length=40)
    winner_blind_label: str = Field(..., min_length=1, max_length=32)
    synthesis: str = Field(..., min_length=1, max_length=4000)
    recommended_actions: list[str] = Field(..., min_length=1)
    consensus_score: float = Field(..., ge=0.0, le=1.0)
    agreement_level: AgreementLevel
    dissenting_risks: list[DissentingRisk] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    disclaimer: str = Field(..., min_length=1, max_length=500)
    tokens: int = Field(..., ge=0)
    ms: int = Field(..., ge=0)


class CouncilRunResult(BaseModel):
    """Complete deterministic output of one multi-tier Council run."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=2000)
    mode: str = Field(..., min_length=1, max_length=40)
    seed: int = Field(..., ge=0)
    config_hash: str = Field(..., pattern=r"^[0-9a-f]{12,64}$")
    trace_id: str = Field(..., min_length=1, max_length=120)
    backend: str = Field(..., min_length=1, max_length=40)
    switches: dict[str, Any] = Field(default_factory=dict)
    context_cards: list[str] = Field(default_factory=list)
    blind_map: dict[str, str] = Field(default_factory=dict)
    tie_break_order: list[str] = Field(default_factory=list)
    panelists: list[PanelistAnswer] = Field(..., min_length=2)
    peer_reviews: list[PeerReview] = Field(..., min_length=2)
    ranked_answers: list[RankedAnswer] = Field(..., min_length=2)
    chairman: ChairmanSynthesis
    premortem_risk_level: str = Field(default="clear")
    total_tokens: int = Field(..., ge=0)
    total_ms: int = Field(..., ge=0)


# ---------------------------------------------------------------------------
# Pure helpers (R13)
# ---------------------------------------------------------------------------


def normalize_tier(tier: str) -> CouncilTierName:
    """Normalize a council tier name or alias to a canonical `CouncilTierName`."""
    cleaned = (tier or "").strip().lower()
    if cleaned not in _TIER_ALIASES:
        allowed = ", ".join(COUNCIL_TIERS)
        raise CouncilError(f"unknown council tier {tier!r}; expected one of: {allowed}")
    return _TIER_ALIASES[cleaned]


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _normalize_switches(
    *,
    mode: str,
    options: Sequence[str],
    context: str | None,
    domain: str | None,
    tags: Sequence[str],
    tiers: Sequence[CouncilTierName],
    chair_tier: CouncilTierName,
    backend: str,
    extra_switches: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    if extra_switches:
        for k, v in extra_switches.items():
            merged[str(k)] = v
    merged.update(
        {
            "backend": backend,
            "blind_review": True,
            "chair_tier": chair_tier,
            "domain": domain,
            "mode": mode,
            "options": list(options),
            "tags": list(tags),
            "tiers": list(tiers),
        }
    )
    if context:
        merged["context_sha12"] = hashlib.sha256(context.encode("utf-8")).hexdigest()[:12]
    return {k: merged[k] for k in sorted(merged.keys())}


def compute_council_config_hash(question: str, switches: Mapping[str, Any]) -> str:
    """Return a deterministic 64-char hex SHA-256 hash of `(question, switches)`."""
    payload = _canonical_json({"question": question.strip(), "switches": dict(switches)}).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def derive_council_seed(question: str, switches: Mapping[str, Any]) -> int:
    """Derive a deterministic non-negative integer seed from `(question, switches)`."""
    digest = compute_council_config_hash(question, switches)
    return int(digest[:8], 16)


def _truncate(text: str, limit: int) -> str:
    compact = re.sub(r"\s+", " ", (text or "").strip())
    if len(compact) <= limit:
        return compact
    return compact[: max(1, limit - 3)].rstrip() + "..."


def _sanitize_blind_text(text: str, forbidden_tokens: Sequence[str]) -> str:
    """Strip any accidental model/tier/role identifier from a blinded submission."""
    cleaned = text
    for token in forbidden_tokens:
        if not token:
            continue
        cleaned = re.sub(re.escape(token), "[redacted-panelist]", cleaned, flags=re.IGNORECASE)
    return cleaned


def _stable_score_feature(text: str, keywords: Sequence[str]) -> float:
    lower = text.lower()
    hits = sum(1 for kw in keywords if kw in lower)
    return min(1.0, hits / max(1, len(keywords)))


def _compute_consensus(peer_reviews: Sequence[PeerReview], blind_labels: Sequence[str]) -> tuple[float, AgreementLevel]:
    """Compute inter-reviewer consensus in `[0.0, 1.0]` from blind peer score dispersion.

    Combines (a) normalized pairwise rank agreement on shared peer pairs and (b) low score
    variance across reviewers for each blinded submission.
    """
    if not peer_reviews or len(blind_labels) < 2:
        return (1.0, "strong")

    # 1. Score-dispersion component (0..10 scale -> normalized stdev)
    stdevs: list[float] = []
    for label in blind_labels:
        vals = [rev.scores[label] for rev in peer_reviews if label in rev.scores]
        if len(vals) >= 2:
            mean_v = sum(vals) / len(vals)
            var = sum((v - mean_v) ** 2 for v in vals) / len(vals)
            stdevs.append(math.sqrt(var))
    if stdevs:
        mean_sd = sum(stdevs) / len(stdevs)
        score_agreement = max(0.0, min(1.0, 1.0 - (mean_sd / 3.5)))
    else:
        score_agreement = 0.75

    # 2. Pairwise preference concordance across reviewers that both ranked the same pair
    concordant = 0
    comparable = 0
    for i, r1 in enumerate(peer_reviews):
        pos1 = {lbl: idx for idx, lbl in enumerate(r1.blind_ranking)}
        for r2 in peer_reviews[i + 1 :]:
            pos2 = {lbl: idx for idx, lbl in enumerate(r2.blind_ranking)}
            shared = sorted(set(pos1.keys()) & set(pos2.keys()))
            for a_idx, a in enumerate(shared):
                for b in shared[a_idx + 1 :]:
                    comparable += 1
                    if (pos1[a] < pos1[b]) == (pos2[a] < pos2[b]):
                        concordant += 1

    if comparable > 0:
        rank_agreement = concordant / comparable
        consensus = 0.55 * score_agreement + 0.45 * rank_agreement
    else:
        consensus = score_agreement

    consensus = round(max(0.0, min(1.0, consensus)), 4)
    if consensus >= 0.75:
        level: AgreementLevel = "strong"
    elif consensus >= 0.45:
        level = "moderate"
    else:
        level = "split"
    return (consensus, level)


# ---------------------------------------------------------------------------
# Backend Protocol & Implementations (Fixture + HybridRouter)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DraftAnswer:
    intention: str
    assumptions: list[str]
    answer: str
    risks: list[str]
    guardrails: list[str]
    confidence: float
    executed_via: str
    tokens: int
    ms: int


@dataclass(frozen=True)
class DraftReview:
    blind_ranking: list[str]
    scores: dict[str, float]
    critique: str
    dissent_flags: list[str]
    executed_via: str
    tokens: int
    ms: int


@dataclass(frozen=True)
class DraftChair:
    synthesis: str
    recommended_actions: list[str]
    confidence: float
    executed_via: str
    tokens: int
    ms: int


class CouncilBackend(Protocol):
    """Backend protocol producing panelist answers, blind peer reviews, and chairman synthesis."""

    backend_name: str

    def generate_panelist(
        self,
        spec: PanelistSpec,
        *,
        question: str,
        mode: str,
        options: Sequence[str],
        context: str | None,
        shield: PreMortemReport,
        detected_patterns: set[str],
        rng: random.Random,
        caller: Caller,
    ) -> DraftAnswer: ...

    def review_peers(
        self,
        reviewer: PanelistSpec,
        *,
        question: str,
        mode: str,
        blind_peers: Sequence[BlindSubmission],
        rng: random.Random,
        caller: Caller,
    ) -> DraftReview: ...

    def synthesize_chair(
        self,
        *,
        chair_tier: CouncilTierName,
        question: str,
        mode: str,
        ranked_answers: Sequence[RankedAnswer],
        peer_reviews: Sequence[PeerReview],
        dissenting_risks: Sequence[DissentingRisk],
        consensus_score: float,
        agreement_level: AgreementLevel,
        shield: PreMortemReport,
        rng: random.Random,
        caller: Caller,
    ) -> DraftChair: ...


class FixtureCouncilBackend:
    """100% deterministic offline/CI backend for multi-tier Council Mode (F-60, F-61).

    Produces distinct, role-grounded answers for each panelist seat (`twin`, `critic`,
    `strategist`), blind rubric-based peer reviews, and Chairman Synthesis using only the
    passed seeded `random.Random` instance (zero wall-clock or network dependencies).
    """

    backend_name = "fixture"

    def generate_panelist(
        self,
        spec: PanelistSpec,
        *,
        question: str,
        mode: str,
        options: Sequence[str],
        context: str | None,
        shield: PreMortemReport,
        detected_patterns: set[str],
        rng: random.Random,
        caller: Caller,
    ) -> DraftAnswer:
        del caller  # fixture backend is pure and offline
        short_q = _truncate(question, 120)
        opt_a = options[0] if len(options) >= 1 else "primary path"
        opt_b = options[1] if len(options) >= 2 else "hedged fallback"
        shield_ids = [w.decision_id for w in shield.warnings[:3]]
        shield_rules = [m.check for m in shield.mandatory_mitigations[:3]]
        pattern_names = sorted(detected_patterns)

        jitter = rng.uniform(-0.025, 0.025)
        token_jitter = rng.randint(0, 18)
        ms_jitter = rng.randint(0, 12)

        if spec.panelist_id == "twin":
            intention = (
                f"Model Sudeep's realistic weekly execution bandwidth and glue-work friction for '{short_q}' "
                f"before recommending a commitment level."
            )
            assumptions = [
                f"Mode '{mode}' must fit inside realistic sustainable deep-work blocks without weekend crunch.",
                f"Integration, verification, and auth glue typically expand '{opt_a}' by 25-40% over naive estimates.",
            ]
            if context:
                assumptions.append(f"Grounded in supplied scenario context: {_truncate(context, 120)}")
            answer = (
                f"Realistic baseline assessment for '{short_q}': commit to '{opt_a}' only if scope is "
                f"capped to one verifiable vertical slice with a 20% integration buffer; defer '{opt_b}' "
                f"until Week-1 throughput confirms actual velocity. Protect deep-work blocks and enforce "
                f"automated regression checks so glue work does not trigger late-week slippage."
            )
            risks = [
                "Underestimating integration glue and test wiring can silently consume 30% of the sprint.",
                "Context switching across parallel tracks erodes weekly completion reliability.",
            ]
            guardrails = [
                "Cap active WIP to one thin vertical slice until end-to-end tests pass.",
                "Run a Friday check-in comparing planned vs. actual hours against the prediction receipt.",
            ]
            base_conf = 0.74 - (0.06 if shield.risk_level == "high" else 0.0)
            base_tokens, base_ms = 210, 42

        elif spec.panelist_id == "critic":
            intention = (
                f"Assume '{short_q}' failed 60 days from now, cross-check historical mistakes and anti-patterns, "
                f"and expose the sharpest failure chains before commitment."
            )
            assumptions = [
                "Past failure patterns repeat under deadline pressure unless blocked by explicit gates.",
                f"Evaluating failure modes across '{opt_a}' and '{opt_b}' with zero optimism bias.",
            ]
            if shield_ids:
                assumptions.append(f"Historical Mistake Shield warnings active: {', '.join(shield_ids)}.")
            shield_clause = (
                f" Historical ledger matches ({', '.join(shield_ids)}) elevate repeat-mistake risk to {shield.risk_level}."
                if shield_ids
                else " No direct ledger warnings fired, so focus on structural blind spots and hidden coupling."
            )
            pattern_clause = (
                f" Detected anti-patterns: {', '.join(_ANTI_PATTERN_LABELS.get(p, p) for p in pattern_names)}."
                if pattern_names
                else ""
            )
            answer = (
                f"Pre-mortem critique for '{short_q}': the primary failure mode is locking into '{opt_a}' "
                f"without kill criteria, skipping regression verification under time pressure, and absorbing "
                f"unbounded scope creep.{shield_clause}{pattern_clause} Require explicit rollback triggers "
                f"and a mandatory Week-1 failure drill before expanding effort."
            )
            risks = [
                *(
                    _truncate(f"[{w.decision_id}] {w.title}: {w.mistake_root_cause or w.explanation}", 260)
                    for w in shield.warnings[:3]
                ),
                *(f"Anti-pattern trigger: {_ANTI_PATTERN_LABELS.get(p, p)}" for p in pattern_names[:3]),
            ]
            if not risks:
                risks = [
                    "Premature irreversible commitment without kill criteria or rollback path.",
                    "Skipping automated verification under deadline pressure.",
                ]
            guardrails = list(dict.fromkeys(shield_rules + [
                "Write explicit stop/pivot kill criteria before allocating full sprint hours.",
                "Require automated test and privacy gates to pass before any milestone sign-off.",
            ]))
            base_conf = 0.79 + (0.05 if shield.warnings else 0.0)
            base_tokens, base_ms = 265, 68

        else:  # strategist or custom seat
            intention = (
                f"Design the highest expected-value, reversible trajectory for '{short_q}' aligned with "
                f"North-Star goals while neutralizing Critic risks cheaply in Week 1."
            )
            assumptions = [
                f"A 4-hour reversible Week-1 spike de-risks '{opt_a}' vs '{opt_b}' faster than prolonged debate.",
                "Every risk surfaced by pre-mortem review can be turned into a measurable verification gate.",
            ]
            answer = (
                f"Strategic optimal path for '{short_q}': execute a bounded Week-1 validation spike on "
                f"'{opt_a}' with explicit go/no-go metrics, keep '{opt_b}' warm as a clean fallback until "
                f"the spike passes, and lock automated contract + privacy checks on day one. This captures "
                f"maximum North-Star leverage while keeping downside strictly reversible."
            )
            risks = [
                "Over-optimizing strategy without respecting realistic weekly hour caps drifts back into crunch.",
                "Leaving fallback options open too long can split attention if Week-1 kill criteria are vague.",
            ]
            guardrails = list(dict.fromkeys([
                f"Timebox a 4-hour Week-1 validation spike on '{opt_a}' with binary pass/fail criteria.",
                "Lock scope immediately once Week-1 evidence passes; park secondary ideas in backlog.",
                *shield_rules[:2],
            ]))
            base_conf = 0.77
            base_tokens, base_ms = 240, 56

        return DraftAnswer(
            intention=_truncate(intention, 380),
            assumptions=assumptions,
            answer=answer,
            risks=risks,
            guardrails=guardrails,
            confidence=round(max(0.25, min(0.95, base_conf + jitter)), 4),
            executed_via="fixture",
            tokens=base_tokens + token_jitter,
            ms=base_ms + ms_jitter,
        )

    def review_peers(
        self,
        reviewer: PanelistSpec,
        *,
        question: str,
        mode: str,
        blind_peers: Sequence[BlindSubmission],
        rng: random.Random,
        caller: Caller,
    ) -> DraftReview:
        del question, mode, caller
        # Each reviewer emphasizes slightly different rubric weights over the BLIND submissions only.
        if reviewer.panelist_id == "twin":
            rubric_weights = (0.35, 0.25, 0.40)  # realism, risk, actionability
        elif reviewer.panelist_id == "critic":
            rubric_weights = (0.20, 0.55, 0.25)
        else:
            rubric_weights = (0.30, 0.30, 0.40)

        w_real, w_risk, w_act = rubric_weights
        scored_rows: list[tuple[float, float, str]] = []
        scores: dict[str, float] = {}
        dissent_flags: list[str] = []

        for peer in blind_peers:
            blob = " ".join([peer.intention, peer.answer, *peer.assumptions, *peer.risks, *peer.guardrails])
            f_real = _stable_score_feature(blob, ("buffer", "bandwidth", "vertical slice", "velocity", "hours", "wip"))
            f_risk = _stable_score_feature(blob, ("pre-mortem", "failure", "risk", "rollback", "kill criteria", "guardrail"))
            f_act = _stable_score_feature(blob, ("week-1", "spike", "automated", "check", "metric", "test"))

            guardrail_bonus = min(0.6, 0.15 * len(peer.guardrails))
            risk_bonus = min(0.5, 0.15 * len(peer.risks))
            # Seeded deterministic micro-calibration (keeps scores stable yet allows seed-sensitive tie-breaks).
            seed_delta = rng.uniform(-0.18, 0.18)
            raw = 6.2 + (2.4 * (w_real * f_real + w_risk * f_risk + w_act * f_act)) + guardrail_bonus + risk_bonus + seed_delta
            score = round(max(1.0, min(9.9, raw)), 2)
            scores[peer.blind_label] = score
            tie_noise = rng.random()
            scored_rows.append((score, tie_noise, peer.blind_label))

            if len(peer.risks) == 0:
                dissent_flags.append(f"{peer.blind_label} omitted explicit failure risks.")
            elif reviewer.panelist_id == "critic" and f_risk < 0.5:
                dissent_flags.append(f"{peer.blind_label} under-weighted pre-mortem rollback triggers.")

        scored_rows.sort(key=lambda row: (-row[0], -row[1], row[2]))
        blind_ranking = [row[2] for row in scored_rows]
        top_lbl = blind_ranking[0]
        bottom_lbl = blind_ranking[-1]
        critique = (
            f"Blind evaluation ranks {top_lbl} highest ({scores[top_lbl]:.2f}/10) for concrete guardrails "
            f"and falsifiable execution framing, ahead of {bottom_lbl} ({scores[bottom_lbl]:.2f}/10)."
        )
        return DraftReview(
            blind_ranking=blind_ranking,
            scores=scores,
            critique=_truncate(critique, 1000),
            dissent_flags=dissent_flags,
            executed_via="fixture",
            tokens=135 + rng.randint(0, 14),
            ms=28 + rng.randint(0, 9),
        )

    def synthesize_chair(
        self,
        *,
        chair_tier: CouncilTierName,
        question: str,
        mode: str,
        ranked_answers: Sequence[RankedAnswer],
        peer_reviews: Sequence[PeerReview],
        dissenting_risks: Sequence[DissentingRisk],
        consensus_score: float,
        agreement_level: AgreementLevel,
        shield: PreMortemReport,
        rng: random.Random,
        caller: Caller,
    ) -> DraftChair:
        del chair_tier, peer_reviews, caller
        short_q = _truncate(question, 110)
        winner = ranked_answers[0]
        runner_up = ranked_answers[1] if len(ranked_answers) > 1 else winner
        dissent_note = (
            f" Preserves {len(dissenting_risks)} explicit dissenting risk callout(s) (top: "
            f"{_truncate(dissenting_risks[0].risk, 100)})."
            if dissenting_risks
            else " No unresolved minority risk objections remain."
        )
        shield_note = (
            f" Pre-Mortem Shield risk={shield.risk_level} ({len(shield.warnings)} ledger match(es))."
            if shield.warnings
            else ""
        )
        synthesis = (
            f"Chairman Synthesis [{mode}] for '{short_q}': adopts {winner.role} ({winner.blind_label}, "
            f"mean peer score {winner.mean_peer_score:.2f}/10) as primary direction, reinforced by "
            f"{runner_up.role}'s constraints. Council agreement is {agreement_level} "
            f"(consensus={consensus_score:.2f}).{shield_note}{dissent_note}"
        )
        actions = [
            f"Execute {winner.role}'s bounded Week-1 validation gate before committing full effort.",
            "Enforce all dissenting pre-mortem guardrails and automated verification checks up front.",
            "Log a prediction receipt and review actual outcomes at Friday calibration.",
        ]
        if dissenting_risks:
            actions.insert(1, f"Mitigate top dissenting risk: {_truncate(dissenting_risks[0].mitigation, 180)}")

        base_conf = 0.55 + 0.30 * consensus_score - (0.08 if shield.risk_level == "high" else 0.0)
        conf = round(max(0.30, min(0.92, base_conf + rng.uniform(-0.01, 0.01))), 4)
        return DraftChair(
            synthesis=_truncate(synthesis, 3800),
            recommended_actions=actions[:5],
            confidence=conf,
            executed_via="fixture",
            tokens=195 + rng.randint(0, 16),
            ms=45 + rng.randint(0, 10),
        )


class RouterCouncilBackend:
    """Live multi-tier backend dispatching each panelist to its assigned `HybridRouterEngine` tier.

    Enforces AGENTS.md R22 (subscription CLI tiers `claude-cli` and `antigravity-cli` are strictly
    owner-only) and gracefully falls back to `FixtureCouncilBackend` only when explicitly enabled
    (`allow_fixture_fallback=True`), always recording the honest `executed_via` tier (R19).
    """

    backend_name = "router"

    def __init__(
        self,
        router: HybridRouterEngine,
        *,
        allow_fixture_fallback: bool = True,
        max_tokens: int = 768,
    ) -> None:
        self.router = router
        self.allow_fixture_fallback = allow_fixture_fallback
        self.max_tokens = max_tokens
        self._fallback = FixtureCouncilBackend()

    def _call_tier(
        self,
        council_tier: CouncilTierName,
        policy: str,
        messages: Sequence[Message],
        caller: Caller,
    ) -> tuple[dict[str, Any] | None, str]:
        router_tier_name = _COUNCIL_TIER_TO_ROUTER.get(council_tier)
        if router_tier_name is None:
            return (None, "fixture")
        if router_tier_name in OWNER_ONLY and not caller.owner:
            raise CouncilError(f"tier {council_tier!r} is owner-only (AGENTS.md R22)")
        tier = self.router.tiers.get(router_tier_name)
        if tier is None:
            if self.allow_fixture_fallback:
                return (None, "fixture")
            raise CouncilError(f"router tier {council_tier!r} ({router_tier_name}) is not configured")
        now = self.router.clock()
        skip = self.router._skip_reason(tier, caller, now)
        if skip:
            if self.allow_fixture_fallback:
                return (None, "fixture")
            raise CouncilError(f"router tier {council_tier!r} skipped: {skip}")
        try:
            res = tier.engine.generate(
                messages,
                model=tier.model_for(policy),
                temperature=0.2,
                max_tokens=self.max_tokens,
            )
            tier.breaker.success()
            return (res, council_tier)
        except (TierQuotaExhausted, TierRefused, TierUnavailable, Exception) as exc:
            if isinstance(exc, TierQuotaExhausted):
                tier.breaker.quota(self.router.clock(), exc.resets_at, str(exc))
            elif not isinstance(exc, TierRefused):
                tier.breaker.failure(self.router.clock(), f"{type(exc).__name__}: {exc}")
            if self.allow_fixture_fallback:
                return (None, "fixture")
            raise CouncilError(f"router tier {council_tier!r} failed: {exc}") from None

    @staticmethod
    def _parse_json_object(text: str) -> dict[str, Any] | None:
        cleaned = (text or "").strip()
        if not cleaned:
            return None
        try:
            obj = json.loads(cleaned)
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if not match:
                return None
            try:
                obj = json.loads(match.group(0))
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                return None

    def generate_panelist(
        self,
        spec: PanelistSpec,
        *,
        question: str,
        mode: str,
        options: Sequence[str],
        context: str | None,
        shield: PreMortemReport,
        detected_patterns: set[str],
        rng: random.Random,
        caller: Caller,
    ) -> DraftAnswer:
        baseline = self._fallback.generate_panelist(
            spec,
            question=question,
            mode=mode,
            options=options,
            context=context,
            shield=shield,
            detected_patterns=detected_patterns,
            rng=rng,
            caller=caller,
        )
        sys_msg = (
            f"You are {spec.role} in Sudeep's Multi-Tier Council ({mode}). Focus on {spec.focus}. "
            "State your intention and assumptions first, then your answer, risks, and guardrails. "
            "Return concise JSON with keys: intention, assumptions, answer, risks, guardrails, confidence."
        )
        user_msg = f"Question: {question}\nOptions: {', '.join(options) if options else 'none'}"
        if context:
            user_msg += f"\nContext: {context}"
        raw, executed_via = self._call_tier(
            spec.tier,
            spec.policy,
            [Message(role=Role.SYSTEM, content=sys_msg), Message(role=Role.USER, content=user_msg)],
            caller,
        )
        if raw is None:
            return baseline

        content = str(raw.get("content") or "").strip()
        usage = raw.get("usage") or {}
        tokens = int(usage.get("total_tokens") or baseline.tokens)
        parsed = self._parse_json_object(content)
        if parsed:
            assumptions = [str(a) for a in parsed.get("assumptions") or baseline.assumptions if str(a).strip()]
            risks = [str(r) for r in parsed.get("risks") or baseline.risks if str(r).strip()]
            guardrails = [str(g) for g in parsed.get("guardrails") or baseline.guardrails if str(g).strip()]
            conf_raw = parsed.get("confidence", baseline.confidence)
            try:
                conf = max(0.0, min(1.0, float(conf_raw)))
            except (TypeError, ValueError):
                conf = baseline.confidence
            return DraftAnswer(
                intention=_truncate(str(parsed.get("intention") or baseline.intention), 380),
                assumptions=assumptions or baseline.assumptions,
                answer=_truncate(str(parsed.get("answer") or content or baseline.answer), 3800),
                risks=risks or baseline.risks,
                guardrails=guardrails or baseline.guardrails,
                confidence=round(conf, 4),
                executed_via=executed_via,
                tokens=max(0, tokens),
                ms=baseline.ms,
            )
        return DraftAnswer(
            intention=baseline.intention,
            assumptions=baseline.assumptions,
            answer=_truncate(content or baseline.answer, 3800),
            risks=baseline.risks,
            guardrails=baseline.guardrails,
            confidence=baseline.confidence,
            executed_via=executed_via,
            tokens=max(0, tokens),
            ms=baseline.ms,
        )

    def review_peers(
        self,
        reviewer: PanelistSpec,
        *,
        question: str,
        mode: str,
        blind_peers: Sequence[BlindSubmission],
        rng: random.Random,
        caller: Caller,
    ) -> DraftReview:
        baseline = self._fallback.review_peers(
            reviewer,
            question=question,
            mode=mode,
            blind_peers=blind_peers,
            rng=rng,
            caller=caller,
        )
        peer_block = "\n\n".join(
            f"[{p.blind_label}]\nIntention: {p.intention}\nAnswer: {p.answer}\nRisks: {'; '.join(p.risks)}"
            for p in blind_peers
        )
        sys_msg = (
            "You are performing a BLIND peer review. Model and agent identities are hidden. "
            "Rank the responses from best to worst using ONLY their blind labels (e.g. Response A) "
            "and score each from 0 to 10. Return JSON with keys: blind_ranking, scores, critique, dissent_flags."
        )
        user_msg = f"Question: {question}\n\nAnonymized Peer Responses:\n{peer_block}"
        raw, executed_via = self._call_tier(
            reviewer.tier,
            reviewer.policy,
            [Message(role=Role.SYSTEM, content=sys_msg), Message(role=Role.USER, content=user_msg)],
            caller,
        )
        if raw is None:
            return baseline

        content = str(raw.get("content") or "").strip()
        usage = raw.get("usage") or {}
        tokens = int(usage.get("total_tokens") or baseline.tokens)
        valid_labels = [p.blind_label for p in blind_peers]
        valid_set = set(valid_labels)
        parsed = self._parse_json_object(content)
        if parsed:
            raw_scores = parsed.get("scores")
            scores: dict[str, float] = {}
            if isinstance(raw_scores, dict):
                for lbl in valid_labels:
                    if lbl in raw_scores:
                        try:
                            scores[lbl] = round(max(0.0, min(10.0, float(raw_scores[lbl]))), 2)
                        except (TypeError, ValueError):
                            scores[lbl] = baseline.scores[lbl]
                    else:
                        scores[lbl] = baseline.scores[lbl]
            else:
                scores = dict(baseline.scores)

            raw_ranking = parsed.get("blind_ranking")
            if isinstance(raw_ranking, list) and set(raw_ranking) == valid_set and len(raw_ranking) == len(valid_labels):
                ranking = [str(x) for x in raw_ranking]
            else:
                ranking = sorted(valid_labels, key=lambda lbl: (-scores[lbl], lbl))

            critique = _truncate(str(parsed.get("critique") or baseline.critique), 1000)
            flags = [str(f) for f in (parsed.get("dissent_flags") or baseline.dissent_flags) if str(f).strip()]
            return DraftReview(
                blind_ranking=ranking,
                scores=scores,
                critique=critique,
                dissent_flags=flags,
                executed_via=executed_via,
                tokens=max(0, tokens),
                ms=baseline.ms,
            )
        return DraftReview(
            blind_ranking=baseline.blind_ranking,
            scores=baseline.scores,
            critique=_truncate(content or baseline.critique, 1000),
            dissent_flags=baseline.dissent_flags,
            executed_via=executed_via,
            tokens=max(0, tokens),
            ms=baseline.ms,
        )

    def synthesize_chair(
        self,
        *,
        chair_tier: CouncilTierName,
        question: str,
        mode: str,
        ranked_answers: Sequence[RankedAnswer],
        peer_reviews: Sequence[PeerReview],
        dissenting_risks: Sequence[DissentingRisk],
        consensus_score: float,
        agreement_level: AgreementLevel,
        shield: PreMortemReport,
        rng: random.Random,
        caller: Caller,
    ) -> DraftChair:
        baseline = self._fallback.synthesize_chair(
            chair_tier=chair_tier,
            question=question,
            mode=mode,
            ranked_answers=ranked_answers,
            peer_reviews=peer_reviews,
            dissenting_risks=dissenting_risks,
            consensus_score=consensus_score,
            agreement_level=agreement_level,
            shield=shield,
            rng=rng,
            caller=caller,
        )
        ranked_block = "\n".join(
            f"#{r.rank} {r.blind_label} ({r.role}, score={r.mean_peer_score:.2f}): {r.answer}"
            for r in ranked_answers
        )
        dissent_block = "\n".join(f"- [{d.severity}] {d.risk} -> {d.mitigation}" for d in dissenting_risks) or "- none"
        sys_msg = (
            "You are the Council Chairman. Synthesize the ranked answers into one crisp recommendation "
            "without suppressing dissenting risks. Return JSON with keys: synthesis, recommended_actions, confidence."
        )
        user_msg = (
            f"Question: {question}\nConsensus: {consensus_score:.2f} ({agreement_level})\n\n"
            f"Ranked Answers:\n{ranked_block}\n\nDissenting Risks:\n{dissent_block}"
        )
        raw, executed_via = self._call_tier(
            chair_tier,
            "deep",
            [Message(role=Role.SYSTEM, content=sys_msg), Message(role=Role.USER, content=user_msg)],
            caller,
        )
        if raw is None:
            return baseline

        content = str(raw.get("content") or "").strip()
        usage = raw.get("usage") or {}
        tokens = int(usage.get("total_tokens") or baseline.tokens)
        parsed = self._parse_json_object(content)
        if parsed:
            actions = [str(a) for a in (parsed.get("recommended_actions") or baseline.recommended_actions) if str(a).strip()]
            try:
                conf = max(0.0, min(1.0, float(parsed.get("confidence", baseline.confidence))))
            except (TypeError, ValueError):
                conf = baseline.confidence
            return DraftChair(
                synthesis=_truncate(str(parsed.get("synthesis") or content or baseline.synthesis), 3800),
                recommended_actions=actions or baseline.recommended_actions,
                confidence=round(conf, 4),
                executed_via=executed_via,
                tokens=max(0, tokens),
                ms=baseline.ms,
            )
        return DraftChair(
            synthesis=_truncate(content or baseline.synthesis, 3800),
            recommended_actions=baseline.recommended_actions,
            confidence=baseline.confidence,
            executed_via=executed_via,
            tokens=max(0, tokens),
            ms=baseline.ms,
        )


# ---------------------------------------------------------------------------
# Multi-Tier Council Runner
# ---------------------------------------------------------------------------


class CouncilRunner:
    """Runs multi-tier Council Mode with blind peer rankings, seeded RNG & Chairman Synthesis."""

    def __init__(
        self,
        *,
        backend: CouncilBackend | None = None,
        router: HybridRouterEngine | None = None,
        ledger_store: DecisionLedgerStore | None = None,
        ledger_entries: Sequence[Any] | None = None,
        panelists: Sequence[PanelistSpec] = DEFAULT_PANELISTS,
        chair_tier: CouncilTierName = DEFAULT_CHAIR_TIER,
    ) -> None:
        if len(panelists) < 2:
            raise CouncilError("council requires at least 2 panelists for peer review")
        self._default_backend = backend or FixtureCouncilBackend()
        self.router = router
        self.ledger_store = ledger_store
        self._ledger_entries = list(ledger_entries) if ledger_entries is not None else None
        self.panelists = tuple(panelists)
        self.chair_tier = normalize_tier(chair_tier)

    def _resolve_panelists(self, tiers: Sequence[str] | None) -> tuple[PanelistSpec, ...]:
        if not tiers:
            return self.panelists
        normalized = [normalize_tier(t) for t in tiers]
        if len(normalized) < 2:
            raise CouncilError("at least 2 panelist tiers are required")
        resolved: list[PanelistSpec] = []
        for idx, tier_name in enumerate(normalized):
            if idx < len(self.panelists):
                base = self.panelists[idx]
                resolved.append(
                    PanelistSpec(
                        panelist_id=base.panelist_id,
                        role=base.role,
                        tier=tier_name,
                        policy=base.policy,
                        focus=base.focus,
                    )
                )
            else:
                resolved.append(
                    PanelistSpec(
                        panelist_id=f"panelist-{idx + 1}",
                        role=f"Council Panelist {idx + 1}",
                        tier=tier_name,
                        policy="quick",
                        focus="independent second-order verification and risk checks",
                    )
                )
        return tuple(resolved)

    def _run_shield(
        self,
        proposal_blob: str,
        *,
        domain: str | None,
        tags: Sequence[str],
        ledger_store: DecisionLedgerStore | None,
        ledger_entries: Sequence[Any] | None,
    ) -> PreMortemReport:
        active_entries = ledger_entries if ledger_entries is not None else self._ledger_entries
        active_store = ledger_store if ledger_store is not None else self.ledger_store
        if active_entries is not None:
            return check_premortem(proposal_blob, domain=domain, tags=tags, k=5, entries=active_entries)
        if active_store is not None:
            return check_premortem(proposal_blob, domain=domain, tags=tags, k=5, store=active_store)
        return check_premortem(proposal_blob, domain=domain, tags=tags, k=5, entries=[])

    def _select_backend(
        self,
        backend_mode: Literal["fixture", "router"] | None,
        *,
        allow_fixture_fallback: bool = True,
    ) -> CouncilBackend:
        if backend_mode == "fixture":
            return FixtureCouncilBackend()
        if backend_mode == "router":
            if self.router is None:
                if allow_fixture_fallback:
                    return FixtureCouncilBackend()
                raise CouncilError("router backend requested but no HybridRouterEngine is attached")
            return RouterCouncilBackend(self.router, allow_fixture_fallback=allow_fixture_fallback)
        return self._default_backend

    def run(
        self,
        question: str,
        *,
        mode: str = "decision_tree",
        options: Sequence[str] = (),
        context: str | None = None,
        domain: str | None = None,
        tags: Sequence[str] = (),
        seed: int | None = None,
        tiers: Sequence[str] | None = None,
        chair_tier: str | None = None,
        backend: Literal["fixture", "router"] | None = None,
        switches: Mapping[str, Any] | None = None,
        caller: Caller | None = None,
        ledger_store: DecisionLedgerStore | None = None,
        ledger_entries: Sequence[Any] | None = None,
        allow_fixture_fallback: bool = True,
    ) -> CouncilRunResult:
        """Execute a deterministic multi-tier Council run with blind peer ranking & synthesis."""
        cleaned_question = (question or "").strip()
        if not cleaned_question:
            raise CouncilError("question must be a non-empty string")
        cleaned_mode = (mode or "decision_tree").strip().lower()
        if not cleaned_mode or len(cleaned_mode) > 40:
            raise CouncilError(f"invalid mode {mode!r}")
        if domain is not None and domain not in VALID_DOMAINS:
            raise CouncilError(f"unknown domain {domain!r}; expected one of {', '.join(VALID_DOMAINS)}")

        norm_options = [o.strip() for o in options if o and o.strip()]
        norm_tags = [t.strip().lower() for t in tags if t and t.strip()]
        active_panelists = self._resolve_panelists(tiers)
        active_chair_tier = normalize_tier(chair_tier) if chair_tier is not None else self.chair_tier
        active_backend = self._select_backend(backend, allow_fixture_fallback=allow_fixture_fallback)
        active_caller = caller or Caller(owner=True, via="council-local")

        norm_switches = _normalize_switches(
            mode=cleaned_mode,
            options=norm_options,
            context=context,
            domain=domain,
            tags=norm_tags,
            tiers=[p.tier for p in active_panelists],
            chair_tier=active_chair_tier,
            backend=active_backend.backend_name,
            extra_switches=switches,
        )
        config_hash = compute_council_config_hash(cleaned_question, norm_switches)
        run_seed = int(seed) if seed is not None else derive_council_seed(cleaned_question, norm_switches)
        if run_seed < 0:
            raise CouncilError(f"seed must be >= 0, got {run_seed}")

        rng = random.Random(run_seed)
        trace_digest = hashlib.sha256(f"{config_hash}|{run_seed}".encode("utf-8")).hexdigest()[:12]
        trace_id = f"council-{trace_digest}"

        # Stage 0: Pre-Mortem Shield & context cards
        proposal_blob = " ".join([cleaned_question, *(norm_options), context.strip() if context else ""])
        shield = self._run_shield(
            proposal_blob,
            domain=domain,
            tags=norm_tags,
            ledger_store=ledger_store,
            ledger_entries=ledger_entries,
        )
        detected_patterns = detect_antipatterns(proposal_blob, extra_tags=norm_tags)

        context_cards: list[str] = ["q1"]
        for idx in range(1, len(norm_options) + 1):
            context_cards.append(f"opt-{idx}")
        for warn in shield.warnings[:5]:
            context_cards.append(f"shield-{warn.decision_id}")
        for pat in sorted(detected_patterns)[:5]:
            context_cards.append(f"pattern-{pat}")

        # Seeded blind anonymization map & deterministic tie-break order (F-61)
        shuffled_ids = [p.panelist_id for p in active_panelists]
        rng.shuffle(shuffled_ids)
        blind_map: dict[str, str] = {}
        panelist_to_blind: dict[str, str] = {}
        for idx, pid in enumerate(shuffled_ids):
            label = f"Response {_BLIND_LETTERS[idx]}" if idx < len(_BLIND_LETTERS) else f"Response {idx + 1}"
            blind_map[label] = pid
            panelist_to_blind[pid] = label

        tie_break_order = [p.panelist_id for p in active_panelists]
        rng.shuffle(tie_break_order)
        tie_break_rank_map = {pid: idx + 1 for idx, pid in enumerate(tie_break_order)}

        # Stage 1: Independent panelist responses (Intention first -> Answer)
        panelist_answers: list[PanelistAnswer] = []
        for spec in active_panelists:
            draft = active_backend.generate_panelist(
                spec,
                question=cleaned_question,
                mode=cleaned_mode,
                options=norm_options,
                context=context,
                shield=shield,
                detected_patterns=detected_patterns,
                rng=rng,
                caller=active_caller,
            )
            panelist_answers.append(
                PanelistAnswer(
                    panelist_id=spec.panelist_id,
                    role=spec.role,
                    tier=spec.tier,
                    executed_via=draft.executed_via,
                    blind_label=panelist_to_blind[spec.panelist_id],
                    intention=draft.intention,
                    assumptions=draft.assumptions,
                    answer=draft.answer,
                    risks=draft.risks,
                    guardrails=draft.guardrails,
                    confidence=draft.confidence,
                    tokens=draft.tokens,
                    ms=draft.ms,
                )
            )

        # Build sanitized anonymized submissions ordered by blind label ("Response A", "Response B", ...)
        forbidden_identifiers: list[str] = []
        for spec in active_panelists:
            forbidden_identifiers.extend([spec.panelist_id, spec.role, spec.tier])
        answer_by_id = {ans.panelist_id: ans for ans in panelist_answers}

        blind_submissions: list[BlindSubmission] = []
        for label in sorted(blind_map.keys()):
            ans = answer_by_id[blind_map[label]]
            blind_submissions.append(
                BlindSubmission(
                    blind_label=label,
                    intention=_sanitize_blind_text(ans.intention, forbidden_identifiers),
                    assumptions=[_sanitize_blind_text(a, forbidden_identifiers) for a in ans.assumptions],
                    answer=_sanitize_blind_text(ans.answer, forbidden_identifiers),
                    risks=[_sanitize_blind_text(r, forbidden_identifiers) for r in ans.risks],
                    guardrails=[_sanitize_blind_text(g, forbidden_identifiers) for g in ans.guardrails],
                )
            )

        # Stage 2: Blind peer review (each panelist evaluates ONLY the OTHER blinded submissions)
        peer_reviews: list[PeerReview] = []
        for spec in active_panelists:
            own_label = panelist_to_blind[spec.panelist_id]
            peers_for_reviewer = [sub for sub in blind_submissions if sub.blind_label != own_label]
            draft_rev = active_backend.review_peers(
                spec,
                question=cleaned_question,
                mode=cleaned_mode,
                blind_peers=peers_for_reviewer,
                rng=rng,
                caller=active_caller,
            )
            # Enforce blind invariant: reviewer must never include its own blind label
            if own_label in draft_rev.scores or own_label in draft_rev.blind_ranking:
                raise CouncilError(f"blind peer review violation: {spec.panelist_id} scored its own submission")
            peer_reviews.append(
                PeerReview(
                    reviewer_id=spec.panelist_id,
                    reviewer_tier=spec.tier,
                    executed_via=draft_rev.executed_via,
                    blind_ranking=draft_rev.blind_ranking,
                    scores=draft_rev.scores,
                    critique=draft_rev.critique,
                    dissent_flags=draft_rev.dissent_flags,
                    tokens=draft_rev.tokens,
                    ms=draft_rev.ms,
                )
            )

        # Stage 3: Aggregate blind scores, Borda points, and deterministic seeded tie-breaking
        score_buckets: dict[str, list[float]] = {ans.panelist_id: [] for ans in panelist_answers}
        borda_buckets: dict[str, int] = {ans.panelist_id: 0 for ans in panelist_answers}
        for rev in peer_reviews:
            n_ranked = len(rev.blind_ranking)
            for pos, label in enumerate(rev.blind_ranking):
                pid = blind_map[label]
                borda_buckets[pid] += max(0, n_ranked - 1 - pos)
            for label, sc in rev.scores.items():
                pid = blind_map[label]
                score_buckets[pid].append(float(sc))

        prelim_rows: list[tuple[float, int, int, PanelistAnswer]] = []
        for ans in panelist_answers:
            vals = score_buckets[ans.panelist_id]
            mean_score = round(sum(vals) / len(vals), 4) if vals else 0.0
            borda = borda_buckets[ans.panelist_id]
            tb_rank = tie_break_rank_map[ans.panelist_id]
            prelim_rows.append((mean_score, borda, tb_rank, ans))

        # Sort: highest mean_peer_score -> highest borda_points -> lowest seeded tie_break_rank
        prelim_rows.sort(key=lambda row: (-row[0], -row[1], row[2]))

        ranked_answers: list[RankedAnswer] = []
        for idx, (mean_score, borda, tb_rank, ans) in enumerate(prelim_rows, start=1):
            ranked_answers.append(
                RankedAnswer(
                    rank=idx,
                    panelist_id=ans.panelist_id,
                    role=ans.role,
                    tier=ans.tier,
                    blind_label=ans.blind_label,
                    mean_peer_score=mean_score,
                    borda_points=borda,
                    tie_break_rank=tb_rank,
                    confidence=ans.confidence,
                    answer=ans.answer,
                )
            )

        # Stage 4: Collect dissenting risk callouts (never drowned out by consensus)
        winner_id = ranked_answers[0].panelist_id
        dissenting_risks: list[DissentingRisk] = []
        seen_risks: set[str] = set()

        # Prioritize critic & non-winning panelists' risks first, then peer review dissent flags
        ordered_sources = [a for a in panelist_answers if a.panelist_id == "critic"] + [
            a for a in panelist_answers if a.panelist_id not in ("critic", winner_id)
        ] + [a for a in panelist_answers if a.panelist_id == winner_id]

        for ans in ordered_sources:
            mitigation = ans.guardrails[0] if ans.guardrails else "Install an explicit Week-1 verification gate."
            for risk_text in ans.risks:
                norm_key = risk_text.strip().lower()
                if not norm_key or norm_key in seen_risks:
                    continue
                seen_risks.add(norm_key)
                sev: RiskSeverity = (
                    "high"
                    if (ans.panelist_id == "critic" and (shield.risk_level == "high" or "[" in risk_text))
                    else "medium"
                    if ans.panelist_id == "critic"
                    else "low"
                )
                dissenting_risks.append(
                    DissentingRisk(
                        source_panelist_id=ans.panelist_id,
                        blind_label=ans.blind_label,
                        severity=sev,
                        risk=_truncate(risk_text, 380),
                        mitigation=_truncate(mitigation, 380),
                    )
                )
                if len(dissenting_risks) >= 6:
                    break
            if len(dissenting_risks) >= 6:
                break

        for rev in peer_reviews:
            for flag in rev.dissent_flags:
                norm_key = flag.strip().lower()
                if norm_key and norm_key not in seen_risks and len(dissenting_risks) < 8:
                    seen_risks.add(norm_key)
                    dissenting_risks.append(
                        DissentingRisk(
                            source_panelist_id=rev.reviewer_id,
                            blind_label=panelist_to_blind[rev.reviewer_id],
                            severity="medium",
                            risk=_truncate(flag, 380),
                            mitigation="Address reviewer objection before locking full sprint commitment.",
                        )
                    )

        consensus_score, agreement_level = _compute_consensus(peer_reviews, sorted(blind_map.keys()))

        draft_chair = active_backend.synthesize_chair(
            chair_tier=active_chair_tier,
            question=cleaned_question,
            mode=cleaned_mode,
            ranked_answers=ranked_answers,
            peer_reviews=peer_reviews,
            dissenting_risks=dissenting_risks,
            consensus_score=consensus_score,
            agreement_level=agreement_level,
            shield=shield,
            rng=rng,
            caller=active_caller,
        )

        chairman = ChairmanSynthesis(
            chair_tier=active_chair_tier,
            executed_via=draft_chair.executed_via,
            winner_panelist_id=ranked_answers[0].panelist_id,
            winner_blind_label=ranked_answers[0].blind_label,
            synthesis=draft_chair.synthesis,
            recommended_actions=draft_chair.recommended_actions,
            consensus_score=consensus_score,
            agreement_level=agreement_level,
            dissenting_risks=dissenting_risks,
            confidence=draft_chair.confidence,
            disclaimer=DISCLAIMER_TEXT,
            tokens=draft_chair.tokens,
            ms=draft_chair.ms,
        )

        total_tokens = (
            sum(p.tokens for p in panelist_answers)
            + sum(r.tokens for r in peer_reviews)
            + chairman.tokens
        )
        total_ms = (
            sum(p.ms for p in panelist_answers)
            + sum(r.ms for r in peer_reviews)
            + chairman.ms
        )

        return CouncilRunResult(
            question=cleaned_question,
            mode=cleaned_mode,
            seed=run_seed,
            config_hash=config_hash,
            trace_id=trace_id,
            backend=active_backend.backend_name,
            switches=norm_switches,
            context_cards=context_cards,
            blind_map=blind_map,
            tie_break_order=tie_break_order,
            panelists=panelist_answers,
            peer_reviews=peer_reviews,
            ranked_answers=ranked_answers,
            chairman=chairman,
            premortem_risk_level=shield.risk_level,
            total_tokens=total_tokens,
            total_ms=total_ms,
        )


def run_council(question: str, **kwargs: Any) -> CouncilRunResult:
    """Convenience functional entry point for running deterministic multi-tier Council Mode."""
    return CouncilRunner().run(question, **kwargs)
