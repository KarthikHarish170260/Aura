"""Unit tests for the Holistic Wellness Score formula."""

from __future__ import annotations

from datetime import date

import pytest

from aura.core.database import DatabaseManager


def test_perfect_wellness_score(tmp_db: DatabaseManager) -> None:
    """When posture is 100% good, water meets goal, and all breaks taken -> 100."""
    tmp_db.log_posture_event("good", duration_seconds=100.0)
    tmp_db.log_water(8)  # Goal is 8
    tmp_db.log_break("short", "taken", 20.0)
    tmp_db.log_break("long", "taken", 300.0)

    score = tmp_db.compute_wellness_score(date.today())
    assert pytest.approx(score, abs=0.5) == 100.0


def test_zero_wellness_score(tmp_db: DatabaseManager) -> None:
    """When posture is 100% bad, no water logged, and breaks are skipped -> 0."""
    tmp_db.log_posture_event("bad", duration_seconds=100.0)
    tmp_db.log_break("short", "skipped", 0.0)

    score = tmp_db.compute_wellness_score(date.today())
    assert pytest.approx(score, abs=0.5) == 0.0


def test_weighted_wellness_score_calculation(tmp_db: DatabaseManager) -> None:
    """Verify 40% posture + 30% water + 30% breaks weighting."""
    # 1. 100% good posture -> 40 points
    tmp_db.log_posture_event("good", duration_seconds=50.0)
    score1 = tmp_db.compute_wellness_score(date.today())
    assert pytest.approx(score1, abs=0.5) == 40.0

    # 2. Add 4 glasses of water (50% of 8 goal) -> 50% * 30 = 15 points -> total 55
    tmp_db.log_water(4)
    score2 = tmp_db.compute_wellness_score(date.today())
    assert pytest.approx(score2, abs=0.5) == 55.0

    # 3. Add 1 taken break and 1 skipped break -> 50% * 30 = 15 points -> total 70
    tmp_db.log_break("short", "taken", 20.0)
    tmp_db.log_break("short", "skipped", 0.0)
    score3 = tmp_db.compute_wellness_score(date.today())
    assert pytest.approx(score3, abs=0.5) == 70.0


def test_score_clamping(tmp_db: DatabaseManager) -> None:
    """Verify wellness score cannot exceed 100 even if water exceeds goal."""
    tmp_db.log_posture_event("good", duration_seconds=50.0)
    tmp_db.log_water(20)  # Far above 8
    tmp_db.log_break("short", "taken", 20.0)

    score = tmp_db.compute_wellness_score(date.today())
    assert score <= 100.0
