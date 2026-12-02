"""Tests for Multi-Tier Council Mode (F-60), Seeded Runs (F-61) & `sdt.machine-events/1` Export (F-62, ADR-012).

Covers:
1. Multi-tier Council execution on fixtures returning ranked answers, blind peer rankings,
   intention-first framing, consensus score, dissenting risk callouts, and Chairman Synthesis.
2. Blind peer review invariants (anonymized labels only, zero self-scoring, zero tier/role leak).
3. Seeded determinism: identical `(prompt, seed, switches)` produces byte-identical
   `machine.events.json`; different seeds deterministically change tie-break order and trace spans.
4. Strict `sdt.machine-events/1` Pydantic validation (`MachineEvents` from
   `packages/world-data/generated/py/machine_events.py`) across Council, Self-Simulation, and RAG exports.
5. `RouterCouncilBackend` dispatching each panelist to its assigned `HybridRouterEngine` tier
   while enforcing AGENTS.md R22 (owner-only CLI tiers).
6. Owner-only HTTP API enforcement (`401` without valid bearer token, `403` for remote callers
   or `as_visitor=true`, `200` for loopback owner) on `POST /v1/jarvis/simulation/council` and
   `POST /v1/jarvis/simulation/council/export-events`.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.launcher import build_app
from app.core.owner import Caller
from app.ledger import LEDGER_DB, DecisionLedgerStore
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, HybridRouterEngine, Tier
from app.simulation.council import (
    COUNCIL_TIERS,
    MACHINE_EVENTS_SCHEMA_ID,
    ChairmanSynthesis,
    CouncilError,
    CouncilRunner,
    CouncilRunResult,
    DraftAnswer,
    DraftChair,
    DraftReview,
    FixtureCouncilBackend,
    RouterCouncilBackend,
    export_council_events,
    export_machine_events,
    export_machine_events_json,
    export_rag_events,
    export_simulation_events,
    machine_events_model,
    machine_events_to_dict,
    normalize_tier,
    register,
    run_council,
    serialize_machine_events,
    validate_machine_events,
    write_machine_events,
)
from app.simulation.engine import SelfSimulationEngine

from conftest import FakeEngine

LOOPBACK = ("127.0.0.1", 50000)

SAMPLE_LEDGER_ENTRY: dict = {
    "decision_id": "D-20260918-01",
    "date": "2026-09-18",
    "domain": "architecture",
    "title": "Friday evening schema deploy skipping regression tests",
    "options_considered": [
        "Wait until Monday morning and run full CI regression suite",
        "Deploy schema migration Friday evening after manual smoke check",
    ],
    "what_i_chose": "Pushed database migration Friday evening and bypassed the CI regression suite.",
    "assumptions_made": ["Manual spot checking was enough to skip automated tests"],
    "actual_outcome": "Broken foreign-key constraint caused weekend outages and a 4-hour rollback.",
    "mistake_root_cause": "Rushed Friday deploy combined with skipping automated regression tests.",
    "rule_for_next_time": "No production deploys after Thursday 16:00 and never bypass the CI smoke suite.",
    "tags": ["deployment", "friday-deploy", "testing", "database"],
}


def _norm_lf(text: str) -> str:
    return text.replace("\r\n", "\n")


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
    register(app)
    # Verify register(app) is safely idempotent
    register(app)
    yield app, {"Authorization": f"Bearer {app.state.jarvis_owner_token}"}, engines
    if app.state.jarvis_memory is not None:
        app.state.jarvis_memory.close()


# ---------------------------------------------------------------------------
# 1. Fixture Council Run: multi-tier, blind peer rankings, Chairman Synthesis
# ---------------------------------------------------------------------------


def test_council_fixture_run_returns_ranked_answers_blind_reviews_and_chairman_synthesis():
    result = run_council(
        "Should we ship the local-first SQLite FTS5 vertical slice before adding graph visualization?",
        mode="project_bet",
        options=["Ship FTS5 thin slice first", "Build full graph UI in parallel"],
        domain="architecture",
        tags=["mvp", "search"],
        seed=42,
    )

    assert isinstance(result, CouncilRunResult)
    assert result.seed == 42
    assert result.backend == "fixture"
    assert len(result.panelists) == 3

    # Distinct default multi-tier seats
    assert [p.panelist_id for p in result.panelists] == ["twin", "critic", "strategist"]
    assert [p.tier for p in result.panelists] == ["local-openjarvis", "claude-cli", "antigravity-cli"]

    # Intention-first (F-61): every panelist announces intention & assumptions before answer
    for p in result.panelists:
        assert len(p.intention) > 10
        assert len(p.assumptions) >= 1
        assert len(p.answer) > 20
        assert p.blind_label.startswith("Response ")

    # Blind peer rankings (F-60): every panelist ranks ONLY the other anonymized submissions
    assert len(result.peer_reviews) == 3
    all_blind_labels = set(result.blind_map.keys())
    assert len(all_blind_labels) == 3
    panelist_to_blind = {pid: lbl for lbl, pid in result.blind_map.items()}

    for rev in result.peer_reviews:
        own_label = panelist_to_blind[rev.reviewer_id]
        expected_peers = all_blind_labels - {own_label}
        assert set(rev.blind_ranking) == expected_peers
        assert set(rev.scores.keys()) == expected_peers
        assert own_label not in rev.scores
        assert own_label not in rev.blind_ranking
        # Blind review critique references blind labels, never model/tier names
        lower_crit = rev.critique.lower()
        for tier_token in ("local-openjarvis", "claude-cli", "antigravity-cli"):
            assert tier_token not in lower_crit

    # Ranked answers ordered 1..3
    assert [r.rank for r in result.ranked_answers] == [1, 2, 3]
    for prev, curr in zip(result.ranked_answers, result.ranked_answers[1:]):
        assert (prev.mean_peer_score, prev.borda_points, -prev.tie_break_rank) >= (
            curr.mean_peer_score,
            curr.borda_points,
            -curr.tie_break_rank,
        )

    # Chairman Synthesis with consensus score, dissenting risk callouts, honest disclaimer
    chair = result.chairman
    assert isinstance(chair, ChairmanSynthesis)
    assert chair.winner_panelist_id == result.ranked_answers[0].panelist_id
    assert chair.winner_blind_label == result.ranked_answers[0].blind_label
    assert 0.0 <= chair.consensus_score <= 1.0
    assert chair.agreement_level in ("strong", "moderate", "split")
    assert len(chair.dissenting_risks) >= 1
    assert len(chair.recommended_actions) >= 2
    assert "not an oracle" in chair.disclaimer.lower()


def test_council_surfaces_premortem_shield_risks_in_dissenting_callouts(tmp_path: Path):
    ledger = DecisionLedgerStore(tmp_path / LEDGER_DB)
    ledger.add(SAMPLE_LEDGER_ENTRY)

    runner = CouncilRunner(ledger_store=ledger)
    result = runner.run(
        "Deploy the database schema migration this Friday evening and skip CI regression tests.",
        mode="pre_mortem",
        domain="architecture",
        tags=["deployment"],
        seed=77,
    )

    assert result.premortem_risk_level == "high"
    assert "shield-D-20260918-01" in result.context_cards
    assert any("D-20260918-01" in d.risk for d in result.chairman.dissenting_risks)


# ---------------------------------------------------------------------------
# 2. Seeded Determinism (F-61) & Byte-Identical machine.events.json (F-62)
# ---------------------------------------------------------------------------


def test_same_seed_yields_byte_identical_machine_events_and_different_seed_changes_trace_and_tiebreak(tmp_path: Path):
    prompt = "Should we adopt a modular monolith or split services for v1?"
    switches = {"depth": "standard", "strict_gates": True}

    run_a1 = run_council(prompt, mode="decision_tree", options=["Monolith", "Microservices"], seed=101, switches=switches)
    run_a2 = run_council(prompt, mode="decision_tree", options=["Monolith", "Microservices"], seed=101, switches=switches)

    json_a1 = export_machine_events_json(run_a1)
    json_a2 = export_machine_events_json(run_a2)

    # Byte-identical JSON for identical (prompt, seed, switches)
    assert json_a1.encode("utf-8") == json_a2.encode("utf-8")
    assert "\r\n" not in json_a1

    # Disk write also byte-identical with LF normalization
    f1 = write_machine_events(export_council_events(run_a1), tmp_path / "run1.machine.events.json")
    f2 = write_machine_events(export_council_events(run_a2), tmp_path / "run2.machine.events.json")
    assert f1.read_bytes() == f2.read_bytes()
    assert _norm_lf(f1.read_text(encoding="utf-8")) == _norm_lf(json_a1)

    # Different seed deterministically changes seed, trace spans, and tie-break/blind ordering
    # Search a small range of seeds so we assert an actual tie_break_order or blind_map delta too
    run_b1 = None
    for candidate_seed in (202, 303, 404, 505, 606):
        cand = run_council(
            prompt,
            mode="decision_tree",
            options=["Monolith", "Microservices"],
            seed=candidate_seed,
            switches=switches,
        )
        if cand.tie_break_order != run_a1.tie_break_order or cand.blind_map != run_a1.blind_map:
            run_b1 = cand
            break
    assert run_b1 is not None

    run_b2 = run_council(
        prompt,
        mode="decision_tree",
        options=["Monolith", "Microservices"],
        seed=run_b1.seed,
        switches=switches,
    )
    json_b1 = export_machine_events_json(run_b1)
    json_b2 = export_machine_events_json(run_b2)
    assert json_b1.encode("utf-8") == json_b2.encode("utf-8")
    assert json_b1 != json_a1

    doc_a = json.loads(json_a1)
    doc_b = json.loads(json_b1)
    # Same (prompt, switches) -> same config_hash; different seed -> different seed + trace spans
    assert doc_a["config_hash"] == doc_b["config_hash"]
    assert doc_a["seed"] != doc_b["seed"]
    traces_a = [e["trace"] for e in doc_a["events"]]
    traces_b = [e["trace"] for e in doc_b["events"]]
    assert traces_a != traces_b
    assert all(t is not None for t in traces_a)

    # Changing switches changes config_hash deterministically
    run_sw = run_council(
        prompt,
        mode="decision_tree",
        options=["Monolith", "Microservices"],
        seed=101,
        switches={"depth": "deep", "strict_gates": True},
    )
    assert run_sw.config_hash != run_a1.config_hash


def test_seeded_tie_breaker_resolves_exact_score_ties_deterministically():
    class TiedBackend(FixtureCouncilBackend):
        """Returns identical scores for every blind peer so ranking depends strictly on seeded tie-break."""

        backend_name = "fixture"

        def review_peers(self, reviewer, *, question, mode, blind_peers, rng, caller):
            del reviewer, question, mode, rng, caller
            labels = [p.blind_label for p in blind_peers]
            return DraftReview(
                blind_ranking=labels,
                scores={lbl: 8.0 for lbl in labels},
                critique="Exact tie across anonymized peers.",
                dissent_flags=[],
                executed_via="fixture",
                tokens=50,
                ms=10,
            )

    runner = CouncilRunner(backend=TiedBackend())
    # Find two seeds with different tie_break_order on exact ties
    r1 = runner.run("Compare two equally strong proposals.", seed=1)
    r1_repeat = runner.run("Compare two equally strong proposals.", seed=1)
    assert [a.panelist_id for a in r1.ranked_answers] == [a.panelist_id for a in r1_repeat.ranked_answers]

    different_winner_found = False
    for alt_seed in range(2, 30):
        r_alt = runner.run("Compare two equally strong proposals.", seed=alt_seed)
        if r_alt.tie_break_order != r1.tie_break_order and [a.panelist_id for a in r_alt.ranked_answers] != [
            a.panelist_id for a in r1.ranked_answers
        ]:
            different_winner_found = True
            break
    assert different_winner_found


# ---------------------------------------------------------------------------
# 3. Strict sdt.machine-events/1 Pydantic Validation (Council, Sim, RAG)
# ---------------------------------------------------------------------------


def test_exported_machine_events_validate_strictly_against_pydantic_contract():
    MachineEvents = machine_events_model()

    # 3a. Council export
    council_res = run_council("Evaluate Q2 roadmap priorities.", mode="career_pivot", seed=7)
    council_doc = export_council_events(council_res)
    validated_council = MachineEvents.model_validate(machine_events_to_dict(council_doc))
    assert validated_council.schema_ == MACHINE_EVENTS_SCHEMA_ID
    assert validated_council.machine == "council-chamber"
    assert validated_council.seed == 7
    assert validated_council.config_hash == council_res.config_hash
    assert len(validated_council.events) >= 9  # intake + 3*(intent+answer) + anonymizer + 3*peer + chairman
    assert [e.step for e in validated_council.events] == list(range(len(validated_council.events)))

    # 3b. Self-Simulation (SDT-SIM-002) export
    sim_engine = SelfSimulationEngine(
        store=None,
        clock=lambda: datetime(2026, 12, 1, 14, 30, 0, tzinfo=timezone.utc),
    )
    sim_res = sim_engine.simulate("Ship a local-first RAG benchmark.", mode="project_bet", seed=19, persist=False)
    sim_doc_1 = export_simulation_events(sim_res)
    sim_doc_2 = export_machine_events(sim_res)
    assert serialize_machine_events(sim_doc_1) == serialize_machine_events(sim_doc_2)
    validated_sim = MachineEvents.model_validate(machine_events_to_dict(sim_doc_1))
    assert validated_sim.machine == "chrono-mirror"
    assert validated_sim.seed == 19
    assert len(validated_sim.events) == 5  # shield + 3 branches + chair receipt

    # 3c. RAG export
    rag_doc = export_rag_events(
        prompt="What is our draw-call budget?",
        hits=[
            {"path": "docs/plans/02-3D-ENGINE.md", "score": 0.94},
            {"path": "AGENTS.md", "score": 0.88},
        ],
        answer="Every 3D zone must render under 100 draw calls on Standard and Mobile tiers.",
        seed=5,
        tokens=180,
        ms=42,
    )
    validated_rag = MachineEvents.model_validate(machine_events_to_dict(rag_doc))
    assert validated_rag.machine == "rag-lab"
    assert validated_rag.seed == 5
    assert [e.part for e in validated_rag.events] == ["retriever", "generator", "critic"]

    # 3d. Strict rejection of invalid schemas / extra fields / empty events
    raw = machine_events_to_dict(council_doc)
    with pytest.raises(ValidationError):
        validate_machine_events({**raw, "schema": "sdt.machine-events/999"})
    with pytest.raises(ValidationError):
        validate_machine_events({**raw, "events": []})
    with pytest.raises(ValidationError):
        validate_machine_events({**raw, "extra_field": "disallowed"})
    with pytest.raises(ValidationError):
        validate_machine_events({**raw, "machine": "INVALID_UPPER"})


# ---------------------------------------------------------------------------
# 4. RouterCouncilBackend Tier Dispatch & Owner-Only R22 Enforcement
# ---------------------------------------------------------------------------


def test_router_backend_dispatches_distinct_tiers_and_enforces_owner_only_r22():
    local_eng = FakeEngine(
        LOCAL,
        json.dumps({
            "intention": "Check weekly hour limits before committing.",
            "assumptions": ["20 hrs/week sustainable capacity"],
            "answer": "Scope to a single vertical slice with a 20% buffer.",
            "risks": ["Glue work overflow"],
            "guardrails": ["Automated tests before merge"],
            "confidence": 0.76,
        }),
    )
    claude_eng = FakeEngine(
        CLAUDE,
        json.dumps({
            "intention": "Run a pre-mortem assuming failure at day 60.",
            "assumptions": ["Historical blind spots repeat under crunch"],
            "answer": "Block release on explicit kill criteria and rollback checks.",
            "risks": ["Skipped regression suite"],
            "guardrails": ["Enforce CI smoke gate"],
            "confidence": 0.82,
        }),
    )
    agy_eng = FakeEngine(
        AGY,
        json.dumps({
            "intention": "Optimize risk-adjusted expected value with reversible Week-1 spike.",
            "assumptions": ["4-hour spike tests key uncertainty"],
            "answer": "Run a 4-hour reversible Week-1 spike with binary go/no-go metrics.",
            "risks": ["Scope sprawl after spike"],
            "guardrails": ["Freeze MVP scope after Week-1 check"],
            "confidence": 0.80,
        }),
    )

    hybrid = HybridRouterEngine(
        [
            Tier(LOCAL, local_eng, lambda policy: f"local-{policy}"),
            Tier(CLAUDE, claude_eng, lambda policy: f"claude-{policy}"),
            Tier(AGY, agy_eng, lambda policy: f"agy-{policy}"),
        ]
    )

    runner = CouncilRunner(router=hybrid)
    res = runner.run(
        "Plan the next 30-day sprint architecture.",
        seed=15,
        backend="router",
        caller=Caller(owner=True, via="test-owner"),
        allow_fixture_fallback=False,
    )

    assert len(local_eng.calls) >= 2  # Stage 1 answer + Stage 2 peer review
    assert len(claude_eng.calls) >= 3  # Stage 1 answer + Stage 2 peer review + Stage 3 chair
    assert len(agy_eng.calls) >= 2  # Stage 1 answer + Stage 2 peer review
    assert {p.executed_via for p in res.panelists} == {"local-openjarvis", "claude-cli", "antigravity-cli"}
    assert res.chairman.executed_via == "claude-cli"

    # AGENTS.md R22: visitor caller cannot access owner-only CLI tiers
    with pytest.raises(CouncilError, match="owner-only"):
        runner.run(
            "Visitor attempting owner-only CLI council tiers.",
            seed=15,
            backend="router",
            caller=Caller(owner=False, via="test-visitor"),
            allow_fixture_fallback=False,
        )


def test_tier_normalization_and_validation_errors():
    assert normalize_tier("local") == "local-openjarvis"
    assert normalize_tier("claude_cli") == "claude-cli"
    assert normalize_tier("agy") == "antigravity-cli"
    assert normalize_tier("deterministic") == "fixture"
    assert set(COUNCIL_TIERS) == {"local-openjarvis", "claude-cli", "antigravity-cli", "fixture"}

    with pytest.raises(CouncilError):
        normalize_tier("unknown-tier")
    with pytest.raises(CouncilError):
        run_council("   ")
    with pytest.raises(CouncilError):
        run_council("Valid question", tiers=["local-openjarvis"])


# ---------------------------------------------------------------------------
# 5. Owner-Only HTTP Routes (401 / 403 / 200) & End-to-End Export
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong-token"}, {"Authorization": "Basic xyz"}])
def test_council_routes_require_valid_token_401(world, headers):
    app, _, _ = world
    client = TestClient(app, client=LOOPBACK)
    assert client.post("/v1/jarvis/simulation/council", json={"question": "test"}, headers=headers).status_code == 401
    assert (
        client.post(
            "/v1/jarvis/simulation/council/export-events",
            json={"question": "test"},
            headers=headers,
        ).status_code
        == 401
    )


def test_council_routes_forbid_remote_and_visitor_callers_403(world):
    app, owner_headers, _ = world

    # Remote caller with valid owner token -> 403
    remote = TestClient(app, client=("100.64.0.7", 50000))
    assert remote.post("/v1/jarvis/simulation/council", json={"question": "test"}, headers=owner_headers).status_code == 403
    assert (
        remote.post(
            "/v1/jarvis/simulation/council/export-events",
            json={"question": "test"},
            headers=owner_headers,
        ).status_code
        == 403
    )

    # Loopback with owner token + as_visitor=true (query param or JSON body) -> 403
    local = TestClient(app, client=LOOPBACK)
    assert (
        local.post(
            "/v1/jarvis/simulation/council",
            params={"as_visitor": "true"},
            json={"question": "test"},
            headers=owner_headers,
        ).status_code
        == 403
    )
    assert (
        local.post(
            "/v1/jarvis/simulation/council",
            json={"question": "test", "as_visitor": True},
            headers=owner_headers,
        ).status_code
        == 403
    )
    assert (
        local.post(
            "/v1/jarvis/simulation/council/export-events",
            params={"as_visitor": "true"},
            json={"question": "test"},
            headers=owner_headers,
        ).status_code
        == 403
    )
    assert (
        local.post(
            "/v1/jarvis/simulation/council/export-events",
            json={"question": "test", "as_visitor": True},
            headers=owner_headers,
        ).status_code
        == 403
    )


def test_council_routes_standalone_fastapi_enforces_401_and_403():
    standalone = FastAPI()
    standalone.state.jarvis_owner_token = "standalone-secret-token"
    register(standalone)

    local = TestClient(standalone, client=LOOPBACK)
    assert local.post("/v1/jarvis/simulation/council", json={"question": "test"}).status_code == 401
    assert (
        local.post(
            "/v1/jarvis/simulation/council",
            json={"question": "test", "as_visitor": True},
            headers={"Authorization": "Bearer standalone-secret-token"},
        ).status_code
        == 403
    )
    ok = local.post(
        "/v1/jarvis/simulation/council",
        json={"question": "Validate standalone owner call.", "seed": 9},
        headers={"Authorization": "Bearer standalone-secret-token"},
    )
    assert ok.status_code == 200


def test_council_http_end_to_end_and_byte_identical_events_export(world):
    app, owner_headers, _ = world
    client = TestClient(app, client=LOOPBACK)

    payload = {
        "question": "Choose between local Ollama-only indexing vs hybrid CLI-assisted synthesis.",
        "mode": "decision_tree",
        "options": ["Local Ollama-only", "Hybrid CLI-assisted"],
        "seed": 2026,
        "switches": {"profile": "ci-fixture"},
    }

    r_council = client.post("/v1/jarvis/simulation/council", json=payload, headers=owner_headers)
    assert r_council.status_code == 200, r_council.text
    body = r_council.json()
    assert body["seed"] == 2026
    assert len(body["ranked_answers"]) == 3
    assert len(body["peer_reviews"]) == 3
    assert "synthesis" in body["chairman"]
    assert 0.0 <= body["chairman"]["consensus_score"] <= 1.0

    # Export events directly from prompt/seed/switches twice -> byte-identical HTTP response
    r_exp1 = client.post("/v1/jarvis/simulation/council/export-events", json=payload, headers=owner_headers)
    r_exp2 = client.post("/v1/jarvis/simulation/council/export-events", json=payload, headers=owner_headers)
    assert r_exp1.status_code == 200, r_exp1.text
    assert r_exp2.status_code == 200, r_exp2.text
    assert r_exp1.content == r_exp2.content

    # Also export from pre-computed council_result -> identical bytes!
    r_exp3 = client.post(
        "/v1/jarvis/simulation/council/export-events",
        json={"council_result": body, "machine": "council-chamber"},
        headers=owner_headers,
    )
    assert r_exp3.status_code == 200, r_exp3.text
    assert r_exp3.content == r_exp1.content

    # Validate returned JSON strictly against generated MachineEvents model
    MachineEvents = machine_events_model()
    validated = MachineEvents.model_validate(r_exp1.json())
    assert validated.schema_ == MACHINE_EVENTS_SCHEMA_ID
    assert validated.seed == 2026
    assert validated.machine == "council-chamber"

    # Missing both council_result and question -> 422
    r_bad = client.post("/v1/jarvis/simulation/council/export-events", json={}, headers=owner_headers)
    assert r_bad.status_code == 422
