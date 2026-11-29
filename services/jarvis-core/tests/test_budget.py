"""The owner's daily cap: enforced before a call, safe under concurrency, counted per Dublin day (SDT-JRV-001)."""
from __future__ import annotations

import threading
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from openjarvis.core.types import Message, Role

from app.core.budget import BudgetExceeded, DailyLedger
from app.core.settings import Settings
from app.providers.cloud import BudgetedCloudEngine, price_for
from app.providers.errors import TierRefused

from conftest import FakeEngine


def at(text: str, tz: str = "UTC") -> float:
    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(tz)).timestamp()


def test_cap_zero_refuses_everything(tmp_path):
    ledger = DailyLedger(tmp_path / "b.sqlite3", cap_usd=0)
    with pytest.raises(BudgetExceeded, match="cap is 0"):
        ledger.reserve("cloud", 0.0001)


def test_an_estimate_of_zero_is_refused_not_treated_as_free(tmp_path):
    ledger = DailyLedger(tmp_path / "b.sqlite3", cap_usd=1)
    with pytest.raises(BudgetExceeded, match="no cost estimate"):
        ledger.reserve("cloud", 0)


def test_reserve_settle_release(tmp_path):
    ledger = DailyLedger(tmp_path / "b.sqlite3", cap_usd=0.10)
    a = ledger.reserve("cloud", 0.06)
    with pytest.raises(BudgetExceeded):
        ledger.reserve("cloud", 0.05)          # 0.06 + 0.05 > 0.10
    ledger.settle(a, 0.02)                      # the real cost was lower
    b = ledger.reserve("cloud", 0.05)
    ledger.release(b)                           # that call failed
    assert ledger.spent_today() == pytest.approx(0.02)
    ledger.note("claude_cli", 5.0, 100)         # subscription calls never count
    assert ledger.spent_today() == pytest.approx(0.02)
    assert ledger.summary()["left_usd"] == pytest.approx(0.08)


def test_the_cap_holds_across_ledger_instances(tmp_path):
    DailyLedger(tmp_path / "b.sqlite3", cap_usd=0.10).reserve("cloud", 0.09)
    with pytest.raises(BudgetExceeded):
        DailyLedger(tmp_path / "b.sqlite3", cap_usd=0.10).reserve("cloud", 0.02)


def test_concurrent_spenders_never_pass_the_cap(tmp_path):
    path = tmp_path / "b.sqlite3"
    DailyLedger(path, cap_usd=0.10)
    ok, refused = [], []
    start = threading.Barrier(25)

    def spend():
        ledger = DailyLedger(path, cap_usd=0.10)  # its own connection, like another process
        start.wait()
        try:
            ok.append(ledger.reserve("cloud", 0.01))
        except BudgetExceeded:
            refused.append(1)

    threads = [threading.Thread(target=spend) for _ in range(25)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(ok) == 10 and len(refused) == 15
    assert DailyLedger(path, cap_usd=0.10).spent_today() == pytest.approx(0.10)


def test_a_day_is_a_dublin_calendar_day(tmp_path):
    # 23:30 UTC on 1 July is 00:30 on 2 July in Dublin (summer time): a new day, a fresh cap
    clock = [at("2026-07-01T22:30:00")]
    ledger = DailyLedger(tmp_path / "b.sqlite3", cap_usd=0.05, clock=lambda: clock[0])
    assert ledger.day() == "2026-07-01"
    ledger.reserve("cloud", 0.05)
    with pytest.raises(BudgetExceeded):
        ledger.reserve("cloud", 0.01)
    clock[0] = at("2026-07-01T23:30:00")
    assert ledger.day() == "2026-07-02"
    ledger.reserve("cloud", 0.05)


# ---------------------------------------------------------------- Tier 4 engine
def cloud(settings, ledger, inner):
    return BudgetedCloudEngine(settings, ledger, inner_factory=lambda: inner)


MSG = [Message(role=Role.USER, content="x" * 3000)]


def test_unpriced_models_are_refused(tmp_path):
    s = Settings(home=tmp_path / "h", cloud_model="made-up-model-9")
    inner = FakeEngine("api")
    with pytest.raises(TierRefused, match="no known price"):
        cloud(s, DailyLedger(tmp_path / "b.sqlite3", cap_usd=5), inner).generate(MSG)
    assert inner.calls == []


def test_owner_price_override_and_the_estimate_counts_the_longest_answer(tmp_path):
    s = Settings(home=tmp_path / "h", cloud_model="made-up-model-9", cloud_price=(10.0, 100.0))
    ledger = DailyLedger(tmp_path / "b.sqlite3", cap_usd=0.05)
    inner = FakeEngine("api", {"content": "hi", "model": "m",
                               "usage": {"prompt_tokens": 1000, "completion_tokens": 20, "total_tokens": 1020}})
    # estimate: (3000/3 + 16) * 10/1e6 + 1024 * 100/1e6 = 0.01016 + 0.1024 > 0.05 cap
    with pytest.raises(TierRefused, match="would pass the daily cap"):
        cloud(s, ledger, inner).generate(MSG, max_tokens=1024)
    assert inner.calls == []
    result = cloud(s, ledger, inner).generate(MSG, max_tokens=200)   # 0.01016 + 0.02 fits
    assert result["cost_usd"] == pytest.approx((1000 * 10 + 20 * 100) / 1e6)
    assert ledger.spent_today() == pytest.approx(0.012)


def test_a_failed_call_releases_its_booking(tmp_path):
    s = Settings(home=tmp_path / "h", cloud_model="gpt-4o-mini")
    ledger = DailyLedger(tmp_path / "b.sqlite3", cap_usd=1)
    with pytest.raises(RuntimeError):
        cloud(s, ledger, FakeEngine("api", RuntimeError("HTTP 500"))).generate(MSG)
    assert ledger.spent_today() == 0


def test_openjarvis_prices_known_models():
    assert price_for("gpt-4o-mini", None) == (0.15, 0.60)
    assert price_for("no-such-model", None) is None
