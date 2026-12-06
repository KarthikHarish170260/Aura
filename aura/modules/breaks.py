"""Break reminder module implementing the 20-20-20 rule.

Tracks active screen time (excluding idle periods) and publishes short
and long break reminders through the
:class:`~aura.core.events.EventBus`.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Optional

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus, EventType
from aura.core.scheduler import RepeatTimer
from aura.utils.system import get_idle_time

logger = logging.getLogger(__name__)

# How often the manager checks idle time and updates active counters (seconds).
_TICK_INTERVAL = 5.0


class BreakManager:
    """Manages short (20-20-20) and long break reminders.

    Active screen time is tracked by polling :func:`get_idle_time` at a
    fixed tick interval.  When the user is idle longer than the configured
    threshold, the idle period is treated as a natural break and the
    active-time counters are reset.

    Parameters:
        config: Application configuration store.
        event_bus: Event bus for publishing break reminders.
        db: Database manager for logging break events.
    """

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        scheduler: Any = None,
    ) -> None:
        self._config = config
        self._bus = event_bus
        self._db = db
        self._scheduler = scheduler

        # Threading
        self._lock = threading.Lock()
        self._running = False
        self._timer: Optional[RepeatTimer] = None

        # Tracking
        self._active_seconds: float = 0.0
        self._last_tick: float = 0.0
        self._last_short_break: float = 0.0
        self._last_long_break: float = 0.0
        self._pending_break_type: Optional[str] = None

        # Compliance
        self._breaks_taken: int = 0
        self._breaks_skipped: int = 0

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        """``True`` while the break manager is active."""
        with self._lock:
            return self._running

    @property
    def breaks_taken(self) -> int:
        """Total breaks taken this session."""
        return self._breaks_taken

    @property
    def breaks_skipped(self) -> int:
        """Total breaks skipped this session."""
        return self._breaks_skipped

    @property
    def active_time(self) -> float:
        """Seconds of active screen time since the last break."""
        with self._lock:
            return self._active_seconds

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start tracking active time and scheduling break reminders."""
        with self._lock:
            if self._running:
                logger.warning("BreakManager is already running.")
                return
            self._running = True
            self._last_tick = time.monotonic()
            self._last_short_break = time.monotonic()
            self._last_long_break = time.monotonic()
            self._active_seconds = 0.0

        self._timer = RepeatTimer(_TICK_INTERVAL, self._tick)
        self._timer.start()
        logger.info("BreakManager started.")

    def stop(self) -> None:
        """Stop tracking and clean up."""
        with self._lock:
            if not self._running:
                return
            self._running = False
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        logger.info("BreakManager stopped.")

    def take_break(self, break_type: str = "short") -> None:
        """Log a break as *taken* and reset the corresponding timer.

        Args:
            break_type: ``'short'`` or ``'long'``.
        """
        duration = self._get_duration(break_type)
        self._db.log_break(break_type, "taken", duration_seconds=duration)
        self._bus.publish(EventType.BREAK_TAKEN, break_type=break_type)
        self._breaks_taken += 1
        self._reset_active_time(break_type)
        self._pending_break_type = None
        logger.info("Break taken: %s", break_type)

    def skip_break(self, break_type: str = "short") -> None:
        """Log a break as *skipped*.

        Args:
            break_type: ``'short'`` or ``'long'``.
        """
        self._db.log_break(break_type, "skipped")
        self._bus.publish(EventType.BREAK_SKIPPED, break_type=break_type)
        self._breaks_skipped += 1
        self._pending_break_type = None
        logger.info("Break skipped: %s", break_type)

    # ------------------------------------------------------------------
    # Internal — tick loop
    # ------------------------------------------------------------------

    def _tick(self) -> None:
        """Called every ``_TICK_INTERVAL`` seconds to update active time."""
        idle = get_idle_time()
        idle_threshold = self._config.get("breaks", "idle_threshold_seconds")
        now = time.monotonic()

        with self._lock:
            if idle >= idle_threshold:
                # Natural break — reset counters
                if self._active_seconds > 0:
                    logger.debug(
                        "User idle for %.0fs (threshold %.0fs) — natural break.",
                        idle,
                        idle_threshold,
                    )
                self._active_seconds = 0.0
                self._last_short_break = now
                self._last_long_break = now
                self._last_tick = now
                return

            elapsed = now - self._last_tick
            self._active_seconds += elapsed
            self._last_tick = now

        self._check_reminders(now)

    def _check_reminders(self, now: float) -> None:
        """Publish break reminders when thresholds are exceeded."""
        short_interval = self._config.get("breaks", "short_interval_minutes") * 60
        long_interval = self._config.get("breaks", "long_interval_minutes") * 60
        short_duration = self._config.get("breaks", "short_duration_seconds")
        long_duration = self._config.get("breaks", "long_duration_seconds")

        # Long break takes priority
        with self._lock:
            since_long = now - self._last_long_break
            since_short = now - self._last_short_break

        if since_long >= long_interval:
            self._pending_break_type = "long"
            self._bus.publish(
                EventType.BREAK_REMINDER,
                break_type="long",
                duration=long_duration,
                active_seconds=round(self._active_seconds, 0),
            )
            logger.info("Long break reminder published (active %.0fs).",
                        self._active_seconds)
            with self._lock:
                self._last_long_break = now
                self._last_short_break = now  # long break resets short timer too
        elif since_short >= short_interval:
            self._pending_break_type = "short"
            self._bus.publish(
                EventType.BREAK_REMINDER,
                break_type="short",
                duration=short_duration,
                active_seconds=round(self._active_seconds, 0),
            )
            logger.info("Short break reminder published (active %.0fs).",
                        self._active_seconds)
            with self._lock:
                self._last_short_break = now

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_duration(self, break_type: str) -> float:
        """Return the configured duration in seconds for *break_type*."""
        if break_type == "long":
            return float(self._config.get("breaks", "long_duration_seconds"))
        return float(self._config.get("breaks", "short_duration_seconds"))

    def _reset_active_time(self, break_type: str) -> None:
        """Reset active-time counters after a break is taken."""
        now = time.monotonic()
        with self._lock:
            self._active_seconds = 0.0
            self._last_short_break = now
            if break_type == "long":
                self._last_long_break = now
