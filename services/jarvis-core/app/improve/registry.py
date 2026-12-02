"""SQLite-backed Harness Registry for the Self-Improvement Loop (SDT-JRV-008, ADR-011).

Persists versioned harness configurations, active baselines, 24-hour canary candidates,
hold-out SHA-256 checksums (anti-leakage & integrity guard), rollback history, 14-day
failure cooldowns, fence violation logs, and tamper-evident HMAC-SHA256 hash-chained
transition receipts in ``<JARVIS_HOME>/improve/harness_registry.sqlite3``.

Exports strict ``sdt.harness-registry/1`` documents conforming to
``packages/world-data/schema/harness-registry.schema.json`` (AGENTS.md R20).
"""
from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Sequence

from .fence import ApprovalMode, FenceAuditEvent, HarnessKind

HARNESS_REGISTRY_SCHEMA = "sdt.harness-registry/1"
HARNESS_REGISTRY_DB = "harness_registry.sqlite3"
RECEIPT_KEY_FILE = ".receipt_key"
GENESIS_HASH = "0" * 64
DEFAULT_COOLDOWN_DAYS = 14.0
DEFAULT_MONTHLY_HOLDOUT_BUDGET = 30

RegistryStatus = Literal["proposed", "canary", "adopted", "rejected", "rolled-back"]
SchemaStatus = Literal["proposed", "adopted", "rejected", "rolled-back"]


class RegistryError(Exception):
    """Base error for HarnessRegistry operations."""


class HarnessNotFoundError(RegistryError):
    """Raised when an agent or harness version is not found in the registry."""


class HoldoutChecksumMismatchError(RegistryError):
    """Raised when hold-out SHA-256 checksums drift unexpectedly within an epoch."""


def _iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_candidate_signature(
    agent: str,
    kind: str,
    target_paths: Sequence[str],
    payload: Mapping[str, Any],
) -> str:
    """Deterministic SHA-256 fingerprint of a candidate mutation (used for cooldown deduplication)."""
    body = {
        "agent": agent.strip().lower().replace("_", "-"),
        "kind": kind.strip().lower(),
        "target_paths": sorted(str(p).lower() for p in target_paths),
        "payload": payload,
    }
    return _sha256_hex(_canonical_json(body))


def _load_or_create_receipt_key(directory: Path) -> bytes:
    key_path = directory / RECEIPT_KEY_FILE
    if key_path.exists():
        raw = key_path.read_bytes().strip()
        if len(raw) >= 32:
            return raw
    directory.mkdir(parents=True, exist_ok=True)
    key_bytes = secrets.token_hex(32).encode("ascii")
    tmp = key_path.with_suffix(".tmp")
    tmp.write_bytes(key_bytes)
    tmp.replace(key_path)
    return key_bytes


@dataclass(frozen=True)
class EvalSummary:
    """Gate evaluation metrics matching ``sdt.harness-registry/1`` plus split telemetry."""

    target_metric: str
    before: float
    after: float
    suites_worse: int
    privacy_pass: bool
    cost_delta_pct: float
    dev_before: float | None = None
    dev_after: float | None = None
    holdout_before: float | None = None
    holdout_after: float | None = None
    latency_delta_pct: float = 0.0
    target_suite: str = "recall"

    def to_schema_dict(self) -> dict[str, Any]:
        return {
            "target_metric": self.target_metric[:80],
            "before": float(self.before),
            "after": float(self.after),
            "suites_worse": max(0, int(self.suites_worse)),
            "privacy_pass": bool(self.privacy_pass),
            "cost_delta_pct": float(self.cost_delta_pct),
        }

    def to_dict(self) -> dict[str, Any]:
        d = self.to_schema_dict()
        d.update(
            {
                "dev_before": self.dev_before,
                "dev_after": self.dev_after,
                "holdout_before": self.holdout_before,
                "holdout_after": self.holdout_after,
                "latency_delta_pct": float(self.latency_delta_pct),
                "target_suite": self.target_suite,
            }
        )
        return d

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EvalSummary":
        return cls(
            target_metric=str(data.get("target_metric", "recall_at_5")),
            before=float(data.get("before", 0.0)),
            after=float(data.get("after", 0.0)),
            suites_worse=int(data.get("suites_worse", 0)),
            privacy_pass=bool(data.get("privacy_pass", True)),
            cost_delta_pct=float(data.get("cost_delta_pct", 0.0)),
            dev_before=float(data["dev_before"]) if data.get("dev_before") is not None else None,
            dev_after=float(data["dev_after"]) if data.get("dev_after") is not None else None,
            holdout_before=float(data["holdout_before"]) if data.get("holdout_before") is not None else None,
            holdout_after=float(data["holdout_after"]) if data.get("holdout_after") is not None else None,
            latency_delta_pct=float(data.get("latency_delta_pct", 0.0)),
            target_suite=str(data.get("target_suite", "recall")),
        )


@dataclass(frozen=True)
class HarnessVersion:
    """Single versioned harness entry tracked by ``HarnessRegistry``."""

    id: str
    agent: str
    version: int
    kind: HarnessKind
    change_summary: str
    approval: ApprovalMode
    status: RegistryStatus
    target_paths: tuple[str, ...]
    config: dict[str, Any]
    parent_version: int | None
    eval: EvalSummary
    holdout_manifest_sha256: str | None
    approval_tray_item_id: str | None
    created_at: str
    adopted_at: str | None
    watch_until: str | None
    reason: str | None
    candidate_signature: str

    def to_schema_entry(self) -> dict[str, Any]:
        schema_status: SchemaStatus = "adopted" if self.status == "canary" else self.status  # type: ignore[assignment]
        return {
            "agent": self.agent,
            "version": int(self.version),
            "kind": self.kind,
            "change_summary": self.change_summary[:500],
            "approval": self.approval,
            "eval": self.eval.to_schema_dict(),
            "status": schema_status,
            "adopted_at": self.adopted_at,
            "watch_until": self.watch_until,
            "reason": self.reason[:300] if self.reason is not None else None,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "agent": self.agent,
            "version": self.version,
            "kind": self.kind,
            "change_summary": self.change_summary,
            "approval": self.approval,
            "status": self.status,
            "target_paths": list(self.target_paths),
            "config": dict(self.config),
            "parent_version": self.parent_version,
            "eval": self.eval.to_dict(),
            "holdout_manifest_sha256": self.holdout_manifest_sha256,
            "approval_tray_item_id": self.approval_tray_item_id,
            "created_at": self.created_at,
            "adopted_at": self.adopted_at,
            "watch_until": self.watch_until,
            "reason": self.reason,
            "candidate_signature": self.candidate_signature,
        }


@dataclass(frozen=True)
class RollbackRecord:
    """Historical record of an automated or manual harness rollback."""

    id: str
    agent: str
    from_version: int
    to_version: int
    trigger_id: str
    reason: str
    lesson_text: str | None
    rolled_back_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "agent": self.agent,
            "from_version": self.from_version,
            "to_version": self.to_version,
            "trigger_id": self.trigger_id,
            "reason": self.reason,
            "lesson_text": self.lesson_text,
            "rolled_back_at": self.rolled_back_at,
        }


class HarnessRegistry:
    """SQLite-backed versioned harness registry with hold-out checksums and signed receipts."""

    def __init__(
        self,
        db_path: Path,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self._receipt_key = _load_or_create_receipt_key(self.path.parent)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.execute("PRAGMA busy_timeout = 30000")
        db.row_factory = sqlite3.Row
        return db

    @contextlib.contextmanager
    def _db(self):
        db = self._connect()
        try:
            yield db
        finally:
            db.close()

    def _init_db(self) -> None:
        with self._db() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS harness_versions (
                    id TEXT PRIMARY KEY,
                    agent TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    change_summary TEXT NOT NULL,
                    approval TEXT NOT NULL CHECK (approval IN ('auto', 'owner')),
                    status TEXT NOT NULL CHECK (status IN ('proposed', 'canary', 'adopted', 'rejected', 'rolled-back')),
                    target_paths_json TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    parent_version INTEGER,
                    eval_json TEXT NOT NULL,
                    holdout_manifest_sha256 TEXT,
                    approval_tray_item_id TEXT,
                    created_at TEXT NOT NULL,
                    adopted_at TEXT,
                    watch_until TEXT,
                    reason TEXT,
                    candidate_signature TEXT NOT NULL,
                    UNIQUE(agent, version)
                )
                """
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_harness_agent_status ON harness_versions (agent, status)"
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS active_baselines (
                    agent TEXT PRIMARY KEY,
                    active_version INTEGER NOT NULL,
                    previous_version INTEGER,
                    state TEXT NOT NULL CHECK (state IN ('stable', 'canary')),
                    updated_at TEXT NOT NULL
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS holdout_checksums (
                    epoch TEXT NOT NULL,
                    suite TEXT NOT NULL,
                    holdout_sha256 TEXT NOT NULL,
                    dataset_sha256 TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    eval_queries_used INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (epoch, suite)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS rollback_history (
                    id TEXT PRIMARY KEY,
                    agent TEXT NOT NULL,
                    from_version INTEGER NOT NULL,
                    to_version INTEGER NOT NULL,
                    trigger_id TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    lesson_text TEXT,
                    rolled_back_at TEXT NOT NULL
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS receipts (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    receipt_id TEXT UNIQUE NOT NULL,
                    action TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    parent_version INTEGER,
                    timestamp TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    prev_receipt_sha256 TEXT NOT NULL,
                    receipt_sha256 TEXT NOT NULL,
                    signature TEXT NOT NULL
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS cooldowns (
                    candidate_signature TEXT PRIMARY KEY,
                    agent TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    cooldown_until TEXT NOT NULL
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS fence_audit (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    rule TEXT NOT NULL,
                    target TEXT NOT NULL,
                    reason TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def _norm_agent(agent: str) -> str:
        return agent.strip().lower().replace("_", "-")

    @staticmethod
    def _row_to_version(row: sqlite3.Row) -> HarnessVersion:
        return HarnessVersion(
            id=str(row["id"]),
            agent=str(row["agent"]),
            version=int(row["version"]),
            kind=row["kind"],
            change_summary=str(row["change_summary"]),
            approval=row["approval"],
            status=row["status"],
            target_paths=tuple(json.loads(row["target_paths_json"])),
            config=dict(json.loads(row["config_json"])),
            parent_version=int(row["parent_version"]) if row["parent_version"] is not None else None,
            eval=EvalSummary.from_dict(json.loads(row["eval_json"])),
            holdout_manifest_sha256=row["holdout_manifest_sha256"],
            approval_tray_item_id=row["approval_tray_item_id"],
            created_at=str(row["created_at"]),
            adopted_at=row["adopted_at"],
            watch_until=row["watch_until"],
            reason=row["reason"],
            candidate_signature=str(row["candidate_signature"]),
        )

    def _append_receipt(
        self,
        db: sqlite3.Connection,
        *,
        action: str,
        agent: str,
        version: int,
        parent_version: int | None,
        payload: Mapping[str, Any],
        ts_iso: str,
    ) -> str:
        prev_row = db.execute(
            "SELECT receipt_sha256 FROM receipts ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        prev_hash = str(prev_row["receipt_sha256"]) if prev_row is not None else GENESIS_HASH
        receipt_id = f"rcpt-{agent}-v{version:03d}-{secrets.token_hex(4)}"
        payload_json = _canonical_json(payload)
        envelope = {
            "receipt_id": receipt_id,
            "action": action,
            "agent": agent,
            "version": version,
            "parent_version": parent_version,
            "timestamp": ts_iso,
            "payload": payload,
            "prev_receipt_sha256": prev_hash,
        }
        canonical = _canonical_json(envelope)
        receipt_sha256 = _sha256_hex(canonical)
        signature = hmac.new(self._receipt_key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        db.execute(
            """
            INSERT INTO receipts (
                receipt_id, action, agent, version, parent_version,
                timestamp, payload_json, prev_receipt_sha256, receipt_sha256, signature
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                receipt_id,
                action,
                agent,
                version,
                parent_version,
                ts_iso,
                payload_json,
                prev_hash,
                receipt_sha256,
                signature,
            ),
        )
        return receipt_id

    def verify_receipt_chain(self) -> tuple[bool, list[str]]:
        """Verify SHA-256 hash chaining and HMAC-SHA256 signatures across all receipts."""
        errors: list[str] = []
        with self._db() as db:
            rows = db.execute("SELECT * FROM receipts ORDER BY seq ASC").fetchall()
        expected_prev = GENESIS_HASH
        for row in rows:
            rid = str(row["receipt_id"])
            if str(row["prev_receipt_sha256"]) != expected_prev:
                errors.append(f"{rid}: prev_receipt_sha256 mismatch")
            try:
                payload = json.loads(row["payload_json"])
            except json.JSONDecodeError:
                errors.append(f"{rid}: corrupted payload_json")
                expected_prev = str(row["receipt_sha256"])
                continue
            envelope = {
                "receipt_id": rid,
                "action": str(row["action"]),
                "agent": str(row["agent"]),
                "version": int(row["version"]),
                "parent_version": int(row["parent_version"]) if row["parent_version"] is not None else None,
                "timestamp": str(row["timestamp"]),
                "payload": payload,
                "prev_receipt_sha256": str(row["prev_receipt_sha256"]),
            }
            canonical = _canonical_json(envelope)
            computed_hash = _sha256_hex(canonical)
            if computed_hash != str(row["receipt_sha256"]):
                errors.append(f"{rid}: receipt_sha256 mismatch")
            computed_sig = hmac.new(self._receipt_key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(computed_sig, str(row["signature"])):
                errors.append(f"{rid}: HMAC signature mismatch")
            expected_prev = str(row["receipt_sha256"])
        return len(errors) == 0, errors

    def _next_version(self, db: sqlite3.Connection, agent: str) -> int:
        row = db.execute(
            "SELECT MAX(version) AS max_v FROM harness_versions WHERE agent = ?",
            (agent,),
        ).fetchone()
        max_v = row["max_v"] if row is not None else None
        return int(max_v) + 1 if max_v is not None else 1

    # ------------------------------------------------------------------
    # Hold-out SHA-256 checksum & anti-leakage budget tracking
    # ------------------------------------------------------------------

    def record_holdout_checksums(
        self,
        *,
        epoch: str,
        suite_hashes: Mapping[str, Mapping[str, str]],
    ) -> None:
        """Persist canonical hold-out SHA-256 hashes for an epoch (first-write pins the epoch)."""
        now_iso = _iso_utc(self.clock())
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            for suite, hashes in suite_hashes.items():
                h_sha = str(hashes["holdout_sha256"])
                d_sha = str(hashes["dataset_sha256"])
                existing = db.execute(
                    "SELECT holdout_sha256, dataset_sha256 FROM holdout_checksums WHERE epoch = ? AND suite = ?",
                    (epoch, suite),
                ).fetchone()
                if existing is None:
                    db.execute(
                        """
                        INSERT INTO holdout_checksums (epoch, suite, holdout_sha256, dataset_sha256, recorded_at, eval_queries_used)
                        VALUES (?, ?, ?, ?, ?, 0)
                        """,
                        (epoch, suite, h_sha, d_sha, now_iso),
                    )
                elif existing["holdout_sha256"] != h_sha or existing["dataset_sha256"] != d_sha:
                    db.execute("ROLLBACK")
                    raise HoldoutChecksumMismatchError(
                        f"hold-out checksum drift detected for epoch={epoch!r} suite={suite!r}"
                    )
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def verify_holdout_checksums(
        self,
        *,
        epoch: str,
        suite_hashes: Mapping[str, Mapping[str, str]],
    ) -> tuple[bool, list[str]]:
        """Check current hold-out SHA-256 checksums against pinned records for ``epoch``."""
        errors: list[str] = []
        with self._db() as db:
            rows = db.execute(
                "SELECT suite, holdout_sha256, dataset_sha256 FROM holdout_checksums WHERE epoch = ?",
                (epoch,),
            ).fetchall()
        if not rows:
            # First time seeing this epoch: pin it automatically.
            self.record_holdout_checksums(epoch=epoch, suite_hashes=suite_hashes)
            return True, []
        pinned = {str(r["suite"]): (str(r["holdout_sha256"]), str(r["dataset_sha256"])) for r in rows}
        for suite, hashes in suite_hashes.items():
            if suite not in pinned:
                errors.append(f"suite {suite!r} missing from pinned epoch {epoch!r}")
                continue
            exp_h, exp_d = pinned[suite]
            if str(hashes.get("holdout_sha256")) != exp_h:
                errors.append(f"suite {suite!r} holdout_sha256 tampered (does not match pinned checksum)")
            if str(hashes.get("dataset_sha256")) != exp_d:
                errors.append(f"suite {suite!r} dataset_sha256 tampered (does not match pinned checksum)")
        return len(errors) == 0, errors

    def increment_holdout_queries(
        self,
        *,
        epoch: str,
        suite: str,
        max_budget: int = DEFAULT_MONTHLY_HOLDOUT_BUDGET,
    ) -> tuple[bool, int]:
        """Increment and enforce monthly hold-out query budget for ``(epoch, suite)``."""
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT eval_queries_used FROM holdout_checksums WHERE epoch = ? AND suite = ?",
                (epoch, suite),
            ).fetchone()
            if row is None:
                db.execute("COMMIT")
                return True, 0
            used = int(row["eval_queries_used"])
            if used >= max_budget:
                db.execute("COMMIT")
                return False, used
            db.execute(
                "UPDATE holdout_checksums SET eval_queries_used = eval_queries_used + 1 WHERE epoch = ? AND suite = ?",
                (epoch, suite),
            )
            db.execute("COMMIT")
            return True, used + 1
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    # ------------------------------------------------------------------
    # Fence audit & cooldown helpers
    # ------------------------------------------------------------------

    def record_fence_violation(self, event: FenceAuditEvent) -> None:
        with self._db() as db:
            db.execute(
                """
                INSERT INTO fence_audit (timestamp, agent, kind, rule, target, reason)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event.timestamp, event.agent, event.kind, event.rule, event.target, event.reason),
            )

    def list_fence_violations(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._db() as db:
            rows = db.execute(
                "SELECT timestamp, agent, kind, rule, target, reason FROM fence_audit ORDER BY seq DESC LIMIT ?",
                (max(1, min(int(limit), 500)),),
            ).fetchall()
        return [dict(r) for r in rows]

    def is_in_cooldown(self, candidate_signature: str, *, now_ts: float | None = None) -> bool:
        now_dt = datetime.fromtimestamp(self.clock() if now_ts is None else now_ts, tz=timezone.utc)
        with self._db() as db:
            row = db.execute(
                "SELECT cooldown_until FROM cooldowns WHERE candidate_signature = ?",
                (candidate_signature,),
            ).fetchone()
        if row is None:
            return False
        until = _parse_iso_utc(row["cooldown_until"])
        return until is not None and until > now_dt

    # ------------------------------------------------------------------
    # Version lifecycle: baseline -> propose -> canary -> stable / rollback
    # ------------------------------------------------------------------

    def register_baseline(
        self,
        *,
        agent: str,
        kind: HarnessKind,
        config: Mapping[str, Any],
        target_paths: Sequence[str] = (),
        change_summary: str = "Initial active baseline harness",
        eval_summary: EvalSummary | None = None,
        holdout_manifest_sha256: str | None = None,
    ) -> HarnessVersion:
        """Create and activate a stable baseline version for ``agent``."""
        norm_agent = self._norm_agent(agent)
        now_iso = _iso_utc(self.clock())
        ev = eval_summary or EvalSummary(
            target_metric="recall_at_5",
            before=0.90,
            after=0.90,
            suites_worse=0,
            privacy_pass=True,
            cost_delta_pct=0.0,
            dev_before=0.90,
            dev_after=0.90,
            holdout_before=0.90,
            holdout_after=0.90,
        )
        sig = compute_candidate_signature(norm_agent, kind, target_paths, config)
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            ver = self._next_version(db, norm_agent)
            prev_row = db.execute(
                "SELECT active_version FROM active_baselines WHERE agent = ?",
                (norm_agent,),
            ).fetchone()
            prev_ver = int(prev_row["active_version"]) if prev_row is not None else None
            hid = f"hrn-{secrets.token_hex(6)}"
            db.execute(
                """
                INSERT INTO harness_versions (
                    id, agent, version, kind, change_summary, approval, status,
                    target_paths_json, config_json, parent_version, eval_json,
                    holdout_manifest_sha256, approval_tray_item_id,
                    created_at, adopted_at, watch_until, reason, candidate_signature
                ) VALUES (?, ?, ?, ?, ?, 'auto', 'adopted', ?, ?, ?, ?, ?, NULL, ?, ?, NULL, NULL, ?)
                """,
                (
                    hid,
                    norm_agent,
                    ver,
                    kind,
                    change_summary[:500],
                    json.dumps(list(target_paths)),
                    json.dumps(dict(config), sort_keys=True),
                    prev_ver,
                    json.dumps(ev.to_dict(), sort_keys=True),
                    holdout_manifest_sha256,
                    now_iso,
                    now_iso,
                    sig,
                ),
            )
            db.execute(
                """
                INSERT INTO active_baselines (agent, active_version, previous_version, state, updated_at)
                VALUES (?, ?, ?, 'stable', ?)
                ON CONFLICT(agent) DO UPDATE SET
                    previous_version = excluded.previous_version,
                    active_version = excluded.active_version,
                    state = 'stable',
                    updated_at = excluded.updated_at
                """,
                (norm_agent, ver, prev_ver, now_iso),
            )
            self._append_receipt(
                db,
                action="baseline",
                agent=norm_agent,
                version=ver,
                parent_version=prev_ver,
                payload={"kind": kind, "status": "adopted", "signature": sig},
                ts_iso=now_iso,
            )
            row = db.execute("SELECT * FROM harness_versions WHERE id = ?", (hid,)).fetchone()
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()
        assert row is not None
        return self._row_to_version(row)

    def record_candidate(
        self,
        *,
        agent: str,
        kind: HarnessKind,
        change_summary: str,
        approval: ApprovalMode,
        status: RegistryStatus,
        target_paths: Sequence[str],
        config: Mapping[str, Any],
        eval_summary: EvalSummary,
        holdout_manifest_sha256: str | None = None,
        approval_tray_item_id: str | None = None,
        reason: str | None = None,
        watch_hours: float = 24.0,
    ) -> HarnessVersion:
        """Persist a new candidate version (proposed, canary, adopted, or rejected)."""
        norm_agent = self._norm_agent(agent)
        now_ts = self.clock()
        now_iso = _iso_utc(now_ts)
        sig = compute_candidate_signature(norm_agent, kind, target_paths, config)
        adopted_at: str | None = None
        watch_until: str | None = None
        if status in ("canary", "adopted"):
            adopted_at = now_iso
            if status == "canary" and watch_hours > 0:
                watch_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc) + timedelta(hours=watch_hours)
                watch_until = watch_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            ver = self._next_version(db, norm_agent)
            prev_row = db.execute(
                "SELECT active_version FROM active_baselines WHERE agent = ?",
                (norm_agent,),
            ).fetchone()
            prev_ver = int(prev_row["active_version"]) if prev_row is not None else None
            hid = f"hrn-{secrets.token_hex(6)}"
            db.execute(
                """
                INSERT INTO harness_versions (
                    id, agent, version, kind, change_summary, approval, status,
                    target_paths_json, config_json, parent_version, eval_json,
                    holdout_manifest_sha256, approval_tray_item_id,
                    created_at, adopted_at, watch_until, reason, candidate_signature
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hid,
                    norm_agent,
                    ver,
                    kind,
                    change_summary[:500],
                    approval,
                    status,
                    json.dumps(list(target_paths)),
                    json.dumps(dict(config), sort_keys=True),
                    prev_ver,
                    json.dumps(eval_summary.to_dict(), sort_keys=True),
                    holdout_manifest_sha256,
                    approval_tray_item_id,
                    now_iso,
                    adopted_at,
                    watch_until,
                    reason[:300] if reason is not None else None,
                    sig,
                ),
            )
            if status in ("canary", "adopted"):
                baseline_state = "canary" if status == "canary" else "stable"
                db.execute(
                    """
                    INSERT INTO active_baselines (agent, active_version, previous_version, state, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(agent) DO UPDATE SET
                        previous_version = active_baselines.active_version,
                        active_version = excluded.active_version,
                        state = excluded.state,
                        updated_at = excluded.updated_at
                    """,
                    (norm_agent, ver, prev_ver, baseline_state, now_iso),
                )
            self._append_receipt(
                db,
                action=f"record_{status}",
                agent=norm_agent,
                version=ver,
                parent_version=prev_ver,
                payload={
                    "kind": kind,
                    "approval": approval,
                    "status": status,
                    "eval": eval_summary.to_schema_dict(),
                    "holdout_manifest_sha256": holdout_manifest_sha256,
                    "approval_tray_item_id": approval_tray_item_id,
                    "signature": sig,
                },
                ts_iso=now_iso,
            )
            row = db.execute("SELECT * FROM harness_versions WHERE id = ?", (hid,)).fetchone()
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()
        assert row is not None
        return self._row_to_version(row)

    def promote_to_canary(
        self,
        agent: str,
        version: int,
        *,
        watch_hours: float = 24.0,
        reason: str | None = None,
    ) -> HarnessVersion:
        """Promote an existing ``proposed`` version into the active 24-hour canary window."""
        norm_agent = self._norm_agent(agent)
        now_ts = self.clock()
        now_iso = _iso_utc(now_ts)
        watch_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc) + timedelta(hours=watch_hours)
        watch_until = watch_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, version),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise HarnessNotFoundError(f"harness {norm_agent!r} v{version} not found")
            prev_row = db.execute(
                "SELECT active_version FROM active_baselines WHERE agent = ?",
                (norm_agent,),
            ).fetchone()
            prev_ver = int(prev_row["active_version"]) if prev_row is not None else None
            db.execute(
                """
                UPDATE harness_versions
                SET status = 'canary', adopted_at = ?, watch_until = ?, parent_version = ?, reason = COALESCE(?, reason)
                WHERE agent = ? AND version = ?
                """,
                (now_iso, watch_until, prev_ver, reason[:300] if reason else None, norm_agent, version),
            )
            db.execute(
                """
                INSERT INTO active_baselines (agent, active_version, previous_version, state, updated_at)
                VALUES (?, ?, ?, 'canary', ?)
                ON CONFLICT(agent) DO UPDATE SET
                    previous_version = active_baselines.active_version,
                    active_version = excluded.active_version,
                    state = 'canary',
                    updated_at = excluded.updated_at
                """,
                (norm_agent, version, prev_ver, now_iso),
            )
            self._append_receipt(
                db,
                action="promote_canary",
                agent=norm_agent,
                version=version,
                parent_version=prev_ver,
                payload={"watch_until": watch_until, "reason": reason},
                ts_iso=now_iso,
            )
            updated = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, version),
            ).fetchone()
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()
        assert updated is not None
        return self._row_to_version(updated)

    def finalize_canary(self, agent: str, version: int) -> HarnessVersion:
        """Finalize a canary version to stable ``adopted`` after its 24h watch clears."""
        norm_agent = self._norm_agent(agent)
        now_iso = _iso_utc(self.clock())
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, version),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise HarnessNotFoundError(f"harness {norm_agent!r} v{version} not found")
            db.execute(
                """
                UPDATE harness_versions
                SET status = 'adopted', reason = COALESCE(reason, 'canary_window_passed')
                WHERE agent = ? AND version = ?
                """,
                (norm_agent, version),
            )
            db.execute(
                """
                UPDATE active_baselines
                SET state = 'stable', updated_at = ?
                WHERE agent = ? AND active_version = ?
                """,
                (now_iso, norm_agent, version),
            )
            self._append_receipt(
                db,
                action="finalize_canary",
                agent=norm_agent,
                version=version,
                parent_version=int(row["parent_version"]) if row["parent_version"] is not None else None,
                payload={"status": "adopted"},
                ts_iso=now_iso,
            )
            updated = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, version),
            ).fetchone()
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()
        assert updated is not None
        return self._row_to_version(updated)

    def rollback(
        self,
        agent: str,
        *,
        to_version: int | None = None,
        trigger_id: str = "MANUAL",
        reason: str = "manual rollback",
        lesson_text: str | None = None,
        cooldown_days: float = DEFAULT_COOLDOWN_DAYS,
    ) -> tuple[HarnessVersion, RollbackRecord]:
        """Atomically roll back ``agent`` to ``to_version`` (or its previous known-good baseline)."""
        norm_agent = self._norm_agent(agent)
        now_ts = self.clock()
        now_iso = _iso_utc(now_ts)
        cooldown_until = (
            datetime.fromtimestamp(now_ts, tz=timezone.utc) + timedelta(days=cooldown_days)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            base_row = db.execute(
                "SELECT * FROM active_baselines WHERE agent = ?",
                (norm_agent,),
            ).fetchone()
            if base_row is None:
                db.execute("ROLLBACK")
                raise HarnessNotFoundError(f"no active harness baseline for agent {norm_agent!r}")

            from_version = int(base_row["active_version"])
            target_version = (
                int(to_version)
                if to_version is not None
                else (int(base_row["previous_version"]) if base_row["previous_version"] is not None else None)
            )
            if target_version is None:
                db.execute("ROLLBACK")
                raise RegistryError(
                    f"agent {norm_agent!r} v{from_version} has no previous known-good version to roll back to"
                )
            if target_version == from_version:
                db.execute("ROLLBACK")
                raise RegistryError(f"agent {norm_agent!r} is already at version {target_version}")

            target_row = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, target_version),
            ).fetchone()
            if target_row is None:
                db.execute("ROLLBACK")
                raise HarnessNotFoundError(f"rollback target {norm_agent!r} v{target_version} not found")

            from_row = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, from_version),
            ).fetchone()

            rb_reason = f"{trigger_id}: {reason}"[:300]
            db.execute(
                """
                UPDATE harness_versions
                SET status = 'rolled-back', reason = ?
                WHERE agent = ? AND version = ?
                """,
                (rb_reason, norm_agent, from_version),
            )
            db.execute(
                """
                UPDATE harness_versions
                SET status = 'adopted'
                WHERE agent = ? AND version = ?
                """,
                (norm_agent, target_version),
            )
            db.execute(
                """
                UPDATE active_baselines
                SET active_version = ?, previous_version = ?, state = 'stable', updated_at = ?
                WHERE agent = ?
                """,
                (target_version, target_row["parent_version"], now_iso, norm_agent),
            )

            rb_id = f"rb-{secrets.token_hex(6)}"
            db.execute(
                """
                INSERT INTO rollback_history (
                    id, agent, from_version, to_version, trigger_id, reason, lesson_text, rolled_back_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (rb_id, norm_agent, from_version, target_version, trigger_id, reason[:300], lesson_text, now_iso),
            )

            if from_row is not None and cooldown_days > 0:
                db.execute(
                    """
                    INSERT INTO cooldowns (candidate_signature, agent, reason, cooldown_until)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(candidate_signature) DO UPDATE SET
                        reason = excluded.reason,
                        cooldown_until = excluded.cooldown_until
                    """,
                    (str(from_row["candidate_signature"]), norm_agent, rb_reason, cooldown_until),
                )

            self._append_receipt(
                db,
                action="rollback",
                agent=norm_agent,
                version=target_version,
                parent_version=from_version,
                payload={
                    "rollback_id": rb_id,
                    "from_version": from_version,
                    "to_version": target_version,
                    "trigger_id": trigger_id,
                    "reason": reason[:300],
                },
                ts_iso=now_iso,
            )

            restored_row = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, target_version),
            ).fetchone()
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

        assert restored_row is not None
        record = RollbackRecord(
            id=rb_id,
            agent=norm_agent,
            from_version=from_version,
            to_version=target_version,
            trigger_id=trigger_id,
            reason=reason[:300],
            lesson_text=lesson_text,
            rolled_back_at=now_iso,
        )
        return self._row_to_version(restored_row), record

    # ------------------------------------------------------------------
    # Query & Export APIs
    # ------------------------------------------------------------------

    def get_active(self, agent: str) -> HarnessVersion | None:
        norm_agent = self._norm_agent(agent)
        with self._db() as db:
            row = db.execute(
                """
                SELECT hv.* FROM harness_versions hv
                JOIN active_baselines ab
                  ON hv.agent = ab.agent AND hv.version = ab.active_version
                WHERE ab.agent = ?
                """,
                (norm_agent,),
            ).fetchone()
        return self._row_to_version(row) if row is not None else None

    def get_active_state(self, agent: str) -> dict[str, Any] | None:
        norm_agent = self._norm_agent(agent)
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM active_baselines WHERE agent = ?",
                (norm_agent,),
            ).fetchone()
        return dict(row) if row is not None else None

    def get_version(self, agent: str, version: int) -> HarnessVersion | None:
        norm_agent = self._norm_agent(agent)
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM harness_versions WHERE agent = ? AND version = ?",
                (norm_agent, int(version)),
            ).fetchone()
        return self._row_to_version(row) if row is not None else None

    def get_by_id(self, harness_id: str) -> HarnessVersion | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM harness_versions WHERE id = ?", (harness_id,)).fetchone()
        return self._row_to_version(row) if row is not None else None

    def list_versions(
        self,
        *,
        agent: str | None = None,
        status: RegistryStatus | None = None,
        limit: int = 200,
    ) -> list[HarnessVersion]:
        clauses: list[str] = []
        params: list[Any] = []
        if agent is not None:
            clauses.append("agent = ?")
            params.append(self._norm_agent(agent))
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(int(limit), 1000)))
        with self._db() as db:
            rows = db.execute(
                f"SELECT * FROM harness_versions {where} ORDER BY created_at DESC, version DESC LIMIT ?",
                params,
            ).fetchall()
        return [self._row_to_version(r) for r in rows]

    def list_active_canaries(self) -> list[HarnessVersion]:
        with self._db() as db:
            rows = db.execute(
                """
                SELECT hv.* FROM harness_versions hv
                JOIN active_baselines ab
                  ON hv.agent = ab.agent AND hv.version = ab.active_version
                WHERE ab.state = 'canary' AND hv.status = 'canary'
                ORDER BY hv.adopted_at ASC
                """
            ).fetchall()
        return [self._row_to_version(r) for r in rows]

    def list_rollbacks(self, *, agent: str | None = None, limit: int = 100) -> list[RollbackRecord]:
        with self._db() as db:
            if agent is not None:
                rows = db.execute(
                    "SELECT * FROM rollback_history WHERE agent = ? ORDER BY rolled_back_at DESC LIMIT ?",
                    (self._norm_agent(agent), max(1, min(int(limit), 500))),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM rollback_history ORDER BY rolled_back_at DESC LIMIT ?",
                    (max(1, min(int(limit), 500)),),
                ).fetchall()
        return [
            RollbackRecord(
                id=str(r["id"]),
                agent=str(r["agent"]),
                from_version=int(r["from_version"]),
                to_version=int(r["to_version"]),
                trigger_id=str(r["trigger_id"]),
                reason=str(r["reason"]),
                lesson_text=r["lesson_text"],
                rolled_back_at=str(r["rolled_back_at"]),
            )
            for r in rows
        ]

    def export_schema_document(self) -> dict[str, Any]:
        """Export a strict ``sdt.harness-registry/1`` JSON document (AGENTS.md R20)."""
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM harness_versions ORDER BY agent ASC, version ASC"
            ).fetchall()
        entries = [self._row_to_version(r).to_schema_entry() for r in rows]
        return {
            "schema": HARNESS_REGISTRY_SCHEMA,
            "entries": entries,
        }

    def status_summary(self) -> dict[str, Any]:
        """Owner-facing operational status summary."""
        chain_ok, chain_errors = self.verify_receipt_chain()
        with self._db() as db:
            status_rows = db.execute(
                "SELECT status, COUNT(*) AS c FROM harness_versions GROUP BY status"
            ).fetchall()
            baselines = [dict(r) for r in db.execute("SELECT * FROM active_baselines ORDER BY agent ASC").fetchall()]
            fence_count = int(db.execute("SELECT COUNT(*) FROM fence_audit").fetchone()[0])
            rb_count = int(db.execute("SELECT COUNT(*) FROM rollback_history").fetchone()[0])
        counts = {str(r["status"]): int(r["c"]) for r in status_rows}
        return {
            "schema": "sdt.improve-status/1",
            "counts": {
                "proposed": counts.get("proposed", 0),
                "canary": counts.get("canary", 0),
                "adopted": counts.get("adopted", 0),
                "rejected": counts.get("rejected", 0),
                "rolled_back": counts.get("rolled-back", 0),
                "rollbacks_total": rb_count,
                "fence_violations": fence_count,
            },
            "active_baselines": baselines,
            "active_canaries": [c.to_dict() for c in self.list_active_canaries()],
            "receipt_chain_valid": chain_ok,
            "receipt_chain_errors": chain_errors,
        }

    def public_summary(self) -> dict[str, Any]:
        """Strictly sanitized public summary (counts and aggregate metrics ONLY; zero private data)."""
        chain_ok, _ = self.verify_receipt_chain()
        with self._db() as db:
            status_rows = db.execute(
                "SELECT status, COUNT(*) AS c FROM harness_versions GROUP BY status"
            ).fetchall()
            agent_rows = db.execute(
                "SELECT agent, active_version, state FROM active_baselines ORDER BY agent ASC"
            ).fetchall()
            fence_count = int(db.execute("SELECT COUNT(*) FROM fence_audit").fetchone()[0])
            rb_count = int(db.execute("SELECT COUNT(*) FROM rollback_history").fetchone()[0])
        counts = {str(r["status"]): int(r["c"]) for r in status_rows}
        adopted_total = counts.get("adopted", 0) + counts.get("canary", 0)
        evaluated_total = adopted_total + counts.get("rejected", 0) + counts.get("rolled-back", 0)
        adoption_rate = round(adopted_total / evaluated_total, 4) if evaluated_total else 0.0
        return {
            "schema": "sdt.improve-public-summary/1",
            "audience": "public",
            "counts": {
                "adopted": adopted_total,
                "canary_active": counts.get("canary", 0),
                "rejected": counts.get("rejected", 0),
                "rolled_back": counts.get("rolled-back", 0),
                "pending_owner_approval": counts.get("proposed", 0),
                "rollbacks_total": rb_count,
                "fence_blocks_total": fence_count,
            },
            "metrics": {
                "adoption_rate": adoption_rate,
                "receipt_chain_valid": chain_ok,
            },
            "agents": [
                {
                    "agent": str(r["agent"]),
                    "harness_version": int(r["active_version"]),
                    "state": str(r["state"]),
                }
                for r in agent_rows
            ],
        }
