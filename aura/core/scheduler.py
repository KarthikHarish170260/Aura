"""Repeating and one-shot timer management for Aura.

Provides :class:`RepeatTimer` (a cancellable, resettable periodic timer
running on a daemon thread) and :class:`SchedulerManager` for managing
multiple named timers.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


class RepeatTimer:
    """A thread-safe repeating timer that fires *callback* every *interval* seconds.

    The timer runs on a daemon thread and can be started, stopped, and
    reset (restarting the countdown) at any time.

    Parameters:
        interval: Seconds between successive invocations of *callback*.
        callback: The function to call.  Receives ``*args`` and ``**kwargs``.
        one_shot: If ``True``, the timer fires once and stops automatically.
        args: Positional arguments forwarded to *callback*.
        kwargs: Keyword arguments forwarded to *callback*.
    """

    def __init__(
        self,
        interval: float,
        callback: Callable[..., Any],
        one_shot: bool = False,
        args: tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ) -> None:
        if interval <= 0:
            raise ValueError("Timer interval must be positive.")
        self._interval = interval
        self._callback = callback
        self._one_shot = one_shot
        self._args = args
        self._kwargs = kwargs or {}
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._running = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def running(self) -> bool:
        """``True`` while the timer loop is active."""
        with self._lock:
            return self._running

    @property
    def interval(self) -> float:
        """Current interval in seconds."""
        return self._interval

    @interval.setter
    def interval(self, value: float) -> None:
        if value <= 0:
            raise ValueError("Timer interval must be positive.")
        self._interval = value

    def start(self) -> None:
        """Start (or restart) the timer loop."""
        with self._lock:
            if self._running:
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run, daemon=True, name=f"timer-{id(self)}"
            )
            self._running = True
            self._thread.start()
            logger.debug("RepeatTimer started (interval=%.1fs).", self._interval)

    def stop(self) -> None:
        """Stop the timer loop.  Blocks until the thread exits."""
        with self._lock:
            if not self._running:
                return
            self._stop_event.set()
            self._running = False
        if self._thread is not None:
            self._thread.join(timeout=self._interval + 2)
            self._thread = None
        logger.debug("RepeatTimer stopped.")

    def reset(self) -> None:
        """Restart the countdown from zero without missing a beat."""
        self.stop()
        self.start()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _run(self) -> None:
        """Timer loop executed on the daemon thread."""
        while not self._stop_event.is_set():
            if self._stop_event.wait(self._interval):
                break
            try:
                self._callback(*self._args, **self._kwargs)
            except Exception:
                logger.exception("Unhandled exception in timer callback.")
            if self._one_shot:
                break
        with self._lock:
            self._running = False


class SchedulerManager:
    """Registry of named timers.

    Provides a centralised place to create, query, reset, and tear down
    all application timers.
    """

    def __init__(self) -> None:
        self._timers: Dict[str, RepeatTimer] = {}
        self._lock = threading.Lock()

    def add(
        self,
        name: str,
        interval: float,
        callback: Callable[..., Any],
        one_shot: bool = False,
        start: bool = True,
        args: tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ) -> RepeatTimer:
        """Create and optionally start a named timer.

        If a timer with the same *name* already exists, it is stopped
        and replaced.

        Args:
            name: Unique identifier for this timer.
            interval: Seconds between firings.
            callback: The function to execute.
            one_shot: If ``True``, fire once and auto-remove.
            start: Whether to start the timer immediately.
            args: Positional arguments for *callback*.
            kwargs: Keyword arguments for *callback*.

        Returns:
            The created :class:`RepeatTimer`.
        """
        with self._lock:
            if name in self._timers:
                self._timers[name].stop()
                logger.info("Replacing existing timer %r.", name)

            if one_shot:
                # Wrap callback so the timer is auto-removed after firing.
                original_cb = callback

                def _one_shot_wrapper(*a: Any, **kw: Any) -> None:
                    try:
                        original_cb(*a, **kw)
                    finally:
                        self.remove(name)

                timer = RepeatTimer(
                    interval, _one_shot_wrapper, one_shot=True, args=args, kwargs=kwargs
                )
            else:
                timer = RepeatTimer(
                    interval, callback, one_shot=False, args=args, kwargs=kwargs
                )

            self._timers[name] = timer
            if start:
                timer.start()
            logger.info(
                "Timer %r added (interval=%.1fs, one_shot=%s).",
                name,
                interval,
                one_shot,
            )
            return timer

    def remove(self, name: str) -> None:
        """Stop and remove the timer named *name*.

        Does nothing if no timer with that name exists.
        """
        with self._lock:
            timer = self._timers.pop(name, None)
        if timer is not None:
            timer.stop()
            logger.info("Timer %r removed.", name)

    def reset(self, name: str) -> None:
        """Reset the countdown of the timer named *name*.

        Raises:
            KeyError: If no timer with that name exists.
        """
        with self._lock:
            timer = self._timers.get(name)
        if timer is None:
            raise KeyError(f"No timer named {name!r}")
        timer.reset()
        logger.info("Timer %r reset.", name)

    def list_timers(self) -> Dict[str, bool]:
        """Return a mapping of timer names to their running state."""
        with self._lock:
            return {name: t.running for name, t in self._timers.items()}

    def stop_all(self) -> None:
        """Stop and remove every registered timer."""
        with self._lock:
            names = list(self._timers.keys())
        for name in names:
            self.remove(name)
        logger.info("All timers stopped and removed.")
