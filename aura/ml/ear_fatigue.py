"""Eye Aspect Ratio (EAR) and PERCLOS calculation for fatigue & eye-strain detection.

Implements real-time blink detection, prolonged-stare detection, and drowsiness
metrics using facial mesh landmark geometry.
"""

from __future__ import annotations

import math
from typing import List, Tuple

# MediaPipe Face Mesh landmark indices for left and right eyes
# [p1 (outer corner), p2 (upper1), p3 (upper2), p4 (inner corner), p5 (lower2), p6 (lower1)]
LEFT_EYE_LANDMARKS = [33, 160, 158, 133, 153, 144]
RIGHT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380]


def _euclidean_distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """Compute 2D Euclidean distance between two landmark coordinates."""
    dx = p1[0] - p2[0]
    dy = p1[1] - p2[1]
    return math.sqrt(dx * dx + dy * dy)


def compute_eye_aspect_ratio(eye_coords: List[Tuple[float, float]]) -> float:
    """Compute Eye Aspect Ratio (EAR) for a 6-point eye contour.

    EAR formula:
        EAR = (||p2 - p6|| + ||p3 - p5||) / (2.0 * ||p1 - p4||)

    Args:
        eye_coords: 6 (x, y) tuples corresponding to eye perimeter landmarks.

    Returns:
        Float EAR value, typically 0.25-0.35 when open, < 0.20 when blinking/closed.
    """
    if len(eye_coords) != 6:
        return 0.0

    p1, p2, p3, p4, p5, p6 = eye_coords

    vertical_1 = _euclidean_distance(p2, p6)
    vertical_2 = _euclidean_distance(p3, p5)
    horizontal = _euclidean_distance(p1, p4)

    if horizontal < 1e-6:
        return 0.0

    return (vertical_1 + vertical_2) / (2.0 * horizontal)


class FatigueDetector:
    """Tracks eye blink dynamics, prolonged stare, and PERCLOS over a sliding window."""

    def __init__(
        self,
        blink_threshold: float = 0.21,
        perclos_threshold: float = 0.15,
        stare_duration_seconds: float = 15.0,
    ) -> None:
        self.blink_threshold = blink_threshold
        self.perclos_threshold = perclos_threshold
        self.stare_duration_seconds = stare_duration_seconds

        self._blink_counter = 0
        self._total_blinks = 0
        self._is_blinking = False
        self._last_blink_time: Optional[float] = None
        self._window_records: List[Tuple[float, bool]] = []  # (timestamp, is_closed)

    def process_frame(
        self,
        left_eye: List[Tuple[float, float]],
        right_eye: List[Tuple[float, float]],
        timestamp: float,
    ) -> dict:
        """Process left and right eye coordinates for the current frame.

        Returns a dictionary with EAR, blink status, PERCLOS, and fatigue indicators.
        """
        ear_left = compute_eye_aspect_ratio(left_eye)
        ear_right = compute_eye_aspect_ratio(right_eye)
        avg_ear = (ear_left + ear_right) / 2.0 if (ear_left > 0 and ear_right > 0) else max(ear_left, ear_right)

        is_closed = avg_ear < self.blink_threshold

        # Update sliding window (60s)
        self._window_records.append((timestamp, is_closed))
        cutoff = timestamp - 60.0
        self._window_records = [r for r in self._window_records if r[0] >= cutoff]

        if self._last_blink_time is None:
            self._last_blink_time = timestamp

        # Blink state machine
        just_blinked = False
        if is_closed:
            self._blink_counter += 1
            self._is_blinking = True
        else:
            if self._is_blinking and self._blink_counter >= 1:
                self._total_blinks += 1
                just_blinked = True
                self._last_blink_time = timestamp
            self._is_blinking = False
            self._blink_counter = 0

        # Calculate PERCLOS (% of time eyes were closed in window)
        perclos = 0.0
        if self._window_records:
            closed_count = sum(1 for _, closed in self._window_records if closed)
            perclos = closed_count / len(self._window_records)

        # Prolonged stare check (no blinks for prolonged period)
        stare_duration = timestamp - self._last_blink_time
        prolonged_stare = stare_duration > self.stare_duration_seconds

        # Drowsiness flag
        drowsy = perclos > self.perclos_threshold

        return {
            "ear": round(avg_ear, 3),
            "is_closed": is_closed,
            "just_blinked": just_blinked,
            "total_blinks": self._total_blinks,
            "perclos": round(perclos, 3),
            "prolonged_stare": prolonged_stare,
            "drowsy": drowsy,
            "stare_duration": round(stare_duration, 1),
        }
