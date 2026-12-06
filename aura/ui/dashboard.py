"""Dashboard view for Aura."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, Dict, List, Optional

import customtkinter as ctk

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import Event, EventBus, EventType
from aura.ui.widgets import (
    COLOR_ACTIVE,
    COLOR_ERROR,
    COLOR_STOPPED,
    COLOR_WARNING,
    CalibrationDialog,
    DeskStretchDialog,
    LiveCameraDialog,
    MetricCard,
    StatusCard,
    VoiceHudWidget,
)

logger = logging.getLogger(__name__)


class DashboardFrame(ctk.CTkFrame):
    """Main dashboard displaying live status, metrics, and quick actions."""

    def __init__(
        self,
        parent: Any,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        modules: List[Any],
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._config = config
        self._bus = event_bus
        self._db = db
        self._modules = {type(m).__name__: m for m in modules}
        self._active_camera_dialog: Optional[LiveCameraDialog] = None

        # Subscribe to relevant events
        self._bus.subscribe(EventType.POSTURE_STATUS, self._on_posture_status)
        self._bus.subscribe(EventType.POSTURE_ALERT, self._on_posture_alert)
        self._bus.subscribe(EventType.HYDRATION_LOGGED, self._on_hydration_event)
        self._bus.subscribe(EventType.BREAK_TAKEN, self._on_break_event)
        self._bus.subscribe(EventType.BREAK_SKIPPED, self._on_break_event)
        self._bus.subscribe(EventType.VOICE_STATUS, self._on_voice_status)

        self._build_ui()
        self._refresh_data()

        # Schedule recurring refresh
        self._refresh_loop()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)

        # -------------------------------------------------------------
        # Header: Modern Hero Bar & Voice Assistant HUD
        # -------------------------------------------------------------
        header = ctk.CTkFrame(
            self,
            corner_radius=14,
            fg_color=("#FFFFFF", "#101726"),
            border_width=1,
            border_color=("#E2E8F0", "#1E293B"),
        )
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 12))
        header.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.grid(row=0, column=0, rowspan=2, padx=18, pady=(12, 6), sticky="w")

        greeting = ctk.CTkLabel(
            title_box,
            text="✨ AURA AI COMMAND CENTER",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#00F0FF",
        )
        greeting.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            title_box,
            text="● NEURAL CORE ACTIVE • 100% PRIVATE • ZERO DISK FRAMES",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#10B981",
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # Voice Assistant Live Interactive HUD with 3D Siri AI Orb & Equalizer
        voice_mod = self._modules.get("VoiceAssistant")
        energy_source = getattr(voice_mod, "get_audio_energy", None) if voice_mod else None
        self._voice_hud = VoiceHudWidget(
            header,
            on_trigger_speak=self._quick_voice_trigger,
            get_energy_func=energy_source,
        )
        self._voice_hud.grid(row=0, column=1, rowspan=2, padx=10, pady=8, sticky="e")

        btn_bg = ctk.CTkButton(
            header,
            text="🗕  Background",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#334155", "#1E293B"),
            hover_color=("#475569", "#334155"),
            height=32,
            width=100,
            corner_radius=8,
            command=self._on_minimize_to_background,
        )
        btn_bg.grid(row=0, column=2, rowspan=2, padx=6, pady=14, sticky="e")

        self._wellness_badge = ctk.CTkLabel(
            header,
            text="Wellness: --/100",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#3B82F6",
            fg_color=("#F1F5F9", "#0F172A"),
            corner_radius=8,
            padx=12,
            pady=6,
        )
        self._wellness_badge.grid(row=0, column=3, rowspan=2, padx=(6, 18), pady=14, sticky="e")

        # Row 2: Interactive AI Suggestion / Quick Voice Chips
        chips_frame = ctk.CTkFrame(header, fg_color="transparent")
        chips_frame.grid(row=2, column=0, columnspan=4, sticky="ew", padx=16, pady=(0, 10))

        chips_lbl = ctk.CTkLabel(
            chips_frame,
            text="⚡ AI Voice Chips:",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#00F0FF",
        )
        chips_lbl.pack(side="left", padx=(0, 8))

        suggestions = [
            ('🎙️ "How is my posture?"', "query_posture"),
            ('🧘 "Desk Stretch"', "start_stretch"),
            ('💧 "Log water"', "log_water"),
            ('📷 "Camera HUD"', "open_camera"),
            ('📐 "Calibrate"', "calibrate"),
            ('☕ "Take break"', "take_break"),
            ('📊 "Breakdown"', "score_breakdown"),
            ('📈 "Analytics"', "open_analytics"),
            ('💡 "Health tip"', "health_tip"),
        ]

        for chip_text, action_id in suggestions:
            btn = ctk.CTkButton(
                chips_frame,
                text=chip_text,
                height=26,
                corner_radius=13,
                fg_color=("#F1F5F9", "#0B1020"),
                border_width=1,
                border_color=("#CBD5E1", "#1E2A42"),
                hover_color=("#E2E8F0", "#1E293B"),
                text_color=("#1E293B", "#E2E8F0"),
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda act=action_id: self._trigger_voice_action(act),
            )
            btn.pack(side="left", padx=3)

        # -------------------------------------------------------------
        # Metric Cards Row
        # -------------------------------------------------------------
        metrics_frame = ctk.CTkFrame(self, fg_color="transparent")
        metrics_frame.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 10))
        for c in range(4):
            metrics_frame.grid_columnconfigure(c, weight=1)

        self._card_score = MetricCard(
            metrics_frame,
            title="Wellness Score",
            initial_value="--",
            unit="/ 100",
            subtext="40% Posture • 30% Water • 30% Breaks",
            accent_color="#00F0FF",
            has_progress=True,
        )
        self._card_score.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self._card_water = MetricCard(
            metrics_frame,
            title="Hydration Intake",
            initial_value="0",
            unit="glasses",
            subtext=f"Target: {self._config.get('hydration', 'daily_goal', default=8)} glasses",
            accent_color="#06B6D4",
            action_text="+1 Glass",
            action_callback=self._quick_drink,
            has_progress=True,
        )
        self._card_water.grid(row=0, column=1, padx=4, sticky="ew")

        self._card_breaks = MetricCard(
            metrics_frame,
            title="Screen Breaks",
            initial_value="0",
            unit="breaks",
            subtext="20-20-20 active screen intervals",
            accent_color="#00FF9D",
            action_text="Take Break",
            action_callback=self._quick_break,
            has_progress=True,
        )
        self._card_breaks.grid(row=0, column=2, padx=4, sticky="ew")

        self._card_posture = MetricCard(
            metrics_frame,
            title="Ergonomic Alignment",
            initial_value="--",
            unit="",
            subtext="Real-time depth & tilt detection",
            accent_color="#A855F7",
            action_text="📷 Camera",
            action_callback=self._quick_camera_view,
            has_progress=True,
        )
        self._card_posture.grid(row=0, column=3, padx=(6, 0), sticky="ew")

        # -------------------------------------------------------------
        # Live Real-Time Ergonomic Telemetry Banner
        # -------------------------------------------------------------
        self._telemetry_bar = ctk.CTkFrame(
            self,
            corner_radius=10,
            fg_color=("#F1F5F9", "#090E1A"),
            border_width=1,
            border_color=("#CBD5E1", "#1E2A42"),
            height=34,
        )
        self._telemetry_bar.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 10))

        self._telem_status_pill = ctk.CTkLabel(
            self._telemetry_bar,
            text="● NEURAL ERGONOMICS ACTIVE",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#00FF9D",
        )
        self._telem_status_pill.pack(side="left", padx=12, pady=4)

        self._telem_details_lbl = ctk.CTkLabel(
            self._telemetry_bar,
            text="Head Lean: 0.0° • Shoulder Slant: 0.0° • Proximity: Optimal • 100% Offline RAM Tracking",
            font=ctk.CTkFont(size=11),
            text_color="gray70",
        )
        self._telem_details_lbl.pack(side="left", padx=8, pady=4)

        btn_telem_cam = ctk.CTkButton(
            self._telemetry_bar,
            text="📷 Vision HUD",
            width=90,
            height=22,
            corner_radius=11,
            font=ctk.CTkFont(size=10, weight="bold"),
            fg_color=("#0E7490", "#0891B2"),
            command=self._quick_camera_view,
        )
        btn_telem_cam.pack(side="right", padx=10, pady=4)

        # -------------------------------------------------------------
        # Module Status Cards (2x2 Grid)
        # -------------------------------------------------------------
        status_frame = ctk.CTkFrame(self, fg_color="transparent")
        status_frame.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 10))
        status_frame.grid_columnconfigure(0, weight=1)
        status_frame.grid_columnconfigure(1, weight=1)

        # Posture Status Card
        self._status_posture = StatusCard(
            status_frame,
            title="Posture Ergonomics Engine",
            on_toggle=lambda act: self._toggle_module("PostureMonitor", act),
        )
        self._status_posture.grid(row=0, column=0, padx=(0, 6), pady=(0, 10), sticky="ew")

        # Hydration Status Card
        self._status_hydration = StatusCard(
            status_frame,
            title="Hydration Rhythm Tracker",
            on_toggle=lambda act: self._toggle_module("HydrationManager", act),
        )
        self._status_hydration.grid(row=0, column=1, padx=(6, 0), pady=(0, 10), sticky="ew")

        # Breaks Status Card
        self._status_breaks = StatusCard(
            status_frame,
            title="20-20-20 Screen Breaks",
            on_toggle=lambda act: self._toggle_module("BreakManager", act),
        )
        self._status_breaks.grid(row=1, column=0, padx=(0, 6), pady=(0, 10), sticky="ew")

        # Voice Status Card
        self._status_voice = StatusCard(
            status_frame,
            title="Offline Voice Assistant ('Aura')",
            on_toggle=lambda act: self._toggle_module("VoiceAssistant", act),
        )
        self._status_voice.grid(row=1, column=1, padx=(6, 0), pady=(0, 10), sticky="ew")

        # -------------------------------------------------------------
        # Quick Actions Section
        # -------------------------------------------------------------
        actions_card = ctk.CTkFrame(
            self,
            corner_radius=14,
            fg_color=("#FFFFFF", "#141B26"),
            border_width=1,
            border_color=("#E2E8F0", "#212D3F"),
        )
        actions_card.grid(row=4, column=0, sticky="ew", padx=16, pady=(0, 16))
        actions_card.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)

        action_title = ctk.CTkLabel(
            actions_card,
            text="⚡  Quick Actions & Controls",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="gray70",
        )
        action_title.grid(row=0, column=0, columnspan=6, padx=16, pady=(10, 8), sticky="w")

        btn_drink = ctk.CTkButton(
            actions_card,
            text="💧  +1 Water",
            height=36,
            corner_radius=10,
            fg_color="#1D4ED8",
            hover_color="#1E40AF",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._quick_drink,
        )
        btn_drink.grid(row=1, column=0, padx=(12, 3), pady=(0, 12), sticky="ew")

        btn_break = ctk.CTkButton(
            actions_card,
            text="👀  20s Break",
            height=36,
            corner_radius=10,
            fg_color="#047857",
            hover_color="#065F46",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._quick_break,
        )
        btn_break.grid(row=1, column=1, padx=3, pady=(0, 12), sticky="ew")

        btn_stretch = ctk.CTkButton(
            actions_card,
            text="🧘  Desk Stretch",
            height=36,
            corner_radius=10,
            fg_color="#7C3AED",
            hover_color="#6D28D9",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_desk_stretch,
        )
        btn_stretch.grid(row=1, column=2, padx=3, pady=(0, 12), sticky="ew")

        btn_camera = ctk.CTkButton(
            actions_card,
            text="📷  Vision HUD",
            height=36,
            corner_radius=10,
            fg_color="#0E7490",
            hover_color="#155E75",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._quick_camera_view,
        )
        btn_camera.grid(row=1, column=3, padx=3, pady=(0, 12), sticky="ew")

        btn_calibrate = ctk.CTkButton(
            actions_card,
            text="📐  Calibrate",
            height=36,
            corner_radius=10,
            fg_color="#6D28D9",
            hover_color="#5B21B6",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._quick_calibrate,
        )
        btn_calibrate.grid(row=1, column=4, padx=3, pady=(0, 12), sticky="ew")

        btn_speak = ctk.CTkButton(
            actions_card,
            text="🎙️  Speak",
            height=36,
            corner_radius=10,
            fg_color="#4338CA",
            hover_color="#3730A3",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._quick_voice_trigger,
        )
        btn_speak.grid(row=1, column=5, padx=(3, 12), pady=(0, 12), sticky="ew")

    # ------------------------------------------------------------------
    # Data Refresh & Event Handlers
    # ------------------------------------------------------------------

    def _refresh_loop(self) -> None:
        """Periodic background refresh every 2.5 seconds."""
        try:
            self._refresh_data()
        except Exception:
            logger.debug("Error in dashboard refresh loop", exc_info=True)
        self.after(2500, self._refresh_loop)

    def _refresh_data(self) -> None:
        """Pull latest metrics from DB and module statuses."""
        today = date.today()
        summary = self._db.get_today_summary()
        score = self._db.compute_wellness_score(today)

        # Dynamic color & tier for Wellness Score
        if score >= 80:
            score_color = "#10B981"
            score_tier = "EXCELLENT"
        elif score >= 60:
            score_color = "#3B82F6"
            score_tier = "GOOD"
        elif score >= 40:
            score_color = "#F59E0B"
            score_tier = "MODERATE"
        else:
            score_color = "#EF4444"
            score_tier = "NEEDS ATTENTION"

        # Update metric cards
        self._card_score.update_value(
            f"{score:.0f}",
            subtext=f"{score_tier} • 40% P + 30% H + 30% B",
            progress=score / 100.0,
            color=score_color,
        )
        self._wellness_badge.configure(
            text=f"Score: {score:.0f}/100 • {score_tier}",
            text_color=score_color,
        )

        goal = self._config.get("hydration", "daily_goal", default=8)
        water_count = summary.get("glasses_drunk", 0)
        remaining = max(0, goal - water_count)
        self._card_water.update_value(
            str(water_count),
            subtext=f"Goal: {goal} ({remaining} remaining)",
            progress=water_count / max(1, goal),
        )

        taken = summary.get("breaks_taken", 0)
        skipped = summary.get("breaks_skipped", 0)
        total_breaks = taken + skipped
        compliance = (taken / total_breaks) if total_breaks > 0 else 1.0
        self._card_breaks.update_value(
            str(taken),
            subtext=f"{skipped} skipped • {compliance*100:.0f}% compliance",
            progress=compliance,
        )

        good_sec = summary.get("good_posture_seconds", 0)
        bad_sec = summary.get("bad_posture_seconds", 0)
        total_p = good_sec + bad_sec
        posture_pct = (good_sec / total_p) if total_p > 0 else 1.0

        posture_mod = self._modules.get("PostureMonitor")
        last_reason = getattr(posture_mod, "last_reason", "Ergonomic Alignment") if posture_mod else "Active"
        posture_status = getattr(posture_mod, "status", "good") if posture_mod else "good"
        p_color = "#10B981" if posture_status == "good" else "#F59E0B"

        self._card_posture.update_value(
            f"{posture_pct*100:.0f}%",
            subtext=f"{last_reason} • {good_sec/60:.1f}m good",
            progress=posture_pct,
            color=p_color,
        )

        # Update module status cards
        for name, mod in self._modules.items():
            running = getattr(mod, "is_running", False)
            if name == "PostureMonitor":
                self._status_posture.set_active(running)
                status_str = getattr(mod, "status", "active" if running else "stopped")
                self._status_posture.set_status(
                    f"Status: {status_str.replace('_', ' ').title()}",
                    state_type=status_str if running else "stopped",
                    info_text=f"Check every {self._config.get('posture', 'check_interval', default=2.0)}s",
                )
            elif name in ("HydrationManager", "HydrationTracker"):
                self._status_hydration.set_active(running)
                self._status_hydration.set_status(
                    "Active (Monitoring)" if running else "Stopped",
                    state_type="active" if running else "stopped",
                    info_text=f"Reminder every {self._config.get('hydration', 'interval_minutes', default=45)}m",
                )
            elif name == "BreakManager":
                self._status_breaks.set_active(running)
                self._status_breaks.set_status(
                    "Active (Tracking Screen Time)" if running else "Stopped",
                    state_type="active" if running else "stopped",
                    info_text=f"20-20-20 every {self._config.get('breaks', 'short_interval_minutes', default=20)}m",
                )
            elif name == "VoiceAssistant":
                self._status_voice.set_active(running)
                self._status_voice.set_status(
                    "Listening for 'Aura'" if running else "Voice Inactive",
                    state_type="active" if running else "stopped",
                    info_text="Hotkey: Ctrl+Alt+A",
                )

    def _toggle_module(self, name: str, enable: bool) -> None:
        """Toggle a module on or off."""
        # Check alias
        mod = self._modules.get(name)
        if mod is None and name == "HydrationManager":
            mod = self._modules.get("HydrationTracker")

        if mod is None:
            logger.warning("Module %s not available to toggle.", name)
            return

        try:
            if enable:
                mod.start()
            else:
                mod.stop()
            self._refresh_data()
        except Exception as exc:
            logger.exception("Error toggling %s: %s", name, exc)

    def _quick_voice_trigger(self) -> None:
        """Trigger immediate voice recognition."""
        voice = self._modules.get("VoiceAssistant")
        if voice and hasattr(voice, "trigger_listen"):
            voice.trigger_listen()
        elif voice and hasattr(voice, "_on_push_to_talk"):
            voice._on_push_to_talk()

    def _quick_drink(self) -> None:
        """Log one glass of water."""
        mod = self._modules.get("HydrationManager") or self._modules.get("HydrationTracker")
        if mod and hasattr(mod, "log_drink"):
            mod.log_drink(1)
        else:
            self._db.log_water(glasses=1)
            self._bus.publish(EventType.HYDRATION_LOGGED, glasses=1, total=self._db.get_today_summary().get("glasses_drunk", 1))
        self._refresh_data()

    def _quick_break(self) -> None:
        """Trigger an immediate 20-20-20 screen break."""
        self._bus.publish(
            EventType.BREAK_REMINDER,
            break_type="manual",
            duration=20,
            message="Time for a quick eye break! Look 20 feet away for 20 seconds.",
        )

    def _quick_camera_view(self) -> None:
        """Open the live interactive posture computer vision feed."""
        posture_mod = self._modules.get("PostureMonitor")
        if not posture_mod:
            return

        if self._active_camera_dialog is not None:
            try:
                self._active_camera_dialog.lift()
                self._active_camera_dialog.focus_force()
                return
            except Exception:
                self._active_camera_dialog = None

        self._active_camera_dialog = LiveCameraDialog(self, posture_mod=posture_mod)

    def _close_camera_view(self) -> None:
        """Close the live camera feed if open."""
        if self._active_camera_dialog is not None:
            try:
                self._active_camera_dialog.destroy()
            except Exception:
                pass
            self._active_camera_dialog = None

    def _quick_calibrate(self) -> None:
        """Open the calibration modal."""
        posture_mod = self._modules.get("PostureMonitor")
        if not posture_mod:
            return

        dialog = CalibrationDialog(
            self,
            on_start_calibration=lambda: self._run_calibration(dialog, posture_mod),
        )

    def _on_minimize_to_background(self) -> None:
        """Send application to background tray with notification and voice confirmation."""
        top = self.winfo_toplevel()
        if hasattr(top, "withdraw"):
            top.withdraw()
            from aura.utils.notifications import send_notification
            from aura.ui.widgets import ToastNotification
            msg = "Aura is active in the background. Posture, hydration, and voice assistant are running."
            send_notification("Aura Running in Background", msg)
            ToastNotification("Aura Running in Background", msg)
            voice = self._modules.get("VoiceAssistant")
            if voice is not None:
                voice.speak("Aura is now running in the background.")

    def _run_calibration(self, dialog: CalibrationDialog, posture_mod: Any) -> None:
        """Run calibration on a background thread and update dialog."""
        import threading

        def _worker() -> None:
            try:
                def progress_cb(ratio: float, msg: str) -> None:
                    self.after(0, lambda: dialog.update_progress(ratio, msg))

                baseline = posture_mod.calibrate(progress_callback=progress_cb)
                self.after(
                    0,
                    lambda: dialog.finish_calibration(
                        True,
                        f"Calibration successful!\nBaseline: Head {baseline.get('forward_angle', 0):.1f}°, Tilt {baseline.get('shoulder_tilt', 0):.1f}°",
                    ),
                )
            except Exception as exc:
                self.after(
                    0,
                    lambda: dialog.finish_calibration(False, f"Calibration failed: {exc}"),
                )

        threading.Thread(target=_worker, daemon=True, name="aura-calib-ui").start()

    def _open_desk_stretch(self) -> None:
        """Open the interactive guided desk stretch & eye decompression modal."""
        if getattr(self, "_active_stretch_dialog", None) is not None:
            try:
                self._active_stretch_dialog.lift()
                self._active_stretch_dialog.focus_force()
                return
            except Exception:
                self._active_stretch_dialog = None

        voice_mod = self._modules.get("VoiceAssistant")
        self._active_stretch_dialog = DeskStretchDialog(
            self,
            voice_mod=voice_mod,
            on_complete=self._on_stretch_completed,
        )

    def _on_stretch_completed(self) -> None:
        """Called when guided desk stretch finishes successfully."""
        self._db.log_break("short", "taken", duration_seconds=45.0)
        self._bus.publish(EventType.BREAK_TAKEN, break_type="short", duration=45.0)
        self._refresh_data()

    def _trigger_voice_action(self, action: str) -> None:
        """Trigger voice assistant command with speech feedback and execution."""
        if action == "start_stretch":
            self._open_desk_stretch()
            return

        voice_mod = self._modules.get("VoiceAssistant")
        action_phrases = {
            "query_posture": "how is my posture",
            "start_stretch": "start stretch",
            "score_breakdown": "score breakdown",
            "log_water": "log water",
            "open_camera": "open camera",
            "calibrate": "calibrate posture",
            "take_break": "take a break",
            "open_analytics": "open analytics",
            "health_tip": "give me a health tip",
        }
        phrase = action_phrases.get(action, action)
        if voice_mod is not None:
            voice_mod._play_chime()
            voice_mod._handle_command(phrase)
        else:
            self._bus.publish(EventType.VOICE_COMMAND, action=action)

    # Event callbacks
    def _on_posture_status(self, event: Event) -> None:
        self.after(0, self._refresh_data)
        status = event.data.get("status", "good")
        forward = event.data.get("forward_angle", 0.0)
        tilt = event.data.get("shoulder_tilt", 0.0)
        reason = event.data.get("reason", "Aligned")
        if status == "good":
            col = "#00FF9D"
            pill_text = "● POSTURE ALIGNED"
        else:
            col = "#F59E0B"
            pill_text = f"⚠️ {reason.upper()}"

        def _update_telem() -> None:
            if hasattr(self, "_telem_status_pill") and hasattr(self, "_telem_details_lbl"):
                self._telem_status_pill.configure(text=pill_text, text_color=col)
                self._telem_details_lbl.configure(
                    text=f"Head Lean: {forward:.1f}° • Shoulder Slant: {tilt:.1f}° • Status: {reason} • 100% Offline"
                )

        self.after(0, _update_telem)

    def _on_posture_alert(self, event: Event) -> None:
        self.after(0, self._refresh_data)

    def _on_hydration_event(self, event: Event) -> None:
        self.after(0, self._refresh_data)

    def _on_break_event(self, event: Event) -> None:
        self.after(0, self._refresh_data)

    def _on_voice_status(self, event: Event) -> None:
        state = event.data.get("state", "idle")
        text = event.data.get("text", "")
        action = event.data.get("action", "")
        is_partial = event.data.get("is_partial", False)
        self.after(0, lambda: self._voice_hud.update_state(state, text, action, is_partial=is_partial))
