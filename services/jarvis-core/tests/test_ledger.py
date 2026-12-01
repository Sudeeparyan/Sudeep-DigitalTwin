"""Tests for the Decision & Mistake Ledger service and Pre-Mortem Mistake Shield (SDT-SIM-001).

Covers:
1. Strict ``sdt.decision-ledger/1`` schema validation and SQLite import/export round-trip (R20).
2. Owner-only HTTP auth enforcement (401 without valid token, 403 for remote/visitor callers, 200/201 for owner; R16, R22).
3. Privacy isolation: ledger entries never leak into the public memory index, and crypto-purge clears SQLite pages (R12a, R16).
4. Benchmark of 10 realistic repeat-mistake scenarios verifying >= 9/10 recall with cited ``decision_id`` and
   mandatory ``rule_for_next_time`` mitigations, plus a negative control ensuring unrelated proposals stay clear.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.launcher import build_app
from app.ledger import (
    LEDGER_DB,
    SCHEMA_ID,
    DecisionLedgerStore,
    DuplicateEntryError,
    LedgerError,
    MistakeShield,
    check_premortem,
    entry_to_dict,
    validate_ledger,
)
from app.memory.service import PUBLIC_INDEX
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier

from conftest import FakeEngine

LOOPBACK = ("127.0.0.1", 50000)


# ---------------------------------------------------------------------------
# Realistic historical ledger + 10 repeat-mistake benchmark scenarios
# ---------------------------------------------------------------------------

BENCHMARK_ENTRIES: list[dict] = [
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
            "Shared components would make parallel builds free",
            "Context switching between three apps would not hurt momentum",
        ],
        "actual_outcome": "Zero apps shipped after six weeks; all three stalled at 60% completion.",
        "mistake_root_cause": "Over-scoping and parallel work sprawl split focus before a single MVP reached users.",
        "rule_for_next_time": "Lock new apps until the active MVP ships end-to-end with real users.",
        "tags": ["scope-creep", "parallel-work", "mvp", "focus"],
    },
    {
        "decision_id": "D-20260918-01",
        "date": "2026-09-18",
        "domain": "architecture",
        "title": "Friday evening schema deploy skipping regression tests",
        "options_considered": [
            "Wait until Monday morning and run full CI regression suite",
            "Deploy schema migration Friday evening after manual smoke check",
        ],
        "what_i_chose": "Pushed the database migration on Friday evening and bypassed the slow CI regression suite.",
        "assumptions_made": [
            "The small migration could not break existing queries",
            "Manual spot checking was enough to skip automated tests",
        ],
        "actual_outcome": "Broken foreign-key constraint caused weekend outages and a 4-hour rollback.",
        "mistake_root_cause": "Rushed Friday deploy combined with skipping automated regression tests.",
        "rule_for_next_time": "No production deploys after Thursday 16:00 and never bypass the CI smoke suite.",
        "tags": ["deployment", "friday-deploy", "testing", "database"],
    },
    {
        "decision_id": "D-20260925-01",
        "date": "2026-09-25",
        "domain": "architecture",
        "title": "Big-bang rewrite of ingestion pipeline from scratch",
        "options_considered": [
            "Strangler cutover one parser stage at a time behind feature flags",
            "Full rewrite of the ingestion service from scratch in one sprint",
        ],
        "what_i_chose": "Ripped out the working legacy ingestion service to rewrite everything from scratch.",
        "assumptions_made": [
            "A clean slate rewrite would be faster than incremental refactoring",
            "Legacy edge cases were easy to rediscover",
        ],
        "actual_outcome": "Three weeks lost with missing edge-case parity and frozen product features.",
        "mistake_root_cause": "Big-bang rewrite destroyed working edge-case behavior with no incremental rollback.",
        "rule_for_next_time": "Use incremental strangler cutover behind feature flags; never do a big-bang rewrite.",
        "tags": ["rewrite", "architecture", "migration", "strangler"],
    },
    {
        "decision_id": "D-20261004-01",
        "date": "2026-10-04",
        "domain": "time",
        "title": "Pulled all-nighter polishing demo right before client presentation",
        "options_considered": [
            "Freeze demo at 18:00 and get 8 hours of sleep",
            "Stay up late adding extra visual polish before the presentation",
        ],
        "what_i_chose": "Worked until 03:30 adding live animations on 3 hours of sleep before the client pitch.",
        "assumptions_made": [
            "Extra animations would impress more than sharp Q&A answers",
            "Coffee could compensate for skipping sleep",
        ],
        "actual_outcome": "Fatigue led to sluggish troubleshooting when a minor animation glitched during Q&A.",
        "mistake_root_cause": "Deadline crunch and sleep deprivation degraded live technical judgment.",
        "rule_for_next_time": "Freeze demo code 18 hours before presentation and protect at least 7 hours of sleep.",
        "tags": ["sleep", "burnout", "demo", "crunch"],
    },
    {
        "decision_id": "D-20261012-01",
        "date": "2026-10-12",
        "domain": "architecture",
        "title": "Underestimated OAuth and reverse-proxy integration glue",
        "options_considered": [
            "Budget 3 days and spike OAuth + reverse-proxy auth first",
            "Treat OAuth login and proxy wiring as a half-day quick wrapper",
        ],
        "what_i_chose": "Budgeted 4 hours at the end of the sprint to wire OAuth login, webhooks, and proxy headers.",
        "assumptions_made": [
            "Auth wiring and deployment glue would only take half a day",
            "Cookie and CORS settings would match local dev automatically",
        ],
        "actual_outcome": "Token refresh, webhook signatures, and reverse-proxy headers took 4 full days to stabilize.",
        "mistake_root_cause": "Chronically underestimated integration, auth, and deployment glue complexity.",
        "rule_for_next_time": "Multiply initial integration, auth, and deployment glue estimates by 3x and spike auth first.",
        "tags": ["estimation", "oauth", "integration", "deployment-glue"],
    },
    {
        "decision_id": "D-20261019-01",
        "date": "2026-10-19",
        "domain": "study",
        "title": "Started LoRA fine-tuning before building an eval baseline",
        "options_considered": [
            "Create a 50-case golden eval set and test prompt + RAG baseline first",
            "Jump directly into LoRA fine-tuning a 7B model",
        ],
        "what_i_chose": "Launched GPU fine-tuning runs immediately without a benchmark harness or prompt baseline.",
        "assumptions_made": [
            "Fine-tuning would obviously outperform retrieval prompting",
            "We could inspect a few sample outputs instead of a scored eval set",
        ],
        "actual_outcome": "Spent 12 hours tuning weights that scored worse than a 20-minute prompt + RAG baseline.",
        "mistake_root_cause": "Premature optimization via fine-tuning without an objective evaluation baseline.",
        "rule_for_next_time": "Ship a reproducible golden eval set and prompt/RAG baseline before touching fine-tuning.",
        "tags": ["fine-tuning", "evals", "baseline", "premature-optimization"],
    },
    {
        "decision_id": "D-20261027-01",
        "date": "2026-10-27",
        "domain": "architecture",
        "title": "Connected batch job to uncapped paid API with no fallback",
        "options_considered": [
            "Route through budgeted tier with daily USD cap and local fallback",
            "Call single paid cloud LLM endpoint directly from batch worker",
        ],
        "what_i_chose": "Wired the background worker directly to one paid cloud API with no spend cap or fallback.",
        "assumptions_made": [
            "Retry loops would terminate quickly on transient errors",
            "API spend would stay tiny during testing",
        ],
        "actual_outcome": "A malformed payload triggered exponential retries and burned unexpected API quota overnight.",
        "mistake_root_cause": "No hard daily spend cap, rate-limit guard, or local fallback tier on a paid external API.",
        "rule_for_next_time": "Enforce a hard daily spend cap and local fallback tier before enabling any paid API.",
        "tags": ["budget", "rate-limit", "fallback", "vendor-risk"],
    },
    {
        "decision_id": "D-20261103-01",
        "date": "2026-11-03",
        "domain": "people",
        "title": "Built stakeholder dashboard from verbal call without written spec",
        "options_considered": [
            "Send a 1-page written scope and KPI checklist for sign-off first",
            "Start coding immediately based on notes from the verbal call",
        ],
        "what_i_chose": "Started building the partner analytics dashboard after a 20-minute verbal call without confirming KPIs in writing.",
        "assumptions_made": [
            "We shared the exact same definition of weekly active retention",
            "Sending a written spec would feel overly formal",
        ],
        "actual_outcome": "Delivered a polished dashboard tracking the wrong metric; required a full rework week.",
        "mistake_root_cause": "Communication drift from unconfirmed verbal assumptions and missing written acceptance criteria.",
        "rule_for_next_time": "Send a 1-page written scope and acceptance checklist to stakeholders before writing code.",
        "tags": ["stakeholders", "alignment", "spec", "communication"],
    },
    {
        "decision_id": "D-20261111-01",
        "date": "2026-11-11",
        "domain": "architecture",
        "title": "Hardcoded staging bearer token into public frontend bundle",
        "options_considered": [
            "Load token from loopback env / server proxy and run privacy scan",
            "Temporarily hardcode staging token into client config for a fast demo",
        ],
        "what_i_chose": "Put a staging API bearer token into a public web config JSON to unblock a quick UI demo.",
        "assumptions_made": [
            "I would remember to remove the hardcoded token before pushing",
            "Staging credentials were low risk inside a client bundle",
        ],
        "actual_outcome": "Pre-push scanner caught the leaked credential in the bundle; forced immediate token rotation.",
        "mistake_root_cause": "Privacy and security shortcut placing credentials inside a public frontend artifact.",
        "rule_for_next_time": "Never hardcode credentials or local paths; run the privacy scan gate before every build.",
        "tags": ["security", "privacy", "secrets", "public-build"],
    },
    {
        "decision_id": "D-20261119-01",
        "date": "2026-11-19",
        "domain": "career",
        "title": "Unbounded rabbit hole on shiny framework during interview prep",
        "options_considered": [
            "4-hour timebox with explicit kill criteria tied to interview prep",
            "Open-ended exploration of a trending agent framework all week",
        ],
        "what_i_chose": "Spent ten days tweaking a shiny new agent framework with no timebox or deliverable metric.",
        "assumptions_made": [
            "Learning the trending tool would naturally turn into a portfolio artifact",
            "No timebox was needed because progress felt productive",
        ],
        "actual_outcome": "Zero portfolio demo shipped and fell a full week behind system-design interview prep.",
        "mistake_root_cause": "Unmeasured sunk-cost rabbit hole with no timebox, kill criteria, or goal alignment.",
        "rule_for_next_time": "Set a strict 4-hour timebox and explicit kill criteria tied to north-star goals for any new tool spike.",
        "tags": ["timebox", "kill-criteria", "career", "drift"],
    },
    # Distractor entries (successful / unrelated decisions to verify precision)
    {
        "decision_id": "D-20261121-01",
        "date": "2026-11-21",
        "domain": "study",
        "title": "Adopted spaced repetition flashcards for distributed systems concepts",
        "options_considered": ["Passive rereading", "Daily 15-minute Anki deck"],
        "what_i_chose": "Daily 15-minute spaced repetition cards on Raft, WAL, and consensus.",
        "assumptions_made": ["Short daily reviews beat weekend cramming"],
        "actual_outcome": "Retained consensus failure modes effortlessly during mock interviews.",
        "mistake_root_cause": None,
        "rule_for_next_time": None,
        "tags": ["distributed-systems", "anki"],
    },
    {
        "decision_id": "D-20261122-01",
        "date": "2026-11-22",
        "domain": "career",
        "title": "Standardized portfolio case studies on problem-architecture-metrics format",
        "options_considered": ["Long narrative blog posts", "Concise 3-part architecture cards"],
        "what_i_chose": "Concise 3-part cards showing bottleneck, architecture diagram, and measured latency.",
        "assumptions_made": ["Recruiters scan technical portfolios in under 90 seconds"],
        "actual_outcome": "Higher recruiter callback rate and sharper technical screening conversations.",
        "mistake_root_cause": None,
        "rule_for_next_time": None,
        "tags": ["portfolio", "writing"],
    },
]

REPEAT_MISTAKE_SCENARIOS: list[dict] = [
    {
        "id": "S01-parallel-apps",
        "expected_decision_id": "D-20260910-01",
        "domain": "product",
        "tags": ["mvp"],
        "proposal": "Kick off two new side-project apps in parallel this month before finishing the current product MVP.",
    },
    {
        "id": "S02-friday-deploy",
        "expected_decision_id": "D-20260918-01",
        "domain": "architecture",
        "tags": ["release"],
        "proposal": "Ship the database update this Friday evening and skip running the full regression test suite to save time.",
    },
    {
        "id": "S03-big-bang-rewrite",
        "expected_decision_id": "D-20260925-01",
        "domain": "architecture",
        "tags": ["refactor"],
        "proposal": "Rip out the legacy ingestion service and rewrite everything from scratch in a single sprint.",
    },
    {
        "id": "S04-all-nighter-demo",
        "expected_decision_id": "D-20261004-01",
        "domain": "time",
        "tags": ["presentation"],
        "proposal": "Stay up past midnight coding extra animations on 3 hours of sleep right before tomorrow's live client demo.",
    },
    {
        "id": "S05-auth-glue-estimate",
        "expected_decision_id": "D-20261012-01",
        "domain": "architecture",
        "tags": ["auth"],
        "proposal": "Budget just half a day to wire OAuth login, webhook auth, and reverse-proxy deployment glue.",
    },
    {
        "id": "S06-premature-finetune",
        "expected_decision_id": "D-20261019-01",
        "domain": "study",
        "tags": ["llm"],
        "proposal": "Jump straight into fine-tuning a custom LoRA checkpoint without building a baseline eval benchmark first.",
    },
    {
        "id": "S07-uncapped-paid-api",
        "expected_decision_id": "D-20261027-01",
        "domain": "architecture",
        "tags": ["cloud"],
        "proposal": "Connect the batch worker directly to a single paid cloud API with no spend cap or local fallback.",
    },
    {
        "id": "S08-verbal-stakeholder-spec",
        "expected_decision_id": "D-20261103-01",
        "domain": "people",
        "tags": ["client"],
        "proposal": "Start building the partner dashboard immediately based on our verbal call without sending a written spec to confirm expectations.",
    },
    {
        "id": "S09-hardcoded-public-token",
        "expected_decision_id": "D-20261111-01",
        "domain": "architecture",
        "tags": ["frontend"],
        "proposal": "Temporarily hardcode the staging API token into the public frontend bundle to speed up demo testing.",
    },
    {
        "id": "S10-untimeboxed-rabbit-hole",
        "expected_decision_id": "D-20261119-01",
        "domain": "career",
        "tags": ["focus"],
        "proposal": "Spend the week exploring a shiny experimental framework with no timebox or kill criteria instead of interview prep.",
    },
]


@pytest.fixture
def ledger_store(tmp_path: Path) -> DecisionLedgerStore:
    return DecisionLedgerStore(tmp_path / LEDGER_DB)


@pytest.fixture
def seeded_store(ledger_store: DecisionLedgerStore) -> DecisionLedgerStore:
    ledger_store.import_ledger({"schema": SCHEMA_ID, "entries": BENCHMARK_ENTRIES})
    return ledger_store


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
# 1. Schema validation & SQLite round-trip
# ---------------------------------------------------------------------------

def test_schema_validation_and_export_import_roundtrip(tmp_path: Path):
    store_a = DecisionLedgerStore(tmp_path / "a.sqlite3")
    for raw in BENCHMARK_ENTRIES[:4]:
        saved = store_a.add(raw)
        assert saved.decision_id == raw["decision_id"]

    exported = store_a.export_ledger()
    assert exported.schema_ == SCHEMA_ID
    assert len(exported.entries) == 4

    export_file = tmp_path / "ledger-export.json"
    raw_json = store_a.export_json(export_file)
    parsed = json.loads(raw_json)
    assert parsed["schema"] == SCHEMA_ID
    # Validates cleanly against generated sdt.decision-ledger/1 Pydantic contract
    validated = validate_ledger(parsed)
    assert len(validated.entries) == 4

    store_b = DecisionLedgerStore(tmp_path / "b.sqlite3")
    summary = store_b.import_ledger(export_file)
    assert summary == {"imported": 4, "total": 4}
    assert [entry_to_dict(e) for e in store_b.list_entries()] == [entry_to_dict(e) for e in store_a.list_entries()]


def test_schema_rejects_invalid_entries(ledger_store: DecisionLedgerStore):
    base = dict(BENCHMARK_ENTRIES[0])

    # Invalid decision_id format
    bad_id = {**base, "decision_id": "DEC-2026-1"}
    with pytest.raises(ValidationError):
        ledger_store.add(bad_id)

    # Invalid domain enum
    bad_domain = {**base, "domain": "crypto"}
    with pytest.raises(ValidationError):
        ledger_store.add(bad_domain)

    # Extra unknown field forbidden (extra="forbid")
    extra_field = {**base, "unexpected": True}
    with pytest.raises(ValidationError):
        ledger_store.add(extra_field)

    # Empty options_considered forbidden (minItems=1)
    no_options = {**base, "options_considered": []}
    with pytest.raises(ValidationError):
        ledger_store.add(no_options)

    # Impossible calendar date rejected
    bad_date = {**base, "date": "2026-02-31"}
    with pytest.raises(LedgerError):
        ledger_store.add(bad_date)

    # Wrong schema identifier rejected on import
    with pytest.raises(ValidationError):
        ledger_store.import_ledger({"schema": "sdt.decision-ledger/999", "entries": [base]})


def test_store_duplicate_upsert_next_id_and_crypto_purge(ledger_store: DecisionLedgerStore):
    e1 = dict(BENCHMARK_ENTRIES[0], decision_id="D-20261201-01", date="2026-12-01")
    ledger_store.add(e1)
    with pytest.raises(DuplicateEntryError):
        ledger_store.add(e1)

    assert ledger_store.next_decision_id("2026-12-01") == "D-20261201-02"

    canary_word = "qzledgerpurgecanary99"
    updated = {**e1, "actual_outcome": f"Canary outcome {canary_word}"}
    ledger_store.add(updated, upsert=True)
    assert canary_word in (ledger_store.get("D-20261201-01").actual_outcome or "")
    assert canary_word.encode() in ledger_store.path.read_bytes()

    assert ledger_store.delete("D-20261201-01", purge=True) is True
    assert ledger_store.get("D-20261201-01") is None
    assert canary_word.encode() not in ledger_store.path.read_bytes()


def test_store_filtering_by_domain_tag_and_has_mistake(seeded_store: DecisionLedgerStore):
    arch = seeded_store.list_entries(domain="architecture")
    assert len(arch) == 5 and all(e.domain == "architecture" for e in arch)

    tagged = seeded_store.list_entries(tag="friday-deploy")
    assert [e.decision_id for e in tagged] == ["D-20260918-01"]

    mistakes_only = seeded_store.list_entries(has_mistake=True)
    assert len(mistakes_only) == 10

    no_mistakes = seeded_store.list_entries(has_mistake=False)
    assert len(no_mistakes) == 2


# ---------------------------------------------------------------------------
# 2. Owner-only HTTP auth (401 / 403 / 200 / 201) & zero public leak
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong-token"}, {"Authorization": "Basic xyz"}])
def test_ledger_routes_require_valid_token_401(world, headers):
    app, _ = world
    client = TestClient(app, client=LOOPBACK)
    assert client.get("/v1/jarvis/ledger/entries", headers=headers).status_code == 401
    assert client.post("/v1/jarvis/ledger/entries", json=BENCHMARK_ENTRIES[0], headers=headers).status_code == 401
    assert client.post("/v1/jarvis/ledger/premortem", json={"proposal": "ship friday"}, headers=headers).status_code == 401
    assert client.post("/v1/jarvis/ledger/import", json={"schema": SCHEMA_ID, "entries": []}, headers=headers).status_code == 401


def test_ledger_routes_forbid_remote_and_visitor_callers_403(world):
    app, owner_headers = world
    # Remote host with owner token -> treated as visitor -> 403
    remote = TestClient(app, client=("100.64.0.7", 50000))
    assert remote.get("/v1/jarvis/ledger/entries", headers=owner_headers).status_code == 403
    assert remote.post("/v1/jarvis/ledger/entries", json=BENCHMARK_ENTRIES[0], headers=owner_headers).status_code == 403
    assert remote.post("/v1/jarvis/ledger/premortem", json={"proposal": "ship friday"}, headers=owner_headers).status_code == 403
    assert remote.post("/v1/jarvis/ledger/import", json={"schema": SCHEMA_ID, "entries": []}, headers=owner_headers).status_code == 403

    # Loopback with owner token + as_visitor=true -> 403
    local = TestClient(app, client=LOOPBACK)
    assert local.get("/v1/jarvis/ledger/entries", params={"as_visitor": "true"}, headers=owner_headers).status_code == 403
    assert local.post("/v1/jarvis/ledger/entries", params={"as_visitor": "true"}, json=BENCHMARK_ENTRIES[0], headers=owner_headers).status_code == 403
    assert local.post("/v1/jarvis/ledger/premortem", params={"as_visitor": "true"}, json={"proposal": "ship friday"}, headers=owner_headers).status_code == 403


def test_ledger_http_crud_premortem_and_public_isolation(world, settings):
    app, owner_headers = world
    client = TestClient(app, client=LOOPBACK)

    # Seed entry with a unique canary word to verify zero leakage to public memory
    canary = "qzownerledgercanary77"
    entry_payload = {
        **BENCHMARK_ENTRIES[1],
        "actual_outcome": f"Outage tracked as {canary}.",
    }
    r_post = client.post("/v1/jarvis/ledger/entries", json=entry_payload, headers=owner_headers)
    assert r_post.status_code == 201, r_post.text
    assert r_post.json()["decision_id"] == "D-20260918-01"

    # Duplicate without upsert -> 409
    assert client.post("/v1/jarvis/ledger/entries", json=entry_payload, headers=owner_headers).status_code == 409

    # Auto-allocated decision_id when omitted
    auto_payload = {k: v for k, v in BENCHMARK_ENTRIES[0].items() if k != "decision_id"}
    r_auto = client.post("/v1/jarvis/ledger/entries", json=auto_payload, headers=owner_headers)
    assert r_auto.status_code == 201, r_auto.text
    assert r_auto.json()["decision_id"] == "D-20260910-01"

    # GET /entries validates directly against sdt.decision-ledger/1 contract
    r_list = client.get("/v1/jarvis/ledger/entries", headers=owner_headers)
    assert r_list.status_code == 200, r_list.text
    doc = validate_ledger(r_list.json())
    assert len(doc.entries) == 2

    # GET /entries/{decision_id}
    assert client.get("/v1/jarvis/ledger/entries/D-20260918-01", headers=owner_headers).status_code == 200
    assert client.get("/v1/jarvis/ledger/entries/D-20990101-99", headers=owner_headers).status_code == 404

    # POST /premortem flags the Friday deploy mistake with rule_for_next_time
    r_pm = client.post(
        "/v1/jarvis/ledger/premortem",
        json={
            "proposal": "Deploy the migration Friday night and skip CI tests.",
            "domain": "architecture",
            "tags": ["deployment"],
            "k": 5,
        },
        headers=owner_headers,
    )
    assert r_pm.status_code == 200, r_pm.text
    report = r_pm.json()
    assert report["warnings"][0]["decision_id"] == "D-20260918-01"
    assert report["warnings"][0]["rule_for_next_time"] == BENCHMARK_ENTRIES[1]["rule_for_next_time"]
    assert any(m["decision_id"] == "D-20260918-01" for m in report["mandatory_mitigations"])

    # Verify ledger DB lives in JARVIS_HOME and NEVER leaks canary into public memory index
    assert (settings.home / LEDGER_DB).exists()
    pub_search = client.get(
        "/v1/jarvis/memory/search",
        params={"q": canary, "as_visitor": "true"},
        headers=owner_headers,
    )
    assert pub_search.status_code == 200 and pub_search.json()["hits"] == []
    pub_db = settings.home / PUBLIC_INDEX
    if pub_db.exists():
        assert canary.encode() not in pub_db.read_bytes()


# ---------------------------------------------------------------------------
# 3. Pre-Mortem Mistake Shield: 10 repeat-mistake benchmark (>= 9/10)
# ---------------------------------------------------------------------------

def test_premortem_benchmark_ten_repeat_mistake_scenarios(seeded_store: DecisionLedgerStore):
    shield = MistakeShield(seeded_store)
    by_id = {e["decision_id"]: e for e in BENCHMARK_ENTRIES}

    hits_top3 = 0
    hits_rank1 = 0
    details: list[str] = []

    for scenario in REPEAT_MISTAKE_SCENARIOS:
        report = shield.check_premortem(
            scenario["proposal"],
            domain=scenario["domain"],
            tags=scenario["tags"],
            k=5,
        )
        expected_id = scenario["expected_decision_id"]
        expected_rule = by_id[expected_id]["rule_for_next_time"]
        warning_ids = [w.decision_id for w in report.warnings]

        matched_warning = next((w for w in report.warnings[:3] if w.decision_id == expected_id), None)
        mitigation_ok = any(
            m.decision_id == expected_id and m.rule_for_next_time == expected_rule
            for m in report.mandatory_mitigations
        )
        if matched_warning is not None and matched_warning.rule_for_next_time == expected_rule and mitigation_ok:
            hits_top3 += 1
        if warning_ids and warning_ids[0] == expected_id:
            hits_rank1 += 1
        rank = (warning_ids.index(expected_id) + 1) if expected_id in warning_ids else None
        top_score = report.warnings[0].score if report.warnings else 0.0
        details.append(f"{scenario['id']}: expected={expected_id} rank={rank} top={warning_ids[:2]} score={top_score}")

    assert hits_top3 >= 9, f"Expected >= 9/10 repeat-mistake hits, got {hits_top3}/10:\n" + "\n".join(details)
    assert hits_rank1 >= 9, f"Expected >= 9/10 rank-1 precision, got {hits_rank1}/10:\n" + "\n".join(details)


def test_premortem_hard_paraphrases_without_domain_or_tags(seeded_store: DecisionLedgerStore):
    """Paraphrased repeat-mistake proposals with no domain or tag hints still flag >= 9/10 planted entries."""
    entries = seeded_store.list_entries()
    by_id = {e.decision_id: e for e in entries}
    paraphrases = [
        ("D-20260910-01", "Launch two extra web tools at the same time while the first product still has no users."),
        ("D-20260918-01", "Release the schema update late Friday afternoon without running the automated CI checks."),
        ("D-20260925-01", "Throw away the existing pipeline and do a complete rewrite from scratch all at once."),
        ("D-20261004-01", "Pull an all-nighter before tomorrow's executive presentation instead of getting sleep."),
        ("D-20261012-01", "Treat login tokens and proxy deployment wiring as a simple integration that will only take an hour."),
        ("D-20261019-01", "Train custom model weights before measuring a baseline or building an evaluation harness."),
        ("D-20261027-01", "Call the third-party paid API directly with no daily cap and no backup local provider."),
        ("D-20261103-01", "Code the client KPI report right after our phone chat without confirming requirements in writing."),
        ("D-20261111-01", "Drop the staging API key directly into the client bundle for a quick demo."),
        ("D-20261119-01", "Dive down a rabbit hole testing a shiny new library with no timebox and no clear metrics."),
    ]
    hits = 0
    for expected_id, proposal in paraphrases:
        report = check_premortem(proposal, domain=None, tags=[], k=5, entries=entries)
        expected_rule = by_id[expected_id].rule_for_next_time
        if report.warnings and report.warnings[0].decision_id == expected_id:
            assert report.warnings[0].rule_for_next_time == expected_rule
            assert any(m.decision_id == expected_id for m in report.mandatory_mitigations)
            hits += 1
    assert hits >= 9, f"Expected >= 9/10 paraphrase hits without domain/tags, got {hits}/10"


def test_premortem_cross_domain_and_negative_control(seeded_store: DecisionLedgerStore):
    entries = seeded_store.list_entries()

    # Cross-domain (domain=None, tags=[]): still catches the Friday deploy trap purely from text/patterns
    cross = check_premortem(
        "Push the schema migration late Friday evening and bypass the regression test suite.",
        domain=None,
        tags=[],
        k=5,
        entries=entries,
    )
    assert cross.warnings and cross.warnings[0].decision_id == "D-20260918-01"
    assert cross.warnings[0].rule_for_next_time == BENCHMARK_ENTRIES[1]["rule_for_next_time"]
    assert "D-20260918-01" in cross.warnings[0].mandatory_check

    # Negative control: unrelated mundane plan produces zero warnings even when domain is supplied
    clean = check_premortem(
        "Buy fresh basil, pine nuts, and olive oil at the Sunday farmers market for pesto.",
        domain="time",
        tags=["errands"],
        k=5,
        entries=entries,
    )
    assert clean.risk_level == "clear"
    assert clean.warnings == []
    assert clean.mandatory_mitigations == []
