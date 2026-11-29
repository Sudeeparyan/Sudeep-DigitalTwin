"""Tier 3: the owner's Antigravity subscription through the ``agy`` CLI (SDT-JRV-001, ADR-006, R22).

**Not verified live.** ``agy`` is not installed on the owner's PC (2026-11-29), so the command uses the flags the plan
records from the CLI reference (``agy -p --output-format stream-json``, prompt on stdin) and the parser accepts the
shapes such a stream plausibly has: a final ``{"type": "result", ...}`` event with the text in ``result``,
``response`` or ``text``, or plain text output. ``SDT-RES-003`` records the real output; until then the tests use a
hand-written stream, not a recording, and this tier reports itself unhealthy, so the router skips it.
The preferred route in ADR-006, the ``google-antigravity`` Python SDK, is also left to ``SDT-RES-003``.
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Sequence

from openjarvis.core.registry import EngineRegistry
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from ..core.settings import MODEL_NAME, Settings
from .cli_common import flatten, run_cli
from .errors import TierQuotaExhausted, TierUnavailable

PREFIX = "agy-cli/"
QUOTA_WORDS = re.compile(r"RESOURCE_EXHAUSTED|quota|rate limit|limit reached|\b429\b", re.I)


def parse_output(stdout: str, returncode: int, stderr: str, *, requested_model: str) -> Dict[str, Any]:
    events = []
    for line in stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    errors = [e for e in events if e.get("type") == "error" or e.get("error")]
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    error_text = " ".join(json.dumps(e.get("error", e)) for e in errors) + " " + stderr
    if (result and result.get("is_error")) or errors or (returncode != 0 and not result):
        if QUOTA_WORDS.search(error_text + json.dumps(result or {})):
            raise TierQuotaExhausted(f"Antigravity limit reached: {error_text.strip()[:200]}")
        raise TierUnavailable(f"Antigravity CLI failed (exit {returncode}): {error_text.strip()[:300]}")
    if result is not None:
        content = next((result[k] for k in ("result", "response", "text") if isinstance(result.get(k), str)), None)
    else:
        content = None if events else stdout.strip()
    if not content:
        raise TierUnavailable("Antigravity CLI gave no text")
    usage = (result or {}).get("usage") or {}
    prompt_tokens = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
    completion_tokens = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
    return {"content": content, "model": requested_model, "finish_reason": "stop", "cost_usd": 0.0,
            "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                      "total_tokens": prompt_tokens + completion_tokens}}


@EngineRegistry.register("sdt_agy_cli")
class AntigravityCLIEngine(InferenceEngine):
    engine_id = "sdt_agy_cli"
    is_cloud = True  # the text leaves this machine for Google

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings.from_env()

    @property
    def command(self) -> tuple[str, ...]:
        return self.settings.agy_cmd

    def health(self) -> bool:
        return bool(self.command) and Path(self.command[0]).exists()

    def list_models(self) -> List[str]:
        return [PREFIX + (self.settings.agy_model or "default")]

    def can_serve(self, model: str) -> bool:
        return model.startswith(PREFIX)

    def generate(self, messages: Sequence[Message], *, model: str, temperature: float = 0.7,
                 max_tokens: int = 1024, **kwargs: Any) -> Dict[str, Any]:
        if not self.command:
            raise TierUnavailable("Antigravity CLI (agy) not found on PATH")
        system, prompt = flatten(messages)
        if system:  # no system-prompt flag is verified for agy, so the instructions travel on stdin
            prompt = f"Instructions:\n{system}\n\nRequest:\n{prompt}"
        args = [*self.command, "-p", "--output-format", "stream-json"]
        alias = model[len(PREFIX):] if model.startswith(PREFIX) else model
        if alias and alias != "default":
            if not MODEL_NAME.match(alias):
                raise TierUnavailable(f"refusing model name {alias!r}")
            args += ["--model", alias]
        done = run_cli(args, stdin_text=prompt, cwd=self.settings.home / "cli-workdir",
                       timeout_s=self.settings.cli_timeout_s, name="Antigravity CLI")
        return parse_output(done.stdout, done.returncode, done.stderr, requested_model=model)

    async def stream(self, messages: Sequence[Message], *, model: str, temperature: float = 0.7,
                     max_tokens: int = 1024, **kwargs: Any) -> AsyncIterator[str]:
        result = await asyncio.to_thread(self.generate, messages, model=model, temperature=temperature,
                                         max_tokens=max_tokens, **kwargs)
        yield result["content"]
