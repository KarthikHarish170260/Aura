"""Unit tests for HydrationManager."""

from __future__ import annotations

import pytest

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus
from aura.modules.hydration import HydrationManager


def test_log_drink_increments(tmp_config: AuraConfig, event_bus: EventBus, tmp_db: DatabaseManager) -> None:
    """Verify logging a drink increments count and database storage."""
    manager = HydrationManager(tmp_config, event_bus, tmp_db)

    assert manager.get_today_count() == 0
    manager.log_drink(1)
    assert manager.get_today_count() == 1

    manager.log_drink(2)
    assert manager.get_today_count() == 3


def test_daily_goal_and_remaining(tmp_config: AuraConfig, event_bus: EventBus, tmp_db: DatabaseManager) -> None:
    """Verify remaining count calculation matches daily goal."""
    tmp_config.set("hydration", "daily_goal", 8)
    manager = HydrationManager(tmp_config, event_bus, tmp_db)

    assert manager.get_remaining() == 8
    manager.log_drink(3)
    assert manager.get_remaining() == 5

    manager.log_drink(5)
    assert manager.get_remaining() == 0

    # Over goal clamped to 0
    manager.log_drink(2)
    assert manager.get_remaining() == 0
    assert manager.get_today_count() == 10


def test_hydration_timer_lifecycle(tmp_config: AuraConfig, event_bus: EventBus, tmp_db: DatabaseManager) -> None:
    """Verify clean start and stop without errors."""
    tmp_config.set("hydration", "interval_minutes", 60)
    manager = HydrationManager(tmp_config, event_bus, tmp_db)

    assert not manager.is_running
    manager.start()
    assert manager.is_running
    manager.stop()
    assert not manager.is_running
