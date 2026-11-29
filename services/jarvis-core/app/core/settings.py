"""Where Jarvis keeps its state and what each tier may do (SDT-JRV-001).

Everything comes from ``JARVIS_*`` environment variables, so the launcher, the tests and a Windows Scheduled Task set
it the same way. The owner's limits (daily cap, public cloud switch) live here, never in a file the improvement loop
may edit (R23).
"""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

REPO_ROOT = Path(__file__).resolve().parents[4]  # services/jarvis-core/app/core/settings.py -> repository root
POLICIES = ("quick", "deep", "research", "background")
MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")


class SettingsError(ValueError):
    """A setting that would be unsafe or cannot work; the message says which and why."""


def default_home() -> Path:
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "sdt-jarvis"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "sdt-jarvis"


def find_claude() -> tuple[str, ...]:
    """The Claude CLI: on PATH, or the native binary inside the Claude Code VS Code extension (newest version)."""
    on_path = shutil.which("claude")
    if on_path:
        return (on_path,)
    exe = "claude.exe" if os.name == "nt" else "claude"
    def version(p: Path) -> tuple[int, ...]:
        m = re.search(r"claude-code-(\d+)\.(\d+)\.(\d+)", p.parts[-4])
        return tuple(map(int, m.groups())) if m else (0,)

    found = sorted(Path.home().glob(f".vscode/extensions/anthropic.claude-code-*/resources/native-binary/{exe}"),
                   key=version)
    return (str(found[-1]),) if found else ()


def find_agy() -> tuple[str, ...]:
    on_path = shutil.which("agy")
    return (on_path,) if on_path else ()


def _split_cmd(value: str) -> tuple[str, ...]:
    # A command is one or more parts separated by "|" (e.g. "C:\\Python\\python.exe|fake_claude.py" in tests),
    # so a path with spaces needs no quoting.
    return tuple(part for part in value.split("|") if part)


def _float(env: Mapping[str, str], key: str, default: float) -> float:
    raw = env.get(key)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        raise SettingsError(f"{key}={raw!r} is not a number") from None


def _price(raw: str | None) -> tuple[float, float] | None:
    if not raw:
        return None
    try:
        a, b = (float(x) for x in raw.split(","))
    except ValueError:
        raise SettingsError(f"JARVIS_CLOUD_PRICE_PER_MTOK={raw!r}: write 'input,output' in USD per million tokens") from None
    if a <= 0 or b <= 0:
        raise SettingsError("JARVIS_CLOUD_PRICE_PER_MTOK prices must be positive")
    return a, b


@dataclass(frozen=True)
class Settings:
    home: Path
    port: int = 8040                          # the lead's port range on the board is 8040-8061
    ollama_host: str = "http://127.0.0.1:11434"
    local_model: str = "qwen3.5:2b"           # fits the GTX 1650's 4 GB (RES-001 §4.4)
    claude_cmd: tuple[str, ...] = ()
    claude_models: dict[str, str] = field(default_factory=lambda: {
        "quick": "sonnet", "deep": "opus", "research": "sonnet", "background": "haiku"})
    agy_cmd: tuple[str, ...] = ()
    agy_model: str = ""                       # empty: agy's own default
    cli_timeout_s: float = 180.0
    claude_reserve: float = 0.8               # automated jobs leave the last 20% of a Claude window to the owner
    daily_cap_usd: float = 0.0                # Tier 4 spend per day; 0 means Tier 4 is off
    public_cloud: bool = False                # may a visitor's request use Tier 4 at all?
    cloud_model: str = ""                     # empty: Tier 4 is off
    cloud_price: tuple[float, float] | None = None  # USD per million (input, output) tokens, for models OpenJarvis cannot price
    timezone: str = "Europe/Dublin"
    # Knowledge Vault (SDT-JRV-002)
    vault: Path = field(default_factory=lambda: REPO_ROOT / "private_vault" / "SecondBrain")  # git-ignored (R16)
    embed_model: str = "nomic-embed-text"     # Ollama embedding model; used only once it answers; empty: never
    memory_sync_s: float = 20.0               # serve re-scans the vault this often; 0: never
    whisper_model: str = "base"               # local voice-note transcription: tiny, base or small
    whisper_timeout_s: float = 600.0

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env
        claude = env.get("JARVIS_CLAUDE_CMD")
        agy = env.get("JARVIS_AGY_CMD")
        models = {"quick": "sonnet", "deep": "opus", "research": "sonnet", "background": "haiku"}
        for policy in POLICIES:
            value = env.get(f"JARVIS_CLAUDE_MODEL_{policy.upper()}")
            if value:
                models[policy] = value
        s = cls(
            home=Path(env.get("JARVIS_HOME") or default_home()),
            port=int(env.get("JARVIS_PORT") or 8040),
            ollama_host=env.get("JARVIS_OLLAMA_HOST") or "http://127.0.0.1:11434",
            local_model=env.get("JARVIS_LOCAL_MODEL") or "qwen3.5:2b",
            claude_cmd=_split_cmd(claude) if claude is not None else find_claude(),
            claude_models=models,
            agy_cmd=_split_cmd(agy) if agy is not None else find_agy(),
            agy_model=env.get("JARVIS_AGY_MODEL") or "",
            cli_timeout_s=_float(env, "JARVIS_CLI_TIMEOUT_S", 180.0),
            claude_reserve=_float(env, "JARVIS_CLAUDE_RESERVE", 0.8),
            daily_cap_usd=_float(env, "JARVIS_DAILY_CAP_USD", 0.0),
            public_cloud=(env.get("JARVIS_PUBLIC_CLOUD") or "").lower() in ("1", "true", "yes"),
            cloud_model=env.get("JARVIS_CLOUD_MODEL") or "",
            cloud_price=_price(env.get("JARVIS_CLOUD_PRICE_PER_MTOK")),
            timezone=env.get("JARVIS_TIMEZONE") or "Europe/Dublin",
            vault=Path(env["JARVIS_VAULT"]) if env.get("JARVIS_VAULT") else REPO_ROOT / "private_vault" / "SecondBrain",
            embed_model=env["JARVIS_EMBED_MODEL"] if "JARVIS_EMBED_MODEL" in env else "nomic-embed-text",
            memory_sync_s=_float(env, "JARVIS_MEMORY_SYNC_S", 20.0),
            whisper_model=env.get("JARVIS_WHISPER_MODEL") or "base",
            whisper_timeout_s=_float(env, "JARVIS_WHISPER_TIMEOUT_S", 600.0),
        )
        s.validate()
        return s

    def validate(self) -> None:
        home = self.home.resolve()
        if home == REPO_ROOT or REPO_ROOT in home.parents:
            # The home holds raw conversation text, the owner token and the spend ledger (R16).
            raise SettingsError(f"JARVIS_HOME {home} is inside the repository; choose a folder outside it")
        if self.daily_cap_usd < 0:
            raise SettingsError("JARVIS_DAILY_CAP_USD cannot be negative")
        if not 0 <= self.claude_reserve <= 1:
            raise SettingsError("JARVIS_CLAUDE_RESERVE is a share of the window, between 0 and 1")
        if self.cli_timeout_s <= 0:
            raise SettingsError("JARVIS_CLI_TIMEOUT_S must be positive")
        for name in [*self.claude_models.values(), self.local_model,
                     *filter(None, [self.agy_model, self.cloud_model, self.embed_model])]:
            if not MODEL_NAME.match(name):
                raise SettingsError(f"model name {name!r} has characters a model name never needs")
        if self.memory_sync_s < 0:
            raise SettingsError("JARVIS_MEMORY_SYNC_S cannot be negative (0 turns the watcher off)")
        if self.whisper_model not in ("tiny", "base", "small"):
            raise SettingsError("JARVIS_WHISPER_MODEL is one of tiny, base, small")
        if self.whisper_timeout_s <= 0:
            raise SettingsError("JARVIS_WHISPER_TIMEOUT_S must be positive")
        vault = self.vault.resolve()
        if vault == home or home in vault.parents or vault in home.parents:
            raise SettingsError("JARVIS_VAULT and JARVIS_HOME must be separate folders (the home holds the indexes)")

    def ensure_home(self) -> Path:
        home = self.home.resolve()
        for sub in ("", "openjarvis", "cli-workdir"):
            (home / sub).mkdir(parents=True, exist_ok=True)
        return home
