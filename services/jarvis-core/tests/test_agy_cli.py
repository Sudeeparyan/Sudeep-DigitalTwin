"""Tier 3 bridge on a HAND-WRITTEN stream: agy is not installed, so nothing here is a recording (SDT-RES-003 will
record the real output and replace these cases)."""
from __future__ import annotations

from dataclasses import replace

import pytest
from openjarvis.core.types import Message, Role

from app.providers.antigravity_cli import AntigravityCLIEngine, parse_output
from app.providers.errors import TierQuotaExhausted, TierUnavailable

MSGS = [Message(role=Role.SYSTEM, content="Be terse."), Message(role=Role.USER, content="hi")]


def test_result_event_and_plain_text():
    r = parse_output('{"type":"init"}\n{"type":"result","result":"hello","usage":{"input_tokens":3,"output_tokens":2}}\n',
                     0, "", requested_model="agy-cli/default")
    assert r["content"] == "hello" and r["usage"]["total_tokens"] == 5
    assert parse_output("just text\n", 0, "", requested_model="m")["content"] == "just text"


@pytest.mark.parametrize("out,err", [
    ('{"type":"error","error":{"code":429,"status":"RESOURCE_EXHAUSTED"}}\n', ""),
    ("", "Error: quota exceeded for this account"),
])
def test_quota_shapes(out, err):
    with pytest.raises(TierQuotaExhausted):
        parse_output(out, 1, err, requested_model="m")


def test_other_failures():
    with pytest.raises(TierUnavailable):
        parse_output("", 2, "not logged in", requested_model="m")
    with pytest.raises(TierUnavailable, match="no text"):
        parse_output('{"type":"result","result":""}\n', 0, "", requested_model="m")


def test_process_gets_stdin_and_a_clean_environment(settings, fake_cli, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-real")
    monkeypatch.setenv("GOOGLE_API_KEY", "not-real")
    got = fake_cli('{"type":"result","result":"hello"}\n')
    assert AntigravityCLIEngine(settings).generate(MSGS, model="agy-cli/default")["content"] == "hello"
    seen = got()
    assert seen["argv"] == ["-p", "--output-format", "stream-json"]       # no --model for agy's default
    assert seen["stdin"].startswith("Instructions:\nBe terse.") and seen["stdin"].endswith("hi")
    assert not {"GEMINI_API_KEY", "GOOGLE_API_KEY"} & set(seen["env_names"])


def test_missing_agy_is_unavailable_and_unhealthy(settings):
    engine = AntigravityCLIEngine(replace(settings, agy_cmd=()))
    assert engine.health() is False
    with pytest.raises(TierUnavailable, match="not found"):
        engine.generate(MSGS, model="agy-cli/default")
