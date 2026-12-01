"""Tests for the Self-Simulation Engine, Prediction Receipts & Weekly Brier Calibration (SDT-SIM-002).

Covers:
1. All 5 simulation modes (``decision_tree``, ``career_pivot``, ``project_bet``, ``habit_drift``,
   ``pre_mortem``) with concrete milestones, effort cost, intentions, assumptions, and determinism.
2. Strict 3-branch probability conservation (``optimistic`` + ``realistic`` + ``failure_mode`` == 1.0).
3. Strict ``sdt.prediction-receipt/1`` Pydantic validation and ``<JARVIS_HOME>/simulation.sqlite3``
   persistence + R12a secure purge.
4. Automatic Pre-Mortem Mistake Shield cross-check (``app.ledger.shield``) shifting failure odds
   and propagating historical ``decision_id`` + ``rule_for_next_time`` mitigations.
5. Exact Brier score math (``mean((p - y)^2)``), outcome resolution, weekly ISO-week rollups,
   calibration buckets, ECE, and improving/worsening trend detection.
6. Owner-only HTTP API enforcement (``401`` without valid bearer token, ``403`` for remote callers
   or ``as_visitor=true``, ``200``/``201`` for loopback owner) and zero public-index leakage.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.launcher import build_app
from app.ledger import LEDGER_DB, DecisionLedgerStore
from app.memory.service import PUBLIC_INDEX
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier
from app.simulation import (
    BRANCH_NAMES,
    SCHEMA_ID,
    SIMULATION_DB,
    SIMULATION_MODES,
    CalibrationError,
    ReceiptNotFoundError,
    SelfSimulationEngine,
    SimulationError,
    SimulationStore,
    brier_for_receipt,
    build_calibration_report,
    compute_brier_score,
    receipt_model,
    resolve_receipt,
    validate_receipt,
)

from conftest import FakeEngine

LOOPBACK = ("127.0.0.1", 50000)


SAMPLE_LEDGER_ENTRIES: list[dict] = [
    {
        "decision_id": "D-20260918-01",
        "date": "2026-09-18",
        "domain": "architecture",
        "title": "Friday evening schema deploy skipping regression tests",
        "options_considered": [
            "Wait until Monday morning and run full CI regression suite",
            "Deploy schema migration Friday evening after manual smoke check",
        ],
        "what_i_chose": "Pushed database migration Friday evening and bypassed the CI regression suite.",
        "assumptions_made": [
            "Manual spot checking was enough to skip automated tests",
        ],
        "actual_outcome": "Broken foreign-key constraint caused weekend outages and a 4-hour rollback.",
        "mistake_root_cause": "Rushed Friday deploy combined with skipping automated regression tests.",
        "rule_for_next_time": "No production deploys after Thursday 16:00 and never bypass the CI smoke suite.",
        "tags": ["deployment", "friday-deploy", "testing", "database"],
    },
    {
        "decision_id": "D-20260910-01",
        "date": "2026-09-10",
        "domain": "product",
        "title": "Built three side-project apps simultaneously before shipping MVP",
        "options_considered": [
            "Finish App 1 MVP end-to-end before starting App 2",
            "Run three parallel app builds to hedge bets",
        ],
        "what_i_chose": "Started three parallel apps at the same time while App 1 still lacked onboarding.",
        "assumptions_made": [
            "Context switching between three apps would not hurt momentum",
        ],
        "actual_outcome": "Zero apps shipped after six weeks; all three stalled at 60% completion.",
        "mistake_root_cause": "Over-scoping and parallel work sprawl split focus before a single MVP reached users.",
        "rule_for_next_time": "Lock new apps until the active MVP ships end-to-end with real users.",
        "tags": ["scope-creep", "parallel-work", "mvp", "focus"],
    },
]


@pytest.fixture
def sim_store(tmp_path: Path) -> SimulationStore:
    return SimulationStore(tmp_path / SIMULATION_DB)


@pytest.fixture
def seeded_ledger(tmp_path: Path) -> DecisionLedgerStore:
    store = DecisionLedgerStore(tmp_path / LEDGER_DB)
    for entry in SAMPLE_LEDGER_ENTRIES:
        store.add(entry)
    return store


@pytest.fixture
def fixed_clock():
    return lambda: datetime(2026, 12, 1, 14, 30, 0, tzinfo=timezone.utc)


@pytest.fixture
def world(settings):
    engines = {
        LOCAL: FakeEngine(LOCAL),
        CLAUDE: FakeEngine(CLAUDE),
        AGY: FakeEngine(AGY),
        CLOUD: FakeEngine(CLOUD),
    }
    app = build_app(
        settings,
        tiers=lambda s, ledger: [Tier(n, e, lambda policy, n=n: f"{n}-{policy}") for n, e in engines.items()],
    )
    yield app, {"Authorization": f"Bearer {app.state.jarvis_owner_token}"}
    if app.state.jarvis_memory is not None:
        app.state.jarvis_memory.close()


# ---------------------------------------------------------------------------
# 1. All 5 modes, 3-branch structure, probability conservation, determinism
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mode", "question"),
    [
        ("decision_tree", "Choose between Option A (modular monolith) and Option B (microservices split) for v1."),
        ("career_pivot", "Spend the next 90 days targeting Principal FDE roles vs bootstrapping a solo product."),
        ("project_bet", "Commit 6 weeks to shipping a local-first memory search engine MVP with SQLite FTS5."),
        ("habit_drift", "Maintain 4-hour daily deep-work blocks while protecting 7.5 hours of sleep during exams."),
        ("pre_mortem", "Assume our Q1 architecture rollout failed after 60 days; trace root causes and guardrails."),
    ],
)
def test_all_five_modes_produce_three_branches_and_valid_receipt(
    sim_store: SimulationStore,
    fixed_clock,
    mode: str,
    question: str,
):
    engine = SelfSimulationEngine(store=sim_store, clock=fixed_clock)
    result = engine.simulate(
        question,
        mode=mode,
        horizon_days=45,
        weekly_hours=24.0,
        options=["Option A", "Option B"],
        seed=42,
    )

    assert result.mode == mode
    assert result.seed == 42
    assert len(result.branches) == 3
    assert tuple(b.name for b in result.branches) == BRANCH_NAMES

    # Exact probability conservation (sum == 1.0) and non-degenerate bounds
    probs = [b.probability for b in result.branches]
    assert all(0.05 <= p <= 0.90 for p in probs)
    assert math.isclose(sum(probs), 1.0, abs_tol=1e-12)

    # Concrete milestones, effort costs, intentions, assumptions, epistemic honesty
    for branch in result.branches:
        assert len(branch.milestones) >= 3
        assert branch.effort_cost.total_hours > 0.0
        assert branch.effort_cost.weekly_hours > 0.0
        assert branch.effort_cost.horizon_days == 45
        assert len(branch.guardrails) >= 1
    assert len(result.intentions) >= 3
    assert len(result.assumptions) >= 1
    assert "not an oracle" in result.disclaimer.lower()

    # Receipt validates strictly against generated Pydantic PredictionReceipt model
    ReceiptCls = receipt_model()
    validated = ReceiptCls.model_validate(result.receipt)
    assert validated.schema_ == SCHEMA_ID
    assert validated.receipt_id == result.receipt_id
    assert len(validated.predictions) == 3
    assert validated.outcome.resolved_at is None
    assert validated.outcome.brier is None
    assert validated.outcome.results == []

    # Persisted to SQLite and round-trips cleanly
    loaded = sim_store.get_receipt(result.receipt_id)
    assert loaded is not None
    assert loaded.receipt_id == result.receipt_id
    assert loaded.seed == 42


def test_probability_conservation_under_extreme_inputs_and_seeds(fixed_clock):
    engine = SelfSimulationEngine(store=None, clock=fixed_clock)
    for mode in SIMULATION_MODES:
        for seed in (0, 1, 7, 999, 123456):
            for weekly_hours in (5.0, 25.0, 65.0):
                res = engine.simulate(
                    "Rewrite everything from scratch Friday night without tests while juggling three parallel apps.",
                    mode=mode,
                    horizon_days=180,
                    weekly_hours=weekly_hours,
                    seed=seed,
                    persist=False,
                )
                total = sum(b.probability for b in res.branches)
                assert math.isclose(total, 1.0, abs_tol=1e-12), f"mode={mode} seed={seed} sum={total}"


def test_seeded_replay_is_deterministic_and_invalid_modes_rejected(fixed_clock):
    engine = SelfSimulationEngine(store=None, clock=fixed_clock)
    r1 = engine.simulate("Ship a local-first RAG benchmark.", mode="project_bet", seed=2026, persist=False)
    r2 = engine.simulate("Ship a local-first RAG benchmark.", mode="project_bet", seed=2026, persist=False)
    assert r1.model_dump() == r2.model_dump()

    with pytest.raises(SimulationError):
        engine.simulate("Test invalid mode", mode="crystal_ball", persist=False)
    with pytest.raises(SimulationError):
        engine.simulate("   ", mode="decision_tree", persist=False)


# ---------------------------------------------------------------------------
# 2. Pre-Mortem Mistake Shield integration (app.ledger.shield)
# ---------------------------------------------------------------------------


def test_premortem_shield_integration_surfaces_rules_and_shifts_failure_odds(
    seeded_ledger: DecisionLedgerStore,
    sim_store: SimulationStore,
    fixed_clock,
):
    proposal = "Ship the database schema migration this Friday evening and skip running the CI regression test suite."

    # Baseline with empty ledger vs. seeded owner ledger
    clear_engine = SelfSimulationEngine(store=None, ledger_entries=[], clock=fixed_clock)
    shielded_engine = SelfSimulationEngine(store=sim_store, ledger_store=seeded_ledger, clock=fixed_clock)

    clear_res = clear_engine.simulate(
        proposal,
        mode="pre_mortem",
        domain="architecture",
        tags=["deployment"],
        seed=77,
        persist=False,
    )
    shielded_res = shielded_engine.simulate(
        proposal,
        mode="pre_mortem",
        domain="architecture",
        tags=["deployment"],
        seed=77,
        persist=True,
    )

    assert shielded_res.premortem_shield.checked_entries == 2
    assert shielded_res.premortem_shield.risk_level == "high"
    assert shielded_res.premortem_shield.warnings[0].decision_id == "D-20260918-01"

    # Failure branch probability increases measurably when Shield flags a repeat mistake
    clear_fail = next(b for b in clear_res.branches if b.name == "failure_mode").probability
    shield_fail = next(b for b in shielded_res.branches if b.name == "failure_mode").probability
    assert shield_fail > clear_fail

    # Cited historical decision_id and rule_for_next_time propagate into risks, guardrails, and receipt
    fail_branch = next(b for b in shielded_res.branches if b.name == "failure_mode")
    opt_branch = next(b for b in shielded_res.branches if b.name == "optimistic")
    assert any("D-20260918-01" in risk for risk in fail_branch.risks)
    assert any("D-20260918-01" in g for g in opt_branch.guardrails)
    assert any("Thursday 16:00" in g for g in opt_branch.guardrails)
    assert any("D-20260918-01" in r for r in shielded_res.receipt["predicted_risks"])

    # Receipt still validates strictly against sdt.prediction-receipt/1
    validated = validate_receipt(shielded_res.receipt)
    assert validated.mode == "premortem"


# ---------------------------------------------------------------------------
# 3. PredictionReceipt strict validation & SQLite secure purge (R12a, R20)
# ---------------------------------------------------------------------------


def test_receipt_schema_rejects_malformed_payloads_and_purge_clears_bytes(
    sim_store: SimulationStore,
    fixed_clock,
):
    engine = SelfSimulationEngine(store=sim_store, clock=fixed_clock)
    canary = "qzsimulationpurgecanary42"
    res = engine.simulate(f"Evaluate architecture spike {canary}.", mode="project_bet", seed=11)
    assert res.receipt_id == "R-20261201-01"

    # Second run on same date gets sequential receipt_id
    res2 = engine.simulate("Evaluate second spike.", mode="decision_tree", seed=12)
    assert res2.receipt_id == "R-20261201-02"

    # Strict validation rejects bad schema version, extra fields, and int probabilities (StrictFloat)
    bad_schema = {**res.receipt, "schema": "sdt.prediction-receipt/999"}
    with pytest.raises(ValidationError):
        validate_receipt(bad_schema)

    extra_field = {**res.receipt, "unexpected": "nope"}
    with pytest.raises(ValidationError):
        validate_receipt(extra_field)

    bad_receipt_id = {**res.receipt, "receipt_id": "BAD-ID"}
    with pytest.raises(ValidationError):
        validate_receipt(bad_receipt_id)

    # Canary bytes present before delete, completely absent after purge=True
    assert canary.encode() in sim_store.path.read_bytes()
    assert sim_store.delete_receipt(res.receipt_id, purge=True) is True
    assert sim_store.get_receipt(res.receipt_id) is None
    assert canary.encode() not in sim_store.path.read_bytes()


# ---------------------------------------------------------------------------
# 4. Exact Brier score math & weekly calibration analytics
# ---------------------------------------------------------------------------


def test_compute_brier_score_exact_known_values():
    # Perfect forecast: ((1.0 - 1)^2 + (0.0 - 0)^2) / 2 = 0.0
    assert compute_brier_score([(1.0, True), (0.0, False)]) == pytest.approx(0.0, abs=1e-12)

    # Maximally wrong forecast: ((1.0 - 0)^2 + (0.0 - 1)^2) / 2 = 1.0
    assert compute_brier_score([(1.0, False), (0.0, True)]) == pytest.approx(1.0, abs=1e-12)

    # Coin-flip baseline: ((0.5 - 1)^2 + (0.5 - 0)^2) / 2 = 0.25
    assert compute_brier_score([(0.5, True), (0.5, False)]) == pytest.approx(0.25, abs=1e-12)

    # Known mixed vector:
    # (0.8 - 1)^2 = 0.04, (0.2 - 0)^2 = 0.04, (0.7 - 0)^2 = 0.49, (0.9 - 1)^2 = 0.01
    # Mean = 0.58 / 4 = 0.145 exactly
    mixed = [(0.8, True), (0.2, False), (0.7, False), (0.9, True)]
    assert compute_brier_score(mixed) == pytest.approx(0.145, abs=1e-12)

    with pytest.raises(CalibrationError):
        compute_brier_score([])
    with pytest.raises(CalibrationError):
        compute_brier_score([(1.2, True)])
    with pytest.raises(CalibrationError):
        compute_brier_score([(0.5, 2)])


def test_weekly_brier_calibration_report_and_buckets():
    # Construct two strictly schema-valid receipts resolved across two consecutive ISO weeks.
    # Week 2026-W47 (resolved 2026-11-20): p=0.80 -> False (err=0.64), p=0.30 -> True (err=0.49) -> Brier = 0.565
    # Week 2026-W48 (resolved 2026-11-27): p=0.90 -> True (err=0.01), p=0.10 -> False (err=0.01) -> Brier = 0.010
    # Overall Brier = (0.64 + 0.49 + 0.01 + 0.01) / 4 = 1.15 / 4 = 0.2875
    receipt_w1 = validate_receipt({
        "schema": SCHEMA_ID,
        "receipt_id": "R-20261115-01",
        "created_at": "2026-11-15T10:00:00Z",
        "mode": "fork",
        "seed": 1,
        "question": "Week 1 career fork",
        "decision_id": None,
        "council": [{"agent": "twin", "tier": "local"}],
        "predictions": [
            {"id": "p-high", "statement": "High prob event", "probability": 0.80, "expected_hours": 10.0, "resolves_on": "2026-11-20"},
            {"id": "p-low", "statement": "Low prob event", "probability": 0.30, "expected_hours": 5.0, "resolves_on": "2026-11-20"},
        ],
        "predicted_risks": ["Scope drift"],
        "confidence": 0.70,
        "outcome": {
            "resolved_at": "2026-11-20T18:00:00Z",
            "results": [
                {"prediction_id": "p-high", "happened": False},
                {"prediction_id": "p-low", "happened": True},
            ],
            "brier": 0.565,
        },
    })
    receipt_w2 = validate_receipt({
        "schema": SCHEMA_ID,
        "receipt_id": "R-20261122-01",
        "created_at": "2026-11-22T10:00:00Z",
        "mode": "premortem",
        "seed": 2,
        "question": "Week 2 premortem",
        "decision_id": None,
        "council": [{"agent": "critic", "tier": "local"}],
        "predictions": [
            {"id": "p-hit", "statement": "Guardrail prevents outage", "probability": 0.90, "expected_hours": 8.0, "resolves_on": "2026-11-27"},
            {"id": "p-miss", "statement": "Outage occurs", "probability": 0.10, "expected_hours": 4.0, "resolves_on": "2026-11-27"},
        ],
        "predicted_risks": ["Regression"],
        "confidence": 0.80,
        "outcome": {
            "resolved_at": "2026-11-27T18:00:00Z",
            "results": [
                {"prediction_id": "p-hit", "happened": True},
                {"prediction_id": "p-miss", "happened": False},
            ],
            "brier": 0.01,
        },
    })
    unresolved = validate_receipt({
        "schema": SCHEMA_ID,
        "receipt_id": "R-20261201-01",
        "created_at": "2026-12-01T10:00:00Z",
        "mode": "architecture",
        "seed": 3,
        "question": "Unresolved architecture bet",
        "decision_id": None,
        "council": [{"agent": "strategist", "tier": "local"}],
        "predictions": [
            {"id": "p-open", "statement": "Still open", "probability": 0.60, "expected_hours": 12.0, "resolves_on": "2026-12-20"},
        ],
        "predicted_risks": [],
        "confidence": 0.65,
        "outcome": {"resolved_at": None, "results": [], "brier": None},
    })

    assert brier_for_receipt(receipt_w1) == pytest.approx(0.565, abs=1e-12)
    assert brier_for_receipt(receipt_w2) == pytest.approx(0.01, abs=1e-12)
    assert brier_for_receipt(unresolved) is None

    report = build_calibration_report([receipt_w1, receipt_w2, unresolved], num_buckets=5)
    assert report.total_receipts == 3
    assert report.resolved_receipts == 2
    assert report.unresolved_receipts == 1
    assert report.resolved_predictions == 4
    assert report.overall_brier == pytest.approx(0.2875, abs=1e-6)
    assert report.trend == "improving"

    assert len(report.weekly) == 2
    assert report.weekly[0].iso_week == "2026-W47"
    assert report.weekly[0].brier_score == pytest.approx(0.565, abs=1e-6)
    assert report.weekly[1].iso_week == "2026-W48"
    assert report.weekly[1].brier_score == pytest.approx(0.01, abs=1e-6)

    assert report.by_mode == {"fork": pytest.approx(0.565, abs=1e-6), "premortem": pytest.approx(0.01, abs=1e-6)}

    # Check buckets (5 equal bins: 0.0-0.2, 0.2-0.4, 0.4-0.6, 0.6-0.8, 0.8-1.0)
    # p=0.10 -> bin 0 (0.00-0.20), p=0.30 -> bin 1 (0.20-0.40), p=0.80 & p=0.90 -> bin 4 (0.80-1.00)
    assert len(report.buckets) == 5
    b0, b1, b2, b3, b4 = report.buckets
    assert b0.count == 1 and b0.mean_predicted == pytest.approx(0.10) and b0.observed_rate == pytest.approx(0.0)
    assert b1.count == 1 and b1.mean_predicted == pytest.approx(0.30) and b1.observed_rate == pytest.approx(1.0)
    assert b2.count == 0 and b3.count == 0
    assert b4.count == 2 and b4.mean_predicted == pytest.approx(0.85) and b4.observed_rate == pytest.approx(0.50)
    # ECE = (1/4)*|0.10-0.0| + (1/4)*|0.30-1.0| + (2/4)*|0.85-0.50| = 0.025 + 0.175 + 0.175 = 0.375
    assert report.expected_calibration_error == pytest.approx(0.375, abs=1e-6)


def test_resolve_receipt_persists_exact_brier_and_rejects_bad_ids(
    sim_store: SimulationStore,
    fixed_clock,
):
    engine = SelfSimulationEngine(store=sim_store, clock=fixed_clock)
    res = engine.simulate("Ship weekly cadence reset.", mode="habit_drift", seed=5)
    preds = res.receipt["predictions"]

    outcomes = [
        {"prediction_id": preds[0]["id"], "happened": True},
        {"prediction_id": preds[1]["id"], "happened": False},
        {"prediction_id": preds[2]["id"], "happened": False},
    ]
    expected_brier = compute_brier_score([
        (preds[0]["probability"], True),
        (preds[1]["probability"], False),
        (preds[2]["probability"], False),
    ])

    updated = resolve_receipt(sim_store, res.receipt_id, outcomes, resolved_at="2026-12-15T18:00:00Z")
    assert updated.outcome.resolved_at == "2026-12-15T18:00:00Z"
    assert updated.outcome.brier == pytest.approx(expected_brier, abs=1e-6)

    # Error handling
    with pytest.raises(ReceiptNotFoundError):
        resolve_receipt(sim_store, "R-20990101-99", outcomes)
    with pytest.raises(CalibrationError):
        resolve_receipt(sim_store, res.receipt_id, [{"prediction_id": "non-existent-id", "happened": True}])
    with pytest.raises(CalibrationError):
        resolve_receipt(
            sim_store,
            res.receipt_id,
            [
                {"prediction_id": preds[0]["id"], "happened": True},
                {"prediction_id": preds[0]["id"], "happened": False},
            ],
        )


# ---------------------------------------------------------------------------
# 5. Owner-only HTTP API (401 / 403 / 200 / 201) & zero public leakage
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong-token"}, {"Authorization": "Basic xyz"}])
def test_simulation_routes_require_valid_token_401(world, headers):
    app, _ = world
    client = TestClient(app, client=LOOPBACK)
    assert client.post("/v1/jarvis/simulation/run", json={"question": "test"}, headers=headers).status_code == 401
    assert client.get("/v1/jarvis/simulation/receipts", headers=headers).status_code == 401
    assert client.post(
        "/v1/jarvis/simulation/receipts/R-20261201-01/resolve",
        json={"results": [{"prediction_id": "p", "happened": True}]},
        headers=headers,
    ).status_code == 401
    assert client.get("/v1/jarvis/simulation/calibration", headers=headers).status_code == 401


def test_simulation_routes_forbid_remote_and_visitor_callers_403(world):
    app, owner_headers = world

    # Remote host with owner token -> treated as visitor -> 403
    remote = TestClient(app, client=("100.64.0.7", 50000))
    assert remote.post("/v1/jarvis/simulation/run", json={"question": "test"}, headers=owner_headers).status_code == 403
    assert remote.get("/v1/jarvis/simulation/receipts", headers=owner_headers).status_code == 403
    assert remote.post(
        "/v1/jarvis/simulation/receipts/R-20261201-01/resolve",
        json={"results": [{"prediction_id": "p", "happened": True}]},
        headers=owner_headers,
    ).status_code == 403
    assert remote.get("/v1/jarvis/simulation/calibration", headers=owner_headers).status_code == 403

    # Loopback with owner token + as_visitor=true (query param or JSON body) -> 403
    local = TestClient(app, client=LOOPBACK)
    assert local.post(
        "/v1/jarvis/simulation/run",
        params={"as_visitor": "true"},
        json={"question": "test"},
        headers=owner_headers,
    ).status_code == 403
    assert local.post(
        "/v1/jarvis/simulation/run",
        json={"question": "test", "as_visitor": True},
        headers=owner_headers,
    ).status_code == 403
    assert local.get(
        "/v1/jarvis/simulation/receipts",
        params={"as_visitor": "true"},
        headers=owner_headers,
    ).status_code == 403
    assert local.post(
        "/v1/jarvis/simulation/receipts/R-20261201-01/resolve",
        params={"as_visitor": "true"},
        json={"results": [{"prediction_id": "p", "happened": True}]},
        headers=owner_headers,
    ).status_code == 403
    assert local.get(
        "/v1/jarvis/simulation/calibration",
        params={"as_visitor": "true"},
        headers=owner_headers,
    ).status_code == 403


def test_simulation_http_end_to_end_with_ledger_calibration_and_privacy(world, settings):
    app, owner_headers = world
    client = TestClient(app, client=LOOPBACK)

    # 1. Seed a historical mistake via the ledger API
    r_seed = client.post("/v1/jarvis/ledger/entries", json=SAMPLE_LEDGER_ENTRIES[0], headers=owner_headers)
    assert r_seed.status_code == 201, r_seed.text

    # 2. Run a simulation referencing a repeat mistake + unique privacy canary
    canary = "qzownersimulationcanary88"
    r_sim = client.post(
        "/v1/jarvis/simulation/run",
        json={
            "question": f"Deploy database migration Friday evening skipping CI tests ({canary}).",
            "mode": "pre_mortem",
            "horizon_days": 30,
            "weekly_hours": 22.0,
            "domain": "architecture",
            "tags": ["deployment"],
            "seed": 101,
        },
        headers=owner_headers,
    )
    assert r_sim.status_code == 201, r_sim.text
    sim_body = r_sim.json()
    receipt_id = sim_body["receipt_id"]
    assert len(sim_body["branches"]) == 3
    assert math.isclose(sum(b["probability"] for b in sim_body["branches"]), 1.0, abs_tol=1e-12)
    assert sim_body["premortem_shield"]["warnings"][0]["decision_id"] == "D-20260918-01"

    # Receipt validates directly against generated sdt.prediction-receipt/1 Pydantic model
    validated = validate_receipt(sim_body["receipt"])
    assert validated.receipt_id == receipt_id

    # 3. GET /receipts returns persisted schema-valid receipt
    r_list = client.get("/v1/jarvis/simulation/receipts", headers=owner_headers)
    assert r_list.status_code == 200, r_list.text
    list_body = r_list.json()
    assert list_body["schema"] == SCHEMA_ID
    assert list_body["count"] == 1
    assert list_body["receipts"][0]["receipt_id"] == receipt_id

    # 4. POST /receipts/{receipt_id}/resolve computes exact Brier score
    preds = sim_body["receipt"]["predictions"]
    resolve_payload = {
        "results": [
            {"prediction_id": preds[0]["id"], "happened": True},
            {"prediction_id": preds[1]["id"], "happened": False},
            {"prediction_id": preds[2]["id"], "happened": False},
        ],
        "resolved_at": "2026-12-18T17:00:00Z",
    }
    expected_brier = compute_brier_score([
        (preds[0]["probability"], True),
        (preds[1]["probability"], False),
        (preds[2]["probability"], False),
    ])
    r_res = client.post(
        f"/v1/jarvis/simulation/receipts/{receipt_id}/resolve",
        json=resolve_payload,
        headers=owner_headers,
    )
    assert r_res.status_code == 200, r_res.text
    resolved_receipt = validate_receipt(r_res.json())
    assert resolved_receipt.outcome.brier == pytest.approx(expected_brier, abs=1e-6)

    # Resolving missing receipt -> 404; invalid prediction_id -> 422
    assert client.post(
        "/v1/jarvis/simulation/receipts/R-20990101-99/resolve",
        json=resolve_payload,
        headers=owner_headers,
    ).status_code == 404
    assert client.post(
        f"/v1/jarvis/simulation/receipts/{receipt_id}/resolve",
        json={"results": [{"prediction_id": "invalid-pred", "happened": True}]},
        headers=owner_headers,
    ).status_code == 422

    # 5. GET /calibration reports exact overall + weekly Brier score & buckets
    r_cal = client.get("/v1/jarvis/simulation/calibration", headers=owner_headers)
    assert r_cal.status_code == 200, r_cal.text
    cal_body = r_cal.json()
    assert cal_body["total_receipts"] == 1
    assert cal_body["resolved_receipts"] == 1
    assert cal_body["resolved_predictions"] == 3
    assert cal_body["overall_brier"] == pytest.approx(expected_brier, abs=1e-6)
    assert len(cal_body["weekly"]) == 1
    assert cal_body["weekly"][0]["iso_week"] == "2026-W51"
    assert len(cal_body["buckets"]) == 5

    # 6. SQLite DB lives in JARVIS_HOME and canary NEVER leaks into public memory index
    assert (settings.home / SIMULATION_DB).exists()
    pub_search = client.get(
        "/v1/jarvis/memory/search",
        params={"q": canary, "as_visitor": "true"},
        headers=owner_headers,
    )
    assert pub_search.status_code == 200 and pub_search.json()["hits"] == []
    pub_db = settings.home / PUBLIC_INDEX
    if pub_db.exists():
        assert canary.encode() not in pub_db.read_bytes()
