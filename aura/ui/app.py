"""Main PySide6 + QML application window and orchestration for Aura.

Exposes view-models to the dual-theme QML design system with Lucide icons,
live camera telemetry, offline voice assistant, and system tray orchestration.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import cv2
import numpy as np

from PySide6.QtCore import QCoreApplication, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickControls2 import QQuickStyle

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import Event, EventBus, EventType
from aura.core.health import SystemHealthInspector
from aura.core.scheduler import SchedulerManager
from aura.ui.tray import SystemTray
from aura.ui.viewmodels import (
    AchievementsViewModel,
    AnalyticsViewModel,
    AppViewModel,
    BreakViewModel,
    HydrationViewModel,
    OrbViewModel,
    PostureViewModel,
)
from aura.utils.notifications import send_notification

logger = logging.getLogger(__name__)


def apply_windows_title_bar_theme(hwnd: int, is_dark: bool = True) -> None:
    """Apply modern Windows 11 DWM immersive dark/light caption styling cleanly."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            from ctypes import byref, c_int

            dwmapi = ctypes.windll.dwmapi
            dark_mode = c_int(1 if is_dark else 0)
            res = dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(dark_mode), ctypes.sizeof(dark_mode))
            if res != 0:
                dwmapi.DwmSetWindowAttribute(hwnd, 19, byref(dark_mode), ctypes.sizeof(dark_mode))

            if is_dark:
                border_color = c_int(0x001E1712)   # #12171E
                caption_color = c_int(0x000B0807)  # Obsidian #07080B (BGR)
                text_color = c_int(0x00FCFAF8)     # #F8FAFC
            else:
                border_color = c_int(0x00F0E8E2)   # Slate #E2E8F0 (BGR)
                caption_color = c_int(0x00F9F7F6)  # Porcelain #F6F7F9 (BGR)
                text_color = c_int(0x002A170F)     # #0F172A

            dwmapi.DwmSetWindowAttribute(hwnd, 34, byref(border_color), ctypes.sizeof(border_color))
            dwmapi.DwmSetWindowAttribute(hwnd, 35, byref(caption_color), ctypes.sizeof(caption_color))
            dwmapi.DwmSetWindowAttribute(hwnd, 36, byref(text_color), ctypes.sizeof(text_color))
            logger.debug("Applied Windows %s title bar to HWND %s.", "dark" if is_dark else "light", hwnd)
        except Exception as exc:
            logger.debug("Failed to set DWM title bar: %s", exc)


# Backwards compatibility alias
def apply_windows_dark_title_bar(hwnd: int) -> None:
    apply_windows_title_bar_theme(hwnd, is_dark=True)


class CameraImageProvider(QQuickImageProvider):
    """Provides real-time camera frames and posture wireframes to QML."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        import threading
        self._lock = threading.Lock()
        img = np.zeros((360, 480, 3), dtype=np.uint8)
        img[:] = (11, 8, 7)  # #07080B in BGR
        cv2.circle(img, (240, 155), 34, (248, 189, 56), 2, cv2.LINE_AA)
        cv2.circle(img, (240, 155), 14, (241, 102, 99), -1, cv2.LINE_AA)
        cv2.putText(img, "AURA VISION STUDIO", (152, 224), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (248, 250, 252), 1, cv2.LINE_AA)
        cv2.putText(img, "INITIALIZING SENSOR...", (158, 248), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (148, 163, 184), 1, cv2.LINE_AA)
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        self._image = QImage(rgb.data, 480, 360, 480 * 3, QImage.Format.Format_RGB888).copy()

    def update_frame(self, bgr_frame: np.ndarray) -> None:
        try:
            h, w = bgr_frame.shape[:2]
            target_w = 640
            target_h = int(h * (target_w / float(w)))
            resized = cv2.resize(bgr_frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            rh, rw, ch = rgb.shape
            bytes_per_line = ch * rw
            qimg = QImage(rgb.data, rw, rh, bytes_per_line, QImage.Format.Format_RGB888).copy()
            with self._lock:
                self._image = qimg
        except Exception as exc:
            logger.debug("Error converting camera frame to QImage: %s", exc)

    def requestImage(self, id: str, size: Any, requestedSize: Any) -> QImage:
        with self._lock:
            return self._image


class _GuiDispatcher(QObject):
    """Marshals background-thread UI actions onto the Qt main GUI thread safely."""

    invoke = Signal(object)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.invoke.connect(self._run, Qt.ConnectionType.QueuedConnection)

    @Slot(object)
    def _run(self, fn: Any) -> None:
        try:
            fn()
        except Exception as exc:
            logger.debug("Queued GUI action failed: %s", exc)


class AuraUI:
    """Main desktop user interface container for Aura using PySide6 and Qt Quick."""

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        scheduler: SchedulerManager,
        modules: List[Any],
    ) -> None:
        self._config = config
        self._bus = event_bus
        self._db = db
        self._scheduler = scheduler
        self._modules = modules

        # Extract core and Tier 2/3 plugin modules cleanly
        mod_map = {type(m).__name__: m for m in self._modules}
        self._voice = mod_map.get("VoiceAssistant")
        self._posture = mod_map.get("PostureMonitor")
        self._hydration = mod_map.get("HydrationTracker") or mod_map.get("HydrationManager")
        self._breaks = mod_map.get("BreakManager")
        self._insights = mod_map.get("InsightsEngine")
        self._context = mod_map.get("ContextManager")
        self._adaptive = mod_map.get("AdaptiveScheduler")
        self._stretch = mod_map.get("GuidedStretchManager")
        self._ergonomics = mod_map.get("ErgonomicReportCard")
        self._fatigue = mod_map.get("FatigueMonitor")
        self._coach = mod_map.get("LLMCoach")

        # 1. Configure Qt Quick Controls Basic style & GUI application
        QQuickStyle.setStyle("Basic")
        self._app = QGuiApplication.instance()
        if self._app is None:
            self._app = QGuiApplication(sys.argv)
        self._app.setApplicationName("Aura")
        self._app.setOrganizationName("Aura AI")
        self._app.setQuitOnLastWindowClosed(False)
        self._gui_dispatcher = _GuiDispatcher(self._app)
        self._notify_lock = threading.Lock()
        self._last_notify_ts: float = 0.0
        self._last_spoken_by_type: Dict[str, float] = {}
        self._quitting = False

        icon_path = Path(__file__).resolve().parent.parent.parent / "assets" / "icon.png"
        if icon_path.exists():
            self._app.setWindowIcon(QIcon(str(icon_path)))

        # 2. Check GPU diagnostic
        gpu_info = SystemHealthInspector.check_gpu_capabilities()
        if not gpu_info.get("recommend_3d", True):
            logger.warning("GPU capability check recommends 2D mode.")
            self._config.set("ui", "render_3d", False)

        # 3. Instantiate ViewModels
        self._view_models = {
            "appViewModel": AppViewModel(
                self._config,
                self._bus,
                self._db,
                context_manager=self._context,
                posture_monitor=self._posture,
                hydration_manager=self._hydration,
                break_manager=self._breaks,
                voice_assistant=self._voice,
                adaptive_scheduler=self._adaptive,
            ),
            "orbViewModel": OrbViewModel(self._bus),
            "postureViewModel": PostureViewModel(
                self._config,
                self._bus,
                posture_monitor=self._posture,
                ergonomics=self._ergonomics,
                stretch_manager=self._stretch,
            ),
            "hydrationViewModel": HydrationViewModel(self._config, self._bus, self._db),
            "breakViewModel": BreakViewModel(self._config, self._bus, self._db),
            "analyticsViewModel": AnalyticsViewModel(
                self._db,
                config=self._config,
                insights_engine=self._insights,
                adaptive_scheduler=self._adaptive,
                llm_coach=self._coach,
                event_bus=self._bus,
            ),
            "achievementsViewModel": AchievementsViewModel(self._bus, self._db),
        }

        # 4. Initialize QQmlApplicationEngine and Register Camera Provider
        self._engine = QQmlApplicationEngine()
        self._camera_provider = CameraImageProvider()
        self._engine.addImageProvider("camera", self._camera_provider)

        for name, vm in self._view_models.items():
            self._engine.rootContext().setContextProperty(name, vm)

        # 5. Load QML Main Window
        qml_path = Path(__file__).resolve().parent / "qml" / "Main.qml"
        logger.info("Loading main QML application from %s", qml_path)
        self._engine.load(QUrl.fromLocalFile(str(qml_path)))

        if not self._engine.rootObjects():
            logger.error("Failed to load root QML window! Activating emergency 2D fallback.")
            self._view_models["appViewModel"].toggleLowGraphics(True)

        self._root_window = self._engine.rootObjects()[0] if self._engine.rootObjects() else None

        # 6. Apply synced dark/light theme to native Windows title bar
        app_vm = self._view_models["appViewModel"]
        app_vm.themeChanged.connect(self._on_theme_changed)
        app_vm.sceneChanged.connect(self._on_scene_changed)

        if self._root_window:
            self._sync_title_bar_theme()
            QTimer.singleShot(150, self._sync_title_bar_theme)
            QTimer.singleShot(600, self._sync_title_bar_theme)

        # 7. Connect posture camera preview callback (only runs at high FPS when on Posture tab)
        if self._posture is not None:
            self._posture.set_preview_callback(self._on_posture_preview)
            self._posture.set_preview_active(False)

        # 8. Connect live audio RMS energy poller for Aura Core orb responsiveness
        self._voice_energy_timer = QTimer(self._app)
        self._voice_energy_timer.setInterval(50)
        self._voice_energy_timer.timeout.connect(self._poll_voice_energy)
        self._voice_energy_timer.start()

        # 9. Initialize Background System Tray
        self._tray = SystemTray(
            on_show=self.restore_window,
            on_quit=self.quit_application,
            on_log_water=lambda: self._bus.publish(EventType.VOICE_COMMAND, action="log_water"),
            on_take_break=lambda: self._bus.publish(EventType.VOICE_COMMAND, action="take_break"),
            on_summary=lambda: (self.restore_window(), app_vm.navigate("analytics")),
            on_voice=lambda: self._bus.publish(EventType.VOICE_COMMAND, action="listen"),
        )
        self._tray.start()

        # Connect minimize-to-tray signal from QML
        app_vm.windowVisibilityChanged.connect(self._on_window_visibility)

        # 10. Subscribe to UI events
        self._bus.subscribe(EventType.VOICE_COMMAND, self._handle_voice_command)
        self._bus.subscribe(EventType.NOTIFICATION, self._handle_notification)
        self._bus.subscribe(EventType.POSTURE_ALERT, self._handle_posture_alert)
        self._bus.subscribe(EventType.HYDRATION_REMINDER, self._handle_hydration_reminder)
        self._bus.subscribe(EventType.BREAK_REMINDER, self._handle_break_reminder)
        self._bus.subscribe(EventType.FATIGUE_ALERT, self._handle_fatigue_alert)
        self._bus.subscribe(EventType.APP_QUIT, lambda e: self.quit_application())

    # ------------------------------------------------------------------
    # Camera Preview, Title Bar & Orb Helpers
    # ------------------------------------------------------------------

    def _run_on_gui(self, fn: Callable[[], None]) -> None:
        """Execute *fn* immediately on the Qt GUI thread or queue it if off-thread."""
        if threading.current_thread() is threading.main_thread():
            try:
                fn()
            except Exception as exc:
                logger.debug("GUI action error: %s", exc)
        else:
            self._gui_dispatcher.invoke.emit(fn)

    def _sync_title_bar_theme(self) -> None:
        if not self._root_window:
            return
        try:
            hwnd = int(self._root_window.winId())
            is_dark = self._view_models["appViewModel"].isDark
            apply_windows_title_bar_theme(hwnd, is_dark=is_dark)
        except Exception:
            pass

    def _on_theme_changed(self, _theme: str) -> None:
        self._sync_title_bar_theme()

    def _on_scene_changed(self, scene: str) -> None:
        if self._posture is not None:
            self._posture.set_preview_active(scene in ("posture", "stretch"))

    def _poll_voice_energy(self) -> None:
        if self._voice is not None:
            orb_vm = self._view_models["orbViewModel"]
            if orb_vm.isVoiceActive:
                orb_vm.setEnergy(self._voice.get_audio_energy())
            elif orb_vm.energy > 0.01:
                orb_vm.setEnergy(0.0)

    def _on_posture_preview(self, annotated_frame: np.ndarray, telemetry: Dict[str, Any]) -> None:
        """Forward real-time camera frames to QML Image Provider."""
        try:
            posture_vm = self._view_models["postureViewModel"]
            if posture_vm.privacyMode:
                h, w = annotated_frame.shape[:2]
                privacy_frame = np.zeros((h, w, 3), dtype=np.uint8)
                privacy_frame[:] = (11, 8, 7)
                cv2.circle(privacy_frame, (w // 2, int(h * 0.35)), int(h * 0.12), (248, 189, 56), 2, cv2.LINE_AA)
                cv2.line(privacy_frame, (w // 2, int(h * 0.47)), (w // 2, int(h * 0.85)), (248, 189, 56), 2, cv2.LINE_AA)
                cv2.line(privacy_frame, (int(w * 0.35), int(h * 0.55)), (int(w * 0.65), int(h * 0.55)), (129, 185, 16), 2, cv2.LINE_AA)
                cv2.putText(privacy_frame, "PRIVACY SKELETON MODE", (w // 4, int(h * 0.93)), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (248, 189, 56), 1, cv2.LINE_AA)
                self._camera_provider.update_frame(privacy_frame)
            else:
                self._camera_provider.update_frame(annotated_frame)
            posture_vm.notify_frame_ready()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Event Handlers & Notifications
    # ------------------------------------------------------------------

    def _handle_voice_command(self, event: Event) -> None:
        action = event.data.get("action", "")
        app_vm = self._view_models["appViewModel"]
        logger.info("Voice command dispatched to UI: %s", action)

        if action == "open_dashboard":
            app_vm.navigate("dashboard")
        elif action in ("open_analytics", "show_summary", "score_breakdown"):
            app_vm.navigate("analytics")
        elif action == "open_settings":
            app_vm.navigate("settings")
        elif action in ("open_hydration", "water_tracker"):
            app_vm.navigate("hydration")
        elif action in ("open_breaks", "open_break"):
            app_vm.navigate("break")
        elif action == "start_focus":
            mins = int(event.data.get("minutes", 25))
            self._run_on_gui(lambda: app_vm.startFocusSprint(mins))
        elif action == "stop_focus":
            self._run_on_gui(app_vm.stopFocusSprint)
        elif action == "query_eyes":
            self._run_on_gui(lambda: (self.restore_window(), app_vm.navigate("break")))
        elif action == "query_neck_load":
            self._run_on_gui(lambda: (self.restore_window(), app_vm.navigate("posture")))
        elif action == "ask_coach":
            q = str(event.data.get("query", "ergonomic advice"))
            self._run_on_gui(lambda: (app_vm.navigate("analytics"), self._view_models["analyticsViewModel"].askCoach(q)))
        elif action in ("open_stretch", "start_stretch"):
            app_vm.navigate("stretch")
        elif action in ("open_trophies", "open_achievements"):
            app_vm.navigate("achievements")
        elif action in ("open_camera", "open_posture"):
            if action == "open_camera":
                if self._posture:
                    self._posture.resume()
                    if not self._posture.is_running:
                        self._posture.start()
                if self._fatigue and hasattr(self._fatigue, "start") and not getattr(self._fatigue, "is_running", True):
                    try:
                        self._fatigue.start()
                    except Exception:
                        pass
            app_vm.navigate("posture")
        elif action == "close_camera":
            if self._posture:
                self._posture.pause()
            if self._fatigue and hasattr(self._fatigue, "stop"):
                try:
                    self._fatigue.stop()
                except Exception:
                    pass
            app_vm.navigate("dashboard")
        elif action == "quit":
            threading.Thread(
                target=lambda: (time.sleep(0.9), self.quit_application()),
                daemon=True,
                name="aura-voice-quit",
            ).start()
        elif action == "minimize_background":
            self.minimize_to_background()
        elif action == "restore_window":
            self.restore_window()
        elif action in ("toggle_mini_hud", "toggle_mini_mode"):
            self._run_on_gui(lambda: app_vm.toggleMiniMode(not app_vm.isMiniMode))
        elif action == "set_theme":
            target_theme = str(event.data.get("theme", "dark"))
            self._run_on_gui(lambda: app_vm.setTheme(target_theme))
        elif action == "log_water":
            glasses = max(1, int(event.data.get("glasses", 1)))
            self._run_on_gui(lambda: self._view_models["hydrationViewModel"].logDrink(glasses))
        elif action == "snooze_water":
            self._run_on_gui(lambda: self._view_models["hydrationViewModel"].snooze())
        elif action == "snooze_break":
            self._run_on_gui(lambda: self._view_models["breakViewModel"].skipBreak())
        elif action == "start_posture":
            if self._posture:
                self._posture.resume()
                if not self._posture.is_running:
                    self._posture.start()
        elif action == "stop_posture":
            if self._posture:
                self._posture.pause()
        elif action in ("take_break", "ocular_relax"):
            dur_min = event.data.get("duration_min")
            dur_sec = (int(dur_min) * 60) if dur_min else 20
            if action == "ocular_relax" and (not dur_min or int(dur_min) <= 1):
                dur_sec = 20

            def _open_break() -> None:
                self.restore_window()
                app_vm.navigate("break")
                self._view_models["breakViewModel"].startBreakNow(dur_sec)

            self._run_on_gui(_open_break)
        elif action == "toggle_ghost_baseline":
            def _toggle_ghost() -> None:
                app_vm.navigate("posture")
                self._view_models["postureViewModel"].toggleGhostBaseline()
            self._run_on_gui(_toggle_ghost)
        elif action == "export_report":
            def _do_export() -> None:
                pdf_path = self._view_models["analyticsViewModel"].exportPdf()
                app_vm.navigate("analytics")
                if pdf_path:
                    self._notify_user("Aura Weekly Report Exported", f"Saved PDF audit report to {Path(pdf_path).name}")
            self._run_on_gui(_do_export)
        elif action == "set_dnd_override":
            enabled = bool(event.data.get("enabled", True))
            if self._context and hasattr(self._context, "set_manual_override"):
                self._context.set_manual_override(True if enabled else None)
        elif action == "toggle_2d_fallback":
            self._run_on_gui(lambda: app_vm.toggleLowGraphics(not app_vm.lowGraphicsMode))
        elif action == "gdpr_erase_data":
            if event.data.get("confirmed") is True:
                def _purge() -> None:
                    self._view_models["analyticsViewModel"].purgeAllData()
                    app_vm.refreshScore()
                    self._notify_user("Aura Privacy Erase Complete", "All local wellness history has been permanently erased.")
                self._run_on_gui(_purge)
        elif action == "calibrate":
            if self._posture:
                if self._posture.is_running:
                    self._posture.start_guided_calibration(duration=6.0)
                else:
                    def _run_calib() -> None:
                        try:
                            baseline = self._posture.calibrate(duration=6.0)
                            self._notify_user(
                                "Aura Baseline Calibrated",
                                f"Head {baseline['forward_angle']}°, Tilt {baseline['shoulder_tilt']}°",
                            )
                        except Exception as exc:
                            self._notify_user("Aura Calibration", f"Calibration failed: {exc}")
                    threading.Thread(target=_run_calib, daemon=True, name="aura-calib").start()
        elif action == "set_current_baseline":
            if self._posture:
                try:
                    baseline = self._posture.set_current_as_baseline()
                    msg = f"Baseline calibrated: Head {baseline['forward_angle']}°, Shoulders {baseline['shoulder_tilt']}°"
                    self._notify_user("Aura Baseline Calibrated", msg)
                    if self._voice:
                        self._voice.speak("Baseline posture calibrated to your current position. Good alignment saved!")
                except Exception as exc:
                    self._notify_user("Aura Calibration", f"Calibration failed: {exc}")

    def _notify_user(self, title: str, message: str) -> None:
        """Deliver non-blocking native toast notification and audible chime off the GUI thread."""
        now = time.monotonic()
        with self._notify_lock:
            if now - self._last_notify_ts < 0.75:
                return
            self._last_notify_ts = now

        def _dispatch() -> None:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception:
                pass
            if hasattr(self, "_tray") and self._tray is not None and self._is_in_background():
                try:
                    self._tray.notify(title, message)
                except Exception:
                    pass
            send_notification(title, message)

        threading.Thread(target=_dispatch, daemon=True, name="aura-notify").start()

    def _handle_notification(self, event: Event) -> None:
        title = event.data.get("title", "Aura")
        msg = event.data.get("message", "")
        self._notify_user(title, msg)

    def _is_in_background(self) -> bool:
        """Return True when the main Studio window is hidden to tray or minimized to taskbar."""
        if self._root_window is None:
            return True
        try:
            from PySide6.QtCore import Qt
            if not self._root_window.isVisible():
                return True
            if int(self._root_window.windowState()) & int(Qt.WindowState.WindowMinimized):
                return True
        except Exception:
            pass
        return False

    def _can_speak_alert(self, alert_type: str) -> bool:
        """Per-type voice alert throttle: responsive (25s) in background, gentle (120s) when open."""
        now = time.monotonic()
        in_bg = self._is_in_background()
        cooldown = 25.0 if (in_bg and alert_type == "posture") else (90.0 if in_bg else 120.0)
        with self._notify_lock:
            last_ts = self._last_spoken_by_type.get(alert_type, 0.0)
            if last_ts > 0.0 and (now - last_ts) < cooldown:
                return False
            self._last_spoken_by_type[alert_type] = now
            return True

    def _handle_posture_alert(self, event: Event) -> None:
        reason = event.data.get("reason", "Slouching detected")
        msg = f"{reason}. Please sit back from the screen and align your spine."
        self._notify_user("Aura Posture Alert", msg)
        self._view_models["appViewModel"].showDesktopAlert("posture", "POSTURE ALERT — SIT UPRIGHT", msg, reason)
        if self._voice and self._can_speak_alert("posture"):
            self._voice.speak(f"Posture check: {reason}. Sit upright when ready.")

    def _handle_hydration_reminder(self, event: Event) -> None:
        msg = "Time to hydrate. Drink one 250ml glass of water to keep energy steady."
        self._notify_user("Aura Hydration Reminder", msg)
        self._view_models["appViewModel"].showDesktopAlert("hydration", "HYDRATION REMINDER", msg, "Hydration")
        if self._voice and self._can_speak_alert("hydration"):
            self._voice.speak("Time for a quick sip of water.")

    def _handle_fatigue_alert(self, event: Event) -> None:
        reason = event.data.get("reason", "Prolonged screen stare detected")
        msg = f"{reason}. Blink gently and gaze 20 feet away for a few seconds."
        self._notify_user("Aura Eye Strain Alert", msg)
        self._view_models["appViewModel"].showDesktopAlert("break", "OCULAR STRAIN ALERT", msg, reason)
        if self._voice and self._can_speak_alert("fatigue"):
            self._voice.speak("Rest your eyes briefly and blink slowly.")

    def _handle_break_reminder(self, event: Event) -> None:
        b_type = event.data.get("break_type", "short")
        msg = (
            "Time for a 20-second eye break. Focus 20 feet away to relax eye strain."
            if b_type == "short"
            else "Time for a 5-minute rest and movement break."
        )
        self._notify_user("Aura Eye Break Reminder", msg)
        self._view_models["appViewModel"].showDesktopAlert("break", "20-20-20 SCREEN BREAK", msg, "Eye Break")
        if self._voice:
            self._voice.speak(msg)
        # Respect meeting / fullscreen Do-Not-Disturb context
        if self._context and getattr(self._context, "is_dnd_active", False):
            logger.info("DND active (%s) — skipping intrusive break window popup.", getattr(self._context, "_active_window_title", ""))
            return

        def _open_break() -> None:
            self.restore_window()
            self._view_models["appViewModel"].navigate("break")
            self._view_models["breakViewModel"].startBreakNow(20 if b_type == "short" else 300)

        self._run_on_gui(_open_break)

    def _on_window_visibility(self, visible: bool) -> None:
        if not visible:
            self.minimize_to_background()
        else:
            self.restore_window()

    def minimize_to_background(self) -> None:
        """Minimize window to background system tray (always runs on GUI thread)."""
        with self._notify_lock:
            # Clear posture voice cooldown on entering background so the next slouch always alerts immediately
            self._last_spoken_by_type.pop("posture", None)

        def _hide() -> None:
            if self._root_window:
                self._root_window.hide()
        self._run_on_gui(_hide)
        self._notify_user("Aura Running in Background", "Posture monitoring, hydration reminders, and screen breaks remain active.")

    def restore_window(self) -> None:
        """Restore window from background (always runs safely on Qt GUI thread)."""
        def _show() -> None:
            if self._root_window:
                self._root_window.show()
                self._root_window.showNormal()
                self._root_window.raise_()
                self._root_window.requestActivate()
                self._sync_title_bar_theme()
        self._run_on_gui(_show)

    def quit_application(self) -> None:
        """Cleanly terminate application from tray or UI, releasing all hardware resources."""
        if self._quitting:
            return
        self._quitting = True
        logger.info("Quitting Aura: stopping all modules and releasing camera.")

        def _cleanup_workers() -> None:
            if hasattr(self, "_tray") and self._tray:
                try:
                    self._tray.stop()
                except Exception:
                    pass
            if self._posture:
                try:
                    self._posture.set_preview_callback(None)
                    self._posture.stop()
                except Exception:
                    pass
            if self._voice:
                try:
                    self._voice.stop()
                except Exception:
                    pass

        threading.Thread(target=_cleanup_workers, daemon=True, name="aura-cleanup").start()

        def _quit_gui() -> None:
            if hasattr(self, "_voice_energy_timer") and self._voice_energy_timer:
                self._voice_energy_timer.stop()
            self._app.quit()

        self._run_on_gui(_quit_gui)

    def run(self) -> None:
        """Start the Qt event loop (blocks main thread until exit)."""
        logger.info("Entering Qt application main loop.")
        sys.exit(self._app.exec())
