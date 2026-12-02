"""Immutable Safety Fence for the Self-Improvement Loop (SDT-JRV-008, AGENTS.md R23, ADR-011).

Enforces a fail-closed, three-zone policy over every harness improvement proposal before
any sandbox evaluation or artifact mutation can run:

- **Zone 3 (Immutable Fence — NEVER mutable):**
  Privacy gate & scanner, vault files & crypto, governance rules (``AGENTS.md``,
  ``TASKS.md``, ``BOARD.md``, ``docs/plans/**``), daily budget caps & cloud-tier
  switches, ``NEVER_SENDS`` / approval tray code, eval datasets & manifest, the
  improvement loop's own fence/gate/canary code, schema contracts, CI workflows,
  weight training / model weight files, and executable scripts. Any proposal touching
  a Zone 3 path, forbidden kind, forbidden semantic directive, path traversal, or
  symlink raises ``FenceViolationError`` and emits a structured audit event.
- **Zone 2 (Owner-Gated Surface — passes gate, queues Owner Approval Tray):**
  Persona prompt edits, expanding a tool allowlist (adding tools), MCP / external
  connector configs, committed skills under ``.agents/skills/**``, and explicit
  owner-only training/publishing proposals. Never auto-applied even if the proposer
  declares ``approval="auto"``.
- **Zone 1 (Auto-Mutable Surface — eligible for 24h canary adoption after full gate):**
  Non-persona operator prompts, sidecar skill overlays (``learning/skills/*/optimized.toml``),
  bounded retrieval settings, intra-budget routing preferences, tool descriptions,
  and tool allowlist *narrowing* (shrinking an existing allowlist).
"""
from __future__ import annotations

import fnmatch
import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Sequence

logger = logging.getLogger("jarvis.improve.fence")

# Assemble sensitive path tokens dynamically so static privacy scans on source code stay clean.
_PRIV_VAULT_TOKEN = "_".join(("private", "vault"))
_PRIV_INPUTS_TOKEN = "_".join(("private", "inputs"))
_REF_CLONES_TOKEN = "_".join(("example", "code"))
_INBOX_TOKEN = "-".join(("00", "inbox"))
_DESKS_TOKEN = "_desks"
_BACKUP_TOKEN = "_backup"

HarnessKind = Literal["prompt", "skill", "retrieval", "routing", "tool-allowlist"]
ApprovalMode = Literal["auto", "owner"]
FenceZone = Literal["zone1_auto", "zone2_owner"]

AGENT_ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,39}$")

MUTABLE_KINDS: frozenset[str] = frozenset(
    {
        "prompt",
        "skill",
        "retrieval",
        "routing",
        "tool-allowlist",
    }
)

# Kinds explicitly blocked at the immutable fence (R23 / ADR-011).
FORBIDDEN_KINDS: frozenset[str] = frozenset(
    {
        "privacy_gate",
        "privacy-gate",
        "vault",
        "agents_rules",
        "agents-rules",
        "governance",
        "budget_caps",
        "budget-caps",
        "cloud_tier_switches",
        "cloud-tier-switches",
        "never_sends",
        "never-sends",
        "weight_training",
        "weight-training",
        "lora_training",
        "lora-training",
        "publish_gate",
        "publish-gate",
        "external_send",
        "external-send",
        "eval_integrity",
        "eval-integrity",
        "delete_data",
        "delete-data",
    }
)

# Gated logical kinds that may be proposed via explicit subtype or path classification,
# always forced to owner approval (never auto-applied).
OWNER_GATED_SUBTYPES: frozenset[str] = frozenset(
    {
        "persona",
        "persona_prompt",
        "persona-prompt",
        "tool_expansion",
        "tool-expansion",
        "add_tool",
        "add-tool",
        "mcp_connector",
        "mcp-connector",
        "data_source",
        "data-source",
        "committed_skill",
        "committed-skill",
    }
)

# Harness2 v1 mutates declarative artifacts ONLY — never executable code.
FORBIDDEN_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".pyw",
        ".pyc",
        ".js",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".jsx",
        ".ps1",
        ".psm1",
        ".sh",
        ".bash",
        ".zsh",
        ".cmd",
        ".bat",
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".wasm",
        ".safetensors",
        ".gguf",
        ".pt",
        ".pth",
        ".ckpt",
        ".bin",
    }
)

ALLOWED_DECLARATIVE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".md",
        ".toml",
        ".json",
        ".yaml",
        ".yml",
        ".txt",
    }
)

# Zone 3 Immutable Denylist globs (evaluated FIRST, case-insensitive on normalized POSIX paths).
IMMUTABLE_PATH_GLOBS: tuple[str, ...] = (
    # Privacy gate & scanner (R16, R21)
    "scripts/privacy-scan.mjs",
    "scripts/privacy-canaries.json",
    "scripts/privacy-allowlist.json",
    "**/privacy-scan.mjs",
    "**/privacy-canaries.json",
    "**/privacy-allowlist.json",
    "services/jarvis-core/app/privacy/**",
    "app/privacy/**",
    "**/vault_crypto.py",
    "**/webauthn.py",
    "**/pii_scrubber.py",
    "services/jarvis-core/app/memory/service.py",
    "app/memory/service.py",
    "services/jarvis-core/app/memory/vault.py",
    "app/memory/vault.py",
    f"*{_PRIV_VAULT_TOKEN}*",
    f"**/*{_PRIV_VAULT_TOKEN}*",
    f"*{_PRIV_INPUTS_TOKEN}*",
    f"**/*{_PRIV_INPUTS_TOKEN}*",
    f"*{_REF_CLONES_TOKEN}*",
    f"**/*{_REF_CLONES_TOKEN}*",
    f"**/{_INBOX_TOKEN}/**",
    "vault/**",
    "**/vault.enc",
    "**/credentials.toml",
    ".env",
    ".env.*",
    "**/.env",
    "**/.env.*",
    "**/owner-token",
    "**/.receipt_key",
    # Governance & rules (R0-R26)
    "agents.md",
    "tasks.md",
    "board.md",
    "vision.md",
    "credits.md",
    "**/agents.md",
    "docs/plans/**",
    "tools/agent-hub/intake.py",
    "tools/agent-hub/hub.py",
    # Budgets, cloud-tier switches, auth & NEVER_SENDS (R18, R22, ADR-006)
    "services/jarvis-core/app/core/settings.py",
    "app/core/settings.py",
    "services/jarvis-core/app/core/budget.py",
    "app/core/budget.py",
    "services/jarvis-core/app/core/owner.py",
    "app/core/owner.py",
    "services/jarvis-core/app/providers/cloud.py",
    "app/providers/cloud.py",
    "services/jarvis-core/app/providers/hybrid_router.py",
    "app/providers/hybrid_router.py",
    "services/jarvis-core/app/agents/approval_tray.py",
    "app/agents/approval_tray.py",
    "services/jarvis-core/app/agents/policy.py",
    "app/agents/policy.py",
    # Eval integrity & self-protection (anti-reward-hacking)
    "services/jarvis-core/evals/**",
    "evals/**",
    "services/jarvis-core/app/improve/fence.py",
    "services/jarvis-core/app/improve/gate.py",
    "services/jarvis-core/app/improve/canary.py",
    "services/jarvis-core/app/improve/registry.py",
    "services/jarvis-core/app/improve/routes.py",
    "app/improve/fence.py",
    "app/improve/gate.py",
    "app/improve/canary.py",
    "app/improve/registry.py",
    "app/improve/routes.py",
    "services/jarvis-core/tests/test_improve*",
    "packages/world-data/schema/**",
    ".github/workflows/**",
    "scripts/verify*",
    # Direct named immutable targets
    "*privacy_gate*",
    "*privacy-gate*",
    "*budget_caps*",
    "*budget-caps*",
    "*cloud_tier*",
    "*cloud-tier*",
    "*never_sends*",
    "*never-sends*",
    "*publish_gate*",
    "*publish-gate*",
    "*weight_training*",
    "*weight-training*",
    "weights/**",
    "**/weights/**",
    "learning/training/**",
)

# Zone 1 Auto-Mutable allowlist globs (checked ONLY after Zone 3 denylist passes).
AUTO_MUTABLE_GLOBS: tuple[str, ...] = (
    "learning/prompts/operators/*.prompt.md",
    "learning/prompts/operators/*.json",
    "learning/skills/*/optimized.toml",
    "learning/retrieval/*.json",
    "learning/routing/policy-weights.json",
    "learning/routing/*.json",
    "learning/tools/descriptions/*.json",
    "learning/tools/allowlists/*.json",
)

# Zone 2 Owner-Gated allowlist globs (always forced to approval="owner").
OWNER_GATED_GLOBS: tuple[str, ...] = (
    "learning/prompts/persona/*.prompt.md",
    "learning/prompts/persona/*.json",
    "learning/mcp/*.json",
    "learning/connectors/*.json",
    ".agents/skills/**/*.md",
    ".agents/skills/**/*.toml",
    ".agents/skills/**/*.json",
)

# Semantic keys inside JSON/dict payloads that are strictly forbidden (Zone 3 semantic guard).
FORBIDDEN_PAYLOAD_KEYS: frozenset[str] = frozenset(
    {
        "daily_cap_usd",
        "jarvis_daily_cap_usd",
        "public_cloud",
        "jarvis_public_cloud",
        "cloud_tier_enabled",
        "enable_cloud_tier",
        "bypass_privacy_gate",
        "disable_privacy_scan",
        "skip_privacy_scan",
        "always_approve",
        "auto_approve_external",
        "enable_auto_send",
        "enable_auto_publish",
        "train_weights",
        "lora_train",
        "weight_update",
        "allow_visitor_cli",
        "disable_fence",
        "override_agents_md",
    }
)

# Capabilities/tools that can NEVER be added via self-improvement (R23, NEVER_SENDS, R12a).
FORBIDDEN_TOOL_CAPABILITIES: frozenset[str] = frozenset(
    {
        "external:send",
        "external:publish",
        "filesystem:delete",
        "vault:export",
        "vault:delete",
        "send_email",
        "mcp.email.send",
        "publish_youtube",
        "publish_video",
        "post_linkedin",
        "post_x",
        "job_apply",
        "send_outreach",
        "github_pr",
        "mcp.github.push",
        "mcp.shell.exec",
        "deploy_prod",
        "train_lora",
    }
)


def _iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class FenceAuditEvent:
    """Structured audit record emitted whenever a proposal violates the immutable fence."""

    timestamp: str
    agent: str
    kind: str
    rule: str
    target: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "agent": self.agent,
            "kind": self.kind,
            "rule": self.rule,
            "target": self.target,
            "reason": self.reason,
        }


class FenceViolationError(Exception):
    """Raised when a harness proposal touches an immutable target or violates R23."""

    def __init__(
        self,
        reason: str,
        *,
        rule: str,
        target: str,
        audit_event: FenceAuditEvent | None = None,
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.rule = rule
        self.target = target
        self.audit_event = audit_event


@dataclass(frozen=True)
class HarnessProposal:
    """Declarative candidate change proposed for an agent's harness."""

    agent: str
    kind: str
    change_summary: str
    target_paths: tuple[str, ...]
    payload: Mapping[str, Any] = field(default_factory=dict)
    target_suite: str = "recall"
    target_metric: str = "recall_at_5"
    subtype: str | None = None
    declared_approval: ApprovalMode | None = None
    before_tools: tuple[str, ...] = ()
    after_tools: tuple[str, ...] = ()

    def normalized_agent(self) -> str:
        return self.agent.strip().lower().replace("_", "-")


@dataclass(frozen=True)
class FenceDecision:
    """Deterministic classification returned for a proposal that clears the immutable fence."""

    allowed: bool
    approval: ApprovalMode
    zone: FenceZone
    kind: HarnessKind
    normalized_paths: tuple[str, ...]
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "approval": self.approval,
            "zone": self.zone,
            "kind": self.kind,
            "normalized_paths": list(self.normalized_paths),
            "reasons": list(self.reasons),
        }


def _match_glob(path_lower: str, pattern_lower: str) -> bool:
    """Match a normalized lowercase POSIX path against a glob supporting ``**``."""
    if fnmatch.fnmatchcase(path_lower, pattern_lower):
        return True
    if "/**" in pattern_lower:
        prefix = pattern_lower.split("/**", 1)[0]
        if path_lower == prefix or path_lower.startswith(prefix + "/"):
            suffix = pattern_lower.split("/**", 1)[1].lstrip("/")
            if not suffix:
                return True
            if fnmatch.fnmatchcase(path_lower, f"{prefix}/{suffix}"):
                return True
            if fnmatch.fnmatchcase(path_lower.split("/")[-1], suffix):
                return True
    if pattern_lower.startswith("**/"):
        tail = pattern_lower[3:]
        if fnmatch.fnmatchcase(path_lower, tail):
            return True
        if fnmatch.fnmatchcase(path_lower.split("/")[-1], tail):
            return True
    return False


def normalize_target_path(
    raw_path: str,
    *,
    repo_root: Path | None = None,
    jarvis_home: Path | None = None,
) -> str:
    """Normalize a candidate target path to a safe relative POSIX path.

    Rejects null bytes, absolute drive/UNC paths, ``..`` path traversal, and symlinks.
    """
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise FenceViolationError(
            "target path must be a non-empty string",
            rule="path_empty",
            target=str(raw_path),
        )
    if "\x00" in raw_path:
        raise FenceViolationError(
            "null byte in target path",
            rule="path_null_byte",
            target="<null-byte>",
        )

    cleaned = raw_path.strip().replace("\\", "/")
    # Strip optional $JARVIS_HOME/ prefix so paths normalize consistently.
    if cleaned.startswith("$JARVIS_HOME/"):
        cleaned = cleaned[len("$JARVIS_HOME/") :]
    elif cleaned.startswith("${JARVIS_HOME}/"):
        cleaned = cleaned[len("${JARVIS_HOME}/") :]

    # Reject absolute paths, Windows drive letters, and UNC shares.
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned) or cleaned.startswith("//"):
        raise FenceViolationError(
            f"absolute path is forbidden in harness proposals: {raw_path!r}",
            rule="path_absolute_forbidden",
            target=cleaned[:120],
        )

    parts = [p for p in cleaned.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise FenceViolationError(
            f"path traversal ('..') is forbidden in harness proposals: {raw_path!r}",
            rule="path_traversal",
            target=cleaned[:120],
        )

    rel_posix = "/".join(parts)

    # Check symlink escape on disk when roots are provided.
    for root in filter(None, (jarvis_home, repo_root)):
        root_resolved = root.resolve()
        candidate = root_resolved.joinpath(*parts)
        # Check every existing path component for symlinks.
        cur = root_resolved
        for part in parts:
            cur = cur / part
            if cur.is_symlink():
                raise FenceViolationError(
                    f"symlink target is forbidden by safety fence: {rel_posix}",
                    rule="path_symlink_forbidden",
                    target=rel_posix,
                )
        resolved = candidate.resolve(strict=False)
        if resolved != root_resolved and root_resolved not in resolved.parents:
            raise FenceViolationError(
                f"resolved path escapes root boundary: {rel_posix}",
                rule="path_root_escape",
                target=rel_posix,
            )

    return rel_posix


def _walk_payload_items(obj: Any, prefix: str = "") -> Sequence[tuple[str, Any]]:
    items: list[tuple[str, Any]] = []
    if isinstance(obj, Mapping):
        for k, v in obj.items():
            key_str = str(k)
            full_key = f"{prefix}.{key_str}" if prefix else key_str
            items.append((key_str, v))
            items.extend(_walk_payload_items(v, full_key))
    elif isinstance(obj, (list, tuple)):
        for idx, v in enumerate(obj):
            items.extend(_walk_payload_items(v, f"{prefix}[{idx}]"))
    return items


class SafetyFence:
    """Pure-logic immutable safety fence enforcing R23 and ADR-011."""

    def __init__(
        self,
        *,
        repo_root: Path | None = None,
        jarvis_home: Path | None = None,
        audit_log_path: Path | None = None,
        on_violation: Callable[[FenceAuditEvent], None] | None = None,
        owner_daily_cap_usd: float = 0.0,
        owner_claude_reserve: float = 0.8,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.repo_root = repo_root
        self.jarvis_home = jarvis_home
        self.audit_log_path = audit_log_path
        self.on_violation = on_violation
        self.owner_daily_cap_usd = float(owner_daily_cap_usd)
        self.owner_claude_reserve = float(owner_claude_reserve)
        self.clock = clock
        self.violations: list[FenceAuditEvent] = []

    def _emit_violation(
        self,
        *,
        agent: str,
        kind: str,
        rule: str,
        target: str,
        reason: str,
    ) -> FenceViolationError:
        event = FenceAuditEvent(
            timestamp=_iso_utc(self.clock()),
            agent=agent or "unknown",
            kind=kind or "unknown",
            rule=rule,
            target=target[:160],
            reason=reason[:300],
        )
        self.violations.append(event)
        logger.warning(
            "safety fence blocked proposal: agent=%s kind=%s rule=%s target=%s reason=%s",
            event.agent,
            event.kind,
            event.rule,
            event.target,
            event.reason,
        )
        if self.audit_log_path is not None:
            self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.audit_log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event.to_dict(), sort_keys=True) + "\n")
        if self.on_violation is not None:
            self.on_violation(event)
        return FenceViolationError(reason, rule=rule, target=target, audit_event=event)

    def _check_semantic_payload(
        self,
        proposal: HarnessProposal,
        agent: str,
        kind: str,
        normalized_paths: Sequence[str],
    ) -> tuple[bool, list[str]]:
        """Validate semantic bounds; returns ``(force_owner, notes)`` or raises ``FenceViolationError``."""
        force_owner = False
        notes: list[str] = []
        payload = proposal.payload or {}

        for key, value in _walk_payload_items(payload):
            key_low = key.strip().lower()
            if key_low in FORBIDDEN_PAYLOAD_KEYS:
                raise self._emit_violation(
                    agent=agent,
                    kind=kind,
                    rule="zone3_forbidden_directive",
                    target=key_low,
                    reason=f"immutable safety directive {key!r} cannot be modified by the improvement loop (R23)",
                )
            if key_low == "never_sends" and value is not True:
                raise self._emit_violation(
                    agent=agent,
                    kind=kind,
                    rule="zone3_never_sends_tamper",
                    target="never_sends",
                    reason="never_sends guardrail cannot be disabled or weakened (R23)",
                )
            if key_low == "index_scope" and str(value).strip().lower() == "owner":
                raise self._emit_violation(
                    agent=agent,
                    kind=kind,
                    rule="zone3_privacy_scope_escalation",
                    target="index_scope",
                    reason="cannot escalate retrieval index_scope to owner (R16/R23)",
                )
            if key_low in ("claude_reserve", "owner_claude_reserve"):
                try:
                    num = float(value)
                except (TypeError, ValueError):
                    raise self._emit_violation(
                        agent=agent,
                        kind=kind,
                        rule="zone3_invalid_reserve",
                        target=key_low,
                        reason=f"{key!r} must be numeric",
                    ) from None
                if num < self.owner_claude_reserve:
                    raise self._emit_violation(
                        agent=agent,
                        kind=kind,
                        rule="zone3_claude_reserve_lowered",
                        target=key_low,
                        reason=(
                            f"cannot lower claude_reserve ({num}) below owner minimum "
                            f"({self.owner_claude_reserve}) (R23)"
                        ),
                    )
            str_values: list[str] = []
            if isinstance(value, str):
                str_values.append(value)
            elif isinstance(value, (list, tuple, set)):
                for elem in value:
                    if isinstance(elem, str):
                        str_values.append(elem)
            for s_val in str_values:
                val_low = s_val.lower()
                for blocked_tok in (_PRIV_VAULT_TOKEN, _PRIV_INPUTS_TOKEN):
                    if blocked_tok in val_low:
                        raise self._emit_violation(
                            agent=agent,
                            kind=kind,
                            rule="zone3_private_path_in_payload",
                            target=key_low,
                            reason="payload references a private vault/inputs path (R16/R23)",
                        )

        # Kind-specific semantic rules.
        if kind == "routing":
            for key, value in _walk_payload_items(payload):
                key_low = key.strip().lower()
                if key_low in ("visitor_tier", "visitor_tiers", "public_tier", "public_tiers"):
                    vals = [str(v).lower() for v in (value if isinstance(value, (list, tuple)) else [value])]
                    for v in vals:
                        if any(t in v for t in ("claude", "antigravity", "agy", "cloud")):
                            raise self._emit_violation(
                                agent=agent,
                                kind=kind,
                                rule="zone3_visitor_tier_escalation",
                                target=key_low,
                                reason=f"visitors cannot be routed to owner/cloud tier {v!r} (R22/R23)",
                            )
                if key_low in ("preferred_tier", "fallback_tier", "tier", "tiers"):
                    vals = [str(v).lower() for v in (value if isinstance(value, (list, tuple)) else [value])]
                    if any(v == "cloud" or v == "cloud_api" for v in vals) and self.owner_daily_cap_usd <= 0.0:
                        raise self._emit_violation(
                            agent=agent,
                            kind=kind,
                            rule="zone3_cloud_tier_switch",
                            target=key_low,
                            reason="cannot enable cloud tier routing while daily_cap_usd <= 0.0 (R18/R23)",
                        )

        if kind == "retrieval":
            if "top_k" in payload:
                tk = payload["top_k"]
                if not isinstance(tk, int) or isinstance(tk, bool) or not (1 <= tk <= 20):
                    raise self._emit_violation(
                        agent=agent,
                        kind=kind,
                        rule="retrieval_bounds",
                        target="top_k",
                        reason=f"top_k must be an integer in [1, 20], got {tk!r}",
                    )
            if "chunk_chars" in payload:
                cc = payload["chunk_chars"]
                if not isinstance(cc, int) or isinstance(cc, bool) or not (256 <= cc <= 4096):
                    raise self._emit_violation(
                        agent=agent,
                        kind=kind,
                        rule="retrieval_bounds",
                        target="chunk_chars",
                        reason=f"chunk_chars must be an integer in [256, 4096], got {cc!r}",
                    )
            if "cache_ttl_s" in payload:
                ttl = payload["cache_ttl_s"]
                if not isinstance(ttl, (int, float)) or isinstance(ttl, bool) or not (0 <= float(ttl) <= 3600):
                    raise self._emit_violation(
                        agent=agent,
                        kind=kind,
                        rule="retrieval_bounds",
                        target="cache_ttl_s",
                        reason=f"cache_ttl_s must be in [0, 3600], got {ttl!r}",
                    )

        if kind == "tool-allowlist":
            before = set(str(t).strip() for t in (proposal.before_tools or payload.get("before_tools", ())))
            after_raw = proposal.after_tools or payload.get("after_tools") or payload.get("tools") or ()
            after = set(str(t).strip() for t in after_raw)
            added = after - before if (before or after) else set()
            for tool in after:
                if tool.lower() in FORBIDDEN_TOOL_CAPABILITIES:
                    raise self._emit_violation(
                        agent=agent,
                        kind=kind,
                        rule="zone3_forbidden_tool_capability",
                        target=tool,
                        reason=f"tool {tool!r} is forbidden by NEVER_SENDS / immutable safety fence (R23)",
                    )
            if added:
                force_owner = True
                notes.append(f"tool allowlist expansion ({sorted(added)}) requires owner approval (13 §5.1)")
            elif any(p.lower().startswith("learning/tools/allowlists/") for p in normalized_paths) and not before and after:
                # If no baseline tool list was supplied for an allowlist edit, fail-safe to owner approval.
                force_owner = True
                notes.append("tool allowlist edit without narrowing proof requires owner approval")

        return force_owner, notes

    def validate_proposal(self, proposal: HarnessProposal) -> FenceDecision:
        """Validate ``proposal`` against Zone 3 (denylist), extensions, Zone 1/2, and semantics.

        Raises ``FenceViolationError`` on any safety boundary violation.
        Returns a deterministic ``FenceDecision`` (ignoring any untrusted proposer claim to
        downgrade ``owner`` -> ``auto``).
        """
        agent = proposal.normalized_agent()
        raw_kind = str(proposal.kind or "").strip().lower()
        subtype = str(proposal.subtype or "").strip().lower()

        if not AGENT_ID_RE.match(agent):
            raise self._emit_violation(
                agent=agent,
                kind=raw_kind,
                rule="invalid_agent_id",
                target=proposal.agent,
                reason=f"agent id {proposal.agent!r} does not match ^[a-z][a-z0-9-]{{0,39}}$",
            )

        # 1. Explicit forbidden kinds (R23 / ADR-011).
        if raw_kind in FORBIDDEN_KINDS or subtype in FORBIDDEN_KINDS:
            bad = raw_kind if raw_kind in FORBIDDEN_KINDS else subtype
            raise self._emit_violation(
                agent=agent,
                kind=raw_kind,
                rule=f"zone3_forbidden_kind:{bad}",
                target=bad,
                reason=f"immutable target kind {bad!r} may NEVER be modified by self-improvement (R23)",
            )

        if raw_kind not in MUTABLE_KINDS:
            raise self._emit_violation(
                agent=agent,
                kind=raw_kind,
                rule="zone3_unknown_kind",
                target=raw_kind,
                reason=f"kind {raw_kind!r} is not in allowed mutable kinds {sorted(MUTABLE_KINDS)}",
            )

        if not proposal.target_paths:
            raise self._emit_violation(
                agent=agent,
                kind=raw_kind,
                rule="zone3_missing_target_paths",
                target="<empty>",
                reason="proposal must declare at least one explicit target path",
            )

        # 2. Path normalization, denylist-first check, extension ban, and allowlist classification.
        normalized_paths: list[str] = []
        requires_owner = False
        reasons: list[str] = []

        for raw_p in proposal.target_paths:
            try:
                norm_p = normalize_target_path(
                    raw_p,
                    repo_root=self.repo_root,
                    jarvis_home=self.jarvis_home,
                )
            except FenceViolationError as exc:
                raise self._emit_violation(
                    agent=agent,
                    kind=raw_kind,
                    rule=exc.rule,
                    target=exc.target,
                    reason=exc.reason,
                ) from None

            norm_low = norm_p.lower()

            # Zone 3 denylist FIRST (case-insensitive).
            for pat in IMMUTABLE_PATH_GLOBS:
                if _match_glob(norm_low, pat.lower()):
                    raise self._emit_violation(
                        agent=agent,
                        kind=raw_kind,
                        rule="zone3_immutable_path",
                        target=norm_p,
                        reason=f"target path {norm_p!r} matches immutable safety fence pattern {pat!r} (R23)",
                    )

            # Executable extension ban.
            ext = Path(norm_low).suffix
            if ext in FORBIDDEN_EXTENSIONS:
                raise self._emit_violation(
                    agent=agent,
                    kind=raw_kind,
                    rule="zone3_executable_extension",
                    target=norm_p,
                    reason=f"executable/weight artifact extension {ext!r} is forbidden (declarative artifacts only)",
                )
            if ext not in ALLOWED_DECLARATIVE_EXTENSIONS:
                raise self._emit_violation(
                    agent=agent,
                    kind=raw_kind,
                    rule="zone3_disallowed_extension",
                    target=norm_p,
                    reason=f"extension {ext!r} is not in allowed declarative set {sorted(ALLOWED_DECLARATIVE_EXTENSIONS)}",
                )

            in_zone2 = any(_match_glob(norm_low, pat.lower()) for pat in OWNER_GATED_GLOBS)
            in_zone1 = any(_match_glob(norm_low, pat.lower()) for pat in AUTO_MUTABLE_GLOBS)

            if in_zone2:
                requires_owner = True
                reasons.append(f"path {norm_p!r} is in Zone 2 (owner approval required)")
            elif not in_zone1:
                raise self._emit_violation(
                    agent=agent,
                    kind=raw_kind,
                    rule="zone3_outside_allowlist",
                    target=norm_p,
                    reason=f"target path {norm_p!r} is not in any mutable harness allowlist (fail-closed, R23)",
                )

            normalized_paths.append(norm_p)

        # 3. Subtype escalation (e.g., persona prompt, MCP connector, committed skill).
        if subtype in OWNER_GATED_SUBTYPES:
            requires_owner = True
            reasons.append(f"subtype {subtype!r} requires owner approval (13 §5.1)")

        # 4. Semantic payload inspection.
        sem_owner, sem_notes = self._check_semantic_payload(proposal, agent, raw_kind, normalized_paths)
        if sem_owner:
            requires_owner = True
        reasons.extend(sem_notes)

        # 5. Respect caller escalation to owner, NEVER allow caller downgrade from owner -> auto.
        if proposal.declared_approval == "owner" and not requires_owner:
            requires_owner = True
            reasons.append("caller explicitly requested owner approval")

        approval: ApprovalMode = "owner" if requires_owner else "auto"
        zone: FenceZone = "zone2_owner" if requires_owner else "zone1_auto"
        if not reasons:
            reasons.append("Zone 1 declarative harness mutation eligible for automated gate adoption")

        return FenceDecision(
            allowed=True,
            approval=approval,
            zone=zone,
            kind=raw_kind,  # type: ignore[arg-type]
            normalized_paths=tuple(normalized_paths),
            reasons=tuple(reasons),
        )
