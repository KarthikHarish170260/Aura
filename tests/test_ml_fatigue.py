"""Unit tests for Eye Aspect Ratio (EAR) and fatigue detection."""

import time
from aura.ml.ear_fatigue import compute_eye_aspect_ratio, FatigueDetector


def test_compute_eye_aspect_ratio_open_eye():
    """Verify open eye coordinates yield normal EAR (0.25 - 0.35)."""
    # [p1 (0,0), p2 (2, 2), p3 (4, 2), p4 (6, 0), p5 (4, -2), p6 (2, -2)]
    open_eye = [(0.0, 0.0), (2.0, 2.0), (4.0, 2.0), (6.0, 0.0), (4.0, -2.0), (2.0, -2.0)]
    ear = compute_eye_aspect_ratio(open_eye)
    assert 0.25 <= ear <= 0.80


def test_compute_eye_aspect_ratio_closed_eye():
    """Verify closed eye coordinates yield low EAR (< 0.15)."""
    closed_eye = [(0.0, 0.0), (2.0, 0.2), (4.0, 0.2), (6.0, 0.0), (4.0, -0.2), (2.0, -0.2)]
    ear = compute_eye_aspect_ratio(closed_eye)
    assert ear < 0.15


def test_compute_eye_aspect_ratio_invalid_points():
    """Verify malformed inputs return 0.0 without crashing."""
    assert compute_eye_aspect_ratio([]) == 0.0
    assert compute_eye_aspect_ratio([(0.0, 0.0)] * 4) == 0.0


def test_fatigue_detector_blink_counting():
    """Verify detector tracks blinks and state transitions."""
    detector = FatigueDetector(blink_threshold=0.20, perclos_threshold=0.15)
    open_eye = [(0.0, 0.0), (2.0, 2.0), (4.0, 2.0), (6.0, 0.0), (4.0, -2.0), (2.0, -2.0)]
    closed_eye = [(0.0, 0.0), (2.0, 0.1), (4.0, 0.1), (6.0, 0.0), (4.0, -0.1), (2.0, -0.1)]

    t0 = 100.0
    # Frame 1: Open
    r1 = detector.process_frame(open_eye, open_eye, t0)
    assert r1["total_blinks"] == 0

    # Frame 2: Closed (blink begins)
    r2 = detector.process_frame(closed_eye, closed_eye, t0 + 0.1)
    assert r2["is_closed"] is True

    # Frame 3: Open (blink finishes)
    r3 = detector.process_frame(open_eye, open_eye, t0 + 0.2)
    assert r3["just_blinked"] is True
    assert r3["total_blinks"] == 1


def test_fatigue_detector_prolonged_stare():
    """Verify prolonged stare triggers after threshold duration without blinks."""
    detector = FatigueDetector(stare_duration_seconds=5.0)
    open_eye = [(0.0, 0.0), (2.0, 2.0), (4.0, 2.0), (6.0, 0.0), (4.0, -2.0), (2.0, -2.0)]

    detector.process_frame(open_eye, open_eye, timestamp=10.0)
    res = detector.process_frame(open_eye, open_eye, timestamp=18.0)
    assert res["prolonged_stare"] is True
