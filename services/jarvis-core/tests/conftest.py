"""Shared test helpers. Every test gets its own Jarvis home in the system temp folder (never in the repo)."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any, Callable

import pytest
from openjarvis.engine._stubs import InferenceEngine

from app.core.settings import Settings

FIXTURES = Path(__file__).parent / "fixtures"
FAKE_CLI = FIXTURES / "fake_cli.py"
VAULT_FIXTURE = FIXTURES / "vault"  # fictional; copied per test, because a vault inside the repo must be git-ignored


@pytest.fixture(autouse=True)
def isolated_openjarvis(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENJARVIS_HOME", str(tmp_path / "openjarvis"))
    monkeypatch.setenv("OPENJARVIS_NO_UPDATE_CHECK", "1")


@pytest.fixture
def vault(tmp_path) -> Path:
    """A fresh copy of the fictional fixture vault, outside the repository."""
    path = tmp_path / "vault"
    shutil.copytree(VAULT_FIXTURE, path)
    return path


@pytest.fixture
def settings(tmp_path, vault) -> Settings:
    s = Settings(home=tmp_path / "jarvis-home", claude_cmd=(sys.executable, str(FAKE_CLI)),
                 agy_cmd=(sys.executable, str(FAKE_CLI)), cli_timeout_s=30, vault=vault,
                 embed_model="", memory_sync_s=0)  # no Ollama probe in tests; the watcher is started explicitly
    s.validate()
    s.ensure_home()
    return s


@pytest.fixture
def fake_cli(tmp_path, monkeypatch):
    """Configure the stand-in CLI; returns a function that reads back what it received."""
    record = tmp_path / "fake-cli-record.json"
    monkeypatch.setenv("FAKE_CLI_RECORD", str(record))

    def configure(output: Path | str | None = None, *, exit_code: int = 0, sleep: float = 0) -> Callable[[], dict]:
        if isinstance(output, str):
            path = tmp_path / "fake-cli-output.jsonl"
            path.write_text(output, encoding="utf-8")
            output = path
        monkeypatch.setenv("FAKE_CLI_OUTPUT", str(output) if output else "")
        monkeypatch.setenv("FAKE_CLI_EXIT", str(exit_code))
        monkeypatch.setenv("FAKE_CLI_SLEEP", str(sleep))
        return lambda: json.loads(record.read_text(encoding="utf-8"))

    return configure


def stream_with(**changes: Any) -> str:
    """The real recorded Claude stream with some events changed (for the cases not seen live)."""
    lines = []
    for line in (FIXTURES / "claude_stream_ok.jsonl").read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        change = changes.get(event["type"])
        if change is None and event["type"] in changes:
            continue  # drop this event
        if callable(change):
            event = change(event)
        lines.append(json.dumps(event))
    return "\n".join(lines) + "\n"


class FakeEngine(InferenceEngine):
    """An engine that answers, or raises, from a script; records every call."""

    engine_id = "fake"

    def __init__(self, name: str, *outcomes: Any, healthy: bool = True) -> None:
        self.name = name
        self.outcomes = list(outcomes) or ["answer"]
        self.calls: list[dict] = []
        self.healthy = healthy

    def generate(self, messages, *, model, temperature=0.7, max_tokens=1024, **kwargs):
        self.calls.append({"model": model, "max_tokens": max_tokens, "kwargs": kwargs, "messages": list(messages)})
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, BaseException):
            raise outcome
        if isinstance(outcome, dict):
            return outcome
        return {"content": f"{self.name}: {outcome}", "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                                                                   "total_tokens": 2}, "model": model}

    async def stream(self, messages, *, model, temperature=0.7, max_tokens=1024, **kwargs):
        yield self.generate(messages, model=model)["content"]

    def list_models(self):
        return [self.name]

    def health(self):
        return self.healthy
