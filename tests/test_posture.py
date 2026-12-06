"""Unit tests for Posture detection mathematics and validation."""

from __future__ import annotations

import pytest

from aura.modules.posture import (
    check_posture,
    compute_forward_head_angle,
    compute_shoulder_tilt,
)


def test_forward_head_angle_straight() -> None:
    """When the ear is directly above the shoulder, angle should be 0 degrees."""
    # Image coords: y is down, so ear is above shoulder means ear.y < shoulder.y
    nose = (0.5, 0.3)
    ear = (0.5, 0.35)
    shoulder = (0.5, 0.6)  # exactly same x

    angle = compute_forward_head_angle(nose, ear, shoulder)
    assert pytest.approx(angle, abs=0.5) == 0.0


def test_forward_head_angle_leaning_forward() -> None:
    """When the ear extends forward (x shifts), the angle increases."""
    nose = (0.6, 0.4)
    ear = (0.6, 0.4)
    shoulder = (0.5, 0.6)  # dx = 0.1, dy = -0.2

    angle = compute_forward_head_angle(nose, ear, shoulder)
    assert angle > 10.0


def test_shoulder_tilt_level() -> None:
    """When both shoulders have the same y-coordinate, tilt is 0 degrees."""
    left = (0.4, 0.5)
    right = (0.6, 0.5)

    tilt = compute_shoulder_tilt(left, right)
    assert pytest.approx(tilt, abs=0.5) == 0.0


def test_shoulder_tilt_slanted() -> None:
    """When one shoulder is dropped or elevated, tilt angle is positive."""
    left = (0.4, 0.50)
    right = (0.6, 0.56)

    tilt = compute_shoulder_tilt(left, right)
    assert tilt > 5.0


def test_check_posture_within_threshold() -> None:
    """Posture within threshold deviation is marked good (True)."""
    assert check_posture(
        forward_angle=12.0,
        shoulder_tilt=2.0,
        baseline_forward=10.0,
        baseline_tilt=1.0,
        threshold=5.0,
    ) is True


def test_check_posture_beyond_threshold() -> None:
    """Posture beyond threshold deviation is marked bad (False)."""
    # Exceeds forward threshold (diff = 15 > 5)
    assert check_posture(
        forward_angle=25.0,
        shoulder_tilt=2.0,
        baseline_forward=10.0,
        baseline_tilt=1.0,
        threshold=5.0,
    ) is False

    # Exceeds tilt threshold (diff = 8 > 5)
    assert check_posture(
        forward_angle=11.0,
        shoulder_tilt=10.0,
        baseline_forward=10.0,
        baseline_tilt=2.0,
        threshold=5.0,
    ) is False


def test_screen_distance_proximity_detection() -> None:
    """When the user leans too close to the screen (head scale expands), detect bad posture."""
    from aura.modules.posture import diagnose_posture

    # Upright: head_scale = 0.10, baseline = 0.10
    is_good, reason = diagnose_posture(
        forward_angle=10.0,
        shoulder_tilt=0.0,
        baseline_forward=10.0,
        baseline_tilt=0.0,
        threshold=5.0,
        head_scale=0.10,
        baseline_scale=0.10,
    )
    assert is_good is True
    assert reason == "Good Posture"

    # Leaning close: head_scale = 0.15 (>20% expansion)
    is_good, reason = diagnose_posture(
        forward_angle=10.0,
        shoulder_tilt=0.0,
        baseline_forward=10.0,
        baseline_tilt=0.0,
        threshold=5.0,
        head_scale=0.15,
        baseline_scale=0.10,
    )
    assert is_good is False
    assert reason == "Leaning Too Close to Screen"


def test_slouch_neck_compression_detection() -> None:
    """When slouching drops the head closer to the chest, detect bad posture."""
    from aura.modules.posture import diagnose_posture

    # Neck drops from baseline 0.25 down to 0.15 (slouch / kyphosis)
    is_good, reason = diagnose_posture(
        forward_angle=10.0,
        shoulder_tilt=0.0,
        baseline_forward=10.0,
        baseline_tilt=0.0,
        threshold=5.0,
        neck_height=0.15,
        baseline_neck=0.25,
    )
    assert is_good is False
    assert reason == "Slouching / Neck Dropped"


def test_posture_monitor_haar_fallback_and_calibration(tmp_path) -> None:
    """Verify OpenCV Haar fallback + guided calibration averaging works without crashing."""
    import numpy as np
    from aura.core.config import AuraConfig
    from aura.core.database import DatabaseManager
    from aura.core.events import EventBus
    from aura.modules.posture import PostureMonitor

    cfg = AuraConfig(str(tmp_path))
    db = DatabaseManager(tmp_path / "p.db")
    bus = EventBus()
    pm = PostureMonitor(cfg, bus, db)

    class _DummyCascade:
        def detectMultiScale(self, gray, **kwargs):
            return [(120, 80, 140, 140)]

    frame = np.full((360, 480, 3), 120, dtype=np.uint8)
    # Simulate Tasks returning empty landmarks -> falls back to 3rd tuple cascade
    class _EmptyTasks:
        def detect(self, mp_img):
            class _Res:
                pose_landmarks = []
            return _Res()

    lm = pm._extract_landmarks(("tasks", _EmptyTasks(), _DummyCascade()), frame)
    assert lm is not None
    assert lm.head_scale > 0.0

    # Verify _finalize_calibration persists averaged baseline & logs DB calibration
    baseline = pm._finalize_calibration([(12.0, 2.0, 0.14, 0.30), (14.0, 4.0, 0.16, 0.32)])
    assert baseline["forward_angle"] == 13.0
    assert baseline["shoulder_tilt"] == 3.0
    assert cfg.get("posture", "baseline")["head_scale"] == 0.15


def test_cervical_load_estimation() -> None:
    """Verify biomechanical cervical load increases monotonically with head tilt."""
    from aura.modules.posture import compute_cervical_load_kg

    assert compute_cervical_load_kg(0.0) == 5.0
    assert compute_cervical_load_kg(15.0) == 12.0
    assert compute_cervical_load_kg(30.0) == 18.0
    assert compute_cervical_load_kg(45.0) == 22.0
    assert compute_cervical_load_kg(60.0) == 27.0
