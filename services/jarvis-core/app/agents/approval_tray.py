"""SQLite-backed Approval Tray for Operator Agent external drafts (SDT-JRV-007, R16/R22/R23).

Stores pending external-action drafts in ``<JARVIS_HOME>/approval_tray.sqlite3``.
Operator agents may ONLY enqueue ``pending`` drafts; approving, rejecting, or listing drafts
strictly requires an authenticated owner ``Caller``.
"""
from __future__ import annotations

import contextlib
import json
import secrets
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Literal, Mapping

from ..core.owner import VISITOR, Caller

APPROVAL_TRAY_DB = "approval_tray.sqlite3"
ApprovalStatus = Literal["pending", "approved", "rejected", "expired"]
VALID_STATUSES: frozenset[str] = frozenset({"pending", "approved", "rejected", "expired"})


class ApprovalTrayError(Exception):
    """Base error for Approval Tray operations."""


class ApprovalOwnerOnlyError(ApprovalTrayError):
    """Raised when a non-owner caller attempts to inspect or decide Approval Tray items."""


class ApprovalNotFoundError(ApprovalTrayError):
    """Raised when an Approval Tray item ID does not exist."""


class ApprovalStateError(ApprovalTrayError):
    """Raised when an operation is invalid for the item's current status (e.g. already decided)."""


@dataclass(frozen=True)
class ApprovalItem:
    id: str
    agent_id: str
    action_type: str
    title: str
    preview: str
    payload: dict[str, Any]
    status: ApprovalStatus
    created_at: str
    decided_at: str | None
    decision_note: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "agent_id": self.agent_id,
            "action_type": self.action_type,
            "title": self.title,
            "preview": self.preview,
            "payload": dict(self.payload),
            "status": self.status,
            "created_at": self.created_at,
            "decided_at": self.decided_at,
            "decision_note": self.decision_note,
        }


def _iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def _require_owner(caller: Caller | None) -> Caller:
    eff = VISITOR if caller is None else caller
    if not eff.owner:
        raise ApprovalOwnerOnlyError(
            f"Approval Tray operation requires an authenticated owner caller (got via={eff.via!r})"
        )
    return eff


class ApprovalTray:
    """SQLite-backed store of pending, approved, rejected, and expired operator drafts."""

    def __init__(
        self,
        path: Path,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with self._db() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS approval_items (
                    id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    preview TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected', 'expired')),
                    created_at TEXT NOT NULL,
                    decided_at TEXT,
                    decision_note TEXT,
                    expires_at TEXT
                )
                """
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_approval_status_created "
                "ON approval_items (status, created_at DESC)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_approval_agent_status "
                "ON approval_items (agent_id, status)"
            )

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

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> ApprovalItem:
        try:
            payload = json.loads(row["payload"])
            if not isinstance(payload, dict):
                payload = {"value": payload}
        except json.JSONDecodeError:
            payload = {}
        return ApprovalItem(
            id=str(row["id"]),
            agent_id=str(row["agent_id"]),
            action_type=str(row["action_type"]),
            title=str(row["title"]),
            preview=str(row["preview"]),
            payload=payload,
            status=row["status"],
            created_at=str(row["created_at"]),
            decided_at=row["decided_at"],
            decision_note=row["decision_note"],
        )

    def queue_draft(
        self,
        *,
        agent_id: str,
        action_type: str,
        title: str,
        preview: str,
        payload: Mapping[str, Any],
        expires_in_hours: float | None = 72.0,
    ) -> ApprovalItem:
        """Enqueue a new ``pending`` draft for owner review. Never auto-approves."""
        if not agent_id or not action_type or not title.strip():
            raise ApprovalTrayError("agent_id, action_type, and non-empty title are required")

        now_ts = self.clock()
        created_at = _iso_utc(now_ts)
        expires_at: str | None = None
        if expires_in_hours is not None and expires_in_hours > 0:
            exp_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc) + timedelta(hours=expires_in_hours)
            expires_at = exp_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        item_id = f"apr-{secrets.token_hex(6)}"
        payload_dict = dict(payload)
        payload_json = json.dumps(payload_dict, ensure_ascii=False, sort_keys=True)

        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                """
                INSERT INTO approval_items (
                    id, agent_id, action_type, title, preview, payload,
                    status, created_at, decided_at, decision_note, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, NULL, NULL, ?)
                """,
                (
                    item_id,
                    agent_id,
                    action_type,
                    title.strip()[:200],
                    preview[:2000],
                    payload_json,
                    created_at,
                    expires_at,
                ),
            )
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise
        finally:
            db.close()

        return ApprovalItem(
            id=item_id,
            agent_id=agent_id,
            action_type=action_type,
            title=title.strip()[:200],
            preview=preview[:2000],
            payload=payload_dict,
            status="pending",
            created_at=created_at,
            decided_at=None,
            decision_note=None,
        )

    def expire_stale(self) -> int:
        """Transition any pending drafts past their ``expires_at`` timestamp to ``expired``."""
        now_dt = datetime.fromtimestamp(self.clock(), tz=timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                "SELECT id, expires_at FROM approval_items WHERE status = 'pending' AND expires_at IS NOT NULL"
            ).fetchall()
            expired_ids: list[str] = []
            for row in rows:
                exp = _parse_iso_utc(row["expires_at"])
                if exp is not None and exp <= now_dt:
                    expired_ids.append(str(row["id"]))
            for item_id in expired_ids:
                db.execute(
                    """
                    UPDATE approval_items
                    SET status = 'expired', decided_at = ?, decision_note = COALESCE(decision_note, 'expired')
                    WHERE id = ? AND status = 'pending'
                    """,
                    (now_iso, item_id),
                )
            db.execute("COMMIT")
            return len(expired_ids)
        except Exception:
            db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def get(self, item_id: str, *, caller: Caller) -> ApprovalItem | None:
        """Fetch a single Approval Tray item by ID (owner only)."""
        _require_owner(caller)
        self.expire_stale()
        with self._db() as db:
            row = db.execute("SELECT * FROM approval_items WHERE id = ?", (item_id,)).fetchone()
        return self._row_to_item(row) if row is not None else None

    def list_items(
        self,
        *,
        caller: Caller,
        status: ApprovalStatus | None = None,
        agent_id: str | None = None,
        limit: int = 100,
    ) -> list[ApprovalItem]:
        """List Approval Tray items filtered by optional status and agent_id (owner only)."""
        _require_owner(caller)
        if status is not None and status not in VALID_STATUSES:
            raise ApprovalTrayError(f"invalid status {status!r}; expected one of {sorted(VALID_STATUSES)}")
        self.expire_stale()

        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if agent_id is not None:
            clauses.append("agent_id = ?")
            params.append(agent_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        lim = max(1, min(int(limit), 500))
        params.append(lim)

        with self._db() as db:
            rows = db.execute(
                f"SELECT * FROM approval_items {where} ORDER BY created_at DESC, rowid DESC LIMIT ?",
                params,
            ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def _decide(
        self,
        item_id: str,
        *,
        caller: Caller,
        target_status: Literal["approved", "rejected"],
        decision_note: str = "",
    ) -> ApprovalItem:
        _require_owner(caller)
        self.expire_stale()
        now_iso = _iso_utc(self.clock())
        note = decision_note.strip()[:500] if decision_note else ""

        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM approval_items WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise ApprovalNotFoundError(f"approval item {item_id!r} not found")
            if row["status"] != "pending":
                db.execute("ROLLBACK")
                raise ApprovalStateError(
                    f"approval item {item_id!r} is {row['status']!r} and cannot be marked {target_status!r}"
                )
            db.execute(
                """
                UPDATE approval_items
                SET status = ?, decided_at = ?, decision_note = ?
                WHERE id = ? AND status = 'pending'
                """,
                (target_status, now_iso, note, item_id),
            )
            updated = db.execute("SELECT * FROM approval_items WHERE id = ?", (item_id,)).fetchone()
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

        assert updated is not None
        return self._row_to_item(updated)

    def approve(self, item_id: str, *, caller: Caller, decision_note: str = "") -> ApprovalItem:
        """Owner-only approval of a pending draft."""
        return self._decide(item_id, caller=caller, target_status="approved", decision_note=decision_note)

    def reject(self, item_id: str, *, caller: Caller, decision_note: str = "") -> ApprovalItem:
        """Owner-only rejection of a pending draft."""
        return self._decide(item_id, caller=caller, target_status="rejected", decision_note=decision_note)

    def verify_approved_receipt(
        self,
        receipt_id: str,
        *,
        agent_id: str,
        action_type: str,
    ) -> ApprovalItem:
        """Verify that ``receipt_id`` is a genuine owner-approved receipt for ``(agent_id, action_type)``."""
        self.expire_stale()
        with self._db() as db:
            row = db.execute("SELECT * FROM approval_items WHERE id = ?", (receipt_id,)).fetchone()
        if row is None:
            raise ApprovalNotFoundError(f"approval receipt {receipt_id!r} does not exist")
        item = self._row_to_item(row)
        if item.status != "approved" or not item.decided_at:
            raise ApprovalStateError(f"approval receipt {receipt_id!r} is not approved (status={item.status!r})")
        if item.agent_id != agent_id or item.action_type != action_type:
            raise ApprovalStateError(
                f"approval receipt {receipt_id!r} was issued for ({item.agent_id!r}, {item.action_type!r}), "
                f"not ({agent_id!r}, {action_type!r})"
            )
        return item

    def pending_count(self, agent_id: str | None = None) -> int:
        """Return count of currently pending drafts (optionally scoped to one agent)."""
        self.expire_stale()
        with self._db() as db:
            if agent_id is None:
                row = db.execute("SELECT COUNT(*) FROM approval_items WHERE status = 'pending'").fetchone()
            else:
                row = db.execute(
                    "SELECT COUNT(*) FROM approval_items WHERE status = 'pending' AND agent_id = ?",
                    (agent_id,),
                ).fetchone()
        return int(row[0]) if row is not None else 0
