"""Tier 2 bridge: the real recorded stream, the safety flags, a clean environment, stdin only (SDT-JRV-001)."""
from __future__ import annotations

from dataclasses import replace

import pytest
from openjarvis.core.types import Message, Role

from app.providers.claude_cli import ClaudeCLIEngine, parse_stream
from app.providers.errors import TierQuotaExhausted, TierUnavailable

from conftest import FIXTURES, stream_with

OK = (FIXTURES / "claude_stream_ok.jsonl").read_text(encoding="utf-8")
MSGS = [Message(role=Role.SYSTEM, content="Be terse."), Message(role=Role.USER, content="Reply with exactly: ok")]


def rejected(event):
    event["rate_limit_info"]["status"] = "rejected"
    return event


# ---------------------------------------------------------------- parsing (no process)
def test_the_real_recorded_stream_parses():
    r = parse_stream(OK, 0, "", requested_model="claude-cli/haiku")
    assert r["content"] == "ok" and r["finish_reason"] == "stop"
    assert r["model"] == "claude-haiku-5-5"                      # what the CLI reported it ran
    assert r["usage"] == {"prompt_tokens": 790, "completion_tokens": 4, "total_tokens": 794}
    assert r["cost_usd"] == 0.0 and r["notional_cost_usd"] == pytest.approx(0.0001598)
    assert r["quota"] == {"status": "allowed", "window": "five_hour", "resets_at": 1795959000, "utilization": 0.11}


def test_a_rejected_rate_limit_event_is_a_quota_signal_with_the_reset_time():
    with pytest.raises(TierQuotaExhausted) as e:
        parse_stream(stream_with(rate_limit_event=rejected), 1, "", requested_model="m")
    assert e.value.resets_at == 1795959000 and e.value.window == "five_hour"


@pytest.mark.parametrize("change", [
    lambda r: {**r, "is_error": True, "subtype": "error_during_execution", "api_error_status": 429, "result": ""},
    lambda r: {**r, "is_error": True, "subtype": "success", "result": "Claude AI usage limit reached|1795959000"},
    lambda r: {**r, "is_error": True, "result": "You've hit your limit · resets 3am"},
])
def test_limit_errors_in_the_result_are_quota_signals(change):
    with pytest.raises(TierQuotaExhausted):
        parse_stream(stream_with(result=change), 1, "", requested_model="m")


def test_other_errors_are_unavailable():
    with pytest.raises(TierUnavailable, match="Claude CLI error"):
        parse_stream(stream_with(result=lambda r: {**r, "is_error": True, "result": "Invalid model"}), 1, "",
                     requested_model="m")
    with pytest.raises(TierUnavailable, match="without a result"):
        parse_stream("not json\n", 1, "Error: not logged in", requested_model="m")


# ---------------------------------------------------------------- the process (stand-in CLI)
def test_flags_stdin_workdir_and_a_clean_environment(settings, fake_cli, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-real")
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "parent-session")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    got = fake_cli(FIXTURES / "claude_stream_ok.jsonl")
    result = ClaudeCLIEngine(settings).generate(MSGS, model="claude-cli/haiku")
    seen = got()
    assert result["content"] == "ok"
    argv = seen["argv"]
    for flag in ("-p", "--restricted", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"):
        assert flag in argv
    assert argv[argv.index("--tools") + 1] == ""                       # no tools at all
    assert argv[argv.index("--output-format") + 1] == "stream-json" and "--verbose" in argv
    assert argv[argv.index("--model") + 1] == "haiku"
    assert argv[argv.index("--system-prompt") + 1] == "Be terse."
    assert "--bare" not in argv                                        # would skip the subscription login
    assert "Reply with exactly: ok" not in " ".join(argv) and seen["stdin"] == "Reply with exactly: ok"
    assert seen["cwd"].endswith("cli-workdir")
    leaked = [n for n in seen["env_names"] if n.upper().startswith(("ANTHROPIC_", "CLAUDE")) or n == "OPENAI_API_KEY"]
    assert leaked == []
    assert any(n.upper() in ("USERPROFILE", "HOME") for n in seen["env_names"])  # the CLI's login stays reachable


def test_a_cmd_shim_gets_the_instructions_on_stdin_not_its_command_line(settings, fake_cli):
    engine = ClaudeCLIEngine(replace(settings, claude_cmd=("C:/npm/claude.cmd",)))
    args, on_stdin = engine.args("claude-cli/sonnet", "Be terse & safe | ok")
    assert "--system-prompt" not in args and on_stdin == "Be terse & safe | ok"


def test_a_conversation_becomes_one_prompt(settings, fake_cli):
    got = fake_cli(FIXTURES / "claude_stream_ok.jsonl")
    ClaudeCLIEngine(settings).generate([Message(role=Role.USER, content="first"),
                                        Message(role=Role.ASSISTANT, content="answer"),
                                        Message(role=Role.USER, content="second")], model="claude-cli/sonnet")
    stdin = got()["stdin"]
    assert stdin.index("Owner: first") < stdin.index("You: answer") < stdin.index("Owner: second")


def test_a_hanging_cli_is_stopped(settings, fake_cli):
    fake_cli(FIXTURES / "claude_stream_ok.jsonl", sleep=10)
    with pytest.raises(TierUnavailable, match="no answer within"):
        ClaudeCLIEngine(replace(settings, cli_timeout_s=1)).generate(MSGS, model="claude-cli/haiku")


def test_missing_cli_and_odd_model_names(settings):
    with pytest.raises(TierUnavailable, match="not found"):
        ClaudeCLIEngine(replace(settings, claude_cmd=())).generate(MSGS, model="claude-cli/haiku")
    with pytest.raises(TierUnavailable, match="not found"):
        ClaudeCLIEngine(replace(settings, claude_cmd=("C:/no/such/claude.exe",))).generate(MSGS, model="claude-cli/x")
    with pytest.raises(TierUnavailable, match="refusing model name"):
        ClaudeCLIEngine(settings).generate(MSGS, model="claude-cli/haiku --dangerously-skip-permissions")
    assert ClaudeCLIEngine(replace(settings, claude_cmd=())).health() is False
    assert ClaudeCLIEngine(settings).health() is True  # the stand-in's interpreter exists


def test_exit_code_with_a_limit_message_on_the_real_shape(settings, fake_cli):
    fake_cli(stream_with(rate_limit_event=rejected), exit_code=1)
    with pytest.raises(TierQuotaExhausted):
        ClaudeCLIEngine(settings).generate(MSGS, model="claude-cli/haiku")
