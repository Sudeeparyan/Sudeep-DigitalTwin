"""The owner's daily spend cap for paid API calls (Tier 4), kept in SQLite in the Jarvis home (SDT-JRV-001, ADR-006).

OpenJarvis's budgets are per agent lifetime and its ``/v1/budget`` routes count nothing (RES-001 §0.5), so the cap is
enforced here, **before** a call is sent: ``reserve`` books the estimated cost inside one write transaction, so two
processes or threads can never both pass the cap, then ``settle`` replaces the estimate with the real cost, or
``release`` frees it if the call failed. A day is a calendar day in the owner's time zone.

Subscription CLI calls (Tiers 2-3) cost the owner no money per call; ``note`` records their notional price so the
owner can see what the quota is worth, but it never counts against the cap.
"""
from __future__ import annotations

import contextlib
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo


class BudgetExceeded(Exception):
    """The call would pass the owner's daily cap; nothing was spent."""


class DailyLedger:
    def __init__(self, path: Path, *, cap_usd: float, tz: str = "Europe/Dublin",
                 clock: Callable[[], float] = time.time) -> None:
        self.path = Path(path)
        self.cap_usd = float(cap_usd)
        self.tz = ZoneInfo(tz)
        self.clock = clock
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS spend (
                id INTEGER PRIMARY KEY, day TEXT NOT NULL, tier TEXT NOT NULL, usd REAL NOT NULL,
                kind TEXT NOT NULL CHECK (kind IN ('reserved', 'actual', 'released', 'notional')),
                tokens INTEGER NOT NULL DEFAULT 0, ts REAL NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS spend_day ON spend (day, kind)")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)  # autocommit; transactions are explicit
        db.execute("PRAGMA busy_timeout = 30000")
        return db

    @contextlib.contextmanager
    def _db(self):
        db = self._connect()  # closed every time: on Windows an open handle keeps the file locked
        try:
            yield db
        finally:
            db.close()

    def day(self) -> str:
        return datetime.fromtimestamp(self.clock(), self.tz).date().isoformat()

    @staticmethod
    def _counted(db: sqlite3.Connection, day: str) -> float:
        row = db.execute("SELECT COALESCE(SUM(usd), 0) FROM spend WHERE day = ? AND kind IN ('reserved', 'actual')",
                         (day,)).fetchone()
        return float(row[0])

    def reserve(self, tier: str, estimate_usd: float) -> int:
        if self.cap_usd <= 0:
            raise BudgetExceeded("the daily cap is 0, so paid API calls are off (owner setting JARVIS_DAILY_CAP_USD)")
        if estimate_usd <= 0:
            raise BudgetExceeded("no cost estimate for this call; it is refused rather than counted as free")
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")  # one writer at a time across threads and processes
            day = self.day()
            spent = self._counted(db, day)
            if spent + estimate_usd > self.cap_usd + 1e-12:
                db.execute("ROLLBACK")
                raise BudgetExceeded(f"today's spend {spent:.4f} USD + this call's estimate {estimate_usd:.4f} USD "
                                     f"would pass the daily cap of {self.cap_usd:.4f} USD")
            cur = db.execute("INSERT INTO spend (day, tier, usd, kind, ts) VALUES (?, ?, ?, 'reserved', ?)",
                             (day, tier, estimate_usd, self.clock()))
            db.execute("COMMIT")
            return int(cur.lastrowid)
        finally:
            db.close()

    def settle(self, reservation: int, actual_usd: float, tokens: int = 0) -> None:
        with self._db() as db:
            db.execute("UPDATE spend SET usd = ?, kind = 'actual', tokens = ? WHERE id = ? AND kind = 'reserved'",
                       (max(0.0, float(actual_usd)), int(tokens), reservation))

    def release(self, reservation: int) -> None:
        with self._db() as db:
            db.execute("UPDATE spend SET usd = 0, kind = 'released' WHERE id = ? AND kind = 'reserved'",
                       (reservation,))

    def note(self, tier: str, notional_usd: float, tokens: int = 0) -> None:
        with self._db() as db:
            db.execute("INSERT INTO spend (day, tier, usd, kind, tokens, ts) VALUES (?, ?, ?, 'notional', ?, ?)",
                       (self.day(), tier, max(0.0, float(notional_usd)), int(tokens), self.clock()))

    def spent_today(self) -> float:
        with self._db() as db:
            return self._counted(db, self.day())

    def summary(self) -> dict:
        day = self.day()
        with self._db() as db:
            rows = db.execute("SELECT tier, kind, COUNT(*), COALESCE(SUM(usd), 0), COALESCE(SUM(tokens), 0) "
                              "FROM spend WHERE day = ? GROUP BY tier, kind", (day,)).fetchall()
            spent = self._counted(db, day)
        return {
            "day": day, "cap_usd": self.cap_usd, "spent_usd": round(spent, 6),
            "left_usd": round(max(0.0, self.cap_usd - spent), 6),
            "by_tier": [{"tier": t, "kind": k, "calls": n, "usd": round(u, 6), "tokens": tok}
                        for t, k, n, u, tok in rows],
        }
