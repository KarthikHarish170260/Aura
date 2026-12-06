"""Unit tests for BreakManager."""

from __future__ import annotations

import pytest

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus
from aura.modules.breaks import BreakManager


def test_break_compliance_tracking(tmp_config: AuraConfig, event_bus: EventBus, tmp_db: DatabaseManager) -> None:
    """Verify taken and skipped break counters increment properly."""
    manager = BreakManager(tmp_config, event_bus, tmp_db)

    assert manager.breaks_taken == 0
    assert manager.breaks_skipped == 0

    manager.take_break("short")
    assert manager.breaks_taken == 1
    assert manager.breaks_skipped == 0

    manager.skip_break("short")
    assert manager.breaks_taken == 1
    assert manager.breaks_skipped == 1

    manager.take_break("long")
    assert manager.breaks_taken == 2
    assert manager.breaks_skipped == 1


def test_break_types_logged_to_db(tmp_config: AuraConfig, event_bus: EventBus, tmp_db: DatabaseManager) -> None:
    """Verify breaks are persisted with correct types and statuses."""
    manager = BreakManager(tmp_config, event_bus, tmp_db)

    manager.take_break("short")
    manager.take_break("long")
    manager.skip_break("short")

    db_breaks = tmp_db.get_break_log()
    assert len(db_breaks) == 3

    types = [b["break_type"] for b in db_breaks]
    assert types.count("short") == 2
    assert types.count("long") == 1


def test_break_manager_start_stop(tmp_config: AuraConfig, event_bus: EventBus, tmp_db: DatabaseManager) -> None:
    """Verify break manager starts and stops its background timer."""
    manager = BreakManager(tmp_config, event_bus, tmp_db)
    assert not manager.is_running

    manager.start()
    assert manager.is_running

    manager.stop()
    assert not manager.is_running
