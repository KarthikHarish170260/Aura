"""Plugin management system for Aura with graceful degradation.

Every functional module inherits from :class:`PluginBase` and runs behind a
feature flag and health check. Failures in one plugin are caught, reported,
and isolated without crashing the application.
"""

from __future__ import annotations

import logging
import threading
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type

from aura.core.config import AuraConfig
from aura.core.events import EventBus, EventType
from aura.core.health import ComponentHealth, HealthState

logger = logging.getLogger(__name__)


class PluginBase(ABC):
    """Abstract base class for all Aura functional modules."""

    name: str = "BasePlugin"
    description: str = "Base plugin component"
    feature_flag: str = ""

    def __init__(self, config: AuraConfig, event_bus: EventBus, **kwargs: Any) -> None:
        self._config = config
        self._bus = event_bus
        self._kwargs = kwargs
        self._health = ComponentHealth(name=self.name, state=HealthState.HEALTHY)
        self._running = False
        self._lock = threading.Lock()
        self._failure_count = 0
        self._max_failures = 3

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._running

    @property
    def health(self) -> ComponentHealth:
        with self._lock:
            return self._health

    def is_enabled_in_config(self) -> bool:
        """Check if feature flag is enabled in config."""
        if not self.feature_flag:
            return True
        section = self.feature_flag.split(".")[0]
        return bool(self._config.get(section, "enabled", default=True))

    def perform_health_check(self) -> ComponentHealth:
        """Subclasses can override to verify sensors or prerequisites."""
        return ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Ready")

    def safe_start(self) -> bool:
        """Start plugin with exception guarding."""
        if not self.is_enabled_in_config():
            with self._lock:
                self._health = ComponentHealth(
                    name=self.name,
                    state=HealthState.DISABLED,
                    message="Disabled by configuration",
                )
            logger.info("Plugin %s is disabled in config.", self.name)
            return False

        h = self.perform_health_check()
        if not h.is_operational:
            with self._lock:
                self._health = h
            logger.warning("Plugin %s failed pre-start health check: %s", self.name, h.message)
            self._bus.publish(EventType.MODULE_STATUS, module=self.name, state=h.state.name, message=h.message)
            return False

        try:
            with self._lock:
                self._start()
                self._running = True
                self._health = ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Running")
            logger.info("Plugin %s started successfully.", self.name)
            self._bus.publish(EventType.MODULE_STATUS, module=self.name, state="HEALTHY", message="Running")
            return True
        except Exception as exc:
            with self._lock:
                self._running = False
                self._failure_count += 1
                self._health = ComponentHealth(
                    name=self.name,
                    state=HealthState.ERROR,
                    message=f"Failed to start: {exc}",
                )
            logger.exception("Plugin %s encountered an error during startup: %s", self.name, exc)
            self._bus.publish(EventType.MODULE_STATUS, module=self.name, state="ERROR", message=str(exc))
            return False

    def safe_stop(self) -> None:
        """Stop plugin with exception shielding."""
        with self._lock:
            if not self._running:
                return
            self._running = False
        try:
            self._stop()
            logger.info("Plugin %s stopped.", self.name)
        except Exception as exc:
            logger.exception("Plugin %s encountered an error while stopping: %s", self.name, exc)
        finally:
            with self._lock:
                self._health = ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Stopped")

    @abstractmethod
    def _start(self) -> None:
        """Concrete startup logic."""

    @abstractmethod
    def _stop(self) -> None:
        """Concrete shutdown logic."""


class PluginManager:
    """Orchestrates plugin lifecycle, watchdog supervision, and graceful degradation."""

    def __init__(self, config: AuraConfig, event_bus: EventBus) -> None:
        self._config = config
        self._bus = event_bus
        self._plugins: Dict[str, PluginBase] = {}
        self._lock = threading.Lock()
        self._watchdog_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def register(self, plugin: PluginBase) -> None:
        """Register a plugin instance with the manager."""
        with self._lock:
            self._plugins[plugin.name] = plugin
            logger.debug("Registered plugin: %s", plugin.name)

    def get_plugin(self, name: str) -> Optional[PluginBase]:
        with self._lock:
            return self._plugins.get(name)

    def start_all(self) -> None:
        """Attempt to start all registered plugins."""
        with self._lock:
            plugins = list(self._plugins.values())

        for p in plugins:
            try:
                p.safe_start()
            except Exception as exc:
                logger.error("Unhandled exception starting plugin %s: %s", p.name, exc)

        # Start watchdog thread
        self._stop_event.clear()
        self._watchdog_thread = threading.Thread(
            target=self._watchdog_loop, name="aura-plugin-watchdog", daemon=True
        )
        self._watchdog_thread.start()
        logger.info("PluginManager initialized %d plugins.", len(plugins))

    def stop_all(self) -> None:
        """Stop all plugins safely."""
        self._stop_event.set()
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            self._watchdog_thread.join(timeout=2.0)

        with self._lock:
            plugins = list(self._plugins.values())

        for p in reversed(plugins):
            try:
                p.safe_stop()
            except Exception as exc:
                logger.error("Error stopping plugin %s: %s", p.name, exc)

    def get_all_health(self) -> Dict[str, ComponentHealth]:
        with self._lock:
            return {name: p.health for name, p in self._plugins.items()}

    def _watchdog_loop(self) -> None:
        """Periodic watchdog that checks health and restarts failed plugins with backoff."""
        while not self._stop_event.is_set():
            if self._stop_event.wait(timeout=10.0):
                break
            with self._lock:
                plugins = list(self._plugins.values())

            for p in plugins:
                # If plugin crashed while it should be running, attempt recovery
                if p.is_enabled_in_config() and not p.is_running and p.health.state == HealthState.ERROR:
                    if p._failure_count < p._max_failures:
                        logger.info("Watchdog attempting restart of %s (attempt %d)", p.name, p._failure_count + 1)
                        p.safe_start()
                    else:
                        logger.warning("Plugin %s exceeded max failure threshold, leaving disabled.", p.name)
