"""Deterministic `sdt.machine-events/1` (`machine.events.json`) Exporter (SDT-SIM-003, F-62, ADR-012).

Exports Council Mode runs, 3-branch Self-Simulation runs, and RAG retrieval/answer runs into
strictly schema-valid `sdt.machine-events/1` documents validated against the generated Pydantic
contract at `packages/world-data/generated/py/machine_events.py` (AGENTS.md R20).

Determinism guarantee (F-61, F-62, ADR-012):
- Same `(prompt, seed, switches)` produces byte-identical UTF-8 LF JSON (`machine.events.json`).
- Different `seed` deterministically updates `seed`, blind/tie-break traces, and span IDs while
  keeping `config_hash` pinned to `(prompt, switches)` when config is unchanged.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any, Mapping, Sequence

from ...core.settings import REPO_ROOT
from ..engine import SimulationResult
from .council import CouncilRunResult, compute_council_config_hash

MACHINE_EVENTS_CONTRACT_PY = (
    REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "machine_events.py"
)
MACHINE_EVENTS_SCHEMA_ID = "sdt.machine-events/1"
_MACHINE_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class MachineEventsExportError(ValueError):
    """Raised when an export target or `sdt.machine-events/1` payload is invalid."""


# ---------------------------------------------------------------------------
# Generated sdt.machine-events/1 contract loader & strict validators (R20)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def machine_events_contract() -> ModuleType:
    """Dynamically load the generated `sdt.machine-events/1` Pydantic v2 contract module."""
    mod_name = "sdt_world_data_machine_events"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, MACHINE_EVENTS_CONTRACT_PY)
    if spec is None or spec.loader is None:
        raise ImportError(f"machine_events contract not found at {MACHINE_EVENTS_CONTRACT_PY}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def machine_events_model():
    """Return the generated `MachineEvents` Pydantic model class."""
    return machine_events_contract().MachineEvents


def validate_machine_events(data: Any):
    """Strictly validate a dict or `MachineEvents` instance against `sdt.machine-events/1`."""
    ModelCls = machine_events_model()
    if isinstance(data, ModelCls):
        return data
    return ModelCls.model_validate(data)


def machine_events_to_dict(doc: Any) -> dict[str, Any]:
    """Serialize a validated `MachineEvents` document to a plain JSON dict with `schema` alias."""
    return validate_machine_events(doc).model_dump(mode="json", by_alias=True)


def serialize_machine_events(doc: Any) -> str:
    """Serialize a validated `MachineEvents` document to canonical byte-deterministic UTF-8 LF JSON."""
    payload = machine_events_to_dict(doc)
    text = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False)
    return text.replace("\r\n", "\n") + "\n"


def write_machine_events(doc: Any, path: Path) -> Path:
    """Write a validated `MachineEvents` document to disk with canonical UTF-8 LF bytes."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    content = serialize_machine_events(doc)
    with target.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    return target


# ---------------------------------------------------------------------------
# Pure deterministic helpers (R13)
# ---------------------------------------------------------------------------


def _fit_str(value: str, limit: int) -> str:
    compact = re.sub(r"\s+", " ", (value or "").strip())
    if len(compact) <= limit:
        return compact
    return compact[: max(1, limit - 3)].rstrip() + "..."


def _fit_machine_id(machine: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", (machine or "").strip().lower()).strip("-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)[:80].rstrip("-")
    if not cleaned or not _MACHINE_ID_RE.match(cleaned):
        raise MachineEventsExportError(f"invalid machine id {machine!r}")
    return cleaned


def _fit_cards(cards: Sequence[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for card in cards:
        c = _fit_str(str(card), 80)
        if c and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def _fit_evidence(items: Sequence[str]) -> list[str]:
    return [_fit_str(str(item), 300) for item in items if str(item).strip()]


def _span_id(config_hash: str, seed: int, step: int, part: str, action: str) -> str:
    raw = f"{config_hash}|{seed}|{step}|{part}|{action}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return _fit_str(f"span-{step:02d}-{digest}", 200)


def compute_config_hash(
    prompt: str,
    switches: Mapping[str, Any] | None = None,
    *,
    machine: str | None = None,
) -> str:
    """Compute a deterministic 64-char hex config hash from `(prompt, switches[, machine])`."""
    norm_switches = {str(k): v for k, v in sorted((switches or {}).items())}
    if machine is not None:
        norm_switches = {**norm_switches, "machine": _fit_machine_id(machine)}
    return compute_council_config_hash(prompt, norm_switches)


def _make_event(
    *,
    step: int,
    part: str,
    action: str,
    cards_in_context: Sequence[str],
    evidence: Sequence[str],
    verdict: str | None,
    tokens: int,
    ms: int,
    caption: str,
    config_hash: str,
    seed: int,
) -> dict[str, Any]:
    clean_part = _fit_str(part, 60) or "engine"
    clean_action = _fit_str(action, 60) or "step"
    return {
        "step": int(step),
        "part": clean_part,
        "action": clean_action,
        "cards_in_context": _fit_cards(cards_in_context),
        "evidence": _fit_evidence(evidence),
        "verdict": _fit_str(verdict, 120) if verdict is not None else None,
        "cost": {
            "tokens": max(0, int(tokens)),
            "ms": max(0, int(ms)),
        },
        "caption": _fit_str(caption, 300),
        "trace": _span_id(config_hash, seed, step, clean_part, clean_action),
    }


# ---------------------------------------------------------------------------
# Exporters: Council, Self-Simulation, RAG
# ---------------------------------------------------------------------------


def export_council_events(
    result: CouncilRunResult,
    *,
    machine: str = "council-chamber",
) -> Any:
    """Export a `CouncilRunResult` into a strictly schema-valid `MachineEvents` document."""
    machine_id = _fit_machine_id(machine)
    seed = int(result.seed)
    config_hash = result.config_hash
    events: list[dict[str, Any]] = []
    step = 0

    # Step 0: Intake & framing
    events.append(
        _make_event(
            step=step,
            part="intake",
            action="frame",
            cards_in_context=result.context_cards,
            evidence=[
                f"question={_fit_str(result.question, 220)}",
                f"mode={result.mode} backend={result.backend} risk={result.premortem_risk_level}",
                f"trace={result.trace_id}",
            ],
            verdict=f"seed={seed}",
            tokens=0,
            ms=0,
            caption=f"Council intake frames '{_fit_str(result.question, 140)}' with {len(result.panelists)} panelists.",
            config_hash=config_hash,
            seed=seed,
        )
    )
    step += 1

    # Stage 1: Intention first (F-61) + independent multi-tier panelist answers (F-60)
    for panelist in result.panelists:
        events.append(
            _make_event(
                step=step,
                part=panelist.panelist_id,
                action="declare-intention",
                cards_in_context=result.context_cards,
                evidence=[panelist.intention, *panelist.assumptions[:2]],
                verdict=f"tier={panelist.tier}",
                tokens=0,
                ms=0,
                caption=f"{panelist.role} ({panelist.tier}) declares intention and assumptions before reasoning.",
                config_hash=config_hash,
                seed=seed,
            )
        )
        step += 1

        events.append(
            _make_event(
                step=step,
                part=panelist.panelist_id,
                action="answer",
                cards_in_context=[*result.context_cards, f"ans-{panelist.panelist_id}"],
                evidence=[panelist.answer, *panelist.risks[:2]],
                verdict=f"conf={panelist.confidence:.2f} via={panelist.executed_via}",
                tokens=panelist.tokens,
                ms=panelist.ms,
                caption=f"{panelist.role} submits independent answer on tier {panelist.tier}.",
                config_hash=config_hash,
                seed=seed,
            )
        )
        step += 1

    # Stage 2a: Seeded blind anonymization + tie-break registration
    blind_labels = sorted(result.blind_map.keys())
    blind_cards = [f"blind-{lbl.lower().replace(' ', '-')}" for lbl in blind_labels]
    mapping_summary = ", ".join(f"{lbl}={result.blind_map[lbl]}" for lbl in blind_labels)
    events.append(
        _make_event(
            step=step,
            part="anonymizer",
            action="blind-shuffle",
            cards_in_context=blind_cards,
            evidence=[
                f"seed={seed} tie_break_order={'>'.join(result.tie_break_order)}",
                f"blind_labels={','.join(blind_labels)}",
                f"audit_map={mapping_summary}",
            ],
            verdict="blinded",
            tokens=0,
            ms=0,
            caption=f"Anonymizer assigns seeded blind labels ({len(blind_labels)} submissions) and tie-break order.",
            config_hash=config_hash,
            seed=seed,
        )
    )
    step += 1

    # Stage 2b: Blind peer reviews
    for review in result.peer_reviews:
        rank_str = " > ".join(f"{lbl}({review.scores.get(lbl, 0.0):.2f})" for lbl in review.blind_ranking)
        peer_cards = [f"blind-{lbl.lower().replace(' ', '-')}" for lbl in review.blind_ranking]
        events.append(
            _make_event(
                step=step,
                part=f"peer-{review.reviewer_id}",
                action="rank-peers",
                cards_in_context=peer_cards,
                evidence=[f"ranking={rank_str}", review.critique, *review.dissent_flags[:2]],
                verdict=f"top={review.blind_ranking[0]}",
                tokens=review.tokens,
                ms=review.ms,
                caption=f"Reviewer {review.reviewer_id} ({review.reviewer_tier}) ranks anonymized peers: {review.blind_ranking[0]} first.",
                config_hash=config_hash,
                seed=seed,
            )
        )
        step += 1

    # Stage 3: Chairman Synthesis + dissenting risk callouts
    chair = result.chairman
    ranking_line = " > ".join(
        f"#{r.rank}:{r.panelist_id}({r.mean_peer_score:.2f},tb={r.tie_break_rank})"
        for r in result.ranked_answers
    )
    dissent_lines = [
        f"dissent[{d.severity}/{d.source_panelist_id}]: {d.risk}"
        for d in chair.dissenting_risks[:3]
    ]
    events.append(
        _make_event(
            step=step,
            part="chairman",
            action="synthesize",
            cards_in_context=[*result.context_cards, *blind_cards],
            evidence=[ranking_line, chair.synthesis, *dissent_lines],
            verdict=f"winner={chair.winner_panelist_id} consensus={chair.consensus_score:.2f} ({chair.agreement_level})",
            tokens=chair.tokens,
            ms=chair.ms,
            caption=(
                f"Chairman ({chair.chair_tier}) selects {chair.winner_panelist_id} "
                f"with {chair.agreement_level} consensus ({chair.consensus_score:.2f}) and "
                f"{len(chair.dissenting_risks)} dissenting risk callout(s)."
            ),
            config_hash=config_hash,
            seed=seed,
        )
    )

    doc = {
        "schema": MACHINE_EVENTS_SCHEMA_ID,
        "machine": machine_id,
        "seed": seed,
        "config_hash": config_hash,
        "events": events,
    }
    return validate_machine_events(doc)


def export_simulation_events(
    result: SimulationResult,
    *,
    machine: str = "chrono-mirror",
    switches: Mapping[str, Any] | None = None,
) -> Any:
    """Export a 3-branch `SimulationResult` (SDT-SIM-002) into `sdt.machine-events/1`."""
    machine_id = _fit_machine_id(machine)
    seed = int(result.seed)
    base_switches = {
        "domain": result.domain,
        "horizon_days": result.horizon_days,
        "mode": result.mode,
        "tags": list(result.tags),
        "weekly_hours": result.weekly_hours,
        **(dict(switches) if switches else {}),
    }
    config_hash = compute_config_hash(result.question, base_switches, machine=machine_id)

    base_cards = ["q1", f"mode-{result.mode}"]
    for warn in result.premortem_shield.warnings[:5]:
        base_cards.append(f"shield-{warn.decision_id}")

    events: list[dict[str, Any]] = []
    step = 0

    # Step 0: Pre-Mortem Shield cross-check
    events.append(
        _make_event(
            step=step,
            part="premortem-shield",
            action="cross-check",
            cards_in_context=base_cards,
            evidence=[
                f"checked_entries={result.premortem_shield.checked_entries} risk={result.premortem_shield.risk_level}",
                *(f"{w.decision_id}: {w.title}" for w in result.premortem_shield.warnings[:3]),
            ],
            verdict=f"risk={result.premortem_shield.risk_level}",
            tokens=0,
            ms=0,
            caption=f"Pre-Mortem Shield scans ledger history for '{_fit_str(result.question, 140)}'.",
            config_hash=config_hash,
            seed=seed,
        )
    )
    step += 1

    # Steps 1..3: Each simulated Chrono-Mirror branch
    for branch in result.branches:
        branch_card = f"branch-{branch.name}"
        events.append(
            _make_event(
                step=step,
                part=f"branch-{branch.name}",
                action="simulate-branch",
                cards_in_context=[*base_cards, branch_card],
                evidence=[
                    branch.summary,
                    f"hours={branch.effort_cost.total_hours} burnout={branch.effort_cost.burnout_risk}",
                    *branch.guardrails[:2],
                ],
                verdict=f"p={branch.probability:.4f} color={branch.chrono_color}",
                tokens=120,
                ms=25,
                caption=f"{branch.label} ({branch.agent}) projected at {branch.probability:.1%} probability.",
                config_hash=config_hash,
                seed=seed,
            )
        )
        step += 1

    # Final step: Chair synthesis & receipt emission
    events.append(
        _make_event(
            step=step,
            part="chair",
            action="emit-receipt",
            cards_in_context=[*base_cards, result.receipt_id],
            evidence=[result.synthesis, f"week1={result.week1_experiment}"],
            verdict=f"receipt={result.receipt_id}",
            tokens=90,
            ms=18,
            caption=f"Scenario Chair emits prediction receipt {result.receipt_id} for Friday Brier review.",
            config_hash=config_hash,
            seed=seed,
        )
    )

    doc = {
        "schema": MACHINE_EVENTS_SCHEMA_ID,
        "machine": machine_id,
        "seed": seed,
        "config_hash": config_hash,
        "events": events,
    }
    return validate_machine_events(doc)


def export_rag_events(
    *,
    prompt: str,
    hits: Sequence[Mapping[str, Any]],
    answer: str,
    seed: int = 0,
    switches: Mapping[str, Any] | None = None,
    machine: str = "rag-lab",
    tier: str = "local-openjarvis",
    tokens: int = 0,
    ms: int = 0,
    grounded: bool = True,
) -> Any:
    """Export a RAG retrieval + generation + critic check run into `sdt.machine-events/1`."""
    cleaned_prompt = (prompt or "").strip()
    if not cleaned_prompt:
        raise MachineEventsExportError("prompt must be non-empty")
    if seed < 0:
        raise MachineEventsExportError(f"seed must be >= 0, got {seed}")

    machine_id = _fit_machine_id(machine)
    norm_switches = {
        "k": len(hits),
        "tier": tier,
        **(dict(switches) if switches else {}),
    }
    config_hash = compute_config_hash(cleaned_prompt, norm_switches, machine=machine_id)

    hit_cards = [f"c{idx}" for idx in range(1, len(hits) + 1)]
    hit_evidence = [
        _fit_str(
            f"[{idx}] {h.get('path') or h.get('rel') or h.get('id') or f'doc-{idx}'} "
            f"(score={float(h.get('score', 0.0)):.3f})",
            280,
        )
        for idx, h in enumerate(hits, start=1)
    ] or ["0 chunks found"]

    events = [
        _make_event(
            step=0,
            part="retriever",
            action="search",
            cards_in_context=["q1", *hit_cards],
            evidence=hit_evidence,
            verdict=f"hits={len(hits)}",
            tokens=min(max(0, int(tokens // 3)), max(0, int(tokens))),
            ms=min(max(0, int(ms // 3)), max(0, int(ms))),
            caption=f"Retriever fetches {len(hits)} context chunk(s) for '{_fit_str(cleaned_prompt, 140)}'.",
            config_hash=config_hash,
            seed=int(seed),
        ),
        _make_event(
            step=1,
            part="generator",
            action="answer",
            cards_in_context=["q1", *hit_cards],
            evidence=[_fit_str(answer, 280)],
            verdict=f"tier={tier}",
            tokens=max(0, int(tokens)),
            ms=max(0, int(ms)),
            caption=f"Generator drafts grounded answer on tier {tier}.",
            config_hash=config_hash,
            seed=int(seed),
        ),
        _make_event(
            step=2,
            part="critic",
            action="judge",
            cards_in_context=["q1", *hit_cards],
            evidence=[
                f"citations={len(hits)} grounded={grounded}",
                _fit_str(answer, 240),
            ],
            verdict="grounded" if grounded else "unverified",
            tokens=0,
            ms=0,
            caption="Critic verifies answer grounding against retrieved context cards.",
            config_hash=config_hash,
            seed=int(seed),
        ),
    ]

    doc = {
        "schema": MACHINE_EVENTS_SCHEMA_ID,
        "machine": machine_id,
        "seed": int(seed),
        "config_hash": config_hash,
        "events": events,
    }
    return validate_machine_events(doc)


def export_machine_events(
    run: CouncilRunResult | SimulationResult | Mapping[str, Any],
    *,
    machine: str | None = None,
    switches: Mapping[str, Any] | None = None,
) -> Any:
    """Unified dispatcher exporting a Council, Simulation, or RAG run to `MachineEvents`."""
    if isinstance(run, CouncilRunResult):
        return export_council_events(run, machine=machine or "council-chamber")
    if isinstance(run, SimulationResult):
        return export_simulation_events(run, machine=machine or "chrono-mirror", switches=switches)
    if isinstance(run, Mapping):
        if "panelists" in run and "chairman" in run:
            council_obj = CouncilRunResult.model_validate(run)
            return export_council_events(council_obj, machine=machine or "council-chamber")
        if "branches" in run and "receipt_id" in run:
            sim_obj = SimulationResult.model_validate(run)
            return export_simulation_events(sim_obj, machine=machine or "chrono-mirror", switches=switches)
        if "prompt" in run and "answer" in run:
            return export_rag_events(
                prompt=str(run["prompt"]),
                hits=run.get("hits") or (),
                answer=str(run["answer"]),
                seed=int(run.get("seed", 0)),
                switches=switches if switches is not None else run.get("switches"),
                machine=machine or str(run.get("machine") or "rag-lab"),
                tier=str(run.get("tier") or "local-openjarvis"),
                tokens=int(run.get("tokens", 0)),
                ms=int(run.get("ms", 0)),
                grounded=bool(run.get("grounded", True)),
            )
    raise MachineEventsExportError(
        "unsupported run payload; expected CouncilRunResult, SimulationResult, or RAG mapping"
    )


def export_machine_events_json(
    run: CouncilRunResult | SimulationResult | Mapping[str, Any],
    *,
    machine: str | None = None,
    switches: Mapping[str, Any] | None = None,
) -> str:
    """Export any supported run directly to canonical byte-deterministic JSON string."""
    doc = export_machine_events(run, machine=machine, switches=switches)
    return serialize_machine_events(doc)
