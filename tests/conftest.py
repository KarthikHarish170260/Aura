"""Shared pytest fixtures for the Aura test suite."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Generator

import pytest

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus


@pytest.fixture
def tmp_dir() -> Generator[Path, None, None]:
    """Provide a temporary directory that is automatically cleaned up."""
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


@pytest.fixture
def tmp_config(tmp_dir: Path) -> AuraConfig:
    """Provide an AuraConfig instance pointing to an isolated temp directory."""
    return AuraConfig(str(tmp_dir))


@pytest.fixture
def tmp_db(tmp_dir: Path) -> DatabaseManager:
    """Provide a DatabaseManager instance backed by a temporary SQLite file."""
    db_file = tmp_dir / "test_aura.db"
    return DatabaseManager(db_file)


@pytest.fixture
def event_bus() -> Generator[EventBus, None, None]:
    """Provide a fresh EventBus instance and shut it down cleanly after tests."""
    bus = EventBus(max_workers=2)
    yield bus
    bus.shutdown()
