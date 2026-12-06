"""Settings view for configuring Aura modules and preferences."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

import customtkinter as ctk

from aura.core.config import AuraConfig
from aura.core.events import EventBus, EventType
from aura.core.exceptions import ConfigError
from aura.utils.system import add_to_startup

logger = logging.getLogger(__name__)


class SettingsFrame(ctk.CTkFrame):
    """Tabbed settings editor with validation, persistence, and reset."""

    def __init__(
        self,
        parent: Any,
        config: AuraConfig,
        event_bus: EventBus,
        on_theme_changed: Optional[Callable[[str], None]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._config = config
        self._bus = event_bus
        self._on_theme_changed = on_theme_changed

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_tabs()
        self._build_footer()
        self._load_values()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, corner_radius=12)
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            header,
            text="Application Settings",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, padx=20, pady=(12, 2), sticky="w")

        sub = ctk.CTkLabel(
            header,
            text="Customize thresholds, timing intervals, voice commands, and system behavior",
            font=ctk.CTkFont(size=12),
            text_color="gray70",
        )
        sub.grid(row=1, column=0, padx=20, pady=(0, 12), sticky="w")

    def _build_tabs(self) -> None:
        self._tabview = ctk.CTkTabview(self, corner_radius=12)
        self._tabview.grid(row=1, column=0, sticky="nsew", padx=16, pady=4)

        # Tabs
        self._tab_posture = self._tabview.add("📐 Posture")
        self._tab_hydration = self._tabview.add("💧 Hydration")
        self._tab_breaks = self._tabview.add("👀 Breaks")
        self._tab_voice = self._tabview.add("🎙️ Voice")
        self._tab_general = self._tabview.add("⚙️ General")

        self._init_posture_tab()
        self._init_hydration_tab()
        self._init_breaks_tab()
        self._init_voice_tab()
        self._init_general_tab()

    # ------------------------------------------------------------------
    # Posture Tab
    # ------------------------------------------------------------------
    def _init_posture_tab(self) -> None:
        tab = self._tab_posture
        tab.grid_columnconfigure(1, weight=1)

        # Check interval
        ctk.CTkLabel(tab, text="Webcam Check Interval (seconds):", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=16, pady=12, sticky="w"
        )
        self._spin_posture_interval = ctk.CTkEntry(tab, width=100)
        self._spin_posture_interval.grid(row=0, column=1, padx=16, pady=12, sticky="w")

        # Alert threshold angle
        ctk.CTkLabel(tab, text="Alert Deviation Threshold (degrees):", font=ctk.CTkFont(weight="bold")).grid(
            row=1, column=0, padx=16, pady=12, sticky="w"
        )
        self._spin_posture_threshold = ctk.CTkEntry(tab, width=100)
        self._spin_posture_threshold.grid(row=1, column=1, padx=16, pady=12, sticky="w")

        # Consecutive duration before alert
        ctk.CTkLabel(tab, text="Bad Posture Duration before Alert (seconds):", font=ctk.CTkFont(weight="bold")).grid(
            row=2, column=0, padx=16, pady=12, sticky="w"
        )
        self._spin_posture_duration = ctk.CTkEntry(tab, width=100)
        self._spin_posture_duration.grid(row=2, column=1, padx=16, pady=12, sticky="w")

        # Cooldown
        ctk.CTkLabel(tab, text="Alert Cooldown Period (seconds):", font=ctk.CTkFont(weight="bold")).grid(
            row=3, column=0, padx=16, pady=12, sticky="w"
        )
        self._spin_posture_cooldown = ctk.CTkEntry(tab, width=100)
        self._spin_posture_cooldown.grid(row=3, column=1, padx=16, pady=12, sticky="w")

    # ------------------------------------------------------------------
    # Hydration Tab
    # ------------------------------------------------------------------
    def _init_hydration_tab(self) -> None:
        tab = self._tab_hydration
        tab.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(tab, text="Reminder Interval (minutes):", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=16, pady=12, sticky="w"
        )
        self._spin_hyd_interval = ctk.CTkEntry(tab, width=100)
        self._spin_hyd_interval.grid(row=0, column=1, padx=16, pady=12, sticky="w")

        ctk.CTkLabel(tab, text="Snooze Time (minutes):", font=ctk.CTkFont(weight="bold")).grid(
            row=1, column=0, padx=16, pady=12, sticky="w"
        )
        self._spin_hyd_snooze = ctk.CTkEntry(tab, width=100)
        self._spin_hyd_snooze.grid(row=1, column=1, padx=16, pady=12, sticky="w")

        ctk.CTkLabel(tab, text="Daily Water Goal (glasses):", font=ctk.CTkFont(weight="bold")).grid(
            row=2, column=0, padx=16, pady=12, sticky="w"
        )
        self._spin_hyd_goal = ctk.CTkEntry(tab, width=100)
        self._spin_hyd_goal.grid(row=2, column=1, padx=16, pady=12, sticky="w")

    # ------------------------------------------------------------------
    # Breaks Tab
    # ------------------------------------------------------------------
    def _init_breaks_tab(self) -> None:
        tab = self._tab_breaks
        tab.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(tab, text="20-20-20 Interval (minutes of active screen):", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=16, pady=10, sticky="w"
        )
        self._spin_break_short_int = ctk.CTkEntry(tab, width=100)
        self._spin_break_short_int.grid(row=0, column=1, padx=16, pady=10, sticky="w")

        ctk.CTkLabel(tab, text="20-20-20 Break Duration (seconds):", font=ctk.CTkFont(weight="bold")).grid(
            row=1, column=0, padx=16, pady=10, sticky="w"
        )
        self._spin_break_short_dur = ctk.CTkEntry(tab, width=100)
        self._spin_break_short_dur.grid(row=1, column=1, padx=16, pady=10, sticky="w")

        ctk.CTkLabel(tab, text="Long Break Interval (minutes):", font=ctk.CTkFont(weight="bold")).grid(
            row=2, column=0, padx=16, pady=10, sticky="w"
        )
        self._spin_break_long_int = ctk.CTkEntry(tab, width=100)
        self._spin_break_long_int.grid(row=2, column=1, padx=16, pady=10, sticky="w")

        ctk.CTkLabel(tab, text="Long Break Duration (seconds):", font=ctk.CTkFont(weight="bold")).grid(
            row=3, column=0, padx=16, pady=10, sticky="w"
        )
        self._spin_break_long_dur = ctk.CTkEntry(tab, width=100)
        self._spin_break_long_dur.grid(row=3, column=1, padx=16, pady=10, sticky="w")

        ctk.CTkLabel(tab, text="Natural Break Idle Threshold (seconds):", font=ctk.CTkFont(weight="bold")).grid(
            row=4, column=0, padx=16, pady=10, sticky="w"
        )
        self._spin_break_idle = ctk.CTkEntry(tab, width=100)
        self._spin_break_idle.grid(row=4, column=1, padx=16, pady=10, sticky="w")

    # ------------------------------------------------------------------
    # Voice Tab
    # ------------------------------------------------------------------
    def _init_voice_tab(self) -> None:
        tab = self._tab_voice
        tab.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(tab, text="Voice Control Active:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=16, pady=12, sticky="w"
        )
        self._switch_voice_enabled = ctk.CTkSwitch(tab, text="")
        self._switch_voice_enabled.grid(row=0, column=1, padx=16, pady=12, sticky="w")

        ctk.CTkLabel(tab, text="Spoken Responses (TTS):", font=ctk.CTkFont(weight="bold")).grid(
            row=1, column=0, padx=16, pady=12, sticky="w"
        )
        self._switch_tts_enabled = ctk.CTkSwitch(tab, text="")
        self._switch_tts_enabled.grid(row=1, column=1, padx=16, pady=12, sticky="w")

        ctk.CTkLabel(tab, text="Wake Word:", font=ctk.CTkFont(weight="bold")).grid(
            row=2, column=0, padx=16, pady=12, sticky="w"
        )
        lbl_wake = ctk.CTkLabel(tab, text="Aura (offline recognition)", text_color="#61afef")
        lbl_wake.grid(row=2, column=1, padx=16, pady=12, sticky="w")

        ctk.CTkLabel(tab, text="Push-to-Talk Hotkey:", font=ctk.CTkFont(weight="bold")).grid(
            row=3, column=0, padx=16, pady=12, sticky="w"
        )
        lbl_ptt = ctk.CTkLabel(tab, text="Ctrl + Alt + A", text_color="#98c379")
        lbl_ptt.grid(row=3, column=1, padx=16, pady=12, sticky="w")

    # ------------------------------------------------------------------
    # General Tab
    # ------------------------------------------------------------------
    def _init_general_tab(self) -> None:
        tab = self._tab_general
        tab.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(tab, text="Theme (Appearance Mode):", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=16, pady=12, sticky="w"
        )
        self._opt_theme = ctk.CTkOptionMenu(
            tab,
            values=["dark", "light"],
            command=self._on_theme_select,
        )
        self._opt_theme.grid(row=0, column=1, padx=16, pady=12, sticky="w")

        ctk.CTkLabel(tab, text="Minimize to System Tray on Close:", font=ctk.CTkFont(weight="bold")).grid(
            row=1, column=0, padx=16, pady=12, sticky="w"
        )
        self._switch_tray = ctk.CTkSwitch(tab, text="")
        self._switch_tray.grid(row=1, column=1, padx=16, pady=12, sticky="w")

        ctk.CTkLabel(tab, text="Start Aura with Windows:", font=ctk.CTkFont(weight="bold")).grid(
            row=2, column=0, padx=16, pady=12, sticky="w"
        )
        self._switch_startup = ctk.CTkSwitch(tab, text="")
        self._switch_startup.grid(row=2, column=1, padx=16, pady=12, sticky="w")

    # ------------------------------------------------------------------
    # Footer & Actions
    # ------------------------------------------------------------------
    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=16, pady=(8, 16))
        footer.grid_columnconfigure(0, weight=1)

        self._lbl_feedback = ctk.CTkLabel(
            footer,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self._lbl_feedback.grid(row=0, column=0, padx=12, sticky="w")

        btn_box = ctk.CTkFrame(footer, fg_color="transparent")
        btn_box.grid(row=0, column=1, sticky="e")

        btn_reset = ctk.CTkButton(
            btn_box,
            text="Reset to Defaults",
            fg_color="#7f8c8d",
            hover_color="#636e72",
            width=130,
            command=self._handle_reset,
        )
        btn_reset.pack(side="left", padx=6)

        btn_cancel = ctk.CTkButton(
            btn_box,
            text="Discard",
            fg_color="#e74c3c",
            hover_color="#c0392b",
            width=90,
            command=self._load_values,
        )
        btn_cancel.pack(side="left", padx=6)

        btn_save = ctk.CTkButton(
            btn_box,
            text="Save Settings",
            fg_color="#2ecc71",
            hover_color="#27ae60",
            width=120,
            command=self._handle_save,
        )
        btn_save.pack(side="left", padx=6)

    def _load_values(self) -> None:
        """Populate widgets with current config values."""
        cfg = self._config

        # Posture
        self._set_entry(self._spin_posture_interval, str(cfg.get("posture", "check_interval", default=2.0)))
        self._set_entry(self._spin_posture_threshold, str(cfg.get("posture", "alert_threshold_angle", default=15.0)))
        self._set_entry(self._spin_posture_duration, str(cfg.get("posture", "alert_duration", default=10.0)))
        self._set_entry(self._spin_posture_cooldown, str(cfg.get("posture", "cooldown", default=60.0)))

        # Hydration
        self._set_entry(self._spin_hyd_interval, str(cfg.get("hydration", "interval_minutes", default=45)))
        self._set_entry(self._spin_hyd_snooze, str(cfg.get("hydration", "snooze_minutes", default=5)))
        self._set_entry(self._spin_hyd_goal, str(cfg.get("hydration", "daily_goal", default=8)))

        # Breaks
        self._set_entry(self._spin_break_short_int, str(cfg.get("breaks", "short_interval_minutes", default=20)))
        self._set_entry(self._spin_break_short_dur, str(cfg.get("breaks", "short_duration_seconds", default=20)))
        self._set_entry(self._spin_break_long_int, str(cfg.get("breaks", "long_interval_minutes", default=60)))
        self._set_entry(self._spin_break_long_dur, str(cfg.get("breaks", "long_duration_seconds", default=300)))
        self._set_entry(self._spin_break_idle, str(cfg.get("breaks", "idle_threshold_seconds", default=120)))

        # Voice
        if cfg.get("voice", "enabled", default=True):
            self._switch_voice_enabled.select()
        else:
            self._switch_voice_enabled.deselect()

        if cfg.get("voice", "tts_enabled", default=True):
            self._switch_tts_enabled.select()
        else:
            self._switch_tts_enabled.deselect()

        # General
        theme = cfg.get("ui", "theme", default="dark")
        self._opt_theme.set(theme)

        if cfg.get("ui", "minimize_to_tray", default=True):
            self._switch_tray.select()
        else:
            self._switch_tray.deselect()

        if cfg.get("ui", "start_with_windows", default=False):
            self._switch_startup.select()
        else:
            self._switch_startup.deselect()

        self._lbl_feedback.configure(text="")

    def _set_entry(self, entry: ctk.CTkEntry, val: str) -> None:
        entry.delete(0, "end")
        entry.insert(0, val)

    def _handle_save(self) -> None:
        """Validate all inputs and commit to config."""
        try:
            # Parse & validate numbers
            p_interval = float(self._spin_posture_interval.get())
            p_thresh = float(self._spin_posture_threshold.get())
            p_dur = float(self._spin_posture_duration.get())
            p_cool = float(self._spin_posture_cooldown.get())

            h_interval = int(self._spin_hyd_interval.get())
            h_snooze = int(self._spin_hyd_snooze.get())
            h_goal = int(self._spin_hyd_goal.get())

            b_s_int = int(self._spin_break_short_int.get())
            b_s_dur = int(self._spin_break_short_dur.get())
            b_l_int = int(self._spin_break_long_int.get())
            b_l_dur = int(self._spin_break_long_dur.get())
            b_idle = int(self._spin_break_idle.get())

            if p_interval <= 0 or p_thresh <= 0 or p_dur <= 0 or p_cool < 0:
                raise ValueError("Posture intervals and thresholds must be positive numbers.")
            if h_interval <= 0 or h_snooze <= 0 or h_goal <= 0:
                raise ValueError("Hydration intervals and daily goal must be positive integers.")
            if b_s_int <= 0 or b_s_dur <= 0 or b_l_int <= 0 or b_l_dur <= 0 or b_idle <= 0:
                raise ValueError("Break durations and intervals must be positive integers.")

            # Update config object
            self._config.set("posture", "check_interval", p_interval)
            self._config.set("posture", "alert_threshold_angle", p_thresh)
            self._config.set("posture", "alert_duration", p_dur)
            self._config.set("posture", "cooldown", p_cool)

            self._config.set("hydration", "interval_minutes", h_interval)
            self._config.set("hydration", "snooze_minutes", h_snooze)
            self._config.set("hydration", "daily_goal", h_goal)

            self._config.set("breaks", "short_interval_minutes", b_s_int)
            self._config.set("breaks", "short_duration_seconds", b_s_dur)
            self._config.set("breaks", "long_interval_minutes", b_l_int)
            self._config.set("breaks", "long_duration_seconds", b_l_dur)
            self._config.set("breaks", "idle_threshold_seconds", b_idle)

            self._config.set("voice", "enabled", bool(self._switch_voice_enabled.get()))
            self._config.set("voice", "tts_enabled", bool(self._switch_tts_enabled.get()))

            new_theme = self._opt_theme.get()
            self._config.set("ui", "theme", new_theme)
            self._config.set("ui", "minimize_to_tray", bool(self._switch_tray.get()))

            startup_enabled = bool(self._switch_startup.get())
            self._config.set("ui", "start_with_windows", startup_enabled)
            add_to_startup(startup_enabled)

            # Persist to disk
            self._config.save()
            self._bus.publish(EventType.CONFIG_CHANGED)

            self._lbl_feedback.configure(text="✓ Settings saved successfully!", text_color="#2ecc71")
        except ValueError as exc:
            self._lbl_feedback.configure(text=f"Validation error: {exc}", text_color="#e74c3c")
        except ConfigError as exc:
            self._lbl_feedback.configure(text=f"Config error: {exc}", text_color="#e74c3c")
        except Exception as exc:
            logger.exception("Failed to save settings")
            self._lbl_feedback.configure(text=f"Save failed: {exc}", text_color="#e74c3c")

    def _handle_reset(self) -> None:
        """Reset config to factory defaults."""
        self._config.reset_defaults()
        self._config.save()
        self._load_values()
        self._bus.publish(EventType.CONFIG_CHANGED)
        self._lbl_feedback.configure(text="✓ Settings restored to default values.", text_color="#3498db")

    def _on_theme_select(self, choice: str) -> None:
        if self._on_theme_changed:
            self._on_theme_changed(choice)
