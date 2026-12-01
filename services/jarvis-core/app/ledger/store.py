"""SQLite-backed Decision & Mistake Ledger (SDT-SIM-001; contract sdt.decision-ledger/1, R16, R20).

Stores the owner's historical decisions, assumptions, actual outcomes, root causes, and mandatory
``rule_for_next_time`` guardrails in ``<JARVIS_HOME>/ledger.sqlite3``. Strictly owner-private:
never indexed into the public memory view and never exposed to visitor callers.

All reads, writes, imports, and exports validate against the schema-generated Pydantic v2 models in
``packages/world-data/generated/py/decision_ledger.py`` (AGENTS.md R20).
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import sqlite3
import sys
import time
from datetime import date as calendar_date
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Mapping, Sequence

from pydantic import ValidationError

from ..core.settings import REPO_ROOT

LEDGER_CONTRACT_PY = REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "decision_ledger.py"
SCHEMA_ID = "sdt.decision-ledger/1"
LEDGER_DB = "ledger.sqlite3"
VALID_DOMAINS: tuple[str, ...] = ("career", "architecture", "time", "study", "product", "people")

_DDL = """
CREATE TABLE IF NOT EXISTS decision_entries (
    decision_id        TEXT PRIMARY KEY,
    date               TEXT NOT NULL,
    domain             TEXT NOT NULL CHECK (domain IN ('career', 'architecture', 'time', 'study', 'product', 'people')),
    title              TEXT NOT NULL,
    options_considered TEXT NOT NULL,
    what_i_chose       TEXT NOT NULL,
    assumptions_made   TEXT NOT NULL,
    actual_outcome     TEXT,
    mistake_root_cause TEXT,
    rule_for_next_time TEXT,
    tags               TEXT NOT NULL,
    created_at         REAL NOT NULL,
    updated_at         REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_decision_entries_domain ON decision_entries(domain);
CREATE INDEX IF NOT EXISTS idx_decision_entries_date ON decision_entries(date DESC, decision_id DESC);
"""


class LedgerError(ValueError):
    """Base error for invalid ledger operations or contract violations."""


class DuplicateEntryError(LedgerError):
    """Raised when inserting an entry whose ``decision_id`` already exists and ``upsert=False``."""


@lru_cache(maxsize=1)
def contract() -> ModuleType:
    """Load the generated ``sdt.decision-ledger/1`` Pydantic v2 contract module (R20)."""
    mod_name = "sdt_world_data_decision_ledger"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, LEDGER_CONTRACT_PY)
    if spec is None or spec.loader is None:
        raise ImportError(f"decision_ledger contract not found at {LEDGER_CONTRACT_PY}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def entry_model():
    return contract().Entry


def ledger_model():
    return contract().DecisionLedger


def validate_entry(data: Any):
    """Validate a mapping or ``Entry`` against the generated ``sdt.decision-ledger/1`` Entry schema."""
    EntryCls = entry_model()
    if isinstance(data, EntryCls):
        entry = data
    else:
        entry = EntryCls.model_validate(data)
    # Also ensure YYYY-MM-DD is a real calendar date (not e.g. 2026-02-31).
    try:
        calendar_date.fromisoformat(entry.date)
    except ValueError as exc:
        raise LedgerError(f"invalid calendar date {entry.date!r}: {exc}") from None
    return entry


def validate_ledger(data: Any):
    """Validate a mapping or ``DecisionLedger`` against the generated ``sdt.decision-ledger/1`` document schema."""
    LedgerCls = ledger_model()
    if isinstance(data, LedgerCls):
        ledger = data
    else:
        ledger = LedgerCls.model_validate(data)
    for item in ledger.entries:
        try:
            calendar_date.fromisoformat(item.date)
        except ValueError as exc:
            raise LedgerError(f"invalid calendar date {item.date!r} in {item.decision_id}: {exc}") from None
    return ledger


def entry_to_dict(entry: Any) -> dict[str, Any]:
    """Serialize a validated ``Entry`` to a plain JSON-ready dictionary."""
    return validate_entry(entry).model_dump(mode="json")


def ledger_to_dict(ledger: Any) -> dict[str, Any]:
    """Serialize a validated ``DecisionLedger`` to a plain JSON-ready dictionary with ``schema`` alias."""
    return validate_ledger(ledger).model_dump(mode="json", by_alias=True)


def unpack_strings(items: Sequence[Any]) -> list[str]:
    """Extract plain strings from generated Pydantic ``RootModel[StrictStr]`` sequences or plain strings."""
    return [item.root if hasattr(item, "root") else str(item) for item in items]


class DecisionLedgerStore:
    """Owner-private SQLite store for ``sdt.decision-ledger/1`` entries.

    Opens and closes connections per operation (matching ``DailyLedger``) so Windows never keeps
    lingering file locks, and enables ``PRAGMA secure_delete = ON`` so deleted entries leave no
    residual plaintext in freed SQLite pages.
    """

    def __init__(self, path: Path, *, clock: Callable[[], float] = time.time) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with self._db() as db:
            db.executescript(_DDL)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout = 30000")
        db.execute("PRAGMA secure_delete = ON")
        return db

    @contextlib.contextmanager
    def _db(self):
        db = self._connect()
        try:
            yield db
        finally:
            db.close()

    @staticmethod
    def _row_to_entry(row: sqlite3.Row):
        payload = {
            "decision_id": row["decision_id"],
            "date": row["date"],
            "domain": row["domain"],
            "title": row["title"],
            "options_considered": json.loads(row["options_considered"]),
            "what_i_chose": row["what_i_chose"],
            "assumptions_made": json.loads(row["assumptions_made"]),
            "actual_outcome": row["actual_outcome"],
            "mistake_root_cause": row["mistake_root_cause"],
            "rule_for_next_time": row["rule_for_next_time"],
            "tags": json.loads(row["tags"]),
        }
        return validate_entry(payload)

    @staticmethod
    def _entry_params(entry: Any, now: float) -> tuple[Any, ...]:
        data = entry_to_dict(entry)
        return (
            data["decision_id"],
            data["date"],
            data["domain"],
            data["title"],
            json.dumps(data["options_considered"], ensure_ascii=False),
            data["what_i_chose"],
            json.dumps(data["assumptions_made"], ensure_ascii=False),
            data["actual_outcome"],
            data["mistake_root_cause"],
            data["rule_for_next_time"],
            json.dumps(data["tags"], ensure_ascii=False),
            now,
            now,
        )

    def next_decision_id(self, date_str: str) -> str:
        """Compute the next available ``D-YYYYMMDD-NN`` identifier for a calendar date."""
        try:
            parsed = calendar_date.fromisoformat(date_str)
        except ValueError as exc:
            raise LedgerError(f"invalid date {date_str!r}: {exc}") from None
        prefix = f"D-{parsed.strftime('%Y%m%d')}-"
        with self._db() as db:
            rows = db.execute(
                "SELECT decision_id FROM decision_entries WHERE decision_id LIKE ? ORDER BY decision_id DESC",
                (prefix + "%",),
            ).fetchall()
        used = {int(r["decision_id"].rsplit("-", 1)[1]) for r in rows if r["decision_id"].startswith(prefix)}
        for seq in range(1, 100):
            if seq not in used:
                return f"{prefix}{seq:02d}"
        raise LedgerError(f"maximum 99 decisions reached for date {date_str}")

    def add(self, entry: Any, *, upsert: bool = False):
        """Validate and persist a decision ledger entry."""
        validated = validate_entry(entry)
        now = float(self.clock())
        params = self._entry_params(validated, now)
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if upsert:
                    db.execute(
                        """
                        INSERT INTO decision_entries (
                            decision_id, date, domain, title, options_considered, what_i_chose,
                            assumptions_made, actual_outcome, mistake_root_cause, rule_for_next_time,
                            tags, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(decision_id) DO UPDATE SET
                            date = excluded.date,
                            domain = excluded.domain,
                            title = excluded.title,
                            options_considered = excluded.options_considered,
                            what_i_chose = excluded.what_i_chose,
                            assumptions_made = excluded.assumptions_made,
                            actual_outcome = excluded.actual_outcome,
                            mistake_root_cause = excluded.mistake_root_cause,
                            rule_for_next_time = excluded.rule_for_next_time,
                            tags = excluded.tags,
                            updated_at = excluded.updated_at
                        """,
                        params,
                    )
                else:
                    try:
                        db.execute(
                            """
                            INSERT INTO decision_entries (
                                decision_id, date, domain, title, options_considered, what_i_chose,
                                assumptions_made, actual_outcome, mistake_root_cause, rule_for_next_time,
                                tags, created_at, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            params,
                        )
                    except sqlite3.IntegrityError:
                        db.execute("ROLLBACK")
                        raise DuplicateEntryError(f"decision_id {validated.decision_id} already exists") from None
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return validated

    def get(self, decision_id: str):
        """Fetch one decision entry by ``decision_id``, or ``None`` if absent."""
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM decision_entries WHERE decision_id = ?",
                (decision_id,),
            ).fetchone()
        return self._row_to_entry(row) if row is not None else None

    def list_entries(
        self,
        *,
        domain: str | None = None,
        tag: str | None = None,
        has_mistake: bool | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[Any]:
        """Return validated ledger entries ordered newest-first."""
        if domain is not None and domain not in VALID_DOMAINS:
            raise LedgerError(f"unknown domain {domain!r}; expected one of {', '.join(VALID_DOMAINS)}")
        clauses: list[str] = []
        params: list[Any] = []
        if domain is not None:
            clauses.append("domain = ?")
            params.append(domain)
        if has_mistake is True:
            clauses.append(
                "(COALESCE(TRIM(mistake_root_cause), '') != '' OR COALESCE(TRIM(rule_for_next_time), '') != '')"
            )
        elif has_mistake is False:
            clauses.append(
                "(COALESCE(TRIM(mistake_root_cause), '') = '' AND COALESCE(TRIM(rule_for_next_time), '') = '')"
            )
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM decision_entries {where} ORDER BY date DESC, decision_id DESC"
        with self._db() as db:
            rows = db.execute(sql, params).fetchall()
        entries = [self._row_to_entry(r) for r in rows]
        if tag is not None:
            needle = tag.strip().lower()
            entries = [e for e in entries if any(t.lower() == needle for t in unpack_strings(e.tags))]
        start = max(0, int(offset))
        end = start + max(0, int(limit))
        return entries[start:end]

    def delete(self, decision_id: str, *, purge: bool = False) -> bool:
        """Delete one entry. When ``purge=True``, vacuums SQLite to erase freed pages (R12a)."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("DELETE FROM decision_entries WHERE decision_id = ?", (decision_id,))
            db.execute("COMMIT")
            deleted = cur.rowcount > 0
            if deleted and purge:
                db.execute("VACUUM")
        return deleted

    def count(self) -> int:
        with self._db() as db:
            row = db.execute("SELECT COUNT(*) FROM decision_entries").fetchone()
        return int(row[0])

    def export_ledger(self):
        """Export every stored entry as a validated ``sdt.decision-ledger/1`` document."""
        entries = self.list_entries(limit=100_000, offset=0)
        return validate_ledger({"schema": SCHEMA_ID, "entries": [entry_to_dict(e) for e in entries]})

    def export_json(self, path: Path | None = None) -> str:
        """Serialize the full ledger as canonical JSON; optionally write atomically to ``path``."""
        payload = json.dumps(ledger_to_dict(self.export_ledger()), indent=2, ensure_ascii=False) + "\n"
        if path is not None:
            target = Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(target.suffix + ".tmp")
            tmp.write_text(payload, encoding="utf-8")
            tmp.replace(target)
        return payload

    def import_ledger(
        self,
        source: Any,
        *,
        replace: bool = False,
    ) -> dict[str, int]:
        """Atomically validate and import a ``sdt.decision-ledger/1`` document (model, dict, JSON str, or Path)."""
        raw: Any = source
        if isinstance(source, Path):
            raw = json.loads(source.read_text(encoding="utf-8"))
        elif isinstance(source, str):
            raw = json.loads(source)
        try:
            ledger = validate_ledger(raw)
        except ValidationError:
            raise
        now = float(self.clock())
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if replace:
                    db.execute("DELETE FROM decision_entries")
                for item in ledger.entries:
                    params = self._entry_params(item, now)
                    db.execute(
                        """
                        INSERT INTO decision_entries (
                            decision_id, date, domain, title, options_considered, what_i_chose,
                            assumptions_made, actual_outcome, mistake_root_cause, rule_for_next_time,
                            tags, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(decision_id) DO UPDATE SET
                            date = excluded.date,
                            domain = excluded.domain,
                            title = excluded.title,
                            options_considered = excluded.options_considered,
                            what_i_chose = excluded.what_i_chose,
                            assumptions_made = excluded.assumptions_made,
                            actual_outcome = excluded.actual_outcome,
                            mistake_root_cause = excluded.mistake_root_cause,
                            rule_for_next_time = excluded.rule_for_next_time,
                            tags = excluded.tags,
                            updated_at = excluded.updated_at
                        """,
                        params,
                    )
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return {"imported": len(ledger.entries), "total": self.count()}
