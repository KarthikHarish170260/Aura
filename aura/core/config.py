"""Application configuration management for Aura.

Provides :class:`AuraConfig`, a thread-safe configuration store that
persists settings to a JSON file and validates values on every mutation.
"""

from __future__ import annotations

import copy
import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from aura.core.exceptions import ConfigError

logger = logging.getLogger(__name__)

DEFAULT_CONFIG: Dict[str, Dict[str, Any]] = {
    "posture": {
        "enabled": True,
        "check_interval": 2.0,
        "alert_threshold_angle": 15,
        "alert_duration": 4,
        "cooldown": 20,
        "baseline": None,
    },
    "hydration": {
        "enabled": True,
        "interval_minutes": 45,
        "snooze_minutes": 5,
        "daily_goal": 8,
    },
    "breaks": {
        "enabled": True,
        "short_interval_minutes": 20,
        "short_duration_seconds": 20,
        "long_interval_minutes": 60,
        "long_duration_seconds": 300,
        "idle_threshold_seconds": 120,
    },
    "voice": {
        "enabled": True,
        "always_listen": True,
        "asr_engine": "whisper",
        "wake_word": "aura",
        "tts_enabled": True,
        "voice_name": "Susan",
        "push_to_talk_key": "ctrl+alt+a",
    },
    "ui": {
        "theme": "dark",
        "minimize_to_tray": False,
        "close_to_tray": False,
        "start_with_windows": False,
        "render_3d": True,
        "render_cap_fps": 30,
        "reduce_motion": False,
        "low_graphics_mode": False,
    },
    "fatigue": {
        "enabled": True,
        "blink_threshold": 0.21,
        "perclos_threshold": 0.15,
        "alert_duration": 15,
    },
    "context": {
        "enabled": True,
        "dnd_meetings": True,
        "dnd_fullscreen": True,
    },
    "adaptive": {
        "enabled": True,
        "exploration_rate": 0.1,
    },
    "gamification": {
        "enabled": True,
    },
    "llm": {
        "enabled": False,
        "endpoint": "http://localhost:11434",
    },
    "stretch": {
        "enabled": False,
    },
    "privacy": {
        "consent_given": True,
        "db_encryption": False,
    },
}

# Maps (section, key) to (expected_type, validator_fn | None).
# validator_fn receives the value and returns True when valid.
_VALIDATORS: Dict[tuple, tuple] = {
    # posture
    ("posture", "enabled"): (bool, None),
    ("posture", "check_interval"): ((int, float), lambda v: v > 0),
    ("posture", "alert_threshold_angle"): ((int, float), lambda v: v > 0),
    ("posture", "alert_duration"): ((int, float), lambda v: v > 0),
    ("posture", "cooldown"): ((int, float), lambda v: v >= 0),
    ("posture", "baseline"): ((type(None), dict), None),
    # hydration
    ("hydration", "enabled"): (bool, None),
    ("hydration", "interval_minutes"): ((int, float), lambda v: v > 0),
    ("hydration", "snooze_minutes"): ((int, float), lambda v: v > 0),
    ("hydration", "daily_goal"): (int, lambda v: v > 0),
    # breaks
    ("breaks", "enabled"): (bool, None),
    ("breaks", "short_interval_minutes"): ((int, float), lambda v: v > 0),
    ("breaks", "short_duration_seconds"): ((int, float), lambda v: v > 0),
    ("breaks", "long_interval_minutes"): ((int, float), lambda v: v > 0),
    ("breaks", "long_duration_seconds"): ((int, float), lambda v: v > 0),
    ("breaks", "idle_threshold_seconds"): ((int, float), lambda v: v >= 0),
    # voice
    ("voice", "enabled"): (bool, None),
    ("voice", "always_listen"): (bool, None),
    ("voice", "asr_engine"): (str, lambda v: v in ("whisper", "vosk")),
    ("voice", "wake_word"): (str, lambda v: len(v.strip()) > 0),
    ("voice", "tts_enabled"): (bool, None),
    ("voice", "voice_name"): (str, lambda v: len(v.strip()) > 0),
    ("voice", "push_to_talk_key"): (str, lambda v: len(v.strip()) > 0),
    # ui
    ("ui", "theme"): (str, lambda v: v in ("dark", "light", "high_contrast", "system")),
    ("ui", "minimize_to_tray"): (bool, None),
    ("ui", "close_to_tray"): (bool, None),
    ("ui", "start_with_windows"): (bool, None),
    ("ui", "render_3d"): (bool, None),
    ("ui", "render_cap_fps"): (int, lambda v: v in (15, 30, 60)),
    ("ui", "reduce_motion"): (bool, None),
    ("ui", "low_graphics_mode"): (bool, None),
    # fatigue
    ("fatigue", "enabled"): (bool, None),
    ("fatigue", "blink_threshold"): ((int, float), lambda v: 0.0 < v < 1.0),
    ("fatigue", "perclos_threshold"): ((int, float), lambda v: 0.0 < v < 1.0),
    ("fatigue", "alert_duration"): ((int, float), lambda v: v > 0),
    # context
    ("context", "enabled"): (bool, None),
    ("context", "dnd_meetings"): (bool, None),
    ("context", "dnd_fullscreen"): (bool, None),
    # adaptive
    ("adaptive", "enabled"): (bool, None),
    ("adaptive", "exploration_rate"): ((int, float), lambda v: 0.0 <= v <= 1.0),
    # gamification
    ("gamification", "enabled"): (bool, None),
    # llm
    ("llm", "enabled"): (bool, None),
    ("llm", "endpoint"): (str, lambda v: len(v.strip()) > 0),
    # stretch
    ("stretch", "enabled"): (bool, None),
    # privacy
    ("privacy", "consent_given"): (bool, None),
    ("privacy", "db_encryption"): (bool, None),
}


class AuraConfig:
    """Thread-safe application configuration backed by a JSON file.

    Parameters:
        config_dir: Directory where ``config.json`` is stored.  Defaults
            to the current working directory.
    """

    def __init__(self, config_dir: Optional[str] = None) -> None:
        self._lock = threading.Lock()
        if config_dir is None:
            self._config_path = Path("config.json")
        else:
            self._config_path = Path(config_dir) / "config.json"
        self._data: Dict[str, Dict[str, Any]] = copy.deepcopy(DEFAULT_CONFIG)
        self.load()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, section: str, key: str, default: Any = ...) -> Any:
        """Return the value for *section*.*key*.

        Args:
            section: Top-level config section (e.g. ``"posture"``).
            key: Setting name within the section.
            default: Optional fallback if section or key is missing.

        Returns:
            The current configuration value.

        Raises:
            ConfigError: If the section or key does not exist and no default given.
        """
        with self._lock:
            if section not in self._data:
                if default is not ...:
                    return default
                raise ConfigError(f"Unknown config section: {section!r}")
            if key not in self._data[section]:
                if default is not ...:
                    return default
                raise ConfigError(f"Unknown config key: {section!r}.{key!r}")
            return self._data[section][key]

    def set(self, section: str, key: str, value: Any) -> None:
        """Set *section*.*key* to *value*, validate, and persist.

        Args:
            section: Top-level config section.
            key: Setting name within the section.
            value: New value for the setting.

        Raises:
            ConfigError: If validation fails or section/key is unknown.
        """
        with self._lock:
            if section not in self._data:
                raise ConfigError(f"Unknown config section: {section!r}")
            if key not in self._data[section]:
                raise ConfigError(f"Unknown config key: {section!r}.{key!r}")
            self._validate_value(section, key, value)
            self._data[section][key] = value
            self._save_locked()
        logger.info("Config updated: %s.%s = %r", section, key, value)

    def reset_defaults(self) -> None:
        """Reset all settings to their default values and persist."""
        with self._lock:
            self._data = copy.deepcopy(DEFAULT_CONFIG)
            self._save_locked()
        logger.info("Config reset to defaults.")

    def save(self) -> None:
        """Persist the current configuration to disk."""
        with self._lock:
            self._save_locked()

    def load(self) -> None:
        """Load configuration from disk, merging with defaults.

        Missing keys receive their default values; unknown keys in the
        file are silently discarded.
        """
        with self._lock:
            if self._config_path.exists():
                try:
                    with open(self._config_path, "r", encoding="utf-8") as fh:
                        file_data: Dict[str, Any] = json.load(fh)
                    for section, defaults in DEFAULT_CONFIG.items():
                        if section in file_data and isinstance(file_data[section], dict):
                            for key, default_val in defaults.items():
                                if key in file_data[section]:
                                    try:
                                        self._validate_value(
                                            section, key, file_data[section][key]
                                        )
                                        self._data[section][key] = file_data[section][key]
                                    except ConfigError:
                                        logger.warning(
                                            "Invalid value for %s.%s in config file, "
                                            "using default: %r",
                                            section,
                                            key,
                                            default_val,
                                        )
                                        self._data[section][key] = default_val
                                else:
                                    self._data[section][key] = default_val
                        else:
                            self._data[section] = copy.deepcopy(defaults)
                    logger.info("Config loaded from %s", self._config_path)
                except (json.JSONDecodeError, OSError) as exc:
                    logger.error("Failed to load config: %s — using defaults.", exc)
                    self._data = copy.deepcopy(DEFAULT_CONFIG)
            else:
                self._data = copy.deepcopy(DEFAULT_CONFIG)
                self._save_locked()
                logger.info("Created default config at %s", self._config_path)

    def validate(self) -> None:
        """Validate the entire configuration.

        Raises:
            ConfigError: On the first invalid value encountered.
        """
        with self._lock:
            for (section, key), (_type, _fn) in _VALIDATORS.items():
                if section in self._data and key in self._data[section]:
                    self._validate_value(section, key, self._data[section][key])

    @property
    def data(self) -> Dict[str, Dict[str, Any]]:
        """Return a deep copy of the full configuration dictionary."""
        with self._lock:
            return copy.deepcopy(self._data)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _validate_value(self, section: str, key: str, value: Any) -> None:
        """Check *value* against the registered validator for *section*.*key*.

        Raises:
            ConfigError: If the type or range check fails.
        """
        spec = _VALIDATORS.get((section, key))
        if spec is None:
            return
        expected_type, check_fn = spec
        if not isinstance(value, expected_type):
            raise ConfigError(
                f"{section}.{key}: expected {expected_type}, got {type(value).__name__}"
            )
        if check_fn is not None and not check_fn(value):
            raise ConfigError(
                f"{section}.{key}: value {value!r} failed validation"
            )

    def _save_locked(self) -> None:
        """Write ``self._data`` to disk.  Must be called with ``_lock`` held."""
        try:
            self._config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._config_path, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, indent=2, default=str)
        except OSError as exc:
            logger.error("Failed to save config: %s", exc)
            raise ConfigError(f"Could not save config: {exc}") from exc
