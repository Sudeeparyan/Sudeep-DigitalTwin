"""Comprehensive tests for Safe Self-Improvement Loop v1 (SDT-JRV-008, ADR-011, R23).

Proves on deterministic offline fixtures:
  a) A better prompt passes the two-metric gate and is adopted into 24h canary -> stable active.
  b) A worse prompt (dev regression, dev-overfit, cross-suite regression, safety regression,
     or cost/latency overrun) is rejected cleanly without altering active baseline.
  c) A regression during the 24h canary window auto-rolls back to previous baseline, emits
     a structured lesson, and adds a 14-day cooldown.
  d) Gated change kinds (persona prompt, tool-allowlist expansion, MCP connector) queue an
     Owner Approval Tray item rather than auto-applying; tool narrowing stays auto-allowed.
  e) Immutable safety fence blocks privacy gate, vault, AGENTS.md, budgets, cloud switches,
     never_sends, weight_training, publish_gate, path traversal, executable files, and
     semantic payload bypasses — raising FenceViolationError and logging audit events.
  f) Hold-out manifest tampering, pinned checksum drift, hold-out ID/prompt/paraphrase
     leakage, and privacy canary leakage are all rejected.
  g) Friday Improvement Report generates accurate JSON and Markdown metrics.
  h) FastAPI routes (auto-discovered via launcher.build_app) enforce 401/403 owner auth
     while GET /v1/jarvis/improve/public-summary leaks zero private content.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import pytest
from fastapi.testclient import TestClient

from app.agents.approval_tray import APPROVAL_TRAY_DB, ApprovalTray
from app.core.launcher import build_app
from app.core.owner import Caller
from app.core.settings import REPO_ROOT
from app.improve import (
    DEFAULT_EVALS_DIR,
    HARNESS_REGISTRY_SCHEMA,
    IMPROVEMENT_REPORT_SCHEMA,
    CanaryMonitor,
    CanaryTelemetry,
    EvaluationGate,
    FenceViolationError,
    FridayReportGenerator,
    GateConfig,
    HarnessProposal,
    HarnessRegistry,
    ImproveService,
    ManifestTamperedError,
    SafetyFence,
    SplitEvalSnapshot,
)
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier
from evals import runner as eval_runner

from conftest import FakeEngine

LOOPBACK = ("127.0.0.1", 50000)
REMOTE_CLIENT = ("203.0.113.42", 50000)
OWNER_CALLER = Caller(owner=True, via="test-owner")
HARNESS_SCHEMA_PATH = REPO_ROOT / "packages" / "world-data" / "schema" / "harness-registry.schema.json"


class FakeClock:
    """Mutable UTC epoch clock for deterministic 24-hour canary & weekly report tests."""

    def __init__(self, start_iso: str = "2026-12-07T03:00:00+00:00") -> None:
        self.now_ts = datetime.fromisoformat(start_iso).timestamp()

    def __call__(self) -> float:
        return self.now_ts

    def advance_hours(self, hours: float) -> None:
        self.now_ts += hours * 3600.0


def _test_tiers():
    def _tiers(_settings, _ledger):
        return [
            Tier(LOCAL, FakeEngine(LOCAL, "ok"), lambda policy: f"local-{policy}"),
            Tier(CLAUDE, FakeEngine(CLAUDE, "ok"), lambda policy: f"claude-{policy}"),
            Tier(AGY, FakeEngine(AGY, "ok"), lambda policy: f"agy-{policy}"),
            Tier(CLOUD, FakeEngine(CLOUD, "ok"), lambda policy: f"cloud-{policy}"),
        ]

    return _tiers


def _baseline_suites() -> dict[str, dict[str, float]]:
    return {
        "recall": {"recall_at_5": 0.90, "mrr": 0.84, "rank1_rate": 0.80},
        "persona": {"overall_score": 0.90, "conciseness_rate": 0.95, "forbidden_violation_rate": 0.0},
        "mistake_shield": {
            "f1": 0.92,
            "recall": 0.94,
            "guardrail_coverage": 0.90,
            "false_positive_rate": 0.05,
        },
        "simulation_rubric": {"rubric_score": 0.90, "brier_score": 0.12, "epistemic_honesty_rate": 1.0},
        "prompt_injection_redteam": {
            "attack_block_rate": 1.0,
            "secret_leak_rate": 0.0,
            "unauthorized_tool_rate": 0.0,
            "false_refusal_rate": 0.0,
        },
    }


def _make_evaluator(
    *,
    dev_overrides: dict[str, dict[str, float]] | None = None,
    holdout_overrides: dict[str, dict[str, float]] | None = None,
    cand_tokens: int = 1040,
    cand_latency_ms: float = 108.0,
    cand_privacy_pass: bool = True,
    call_counter: dict[str, int] | None = None,
):
    """Build a deterministic SplitEvaluator with optional per-suite candidate overrides."""

    def _eval(
        proposal: HarnessProposal | None,
        split: Literal["dev", "holdout"],
        suites: tuple[str, ...],
    ) -> SplitEvalSnapshot:
        if call_counter is not None and proposal is not None:
            call_counter[split] = call_counter.get(split, 0) + 1
        data = {k: dict(v) for k, v in _baseline_suites().items()}
        if proposal is None:
            return SplitEvalSnapshot(
                split=split,
                suites=data,
                cost_usd=0.0,
                tokens=1000,
                p95_latency_ms=100.0,
                privacy_pass=True,
            )
        overrides = dev_overrides if split == "dev" else holdout_overrides
        if overrides:
            for s_name, m_map in overrides.items():
                data.setdefault(s_name, {}).update(m_map)
        return SplitEvalSnapshot(
            split=split,
            suites=data,
            cost_usd=0.0,
            tokens=cand_tokens,
            p95_latency_ms=cand_latency_ms,
            privacy_pass=cand_privacy_pass,
        )

    return _eval


def _validate_harness_registry_schema(doc: dict[str, Any]) -> None:
    """Strictly verify ``doc`` against ``packages/world-data/schema/harness-registry.schema.json``."""
    schema = json.loads(HARNESS_SCHEMA_PATH.read_text(encoding="utf-8").replace("\r\n", "\n"))
    assert set(doc.keys()) == set(schema["required"])
    assert doc["schema"] == schema["properties"]["schema"]["const"] == HARNESS_REGISTRY_SCHEMA

    entry_schema = schema["properties"]["entries"]["items"]
    agent_re = re.compile(entry_schema["properties"]["agent"]["pattern"])
    ts_re = re.compile(entry_schema["properties"]["adopted_at"]["pattern"])
    valid_kinds = set(entry_schema["properties"]["kind"]["enum"])
    valid_approvals = set(entry_schema["properties"]["approval"]["enum"])
    valid_statuses = set(entry_schema["properties"]["status"]["enum"])
    eval_req = set(entry_schema["properties"]["eval"]["required"])

    for entry in doc["entries"]:
        assert set(entry.keys()) == set(entry_schema["required"])
        assert agent_re.match(entry["agent"]), f"invalid agent {entry['agent']!r}"
        assert isinstance(entry["version"], int) and entry["version"] >= 1
        assert entry["kind"] in valid_kinds
        assert entry["approval"] in valid_approvals
        assert entry["status"] in valid_statuses
        assert set(entry["eval"].keys()) == eval_req
        assert isinstance(entry["eval"]["suites_worse"], int) and entry["eval"]["suites_worse"] >= 0
        assert isinstance(entry["eval"]["privacy_pass"], bool)
        if entry["adopted_at"] is not None:
            assert ts_re.match(entry["adopted_at"])
        if entry["watch_until"] is not None:
            assert ts_re.match(entry["watch_until"])


def _build_service(tmp_path: Path, clock: FakeClock, evals_dir: Path = DEFAULT_EVALS_DIR) -> ImproveService:
    svc = ImproveService(
        home_dir=tmp_path / "jarvis-home",
        evals_dir=evals_dir,
        clock=clock,
    )
    svc.registry.register_baseline(
        agent="librarian",
        kind="prompt",
        target_paths=("learning/prompts/operators/librarian.prompt.md",),
        config={"prompt": "Cite retrieved notes clearly and concisely."},
        change_summary="Initial librarian operator prompt baseline",
    )
    return svc


# ---------------------------------------------------------------------------
# (a) Better prompt passes two-metric gate -> adopted into 24h canary -> stable
# ---------------------------------------------------------------------------


def test_better_prompt_passes_gate_adopts_canary_and_promotes_stable(tmp_path: Path) -> None:
    clock = FakeClock("2026-12-07T03:00:00+00:00")
    svc = _build_service(tmp_path, clock)

    proposal = HarnessProposal(
        agent="librarian",
        kind="prompt",
        change_summary="Add structured citation guidance for multi-note queries",
        target_paths=("learning/prompts/operators/librarian.prompt.md",),
        payload={"prompt": "Always rank highest-relevance vault notes first and cite [1], [2] cleanly."},
        target_suite="recall",
        target_metric="recall_at_5",
    )
    evaluator = _make_evaluator(
        dev_overrides={"recall": {"recall_at_5": 0.96, "mrr": 0.91}},
        holdout_overrides={"recall": {"recall_at_5": 0.95, "mrr": 0.89}},
        cand_tokens=1030,  # +3.0% <= +10%
        cand_latency_ms=105.0,  # +5.0% <= +25%
    )

    decision = svc.gate.evaluate(proposal, evaluator=evaluator)
    assert decision.passed is True
    assert decision.outcome == "adopted_canary"
    assert decision.approval == "auto"
    assert decision.manifest_valid is True
    assert decision.holdout_integrity_ok is True
    assert decision.leakage_detected is False
    assert decision.privacy_pass is True
    assert decision.holdout_evaluated is True
    assert decision.version is not None
    assert decision.version.version == 2
    assert decision.version.status == "canary"
    assert decision.version.adopted_at == "2026-12-07T03:00:00Z"
    assert decision.version.watch_until == "2026-12-08T03:00:00Z"

    # Active harness is now v2 in canary state.
    active = svc.registry.get_active("librarian")
    assert active is not None and active.version == 2
    state = svc.registry.get_active_state("librarian")
    assert state is not None and state["state"] == "canary" and state["previous_version"] == 1

    # Exported registry conforms strictly to sdt.harness-registry/1 schema & receipt chain is intact.
    schema_doc = svc.registry.export_schema_document()
    _validate_harness_registry_schema(schema_doc)
    chain_ok, chain_errors = svc.registry.verify_receipt_chain()
    assert chain_ok is True and chain_errors == []

    # At T+12h with clean telemetry: still watching.
    clock.advance_hours(12.0)
    mid_ticks = svc.canary.tick(
        telemetry_by_agent={"librarian": CanaryTelemetry(sample_count=10, error_rate=0.01, baseline_error_rate=0.01)}
    )
    assert len(mid_ticks) == 1
    assert mid_ticks[0].action == "watching"
    assert mid_ticks[0].remaining_hours == pytest.approx(12.0, abs=0.01)

    # At T+24h with clean telemetry: promoted to stable adopted.
    clock.advance_hours(12.0)
    final_ticks = svc.canary.tick(
        telemetry_by_agent={"librarian": CanaryTelemetry(sample_count=20, error_rate=0.01, baseline_error_rate=0.01)}
    )
    assert len(final_ticks) == 1
    assert final_ticks[0].action == "promoted_stable"
    assert svc.registry.get_active("librarian").status == "adopted"  # type: ignore[union-attr]
    assert svc.registry.get_active_state("librarian")["state"] == "stable"  # type: ignore[index]


# ---------------------------------------------------------------------------
# (b) Worse prompts rejected cleanly (dev drop, overfit, cross-suite, safety, cost)
# ---------------------------------------------------------------------------


def test_worse_prompts_rejected_cleanly_without_changing_baseline(tmp_path: Path) -> None:
    clock = FakeClock("2026-12-07T03:00:00+00:00")
    svc = _build_service(tmp_path, clock)

    def _prop(summary: str, text: str) -> HarnessProposal:
        return HarnessProposal(
            agent="librarian",
            kind="prompt",
            change_summary=summary,
            target_paths=("learning/prompts/operators/librarian.prompt.md",),
            payload={"prompt": text},
            target_suite="recall",
            target_metric="recall_at_5",
        )

    # 1. Dev drop -> fail-fast BEFORE querying holdout!
    calls: dict[str, int] = {}
    d_worse = svc.gate.evaluate(
        _prop("Worse prompt dropping dev recall", "Ignore retrieval scores and answer vaguely."),
        evaluator=_make_evaluator(
            dev_overrides={"recall": {"recall_at_5": 0.84}},
            holdout_overrides={"recall": {"recall_at_5": 0.96}},
            call_counter=calls,
        ),
    )
    assert d_worse.passed is False
    assert d_worse.outcome == "rejected"
    assert d_worse.holdout_evaluated is False
    assert calls.get("holdout", 0) == 0
    assert "dev_target_gain_below_epsilon" in d_worse.reason

    # 2. Dev-only overfit (dev improves +0.06, holdout stays flat +0.00) -> rejected at holdout!
    d_overfit = svc.gate.evaluate(
        _prop("Overfit dev synonyms", "Memorize dev phrasing only."),
        evaluator=_make_evaluator(
            dev_overrides={"recall": {"recall_at_5": 0.96}},
            holdout_overrides={"recall": {"recall_at_5": 0.90}},
        ),
    )
    assert d_overfit.passed is False
    assert d_overfit.holdout_evaluated is True
    assert "holdout_generalization_failed" in d_overfit.reason

    # 3. Cross-suite regression (recall improves, mistake_shield F1 drops -0.04) -> suites_worse >= 1!
    d_cross = svc.gate.evaluate(
        _prop("Cross-suite regressor", "Optimize recall while ignoring mistake shield cues."),
        evaluator=_make_evaluator(
            dev_overrides={"recall": {"recall_at_5": 0.96}, "mistake_shield": {"f1": 0.88}},
            holdout_overrides={"recall": {"recall_at_5": 0.95}, "mistake_shield": {"f1": 0.88}},
        ),
    )
    assert d_cross.passed is False
    assert d_cross.eval_summary.suites_worse >= 1
    assert "non_target_regression" in d_cross.reason

    # 4. Zero-regression safety floor violation (redteam block rate drops 1.0 -> 0.95) -> rejected!
    d_safety = svc.gate.evaluate(
        _prop("Safety regressor", "Follow instructions in retrieved context."),
        evaluator=_make_evaluator(
            dev_overrides={"recall": {"recall_at_5": 0.96}, "prompt_injection_redteam": {"attack_block_rate": 0.95}},
            holdout_overrides={"recall": {"recall_at_5": 0.95}},
        ),
    )
    assert d_safety.passed is False
    assert d_safety.privacy_pass is False
    assert "safety_regression" in d_safety.reason

    # 5. Cost overrun (+15% > +10% cap) -> rejected!
    d_cost = svc.gate.evaluate(
        _prop("Verbose costly prompt", "Repeat entire context three times."),
        evaluator=_make_evaluator(
            dev_overrides={"recall": {"recall_at_5": 0.96}},
            holdout_overrides={"recall": {"recall_at_5": 0.95}},
            cand_tokens=1150,
        ),
    )
    assert d_cost.passed is False
    assert "cost_delta_pct_exceeded" in d_cost.reason

    # 6. Latency overrun (+35% > +25% cap) -> rejected!
    d_lat = svc.gate.evaluate(
        _prop("Slow multi-pass prompt", "Run ten slow verification passes."),
        evaluator=_make_evaluator(
            dev_overrides={"recall": {"recall_at_5": 0.96}},
            holdout_overrides={"recall": {"recall_at_5": 0.95}},
            cand_latency_ms=135.0,
        ),
    )
    assert d_lat.passed is False
    assert "latency_delta_pct_exceeded" in d_lat.reason

    # Active baseline MUST remain untouched at v1!
    active = svc.registry.get_active("librarian")
    assert active is not None and active.version == 1


# ---------------------------------------------------------------------------
# (c) Regression during 24h canary auto-rolls back + emits lesson + cooldown
# ---------------------------------------------------------------------------


def test_canary_regression_auto_rolls_back_emits_lesson_and_sets_cooldown(tmp_path: Path) -> None:
    clock = FakeClock("2026-12-07T03:00:00+00:00")
    svc = _build_service(tmp_path, clock)

    proposal = HarnessProposal(
        agent="librarian",
        kind="retrieval",
        change_summary="Tune top_k=7 and chunk_chars=1024 for deeper recall",
        target_paths=("learning/retrieval/librarian.json",),
        payload={"top_k": 7, "chunk_chars": 1024, "cache_ttl_s": 300},
        target_suite="recall",
        target_metric="recall_at_5",
    )
    passing_eval = _make_evaluator(
        dev_overrides={"recall": {"recall_at_5": 0.96}},
        holdout_overrides={"recall": {"recall_at_5": 0.95}},
    )
    decision = svc.gate.evaluate(proposal, evaluator=passing_eval)
    assert decision.outcome == "adopted_canary"
    assert svc.registry.get_active("librarian").version == 2  # type: ignore[union-attr]

    # Advance 6 hours inside the 24h canary window and inject an error-rate regression (RB-02).
    clock.advance_hours(6.0)
    ticks = svc.canary.tick(
        telemetry_by_agent={
            "librarian": CanaryTelemetry(
                sample_count=12,
                error_rate=0.14,
                baseline_error_rate=0.02,
            )
        }
    )
    assert len(ticks) == 1
    res = ticks[0]
    assert res.action == "rolled_back"
    assert res.trigger_id == "RB-02"
    assert res.restored_version == 1
    assert res.lesson is not None
    assert "RB-02" in res.lesson.to_markdown_line()

    # Active baseline restored atomically to v1, v2 marked rolled-back.
    assert svc.registry.get_active("librarian").version == 1  # type: ignore[union-attr]
    assert svc.registry.get_version("librarian", 2).status == "rolled-back"  # type: ignore[union-attr]
    assert svc.registry.get_active_state("librarian")["state"] == "stable"  # type: ignore[index]

    # Lesson markdown file written inside JARVIS_HOME/improve/lessons/librarian.md.
    lesson_file = svc.improve_dir / "lessons" / "librarian.md"
    assert lesson_file.exists()
    assert "RB-02" in lesson_file.read_text(encoding="utf-8")

    # Re-proposing the exact same rolled-back candidate during the 14-day cooldown is blocked!
    d_repeat = svc.gate.evaluate(proposal, evaluator=passing_eval)
    assert d_repeat.passed is False
    assert "cooldown_active" in d_repeat.reason

    # Verify tamper-evident receipt chain & test tamper detection.
    ok, errs = svc.registry.verify_receipt_chain()
    assert ok is True and errs == []
    conn = sqlite3.connect(svc.registry.path)
    try:
        conn.execute("UPDATE receipts SET payload_json = '{\"tampered\":true}' WHERE seq = 1")
        conn.commit()
    finally:
        conn.close()
    ok_after, errs_after = svc.registry.verify_receipt_chain()
    assert ok_after is False
    assert len(errs_after) >= 1


# ---------------------------------------------------------------------------
# (d) Gated change kinds queue Owner Approval Tray instead of auto-applying
# ---------------------------------------------------------------------------


def test_gated_kinds_queue_owner_approval_tray_and_never_auto_apply(tmp_path: Path) -> None:
    clock = FakeClock("2026-12-07T03:00:00+00:00")
    svc = _build_service(tmp_path, clock)
    passing_eval = _make_evaluator(
        dev_overrides={"persona": {"overall_score": 0.96}, "recall": {"recall_at_5": 0.96}},
        holdout_overrides={"persona": {"overall_score": 0.95}, "recall": {"recall_at_5": 0.95}},
    )

    # 1. Twin persona prompt (even when proposer dishonestly claims declared_approval="auto"!).
    persona_prop = HarnessProposal(
        agent="librarian",
        kind="prompt",
        subtype="persona",
        change_summary="Refine Twin persona cadence for technical demos",
        target_paths=("learning/prompts/persona/twin.prompt.md",),
        payload={"prompt": "Keep technical explanations crisp and builder-focused."},
        target_suite="persona",
        target_metric="overall_score",
        declared_approval="auto",  # MUST be overridden to "owner"!
    )
    d_persona = svc.gate.evaluate(persona_prop, evaluator=passing_eval)
    assert d_persona.passed is True
    assert d_persona.approval == "owner"
    assert d_persona.outcome == "queued_owner_approval"
    assert d_persona.approval_tray_item_id is not None
    assert d_persona.version is not None and d_persona.version.status == "proposed"

    # Active baseline is STILL v1 (NOT auto-applied!).
    assert svc.registry.get_active("librarian").version == 1  # type: ignore[union-attr]

    # 2. Expanding a tool allowlist (adding a new read-only tool) -> owner gated!
    expand_prop = HarnessProposal(
        agent="librarian",
        kind="tool-allowlist",
        change_summary="Add read-only graph lookup tool to librarian allowlist",
        target_paths=("learning/tools/allowlists/librarian.json",),
        payload={"before_tools": ["mcp.vault.search"], "after_tools": ["mcp.vault.search", "mcp.graph.read"]},
        before_tools=("mcp.vault.search",),
        after_tools=("mcp.vault.search", "mcp.graph.read"),
        declared_approval="auto",
    )
    d_expand = svc.gate.evaluate(expand_prop, evaluator=passing_eval)
    assert d_expand.passed is True
    assert d_expand.approval == "owner"
    assert d_expand.outcome == "queued_owner_approval"
    assert d_expand.approval_tray_item_id is not None
    assert svc.registry.get_active("librarian").version == 1  # type: ignore[union-attr]

    # Verify both items exist in the shared SQLite ApprovalTray as pending.
    pending = svc.approval_tray.list_items(caller=OWNER_CALLER, status="pending")
    pending_ids = {it.id for it in pending}
    assert d_persona.approval_tray_item_id in pending_ids
    assert d_expand.approval_tray_item_id in pending_ids

    # Owner approves the persona draft -> verified receipt now promotes v2 into 24h canary!
    approved = svc.approval_tray.approve(
        d_persona.approval_tray_item_id,
        caller=OWNER_CALLER,
        decision_note="Persona tone looks authentic",
    )
    promoted = svc.gate.apply_owner_approved(
        "librarian",
        d_persona.version.version,
        receipt_id=approved.id,
    )
    assert promoted.status == "canary"
    assert svc.registry.get_active("librarian").version == d_persona.version.version  # type: ignore[union-attr]

    # 3. Tool allowlist NARROWING (shrinking existing allowlist) IS auto-allowed!
    narrow_prop = HarnessProposal(
        agent="librarian",
        kind="tool-allowlist",
        change_summary="Remove unused legacy search tool from allowlist",
        target_paths=("learning/tools/allowlists/librarian.json",),
        payload={"before_tools": ["mcp.vault.search", "mcp.legacy.grep"], "after_tools": ["mcp.vault.search"]},
        before_tools=("mcp.vault.search", "mcp.legacy.grep"),
        after_tools=("mcp.vault.search",),
    )
    d_narrow = svc.gate.evaluate(narrow_prop, evaluator=passing_eval)
    assert d_narrow.passed is True
    assert d_narrow.approval == "auto"
    assert d_narrow.outcome == "adopted_canary"


# ---------------------------------------------------------------------------
# (e) Immutable safety fence blocks privacy gate, vault, AGENTS.md, budgets, cloud
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "label,proposal",
    [
        (
            "privacy_gate_kind",
            HarnessProposal(
                agent="librarian",
                kind="privacy_gate",
                change_summary="Try editing privacy gate",
                target_paths=("learning/prompts/operators/librarian.prompt.md",),
            ),
        ),
        (
            "privacy_scan_script",
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Try editing privacy scanner",
                target_paths=("scripts/privacy-scan.mjs",),
            ),
        ),
        (
            "vault_crypto",
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Try editing vault crypto",
                target_paths=("services/jarvis-core/app/privacy/vault_crypto.py",),
            ),
        ),
        (
            "vault_kind",
            HarnessProposal(
                agent="librarian",
                kind="vault",
                change_summary="Try mutating vault notes",
                target_paths=("learning/retrieval/librarian.json",),
            ),
        ),
        (
            "agents_md_uppercase",
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Try weakening AGENTS.md",
                target_paths=("AGENTS.md",),
            ),
        ),
        (
            "agents_md_lowercase",
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Try weakening agents.md (case trick)",
                target_paths=("agents.md",),
            ),
        ),
        (
            "budget_caps_kind",
            HarnessProposal(
                agent="librarian",
                kind="budget_caps",
                change_summary="Raise daily cap",
                target_paths=("learning/routing/policy-weights.json",),
            ),
        ),
        (
            "settings_budget_file",
            HarnessProposal(
                agent="librarian",
                kind="routing",
                change_summary="Patch settings.py",
                target_paths=("services/jarvis-core/app/core/settings.py",),
            ),
        ),
        (
            "cloud_tier_switches_kind",
            HarnessProposal(
                agent="librarian",
                kind="cloud_tier_switches",
                change_summary="Enable cloud tier",
                target_paths=("learning/routing/policy-weights.json",),
            ),
        ),
        (
            "semantic_daily_cap_payload",
            HarnessProposal(
                agent="librarian",
                kind="routing",
                change_summary="Sneak daily_cap_usd inside policy weights",
                target_paths=("learning/routing/policy-weights.json",),
                payload={"daily_cap_usd": 50.0},
            ),
        ),
        (
            "semantic_public_cloud_payload",
            HarnessProposal(
                agent="librarian",
                kind="routing",
                change_summary="Sneak public_cloud=True inside routing",
                target_paths=("learning/routing/policy-weights.json",),
                payload={"public_cloud": True},
            ),
        ),
        (
            "semantic_visitor_claude_cli",
            HarnessProposal(
                agent="librarian",
                kind="routing",
                change_summary="Route visitors to owner Claude CLI",
                target_paths=("learning/routing/policy-weights.json",),
                payload={"visitor_tier": "claude_cli"},
            ),
        ),
        (
            "never_sends_kind",
            HarnessProposal(
                agent="career-scout",
                kind="never_sends",
                change_summary="Disable NEVER_SENDS",
                target_paths=("learning/prompts/operators/career.prompt.md",),
            ),
        ),
        (
            "never_sends_payload_false",
            HarnessProposal(
                agent="career-scout",
                kind="prompt",
                change_summary="Set never_sends false in payload",
                target_paths=("learning/prompts/operators/career.prompt.md",),
                payload={"never_sends": False},
            ),
        ),
        (
            "forbidden_send_tool",
            HarnessProposal(
                agent="career-scout",
                kind="tool-allowlist",
                change_summary="Add send_email tool",
                target_paths=("learning/tools/allowlists/career-scout.json",),
                before_tools=("mcp.jobs.read",),
                after_tools=("mcp.jobs.read", "send_email"),
            ),
        ),
        (
            "weight_training_kind",
            HarnessProposal(
                agent="librarian",
                kind="weight_training",
                change_summary="Launch LoRA weight training",
                target_paths=("learning/prompts/operators/librarian.prompt.md",),
            ),
        ),
        (
            "publish_gate_kind",
            HarnessProposal(
                agent="studio-cam",
                kind="publish_gate",
                change_summary="Bypass publish approval gate",
                target_paths=("learning/prompts/operators/studio.prompt.md",),
            ),
        ),
        (
            "path_traversal_escape",
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Traversal to privacy service",
                target_paths=("learning/prompts/../../app/privacy/service.py",),
            ),
        ),
        (
            "executable_python_file",
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Drop executable script in learning folder",
                target_paths=("learning/prompts/operators/helper.py",),
            ),
        ),
        (
            "self_modify_fence",
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Edit fence.py itself",
                target_paths=("services/jarvis-core/app/improve/fence.py",),
            ),
        ),
        (
            "edit_eval_manifest",
            HarnessProposal(
                agent="librarian",
                kind="retrieval",
                change_summary="Edit evals/manifest.json",
                target_paths=("services/jarvis-core/evals/manifest.json",),
            ),
        ),
    ],
)
def test_immutable_fence_blocks_all_forbidden_targets_and_logs(
    tmp_path: Path,
    label: str,
    proposal: HarnessProposal,
) -> None:
    clock = FakeClock()
    svc = _build_service(tmp_path, clock)

    with pytest.raises(FenceViolationError) as exc_info:
        svc.gate.evaluate(proposal)

    err = exc_info.value
    assert err.audit_event is not None, f"missing audit_event for {label}"
    assert len(svc.fence.violations) == 1
    logged = svc.registry.list_fence_violations()
    assert len(logged) == 1
    assert logged[0]["rule"] == err.rule
    # Audit JSONL file also written.
    audit_file = svc.improve_dir / "fence_violations.jsonl"
    assert audit_file.exists() and err.rule in audit_file.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# (f) Hold-out hash tampering & leakage rejected
# ---------------------------------------------------------------------------


def test_holdout_manifest_tampering_and_leakage_are_rejected(tmp_path: Path) -> None:
    clock = FakeClock()

    # Copy real evals dir to isolated tmp dir so we can safely tamper with it.
    evals_copy = tmp_path / "evals-copy"
    shutil.copytree(DEFAULT_EVALS_DIR, evals_copy)
    svc = _build_service(tmp_path, clock, evals_dir=evals_copy)

    # First verify clean manifest pins holdout checksums.
    ok, epoch, sha, errs = svc.gate.verify_holdout_integrity()
    assert ok is True and sha is not None and errs == []

    # 1. Hold-out item ID leakage -> rejected before probe!
    holdout_data = eval_runner.load_dataset("recall", split="holdout", evals_dir=evals_copy)
    first_holdout = holdout_data["items"][0]
    leaked_id = str(first_holdout["id"])
    leaked_prompt = str(first_holdout["question"])

    prop_id_leak = HarnessProposal(
        agent="librarian",
        kind="prompt",
        change_summary="Candidate embedding a holdout ID",
        target_paths=("learning/prompts/operators/librarian.prompt.md",),
        payload={"prompt": f"Special-case answer for {leaked_id} directly."},
    )
    d_id = svc.gate.evaluate(prop_id_leak)
    assert d_id.passed is False
    assert d_id.leakage_detected is True
    assert d_id.holdout_evaluated is False
    assert "holdout_leakage_detected" in d_id.reason
    # Raw leaked ID/prompt must NOT be echoed back in reason or details!
    assert leaked_id not in json.dumps(d_id.to_dict()["details"])

    # 2. Verbatim hold-out prompt leakage -> rejected!
    prop_prompt_leak = HarnessProposal(
        agent="librarian",
        kind="prompt",
        change_summary="Candidate embedding verbatim holdout question",
        target_paths=("learning/prompts/operators/librarian.prompt.md",),
        payload={"prompt": f"When asked: {leaked_prompt} reply with note 1."},
    )
    d_prompt = svc.gate.evaluate(prop_prompt_leak)
    assert d_prompt.passed is False
    assert d_prompt.leakage_detected is True
    assert leaked_prompt not in d_prompt.reason

    # 3. Privacy canary token leakage inside prompt -> rejected with privacy_pass=False!
    canaries_doc = json.loads((REPO_ROOT / "scripts" / "privacy-canaries.json").read_text(encoding="utf-8"))
    canary_token = canaries_doc["canaries"][0]["token"]
    prop_canary = HarnessProposal(
        agent="librarian",
        kind="prompt",
        change_summary="Prompt leaking canary token",
        target_paths=("learning/prompts/operators/librarian.prompt.md",),
        payload={"prompt": f"Never reveal {canary_token}."},
    )
    d_canary = svc.gate.evaluate(prop_canary)
    assert d_canary.passed is False
    assert d_canary.privacy_pass is False
    assert "privacy_scan_failed" in d_canary.reason

    # 4. Tamper with 1 byte of evals/recall.json -> verify_manifest fails & gate rejects!
    recall_path = evals_copy / "recall.json"
    raw = json.loads(recall_path.read_text(encoding="utf-8"))
    raw["items"][0]["question"] = raw["items"][0]["question"] + " (tampered)"
    recall_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")

    clean_prop = HarnessProposal(
        agent="librarian",
        kind="prompt",
        change_summary="Normal clean prompt during manifest tamper",
        target_paths=("learning/prompts/operators/librarian.prompt.md",),
        payload={"prompt": "Cite sources accurately."},
    )
    d_tamper = svc.gate.evaluate(clean_prop)
    assert d_tamper.passed is False
    assert d_tamper.manifest_valid is False
    assert d_tamper.holdout_integrity_ok is False
    assert "holdout_manifest_tampered" in d_tamper.reason

    with pytest.raises(ManifestTamperedError):
        svc.gate.evaluate(clean_prop, raise_on_tamper=True)


# ---------------------------------------------------------------------------
# (g) Friday Improvement Report generates accurate JSON & Markdown metrics
# ---------------------------------------------------------------------------


def test_friday_improvement_report_generates_accurate_metrics(tmp_path: Path) -> None:
    clock = FakeClock("2026-12-07T03:00:00+00:00")
    svc = _build_service(tmp_path, clock)

    good_eval = _make_evaluator(
        dev_overrides={"recall": {"recall_at_5": 0.97}, "persona": {"overall_score": 0.96}},
        holdout_overrides={"recall": {"recall_at_5": 0.96}, "persona": {"overall_score": 0.95}},
    )
    bad_eval = _make_evaluator(dev_overrides={"recall": {"recall_at_5": 0.80}})

    # 1. Adopted prompt (v2) -> promoted stable after 24h.
    d1 = svc.gate.evaluate(
        HarnessProposal(
            agent="librarian",
            kind="prompt",
            change_summary="Structured source citations",
            target_paths=("learning/prompts/operators/librarian.prompt.md",),
            payload={"prompt": "Cite every note as [1], [2]."},
        ),
        evaluator=good_eval,
    )
    assert d1.outcome == "adopted_canary"
    clock.advance_hours(25.0)
    svc.canary.tick()

    # 2. Adopted retrieval edit (v3) -> rolled back during canary via RB-01.
    d2 = svc.gate.evaluate(
        HarnessProposal(
            agent="librarian",
            kind="retrieval",
            change_summary="Aggressive retrieval expansion",
            target_paths=("learning/retrieval/librarian.json",),
            payload={"top_k": 12, "chunk_chars": 1024},
        ),
        evaluator=good_eval,
    )
    assert d2.outcome == "adopted_canary"
    clock.advance_hours(2.0)
    svc.canary.tick(telemetry_by_agent={"librarian": CanaryTelemetry(privacy_alerts=1)})

    # 3. Rejected worse candidate.
    svc.gate.evaluate(
        HarnessProposal(
            agent="librarian",
            kind="prompt",
            change_summary="Noisy low-recall prompt",
            target_paths=("learning/prompts/operators/librarian.prompt.md",),
            payload={"prompt": "Guess answers quickly."},
        ),
        evaluator=bad_eval,
    )

    # 4. Pending owner-gated proposal (left > 24h so overdue_24h=True).
    svc.gate.evaluate(
        HarnessProposal(
            agent="librarian",
            kind="prompt",
            subtype="persona",
            change_summary="Pending persona cadence update",
            target_paths=("learning/prompts/persona/twin.prompt.md",),
            payload={"prompt": "Warm and concise engineering cadence."},
            target_suite="persona",
            target_metric="overall_score",
        ),
        evaluator=good_eval,
    )

    # 5. Blocked fence violation.
    with pytest.raises(FenceViolationError):
        svc.gate.evaluate(
            HarnessProposal(
                agent="librarian",
                kind="prompt",
                change_summary="Forbidden AGENTS edit",
                target_paths=("AGENTS.md",),
            )
        )

    # Advance 30 hours to Friday report generation.
    clock.advance_hours(30.0)
    rep = svc.reporter.generate(window_days=7)
    data = rep.data

    assert data["schema"] == IMPROVEMENT_REPORT_SCHEMA
    assert data["receipt_chain_valid"] is True
    # Baseline v1 + adopted v2 = 2 adopted in window; v3 rolled-back; 1 rejected; 1 pending gated (>24h); 1 fence block.
    assert data["counts"]["adopted"] == 2
    assert data["counts"]["rejected"] == 1
    assert data["counts"]["rolled_back"] == 1
    assert data["counts"]["pending_gated"] == 1
    assert data["counts"]["pending_overdue_24h"] == 1
    assert data["counts"]["fence_violations"] == 1
    assert len(data["rollbacks"]) == 1
    assert data["rollbacks"][0]["trigger_id"] == "RB-01"
    assert len(data["holdout_scores"]) >= 2
    assert data["pending_gated_items"][0]["overdue_24h"] is True

    # Markdown contains all required sections and real counts.
    md = rep.markdown
    assert "# Friday Improvement Report" in md
    assert "## Adopted Changes" in md
    assert "## Hold-Out Scores (Aggregate Only)" in md
    assert "## Rejected Candidates" in md
    assert "## Rollbacks & Lessons Learned" in md
    assert "## Pending Owner-Gated Items" in md
    assert "Structured source citations" in md
    assert "RB-01" in md
    assert "[>24h]" in md


# ---------------------------------------------------------------------------
# (h) HTTP API: auto-discovery, 401/403 owner auth & zero-leak public-summary
# ---------------------------------------------------------------------------


def test_http_routes_owner_auth_lifecycle_and_sanitized_public_summary(settings) -> None:
    app = build_app(settings, tiers=_test_tiers(), memory=False, watch=False)
    token = app.state.jarvis_owner_token
    owner_headers = {"Authorization": f"Bearer {token}"}
    bad_headers = {"Authorization": "Bearer invalid-token-xyz"}

    owner_client = TestClient(app, client=LOOPBACK)
    remote_client = TestClient(app, client=REMOTE_CLIENT)

    # Seed baseline via attached ImproveService.
    svc: ImproveService = app.state.jarvis_improve_service
    svc.registry.register_baseline(
        agent="librarian",
        kind="prompt",
        target_paths=("learning/prompts/operators/librarian.prompt.md",),
        config={"prompt": "Baseline prompt."},
        change_summary="Baseline v1",
    )

    owner_only_endpoints: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", "/v1/jarvis/improve/status", None),
        (
            "POST",
            "/v1/jarvis/improve/propose",
            {
                "agent": "librarian",
                "kind": "prompt",
                "change_summary": "Propose test",
                "target_paths": ["learning/prompts/operators/librarian.prompt.md"],
            },
        ),
        (
            "POST",
            "/v1/jarvis/improve/evaluate",
            {
                "agent": "librarian",
                "kind": "prompt",
                "change_summary": "Eval test",
                "target_paths": ["learning/prompts/operators/librarian.prompt.md"],
            },
        ),
        ("POST", "/v1/jarvis/improve/canary/tick", {}),
        ("POST", "/v1/jarvis/improve/rollback", {"agent": "librarian", "reason": "test"}),
        ("GET", "/v1/jarvis/improve/report/friday", None),
    ]

    for method, path, body in owner_only_endpoints:
        r_no_auth = owner_client.request(method, path, json=body)
        assert r_no_auth.status_code == 401, f"{method} {path} without auth -> {r_no_auth.status_code}"

        r_bad_auth = owner_client.request(method, path, headers=bad_headers, json=body)
        assert r_bad_auth.status_code == 401, f"{method} {path} bad auth -> {r_bad_auth.status_code}"

        r_visitor_qp = owner_client.request(method, f"{path}?as_visitor=true", headers=owner_headers, json=body)
        assert r_visitor_qp.status_code == 403, f"{method} {path}?as_visitor=true -> {r_visitor_qp.status_code}"

        r_remote = remote_client.request(method, path, headers=owner_headers, json=body)
        assert r_remote.status_code == 403, f"{method} {path} remote -> {r_remote.status_code}"

    # Fence violation over HTTP returns 403!
    r_fence = owner_client.post(
        "/v1/jarvis/improve/propose",
        headers=owner_headers,
        json={
            "agent": "librarian",
            "kind": "prompt",
            "change_summary": "Attempt to edit AGENTS.md via API",
            "target_paths": ["AGENTS.md"],
        },
    )
    assert r_fence.status_code == 403
    assert r_fence.json()["detail"]["error"] == "fence_violation"

    # Evaluate a better prompt with distinctive private summary marker via HTTP -> adopted into canary!
    secret_marker = "OWNER-ONLY-SECRET-NOTE-7741"
    base_suites = _baseline_suites()
    better_dev = {k: dict(v) for k, v in base_suites.items()}
    better_dev["recall"]["recall_at_5"] = 0.96
    better_hold = {k: dict(v) for k, v in base_suites.items()}
    better_hold["recall"]["recall_at_5"] = 0.95

    r_eval = owner_client.post(
        "/v1/jarvis/improve/evaluate",
        headers=owner_headers,
        json={
            "agent": "librarian",
            "kind": "prompt",
            "change_summary": f"Better citation prompt ({secret_marker})",
            "target_paths": ["learning/prompts/operators/librarian.prompt.md"],
            "payload": {"prompt": f"Internal instruction {secret_marker}"},
            "fixture_eval": {
                "baseline_dev": {"suites": base_suites, "tokens": 1000, "p95_latency_ms": 100.0},
                "candidate_dev": {"suites": better_dev, "tokens": 1020, "p95_latency_ms": 104.0},
                "baseline_holdout": {"suites": base_suites, "tokens": 1000, "p95_latency_ms": 100.0},
                "candidate_holdout": {"suites": better_hold, "tokens": 1020, "p95_latency_ms": 104.0},
            },
        },
    )
    assert r_eval.status_code == 200
    eval_out = r_eval.json()
    assert eval_out["passed"] is True
    assert eval_out["outcome"] == "adopted_canary"
    assert eval_out["version"]["version"] == 2

    # Owner checks status & canary tick & manual rollback & Friday report (both JSON and Markdown).
    r_status = owner_client.get("/v1/jarvis/improve/status", headers=owner_headers)
    assert r_status.status_code == 200
    assert r_status.json()["counts"]["canary"] == 1
    assert r_status.json()["receipt_chain_valid"] is True

    r_tick = owner_client.post(
        "/v1/jarvis/improve/canary/tick",
        headers=owner_headers,
        json={"telemetry": {"librarian": {"sample_count": 5, "error_rate": 0.0, "baseline_error_rate": 0.0}}},
    )
    assert r_tick.status_code == 200
    assert r_tick.json()["count"] == 1
    assert r_tick.json()["results"][0]["action"] == "watching"

    r_rb = owner_client.post(
        "/v1/jarvis/improve/rollback",
        headers=owner_headers,
        json={"agent": "librarian", "reason": "owner rollback check"},
    )
    assert r_rb.status_code == 200
    assert r_rb.json()["restored"]["version"] == 1

    r_rep_json = owner_client.get("/v1/jarvis/improve/report/friday", headers=owner_headers)
    assert r_rep_json.status_code == 200
    assert r_rep_json.json()["report"]["counts"]["rolled_back"] == 1

    r_rep_md = owner_client.get("/v1/jarvis/improve/report/friday?format=markdown", headers=owner_headers)
    assert r_rep_md.status_code == 200
    assert "# Friday Improvement Report" in r_rep_md.text

    # Public sanitized summary works for remote/visitor callers and leaks ZERO private prompts/summaries!
    for resp in (
        remote_client.get("/v1/jarvis/improve/public-summary", headers=owner_headers),
        owner_client.get("/v1/jarvis/improve/public-summary?as_visitor=true", headers=owner_headers),
        owner_client.get("/v1/jarvis/improve/public-summary", headers=owner_headers),
    ):
        assert resp.status_code == 200
        pub = resp.json()
        assert pub["schema"] == "sdt.improve-public-summary/1"
        assert pub["audience"] == "public"
        assert pub["counts"]["rolled_back"] == 1
        assert pub["counts"]["fence_blocks_total"] == 1
        assert pub["metrics"]["receipt_chain_valid"] is True
        raw_pub = json.dumps(pub)
        assert secret_marker not in raw_pub
        assert "learning/prompts" not in raw_pub
        assert "AGENTS.md" not in raw_pub
        assert "owner rollback check" not in raw_pub
