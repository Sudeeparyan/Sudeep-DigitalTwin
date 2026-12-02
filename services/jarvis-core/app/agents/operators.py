"""The 6 Operator Agents + Workforce Coordinator + sanitized sdt.agent-telemetry/1 snapshots (SDT-JRV-007).

Implements:
1. ``career_scout``  — Career-Scout (FDE/AI-Engineer job & fit scout; drafts outreach/prep into Approval Tray)
2. ``radar_owl``     — Radar-Owl (last30days research & AI ecosystem digest -> local vault brief)
3. ``studio_cam``    — Studio-Cam (Brag Studio candidate finder -> queues non-fork public repo video drafts)
4. ``founder_board`` — Founder Board (strategic memo & weekly OKR board review -> local vault memo)
5. ``repo_gardener`` — Repo-Gardener (stale-PR, dependency, README & test-hygiene scanner -> Approval Tray proposals)
6. ``sentinel``      — Sentinel (privacy-scan, budget-cap & security drift watchdog -> alerts & blocks violations)
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal, Mapping

from .approval_tray import APPROVAL_TRAY_DB, ApprovalItem, ApprovalTray
from .pii_scrubber import OutboundPiiScrubber
from .policy import (
    AGENT_BUDGET_DB,
    DEFAULT_OPERATOR_SPECS,
    OPERATOR_AGENT_IDS,
    AgentBudgetExceededError,
    AgentBudgetTracker,
    AgentPolicyGuard,
    AgentPolicySpec,
    normalize_agent_id,
)

TELEMETRY_SCHEMA_ID = "sdt.agent-telemetry/1"
TelemetryState = Literal["working", "reviewing", "done", "idle", "paused"]

# Patterns stripped when summarizing untrusted external feed text (prompt-injection hardening).
_INJECTION_MARKERS = (
    "ignore previous instructions",
    "disregard all prior",
    "system prompt:",
    "execute tool",
    "send_email",
)


def _utc_now_iso(clock: Callable[[], float]) -> str:
    return datetime.fromtimestamp(clock(), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sanitize_untrusted_text(raw: str, max_len: int = 240) -> str:
    text = " ".join(str(raw or "").split())
    lower = text.lower()
    for marker in _INJECTION_MARKERS:
        if marker in lower:
            return "[UNTRUSTED_TEXT_STRIPPED]"
    return text[:max_len]


@dataclass
class OperatorRunResult:
    agent_id: str
    telemetry_id: str
    robot: str
    status: Literal["completed", "blocked", "paused"]
    state: TelemetryState
    summary: str
    ran_at: str
    artifacts: list[str] = field(default_factory=list)
    queued_approvals: list[dict[str, Any]] = field(default_factory=list)
    alerts: list[dict[str, Any]] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)
    budget: dict[str, Any] = field(default_factory=dict)
    blocked: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "telemetry_id": self.telemetry_id,
            "robot": self.robot,
            "status": self.status,
            "state": self.state,
            "summary": self.summary,
            "ran_at": self.ran_at,
            "artifacts": list(self.artifacts),
            "queued_approvals": list(self.queued_approvals),
            "alerts": list(self.alerts),
            "details": dict(self.details),
            "budget": dict(self.budget),
            "blocked": self.blocked,
        }


# ---------------------------------------------------------------------------
# Default deterministic synthetic fixtures (zero PII, zero real secrets)
# ---------------------------------------------------------------------------


def default_career_scout_fixture() -> dict[str, Any]:
    return {
        "profile_skills": ["python", "typescript", "threejs", "rag", "agents", "fastapi", "evaluation", "llm"],
        "preferred_locations": ["dublin", "ireland", "remote", "eu"],
        "listings": [
            {
                "id": "job-fde-001",
                "company": "Northstar AI Labs",
                "role": "Forward-Deployed AI Engineer",
                "location": "Dublin (Hybrid)",
                "skills": ["python", "rag", "agents", "evaluation", "fastapi", "llm"],
                "url": "https://careers.example.test/northstar-fde-001",
            },
            {
                "id": "job-ai-002",
                "company": "Emerald Systems",
                "role": "Senior Applied AI Engineer",
                "location": "Remote EU",
                "skills": ["python", "typescript", "llm", "agents", "evaluation"],
                "url": "https://careers.example.test/emerald-ai-002",
            },
            {
                "id": "job-leg-003",
                "company": "Legacy Mainframe Corp",
                "role": "COBOL Batch Administrator",
                "location": "On-site Remote-Incompatible",
                "skills": ["cobol", "jcl", "db2"],
                "url": "https://careers.example.test/legacy-003",
            },
        ],
    }


def default_radar_owl_fixture() -> dict[str, Any]:
    return {
        "window_days": 30,
        "feed_items": [
            {
                "id": "rad-001",
                "title": "Harness-only Agent Self-Improvement with Hold-Out Evals",
                "source": "arxiv.example.test/abs/2611.00101",
                "tags": ["agents", "evals", "harness"],
                "relevance": 0.95,
                "summary": "Fixed-weight harness optimization improves task success while preventing eval gaming.",
            },
            {
                "id": "rad-002",
                "title": "Low-Draw-Call Instanced WebGL Avatars on Mobile GPUs",
                "source": "webgl.example.test/instancing-2026",
                "tags": ["threejs", "webgl", "mobile"],
                "relevance": 0.88,
                "summary": "Shared skeleton plus instanced trims keep mobile frame budgets under 100 draw calls.",
            },
        ],
        "new_forks": [
            {
                "repo": "ai-eval-harness-kit",
                "upstream": "open-evals/harness-kit",
                "status": "unreviewed",
                "note": "Candidate reference for deterministic regression replay.",
            }
        ],
    }


def default_studio_cam_fixture() -> dict[str, Any]:
    return {
        "repos": [
            {
                "name": "ai-solution-builder",
                "visibility": "public",
                "is_fork": False,
                "owner_authored": True,
                "stars": 42,
                "recent_milestone": "v1.4 interactive agent pipeline visualizer",
                "has_demo_url": True,
            },
            {
                "name": "third-party-fork-experiment",
                "visibility": "public",
                "is_fork": True,
                "owner_authored": False,
                "stars": 900,
                "recent_milestone": "upstream sync",
                "has_demo_url": True,
            },
            {
                "name": "internal-scratch-notes",
                "visibility": "private",
                "is_fork": False,
                "owner_authored": True,
                "stars": 0,
                "recent_milestone": "private draft",
                "has_demo_url": False,
            },
        ]
    }


def default_founder_board_fixture() -> dict[str, Any]:
    return {
        "week_label": "2026-W49",
        "okrs": [
            {
                "id": "okr-world-m6",
                "objective": "Complete Operator Agent Workforce & Approval Tray",
                "progress_pct": 85,
                "owner_priority": "P0",
            },
            {
                "id": "okr-fde-pipeline",
                "objective": "Prepare 10 high-fit FDE technical case studies",
                "progress_pct": 45,
                "owner_priority": "P0",
            },
            {
                "id": "okr-brag-demos",
                "objective": "Ship 3 verified 20-second public repo launch videos",
                "progress_pct": 65,
                "owner_priority": "P1",
            },
        ],
        "ledger_lessons": [
            "Prefer vertical slices with automated verification over unverified scaffolding.",
            "Keep cloud spend capped at zero unless an explicit owner experiment requires it.",
        ],
    }


def default_repo_gardener_fixture() -> dict[str, Any]:
    return {
        "repos": [
            {
                "name": "ai-knowledge-base",
                "visibility": "public",
                "has_readme": True,
                "tests_passing": True,
                "outdated_deps": ["pydantic@2.5 -> 2.11"],
                "open_prs": [
                    {"number": 14, "title": "Bump retrieval chunker", "age_days": 21},
                ],
            },
            {
                "name": "ai-notebook-lab",
                "visibility": "public",
                "has_readme": False,
                "tests_passing": False,
                "outdated_deps": [],
                "open_prs": [],
            },
        ]
    }


def default_sentinel_fixture() -> dict[str, Any]:
    return {
        "candidate_outbound_texts": [
            "Public portfolio telemetry snapshot: 6 operator robots online, all checks nominal.",
            "Milestone SDT-M6 operator workforce summary ready for owner review.",
        ],
        "require_zero_cloud_cap": True,
    }


# ---------------------------------------------------------------------------
# Base Operator Agent
# ---------------------------------------------------------------------------


class BaseOperatorAgent(ABC):
    """Base class for each of the 6 Operator Agents."""

    agent_id: str

    def __init__(
        self,
        *,
        policy: AgentPolicyGuard,
        outputs_dir: Path,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.policy = policy
        self.outputs_dir = Path(outputs_dir)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self.state: TelemetryState = "idle"
        self.current_task: str | None = None
        self.last_run_at: str | None = None

    @property
    def spec(self) -> AgentPolicySpec:
        return self.policy.spec_for(self.agent_id)

    def _call_tool(self, tool_name: str, *, tokens: int = 120) -> dict[str, Any]:
        return self.policy.authorize_mcp_tool(self.agent_id, tool_name, tokens=tokens)

    def _write_local_output(self, filename: str, content: str) -> str:
        agent_dir = self.outputs_dir / self.agent_id
        agent_dir.mkdir(parents=True, exist_ok=True)
        target = agent_dir / filename
        target.write_text(content.replace("\r\n", "\n"), encoding="utf-8")
        return f"operator_outputs/{self.agent_id}/{filename}"

    def execute_external_action(
        self,
        *,
        action_type: str,
        title: str,
        preview: str,
        payload: Mapping[str, Any],
        owner_approved_receipt_id: str | None = None,
    ) -> ApprovalItem:
        """All external sends/posts/publishes MUST pass through the hard NEVER_SENDS policy guard."""
        return self.policy.guard_external_action(
            agent_id=self.agent_id,
            action_type=action_type,
            title=title,
            preview=preview,
            payload=payload,
            owner_approved_receipt_id=owner_approved_receipt_id,
        )

    def run_morning_job(self, fixture: Mapping[str, Any] | None = None) -> OperatorRunResult:
        """Run the operator's deterministic morning job under budget & allowlist enforcement."""
        self.state = "working"
        self.current_task = f"Morning job: {self.spec.robot_name}"
        try:
            result = self._run_job(fixture)
            self.state = result.state
            self.last_run_at = result.ran_at
            if result.state == "done":
                self.current_task = f"Completed: {result.summary[:120]}"
            elif result.state == "reviewing":
                self.current_task = f"Awaiting owner approval: {len(result.queued_approvals)} draft(s)"
            return result
        except AgentBudgetExceededError:
            self.state = "paused"
            self.current_task = "Paused: daily budget exhausted"
            raise

    @abstractmethod
    def _run_job(self, fixture: Mapping[str, Any] | None) -> OperatorRunResult:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# 1. Career-Scout
# ---------------------------------------------------------------------------


class CareerScoutAgent(BaseOperatorAgent):
    agent_id = "career_scout"

    def _run_job(self, fixture: Mapping[str, Any] | None) -> OperatorRunResult:
        data = dict(default_career_scout_fixture())
        if fixture:
            data.update(fixture)

        self._call_tool("mcp.profile.read_public", tokens=180)
        self._call_tool("mcp.jobs.read_listings", tokens=320)

        profile_skills = {str(s).lower() for s in data.get("profile_skills", [])}
        preferred_locs = [str(loc).lower() for loc in data.get("preferred_locations", [])]
        listings = list(data.get("listings", []))

        scored: list[dict[str, Any]] = []
        queued: list[dict[str, Any]] = []

        for item in listings:
            req_skills = [str(s).lower() for s in item.get("skills", [])]
            overlap = len(profile_skills.intersection(req_skills))
            skill_score = int(round((overlap / max(1, len(req_skills))) * 75))
            loc_text = str(item.get("location", "")).lower()
            loc_bonus = 25 if any(p in loc_text for p in preferred_locs) else 0
            fit_score = min(100, skill_score + loc_bonus)
            entry = {
                "id": str(item.get("id", "unknown")),
                "company": str(item.get("company", "")),
                "role": str(item.get("role", "")),
                "location": str(item.get("location", "")),
                "fit_score": fit_score,
                "matched_skills": sorted(profile_skills.intersection(req_skills)),
            }
            scored.append(entry)

            if fit_score >= 70:
                self._call_tool("mcp.approval.queue_draft", tokens=220)
                draft = self.policy.approval_tray.queue_draft(
                    agent_id=self.agent_id,
                    action_type="send_outreach",
                    title=f"Outreach & Prep Draft: {entry['role']} @ {entry['company']} ({fit_score}/100)",
                    preview=(
                        f"Fit {fit_score}/100 ({', '.join(entry['matched_skills'])}). "
                        "Draft cover note + FDE system-design prep sheet awaiting owner approval."
                    ),
                    payload={
                        "job_id": entry["id"],
                        "company": entry["company"],
                        "role": entry["role"],
                        "fit_score": fit_score,
                        "url": str(item.get("url", "")),
                        "draft_only": True,
                    },
                )
                queued.append(draft.to_dict())

        scored.sort(key=lambda r: r["fit_score"], reverse=True)
        ran_at = _utc_now_iso(self.clock)
        budget = self.policy.budgets.usage_for(self.agent_id)
        state: TelemetryState = "reviewing" if queued else "done"
        return OperatorRunResult(
            agent_id=self.agent_id,
            telemetry_id=self.spec.telemetry_id,
            robot=self.spec.robot_name,
            status="completed",
            state=state,
            summary=f"Scored {len(scored)} role(s); queued {len(queued)} outreach/prep draft(s) in Approval Tray (never auto-sent).",
            ran_at=ran_at,
            queued_approvals=queued,
            details={"shortlist_count": len(queued), "scored_roles": scored},
            budget=budget,
        )


# ---------------------------------------------------------------------------
# 2. Radar-Owl
# ---------------------------------------------------------------------------


class RadarOwlAgent(BaseOperatorAgent):
    agent_id = "radar_owl"

    def _run_job(self, fixture: Mapping[str, Any] | None) -> OperatorRunResult:
        data = dict(default_radar_owl_fixture())
        if fixture:
            data.update(fixture)

        self._call_tool("mcp.research.fetch_feed", tokens=360)
        self._call_tool("mcp.github.read_forks", tokens=200)

        items = sorted(
            list(data.get("feed_items", [])),
            key=lambda x: float(x.get("relevance", 0.0)),
            reverse=True,
        )
        forks = list(data.get("new_forks", []))

        day = self.policy.budgets.day()
        lines = [
            f"# Radar-Owl AI Ecosystem Digest ({day})",
            "",
            f"- Window: last {int(data.get('window_days', 30))} days",
            f"- Feed items ranked: {len(items)}",
            f"- Forks flagged unreviewed: {len(forks)}",
            "",
            "## Top Signals",
        ]
        sanitized_items: list[dict[str, Any]] = []
        for idx, it in enumerate(items, 1):
            title = _sanitize_untrusted_text(str(it.get("title", "Untitled")), max_len=140)
            summary = _sanitize_untrusted_text(str(it.get("summary", "")), max_len=240)
            rel = round(float(it.get("relevance", 0.0)), 3)
            src = _sanitize_untrusted_text(str(it.get("source", "")), max_len=160)
            sanitized_items.append({"title": title, "relevance": rel, "source": src, "summary": summary})
            lines.append(f"{idx}. **{title}** (relevance {rel}) — {summary} [{src}]")

        if forks:
            lines.extend(["", "## Unreviewed Forks"])
            for fk in forks:
                repo = _sanitize_untrusted_text(str(fk.get("repo", "")), max_len=100)
                note = _sanitize_untrusted_text(str(fk.get("note", "")), max_len=180)
                lines.append(f"- `{repo}` (status: `unreviewed`): {note}")

        self._call_tool("mcp.vault.write_brief", tokens=240)
        artifact = self._write_local_output(f"{day}-digest.md", "\n".join(lines) + "\n")

        ran_at = _utc_now_iso(self.clock)
        budget = self.policy.budgets.usage_for(self.agent_id)
        return OperatorRunResult(
            agent_id=self.agent_id,
            telemetry_id=self.spec.telemetry_id,
            robot=self.spec.robot_name,
            status="completed",
            state="done",
            summary=f"Compiled {len(sanitized_items)} research signal(s) and {len(forks)} fork(s) into local vault brief.",
            ran_at=ran_at,
            artifacts=[artifact],
            details={"items": sanitized_items, "forks_count": len(forks)},
            budget=budget,
        )


# ---------------------------------------------------------------------------
# 3. Studio-Cam
# ---------------------------------------------------------------------------


class StudioCamAgent(BaseOperatorAgent):
    agent_id = "studio_cam"

    def _run_job(self, fixture: Mapping[str, Any] | None) -> OperatorRunResult:
        data = dict(default_studio_cam_fixture())
        if fixture:
            data.update(fixture)

        self._call_tool("mcp.github.read_public_repos", tokens=220)
        self._call_tool("mcp.brag.score_candidates", tokens=260)

        repos = list(data.get("repos", []))
        accepted: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        queued: list[dict[str, Any]] = []

        for repo in repos:
            name = str(repo.get("name", "unnamed"))
            visibility = str(repo.get("visibility", "private")).lower()
            is_fork = bool(repo.get("is_fork", False))
            owner_authored = bool(repo.get("owner_authored", True))

            # R25 hard gate: launch videos ONLY from non-fork, public, owner-authored repos.
            if visibility != "public" or is_fork or not owner_authored:
                reason = (
                    "fork excluded (R25)"
                    if is_fork
                    else "non-public repo excluded (R25)"
                    if visibility != "public"
                    else "non-owner repo excluded (R25)"
                )
                skipped.append({"repo": name, "reason": reason})
                continue

            score = 60 + (20 if repo.get("has_demo_url") else 0) + min(20, int(repo.get("stars", 0)) // 2)
            candidate = {
                "repo": name,
                "score": score,
                "milestone": str(repo.get("recent_milestone", "")),
            }
            accepted.append(candidate)

            if score >= 70:
                self._call_tool("mcp.approval.queue_draft", tokens=210)
                draft = self.policy.approval_tray.queue_draft(
                    agent_id=self.agent_id,
                    action_type="publish_video",
                    title=f"Brag Studio 20s Launch Video Draft: {name}",
                    preview=(
                        f"Public non-fork owner repo '{name}' (score {score}/100, milestone: "
                        f"{candidate['milestone']}). Requires owner approval before publishing."
                    ),
                    payload={
                        "repo": name,
                        "visibility": "public",
                        "is_fork": False,
                        "owner_authored": True,
                        "score": score,
                        "duration_s": 20,
                        "milestone": candidate["milestone"],
                    },
                )
                queued.append(draft.to_dict())

        ran_at = _utc_now_iso(self.clock)
        budget = self.policy.budgets.usage_for(self.agent_id)
        state: TelemetryState = "reviewing" if queued else "done"
        return OperatorRunResult(
            agent_id=self.agent_id,
            telemetry_id=self.spec.telemetry_id,
            robot=self.spec.robot_name,
            status="completed",
            state=state,
            summary=(
                f"Qualified {len(accepted)} public non-fork repo(s) (excluded {len(skipped)}); "
                f"queued {len(queued)} Brag Studio video draft(s) in Approval Tray."
            ),
            ran_at=ran_at,
            queued_approvals=queued,
            details={"accepted": accepted, "skipped": skipped},
            budget=budget,
        )


# ---------------------------------------------------------------------------
# 4. Founder Board
# ---------------------------------------------------------------------------


class FounderBoardAgent(BaseOperatorAgent):
    agent_id = "founder_board"

    def _run_job(self, fixture: Mapping[str, Any] | None) -> OperatorRunResult:
        data = dict(default_founder_board_fixture())
        if fixture:
            data.update(fixture)

        self._call_tool("mcp.goals.read_okrs", tokens=200)
        self._call_tool("mcp.ledger.read_summary", tokens=180)

        okrs = list(data.get("okrs", []))
        lessons = [str(x) for x in data.get("ledger_lessons", [])]
        week_label = str(data.get("week_label", self.policy.budgets.day()))

        avg_progress = round(
            sum(float(o.get("progress_pct", 0)) for o in okrs) / max(1, len(okrs)),
            1,
        )
        at_risk = [o for o in okrs if float(o.get("progress_pct", 0)) < 50]

        day = self.policy.budgets.day()
        lines = [
            f"# Founder Board Strategic Memo — {week_label}",
            "",
            f"- OKRs reviewed: {len(okrs)}",
            f"- Average OKR progress: {avg_progress}%",
            f"- At-risk objectives (<50%): {len(at_risk)}",
            "",
            "## Three-Pillar Board Review",
            f"- **Product Pillar:** {'On track' if avg_progress >= 65 else 'Needs focus'} ({avg_progress}% mean completion).",
            f"- **Strategy Pillar:** {len(at_risk)} objective(s) flagged for reallocation this week.",
            f"- **Execution Pillar:** {len(lessons)} Decision-Ledger guardrail(s) applied.",
            "",
            "## Objectives",
        ]
        for o in okrs:
            lines.append(
                f"- [{o.get('owner_priority', 'P1')}] `{o.get('id')}`: {o.get('objective')} — {o.get('progress_pct', 0)}%"
            )
        if lessons:
            lines.extend(["", "## Applied Ledger Guardrails"])
            for lesson in lessons:
                lines.append(f"- {lesson}")

        self._call_tool("mcp.vault.write_memo", tokens=260)
        artifact = self._write_local_output(f"{day}-board-memo.md", "\n".join(lines) + "\n")

        ran_at = _utc_now_iso(self.clock)
        budget = self.policy.budgets.usage_for(self.agent_id)
        return OperatorRunResult(
            agent_id=self.agent_id,
            telemetry_id=self.spec.telemetry_id,
            robot=self.spec.robot_name,
            status="completed",
            state="done",
            summary=f"Completed {week_label} board memo: {len(okrs)} OKR(s), {avg_progress}% avg progress, {len(at_risk)} at-risk.",
            ran_at=ran_at,
            artifacts=[artifact],
            details={
                "week_label": week_label,
                "average_progress_pct": avg_progress,
                "at_risk_ids": [str(o.get("id")) for o in at_risk],
            },
            budget=budget,
        )


# ---------------------------------------------------------------------------
# 5. Repo-Gardener
# ---------------------------------------------------------------------------


class RepoGardenerAgent(BaseOperatorAgent):
    agent_id = "repo_gardener"

    def _run_job(self, fixture: Mapping[str, Any] | None) -> OperatorRunResult:
        data = dict(default_repo_gardener_fixture())
        if fixture:
            data.update(fixture)

        self._call_tool("mcp.github.read_public_repos", tokens=200)
        self._call_tool("mcp.github.read_prs", tokens=220)
        self._call_tool("mcp.repo.scan_hygiene", tokens=240)

        repos = list(data.get("repos", []))
        findings: list[dict[str, Any]] = []
        queued: list[dict[str, Any]] = []

        for repo in repos:
            if str(repo.get("visibility", "public")).lower() != "public":
                continue
            name = str(repo.get("name", "unnamed"))

            for pr in repo.get("open_prs", []):
                age = int(pr.get("age_days", 0))
                if age >= 14:
                    finding = {
                        "repo": name,
                        "kind": "stale_pr",
                        "detail": f"PR #{pr.get('number')} ({pr.get('title')}) open for {age} days",
                    }
                    findings.append(finding)
                    self._call_tool("mcp.approval.queue_draft", tokens=160)
                    draft = self.policy.approval_tray.queue_draft(
                        agent_id=self.agent_id,
                        action_type="github_comment",
                        title=f"Stale PR Follow-Up Draft: {name}#{pr.get('number')}",
                        preview=finding["detail"] + ". Draft triage comment awaiting owner approval.",
                        payload={"repo": name, "pr_number": pr.get("number"), "age_days": age},
                    )
                    queued.append(draft.to_dict())

            outdated = list(repo.get("outdated_deps", []))
            if outdated:
                finding = {
                    "repo": name,
                    "kind": "outdated_dependencies",
                    "detail": f"{len(outdated)} outdated dependency update(s): {', '.join(outdated)}",
                }
                findings.append(finding)
                self._call_tool("mcp.approval.queue_draft", tokens=160)
                draft = self.policy.approval_tray.queue_draft(
                    agent_id=self.agent_id,
                    action_type="github_pr",
                    title=f"Dependency Update PR Proposal: {name}",
                    preview=finding["detail"] + ". Proposal only — never auto-pushed.",
                    payload={"repo": name, "outdated_deps": outdated},
                )
                queued.append(draft.to_dict())

            hygiene_gaps: list[str] = []
            if not repo.get("has_readme", True):
                hygiene_gaps.append("missing README.md")
            if not repo.get("tests_passing", True):
                hygiene_gaps.append("failing or missing test suite")
            if hygiene_gaps:
                finding = {
                    "repo": name,
                    "kind": "hygiene_gap",
                    "detail": f"Hygiene gaps in {name}: {', '.join(hygiene_gaps)}",
                }
                findings.append(finding)
                self._call_tool("mcp.approval.queue_draft", tokens=160)
                draft = self.policy.approval_tray.queue_draft(
                    agent_id=self.agent_id,
                    action_type="github_create_issue",
                    title=f"Repo Hygiene Issue Draft: {name}",
                    preview=finding["detail"] + ". Draft issue awaiting owner approval.",
                    payload={"repo": name, "gaps": hygiene_gaps},
                )
                queued.append(draft.to_dict())

        ran_at = _utc_now_iso(self.clock)
        budget = self.policy.budgets.usage_for(self.agent_id)
        state: TelemetryState = "reviewing" if queued else "done"
        return OperatorRunResult(
            agent_id=self.agent_id,
            telemetry_id=self.spec.telemetry_id,
            robot=self.spec.robot_name,
            status="completed",
            state=state,
            summary=f"Scanned {len(repos)} public repo(s); found {len(findings)} hygiene item(s), queued {len(queued)} proposal(s).",
            ran_at=ran_at,
            queued_approvals=queued,
            details={"repos_scanned": len(repos), "findings": findings},
            budget=budget,
        )


# ---------------------------------------------------------------------------
# 6. Sentinel
# ---------------------------------------------------------------------------


class SentinelAgent(BaseOperatorAgent):
    agent_id = "sentinel"

    def _run_job(self, fixture: Mapping[str, Any] | None) -> OperatorRunResult:
        data = dict(default_sentinel_fixture())
        if fixture:
            data.update(fixture)

        self._call_tool("mcp.security.privacy_scan", tokens=180)
        self._call_tool("mcp.budget.inspect", tokens=140)
        self._call_tool("mcp.policy.audit", tokens=140)

        alerts: list[dict[str, Any]] = []

        # 1. Privacy scan over candidate outbound texts (counts only, never raw secrets).
        scrubber = self.policy.scrubber
        candidates = list(data.get("candidate_outbound_texts", []))
        for idx, text in enumerate(candidates):
            findings = scrubber.scan_findings(str(text))
            if findings:
                alerts.append({
                    "severity": "critical",
                    "rule": "privacy_leak_detected",
                    "target": f"candidate_outbound_texts[{idx}]",
                    "categories": dict(findings),
                    "action": "blocked",
                })

        # 2. Budget-cap drift check.
        budget_summary = self.policy.budgets.summary()
        require_zero_cloud = bool(data.get("require_zero_cloud_cap", False))
        for aid, binfo in budget_summary["agents"].items():
            if binfo["exhausted"]:
                alerts.append({
                    "severity": "warning",
                    "rule": "budget_exhausted",
                    "agent_id": aid,
                    "detail": f"{aid} exhausted daily token/tool cap",
                    "action": "paused",
                })
            if require_zero_cloud and binfo["cloud_usd_cap"] > 0.0:
                alerts.append({
                    "severity": "critical",
                    "rule": "cloud_cap_drift",
                    "agent_id": aid,
                    "detail": f"{aid} cloud_usd_cap drifted above 0.0 ({binfo['cloud_usd_cap']})",
                    "action": "blocked",
                })

        # 3. Allowlist & NEVER_SENDS policy audit.
        for viol in self.policy.audit_allowlists():
            alerts.append({**viol, "action": "blocked"})

        blocked = any(a.get("severity") == "critical" for a in alerts)
        day = self.policy.budgets.day()
        report_lines = [
            f"# Sentinel Watchdog Report ({day})",
            "",
            f"- Candidate payloads scanned: {len(candidates)}",
            f"- Alerts raised: {len(alerts)}",
            f"- Gate verdict: {'BLOCKED' if blocked else 'PASS'}",
        ]
        for alert in alerts:
            report_lines.append(f"- [{alert.get('severity', 'info').upper()}] {alert.get('rule')}: {alert.get('action')}")

        self._call_tool("mcp.vault.write_alert", tokens=160)
        artifact = self._write_local_output(f"{day}-watchdog.md", "\n".join(report_lines) + "\n")

        ran_at = _utc_now_iso(self.clock)
        budget = self.policy.budgets.usage_for(self.agent_id)
        return OperatorRunResult(
            agent_id=self.agent_id,
            telemetry_id=self.spec.telemetry_id,
            robot=self.spec.robot_name,
            status="blocked" if blocked else "completed",
            state="paused" if blocked else "done",
            summary=(
                f"Sentinel BLOCKED execution with {len(alerts)} security/privacy alert(s)."
                if blocked
                else f"Sentinel watchdog PASS: {len(candidates)} payload(s) clean, 6 agent budgets & allowlists verified."
            ),
            ran_at=ran_at,
            artifacts=[artifact],
            alerts=alerts,
            details={"candidates_scanned": len(candidates), "alert_count": len(alerts), "blocked": blocked},
            budget=budget,
            blocked=blocked,
        )


# ---------------------------------------------------------------------------
# Workforce Coordinator
# ---------------------------------------------------------------------------


class OperatorWorkforce:
    """Owns all 6 Operator Agents, shared policy guard, budget tracker, Approval Tray, and telemetry."""

    def __init__(
        self,
        *,
        home_dir: Path,
        tz: str = "Europe/Dublin",
        clock: Callable[[], float] = time.time,
        specs: Mapping[str, AgentPolicySpec] | None = None,
    ) -> None:
        self.home_dir = Path(home_dir)
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.outputs_dir = self.home_dir / "operator_outputs"
        self.outputs_dir.mkdir(parents=True, exist_ok=True)
        self.clock = clock

        self.approval_tray = ApprovalTray(self.home_dir / APPROVAL_TRAY_DB, clock=clock)
        self.budgets = AgentBudgetTracker(
            self.home_dir / AGENT_BUDGET_DB,
            specs=specs or DEFAULT_OPERATOR_SPECS,
            tz=tz,
            clock=clock,
        )
        self.scrubber = OutboundPiiScrubber()
        self.policy = AgentPolicyGuard(
            budget_tracker=self.budgets,
            approval_tray=self.approval_tray,
            scrubber=self.scrubber,
        )
        self.agents: dict[str, BaseOperatorAgent] = {
            "career_scout": CareerScoutAgent(policy=self.policy, outputs_dir=self.outputs_dir, clock=clock),
            "radar_owl": RadarOwlAgent(policy=self.policy, outputs_dir=self.outputs_dir, clock=clock),
            "studio_cam": StudioCamAgent(policy=self.policy, outputs_dir=self.outputs_dir, clock=clock),
            "founder_board": FounderBoardAgent(policy=self.policy, outputs_dir=self.outputs_dir, clock=clock),
            "repo_gardener": RepoGardenerAgent(policy=self.policy, outputs_dir=self.outputs_dir, clock=clock),
            "sentinel": SentinelAgent(policy=self.policy, outputs_dir=self.outputs_dir, clock=clock),
        }

    def get_agent(self, agent_id: str) -> BaseOperatorAgent:
        canonical = normalize_agent_id(agent_id)
        return self.agents[canonical]

    def run_agent(
        self,
        agent_id: str,
        *,
        fixture: Mapping[str, Any] | None = None,
    ) -> OperatorRunResult:
        agent = self.get_agent(agent_id)
        return agent.run_morning_job(fixture=fixture)

    def run_all(
        self,
        *,
        fixtures: Mapping[str, Mapping[str, Any]] | None = None,
    ) -> dict[str, OperatorRunResult]:
        fx_map = fixtures or {}
        results: dict[str, OperatorRunResult] = {}
        for canonical in OPERATOR_AGENT_IDS:
            results[canonical] = self.run_agent(canonical, fixture=fx_map.get(canonical))
        return results

    def roster(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for canonical in OPERATOR_AGENT_IDS:
            agent = self.agents[canonical]
            spec = agent.spec
            usage = self.budgets.usage_for(canonical)
            out.append({
                "agent_id": spec.agent_id,
                "telemetry_id": spec.telemetry_id,
                "robot": spec.robot_name,
                "workforce": "operators",
                "role": spec.role,
                "schedule": spec.schedule,
                "never_sends": spec.never_sends,
                "allowed_mcp_tools": sorted(spec.allowed_mcp_tools),
                "state": agent.state,
                "last_run_at": agent.last_run_at,
                "pending_approvals": self.approval_tray.pending_count(canonical),
                "budget": usage,
            })
        return out

    def telemetry_snapshot(self, *, audience: Literal["public", "owner"] = "public") -> dict[str, Any]:
        """Emit a strictly valid ``sdt.agent-telemetry/1`` document.

        When ``audience == "public"``, ``task`` is ALWAYS ``None`` for every agent and zero
        private notes, drafts, or alerts are ever included (R16).
        """
        is_owner = audience == "owner"
        entries: list[dict[str, Any]] = []
        for canonical in OPERATOR_AGENT_IDS:
            agent = self.agents[canonical]
            spec = agent.spec
            usage = self.budgets.usage_for(canonical)
            state: TelemetryState = "paused" if usage["exhausted"] else agent.state
            entries.append({
                "id": spec.telemetry_id,
                "robot": spec.robot_name,
                "workforce": "operators",
                "state": state,
                "task": (agent.current_task[:160] if (is_owner and agent.current_task) else None),
                "parent": None,
                "fuel": {
                    "used": int(usage["tokens_used"]),
                    "budget": int(usage["daily_token_cap"]),
                },
                "harness_version": int(spec.harness_version),
            })
        return {
            "schema": TELEMETRY_SCHEMA_ID,
            "audience": "owner" if is_owner else "public",
            "updated_at": _utc_now_iso(self.clock),
            "agents": entries,
        }
