"""Unit tests for AuraConfig."""

from __future__ import annotations

import pytest

from aura.core.config import DEFAULT_CONFIG, AuraConfig
from aura.core.exceptions import ConfigError


def test_default_config_values(tmp_config: AuraConfig) -> None:
    """Verify all default configuration fields are populated correctly."""
    assert tmp_config.get("posture", "enabled") is True
    assert tmp_config.get("posture", "check_interval") == 2.0
    assert tmp_config.get("posture", "alert_threshold_angle") == 15
    assert tmp_config.get("hydration", "interval_minutes") == 45
    assert tmp_config.get("hydration", "daily_goal") == 8
    assert tmp_config.get("breaks", "short_interval_minutes") == 20
    assert tmp_config.get("breaks", "short_duration_seconds") == 20
    assert tmp_config.get("breaks", "long_interval_minutes") == 60
    assert tmp_config.get("voice", "wake_word") == "aura"
    assert tmp_config.get("ui", "theme") == "dark"


def test_config_save_load_roundtrip(tmp_dir) -> None:
    """Verify modified settings persist and reload correctly from disk."""
    cfg1 = AuraConfig(str(tmp_dir))
    cfg1.set("hydration", "daily_goal", 12)
    cfg1.set("posture", "alert_threshold_angle", 22.5)
    cfg1.set("ui", "theme", "light")

    # Load in new instance
    cfg2 = AuraConfig(str(tmp_dir))
    assert cfg2.get("hydration", "daily_goal") == 12
    assert cfg2.get("posture", "alert_threshold_angle") == 22.5
    assert cfg2.get("ui", "theme") == "light"


def test_config_validation_valid(tmp_config: AuraConfig) -> None:
    """Verify valid values pass validation without errors."""
    tmp_config.set("posture", "check_interval", 1.5)
    tmp_config.set("breaks", "idle_threshold_seconds", 180)
    tmp_config.set("voice", "tts_enabled", False)
    assert tmp_config.get("posture", "check_interval") == 1.5
    assert tmp_config.get("breaks", "idle_threshold_seconds") == 180
    assert tmp_config.get("voice", "tts_enabled") is False


def test_config_validation_invalid(tmp_config: AuraConfig) -> None:
    """Verify out-of-range or invalid types raise ConfigError."""
    # Negative interval
    with pytest.raises(ConfigError):
        tmp_config.set("posture", "check_interval", -1.0)

    # Zero daily goal
    with pytest.raises(ConfigError):
        tmp_config.set("hydration", "daily_goal", 0)

    # Invalid theme
    with pytest.raises(ConfigError):
        tmp_config.set("ui", "theme", "neon-pink")

    # Wrong type
    with pytest.raises(ConfigError):
        tmp_config.set("breaks", "enabled", "yes")


def test_config_reset_defaults(tmp_config: AuraConfig) -> None:
    """Verify reset_defaults restores original baseline values."""
    tmp_config.set("hydration", "daily_goal", 15)
    tmp_config.set("ui", "theme", "light")
    assert tmp_config.get("hydration", "daily_goal") == 15

    tmp_config.reset_defaults()
    assert tmp_config.get("hydration", "daily_goal") == 8
    assert tmp_config.get("ui", "theme") == "dark"


def test_config_get_with_default(tmp_config: AuraConfig) -> None:
    """Verify get returns default when non-existent section/key is queried."""
    assert tmp_config.get("non_existent_section", "foo", default=42) == 42
    assert tmp_config.get("posture", "non_existent_key", default="fallback") == "fallback"
