"""The router: policies, failover, breakers, the owner gate and the owner's reserve (SDT-JRV-001)."""
from __future__ import annotations

import pytest
from openjarvis.core.types import Message, Role

from app.core.budget import DailyLedger
from app.core.owner import Caller
from app.providers.cloud import BudgetedCloudEngine
from app.providers.errors import NoTierAvailable, TierQuotaExhausted, TierRefused, TierUnavailable
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, HybridRouterEngine, Tier

from conftest import FakeEngine

OWNER = Caller(owner=True, via="test-owner")
VISITOR = Caller(owner=False, via="test-visitor")
DAEMON = Caller(owner=True, via="test-daemon", automated=True)
MSG = [Message(role=Role.USER, content="hello")]


class Clock:
    def __init__(self, t: float = 1_800_000_000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def make(local=None, claude=None, agy=None, cloud=None, *, clock=None, **kw):
    engines = {LOCAL: local or FakeEngine(LOCAL), CLAUDE: claude or FakeEngine(CLAUDE),
               AGY: agy or FakeEngine(AGY), CLOUD: cloud or FakeEngine(CLOUD)}
    tiers = [Tier(name, e, lambda policy, n=name: f"{n}-model-{policy}") for name, e in engines.items()]
    return HybridRouterEngine(tiers, clock=clock or Clock(), **kw), engines


def ask(router, policy="quick", caller=OWNER):
    return router.generate(MSG, model=f"sdt/{policy}", jarvis_caller=caller)


# ---------------------------------------------------------------- policies
@pytest.mark.parametrize("policy,first", [("quick", LOCAL), ("deep", CLAUDE), ("research", AGY),
                                          ("background", LOCAL)])
def test_each_policy_starts_with_its_first_tier(policy, first):
    router, engines = make()
    result = ask(router, policy)
    assert result["tier"] == first and result["policy"] == policy and result["attempts"] == []
    assert engines[first].calls[0]["model"] == f"{first}-model-{policy}"


def test_unknown_model_name_is_treated_as_quick():
    router, _ = make()
    assert router.generate(MSG, model="qwen3.5:2b", jarvis_caller=OWNER)["policy"] == "quick"


def test_background_never_spends_the_subscriptions():
    router, engines = make(local=FakeEngine(LOCAL, TierUnavailable("down")),
                           cloud=FakeEngine(CLOUD, TierRefused("cap 0")))
    with pytest.raises(NoTierAvailable) as e:
        ask(router, "background", DAEMON)
    assert [t for t, _ in e.value.attempts] == [LOCAL, CLOUD]
    assert engines[CLAUDE].calls == [] and engines[AGY].calls == []


# ---------------------------------------------------------------- failover
def test_quota_on_claude_fails_over_to_antigravity_and_rests_until_the_reported_reset():
    clock = Clock()
    reset = clock.t + 3600
    claude = FakeEngine(CLAUDE, TierQuotaExhausted("5-hour limit", resets_at=reset, window="five_hour"), "back")
    router, engines = make(claude=claude, clock=clock)
    first = ask(router, "deep")
    assert first["tier"] == AGY and first["attempts"][0][0] == CLAUDE and "limit" in first["attempts"][0][1]
    # while resting, Claude is not even called
    second = ask(router, "deep")
    assert second["tier"] == AGY and "resting until" in second["attempts"][0][1] and len(claude.calls) == 1
    clock.t = reset + 1  # the window reset: Claude is tried again and answers
    assert ask(router, "deep")["tier"] == CLAUDE and len(claude.calls) == 2


def test_quota_without_a_reset_time_rests_fifteen_minutes():
    clock = Clock()
    router, engines = make(claude=FakeEngine(CLAUDE, TierQuotaExhausted("limit"), "back"), clock=clock)
    ask(router, "deep")
    clock.t += 14 * 60
    assert ask(router, "deep")["tier"] == AGY
    clock.t += 2 * 60
    assert ask(router, "deep")["tier"] == CLAUDE


def test_three_failures_open_the_breaker_then_it_backs_off_and_closes_on_success():
    clock = Clock()
    local = FakeEngine(LOCAL, *[TierUnavailable("Ollama not reachable")] * 4, "ok")
    router, _ = make(local=local, clock=clock)
    for _ in range(3):
        assert ask(router)["tier"] == CLAUDE
    assert len(local.calls) == 3
    assert "resting until" in ask(router)["attempts"][0][1] and len(local.calls) == 3  # skipped, not called
    clock.t += 61
    ask(router)                       # 4th failure: rest doubles to 2 minutes
    clock.t += 61
    assert len(local.calls) == 4 and "resting" in ask(router)["attempts"][0][1]
    clock.t += 60
    assert ask(router)["tier"] == LOCAL  # success resets the breaker
    assert router.tiers[LOCAL].breaker.failures == 0


def test_an_unexpected_engine_error_moves_on_instead_of_crashing():
    router, _ = make(local=FakeEngine(LOCAL, ConnectionError("refused")))
    result = ask(router)
    assert result["tier"] == CLAUDE and "ConnectionError" in result["attempts"][0][1]


def test_a_refusal_does_not_count_as_a_failure():
    router, _ = make(cloud=FakeEngine(CLOUD, TierRefused("cap")),
                     local=FakeEngine(LOCAL, TierUnavailable("x")), claude=FakeEngine(CLAUDE, TierUnavailable("x")),
                     agy=FakeEngine(AGY, TierUnavailable("x")))
    for _ in range(5):
        with pytest.raises(NoTierAvailable):
            ask(router)
    assert router.tiers[CLOUD].breaker.failures == 0 and not router.tiers[CLOUD].breaker.resting(router.clock())


def test_no_tier_lists_every_reason_in_order():
    router, _ = make(local=FakeEngine(LOCAL, TierUnavailable("no Ollama")),
                     claude=FakeEngine(CLAUDE, TierUnavailable("no claude")),
                     agy=FakeEngine(AGY, TierUnavailable("no agy")), cloud=FakeEngine(CLOUD, TierRefused("cap 0")))
    with pytest.raises(NoTierAvailable) as e:
        ask(router)
    assert e.value.attempts == [(LOCAL, "no Ollama"), (CLAUDE, "no claude"), (AGY, "no agy"), (CLOUD, "cap 0")]


# ---------------------------------------------------------------- owner gate (R22)
def test_a_visitor_never_reaches_the_subscription_tiers():
    router, engines = make(local=FakeEngine(LOCAL, TierUnavailable("down")))
    with pytest.raises(NoTierAvailable) as e:
        ask(router, "deep", VISITOR)
    assert engines[CLAUDE].calls == [] and engines[AGY].calls == [] and engines[CLOUD].calls == []
    reasons = dict(e.value.attempts)
    assert reasons[CLAUDE] == reasons[AGY] == "owner only (R22)"
    assert "not open to visitors" in reasons[CLOUD]


def test_a_call_that_names_no_caller_is_a_visitor():
    # every OpenJarvis built-in route calls engine.generate without our caller
    router, engines = make(local=FakeEngine(LOCAL, TierUnavailable("down")))
    with pytest.raises(NoTierAvailable):
        router.generate(MSG, model="sdt/deep")
    assert engines[CLAUDE].calls == [] and engines[AGY].calls == []


def test_visitors_may_use_the_paid_tier_only_when_the_owner_allows_it():
    router, engines = make(local=FakeEngine(LOCAL, TierUnavailable("down")), public_cloud=True)
    assert ask(router, "quick", VISITOR)["tier"] == CLOUD
    assert engines[CLAUDE].calls == []


# ---------------------------------------------------------------- the owner's reserve
def busy_claude(util: float, resets_at: float) -> FakeEngine:
    return FakeEngine(CLAUDE, {"content": "ok", "usage": {}, "model": "m",
                               "quota": {"status": "allowed", "window": "five_hour", "resets_at": resets_at,
                                         "utilization": util}})


def test_automated_jobs_leave_the_rest_of_a_busy_claude_window_to_the_owner():
    clock = Clock()
    router, engines = make(claude=busy_claude(0.85, clock.t + 600), clock=clock)
    assert ask(router, "deep", OWNER)["tier"] == CLAUDE        # Claude reports 85% used
    daemon = ask(router, "deep", DAEMON)
    assert daemon["tier"] == AGY and "kept for the owner" in daemon["attempts"][0][1]
    assert ask(router, "deep", OWNER)["tier"] == CLAUDE        # the owner still gets it
    clock.t += 601                                              # window reset: jobs may use it again
    assert ask(router, "deep", DAEMON)["tier"] == CLAUDE


def test_below_the_reserve_automated_jobs_use_claude():
    clock = Clock()
    router, _ = make(claude=busy_claude(0.5, clock.t + 600), clock=clock)
    ask(router, "deep", OWNER)
    assert ask(router, "deep", DAEMON)["tier"] == CLAUDE


# ---------------------------------------------------------------- no silent cloud (RES-001 §5 risk 2)
def test_local_down_and_a_cloud_key_present_but_cap_zero_means_no_cloud_call(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-real")
    from dataclasses import replace
    priced = replace(settings, cloud_model="gpt-4o-mini")  # a real, priced model is chosen: only the cap stops it
    inner = FakeEngine("real-cloud")
    ledger = DailyLedger(tmp_path / "b.sqlite3", cap_usd=0)
    cloud = BudgetedCloudEngine(priced, ledger, inner_factory=lambda: inner)
    router, _ = make(local=FakeEngine(LOCAL, TierUnavailable("Ollama not reachable")), cloud=cloud)
    for caller in (DAEMON, OWNER):
        with pytest.raises(NoTierAvailable) as e:
            ask(router, "background", caller)
        assert "daily cap is 0" in dict(e.value.attempts)[CLOUD]
    assert inner.calls == []


def test_status_reports_each_tier():
    router, _ = make(agy=FakeEngine(AGY, healthy=False))
    st = router.status()
    assert st["tiers"][AGY]["healthy"] is False and st["tiers"][CLAUDE]["owner_only"] is True
    assert st["policies"]["background"] == [LOCAL, CLOUD]
