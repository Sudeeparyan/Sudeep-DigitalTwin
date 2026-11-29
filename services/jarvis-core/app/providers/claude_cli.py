"""Tier 2: the owner's Claude subscription through the Claude CLI (SDT-JRV-001, ADR-006, R22).

Command (checked live 2026-11-29 with Claude Code 2.1.332; output shape recorded in ``tests/fixtures``)::

    claude -p --output-format stream-json --verbose --restricted --tools "" --strict-mcp-config
           --disable-slash-commands --no-session-persistence --model <alias> [--system-prompt <text>]   < prompt

- ``--restricted --tools ""`` leaves Claude no tools at all and ignores user, project and local settings files, so
  no hooks or MCP servers of the owner's own Claude Code setup run; ``--strict-mcp-config`` skips MCP servers too.
- Not ``--bare``: that mode never reads the subscription login (``claude --help``), only an API key.
- The live init event showed ``apiKeySource: none``, ``tools: []`` and ``mcp_servers: []``.

Quota signal: every call emits a ``rate_limit_event`` whose ``rate_limit_info`` has ``status`` ("allowed" seen live),
``resetsAt`` (epoch seconds), ``rateLimitType`` (e.g. "five_hour") and ``unifiedWindows`` with each window's
``utilization``. ``status == "rejected"`` means the limit is reached (the rejected shape was not seen live; the parser
also treats a result error with HTTP 429 or "limit" wording as the same signal).
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Any, AsyncIterator, Dict, List, Sequence

from openjarvis.core.registry import EngineRegistry
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from ..core.settings import MODEL_NAME, Settings
from .cli_common import flatten, is_shell_shim, run_cli
from .errors import TierQuotaExhausted, TierUnavailable

PREFIX = "claude-cli/"
LIMIT_WORDS = re.compile(r"usage limit|rate limit|limit reached|hit your limit|out of (extra )?usage|quota", re.I)


def _events(stdout: str) -> list[dict]:
    out = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def quota_from(info: dict | None) -> dict | None:
    if not info:
        return None
    window = info.get("rateLimitType")
    windows = info.get("unifiedWindows") or {}
    util = None
    if window and isinstance(windows.get(window), dict):
        util = windows[window].get("utilization")
    if util is None and windows:
        util = max((w.get("utilization") or 0) for w in windows.values() if isinstance(w, dict))
    return {"status": info.get("status"), "window": window, "resets_at": info.get("resetsAt"),
            "utilization": util}


def parse_stream(stdout: str, returncode: int, stderr: str, *, requested_model: str) -> Dict[str, Any]:
    events = _events(stdout)
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    rate = next((e.get("rate_limit_info") for e in reversed(events) if e.get("type") == "rate_limit_event"), None)
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    quota = quota_from(rate)

    if quota and quota["status"] == "rejected":
        raise TierQuotaExhausted(f"Claude subscription limit reached ({quota['window'] or 'unknown window'})",
                                 resets_at=quota["resets_at"], window=quota["window"])
    if result is None:
        tail = (stderr or stdout).strip()[-300:]
        raise TierUnavailable(f"Claude CLI ended without a result (exit {returncode}): {tail}")
    if result.get("is_error"):
        text = str(result.get("result") or "")
        if result.get("api_error_status") == 429 or LIMIT_WORDS.search(text):
            raise TierQuotaExhausted(f"Claude subscription limit reached: {text[:200]}",
                                     resets_at=quota["resets_at"] if quota else None,
                                     window=quota["window"] if quota else None)
        raise TierUnavailable(f"Claude CLI error ({result.get('subtype')}): {text[:300]}")

    content = result.get("result")
    if content is None:
        blocks = [b for e in events if e.get("type") == "assistant"
                  for b in (e.get("message") or {}).get("content") or [] if b.get("type") == "text"]
        content = "".join(b.get("text", "") for b in blocks)
    usage = result.get("usage") or {}
    prompt_tokens = sum(int(usage.get(k) or 0) for k in
                        ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    completion_tokens = int(usage.get("output_tokens") or 0)
    stop = result.get("stop_reason")
    return {
        "content": content,
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                  "total_tokens": prompt_tokens + completion_tokens},
        "model": init.get("model") or requested_model,
        "finish_reason": "stop" if stop in (None, "end_turn") else stop,
        "cost_usd": 0.0,  # a subscription call costs the owner nothing per call
        "notional_cost_usd": float(result.get("total_cost_usd") or 0.0),
        "quota": quota,
    }


@EngineRegistry.register("sdt_claude_cli")
class ClaudeCLIEngine(InferenceEngine):
    engine_id = "sdt_claude_cli"
    is_cloud = True  # the text leaves this machine for Anthropic

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings.from_env()

    @property
    def command(self) -> tuple[str, ...]:
        return self.settings.claude_cmd

    def health(self) -> bool:
        from pathlib import Path
        return bool(self.command) and Path(self.command[0]).exists()

    def list_models(self) -> List[str]:
        return sorted({PREFIX + m for m in self.settings.claude_models.values()})

    def can_serve(self, model: str) -> bool:
        return model.startswith(PREFIX)

    def args(self, model: str, system: str) -> tuple[list[str], str | None]:
        alias = model[len(PREFIX):] if model.startswith(PREFIX) else model
        if not MODEL_NAME.match(alias):
            raise TierUnavailable(f"refusing model name {alias!r}")
        args = [*self.command, "-p", "--output-format", "stream-json", "--verbose", "--restricted", "--tools", "",
                "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence", "--model", alias]
        if system and not is_shell_shim(self.command):
            return [*args, "--system-prompt", system], None
        return args, system or None  # a .cmd shim gets the instructions on stdin, never on its command line

    def generate(self, messages: Sequence[Message], *, model: str, temperature: float = 0.7,
                 max_tokens: int = 1024, **kwargs: Any) -> Dict[str, Any]:
        if not self.command:
            raise TierUnavailable("Claude CLI not found (not on PATH, not in the Claude Code VS Code extension)")
        system, prompt = flatten(messages)
        args, system_on_stdin = self.args(model, system)
        if system_on_stdin:
            prompt = f"Instructions:\n{system_on_stdin}\n\nRequest:\n{prompt}"
        done = run_cli(args, stdin_text=prompt, cwd=self.settings.home / "cli-workdir",
                       timeout_s=self.settings.cli_timeout_s, name="Claude CLI")
        return parse_stream(done.stdout, done.returncode, done.stderr, requested_model=model)

    async def stream(self, messages: Sequence[Message], *, model: str, temperature: float = 0.7,
                     max_tokens: int = 1024, **kwargs: Any) -> AsyncIterator[str]:
        result = await asyncio.to_thread(self.generate, messages, model=model, temperature=temperature,
                                         max_tokens=max_tokens, **kwargs)
        yield result["content"]
