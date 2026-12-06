"""Qt View-Models bridging Aura Core & Modules to QML.

All properties, signals, and slots are thread-safe (marshaling background
EventBus events onto the GUI thread via QueuedConnection) and adhere cleanly
to Qt Quick's Model-View architecture.
"""

from __future__ import annotations

import logging
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import QObject, Property, Qt, Signal, Slot, QTimer

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import Event, EventBus, EventType

logger = logging.getLogger(__name__)


def _marshal_to_gui(dispatcher_signal: Signal, fn: Callable[[], None]) -> None:
    """Invoke *fn* immediately on the main thread, or queue it via *dispatcher_signal*."""
    if threading.current_thread() is threading.main_thread():
        fn()
    else:
        dispatcher_signal.emit(fn)


class AppViewModel(QObject):
    """Global application view-model managing navigation, dual themes, settings, and alerts."""

    _guiCall = Signal(object)

    sceneChanged = Signal(str)
    themeChanged = Signal(str)
    mode3DChanged = Signal(bool)
    fpsChanged = Signal(int)
    reduceMotionChanged = Signal(bool)
    lowGraphicsChanged = Signal(bool)
    wellnessScoreChanged = Signal(int)
    statusMessageChanged = Signal(str)
    closeToTrayChanged = Signal(bool)
    windowVisibilityChanged = Signal(bool)
    miniModeChanged = Signal(bool)
    desktopAlertChanged = Signal()
    railExpandedChanged = Signal(bool)
    commandPaletteChanged = Signal(bool)
    contextChanged = Signal()
    settingsChanged = Signal()
    focusChanged = Signal()

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        context_manager: Optional[Any] = None,
        posture_monitor: Optional[Any] = None,
        hydration_manager: Optional[Any] = None,
        break_manager: Optional[Any] = None,
        voice_assistant: Optional[Any] = None,
        adaptive_scheduler: Optional[Any] = None,
    ) -> None:
        super().__init__()
        self._config = config
        self._bus = event_bus
        self._db = db
        self._context = context_manager
        self._posture = posture_monitor
        self._hydration = hydration_manager
        self._breaks = break_manager
        self._voice = voice_assistant
        self._adaptive = adaptive_scheduler

        self._guiCall.connect(self._execute_on_gui, Qt.ConnectionType.QueuedConnection)

        self._current_scene: str = "dashboard"
        self._theme: str = self._config.get("ui", "theme", default="dark")
        self._is_3d_active: bool = (
            self._config.get("ui", "render_3d", default=True)
            and not self._config.get("ui", "low_graphics_mode", default=False)
        )
        self._fps: int = self._config.get("ui", "render_cap_fps", default=60)
        self._reduce_motion: bool = self._config.get("ui", "reduce_motion", default=False)
        self._low_graphics: bool = self._config.get("ui", "low_graphics_mode", default=False)
        self._wellness_score: int = int(self._db.compute_wellness_score())
        self._status_message: str = "All systems operational"
        self._close_to_tray: bool = self._config.get("ui", "close_to_tray", default=False)
        self._is_mini_mode: bool = False
        self._rail_expanded: bool = True
        self._command_palette_open: bool = False
        self._settings_feedback: str = ""

        # Context / Do-Not-Disturb telemetry
        self._dnd_active: bool = False
        self._context_status: str = "Focused"

        # Deep Focus / Pomodoro Sprint state
        self._focus_active: bool = False
        self._focus_total_minutes: int = 25
        self._focus_seconds_left: int = 25 * 60
        self._focus_sprints_today: int = 0
        self._focus_timer = QTimer(self)
        self._focus_timer.setInterval(1000)
        self._focus_timer.timeout.connect(self._on_focus_tick)

        # Desktop Always-On-Top Alert Overlay properties
        self._is_desktop_alert_visible: bool = False
        self._desktop_alert_type: str = "posture"
        self._desktop_alert_title: str = ""
        self._desktop_alert_message: str = ""
        self._desktop_alert_reason: str = ""
        self._alert_dismiss_timer = QTimer(self)
        self._alert_dismiss_timer.setSingleShot(True)
        self._alert_dismiss_timer.timeout.connect(self.dismissDesktopAlert)

        # Throttled score refresh timer on GUI thread
        self._score_timer = QTimer(self)
        self._score_timer.setInterval(5000)
        self._score_timer.timeout.connect(self.refreshScore)
        self._score_timer.start()

        # Subscribe to bus events
        self._bus.subscribe(EventType.CONFIG_CHANGED, self._on_config_changed)
        self._bus.subscribe(EventType.FPS_UPDATE, self._on_fps_update)
        self._bus.subscribe(EventType.CONTEXT_CHANGED, self._on_context_changed)
        self._bus.subscribe(EventType.HYDRATION_LOGGED, lambda e: _marshal_to_gui(self._guiCall, self.refreshScore))
        self._bus.subscribe(EventType.BREAK_TAKEN, lambda e: _marshal_to_gui(self._guiCall, self.refreshScore))
        self._bus.subscribe(EventType.BREAK_SKIPPED, lambda e: _marshal_to_gui(self._guiCall, self.refreshScore))

    @Slot(object)
    def _execute_on_gui(self, fn: Any) -> None:
        try:
            fn()
        except Exception as exc:
            logger.debug("GUI marshal error: %s", exc)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @Property(str, notify=sceneChanged)
    def currentScene(self) -> str:
        return self._current_scene

    @Property(str, notify=themeChanged)
    def theme(self) -> str:
        return self._theme

    @Property(bool, notify=themeChanged)
    def isDark(self) -> bool:
        return self._theme != "light"

    @Property(bool, notify=mode3DChanged)
    def is3DActive(self) -> bool:
        return self._is_3d_active and not self._low_graphics

    @Property(int, notify=fpsChanged)
    def fps(self) -> int:
        return self._fps

    @Property(bool, notify=reduceMotionChanged)
    def reduceMotion(self) -> bool:
        return self._reduce_motion

    @Property(bool, notify=lowGraphicsChanged)
    def lowGraphicsMode(self) -> bool:
        return self._low_graphics

    @Property(int, notify=wellnessScoreChanged)
    def wellnessScore(self) -> int:
        return self._wellness_score

    @Property(str, notify=statusMessageChanged)
    def statusMessage(self) -> str:
        return self._status_message

    @Property(bool, notify=closeToTrayChanged)
    def closeToTray(self) -> bool:
        return self._close_to_tray

    @Property(bool, notify=miniModeChanged)
    def isMiniMode(self) -> bool:
        return self._is_mini_mode

    @Property(bool, notify=railExpandedChanged)
    def railExpanded(self) -> bool:
        return self._rail_expanded

    @Property(bool, notify=commandPaletteChanged)
    def commandPaletteOpen(self) -> bool:
        return self._command_palette_open

    @Property(bool, notify=contextChanged)
    def dndActive(self) -> bool:
        return self._dnd_active

    @Property(str, notify=contextChanged)
    def contextStatus(self) -> str:
        return self._context_status

    @Property(bool, notify=desktopAlertChanged)
    def isDesktopAlertVisible(self) -> bool:
        return self._is_desktop_alert_visible

    @Property(str, notify=desktopAlertChanged)
    def desktopAlertType(self) -> str:
        return self._desktop_alert_type

    @Property(str, notify=desktopAlertChanged)
    def desktopAlertTitle(self) -> str:
        return self._desktop_alert_title

    @Property(str, notify=desktopAlertChanged)
    def desktopAlertMessage(self) -> str:
        return self._desktop_alert_message

    @Property(str, notify=desktopAlertChanged)
    def desktopAlertReason(self) -> str:
        return self._desktop_alert_reason

    # Settings bindings
    @Property(str, notify=settingsChanged)
    def postureSensitivity(self) -> str:
        ang = float(self._config.get("posture", "alert_threshold_angle", default=15.0))
        if ang <= 12.5:
            return "high"
        if ang >= 19.0:
            return "low"
        return "medium"

    @Property(float, notify=settingsChanged)
    def postureInterval(self) -> float:
        return float(self._config.get("posture", "check_interval", default=2.0))

    @Property(int, notify=settingsChanged)
    def hydrationGoal(self) -> int:
        return int(self._config.get("hydration", "daily_goal", default=8))

    @Property(int, notify=settingsChanged)
    def hydrationInterval(self) -> int:
        return int(self._config.get("hydration", "interval_minutes", default=45))

    @Property(int, notify=settingsChanged)
    def breakShortInterval(self) -> int:
        return int(self._config.get("breaks", "short_interval_minutes", default=20))

    @Property(int, notify=settingsChanged)
    def breakLongInterval(self) -> int:
        return int(self._config.get("breaks", "long_interval_minutes", default=60))

    @Property(bool, notify=settingsChanged)
    def voiceEnabled(self) -> bool:
        return bool(self._config.get("voice", "enabled", default=True))

    @Property(bool, notify=settingsChanged)
    def alwaysListen(self) -> bool:
        return bool(self._config.get("voice", "always_listen", default=True))

    @Property(bool, notify=settingsChanged)
    def ttsEnabled(self) -> bool:
        return bool(self._config.get("voice", "tts_enabled", default=True))

    @Property(str, notify=settingsChanged)
    def voiceName(self) -> str:
        return str(self._config.get("voice", "voice_name", default="Susan"))

    @Property(str, notify=settingsChanged)
    def asrEngine(self) -> str:
        return str(self._config.get("voice", "asr_engine", default="whisper"))

    @Property(bool, notify=settingsChanged)
    def dndMeetings(self) -> bool:
        return bool(self._config.get("context", "dnd_meetings", default=True))

    @Property(bool, notify=settingsChanged)
    def dndFullscreen(self) -> bool:
        return bool(self._config.get("context", "dnd_fullscreen", default=True))

    @Property(bool, notify=settingsChanged)
    def startWithWindows(self) -> bool:
        return bool(self._config.get("ui", "start_with_windows", default=False))

    @Property(bool, notify=settingsChanged)
    def adaptiveEnabled(self) -> bool:
        return bool(self._config.get("adaptive", "enabled", default=True))

    @Property(bool, notify=settingsChanged)
    def llmEnabled(self) -> bool:
        return bool(self._config.get("llm", "enabled", default=False))

    @Property(str, notify=settingsChanged)
    def llmEndpoint(self) -> str:
        return str(self._config.get("llm", "endpoint", default="http://localhost:11434"))

    @Property(str, notify=settingsChanged)
    def settingsFeedback(self) -> str:
        return self._settings_feedback

    # Deep Focus Sprint bindings
    @Property(bool, notify=focusChanged)
    def focusActive(self) -> bool:
        return self._focus_active

    @Property(int, notify=focusChanged)
    def focusTotalMinutes(self) -> int:
        return self._focus_total_minutes

    @Property(int, notify=focusChanged)
    def focusSecondsRemaining(self) -> int:
        return self._focus_seconds_left

    @Property(str, notify=focusChanged)
    def focusFormatted(self) -> str:
        m = self._focus_seconds_left // 60
        s = self._focus_seconds_left % 60
        return f"{m:02d}:{s:02d}"

    @Property(float, notify=focusChanged)
    def focusProgress(self) -> float:
        tot = max(1, self._focus_total_minutes * 60)
        return max(0.0, min(1.0, (tot - self._focus_seconds_left) / float(tot)))

    @Property(int, notify=focusChanged)
    def focusSprintsToday(self) -> int:
        return self._focus_sprints_today

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @Slot(str, str, str, str)
    @Slot(str, str, str)
    def showDesktopAlert(self, alert_type: str, title: str, message: str, reason: str = "") -> None:
        """Trigger always-on-top desktop banner overlay above active laptop apps."""
        def _apply() -> None:
            self._desktop_alert_type = alert_type
            self._desktop_alert_title = title
            self._desktop_alert_message = message
            self._desktop_alert_reason = reason
            self._is_desktop_alert_visible = True
            self.desktopAlertChanged.emit()
            self._alert_dismiss_timer.stop()
            self._alert_dismiss_timer.start(5500)

        _marshal_to_gui(self._guiCall, _apply)

    @Slot()
    def dismissDesktopAlert(self) -> None:
        """Dismiss floating desktop alert overlay."""
        def _apply() -> None:
            if self._is_desktop_alert_visible:
                self._is_desktop_alert_visible = False
                self.desktopAlertChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)

    @Slot(bool)
    def toggleMiniMode(self, enable: bool) -> None:
        if self._is_mini_mode != enable:
            self._is_mini_mode = enable
            self.miniModeChanged.emit(enable)

    @Slot()
    def toggleRail(self) -> None:
        self._rail_expanded = not self._rail_expanded
        self.railExpandedChanged.emit(self._rail_expanded)

    @Slot(bool)
    def setRailExpanded(self, expanded: bool) -> None:
        if self._rail_expanded != expanded:
            self._rail_expanded = expanded
            self.railExpandedChanged.emit(expanded)

    @Slot()
    def toggleCommandPalette(self) -> None:
        self._command_palette_open = not self._command_palette_open
        self.commandPaletteChanged.emit(self._command_palette_open)

    @Slot()
    def openCommandPalette(self) -> None:
        if not self._command_palette_open:
            self._command_palette_open = True
            self.commandPaletteChanged.emit(True)

    @Slot()
    def closeCommandPalette(self) -> None:
        if self._command_palette_open:
            self._command_palette_open = False
            self.commandPaletteChanged.emit(False)

    @Slot(str)
    def testAlert(self, alert_type: str) -> None:
        """Trigger an immediate test alert to verify banner, chime, and voice output."""
        logger.info("Triggering test alert: %s", alert_type)
        if alert_type == "posture":
            self._bus.publish(EventType.POSTURE_ALERT, forward_angle=24.5, shoulder_tilt=3.0, reason="Leaning Too Close to Screen")
        elif alert_type == "hydration":
            self._bus.publish(EventType.HYDRATION_REMINDER)
        elif alert_type == "break":
            self._bus.publish(EventType.BREAK_REMINDER, break_type="short", duration=20)

    @Slot(str)
    def navigate(self, scene: str) -> None:
        def _apply() -> None:
            if self._command_palette_open:
                self._command_palette_open = False
                self.commandPaletteChanged.emit(False)
            if self._current_scene != scene:
                self._current_scene = scene
                self.sceneChanged.emit(scene)
                logger.debug("Navigated to scene: %s", scene)

        _marshal_to_gui(self._guiCall, _apply)

    @Slot(str)
    def setTheme(self, theme: str) -> None:
        norm = "light" if str(theme).lower() == "light" else "dark"
        if self._theme != norm:
            self._theme = norm
            self._config.set("ui", "theme", norm)
            self._config.save()
            self.themeChanged.emit(norm)

    @Slot()
    def toggleTheme(self) -> None:
        self.setTheme("light" if self._theme == "dark" else "dark")

    @Slot(bool)
    def toggle3D(self, enable: bool) -> None:
        if self._is_3d_active != enable:
            self._is_3d_active = enable
            self._config.set("ui", "render_3d", enable)
            self._config.save()
            self.mode3DChanged.emit(self.is3DActive)

    @Slot(bool)
    def toggleReduceMotion(self, enable: bool) -> None:
        if self._reduce_motion != enable:
            self._reduce_motion = enable
            self._config.set("ui", "reduce_motion", enable)
            self._config.save()
            self.reduceMotionChanged.emit(enable)

    @Slot(bool)
    def toggleLowGraphics(self, enable: bool) -> None:
        if self._low_graphics != enable:
            self._low_graphics = enable
            self._config.set("ui", "low_graphics_mode", enable)
            self._config.save()
            self.lowGraphicsChanged.emit(enable)
            self.mode3DChanged.emit(self.is3DActive)

    @Slot(bool)
    def setCloseToTray(self, enable: bool) -> None:
        if self._close_to_tray != enable:
            self._close_to_tray = enable
            self._config.set("ui", "close_to_tray", enable)
            self._config.save()
            self.closeToTrayChanged.emit(enable)

    @Slot(str)
    def setPostureSensitivity(self, level: str) -> None:
        thresh_map = {"high": 12.0, "medium": 15.0, "low": 20.0}
        thresh = thresh_map.get(level, 15.0)
        self._config.set("posture", "alert_threshold_angle", thresh)
        self._config.save()
        self._settings_feedback = f"Posture sensitivity set to {level.title()} ({thresh:.0f}°)"
        self._bus.publish(EventType.CONFIG_CHANGED, section="posture")
        self.settingsChanged.emit()

    @Slot(float)
    def setPostureInterval(self, seconds: float) -> None:
        val = max(0.5, min(30.0, float(seconds)))
        self._config.set("posture", "check_interval", val)
        self._config.save()
        self._settings_feedback = f"Check interval updated to {val:.1f}s"
        self._bus.publish(EventType.CONFIG_CHANGED, section="posture")
        self.settingsChanged.emit()

    @Slot(int)
    def setHydrationGoal(self, glasses: int) -> None:
        val = max(1, min(24, int(glasses)))
        self._config.set("hydration", "daily_goal", val)
        self._config.save()
        self._settings_feedback = f"Daily water target set to {val} glasses"
        self._bus.publish(EventType.CONFIG_CHANGED, section="hydration")
        self.settingsChanged.emit()

    @Slot(int)
    def setHydrationInterval(self, minutes: int) -> None:
        val = max(10, min(180, int(minutes)))
        self._config.set("hydration", "interval_minutes", val)
        self._config.save()
        self._settings_feedback = f"Hydration interval set to {val} min"
        self._bus.publish(EventType.CONFIG_CHANGED, section="hydration")
        self.settingsChanged.emit()

    @Slot(int)
    def setBreakShortInterval(self, minutes: int) -> None:
        val = max(5, min(90, int(minutes)))
        self._config.set("breaks", "short_interval_minutes", val)
        self._config.save()
        self._settings_feedback = f"20-20-20 reminder interval set to {val} min"
        self._bus.publish(EventType.CONFIG_CHANGED, section="breaks")
        self.settingsChanged.emit()

    @Slot(int)
    def setBreakLongInterval(self, minutes: int) -> None:
        val = max(15, min(180, int(minutes)))
        self._config.set("breaks", "long_interval_minutes", val)
        self._config.save()
        self._settings_feedback = f"Movement break interval set to {val} min"
        self._bus.publish(EventType.CONFIG_CHANGED, section="breaks")
        self.settingsChanged.emit()

    @Slot(bool)
    def setVoiceEnabled(self, enable: bool) -> None:
        self._config.set("voice", "enabled", bool(enable))
        self._config.save()
        if self._voice:
            try:
                if enable and not self._voice.is_running:
                    self._voice.start()
                elif not enable and self._voice.is_running:
                    self._voice.stop()
            except Exception:
                pass
        self._settings_feedback = "Voice assistant enabled" if enable else "Voice assistant paused"
        self._bus.publish(EventType.CONFIG_CHANGED, section="voice")
        self.settingsChanged.emit()

    @Slot(bool)
    def setAlwaysListen(self, enable: bool) -> None:
        self._config.set("voice", "always_listen", bool(enable))
        self._config.save()
        if self._voice and hasattr(self._voice, "set_always_listen"):
            try:
                self._voice.set_always_listen(bool(enable))
            except Exception:
                pass
        self._settings_feedback = (
            "Direct hands-free listening enabled (no wake word needed)"
            if enable
            else "Wake-word mode active ('Hey Aura')"
        )
        self._bus.publish(EventType.CONFIG_CHANGED, section="voice")
        self.settingsChanged.emit()

    @Slot(bool)
    def setTtsEnabled(self, enable: bool) -> None:
        self._config.set("voice", "tts_enabled", bool(enable))
        self._config.save()
        self._settings_feedback = "Voice responses active" if enable else "Voice responses muted"
        self._bus.publish(EventType.CONFIG_CHANGED, section="voice")
        self.settingsChanged.emit()

    @Slot(str)
    def setVoiceName(self, name: str) -> None:
        clean = (name or "Susan").strip()
        self._config.set("voice", "voice_name", clean)
        self._config.save()
        self._settings_feedback = f"Assistant voice switched to {clean}"
        self._bus.publish(EventType.CONFIG_CHANGED, section="voice")
        self.settingsChanged.emit()
        self._bus.publish(EventType.VOICE_COMMAND, action="preview_voice")

    @Slot()
    def previewVoice(self) -> None:
        self._bus.publish(EventType.VOICE_COMMAND, action="preview_voice")

    @Slot(str)
    def setAsrEngine(self, engine: str) -> None:
        val = "vosk" if str(engine).strip().lower() == "vosk" else "whisper"
        self._config.set("voice", "asr_engine", val)
        self._config.save()
        if self._voice and getattr(self._voice, "wake_listener", None) is not None:
            wl = self._voice.wake_listener
            if val == "vosk":
                wl._whisper = None
            elif wl._whisper is None:
                try:
                    from aura.modules.whisper_asr import WhisperTranscriber
                    wl._whisper = WhisperTranscriber()
                    wl._whisper.load_async()
                except Exception:
                    pass
        self._settings_feedback = f"Speech engine set to {'Offline Whisper Neural' if val == 'whisper' else 'Vosk Fast'}"
        self._bus.publish(EventType.CONFIG_CHANGED, section="voice")
        self.settingsChanged.emit()

    @Slot(bool)
    def setDndMeetings(self, enable: bool) -> None:
        self._config.set("context", "dnd_meetings", bool(enable))
        self._config.save()
        self._bus.publish(EventType.CONFIG_CHANGED, section="context")
        self.settingsChanged.emit()

    @Slot(bool)
    def setDndFullscreen(self, enable: bool) -> None:
        self._config.set("context", "dnd_fullscreen", bool(enable))
        self._config.save()
        self._bus.publish(EventType.CONFIG_CHANGED, section="context")
        self.settingsChanged.emit()

    @Slot(bool)
    def setStartWithWindows(self, enable: bool) -> None:
        from aura.utils.system import add_to_startup
        self._config.set("ui", "start_with_windows", bool(enable))
        self._config.save()
        add_to_startup(bool(enable))
        self._settings_feedback = "Startup entry updated"
        self.settingsChanged.emit()

    @Slot(bool)
    def setAdaptiveEnabled(self, enable: bool) -> None:
        self._config.set("adaptive", "enabled", bool(enable))
        self._config.save()
        self._settings_feedback = "Adaptive scheduling enabled" if enable else "Adaptive scheduling disabled"
        self.settingsChanged.emit()

    @Slot(bool)
    def setLlmEnabled(self, enable: bool) -> None:
        self._config.set("llm", "enabled", bool(enable))
        self._config.save()
        self._settings_feedback = "Local Ollama LLM enabled" if enable else "Using clinical reasoning engine"
        self._bus.publish(EventType.CONFIG_CHANGED, section="llm")
        self.settingsChanged.emit()

    def _on_focus_tick(self) -> None:
        if not self._focus_active:
            return
        if self._focus_seconds_left > 1:
            self._focus_seconds_left -= 1
            self.focusChanged.emit()
        else:
            self._focus_timer.stop()
            self._focus_active = False
            self._focus_seconds_left = 0
            self._focus_sprints_today += 1
            self.focusChanged.emit()
            self._bus.publish(
                EventType.NOTIFICATION,
                title="Focus Sprint Complete",
                message=f"Completed {self._focus_total_minutes}m deep work sprint! Take a 20s eye break.",
            )
            self.showDesktopAlert(
                "break",
                "FOCUS SPRINT COMPLETE",
                f"You finished a {self._focus_total_minutes}-minute deep focus sprint. Rest your eyes for 20 seconds.",
                "Focus Recovery",
            )

    @Slot()
    @Slot(int)
    def startFocusSprint(self, minutes: int = 25) -> None:
        def _apply() -> None:
            mins = max(1, min(120, int(minutes)))
            self._focus_total_minutes = mins
            self._focus_seconds_left = mins * 60
            self._focus_active = True
            self._focus_timer.start()
            self.focusChanged.emit()
        _marshal_to_gui(self._guiCall, _apply)

    @Slot()
    def stopFocusSprint(self) -> None:
        def _apply() -> None:
            if self._focus_active:
                self._focus_timer.stop()
                self._focus_active = False
                self._focus_seconds_left = self._focus_total_minutes * 60
                self.focusChanged.emit()
        _marshal_to_gui(self._guiCall, _apply)

    @Slot()
    def resetSettingsDefaults(self) -> None:
        self._config.reset_defaults()
        self._config.save()
        self._theme = self._config.get("ui", "theme", default="dark")
        self._reduce_motion = self._config.get("ui", "reduce_motion", default=False)
        self._low_graphics = self._config.get("ui", "low_graphics_mode", default=False)
        self._close_to_tray = self._config.get("ui", "close_to_tray", default=False)
        self._settings_feedback = "Settings restored to factory defaults"
        self.themeChanged.emit(self._theme)
        self.reduceMotionChanged.emit(self._reduce_motion)
        self.lowGraphicsChanged.emit(self._low_graphics)
        self.closeToTrayChanged.emit(self._close_to_tray)
        self.settingsChanged.emit()
        self._bus.publish(EventType.CONFIG_CHANGED)

    @Slot()
    def minimizeToTray(self) -> None:
        """Hide window to background system tray cleanly without duplicate popups."""
        self.windowVisibilityChanged.emit(False)

    @Slot()
    def quitApp(self) -> None:
        """Terminate application completely."""
        self._bus.publish(EventType.APP_QUIT, reason="user_quit")
        from PySide6.QtCore import QCoreApplication
        app = QCoreApplication.instance()
        if app:
            app.quit()

    @Slot()
    def refreshScore(self) -> None:
        new_score = int(self._db.compute_wellness_score())
        if self._wellness_score != new_score:
            self._wellness_score = new_score
            self.wellnessScoreChanged.emit(new_score)

    def _on_config_changed(self, event: Event) -> None:
        def _apply() -> None:
            new_theme = self._config.get("ui", "theme", default=self._theme)
            if new_theme in ("dark", "light") and new_theme != self._theme:
                self._theme = new_theme
                self.themeChanged.emit(new_theme)
            self.settingsChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)

    def _on_fps_update(self, event: Event) -> None:
        def _apply() -> None:
            new_fps = int(event.data.get("fps", 60))
            if self._fps != new_fps:
                self._fps = new_fps
                self.fpsChanged.emit(new_fps)
                if new_fps < 20 and self._is_3d_active and not self._low_graphics:
                    logger.warning("FPS dropped below 20 (%d FPS). Auto-falling back to 2D mode.", new_fps)
                    self.toggleLowGraphics(True)

        _marshal_to_gui(self._guiCall, _apply)

    def _on_context_changed(self, event: Event) -> None:
        def _apply() -> None:
            is_dnd = bool(event.data.get("dnd", event.data.get("dnd_active", False)))
            is_meeting = bool(event.data.get("is_meeting", False))
            is_fs = bool(event.data.get("is_fullscreen", False))
            manual_ov = event.data.get("manual_override")
            self._dnd_active = is_dnd
            if manual_ov is True:
                self._context_status = "DND Override"
            elif is_meeting:
                self._context_status = "In Meeting (DND)"
            elif is_fs:
                self._context_status = "Fullscreen (DND)"
            else:
                self._context_status = "Focused"
            self.contextChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)


class OrbViewModel(QObject):
    """View-model driving the 60 FPS Aura Core orb animation, state, and audio reactivity."""

    _guiCall = Signal(object)

    orbStateChanged = Signal(str)
    orbToneChanged = Signal(str)
    energyChanged = Signal(float)
    colorChanged = Signal(str)
    pulseRateChanged = Signal(float)
    voiceTextChanged = Signal(str)
    isVoiceActiveChanged = Signal(bool)
    voiceLogChanged = Signal()
    copilotReplyChanged = Signal(str)
    requiresConfirmationChanged = Signal(bool)

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__()
        self._bus = event_bus
        self._state: str = "idle"
        self._orb_tone: str = "cyan"
        self._energy: float = 0.0
        self._color: str = "#38BDF8"
        self._pulse_rate: float = 1.0
        self._voice_text: str = ""
        self._copilot_reply: str = ""
        self._requires_confirmation: bool = False
        self._recent_voice_log: List[Dict[str, str]] = []

        self._guiCall.connect(self._execute_on_gui, Qt.ConnectionType.QueuedConnection)

        self._bus.subscribe(EventType.VOICE_STATUS, self._on_voice_status)
        self._bus.subscribe(EventType.ORB_STATE, self._on_orb_state)
        self._bus.subscribe(EventType.POSTURE_ALERT, self._on_posture_alert)
        self._bus.subscribe(EventType.POSTURE_STATUS, self._on_posture_status)

    @Slot(object)
    def _execute_on_gui(self, fn: Any) -> None:
        fn()

    @Property(str, notify=orbStateChanged)
    def orbState(self) -> str:
        return self._state

    @Property(str, notify=orbToneChanged)
    def orbTone(self) -> str:
        return self._orb_tone

    @Property(float, notify=energyChanged)
    def energy(self) -> float:
        return self._energy

    @Property(str, notify=colorChanged)
    def color(self) -> str:
        return self._color

    @Property(float, notify=pulseRateChanged)
    def pulseRate(self) -> float:
        return self._pulse_rate

    @Property(str, notify=voiceTextChanged)
    def voiceText(self) -> str:
        return self._voice_text

    @Property(bool, notify=isVoiceActiveChanged)
    def isVoiceActive(self) -> bool:
        return self._state in ("listening", "speaking", "heard")

    @Property(list, notify=voiceLogChanged)
    def recentVoiceLog(self) -> list:
        return self._recent_voice_log

    @Property(str, notify=copilotReplyChanged)
    def copilotReply(self) -> str:
        return self._copilot_reply

    @Property(bool, notify=requiresConfirmationChanged)
    def requiresConfirmation(self) -> bool:
        return self._requires_confirmation

    @Slot()
    def triggerVoice(self) -> None:
        self._bus.publish(EventType.VOICE_COMMAND, action="listen")

    @Slot(str)
    def submitPrompt(self, prompt: str) -> None:
        clean = (prompt or "").strip()
        if not clean:
            return
        self._bus.publish(EventType.VOICE_COMMAND, action="ask", text=clean)

    @Slot(bool)
    def confirmPendingAction(self, approved: bool) -> None:
        self._requires_confirmation = False
        self.requiresConfirmationChanged.emit(False)
        self._bus.publish(
            EventType.VOICE_COMMAND,
            action="ask",
            text="yes confirm" if approved else "cancel",
        )

    @Slot()
    def dismissVoice(self) -> None:
        self._voice_text = ""
        self._requires_confirmation = False
        self.setState("idle")
        self.voiceTextChanged.emit("")
        self.requiresConfirmationChanged.emit(False)
        self.isVoiceActiveChanged.emit(False)
        self._bus.publish(EventType.VOICE_COMMAND, action="cancel")

    @Slot(str)
    def setState(self, new_state: str) -> None:
        if self._state != new_state:
            self._state = new_state
            if new_state == "listening":
                self._color = "#6366F1"
                self._pulse_rate = 1.9
            elif new_state in ("speaking", "heard"):
                self._color = "#10B981"
                self._pulse_rate = 1.6
            elif new_state in ("alert", "red"):
                self._color = "#EF4444"
                self._orb_tone = "red"
                self._pulse_rate = 2.4
                self.orbToneChanged.emit(self._orb_tone)
            elif new_state in ("attention", "amber"):
                self._color = "#F59E0B"
                self._orb_tone = "amber"
                self._pulse_rate = 1.5
                self.orbToneChanged.emit(self._orb_tone)
            else:
                self._color = "#38BDF8"
                self._orb_tone = "cyan"
                self._pulse_rate = 1.0
                self.orbToneChanged.emit(self._orb_tone)
            self.orbStateChanged.emit(self._state)
            self.colorChanged.emit(self._color)
            self.pulseRateChanged.emit(self._pulse_rate)
            self.isVoiceActiveChanged.emit(self.isVoiceActive)

    def _on_orb_state(self, event: Event) -> None:
        tone = str(event.data.get("orb_state", "cyan")).lower()

        def _apply() -> None:
            if tone in ("cyan", "amber", "red"):
                self._orb_tone = tone
                self._color = "#EF4444" if tone == "red" else ("#F59E0B" if tone == "amber" else "#38BDF8")
                self.orbToneChanged.emit(self._orb_tone)
                self.colorChanged.emit(self._color)

        _marshal_to_gui(self._guiCall, _apply)

    @Slot(float)
    def setEnergy(self, val: float) -> None:
        val = max(0.0, min(val, 1.0))
        if abs(self._energy - val) > 0.02:
            self._energy = val
            self.energyChanged.emit(val)

    def _on_voice_status(self, event: Event) -> None:
        st = event.data.get("state", "idle")
        text = event.data.get("text", "")
        action = event.data.get("action", "")
        is_partial = bool(event.data.get("is_partial", False))
        needs_confirm = event.data.get("requires_confirmation")

        def _apply() -> None:
            self.setState(st)
            if needs_confirm is not None:
                val = bool(needs_confirm)
                if self._requires_confirmation != val:
                    self._requires_confirmation = val
                    self.requiresConfirmationChanged.emit(val)
            if text:
                self._voice_text = text
                self.voiceTextChanged.emit(self._voice_text)
                if st == "speaking" or (st == "heard" and "utterance" in event.data):
                    self._copilot_reply = text
                    self.copilotReplyChanged.emit(text)
                if st == "heard" and not is_partial:
                    self._recent_voice_log = ([{"text": text, "action": action or "command"}] + self._recent_voice_log)[:6]
                    self.voiceLogChanged.emit()
            elif st == "idle":
                self._voice_text = ""
                self.voiceTextChanged.emit("")
            self.isVoiceActiveChanged.emit(self.isVoiceActive)

        _marshal_to_gui(self._guiCall, _apply)

    def _on_posture_alert(self, event: Event) -> None:
        _marshal_to_gui(self._guiCall, lambda: self.setState("alert"))

    def _on_posture_status(self, event: Event) -> None:
        status = event.data.get("status", "good")
        aligned = event.data.get("aligned", True)

        def _apply() -> None:
            if self._state not in ("listening", "speaking", "heard"):
                if status == "good":
                    self.setState("idle")
                elif status in ("bad", "no_person", "low_light"):
                    self.setState("attention" if aligned is False else "idle")
                elif status == "calibrating":
                    self.setState("listening")

        _marshal_to_gui(self._guiCall, _apply)


class PostureViewModel(QObject):
    """View-model for live computer-vision posture diagnostics, OSHA audit & calibration."""

    _guiCall = Signal(object)

    telemetryChanged = Signal()
    landmarksChanged = Signal()
    calibrationProgressChanged = Signal(float)
    frameReady = Signal()
    privacyModeChanged = Signal(bool)
    ghostBaselineChanged = Signal(bool)
    cameraPausedChanged = Signal(bool)
    ergonomicChanged = Signal()
    stretchChanged = Signal()
    fatigueChanged = Signal()
    historyChanged = Signal()

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        posture_monitor: Optional[Any] = None,
        ergonomics: Optional[Any] = None,
        stretch_manager: Optional[Any] = None,
    ) -> None:
        super().__init__()
        self._config = config
        self._bus = event_bus
        self._posture = posture_monitor
        self._ergonomics = ergonomics
        self._stretch = stretch_manager

        self._guiCall.connect(self._execute_on_gui, Qt.ConnectionType.QueuedConnection)

        self._status: str = "initializing"
        self._forward_angle: float = 0.0
        self._shoulder_tilt: float = 0.0
        self._distance: float = 0.6
        self._distance_pct: int = 100
        self._neck_load_kg: float = 5.0
        self._ml_trained: bool = False
        self._ml_confidence: float = 1.0
        self._angle_history: List[Dict[str, Any]] = []
        self._aligned: bool = True
        self._person_detected: bool = False
        self._camera_available: bool = True
        self._diagnosis: str = "Initializing posture sensor..."
        self._landmarks_3d: List[float] = [0.0] * (33 * 3)
        self._calibrating: bool = False
        self._calibration_progress: float = 0.0
        self._frame_counter: int = 0
        self._privacy_mode: bool = False
        self._ghost_baseline: bool = False
        self._camera_paused: bool = False

        # Live ocular fatigue telemetry
        self._total_blinks: int = 0
        self._eye_perclos: float = 0.0
        self._stare_seconds: float = 0.0
        self._eye_drowsy: bool = False
        self._eye_staring: bool = False

        # OSHA Workstation audit state
        self._ergo_grade: Dict[str, Any] = {
            "grade": "A",
            "composite_score": 90.0,
            "sensor_score": 100.0,
            "workstation_score": 40,
            "recommendations": [],
        }
        if self._ergonomics:
            try:
                self._ergo_grade = self._ergonomics.evaluate_workstation()
            except Exception:
                pass

        # Stretch form evaluation state
        self._stretch_form: Dict[str, Any] = {
            "stage": 0,
            "good_form": True,
            "instruction": "Sit upright to begin guided decompression.",
        }

        self._bus.subscribe(EventType.POSTURE_STATUS, self._on_posture_status)
        self._bus.subscribe(EventType.POSTURE_CALIBRATED, self._on_posture_calibrated)
        self._bus.subscribe(EventType.POSTURE_SKELETON_3D, self._on_skeleton_3d)
        self._bus.subscribe(EventType.FATIGUE_STATUS, self._on_fatigue_status)

    @Slot(object)
    def _execute_on_gui(self, fn: Any) -> None:
        fn()

    @Property(str, notify=telemetryChanged)
    def status(self) -> str:
        return self._status

    @Property(bool, notify=telemetryChanged)
    def personDetected(self) -> bool:
        return self._person_detected

    @Property(bool, notify=telemetryChanged)
    def cameraAvailable(self) -> bool:
        return self._camera_available

    @Property(float, notify=telemetryChanged)
    def forwardAngle(self) -> float:
        return self._forward_angle

    @Property(float, notify=telemetryChanged)
    def shoulderTilt(self) -> float:
        return self._shoulder_tilt

    @Property(float, notify=telemetryChanged)
    def distance(self) -> float:
        return self._distance

    @Property(int, notify=telemetryChanged)
    def distancePct(self) -> int:
        return self._distance_pct

    @Property(float, notify=telemetryChanged)
    def neckLoadKg(self) -> float:
        return self._neck_load_kg

    @Property(str, notify=telemetryChanged)
    def neckLoadTier(self) -> str:
        if self._neck_load_kg >= 20.0:
            return "High Load"
        if self._neck_load_kg >= 14.0:
            return "Elevated"
        if self._neck_load_kg >= 10.0:
            return "Moderate"
        return "Neutral"

    @Property(bool, notify=telemetryChanged)
    def mlTrained(self) -> bool:
        return self._ml_trained

    @Property(float, notify=telemetryChanged)
    def mlConfidence(self) -> float:
        return self._ml_confidence

    @Property(list, notify=historyChanged)
    def angleHistory(self) -> list:
        return self._angle_history

    @Property(int, notify=fatigueChanged)
    def totalBlinks(self) -> int:
        return self._total_blinks

    @Property(float, notify=fatigueChanged)
    def eyePerclosPct(self) -> float:
        return round(self._eye_perclos * 100.0, 1)

    @Property(float, notify=fatigueChanged)
    def stareSeconds(self) -> float:
        return round(self._stare_seconds, 1)

    @Property(str, notify=fatigueChanged)
    def eyeStrainStatus(self) -> str:
        if self._eye_drowsy:
            return "Fatigued"
        if self._eye_staring:
            return "Stare Alert"
        return "Rested"

    @Property(bool, notify=telemetryChanged)
    def aligned(self) -> bool:
        return self._aligned

    @Property(str, notify=telemetryChanged)
    def diagnosis(self) -> str:
        return self._diagnosis

    @Property(list, notify=landmarksChanged)
    def landmarks3D(self) -> list:
        return self._landmarks_3d

    @Property(float, notify=calibrationProgressChanged)
    def calibrationProgress(self) -> float:
        return self._calibration_progress

    @Property(int, notify=frameReady)
    def frameId(self) -> int:
        return self._frame_counter

    @Property(bool, notify=privacyModeChanged)
    def privacyMode(self) -> bool:
        return self._privacy_mode

    @Property(bool, notify=ghostBaselineChanged)
    def ghostBaseline(self) -> bool:
        return self._ghost_baseline

    @Property(bool, notify=cameraPausedChanged)
    def cameraPaused(self) -> bool:
        return self._camera_paused

    @Property(dict, notify=ergonomicChanged)
    def ergonomicReport(self) -> dict:
        return self._ergo_grade

    @Property(dict, notify=stretchChanged)
    def stretchFeedback(self) -> dict:
        return self._stretch_form

    @Slot()
    def startCalibration(self) -> None:
        self._calibration_progress = 0.01
        self.calibrationProgressChanged.emit(0.01)
        self._bus.publish(EventType.VOICE_COMMAND, action="calibrate")

    @Slot()
    def calibrateCurrentPose(self) -> None:
        self._bus.publish(EventType.VOICE_COMMAND, action="set_current_baseline")

    @Slot(bool)
    def setPrivacyMode(self, val: bool) -> None:
        if self._privacy_mode != val:
            self._privacy_mode = val
            self.privacyModeChanged.emit(val)

    @Slot()
    def toggleGhostBaseline(self) -> None:
        self._ghost_baseline = not self._ghost_baseline
        if self._posture and hasattr(self._posture, "toggle_ghost_baseline"):
            self._ghost_baseline = self._posture.toggle_ghost_baseline(self._ghost_baseline)
        self.ghostBaselineChanged.emit(self._ghost_baseline)

    @Slot(bool)
    def setCameraPaused(self, pause: bool) -> None:
        if self._camera_paused != pause:
            self._camera_paused = pause
            if self._posture:
                if pause:
                    self._posture.pause()
                    self._status = "stopped"
                    self._diagnosis = "Camera paused by user"
                    self._person_detected = False
                    self.telemetryChanged.emit()
                else:
                    self._posture.resume()
                    self._status = "initializing"
                    self._diagnosis = "Resuming camera..."
                    self.telemetryChanged.emit()
            self.cameraPausedChanged.emit(pause)

    @Slot(bool, bool, bool, bool)
    def evaluateWorkstation(
        self,
        chair_ok: bool,
        feet_flat: bool,
        monitor_eye: bool,
        elbows_90: bool,
    ) -> None:
        if self._ergonomics:
            try:
                self._ergo_grade = self._ergonomics.evaluate_workstation(
                    chair_height_ok=chair_ok,
                    feet_flat_on_floor=feet_flat,
                    monitor_eye_level=monitor_eye,
                    elbows_at_90_deg=elbows_90,
                )
                self.ergonomicChanged.emit()
                return
            except Exception:
                pass
        pts = sum(10 if x else 0 for x in (chair_ok, feet_flat, monitor_eye, elbows_90))
        comp = round(60.0 + pts, 1)
        grade = "A+" if comp >= 93 else ("A" if comp >= 85 else ("B" if comp >= 75 else "C"))
        self._ergo_grade = {
            "grade": grade,
            "composite_score": comp,
            "sensor_score": 100.0,
            "workstation_score": pts,
            "recommendations": [],
        }
        self.ergonomicChanged.emit()

    @Slot(int)
    def setStretchStage(self, stage: int) -> None:
        if self._stretch:
            self._stretch._current_stage = max(0, min(2, int(stage)))
            res = self._stretch.evaluate_stretch_pose(self._forward_angle, self._shoulder_tilt)
            self._stretch_form = res
            self.stretchChanged.emit()

    def notify_frame_ready(self) -> None:
        _marshal_to_gui(self._guiCall, self._inc_frame_counter)

    def _inc_frame_counter(self) -> None:
        self._frame_counter += 1
        self.frameReady.emit()

    def _on_posture_status(self, event: Event) -> None:
        data = dict(event.data)

        def _apply() -> None:
            st = str(data.get("status", "good"))
            self._status = st
            self._camera_available = st != "no_camera"
            self._person_detected = st in ("good", "bad", "calibrating")

            if "forward_angle" in data:
                self._forward_angle = float(data["forward_angle"])
                if "neck_load_kg" in data:
                    self._neck_load_kg = float(data["neck_load_kg"])
                else:
                    from aura.modules.posture import compute_cervical_load_kg
                    self._neck_load_kg = compute_cervical_load_kg(self._forward_angle)
            elif not self._person_detected:
                self._forward_angle = 0.0
                self._neck_load_kg = 5.0

            if "shoulder_tilt" in data:
                self._shoulder_tilt = float(data["shoulder_tilt"])
            elif not self._person_detected:
                self._shoulder_tilt = 0.0

            if "distance_ratio" in data:
                self._distance = float(data["distance_ratio"])
            if "distance_pct" in data:
                self._distance_pct = int(data["distance_pct"])
            if "ml_trained" in data:
                self._ml_trained = bool(data["ml_trained"])
            if "ml_confidence" in data:
                self._ml_confidence = float(data["ml_confidence"])

            self._aligned = bool(data.get("aligned", st == "good"))

            if self._person_detected:
                self._angle_history = (self._angle_history + [{"angle": round(self._forward_angle, 1), "aligned": self._aligned}])[-30:]
                self.historyChanged.emit()

            reason = data.get("reason") or data.get("diagnosis")
            if not reason:
                fallback_reasons = {
                    "no_camera": "Camera unavailable",
                    "low_light": "Low light detected",
                    "no_person": "No person in frame",
                    "calibrating": "Calibrating upright baseline",
                    "stopped": "Monitoring paused",
                }
                reason = fallback_reasons.get(st, "Good Posture" if self._aligned else "Posture deviation")
            self._diagnosis = str(reason)

            if "calibration_progress" in data:
                self._calibration_progress = float(data["calibration_progress"])
                self.calibrationProgressChanged.emit(self._calibration_progress)

            if self._stretch and self._person_detected:
                try:
                    self._stretch_form = self._stretch.evaluate_stretch_pose(self._forward_angle, self._shoulder_tilt)
                    self.stretchChanged.emit()
                except Exception:
                    pass

            self.telemetryChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)

    def _on_posture_calibrated(self, event: Event) -> None:
        data = dict(event.data)

        def _apply() -> None:
            prog = data.get("progress")
            if prog is not None:
                self._calibration_progress = float(prog)
                self.calibrationProgressChanged.emit(self._calibration_progress)
            elif data.get("baseline") is not None:
                self._calibration_progress = 1.0
                self.calibrationProgressChanged.emit(1.0)
            if data.get("baseline") is not None:
                # Reset bar to idle cleanly after completion pause
                QTimer.singleShot(1500, self._reset_calib_bar)

        _marshal_to_gui(self._guiCall, _apply)

    def _reset_calib_bar(self) -> None:
        self._calibration_progress = 0.0
        self.calibrationProgressChanged.emit(0.0)

    def _on_skeleton_3d(self, event: Event) -> None:
        coords = event.data.get("landmarks_flat", [])
        if coords:
            def _apply() -> None:
                self._landmarks_3d = coords
                self.landmarksChanged.emit()
            _marshal_to_gui(self._guiCall, _apply)

    def _on_fatigue_status(self, event: Event) -> None:
        data = dict(event.data)

        def _apply() -> None:
            self._total_blinks = int(data.get("total_blinks", self._total_blinks))
            self._eye_perclos = float(data.get("perclos", self._eye_perclos))
            self._stare_seconds = float(data.get("stare_duration", self._stare_seconds))
            self._eye_drowsy = bool(data.get("drowsy", False))
            self._eye_staring = bool(data.get("prolonged_stare", False))
            self.fatigueChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)


class HydrationViewModel(QObject):
    """View-model for hydration station, daily goals, and countdown tracking."""

    _guiCall = Signal(object)

    hydrationChanged = Signal()
    countdownChanged = Signal()

    def __init__(self, config: AuraConfig, event_bus: EventBus, db: DatabaseManager) -> None:
        super().__init__()
        self._config = config
        self._bus = event_bus
        self._db = db

        self._guiCall.connect(self._execute_on_gui, Qt.ConnectionType.QueuedConnection)

        self._glasses: int = 0
        self._goal: int = self._config.get("hydration", "daily_goal", default=8)
        self._interval_minutes: int = self._config.get("hydration", "interval_minutes", default=45)
        self._remaining_seconds: int = self._interval_minutes * 60
        self._sync_today()

        self._bus.subscribe(EventType.HYDRATION_LOGGED, self._on_hydration_event)
        self._bus.subscribe(EventType.HYDRATION_RESET, self._on_hydration_event)
        self._bus.subscribe(EventType.CONFIG_CHANGED, self._on_config_changed)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

    @Slot(object)
    def _execute_on_gui(self, fn: Any) -> None:
        fn()

    def _on_tick(self) -> None:
        if self._remaining_seconds > 0:
            self._remaining_seconds -= 1
        else:
            self._remaining_seconds = self._interval_minutes * 60
        self.countdownChanged.emit()

    def _sync_today(self) -> None:
        water_log = self._db.get_water_log(date.today())
        self._glasses = sum(entry.get("glasses", 0) for entry in water_log)

    @Property(int, notify=hydrationChanged)
    def todayCount(self) -> int:
        return self._glasses

    @Property(int, notify=hydrationChanged)
    def dailyGoal(self) -> int:
        return self._goal

    @Property(int, notify=hydrationChanged)
    def goalRemaining(self) -> int:
        return max(0, self._goal - self._glasses)

    @Property(float, notify=hydrationChanged)
    def fillPercentage(self) -> float:
        return min(1.0, max(0.0, self._glasses / max(1, self._goal)))

    @Property(bool, notify=hydrationChanged)
    def isGoalMet(self) -> bool:
        return self._glasses >= self._goal

    @Property(str, notify=countdownChanged)
    def nextReminderCountdown(self) -> str:
        m = self._remaining_seconds // 60
        s = self._remaining_seconds % 60
        return f"{m:02d}:{s:02d}"

    @Property(int, notify=countdownChanged)
    def nextReminderSeconds(self) -> int:
        return self._remaining_seconds

    @Slot()
    @Slot(int)
    def logDrink(self, glasses: int = 1) -> None:
        def _apply() -> None:
            count = max(1, int(glasses))
            self._db.log_water(count)
            self._sync_today()
            self._remaining_seconds = self._interval_minutes * 60
            self.hydrationChanged.emit()
            self.countdownChanged.emit()
            self._bus.publish(
                EventType.HYDRATION_LOGGED,
                glasses=count,
                today_total=self._glasses,
                goal=self._goal,
                goal_met=self._glasses >= self._goal,
            )
            self._bus.publish(
                EventType.NOTIFICATION,
                title="Aura Hydration",
                message=f"Logged {count} glass (+{250 * count}ml). Today: {self._glasses}/{self._goal} glasses.",
            )
        _marshal_to_gui(self._guiCall, _apply)

    @Slot()
    def snooze(self) -> None:
        def _apply() -> None:
            snooze_min = int(self._config.get("hydration", "snooze_minutes", default=5))
            self._remaining_seconds = snooze_min * 60
            self.countdownChanged.emit()
            self._bus.publish(
                EventType.NOTIFICATION,
                title="Aura Hydration",
                message=f"Hydration reminder snoozed for {snooze_min} minutes.",
            )
        _marshal_to_gui(self._guiCall, _apply)

    def _on_hydration_event(self, event: Event) -> None:
        def _apply() -> None:
            self._sync_today()
            self._remaining_seconds = self._interval_minutes * 60
            self.hydrationChanged.emit()
            self.countdownChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)

    def _on_config_changed(self, event: Event) -> None:
        def _apply() -> None:
            new_goal = int(self._config.get("hydration", "daily_goal", default=8))
            new_int = int(self._config.get("hydration", "interval_minutes", default=45))
            changed = (new_goal != self._goal)
            self._goal = new_goal
            self._interval_minutes = new_int
            if changed:
                self.hydrationChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)


class BreakViewModel(QObject):
    """View-model for 20-20-20 eye break scene and compliance tracking."""

    _guiCall = Signal(object)

    breakStateChanged = Signal()
    countdownChanged = Signal()

    def __init__(self, config: AuraConfig, event_bus: EventBus, db: DatabaseManager) -> None:
        super().__init__()
        self._config = config
        self._bus = event_bus
        self._db = db

        self._guiCall.connect(self._execute_on_gui, Qt.ConnectionType.QueuedConnection)

        self._is_active: bool = False
        self._break_type: str = "short"
        self._duration: int = 20
        self._seconds_left: int = 20

        self._short_interval: int = int(self._config.get("breaks", "short_interval_minutes", default=20)) * 60
        self._next_break_seconds: int = self._short_interval
        self._active_seconds: int = 0
        self._breaks_taken: int = 0
        self._breaks_skipped: int = 0
        self._sync_break_counts()

        self._bus.subscribe(EventType.BREAK_REMINDER, self._on_break_reminder)
        self._bus.subscribe(EventType.BREAK_TAKEN, self._on_break_ended)
        self._bus.subscribe(EventType.BREAK_SKIPPED, self._on_break_ended)
        self._bus.subscribe(EventType.CONFIG_CHANGED, self._on_config_changed)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

    @Slot(object)
    def _execute_on_gui(self, fn: Any) -> None:
        fn()

    def _sync_break_counts(self) -> None:
        summary = self._db.get_today_summary()
        self._breaks_taken = int(summary.get("breaks_taken", 0))
        self._breaks_skipped = int(summary.get("breaks_skipped", 0))

    def _on_tick(self) -> None:
        if self._is_active:
            if self._seconds_left > 0:
                self._seconds_left -= 1
                self.breakStateChanged.emit()
                if self._seconds_left == 0:
                    self.takeBreak()
        else:
            self._active_seconds += 1
            if self._next_break_seconds > 0:
                self._next_break_seconds -= 1
            else:
                self._next_break_seconds = self._short_interval
            self.countdownChanged.emit()

    @Property(bool, notify=breakStateChanged)
    def isBreakActive(self) -> bool:
        return self._is_active

    @Property(str, notify=breakStateChanged)
    def breakType(self) -> str:
        return self._break_type

    @Property(int, notify=breakStateChanged)
    def secondsRemaining(self) -> int:
        return self._seconds_left

    @Property(str, notify=countdownChanged)
    def nextBreakCountdown(self) -> str:
        m = self._next_break_seconds // 60
        s = self._next_break_seconds % 60
        return f"{m:02d}:{s:02d}"

    @Property(int, notify=countdownChanged)
    def nextBreakSeconds(self) -> int:
        return self._next_break_seconds

    @Property(str, notify=countdownChanged)
    def activeTimeFormatted(self) -> str:
        m = self._active_seconds // 60
        s = self._active_seconds % 60
        return f"{m}m {s:02d}s"

    @Property(int, notify=countdownChanged)
    def breaksTakenToday(self) -> int:
        return self._breaks_taken

    @Property(int, notify=countdownChanged)
    def breaksSkippedToday(self) -> int:
        return self._breaks_skipped

    @Slot(int)
    def startBreakNow(self, duration: int = 20) -> None:
        """Manually trigger or test a screen break session."""
        def _apply() -> None:
            self._break_type = "short" if duration <= 30 else "long"
            self._duration = duration
            self._seconds_left = duration
            self._is_active = True
            self.breakStateChanged.emit()
            self.countdownChanged.emit()
        _marshal_to_gui(self._guiCall, _apply)

    @Slot()
    def takeBreak(self) -> None:
        self._db.log_break(self._break_type, "taken", duration_seconds=float(self._duration))
        self._bus.publish(EventType.BREAK_TAKEN, break_type=self._break_type)
        self._is_active = False
        self._next_break_seconds = self._short_interval
        self._active_seconds = 0
        self._sync_break_counts()
        self.breakStateChanged.emit()
        self.countdownChanged.emit()

    @Slot()
    def skipBreak(self) -> None:
        self._db.log_break(self._break_type, "skipped", duration_seconds=0.0)
        self._bus.publish(EventType.BREAK_SKIPPED, break_type=self._break_type)
        self._is_active = False
        self._next_break_seconds = self._short_interval
        self._sync_break_counts()
        self.breakStateChanged.emit()
        self.countdownChanged.emit()

    def _on_break_reminder(self, event: Event) -> None:
        data = dict(event.data)

        def _apply() -> None:
            self._break_type = str(data.get("break_type", "short"))
            self._duration = int(data.get("duration", 20))
            self._seconds_left = self._duration
            self._is_active = True
            self.breakStateChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)

    def _on_break_ended(self, event: Event) -> None:
        def _apply() -> None:
            self._is_active = False
            self._next_break_seconds = self._short_interval
            self._sync_break_counts()
            self.breakStateChanged.emit()
            self.countdownChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)

    def _on_config_changed(self, event: Event) -> None:
        def _apply() -> None:
            self._short_interval = int(self._config.get("breaks", "short_interval_minutes", default=20)) * 60
            self.countdownChanged.emit()

        _marshal_to_gui(self._guiCall, _apply)


class AnalyticsViewModel(QObject):
    """View-model for 7-day charts, clinical coaching cards, adaptive insights, and exports."""

    _guiCall = Signal(object)
    analyticsChanged = Signal()

    def __init__(
        self,
        db: DatabaseManager,
        config: Optional[AuraConfig] = None,
        insights_engine: Optional[Any] = None,
        adaptive_scheduler: Optional[Any] = None,
        llm_coach: Optional[Any] = None,
        event_bus: Optional[EventBus] = None,
    ) -> None:
        super().__init__()
        self._db = db
        self._config = config
        self._insights = insights_engine
        self._adaptive = adaptive_scheduler
        self._coach = llm_coach
        self._bus = event_bus
        self._coach_busy: bool = False
        self._coach_reply: str = (
            self._coach.get_advice("workstation setup")
            if self._coach
            else "Align the top third of your display with your natural eye level and maintain an arm's reach viewing distance."
        )

        self._guiCall.connect(self._execute_on_gui, Qt.ConnectionType.QueuedConnection)
        if self._bus is not None:
            for ev in (EventType.HYDRATION_LOGGED, EventType.BREAK_TAKEN, EventType.BREAK_SKIPPED, EventType.CONFIG_CHANGED):
                self._bus.subscribe(ev, lambda e: _marshal_to_gui(self._guiCall, self.refresh))

    @Slot(object)
    def _execute_on_gui(self, fn: Any) -> None:
        fn()

    @Slot()
    def refresh(self) -> None:
        self.analyticsChanged.emit()

    @Property(dict, notify=analyticsChanged)
    def scoreBreakdown(self) -> dict:
        return self._db.get_wellness_breakdown()

    @Property(list, notify=analyticsChanged)
    def weeklyScores(self) -> list:
        summary = self._db.get_weekly_summary()
        return [float(day.get("wellness_score", 0.0)) for day in reversed(summary)]

    @Property(list, notify=analyticsChanged)
    def weeklyHistory(self) -> list:
        """Chronological 7-day records with formatted weekday labels."""
        raw = list(reversed(self._db.get_weekly_summary()))
        today_iso = date.today().isoformat()
        enriched: List[Dict[str, Any]] = []
        for idx, item in enumerate(raw):
            d_str = str(item.get("date", ""))
            try:
                dt = date.fromisoformat(d_str)
                day_label = "Today" if d_str == today_iso else dt.strftime("%a")
            except Exception:
                day_label = f"Day {idx + 1}"
            good_m = round(float(item.get("good_posture_seconds", 0.0)) / 60.0, 1)
            bad_m = round(float(item.get("bad_posture_seconds", 0.0)) / 60.0, 1)
            score = round(float(item.get("wellness_score", 0.0)), 1)
            enriched.append({
                "date": d_str,
                "day": day_label,
                "score": score,
                "good_min": good_m,
                "bad_min": bad_m,
                "glasses": int(item.get("glasses_drunk", 0)),
                "breaks": int(item.get("breaks_taken", 0)),
                "status": "Optimal" if score >= 80 else ("Balanced" if score >= 50 else "Low Data"),
            })
        return enriched

    @Property(list, notify=analyticsChanged)
    def coachingCards(self) -> list:
        if self._insights:
            try:
                cards = self._insights.get_coaching_cards()
                if cards:
                    return cards
            except Exception:
                pass
        return [
            {
                "title": "Cervical Alignment Rhythm",
                "badge": "ERGONOMICS",
                "text": "Keep your monitor elevated to eye level at 50-70cm distance to reduce suboccipital fatigue.",
                "type": "positive",
            },
            {
                "title": "Hydration Disc Elasticity",
                "badge": "HYDRATION",
                "text": "Consistent hydration across the workday maintains spinal disc elasticity and cognitive focus.",
                "type": "info",
            },
            {
                "title": "20-20-20 Optical Rest",
                "badge": "EYE CARE",
                "text": "Every 20 minutes, gaze 20 feet into the distance for 20 seconds to relax ocular focus.",
                "type": "tip",
            },
        ]

    @Property(str, notify=analyticsChanged)
    def adaptiveRecommendation(self) -> str:
        if self._adaptive:
            try:
                _, _, explanation = self._adaptive.get_next_recommendation()
                return explanation
            except Exception:
                pass
        return "20 min gentle cadence calibrated for sustained focus and high break compliance."

    @Property(str, notify=analyticsChanged)
    def coachAdvice(self) -> str:
        return self._coach_reply

    @Property(bool, notify=analyticsChanged)
    def coachBusy(self) -> bool:
        return self._coach_busy

    @Slot(str)
    def askCoach(self, query: str) -> None:
        clean_q = (query or "").strip() or "workstation wellness summary"
        if not self._coach:
            from aura.modules.llm_coach import LLMCoach
            local_coach = LLMCoach(self._config, self._bus, db=self._db) if self._config and self._bus else None
            self._coach_reply = local_coach.get_advice(clean_q) if local_coach else "Maintain neutral neck posture, elbows at 90 degrees, and blink gently every 4 seconds."
            self.analyticsChanged.emit()
            return

        if getattr(self._coach, "is_enabled_in_config", lambda: False)():
            self._coach_busy = True
            self.analyticsChanged.emit()

            def _worker() -> None:
                try:
                    reply = self._coach.get_advice(clean_q)
                except Exception:
                    reply = "Maintain neutral neck posture, elbows at 90 degrees, and blink gently every 4 seconds."

                def _done() -> None:
                    self._coach_reply = reply
                    self._coach_busy = False
                    self.analyticsChanged.emit()

                _marshal_to_gui(self._guiCall, _done)

            threading.Thread(target=_worker, daemon=True, name="aura-coach").start()
        else:
            try:
                self._coach_reply = self._coach.get_advice(clean_q)
            except Exception:
                self._coach_reply = "Maintain neutral neck posture, elbows at 90 degrees, and blink gently every 4 seconds."
            self.analyticsChanged.emit()

    @Slot(str, str, result=int)
    def exportCsv(self, table: str, destination: str) -> int:
        try:
            dest_path = Path(destination)
            if not dest_path.is_absolute():
                dest_path = Path.home() / "Desktop" / dest_path.name
            return self._db.export_csv(table, str(dest_path))
        except Exception as exc:
            logger.error("CSV Export failed: %s", exc)
            return 0

    @Slot(result=str)
    def exportPdf(self) -> str:
        try:
            from aura.utils.pdf_report import generate_weekly_pdf
            weekly = self._db.get_weekly_summary()
            avg_score = sum(d.get("wellness_score", 0.0) for d in weekly) / max(1, len(weekly))
            out_path = Path.home() / "Desktop" / "Aura_Weekly_Wellness_Report.pdf"
            generate_weekly_pdf(str(out_path), weekly, avg_score)
            return str(out_path)
        except Exception as exc:
            logger.error("PDF Export failed: %s", exc)
            return ""

    @Slot()
    def purgeAllData(self) -> None:
        self._db.purge_all_user_data()
        self.analyticsChanged.emit()


class AchievementsViewModel(QObject):
    """View-model for achievements, streaks, and milestone progression."""

    _guiCall = Signal(object)
    achievementsChanged = Signal()

    _MILESTONE_CATALOG = [
        {
            "key": "posture_master",
            "title": "Posture Master",
            "description": "Maintain over 90% aligned posture across a workday session",
            "iconName": "target",
            "accent": "#F59E0B",
        },
        {
            "key": "hydro_champ",
            "title": "Hydro Champion",
            "description": "Reach your complete daily hydration target",
            "iconName": "droplets",
            "accent": "#38BDF8",
        },
        {
            "key": "vision_guardian",
            "title": "Vision Defender",
            "description": "Complete 4 scheduled 20-20-20 eye decompression breaks",
            "iconName": "eye",
            "accent": "#6366F1",
        },
        {
            "key": "streak_master",
            "title": "7-Day Consistency",
            "description": "Maintain healthy active streak for 7 consecutive days",
            "iconName": "flame",
            "accent": "#10B981",
        },
    ]

    def __init__(self, event_bus: EventBus, db: DatabaseManager) -> None:
        super().__init__()
        self._bus = event_bus
        self._db = db

        self._guiCall.connect(self._execute_on_gui, Qt.ConnectionType.QueuedConnection)

        self._bus.subscribe(EventType.ACHIEVEMENT_UNLOCKED, self._on_achievement)
        self._bus.subscribe(EventType.STREAK_UPDATED, self._on_streak)
        self._bus.subscribe(EventType.HYDRATION_LOGGED, lambda e: _marshal_to_gui(self._guiCall, self.achievementsChanged.emit))
        self._bus.subscribe(EventType.BREAK_TAKEN, lambda e: _marshal_to_gui(self._guiCall, self.achievementsChanged.emit))

    @Slot(object)
    def _execute_on_gui(self, fn: Any) -> None:
        fn()

    @Property(list, notify=achievementsChanged)
    def unlockedAchievements(self) -> list:
        return self._db.get_achievements()

    @Property(int, notify=achievementsChanged)
    def streakDays(self) -> int:
        s = self._db.get_streak("wellness")
        return int(s.get("current_streak", 0))

    @Property(int, notify=achievementsChanged)
    def maxStreakDays(self) -> int:
        s = self._db.get_streak("wellness")
        return int(s.get("max_streak", 0))

    @Property(str, notify=achievementsChanged)
    def rankTitle(self) -> str:
        days = self.streakDays
        unlocked_cnt = len(self.unlockedAchievements)
        if days >= 14 or unlocked_cnt >= 3:
            return "Level 4 • Ergonomic Steward"
        if days >= 7 or unlocked_cnt >= 2:
            return "Level 3 • Alignment Adept"
        if days >= 3 or unlocked_cnt >= 1:
            return "Level 2 • Habit Builder"
        return "Level 1 • Mindful Desk"

    @Property(list, notify=achievementsChanged)
    def badgeCatalog(self) -> list:
        """All achievement cards merged with real database unlock state & progress."""
        unlocked_map = {a["key"]: a for a in self._db.get_achievements()}
        summary = self._db.get_today_summary()
        streak = self.streakDays
        result = []
        for item in self._MILESTONE_CATALOG:
            key = item["key"]
            db_row = unlocked_map.get(key)
            unlocked = db_row is not None
            progress_lbl = "UNLOCKED"
            if not unlocked:
                if key == "hydro_champ":
                    progress_lbl = f"{summary.get('glasses_drunk', 0)} / 8 glasses"
                elif key == "vision_guardian":
                    progress_lbl = f"{summary.get('breaks_taken', 0)} / 4 breaks"
                elif key == "streak_master":
                    progress_lbl = f"{min(7, streak)} / 7 days"
                else:
                    good = summary.get("good_posture_seconds", 0.0)
                    tot = good + summary.get("bad_posture_seconds", 0.0)
                    pct = int((good / tot) * 100) if tot > 0 else 0
                    progress_lbl = f"{pct}% aligned"
            result.append({
                "key": key,
                "title": item["title"],
                "description": item["description"],
                "iconName": item["iconName"],
                "accent": item["accent"],
                "unlocked": unlocked,
                "statusText": progress_lbl,
            })
        return result

    def _on_achievement(self, event: Event) -> None:
        _marshal_to_gui(self._guiCall, self.achievementsChanged.emit)

    def _on_streak(self, event: Event) -> None:
        _marshal_to_gui(self._guiCall, self.achievementsChanged.emit)
