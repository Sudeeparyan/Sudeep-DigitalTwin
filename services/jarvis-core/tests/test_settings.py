"""Settings that would be unsafe are refused (SDT-JRV-001)."""
from __future__ import annotations

import pytest

from app.core.settings import REPO_ROOT, Settings, SettingsError


def env(tmp_path, **extra):
    return {"JARVIS_HOME": str(tmp_path / "h"), "JARVIS_CLAUDE_CMD": "", "JARVIS_AGY_CMD": "", **extra}


def test_defaults_are_safe(tmp_path):
    s = Settings.from_env(env(tmp_path))
    assert s.daily_cap_usd == 0 and s.public_cloud is False and s.cloud_model == ""
    assert s.claude_models["background"] == "haiku" and s.port == 8040


@pytest.mark.parametrize("home", [REPO_ROOT, REPO_ROOT / "docs" / "jarvis", REPO_ROOT / "services"])
def test_a_home_inside_the_repository_is_refused(home):
    with pytest.raises(SettingsError, match="inside the repository"):
        Settings.from_env({"JARVIS_HOME": str(home), "JARVIS_CLAUDE_CMD": "", "JARVIS_AGY_CMD": ""})


@pytest.mark.parametrize("extra,match", [
    ({"JARVIS_DAILY_CAP_USD": "-1"}, "negative"),
    ({"JARVIS_DAILY_CAP_USD": "lots"}, "not a number"),
    ({"JARVIS_CLAUDE_RESERVE": "1.5"}, "between 0 and 1"),
    ({"JARVIS_CLAUDE_MODEL_DEEP": "opus --tools default"}, "characters"),
    ({"JARVIS_CLOUD_PRICE_PER_MTOK": "3"}, "input,output"),
])
def test_bad_values_are_refused(tmp_path, extra, match):
    with pytest.raises(SettingsError, match=match):
        Settings.from_env(env(tmp_path, **extra))


def test_commands_and_prices_parse(tmp_path):
    s = Settings.from_env(env(tmp_path, JARVIS_CLAUDE_CMD="C:/Program Files/x/claude.exe",
                              JARVIS_CLOUD_PRICE_PER_MTOK="3,15", JARVIS_PUBLIC_CLOUD="true"))
    assert s.claude_cmd == ("C:/Program Files/x/claude.exe",) and s.cloud_price == (3.0, 15.0) and s.public_cloud
