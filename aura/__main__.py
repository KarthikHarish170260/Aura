"""Aura application entry-point.

Launches the Aura wellness assistant: sets up logging, loads config,
initialises the database, event bus, scheduler, all wellness modules
(posture, hydration, breaks, voice), and the customtkinter UI, then
runs the main loop.  On exit every module is stopped cleanly.

Usage::

    python -m aura
"""

from __future__ import annotations

import logging
import signal
import sys
import threading
from pathlib import Path

# ---------------------------------------------------------------------------
# Bootstrap logging before any other Aura import so every module gets a
# configured logger.
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    _APP_DIR = Path(sys.executable).resolve().parent
else:
    _APP_DIR = Path(__file__).resolve().parent.parent

_LOG_DIR = _APP_DIR / "logs"

from aura.utils.logger import setup_logging  # noqa: E402

setup_logging(str(_LOG_DIR))

logger = logging.getLogger("aura")

# ---------------------------------------------------------------------------
# Remaining imports — static imports ensure PyInstaller packages everything.
# ---------------------------------------------------------------------------
from aura.core.config import AuraConfig  # noqa: E402
from aura.core.database import DatabaseManager  # noqa: E402
from aura.core.events import EventBus, EventType  # noqa: E402
from aura.core.scheduler import SchedulerManager  # noqa: E402
from aura.modules.posture import PostureMonitor  # noqa: E402
from aura.modules.hydration import HydrationManager, HydrationTracker  # noqa: E402
from aura.modules.breaks import BreakManager  # noqa: E402
from aura.modules.voice import VoiceAssistant  # noqa: E402
from aura.modules.context import ContextManager  # noqa: E402
from aura.modules.adaptive import AdaptiveScheduler  # noqa: E402
from aura.modules.insights import InsightsEngine  # noqa: E402
from aura.modules.gamification import GamificationManager  # noqa: E402
from aura.modules.stretch import GuidedStretchManager  # noqa: E402
from aura.modules.ergonomics import ErgonomicReportCard  # noqa: E402
from aura.modules.fatigue import FatigueMonitor  # noqa: E402
from aura.modules.llm_coach import LLMCoach  # noqa: E402
from aura.ui.app import AuraUI  # noqa: E402
from aura.utils.notifications import send_notification  # noqa: E402


def _acquire_single_instance_lock() -> Any:
    """Ensure only one instance of Aura runs simultaneously on Windows."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            mutex_name = "Local\\AuraWellnessAssistant_SingleInstance_Mutex"
            mutex = kernel32.CreateMutexW(None, False, mutex_name)
            if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                if mutex:
                    kernel32.CloseHandle(mutex)
                return None
            return mutex
        except Exception:
            pass
    return True


def main() -> None:
    """Initialise all subsystems and run the application."""

    # Enforce single instance to prevent multiple webcam captures
    instance_mutex = _acquire_single_instance_lock()
    if instance_mutex is None:
        logger.warning("Another instance of Aura is already running. Exiting.")
        try:
            send_notification("Aura Already Active", "Another instance of Aura is already running.")
        except Exception:
            pass
        sys.exit(0)

    logger.info("=" * 60)
    logger.info("Aura Wellness Assistant starting up")
    logger.info("=" * 60)

    # ------------------------------------------------------------------
    # Core infrastructure
    # ------------------------------------------------------------------
    config = AuraConfig(str(_APP_DIR))
    db = DatabaseManager(_APP_DIR / "aura.db")
    event_bus = EventBus()
    scheduler = SchedulerManager()

    session_id = db.start_session()
    logger.info("Session %s started.", session_id)

    # ------------------------------------------------------------------
    # Modules
    # ------------------------------------------------------------------
    modules: list = []

    try:
        posture = PostureMonitor(config, event_bus, db, scheduler)
        modules.append(posture)
        logger.info("PostureMonitor loaded.")
    except Exception:
        logger.exception("Failed to initialise PostureMonitor.")

    try:
        hydration = HydrationTracker(config, event_bus, db, scheduler)
        modules.append(hydration)
        logger.info("HydrationTracker loaded.")
    except Exception:
        logger.exception("Failed to initialise HydrationTracker.")

    try:
        breaks = BreakManager(config, event_bus, db, scheduler)
        modules.append(breaks)
        logger.info("BreakManager loaded.")
    except Exception:
        logger.exception("Failed to initialise BreakManager.")

    try:
        voice = VoiceAssistant(config, event_bus, db, scheduler)
        modules.append(voice)
        logger.info("VoiceAssistant loaded.")
    except Exception:
        logger.exception("Failed to initialise VoiceAssistant.")

    # Tier 2/3 Wellness Intelligence & Coaching Plugins
    fatigue_monitor = None
    try:
        fatigue_monitor = FatigueMonitor(config, event_bus, db)
        modules.append(fatigue_monitor)
        if "posture" in locals() and hasattr(posture, "set_fatigue_monitor"):
            posture.set_fatigue_monitor(fatigue_monitor)
        logger.info("FatigueMonitor loaded.")
    except Exception:
        logger.exception("Failed to initialise FatigueMonitor.")

    plugin_builders = [
        ("GamificationManager", lambda: GamificationManager(config, event_bus, db)),
        ("InsightsEngine", lambda: InsightsEngine(config, event_bus, db)),
        ("ContextManager", lambda: ContextManager(config, event_bus)),
        ("AdaptiveScheduler", lambda: AdaptiveScheduler(config, event_bus, db)),
        ("GuidedStretchManager", lambda: GuidedStretchManager(config, event_bus)),
        ("ErgonomicReportCard", lambda: ErgonomicReportCard(config, event_bus, db)),
        ("LLMCoach", lambda: LLMCoach(config, event_bus, db=db)),
    ]
    for pname, builder in plugin_builders:
        try:
            inst = builder()
            modules.append(inst)
            if pname == "ContextManager" and "voice" in locals() and hasattr(voice, "set_context_manager"):
                voice.set_context_manager(inst)
            if pname == "LLMCoach" and "voice" in locals() and hasattr(voice, "set_copilot"):
                voice.set_copilot(inst)
            logger.info("%s loaded.", pname)
        except Exception:
            logger.exception("Failed to initialise %s.", pname)

    # ------------------------------------------------------------------
    # Start all modules
    # ------------------------------------------------------------------
    for mod in modules:
        try:
            if hasattr(mod, "start"):
                mod.start()
            elif hasattr(mod, "safe_start"):
                mod.safe_start()
        except Exception:
            logger.exception("Failed to start module %s.", type(mod).__name__)

    # ------------------------------------------------------------------
    # Shutdown logic
    # ------------------------------------------------------------------
    _shutdown_event = threading.Event()

    def _shutdown(reason: str = "unknown") -> None:
        """Stop all modules, persist session data, and release resources."""
        if _shutdown_event.is_set():
            return
        _shutdown_event.set()

        logger.info("Shutting down (reason: %s)…", reason)

        # Publish quit event so any listener can react.
        try:
            event_bus.publish(EventType.APP_QUIT, reason=reason)
        except Exception:
            logger.exception("Error publishing APP_QUIT event.")

        # Stop modules in reverse order.
        for mod in reversed(modules):
            try:
                if hasattr(mod, "stop"):
                    mod.stop()
                elif hasattr(mod, "safe_stop"):
                    mod.safe_stop()
                logger.info("Stopped %s.", type(mod).__name__)
            except Exception:
                logger.exception("Error stopping %s.", type(mod).__name__)

        # Tear down scheduler and event bus.
        scheduler.stop_all()
        event_bus.shutdown()

        # Finalise session.
        try:
            db.end_session(session_id)
        except Exception:
            logger.exception("Error ending session %s.", session_id)

        logger.info("Aura shut down cleanly.")

    # Graceful SIGINT / SIGTERM handling.
    def _signal_handler(signum: int, _frame) -> None:  # type: ignore[no-untyped-def]
        logger.info("Received signal %s.", signal.Signals(signum).name)
        _shutdown(reason=f"signal {signal.Signals(signum).name}")
        sys.exit(0)

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    # ------------------------------------------------------------------
    # UI — must run on the main thread (Tk requirement).
    # ------------------------------------------------------------------
    try:
        ui = AuraUI(config, event_bus, db, scheduler, modules)
        logger.info("Starting UI main loop.")
        ui.run()  # blocks until the window is closed
    except Exception:
        logger.exception("UI crashed.")
    finally:
        _shutdown(reason="normal exit")
        import os
        os._exit(0)


if __name__ == "__main__":
    main()
