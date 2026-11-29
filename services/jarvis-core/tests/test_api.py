"""The HTTP API: the owner token, loopback only, visitor preview, and OpenJarvis's own routes (SDT-JRV-001)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.launcher import build_app
from app.providers.errors import TierUnavailable
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier

from conftest import FakeEngine


@pytest.fixture
def world(settings):
    engines = {LOCAL: FakeEngine(LOCAL, TierUnavailable("Ollama not reachable")), CLAUDE: FakeEngine(CLAUDE),
               AGY: FakeEngine(AGY), CLOUD: FakeEngine(CLOUD)}

    def tiers(s, ledger):
        return [Tier(n, e, lambda policy, n=n: f"{n}-{policy}") for n, e in engines.items()]

    app = build_app(settings, tiers=tiers)
    token = app.state.jarvis_owner_token
    return app, engines, token


def client(app, host="127.0.0.1"):
    return TestClient(app, client=(host, 50000))


def owner(token):
    return {"Authorization": f"Bearer {token}"}


def test_the_token_lives_in_the_home_and_is_long(settings, world):
    _, _, token = world
    assert len(token) >= 40
    assert (settings.home / "owner-token").read_text(encoding="utf-8").strip() == token


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong-token"}, {"Authorization": "Basic x"}])
def test_without_the_token_every_v1_route_is_closed(world, headers):
    app, engines, _ = world
    c = client(app)
    for method, path, body in [("post", "/v1/jarvis/ask", {"prompt": "hi"}), ("get", "/v1/jarvis/status", None),
                               ("post", "/v1/chat/completions", {"model": "sdt/deep",
                                                                 "messages": [{"role": "user", "content": "hi"}]})]:
        r = getattr(c, method)(path, json=body, headers=headers) if body else getattr(c, method)(path, headers=headers)
        assert r.status_code == 401, (path, r.status_code, r.text)
    assert all(e.calls == [] for e in engines.values())


def test_the_owner_on_this_machine_reaches_claude(world):
    app, engines, token = world
    r = client(app).post("/v1/jarvis/ask", json={"prompt": "hi", "policy": "deep"}, headers=owner(token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["tier"] == CLAUDE and body["caller"] == "owner" and body["answer"] == "claude_cli: answer"
    assert engines[CLAUDE].calls[0]["model"] == "claude_cli-deep"


def test_quick_requests_fall_over_from_local_and_say_why(world):
    app, _, token = world
    body = client(app).post("/v1/jarvis/ask", json={"prompt": "hi"}, headers=owner(token)).json()
    assert body["tier"] == CLAUDE and body["attempts"] == [{"tier": LOCAL, "reason": "Ollama not reachable"}]


def test_the_token_from_another_machine_is_only_a_visitor(world):
    app, engines, token = world
    c = client(app, host="100.64.0.7")  # e.g. a phone over Tailscale: passkeys come with SDT-PRV-001
    r = c.post("/v1/jarvis/ask", json={"prompt": "hi", "policy": "deep"}, headers=owner(token))
    assert r.status_code == 503 and engines[CLAUDE].calls == [] and engines[AGY].calls == []
    reasons = {a["tier"]: a["reason"] for a in r.json()["detail"]["attempts"]}
    assert reasons[CLAUDE] == "owner only (R22)"
    assert c.get("/v1/jarvis/status", headers=owner(token)).status_code == 403


def test_the_owner_can_preview_what_a_visitor_gets(world):
    app, engines, token = world
    r = client(app).post("/v1/jarvis/ask", json={"prompt": "hi", "policy": "deep", "as_visitor": True},
                         headers=owner(token))
    assert r.status_code == 503 and engines[CLAUDE].calls == []


def test_openjarvis_builtin_chat_route_never_reaches_the_subscriptions(world):
    app, engines, token = world
    r = client(app).post("/v1/chat/completions", headers=owner(token),
                         json={"model": "sdt/deep", "messages": [{"role": "user", "content": "hi"}]})
    # the built-in route names no caller, so the router treats it as a visitor: only local, which is down here
    assert engines[CLAUDE].calls == [] and engines[AGY].calls == [] and engines[CLOUD].calls == []
    assert engines[LOCAL].calls, "the route did reach the router"
    assert r.status_code == 503
    reasons = {a["tier"]: a["reason"] for a in r.json()["detail"]["attempts"]}
    assert reasons[CLAUDE] == reasons[AGY] == "owner only (R22)"


def test_status_shows_tiers_and_budget(world):
    app, _, token = world
    body = client(app).get("/v1/jarvis/status", headers=owner(token)).json()
    assert set(body["router"]["tiers"]) == {LOCAL, CLAUDE, AGY, CLOUD}
    assert body["budget"]["cap_usd"] == 0


def test_answers_are_noted_in_the_ledger_but_never_counted(world):
    app, _, token = world
    client(app).post("/v1/jarvis/ask", json={"prompt": "hi", "policy": "deep"}, headers=owner(token))
    budget = app.state.jarvis_ledger.summary()
    assert budget["spent_usd"] == 0 and {"tier": CLAUDE, "kind": "notional", "calls": 1, "usd": 0.0,
                                         "tokens": 2} in budget["by_tier"]


def test_input_limits(world):
    app, _, token = world
    c = client(app)
    assert c.post("/v1/jarvis/ask", json={"prompt": ""}, headers=owner(token)).status_code == 422
    assert c.post("/v1/jarvis/ask", json={"prompt": "x", "policy": "unlimited"}, headers=owner(token)).status_code == 422
    assert c.post("/v1/jarvis/ask", json={"prompt": "x", "max_tokens": 10**6}, headers=owner(token)).status_code == 422
