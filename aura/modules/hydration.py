"""Hydration tracking and reminder module for Aura.

Publishes periodic reminders via the :class:`~aura.core.events.EventBus` and
keeps a running count of water glasses consumed today, with daily auto-reset.
"""

from __future__ import annotations

import logging
import threading
from datetime import date, datetime, timezone
from typing import Optional

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus, EventType
from aura.core.scheduler import RepeatTimer

logger = logging.getLogger(__name__)


class HydrationManager:
    """Timer-based hydration reminder and drink logger.

    Parameters:
        config: Application configuration store.
        event_bus: Event bus for publishing reminders and log events.
        db: Database manager for persisting water intake.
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

        # State
        self._lock = threading.Lock()
        self._running = False
        self._timer: Optional[RepeatTimer] = None
        self._snooze_timer: Optional[RepeatTimer] = None
        self._today_count: int = 0
        self._last_reset_date: date = date.today()

        # Load today's count from the DB so we survive restarts
        self._sync_today_count()

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        """``True`` while hydration reminders are active."""
        with self._lock:
            return self._running

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the periodic hydration reminder timer."""
        with self._lock:
            if self._running:
                logger.warning("HydrationManager is already running.")
                return
            interval = self._config.get("hydration", "interval_minutes") * 60
            self._timer = RepeatTimer(interval, self._on_reminder)
            self._timer.start()
            self._running = True
        logger.info("HydrationManager started (interval=%s min).",
                     self._config.get("hydration", "interval_minutes"))

    def stop(self) -> None:
        """Stop all reminders and clean up timers."""
        with self._lock:
            if not self._running:
                return
            self._running = False
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        if self._snooze_timer is not None:
            self._snooze_timer.stop()
            self._snooze_timer = None
        logger.info("HydrationManager stopped.")

    def snooze(self) -> None:
        """Delay the next reminder by the configured snooze duration."""
        snooze_sec = self._config.get("hydration", "snooze_minutes") * 60

        # Stop the main timer and schedule a one-shot snooze
        if self._timer is not None:
            self._timer.stop()

        if self._snooze_timer is not None:
            self._snooze_timer.stop()

        self._snooze_timer = RepeatTimer(
            snooze_sec, self._on_snooze_complete, one_shot=True
        )
        self._snooze_timer.start()
        logger.info("Hydration reminder snoozed for %s min.",
                     self._config.get("hydration", "snooze_minutes"))

    def log_drink(self, glasses: int = 1) -> None:
        """Record water consumption and check if the daily goal is met.

        Args:
            glasses: Number of glasses consumed (default ``1``).
        """
        self._check_daily_reset()
        self._db.log_water(glasses)

        with self._lock:
            self._today_count += glasses

        goal = self._config.get("hydration", "daily_goal")
        current = self.get_today_count()

        self._bus.publish(
            EventType.HYDRATION_LOGGED,
            glasses=glasses,
            today_total=current,
            goal=goal,
            goal_met=current >= goal,
        )

        if current >= goal:
            logger.info("Daily hydration goal met! (%d/%d)", current, goal)
            self._bus.publish(
                EventType.NOTIFICATION,
                title="Hydration Goal Met! 🎉",
                message=f"You've had {current} glasses of water today!",
            )

    def get_today_count(self) -> int:
        """Return the number of glasses consumed today."""
        self._check_daily_reset()
        with self._lock:
            return self._today_count

    def get_remaining(self) -> int:
        """Return glasses remaining to meet the daily goal."""
        goal = self._config.get("hydration", "daily_goal")
        return max(0, goal - self.get_today_count())

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_reminder(self) -> None:
        """Callback fired by the main timer — publish a hydration reminder."""
        self._check_daily_reset()
        goal = self._config.get("hydration", "daily_goal")
        current = self.get_today_count()
        if current < goal:
            self._bus.publish(
                EventType.HYDRATION_REMINDER,
                today_total=current,
                goal=goal,
                remaining=goal - current,
            )
            logger.debug("Hydration reminder published (%d/%d).", current, goal)

    def _on_snooze_complete(self) -> None:
        """Called when the snooze timer expires — restart the main timer."""
        self._snooze_timer = None
        # Publish an immediate reminder, then restart the main timer
        self._on_reminder()
        with self._lock:
            if self._running:
                interval = self._config.get("hydration", "interval_minutes") * 60
                self._timer = RepeatTimer(interval, self._on_reminder)
                self._timer.start()

    def _check_daily_reset(self) -> None:
        """Reset the daily counter if the date has changed."""
        today = date.today()
        with self._lock:
            if today != self._last_reset_date:
                self._today_count = 0
                self._last_reset_date = today
                logger.info("Daily hydration counter reset for %s.", today)
                self._bus.publish(EventType.HYDRATION_RESET, date=today.isoformat())

    def _sync_today_count(self) -> None:
        """Load today's total from the database."""
        water_log = self._db.get_water_log(date.today())
        total = sum(entry.get("glasses", 0) for entry in water_log)
        with self._lock:
            self._today_count = total
        logger.debug("Synced today's water count from DB: %d", total)


# Alias for backwards compatibility with alternative naming
HydrationTracker = HydrationManager

