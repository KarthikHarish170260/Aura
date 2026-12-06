"""Thread-safe event bus for decoupled inter-module communication.

Modules publish events through :class:`EventBus` and subscribe callbacks
that are dispatched asynchronously via a thread-pool, ensuring publishers
are never blocked by slow subscribers.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Any, Callable, Dict, List

logger = logging.getLogger(__name__)


class EventType(Enum):
    """Enumeration of all events that flow through the Aura event bus."""

    POSTURE_ALERT = auto()
    POSTURE_STATUS = auto()
    POSTURE_CALIBRATED = auto()
    POSTURE_SKELETON_3D = auto()
    HYDRATION_REMINDER = auto()
    HYDRATION_LOGGED = auto()
    HYDRATION_RESET = auto()
    BREAK_REMINDER = auto()
    BREAK_TAKEN = auto()
    BREAK_SKIPPED = auto()
    VOICE_COMMAND = auto()
    VOICE_STATUS = auto()
    FATIGUE_ALERT = auto()
    FATIGUE_STATUS = auto()
    CONTEXT_CHANGED = auto()
    ACHIEVEMENT_UNLOCKED = auto()
    STREAK_UPDATED = auto()
    STRETCH_UPDATE = auto()
    ORB_STATE = auto()
    FPS_UPDATE = auto()
    HEALTH_STATUS_CHANGED = auto()
    CONFIG_CHANGED = auto()
    MODULE_STATUS = auto()
    NOTIFICATION = auto()
    APP_QUIT = auto()


@dataclass
class Event:
    """An immutable event record published on the bus.

    Attributes:
        type: The kind of event.
        data: Arbitrary key/value payload supplied by the publisher.
        timestamp: UTC time when the event was created.
    """

    type: EventType
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# Type alias for subscriber callbacks.
EventCallback = Callable[[Event], None]


class EventBus:
    """Publish-subscribe event bus with thread-pool dispatch.

    Parameters:
        max_workers: Maximum number of threads used to execute subscriber
            callbacks concurrently.  Defaults to ``4``.
    """

    def __init__(self, max_workers: int = 4) -> None:
        self._lock = threading.Lock()
        self._subscribers: Dict[EventType, List[EventCallback]] = {
            et: [] for et in EventType
        }
        self._pool = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="aura-event"
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def subscribe(self, event_type: EventType, callback: EventCallback) -> None:
        """Register *callback* to be invoked whenever *event_type* is published.

        Args:
            event_type: The event kind to listen for.
            callback: A callable that accepts a single :class:`Event` argument.
        """
        with self._lock:
            if callback not in self._subscribers[event_type]:
                self._subscribers[event_type].append(callback)
                logger.debug(
                    "Subscribed %s to %s", callback.__qualname__, event_type.name
                )

    def unsubscribe(self, event_type: EventType, callback: EventCallback) -> None:
        """Remove a previously registered *callback* for *event_type*.

        Args:
            event_type: The event kind to stop listening for.
            callback: The callback to remove.
        """
        with self._lock:
            try:
                self._subscribers[event_type].remove(callback)
                logger.debug(
                    "Unsubscribed %s from %s",
                    callback.__qualname__,
                    event_type.name,
                )
            except ValueError:
                logger.warning(
                    "Attempted to unsubscribe %s from %s but it was not registered.",
                    callback.__qualname__,
                    event_type.name,
                )

    def publish(self, event_type: EventType, **data: Any) -> Event:
        """Create and dispatch an :class:`Event` to all subscribers.

        Subscriber callbacks are executed on the thread-pool so the
        caller is never blocked.

        Args:
            event_type: The kind of event to publish.
            **data: Arbitrary keyword arguments forming the event payload.

        Returns:
            The :class:`Event` instance that was published.
        """
        event = Event(type=event_type, data=data)
        logger.debug("Publishing %s with data=%s", event_type.name, data)

        with self._lock:
            callbacks = list(self._subscribers[event_type])

        for cb in callbacks:
            self._pool.submit(self._safe_invoke, cb, event)

        return event

    def shutdown(self) -> None:
        """Shut down the thread-pool, waiting for pending callbacks."""
        logger.info("Shutting down EventBus thread pool.")
        self._pool.shutdown(wait=True)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _safe_invoke(callback: EventCallback, event: Event) -> None:
        """Invoke *callback* and swallow any exception it raises."""
        try:
            callback(event)
        except Exception:
            logger.exception(
                "Unhandled exception in event callback %s for %s",
                callback.__qualname__,
                event.type.name,
            )
