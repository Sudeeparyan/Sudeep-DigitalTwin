"""What the two subscription-CLI bridges share (SDT-JRV-001): a clean environment, a safe way to run the CLI, and
turning a chat into one prompt.

Rules the bridges keep:
- The prompt goes in on **stdin**, never on the command line (no length limit, nothing for a shell to interpret).
- Paid API keys are **removed** from the child's environment, so the CLI uses the owner's logged-in subscription and
  never bills an API key behind the daily cap (R18). The variables of any Claude Code session that started Jarvis are
  removed too, so the child is a fresh, independent session.
- The CLI runs in an empty work folder inside the Jarvis home, so no project's instructions or settings load.
- OpenJarvis's ``build_safe_env`` is not used: it drops ``USERPROFILE``/``APPDATA``, where the CLIs keep their login
  (RES-001 §3.1).
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Sequence

from openjarvis.core.types import Message, Role

from .errors import TierUnavailable

STRIP_PREFIXES = ("CLAUDE", "ANTHROPIC_")
STRIP_EXACT = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS",
               "OPENAI_API_KEY", "OPENROUTER_API_KEY")


def clean_env(base: Mapping[str, str] | None = None) -> dict[str, str]:
    base = os.environ if base is None else base
    return {k: v for k, v in base.items()
            if not k.upper().startswith(STRIP_PREFIXES) and k.upper() not in STRIP_EXACT}


def is_shell_shim(cmd: Sequence[str]) -> bool:
    """npm installs Windows CLIs as .cmd files, which cmd.exe parses: an argument with & | < > would be a command."""
    return bool(cmd) and Path(cmd[0]).suffix.lower() in (".cmd", ".bat")


def flatten(messages: Iterable[Message]) -> tuple[str, str]:
    """(system prompt, conversation as one prompt). The last user turn comes last."""
    system: list[str] = []
    turns: list[tuple[str, str]] = []
    for m in messages:
        role = m.role.value if isinstance(m.role, Role) else str(m.role)
        text = m.content or ""
        if role == "system":
            system.append(text)
        elif text:
            turns.append((role, text))
    if len(turns) == 1 and turns[0][0] == "user":
        return "\n\n".join(system), turns[0][1]
    lines = [f"{'Owner' if role == 'user' else 'You'}: {text}" for role, text in turns]
    return "\n\n".join(system), "Conversation so far:\n\n" + "\n\n".join(lines) + "\n\nReply to the owner's last message."


@dataclass
class Completed:
    returncode: int
    stdout: str
    stderr: str


def run_cli(args: Sequence[str], *, stdin_text: str, cwd: Path, timeout_s: float, name: str) -> Completed:
    try:
        proc = subprocess.run(list(args), input=stdin_text, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", cwd=str(cwd), env=clean_env(), timeout=timeout_s,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        raise TierUnavailable(f"{name} not found at {args[0]}") from None
    except subprocess.TimeoutExpired:
        raise TierUnavailable(f"{name} gave no answer within {timeout_s:.0f} s; it was stopped") from None
    except OSError as e:
        raise TierUnavailable(f"{name} could not start: {e}") from None
    return Completed(proc.returncode, proc.stdout or "", proc.stderr or "")
