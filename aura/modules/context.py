"""Context-aware scheduling and meeting/fullscreen detection for Aura.

Uses Win32 APIs to detect active foreground windows, meetings (Zoom, Teams, Meet),
and borderless fullscreen presentations/games to defer intrusive notifications.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import logging
import platform
import threading
import time
from typing import Any, Dict, Optional

from aura.core.config import AuraConfig
from aura.core.events import EventBus, EventType
from aura.core.health import ComponentHealth, HealthState
from aura.core.plugin import PluginBase
from aura.core.scheduler import RepeatTimer

logger = logging.getLogger(__name__)

MEETING_KEYWORDS = [
    "zoom",
    "teams",
    "google meet",
    "webex",
    "slack call",
    "slack huddle",
    "discord",
]


class ContextManager(PluginBase):
    """Detects active meeting apps, fullscreen presentations, and manages DND."""

    name = "ContextManager"
    description = "Active window, fullscreen, and meeting detector for Do-Not-Disturb"
    feature_flag = "context.enabled"

    def __init__(self, config: AuraConfig, event_bus: EventBus, **kwargs: Any) -> None:
        super().__init__(config, event_bus, **kwargs)
        self._timer: Optional[RepeatTimer] = None
        self._is_meeting: bool = False
        self._is_fullscreen: bool = False
        self._active_window_title: str = ""
        self._manual_dnd_override: Optional[bool] = None

    @property
    def manual_override(self) -> Optional[bool]:
        return self._manual_dnd_override

    def set_manual_override(self, enabled: Optional[bool]) -> None:
        """Manually force Do-Not-Disturb on/off (or None to return to automatic Win32 detection)."""
        self._manual_dnd_override = enabled
        logger.info("Context DND manual override set to %s", enabled)
        self._bus.publish(
            EventType.CONTEXT_CHANGED,
            is_meeting=self._is_meeting,
            is_fullscreen=self._is_fullscreen,
            manual_override=self._manual_dnd_override,
            dnd=self.is_dnd_active,
            title=self._active_window_title,
        )

    @property
    def is_meeting(self) -> bool:
        return self._is_meeting

    @property
    def is_fullscreen(self) -> bool:
        return self._is_fullscreen

    @property
    def is_dnd_active(self) -> bool:
        if self._manual_dnd_override is not None:
            return bool(self._manual_dnd_override)
        dnd_meeting = self._config.get("context", "dnd_meetings", default=True) and self._is_meeting
        dnd_fullscreen = self._config.get("context", "dnd_fullscreen", default=True) and self._is_fullscreen
        return dnd_meeting or dnd_fullscreen

    def perform_health_check(self) -> ComponentHealth:
        return ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Ready")

    def _start(self) -> None:
        self._timer = RepeatTimer(5.0, self._check_context)
        self._timer.start()
        logger.info("ContextManager started.")

    def _stop(self) -> None:
        if self._timer:
            self._timer.stop()
            self._timer = None
        logger.info("ContextManager stopped.")

    def _check_context(self) -> None:
        """Poll foreground window title and dimensions."""
        if platform.system() != "Windows":
            return

        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return

            length = user32.GetWindowTextLengthW(hwnd)
            buff = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buff, length + 1)
            title = buff.value.lower()
            self._active_window_title = title

            # Check meeting keywords
            new_meeting = any(kw in title for kw in MEETING_KEYWORDS)

            # Check fullscreen
            rect = ctypes.wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            screen_w = user32.GetSystemMetrics(0)  # SM_CXSCREEN
            screen_h = user32.GetSystemMetrics(1)  # SM_CYSCREEN

            new_fullscreen = (
                rect.left <= 0
                and rect.top <= 0
                and rect.right >= screen_w
                and rect.bottom >= screen_h
            )

            if new_meeting != self._is_meeting or new_fullscreen != self._is_fullscreen:
                self._is_meeting = new_meeting
                self._is_fullscreen = new_fullscreen
                logger.info(
                    "Context update: meeting=%s, fullscreen=%s, window='%s'",
                    self._is_meeting,
                    self._is_fullscreen,
                    title[:40],
                )
                self._bus.publish(
                    EventType.CONTEXT_CHANGED,
                    is_meeting=self._is_meeting,
                    is_fullscreen=self._is_fullscreen,
                    dnd=self.is_dnd_active,
                    title=self._active_window_title,
                )
        except Exception as exc:
            logger.debug("Context poll error: %s", exc)
