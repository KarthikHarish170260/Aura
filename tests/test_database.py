"""Unit tests for DatabaseManager."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import pytest

from aura.core.database import DatabaseManager


def test_tables_created(tmp_db: DatabaseManager) -> None:
    """Verify that all four required tables exist after initialization."""
    with tmp_db._connect() as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = {row["name"] for row in tables}

    assert "posture_events" in table_names
    assert "water_log" in table_names
    assert "break_log" in table_names
    assert "sessions" in table_names


def test_log_posture_event(tmp_db: DatabaseManager) -> None:
    """Verify inserting and retrieving posture events."""
    row_id = tmp_db.log_posture_event("good", forward_angle=8.5, shoulder_tilt=1.2, duration_seconds=60.0)
    assert row_id > 0

    events = tmp_db.get_posture_events()
    assert len(events) == 1
    assert events[0]["event_type"] == "good"
    assert events[0]["forward_angle"] == 8.5
    assert events[0]["duration_seconds"] == 60.0


def test_log_water_and_count(tmp_db: DatabaseManager) -> None:
    """Verify logging water intake increments correctly."""
    tmp_db.log_water(glasses=2)
    tmp_db.log_water(glasses=1)

    log = tmp_db.get_water_log()
    assert len(log) == 2
    total_glasses = sum(entry["glasses"] for entry in log)
    assert total_glasses == 3


def test_log_break(tmp_db: DatabaseManager) -> None:
    """Verify break log inserts short and long breaks with status."""
    id1 = tmp_db.log_break("short", "taken", duration_seconds=20.0)
    id2 = tmp_db.log_break("long", "skipped", duration_seconds=0.0)
    assert id1 > 0
    assert id2 > 0

    breaks = tmp_db.get_break_log()
    assert len(breaks) == 2
    statuses = [b["status"] for b in breaks]
    assert "taken" in statuses
    assert "skipped" in statuses


def test_session_lifecycle(tmp_db: DatabaseManager) -> None:
    """Verify session start and clean end with score aggregation."""
    session_id = tmp_db.start_session()
    assert session_id > 0

    tmp_db.log_water(3)
    tmp_db.log_break("short", "taken", 20.0)
    tmp_db.log_posture_event("good", duration_seconds=120.0)

    tmp_db.end_session(session_id)

    with tmp_db._connect() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        assert row is not None
        assert row["end_time"] is not None
        assert row["glasses_drunk"] >= 3
        assert row["breaks_taken"] >= 1


def test_today_summary(tmp_db: DatabaseManager) -> None:
    """Verify aggregated summary reflects logged events."""
    tmp_db.log_water(4)
    tmp_db.log_break("short", "taken", 20.0)
    tmp_db.log_break("short", "skipped", 0.0)
    tmp_db.log_posture_event("good", duration_seconds=100.0)
    tmp_db.log_posture_event("bad", duration_seconds=20.0)

    summary = tmp_db.get_today_summary()
    assert summary["glasses_drunk"] == 4
    assert summary["breaks_taken"] == 1
    assert summary["breaks_skipped"] == 1
    assert summary["good_posture_seconds"] == 100.0
    assert summary["bad_posture_seconds"] == 20.0
    assert summary["wellness_score"] > 0


def test_export_csv(tmp_db: DatabaseManager, tmp_dir: Path) -> None:
    """Verify CSV export writes formatted table rows."""
    tmp_db.log_water(2)
    csv_path = tmp_dir / "water_export.csv"

    count = tmp_db.export_csv("water_log", csv_path)
    assert count == 1
    assert csv_path.exists()

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = list(csv.reader(f))
        assert len(reader) == 2  # Header + 1 row
        assert "glasses" in reader[0]
