"""Per-agent daily budgets, strict MCP tool allowlist (F-44), and NEVER_SENDS guard (SDT-JRV-007).

Enforces:
- Per-agent daily hard caps on tokens, MCP tool calls, and cloud spend (default ``cloud_usd_cap = 0.0`` per Q10).
- Explicit MCP tool allowlist per operator agent: any unlisted tool raises ``ToolNotAllowedError``.
- Hard ``NEVER_SENDS`` external-action guard (AGENTS.md R16/R18/R22/R23): any attempt to send email,
  post to LinkedIn/YouTube/X, open a GitHub PR/comment, apply to a job, push, or publish without a
  verified ``owner_approved`` Approval Tray receipt raises ``ApprovalRequiredError`` and queues a
  pending draft in the Approval Tray instead.
- Outbound PII scrubbing before cloud tiers via ``OutboundPiiScrubber`` (F-86).
"""
from __future__ import annotations

import contextlib
import sqlite3
import time
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping
from zoneinfo import ZoneInfo

from .approval_tray import ApprovalItem, ApprovalTray, ApprovalTrayError
from .pii_scrubber import OutboundPiiScrubber, ScrubResult, is_cloud_tier

AGENT_BUDGET_DB = "agent_budgets.sqlite3"
DEFAULT_CLOUD_USD_CAP = 0.0

OPERATOR_AGENT_IDS: tuple[str, ...] = (
    "career_scout",
    "radar_owl",
    "studio_cam",
    "founder_board",
    "repo_gardener",
    "sentinel",
)

# Actions that reach external systems or third parties and ALWAYS require an owner-approved receipt.
EXTERNAL_SEND_ACTIONS: frozenset[str] = frozenset({
    "send_email",
    "email_send",
    "post_linkedin",
    "linkedin_post",
    "linkedin_message",
    "publish_youtube",
    "youtube_publish",
    "post_x",
    "x_post",
    "tweet",
    "github_pr",
    "github_create_pr",
    "github_comment",
    "github_create_issue",
    "github_push",
    "job_apply",
    "send_outreach",
    "publish_video",
    "publish_post",
    "external_webhook",
    "deploy_public",
})

_EXTERNAL_ACTION_PREFIXES: tuple[str, ...] = (
    "send_",
    "post_",
    "publish_",
    "deploy_",
    "push_",
    "apply_",
)

# Tool name patterns that are strictly forbidden in any operator agent's live MCP allowlist.
FORBIDDEN_LIVE_SEND_TOOL_FRAGMENTS: tuple[str, ...] = (
    "send_email",
    "post_linkedin",
    "publish_youtube",
    "post_x",
    "github_push",
    "github_merge",
    "auto_apply",
    "deploy_prod",
)


class AgentPolicyError(Exception):
    """Base error for Operator Agent policy, budget, and safety guard violations."""


class UnknownOperatorError(AgentPolicyError):
    """Raised when an operator agent ID is not one of the 6 registered operator agents."""


class ToolNotAllowedError(AgentPolicyError):
    """Raised when an operator agent attempts to invoke an MCP tool outside its allowlist (F-44)."""


class AgentBudgetExceededError(AgentPolicyError):
    """Raised when an operator agent would exceed its daily token, tool-call, or cloud USD cap."""


class ApprovalRequiredError(AgentPolicyError):
    """Raised by the NEVER_SENDS guard when an external action lacks an owner-approved receipt."""

    def __init__(
        self,
        message: str,
        *,
        agent_id: str,
        action_type: str,
        draft: ApprovalItem | None = None,
    ) -> None:
        super().__init__(message)
        self.agent_id = agent_id
        self.action_type = action_type
        self.draft = draft
        self.draft_id = draft.id if draft is not None else None


@dataclass(frozen=True)
class AgentPolicySpec:
    """Static policy contract for one Operator Agent."""

    agent_id: str
    telemetry_id: str
    robot_name: str
    role: str
    schedule: str
    allowed_mcp_tools: frozenset[str]
    daily_token_cap: int
    daily_tool_call_cap: int
    cloud_usd_cap: float = DEFAULT_CLOUD_USD_CAP
    never_sends: bool = True
    harness_version: int = 1


DEFAULT_OPERATOR_SPECS: Mapping[str, AgentPolicySpec] = {
    "career_scout": AgentPolicySpec(
        agent_id="career_scout",
        telemetry_id="career-scout",
        robot_name="Career-Scout",
        role="FDE/AI-Engineer job & fit scout; drafts outreach/prep into Approval Tray, never auto-applies/sends.",
        schedule="07:00 Europe/Dublin",
        allowed_mcp_tools=frozenset({
            "mcp.profile.read_public",
            "mcp.jobs.read_listings",
            "mcp.vault.read_career",
            "mcp.approval.queue_draft",
        }),
        daily_token_cap=40_000,
        daily_tool_call_cap=40,
        cloud_usd_cap=DEFAULT_CLOUD_USD_CAP,
    ),
    "radar_owl": AgentPolicySpec(
        agent_id="radar_owl",
        telemetry_id="radar-owl",
        robot_name="Radar-Owl",
        role="Last-30-days AI research & ecosystem digest compiled into a local vault brief.",
        schedule="06:30 Europe/Dublin",
        allowed_mcp_tools=frozenset({
            "mcp.research.fetch_feed",
            "mcp.github.read_forks",
            "mcp.vault.write_brief",
        }),
        daily_token_cap=50_000,
        daily_tool_call_cap=50,
        cloud_usd_cap=DEFAULT_CLOUD_USD_CAP,
    ),
    "studio_cam": AgentPolicySpec(
        agent_id="studio_cam",
        telemetry_id="studio-cam",
        robot_name="Studio-Cam",
        role="Brag Studio candidate finder; queues non-fork public repo video drafts in Approval Tray.",
        schedule="Sunday 18:00 Europe/Dublin + on milestone",
        allowed_mcp_tools=frozenset({
            "mcp.github.read_public_repos",
            "mcp.brag.score_candidates",
            "mcp.vault.read_milestones",
            "mcp.approval.queue_draft",
        }),
        daily_token_cap=35_000,
        daily_tool_call_cap=30,
        cloud_usd_cap=DEFAULT_CLOUD_USD_CAP,
    ),
    "founder_board": AgentPolicySpec(
        agent_id="founder_board",
        telemetry_id="founder-board",
        robot_name="Founder Board",
        role="Three-pillar strategic memo & weekly OKR board review written to local vault memo.",
        schedule="Monday 08:30 Europe/Dublin",
        allowed_mcp_tools=frozenset({
            "mcp.goals.read_okrs",
            "mcp.ledger.read_summary",
            "mcp.vault.write_memo",
        }),
        daily_token_cap=35_000,
        daily_tool_call_cap=30,
        cloud_usd_cap=DEFAULT_CLOUD_USD_CAP,
    ),
    "repo_gardener": AgentPolicySpec(
        agent_id="repo_gardener",
        telemetry_id="repo-gardener",
        robot_name="Repo-Gardener",
        role="Stale-PR, dependency, README & test-hygiene scanner; drafts issue/PR proposals in Approval Tray.",
        schedule="Every 6 hours",
        allowed_mcp_tools=frozenset({
            "mcp.github.read_public_repos",
            "mcp.github.read_prs",
            "mcp.repo.scan_hygiene",
            "mcp.approval.queue_draft",
        }),
        daily_token_cap=45_000,
        daily_tool_call_cap=60,
        cloud_usd_cap=DEFAULT_CLOUD_USD_CAP,
    ),
    "sentinel": AgentPolicySpec(
        agent_id="sentinel",
        telemetry_id="sentinel",
        robot_name="Sentinel",
        role="Privacy-scan, budget-cap, and security drift watchdog; raises alerts & blocks violations.",
        schedule="Hourly + pre-publish gate",
        allowed_mcp_tools=frozenset({
            "mcp.security.privacy_scan",
            "mcp.budget.inspect",
            "mcp.policy.audit",
            "mcp.vault.write_alert",
        }),
        daily_token_cap=25_000,
        daily_tool_call_cap=80,
        cloud_usd_cap=DEFAULT_CLOUD_USD_CAP,
    ),
}

_ALIAS_TO_CANONICAL: dict[str, str] = {}
for _aid, _spec in DEFAULT_OPERATOR_SPECS.items():
    _ALIAS_TO_CANONICAL[_aid] = _aid
    _ALIAS_TO_CANONICAL[_spec.telemetry_id] = _aid


def normalize_agent_id(raw: str) -> str:
    """Resolve snake_case or kebab-case operator IDs to canonical snake_case ID."""
    key = (raw or "").strip().lower()
    canonical = _ALIAS_TO_CANONICAL.get(key)
    if canonical is None:
        known = ", ".join(OPERATOR_AGENT_IDS)
        raise UnknownOperatorError(f"unknown operator agent {raw!r}; expected one of: {known}")
    return canonical


def is_external_send_action(action_type: str) -> bool:
    """True when ``action_type`` communicates externally or mutates remote public state."""
    norm = (action_type or "").strip().lower()
    if not norm:
        return True  # fail closed on empty action names
    if norm in EXTERNAL_SEND_ACTIONS:
        return True
    if norm.startswith(_EXTERNAL_ACTION_PREFIXES):
        return True
    if "external_send" in norm:
        return True
    return False


class AgentBudgetTracker:
    """SQLite-backed per-agent daily budget tracker (tokens, tool calls, cloud USD)."""

    def __init__(
        self,
        path: Path,
        *,
        specs: Mapping[str, AgentPolicySpec] | None = None,
        tz: str = "Europe/Dublin",
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._specs: dict[str, AgentPolicySpec] = dict(specs or DEFAULT_OPERATOR_SPECS)
        self.tz = ZoneInfo(tz)
        self.tz_name = tz
        self.clock = clock
        with self._db() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    day TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    tokens INTEGER NOT NULL DEFAULT 0,
                    tool_calls INTEGER NOT NULL DEFAULT 0,
                    cloud_usd REAL NOT NULL DEFAULT 0.0,
                    note TEXT NOT NULL DEFAULT '',
                    ts REAL NOT NULL
                )
                """
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_agent_usage_day_agent ON agent_usage (day, agent_id)")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.execute("PRAGMA busy_timeout = 30000")
        return db

    @contextlib.contextmanager
    def _db(self):
        db = self._connect()
        try:
            yield db
        finally:
            db.close()

    def day(self) -> str:
        return datetime.fromtimestamp(self.clock(), self.tz).date().isoformat()

    def spec_for(self, agent_id: str) -> AgentPolicySpec:
        canonical = normalize_agent_id(agent_id)
        return self._specs[canonical]

    def set_limits(
        self,
        agent_id: str,
        *,
        daily_token_cap: int | None = None,
        daily_tool_call_cap: int | None = None,
        cloud_usd_cap: float | None = None,
    ) -> AgentPolicySpec:
        """Override caps for an operator agent (used by owner settings and tests)."""
        canonical = normalize_agent_id(agent_id)
        cur = self._specs[canonical]
        new_tok = cur.daily_token_cap if daily_token_cap is None else int(daily_token_cap)
        new_calls = cur.daily_tool_call_cap if daily_tool_call_cap is None else int(daily_tool_call_cap)
        new_usd = cur.cloud_usd_cap if cloud_usd_cap is None else float(cloud_usd_cap)
        if new_tok < 0 or new_calls < 0 or new_usd < 0:
            raise AgentPolicyError("budget caps cannot be negative")
        updated = replace(
            cur,
            daily_token_cap=new_tok,
            daily_tool_call_cap=new_calls,
            cloud_usd_cap=new_usd,
        )
        self._specs[canonical] = updated
        return updated

    @staticmethod
    def _totals(db: sqlite3.Connection, day: str, agent_id: str) -> tuple[int, int, float]:
        row = db.execute(
            """
            SELECT COALESCE(SUM(tokens), 0), COALESCE(SUM(tool_calls), 0), COALESCE(SUM(cloud_usd), 0.0)
            FROM agent_usage
            WHERE day = ? AND agent_id = ?
            """,
            (day, agent_id),
        ).fetchone()
        return int(row[0]), int(row[1]), float(row[2])

    def check_and_record(
        self,
        agent_id: str,
        *,
        tokens: int = 0,
        tool_calls: int = 0,
        cloud_usd: float = 0.0,
        note: str = "",
    ) -> dict[str, Any]:
        """Atomically verify all three daily caps for ``agent_id`` and record the usage."""
        canonical = normalize_agent_id(agent_id)
        spec = self._specs[canonical]
        tok = int(tokens)
        calls = int(tool_calls)
        usd = float(cloud_usd)
        if tok < 0 or calls < 0 or usd < 0:
            raise AgentPolicyError("usage increments cannot be negative")

        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            today = self.day()
            used_tok, used_calls, used_usd = self._totals(db, today, canonical)

            if used_tok + tok > spec.daily_token_cap:
                db.execute("ROLLBACK")
                raise AgentBudgetExceededError(
                    f"agent {canonical!r} token budget exhausted: used={used_tok} + requested={tok} > cap={spec.daily_token_cap}"
                )
            if used_calls + calls > spec.daily_tool_call_cap:
                db.execute("ROLLBACK")
                raise AgentBudgetExceededError(
                    f"agent {canonical!r} tool-call budget exhausted: used={used_calls} + requested={calls} > cap={spec.daily_tool_call_cap}"
                )
            if usd > 0 and (spec.cloud_usd_cap <= 0.0 or used_usd + usd > spec.cloud_usd_cap + 1e-12):
                db.execute("ROLLBACK")
                raise AgentBudgetExceededError(
                    f"agent {canonical!r} cloud USD budget exceeded: used={used_usd:.4f} + requested={usd:.4f} > cap={spec.cloud_usd_cap:.4f} (Q10 default is 0.0)"
                )

            db.execute(
                """
                INSERT INTO agent_usage (day, agent_id, tokens, tool_calls, cloud_usd, note, ts)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (today, canonical, tok, calls, usd, note[:160], self.clock()),
            )
            db.execute("COMMIT")
            new_tok, new_calls, new_usd = used_tok + tok, used_calls + calls, used_usd + usd
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

        return self._format_usage(spec, today, new_tok, new_calls, new_usd)

    @staticmethod
    def _format_usage(
        spec: AgentPolicySpec,
        day: str,
        used_tok: int,
        used_calls: int,
        used_usd: float,
    ) -> dict[str, Any]:
        tok_rem = max(0, spec.daily_token_cap - used_tok)
        calls_rem = max(0, spec.daily_tool_call_cap - used_calls)
        usd_rem = max(0.0, spec.cloud_usd_cap - used_usd)
        exhausted = (used_tok >= spec.daily_token_cap) or (used_calls >= spec.daily_tool_call_cap)
        return {
            "agent_id": spec.agent_id,
            "telemetry_id": spec.telemetry_id,
            "robot": spec.robot_name,
            "day": day,
            "tokens_used": used_tok,
            "daily_token_cap": spec.daily_token_cap,
            "tokens_remaining": tok_rem,
            "tool_calls_used": used_calls,
            "daily_tool_call_cap": spec.daily_tool_call_cap,
            "tool_calls_remaining": calls_rem,
            "cloud_usd_used": round(used_usd, 6),
            "cloud_usd_cap": round(spec.cloud_usd_cap, 6),
            "cloud_usd_remaining": round(usd_rem, 6),
            "exhausted": exhausted,
        }

    def usage_for(self, agent_id: str) -> dict[str, Any]:
        canonical = normalize_agent_id(agent_id)
        spec = self._specs[canonical]
        today = self.day()
        with self._db() as db:
            used_tok, used_calls, used_usd = self._totals(db, today, canonical)
        return self._format_usage(spec, today, used_tok, used_calls, used_usd)

    def summary(self) -> dict[str, Any]:
        today = self.day()
        agents_out: dict[str, dict[str, Any]] = {}
        with self._db() as db:
            for canonical in OPERATOR_AGENT_IDS:
                spec = self._specs[canonical]
                used_tok, used_calls, used_usd = self._totals(db, today, canonical)
                agents_out[canonical] = self._format_usage(spec, today, used_tok, used_calls, used_usd)
        return {
            "day": today,
            "timezone": self.tz_name,
            "default_cloud_usd_cap": DEFAULT_CLOUD_USD_CAP,
            "agents": agents_out,
        }


class AgentPolicyGuard:
    """Central policy gate enforcing F-44 MCP allowlists, daily budgets, F-86 PII scrubbing, and NEVER_SENDS."""

    def __init__(
        self,
        *,
        budget_tracker: AgentBudgetTracker,
        approval_tray: ApprovalTray,
        scrubber: OutboundPiiScrubber | None = None,
    ) -> None:
        self.budgets = budget_tracker
        self.approval_tray = approval_tray
        self.scrubber = scrubber or OutboundPiiScrubber()

    def spec_for(self, agent_id: str) -> AgentPolicySpec:
        return self.budgets.spec_for(agent_id)

    def is_tool_allowed(self, agent_id: str, tool_name: str) -> bool:
        spec = self.spec_for(agent_id)
        return tool_name in spec.allowed_mcp_tools

    def authorize_mcp_tool(
        self,
        agent_id: str,
        tool_name: str,
        *,
        tokens: int = 0,
        cloud_usd: float = 0.0,
    ) -> dict[str, Any]:
        """Verify ``tool_name`` is explicitly allowlisted for ``agent_id`` (F-44) and debit daily budget."""
        canonical = normalize_agent_id(agent_id)
        spec = self.spec_for(canonical)
        if not isinstance(tool_name, str) or tool_name not in spec.allowed_mcp_tools:
            raise ToolNotAllowedError(
                f"MCP tool {tool_name!r} is NOT allowlisted for operator {canonical!r} "
                f"(allowed: {sorted(spec.allowed_mcp_tools)})"
            )
        return self.budgets.check_and_record(
            canonical,
            tokens=tokens,
            tool_calls=1,
            cloud_usd=cloud_usd,
            note=f"tool:{tool_name}",
        )

    def guard_external_action(
        self,
        *,
        agent_id: str,
        action_type: str,
        title: str,
        preview: str,
        payload: Mapping[str, Any],
        owner_approved_receipt_id: str | None = None,
    ) -> ApprovalItem:
        """Enforce the hard NEVER_SENDS rule (R16/R18/R22/R23).

        Any external send/post/publish/apply/PR/comment without a verified ``owner_approved``
        Approval Tray receipt is strictly BLOCKED: a pending draft is queued in the Approval Tray
        and ``ApprovalRequiredError`` is raised.
        """
        canonical = normalize_agent_id(agent_id)
        spec = self.spec_for(canonical)
        action_norm = (action_type or "").strip().lower()

        if spec.never_sends or is_external_send_action(action_norm):
            if owner_approved_receipt_id:
                try:
                    return self.approval_tray.verify_approved_receipt(
                        owner_approved_receipt_id,
                        agent_id=canonical,
                        action_type=action_norm,
                    )
                except ApprovalTrayError as exc:
                    draft = self.approval_tray.queue_draft(
                        agent_id=canonical,
                        action_type=action_norm,
                        title=title,
                        preview=preview,
                        payload=payload,
                    )
                    raise ApprovalRequiredError(
                        f"NEVER_SENDS blocked {action_norm!r} for {canonical!r}: invalid approval receipt ({exc}); "
                        f"queued pending draft {draft.id!r}",
                        agent_id=canonical,
                        action_type=action_norm,
                        draft=draft,
                    ) from None

            draft = self.approval_tray.queue_draft(
                agent_id=canonical,
                action_type=action_norm,
                title=title,
                preview=preview,
                payload=payload,
            )
            raise ApprovalRequiredError(
                f"NEVER_SENDS blocked external action {action_norm!r} for {canonical!r}: "
                f"explicit owner approval required; queued pending draft {draft.id!r}",
                agent_id=canonical,
                action_type=action_norm,
                draft=draft,
            )

        raise ApprovalRequiredError(
            f"unrecognized external action {action_norm!r} refused for {canonical!r}",
            agent_id=canonical,
            action_type=action_norm,
        )

    def prepare_outbound_for_cloud(
        self,
        agent_id: str,
        text: str,
        *,
        tier: str = "cloud_api",
        estimated_tokens: int = 0,
        estimated_usd: float = 0.0,
    ) -> ScrubResult:
        """Enforce agent budget (including cloud_usd_cap) and scrub PII/secrets before cloud tiers (F-86)."""
        canonical = normalize_agent_id(agent_id)
        if is_cloud_tier(tier) and estimated_usd > 0.0:
            self.budgets.check_and_record(
                canonical,
                tokens=estimated_tokens,
                tool_calls=0,
                cloud_usd=estimated_usd,
                note=f"cloud:{tier}",
            )
        elif estimated_tokens > 0:
            self.budgets.check_and_record(
                canonical,
                tokens=estimated_tokens,
                tool_calls=0,
                cloud_usd=0.0,
                note=f"tier:{tier}",
            )
        return self.scrubber.prepare_for_cloud(text, tier=tier)

    def audit_allowlists(self) -> list[dict[str, Any]]:
        """Inspect every operator policy spec for NEVER_SENDS compliance and forbidden live-send tools."""
        violations: list[dict[str, Any]] = []
        for canonical in OPERATOR_AGENT_IDS:
            spec = self.spec_for(canonical)
            if not spec.never_sends:
                violations.append({
                    "agent_id": canonical,
                    "severity": "critical",
                    "rule": "never_sends_disabled",
                    "detail": f"operator {canonical!r} has never_sends=False",
                })
            for tool in sorted(spec.allowed_mcp_tools):
                lower = tool.lower()
                for frag in FORBIDDEN_LIVE_SEND_TOOL_FRAGMENTS:
                    if frag in lower:
                        violations.append({
                            "agent_id": canonical,
                            "severity": "critical",
                            "rule": "forbidden_live_send_tool",
                            "detail": f"operator {canonical!r} allowlists forbidden live-send tool {tool!r}",
                        })
        return violations
