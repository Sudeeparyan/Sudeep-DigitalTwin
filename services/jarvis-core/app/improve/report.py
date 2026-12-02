"""Friday Improvement Report Generator (SDT-JRV-008, 13 §8, ADR-011).

Builds a deterministic Markdown + JSON summary over a rolling window (default 7 days)
covering:
- Adopted harness changes (active canary & promoted stable)
- Rejected candidates with gate failure reasons
- Automated & manual rollbacks with emitted lessons
- Aggregate hold-out score deltas (never exposing hold-out item IDs or prompts)
- Pending owner-gated items waiting in the Approval Tray (flagging items > 24h old)
- Safety fence violation count and cryptographic receipt-chain verification
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .registry import HarnessRegistry, HarnessVersion, RollbackRecord

IMPROVEMENT_REPORT_SCHEMA = "sdt.improvement-report/1"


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
class FridayReport:
    """Structured JSON payload + rendered Markdown for the Friday Improvement Report."""

    data: dict[str, Any]
    markdown: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "report": dict(self.data),
            "markdown": self.markdown,
        }


def _in_window(ts_iso: str | None, start_dt: datetime, end_dt: datetime) -> bool:
    dt = _parse_iso_utc(ts_iso)
    if dt is None:
        return False
    return start_dt <= dt <= end_dt


def _render_markdown(data: dict[str, Any]) -> str:
    counts = data["counts"]
    lines: list[str] = [
        "# Friday Improvement Report",
        "",
        f"- **Generated:** `{data['generated_at']}`",
        f"- **Window:** `{data['window_start']}` -> `{data['window_end']}` ({data['window_days']} days)",
        f"- **Receipt Chain Integrity:** `{'PASS' if data['receipt_chain_valid'] else 'FAIL'}`",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| Adopted changes (canary + stable) | {counts['adopted']} |",
        f"| Active 24h canaries | {counts['canary_active']} |",
        f"| Rejected candidates | {counts['rejected']} |",
        f"| Rollbacks | {counts['rolled_back']} |",
        f"| Pending owner-gated approvals | {counts['pending_gated']} |",
        f"| Approvals waiting > 24h | {counts['pending_overdue_24h']} |",
        f"| Safety fence blocks (R23) | {counts['fence_violations']} |",
        "",
        "## Adopted Changes",
        "",
    ]

    adopted = data["adopted_changes"]
    if adopted:
        lines.append("| Agent | Version | Kind | Metric | Dev | Hold-Out | Cost Delta | Status | Summary |")
        lines.append("|---|---:|---|---|---:|---:|---:|---|---|")
        for item in adopted:
            dev_str = (
                f"{item['dev_before']:.4f} -> {item['dev_after']:.4f}"
                if item["dev_before"] is not None and item["dev_after"] is not None
                else "n/a"
            )
            hold_str = (
                f"{item['holdout_before']:.4f} -> {item['holdout_after']:.4f}"
                if item["holdout_before"] is not None and item["holdout_after"] is not None
                else "n/a"
            )
            lines.append(
                f"| `{item['agent']}` | v{item['version']} | `{item['kind']}` | `{item['target_metric']}` | "
                f"{dev_str} | {hold_str} | {item['cost_delta_pct']:+.2f}% | `{item['status']}` | {item['change_summary']} |"
            )
    else:
        lines.append("_No new harness versions adopted in this window._")

    lines.extend(["", "## Hold-Out Scores (Aggregate Only)", ""])
    holdout_scores = data["holdout_scores"]
    if holdout_scores:
        lines.append("| Agent | Version | Suite | Metric | Before | After | Delta |")
        lines.append("|---|---:|---|---|---:|---:|---:|")
        for row in holdout_scores:
            lines.append(
                f"| `{row['agent']}` | v{row['version']} | `{row['target_suite']}` | `{row['target_metric']}` | "
                f"{row['holdout_before']:.4f} | {row['holdout_after']:.4f} | {row['delta']:+.4f} |"
            )
    else:
        lines.append("_No hold-out evaluations recorded in this window._")

    lines.extend(["", "## Rejected Candidates", ""])
    rejected = data["rejected_candidates"]
    if rejected:
        for r in rejected:
            lines.append(
                f"- `{r['agent']}` v{r['version']} (`{r['kind']}`): **{r['change_summary']}** — _{r['reason']}_"
            )
    else:
        lines.append("_No candidates rejected in this window._")

    lines.extend(["", "## Rollbacks & Lessons Learned", ""])
    rollbacks = data["rollbacks"]
    if rollbacks:
        for rb in rollbacks:
            lines.append(
                f"- `{rb['agent']}` v{rb['from_version']} -> v{rb['to_version']} "
                f"(**{rb['trigger_id']}** at `{rb['rolled_back_at']}`): {rb['reason']}"
            )
            if rb.get("lesson_text"):
                lines.append(f"  {rb['lesson_text']}")
    else:
        lines.append("_No rollbacks triggered in this window._")

    lines.extend(["", "## Pending Owner-Gated Items", ""])
    pending = data["pending_gated_items"]
    if pending:
        for p in pending:
            overdue_tag = " **[>24h]**" if p["overdue_24h"] else ""
            tray_tag = f" (tray `{p['approval_tray_item_id']}`)" if p.get("approval_tray_item_id") else ""
            lines.append(
                f"- `{p['agent']}` v{p['version']} (`{p['kind']}`){tray_tag}{overdue_tag}: "
                f"{p['change_summary']} ({p['age_hours']:.1f}h waiting)"
            )
    else:
        lines.append("_No owner-gated items waiting for approval._")

    lines.append("")
    return "\n".join(lines)


class FridayReportGenerator:
    """Generates weekly Friday Improvement Reports in both JSON and Markdown."""

    def __init__(
        self,
        registry: HarnessRegistry,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.registry = registry
        self.clock = clock

    def generate(
        self,
        *,
        window_days: int = 7,
        now_ts: float | None = None,
    ) -> FridayReport:
        """Build the Friday Improvement Report covering ``[now - window_days, now]``."""
        ts = self.clock() if now_ts is None else float(now_ts)
        end_dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        start_dt = end_dt - timedelta(days=max(1, int(window_days)))

        all_versions = self.registry.list_versions(limit=1000)
        all_rollbacks = self.registry.list_rollbacks(limit=500)
        all_fence = self.registry.list_fence_violations(limit=500)
        chain_ok, chain_errors = self.registry.verify_receipt_chain()

        versions_in_win: list[HarnessVersion] = [
            v for v in all_versions if _in_window(v.created_at, start_dt, end_dt)
        ]
        rollbacks_in_win: list[RollbackRecord] = [
            rb for rb in all_rollbacks if _in_window(rb.rolled_back_at, start_dt, end_dt)
        ]
        fence_in_win = [
            ev for ev in all_fence if _in_window(str(ev.get("timestamp", "")), start_dt, end_dt)
        ]

        adopted_changes: list[dict[str, Any]] = []
        rejected_candidates: list[dict[str, Any]] = []
        holdout_scores: list[dict[str, Any]] = []
        pending_gated_items: list[dict[str, Any]] = []

        canary_active = 0
        for v in versions_in_win:
            if v.status in ("adopted", "canary"):
                if v.status == "canary":
                    canary_active += 1
                adopted_changes.append(
                    {
                        "id": v.id,
                        "agent": v.agent,
                        "version": v.version,
                        "kind": v.kind,
                        "approval": v.approval,
                        "status": v.status,
                        "change_summary": v.change_summary,
                        "target_suite": v.eval.target_suite,
                        "target_metric": v.eval.target_metric,
                        "before": v.eval.before,
                        "after": v.eval.after,
                        "dev_before": v.eval.dev_before,
                        "dev_after": v.eval.dev_after,
                        "holdout_before": v.eval.holdout_before,
                        "holdout_after": v.eval.holdout_after,
                        "cost_delta_pct": v.eval.cost_delta_pct,
                        "adopted_at": v.adopted_at,
                        "watch_until": v.watch_until,
                    }
                )
            elif v.status == "rejected":
                rejected_candidates.append(
                    {
                        "id": v.id,
                        "agent": v.agent,
                        "version": v.version,
                        "kind": v.kind,
                        "change_summary": v.change_summary,
                        "reason": v.reason or "gate_rejected",
                        "created_at": v.created_at,
                    }
                )

            if v.eval.holdout_before is not None and v.eval.holdout_after is not None:
                holdout_scores.append(
                    {
                        "agent": v.agent,
                        "version": v.version,
                        "status": v.status,
                        "target_suite": v.eval.target_suite,
                        "target_metric": v.eval.target_metric,
                        "holdout_before": v.eval.holdout_before,
                        "holdout_after": v.eval.holdout_after,
                        "delta": round(v.eval.holdout_after - v.eval.holdout_before, 4),
                    }
                )

        # Pending owner-gated proposals are always included regardless of window start so none slip through.
        for v in all_versions:
            if v.status == "proposed":
                created_dt = _parse_iso_utc(v.created_at) or end_dt
                age_hours = max(0.0, (end_dt - created_dt).total_seconds() / 3600.0)
                pending_gated_items.append(
                    {
                        "id": v.id,
                        "agent": v.agent,
                        "version": v.version,
                        "kind": v.kind,
                        "approval": v.approval,
                        "change_summary": v.change_summary,
                        "approval_tray_item_id": v.approval_tray_item_id,
                        "created_at": v.created_at,
                        "age_hours": round(age_hours, 2),
                        "overdue_24h": age_hours > 24.0,
                    }
                )

        overdue_count = sum(1 for p in pending_gated_items if p["overdue_24h"])
        data: dict[str, Any] = {
            "schema": IMPROVEMENT_REPORT_SCHEMA,
            "generated_at": _iso_utc(ts),
            "window_days": max(1, int(window_days)),
            "window_start": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "window_end": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "counts": {
                "adopted": len(adopted_changes),
                "canary_active": canary_active,
                "rejected": len(rejected_candidates),
                "rolled_back": len(rollbacks_in_win),
                "pending_gated": len(pending_gated_items),
                "pending_overdue_24h": overdue_count,
                "fence_violations": len(fence_in_win),
            },
            "adopted_changes": adopted_changes,
            "rejected_candidates": rejected_candidates,
            "rollbacks": [rb.to_dict() for rb in rollbacks_in_win],
            "holdout_scores": holdout_scores,
            "pending_gated_items": pending_gated_items,
            "receipt_chain_valid": chain_ok,
            "receipt_chain_errors": chain_errors,
        }
        markdown = _render_markdown(data)
        return FridayReport(data=data, markdown=markdown)
