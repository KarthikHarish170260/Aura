"""Real-time posture monitoring using MediaPipe Pose and OpenCV.

Captures webcam frames on a background thread, computes forward-head angle
and shoulder tilt, compares against a calibrated baseline, and publishes
posture events through the :class:`~aura.core.events.EventBus`.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import cv2
import mediapipe as mp
import numpy as np

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus, EventType
from aura.core.exceptions import CalibrationError, CameraError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Landmark coordinate type — (x, y) or (x, y, z)
# ---------------------------------------------------------------------------
Coord = Union[Tuple[float, float], Tuple[float, float, float]]


# ===================================================================
# Module-level posture math (unit-testable without any class instance)
# ===================================================================


def compute_forward_head_angle(
    nose: Coord,
    ear: Coord,
    shoulder: Coord,
) -> float:
    """Return the forward-head angle in **degrees**.

    The angle is measured between the line from *shoulder* to *ear* and the
    vertical axis.  A larger value indicates the head is protruding forward.

    Args:
        nose: ``(x, y[, z])`` of the nose landmark (used to disambiguate
            direction when both ears are equally visible, but mainly kept
            for a richer signal).
        ear: ``(x, y[, z])`` of the ear landmark closest to the camera.
        shoulder: ``(x, y[, z])`` of the shoulder on the same side as *ear*.

    Returns:
        Angle in degrees (≥ 0).
    """
    # Vector from shoulder to ear
    dx = ear[0] - shoulder[0]
    dy = ear[1] - shoulder[1]  # positive-Y is *down* in image coords

    # Vertical reference is straight up → (0, -1) in image coords
    # angle = atan2(|dx|, -dy)  → 0° when ear is directly above shoulder
    angle_rad = math.atan2(abs(dx), -dy) if dy != 0 else 0.0
    return abs(math.degrees(angle_rad))


def compute_shoulder_tilt(
    left_shoulder: Coord,
    right_shoulder: Coord,
) -> float:
    """Return the shoulder-tilt angle in **degrees**.

    Computed as the absolute angle of the line connecting the two shoulders
    relative to the horizontal.  A value of 0 means perfectly level.

    Args:
        left_shoulder: ``(x, y[, z])`` of the left shoulder.
        right_shoulder: ``(x, y[, z])`` of the right shoulder.

    Returns:
        Angle in degrees (≥ 0).
    """
    dx = right_shoulder[0] - left_shoulder[0]
    dy = right_shoulder[1] - left_shoulder[1]
    if dx == 0:
        return 90.0 if dy != 0 else 0.0
    angle_rad = math.atan2(abs(dy), abs(dx))
    return abs(math.degrees(angle_rad))


def compute_cervical_load_kg(forward_angle: float) -> float:
    """Estimate effective cervical spine load in kg from forward head angle.

    Piecewise linear biomechanical curve based on cervical flexion torques:
    0° ≈ 5.0 kg, 15° ≈ 12.0 kg, 30° ≈ 18.0 kg, 45° ≈ 22.0 kg, 60° ≈ 27.0 kg.
    """
    ang = max(0.0, min(75.0, float(forward_angle)))
    points = [(0.0, 5.0), (15.0, 12.0), (30.0, 18.0), (45.0, 22.0), (60.0, 27.0), (75.0, 31.0)]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if ang <= x1:
            ratio = (ang - x0) / (x1 - x0)
            return round(y0 + ratio * (y1 - y0), 1)
    return 31.0


def compute_head_scale(
    left_ear: Coord,
    right_ear: Coord,
    left_eye: Optional[Coord] = None,
    right_eye: Optional[Coord] = None,
) -> float:
    """Return normalized head scale (interocular or interaural span relative to frame).

    When a user leans forward towards the screen/webcam, perspective expansion causes
    this value to increase by 20% to 60%.
    """
    if left_eye is not None and right_eye is not None:
        dx = right_eye[0] - left_eye[0]
        dy = right_eye[1] - left_eye[1]
        dist = math.sqrt(dx * dx + dy * dy)
        if dist > 0.01:
            return dist
    dx = right_ear[0] - left_ear[0]
    dy = right_ear[1] - left_ear[1]
    return math.sqrt(dx * dx + dy * dy)


def compute_neck_height(
    nose: Coord,
    left_shoulder: Coord,
    right_shoulder: Coord,
) -> float:
    """Return vertical distance between nose/chin level and shoulder line.

    Slouching / forward head drop causes vertical neck compression (decreasing height).
    """
    mid_shoulder_y = (left_shoulder[1] + right_shoulder[1]) / 2.0
    return max(0.0, mid_shoulder_y - nose[1])


def diagnose_posture(
    forward_angle: float,
    shoulder_tilt: float,
    baseline_forward: float,
    baseline_tilt: float,
    threshold: float,
    head_scale: Optional[float] = None,
    baseline_scale: Optional[float] = None,
    scale_threshold_pct: float = 0.14,
    neck_height: Optional[float] = None,
    baseline_neck: Optional[float] = None,
    neck_drop_pct: float = 0.18,
) -> Tuple[bool, str]:
    """Evaluate posture against baseline metrics and return (is_good, diagnosis_reason)."""
    # 1. Screen proximity check: user leaning or bending too close to laptop screen
    if head_scale is not None and baseline_scale is not None and baseline_scale > 0:
        if head_scale > baseline_scale * (1.0 + scale_threshold_pct):
            return False, "Leaning Too Close to Screen"

    # 2. Forward head angle (craning neck towards display)
    if abs(forward_angle - baseline_forward) > threshold:
        return False, "Forward Head Angle"

    # 3. Shoulder tilt (slumping to one side)
    if abs(shoulder_tilt - baseline_tilt) > threshold:
        return False, "Shoulders Tilted"

    # 4. Slouching / neck drop compression
    if neck_height is not None and baseline_neck is not None and baseline_neck > 0:
        if neck_height < baseline_neck * (1.0 - neck_drop_pct):
            return False, "Slouching / Neck Dropped"

    return True, "Good Posture"


def check_posture(
    forward_angle: float,
    shoulder_tilt: float,
    baseline_forward: float,
    baseline_tilt: float,
    threshold: float,
    head_scale: Optional[float] = None,
    baseline_scale: Optional[float] = None,
    scale_threshold_pct: float = 0.14,
    neck_height: Optional[float] = None,
    baseline_neck: Optional[float] = None,
    neck_drop_pct: float = 0.18,
) -> bool:
    """Return True if posture is good according to all ergonomic checks."""
    is_good, _ = diagnose_posture(
        forward_angle=forward_angle,
        shoulder_tilt=shoulder_tilt,
        baseline_forward=baseline_forward,
        baseline_tilt=baseline_tilt,
        threshold=threshold,
        head_scale=head_scale,
        baseline_scale=baseline_scale,
        scale_threshold_pct=scale_threshold_pct,
        neck_height=neck_height,
        baseline_neck=baseline_neck,
        neck_drop_pct=neck_drop_pct,
    )
    return is_good


class PostureLandmarks:
    """Rich ergonomic posture landmarks with backwards-compatible 5-tuple unpacking."""

    def __init__(
        self,
        nose: Coord,
        ear: Coord,
        shoulder: Coord,
        left_shoulder: Coord,
        right_shoulder: Coord,
        left_ear: Coord,
        right_ear: Coord,
        left_eye: Optional[Coord] = None,
        right_eye: Optional[Coord] = None,
        all_landmarks: Optional[Any] = None,
    ) -> None:
        self.nose = nose
        self.ear = ear
        self.shoulder = shoulder
        self.left_shoulder = left_shoulder
        self.right_shoulder = right_shoulder
        self.left_ear = left_ear
        self.right_ear = right_ear
        self.left_eye = left_eye
        self.right_eye = right_eye
        self.all_landmarks = all_landmarks

        # Precompute key ergonomic metrics
        self.forward_angle = compute_forward_head_angle(nose, ear, shoulder)
        self.shoulder_tilt = compute_shoulder_tilt(left_shoulder, right_shoulder)
        self.head_scale = compute_head_scale(left_ear, right_ear, left_eye, right_eye)
        self.neck_height = compute_neck_height(nose, left_shoulder, right_shoulder)

    def __iter__(self):
        """Allows unpacking as (nose, ear, shoulder, left_shoulder, right_shoulder)."""
        return iter((self.nose, self.ear, self.shoulder, self.left_shoulder, self.right_shoulder))

    def __getitem__(self, idx: int) -> Coord:
        return (self.nose, self.ear, self.shoulder, self.left_shoulder, self.right_shoulder)[idx]


# ===================================================================
# Constants
# ===================================================================

_LOW_LIGHT_THRESHOLD = 18.0  # mean brightness below this for consecutive frames → "low_light"
_CALIBRATION_DURATION = 6.0  # seconds of guided calibration capture
_MIN_LANDMARK_VISIBILITY = 0.35
_GOOD_LOG_INTERVAL = 10.0  # seconds between DB "good" posture duration checkpoints


class PostureMonitor:
    """Background webcam-based posture monitor.

    Parameters:
        config: Application configuration store.
        event_bus: Event bus for publishing posture alerts / status.
        db: Database manager for logging posture events.
    """

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        scheduler: Any = None,
        fatigue_monitor: Optional[Any] = None,
    ) -> None:
        self._config = config
        self._bus = event_bus
        self._db = db
        self._scheduler = scheduler
        self._fatigue = fatigue_monitor

        # Threading
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._running = False

        # Posture tracking state
        self._bad_posture_start: Optional[float] = None
        self._good_posture_start: Optional[float] = None
        self._last_alert_time: float = 0.0
        self._status: str = "stopped"
        self._last_reason: str = "Initializing posture sensor"
        self._consecutive_dark_frames: int = 0
        self._warmup_frames: int = 0

        # Personalized ML classifier (lazy-loaded / trained on user calibration)
        self._classifier: Any = None
        try:
            from aura.ml.posture_classifier import PostureClassifier
            cfg_path = getattr(self._config, "_config_path", None)
            model_path = (Path(cfg_path).parent / "models" / "posture_user_model.joblib") if cfg_path else Path("models/posture_user_model.joblib")
            self._classifier = PostureClassifier(model_path=model_path)
        except Exception:
            self._classifier = None

        # MediaPipe Pose & OpenCV fallback + lightweight Haar eye detector (lazy-initialised)
        self._pose: Any = None
        self._cap: Any = None
        self._eye_cascade: Any = None
        try:
            cascade_dir = getattr(cv2.data, "haarcascades", "")
            for fname in ("haarcascade_eye_tree_eyeglasses.xml", "haarcascade_eye.xml"):
                fp = Path(cascade_dir) / fname
                if fp.exists():
                    clf = cv2.CascadeClassifier(str(fp))
                    if not clf.empty():
                        self._eye_cascade = clf
                        break
        except Exception:
            self._eye_cascade = None

        # Real-time computer vision preview & adaptive baseline
        self._auto_baseline: Optional[Dict[str, float]] = None
        self._last_landmarks: Optional[PostureLandmarks] = None
        self._smoothed_metrics: Optional[Dict[str, float]] = None
        self._missed_person_frames: int = 0
        self._bad_streak_frames: int = 0
        self._preview_callback: Optional[Any] = None
        self._preview_active: bool = False
        self._paused: bool = False
        self._show_ghost_baseline: bool = False

        # In-loop guided calibration state (avoids double VideoCapture contention)
        self._calib_active: bool = False
        self._calib_start_time: float = 0.0
        self._calib_duration: float = _CALIBRATION_DURATION
        self._calib_samples: list[Tuple[float, float, float, float]] = []
        self._calib_done_event = threading.Event()
        self._calib_result: Optional[Dict[str, float]] = None
        self._calib_error: Optional[str] = None

        import atexit
        atexit.register(self._release_resources)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        """``True`` while the monitoring thread is active."""
        with self._lock:
            return self._running

    @property
    def status(self) -> str:
        """Current human-readable status string."""
        return self._status

    @property
    def last_reason(self) -> str:
        """Most recent human-readable posture diagnosis reason."""
        return self._last_reason

    @property
    def is_calibrating(self) -> bool:
        """``True`` while an interactive guided calibration is running."""
        with self._lock:
            return self._calib_active

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the background posture-monitoring thread."""
        with self._lock:
            if self._running:
                logger.warning("PostureMonitor is already running.")
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._monitor_loop,
                daemon=True,
                name="posture-monitor",
            )
            self._running = True
            self._thread.start()
        logger.info("PostureMonitor started.")

    def stop(self) -> None:
        """Stop monitoring and immediately release the camera."""
        with self._lock:
            if not self._running:
                # Still ensure camera handle is freed if open
                self._release_resources()
                return
            self._stop_event.set()
            self._running = False
            self._release_resources()

        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=3)
            self._thread = None
        self._status = "stopped"
        logger.info("PostureMonitor stopped and camera released.")

    def pause(self) -> None:
        """Pause camera capture and release the webcam handle immediately."""
        with self._lock:
            self._paused = True
            if self._cap is not None:
                try:
                    self._cap.release()
                except Exception:
                    pass
                self._cap = None
        logger.info("Posture camera paused and webcam released.")

    def resume(self) -> None:
        """Resume camera capture."""
        with self._lock:
            self._paused = False
        logger.info("Posture camera resumed.")

    def _open_camera(self) -> Any:
        """Open default webcam with platform-optimal backend."""
        import sys
        if sys.platform.startswith("win"):
            cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if cap.isOpened():
                return cap
            try:
                cap.release()
            except Exception:
                pass
        return cv2.VideoCapture(0)

    def _create_detector(self) -> Any:
        """Create and return a posture detector tuple (type, detector[, fallback_cascade])."""
        face_cascade = None
        try:
            cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            fc = cv2.CascadeClassifier(cascade_path)
            if fc is not None and not fc.empty():
                face_cascade = fc
        except Exception:
            face_cascade = None

        # 1. Try MediaPipe Tasks PoseLandmarker (with relaxed confidence for laptop close-up framing)
        try:
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision as mp_vision

            possible_paths = [
                Path(__file__).resolve().parent.parent.parent / "models" / "pose_landmarker.task",
                Path("models/pose_landmarker.task"),
            ]
            import sys
            if getattr(sys, "frozen", False):
                possible_paths.insert(0, Path(sys.executable).parent / "models" / "pose_landmarker.task")
                possible_paths.insert(1, Path(sys.executable).parent / "_internal" / "models" / "pose_landmarker.task")
            if hasattr(sys, "_MEIPASS"):
                possible_paths.insert(0, Path(sys._MEIPASS) / "models" / "pose_landmarker.task")
            for p in possible_paths:
                if p.exists():
                    base_options = mp_python.BaseOptions(model_asset_path=str(p))
                    options = mp_vision.PoseLandmarkerOptions(
                        base_options=base_options,
                        output_segmentation_masks=False,
                        running_mode=mp_vision.RunningMode.IMAGE,
                        min_pose_detection_confidence=0.3,
                        min_pose_presence_confidence=0.3,
                        min_tracking_confidence=0.3,
                    )
                    detector = mp_vision.PoseLandmarker.create_from_options(options)
                    logger.info("Initialized MediaPipe Tasks PoseLandmarker (with Haar fallback=%s).", face_cascade is not None)
                    return ("tasks", detector, face_cascade)
        except Exception as exc:
            logger.debug("MediaPipe Tasks detector unavailable: %s", exc)

        # 2. Try legacy MediaPipe solutions.pose
        try:
            if hasattr(mp, "solutions") and hasattr(mp.solutions, "pose"):
                pose = mp.solutions.pose.Pose(
                    static_image_mode=False,
                    model_complexity=0,
                    min_detection_confidence=0.4,
                    min_tracking_confidence=0.4,
                )
                logger.info("Initialized MediaPipe Solutions Pose (with Haar fallback=%s).", face_cascade is not None)
                return ("solutions", pose, face_cascade)
        except Exception as exc:
            logger.debug("MediaPipe Solutions unavailable: %s", exc)

        # 3. Fallback to OpenCV Haar Cascades
        if face_cascade is not None:
            logger.info("Initialized OpenCV Haar Cascade posture fallback.")
            return ("cascade", face_cascade)

        logger.error("Failed to initialize any posture detector.")
        return None

    def set_preview_active(self, active: bool) -> None:
        """Control high-FPS preview rendering when Posture Studio is open."""
        with self._lock:
            self._preview_active = bool(active)

    def start_guided_calibration(self, duration: float = _CALIBRATION_DURATION) -> None:
        """Start non-blocking guided baseline calibration using the active monitor loop."""
        with self._lock:
            if not self._running:
                raise CalibrationError("Posture monitor is not running.")
            self._calib_active = True
            self._calib_duration = max(2.0, float(duration))
            self._calib_start_time = time.monotonic()
            self._calib_samples = []
            self._calib_result = None
            self._calib_error = None
            self._calib_done_event.clear()
        self._last_reason = "Calibrating upright baseline..."
        self._publish_status(
            "calibrating",
            reason=self._last_reason,
            calibration_progress=0.0,
        )
        self._bus.publish(EventType.POSTURE_CALIBRATED, progress=0.0, baseline=None)

    def calibrate(self, duration: float = _CALIBRATION_DURATION) -> Dict[str, float]:
        """Run a multi-sample calibration wizard (reuses active camera if running)."""
        with self._lock:
            already_running = self._running

        if already_running:
            self.start_guided_calibration(duration=duration)
            finished = self._calib_done_event.wait(timeout=duration + 4.0)
            if not finished:
                with self._lock:
                    self._calib_active = False
                raise CalibrationError("Calibration timed out waiting for webcam frames.")
            if self._calib_error:
                raise CalibrationError(self._calib_error)
            if self._calib_result is not None:
                return self._calib_result
            raise CalibrationError("No valid posture frames captured during calibration.")

        self._status = "calibrating"
        self._last_reason = "Calibrating upright baseline..."
        self._publish_status("calibrating", reason=self._last_reason, calibration_progress=0.0)

        cap = None
        detector_info = None
        try:
            cap = self._open_camera()
            if not cap.isOpened():
                raise CalibrationError("Cannot open webcam for calibration.")

            detector_info = self._create_detector()
            if detector_info is None:
                raise CalibrationError("Failed to initialize posture detection model.")

            samples: list[Tuple[float, float, float, float]] = []
            start = time.monotonic()

            while time.monotonic() - start < duration:
                ret, frame = cap.read()
                if not ret or frame is None:
                    time.sleep(0.1)
                    continue

                landmarks = self._extract_landmarks(detector_info, frame)
                if landmarks is None:
                    time.sleep(0.1)
                    continue

                samples.append((
                    landmarks.forward_angle,
                    landmarks.shoulder_tilt,
                    landmarks.head_scale,
                    landmarks.neck_height,
                ))
                progress = min(0.95, (time.monotonic() - start) / duration)
                self._bus.publish(EventType.POSTURE_CALIBRATED, progress=round(progress, 2), baseline=None)
                time.sleep(0.1)

            if not samples:
                raise CalibrationError(
                    "No valid posture frames captured during calibration."
                )

            return self._finalize_calibration(samples)

        except CalibrationError:
            self._status = "no_camera"
            self._publish_status("no_camera", reason="Camera unavailable")
            raise
        except Exception as exc:
            self._status = "no_camera"
            self._publish_status("no_camera", reason="Camera unavailable")
            raise CalibrationError(str(exc)) from exc
        finally:
            if cap is not None:
                cap.release()

    def _finalize_calibration(self, samples: list[Tuple[float, float, float, float]]) -> Dict[str, float]:
        """Compute averaged baseline from samples, persist, train ML classifier, and notify."""
        n = len(samples)
        baseline = {
            "forward_angle": round(sum(s[0] for s in samples) / n, 2),
            "shoulder_tilt": round(sum(s[1] for s in samples) / n, 2),
            "head_scale": round(sum(s[2] for s in samples) / n, 4),
            "neck_height": round(sum(s[3] for s in samples) / n, 4),
        }

        self._config.set("posture", "baseline", baseline)
        self._auto_baseline = baseline.copy()
        self._db.log_posture_event(
            "calibration",
            forward_angle=baseline["forward_angle"],
            shoulder_tilt=baseline["shoulder_tilt"],
        )

        # Train personalized RandomForest posture classifier in background
        try:
            if self._classifier is not None:
                self._classifier.train_on_calibration(
                    baseline["forward_angle"],
                    baseline["shoulder_tilt"],
                    baseline["head_scale"],
                )
            else:
                from aura.ml.posture_classifier import PostureClassifier
                cfg_path = getattr(self._config, "_config_path", None)
                mpath = (Path(cfg_path).parent / "models" / "posture_user_model.joblib") if cfg_path else Path("models/posture_user_model.joblib")
                self._classifier = PostureClassifier(model_path=mpath)
                self._classifier.train_on_calibration(
                    baseline["forward_angle"],
                    baseline["shoulder_tilt"],
                    baseline["head_scale"],
                )
        except Exception:
            pass

        ml_trained = bool(self._classifier and getattr(self._classifier, "is_trained", False))
        self._status = "good"
        self._last_reason = "Baseline Calibrated"
        self._bus.publish(EventType.POSTURE_CALIBRATED, progress=1.0, baseline=baseline, ml_trained=ml_trained)
        self._publish_status(
            "good",
            forward_angle=baseline["forward_angle"],
            shoulder_tilt=baseline["shoulder_tilt"],
            distance_ratio=0.6,
            distance_pct=100,
            neck_load_kg=compute_cervical_load_kg(baseline["forward_angle"]),
            ml_trained=ml_trained,
            ml_confidence=1.0,
            calibration_progress=1.0,
            reason=self._last_reason,
        )
        logger.info("Calibration complete (%d samples): %s", n, baseline)
        return baseline

    def set_fatigue_monitor(self, fatigue_monitor: Optional[Any]) -> None:
        """Attach or detach an ocular FatigueMonitor for live eye-blink sensing."""
        with self._lock:
            self._fatigue = fatigue_monitor

    def toggle_ghost_baseline(self, enabled: Optional[bool] = None) -> bool:
        """Toggle or set the calibrated ghost baseline reference overlay on camera previews."""
        with self._lock:
            self._show_ghost_baseline = (not self._show_ghost_baseline) if enabled is None else bool(enabled)
            state = self._show_ghost_baseline
        logger.info("Ghost baseline overlay set to %s", state)
        return state

    def set_preview_callback(self, callback: Optional[Any]) -> None:
        """Register or unregister a callback that receives (annotated_frame, telemetry)."""
        with self._lock:
            self._preview_callback = callback
            logger.debug("Posture preview callback updated: %s", bool(callback))

    def get_current_posture_telemetry(self) -> Dict[str, Any]:
        """Return real-time diagnostic status, proximity, and angles."""
        with self._lock:
            lm = self._last_landmarks
            status = self._status
        if lm is None:
            return {"status": status, "is_good": False, "reason": "No person detected", "is_too_close": False}
        baseline = self._get_effective_baseline(lm)
        threshold = self._config.get("posture", "alert_threshold_angle", default=15.0)
        is_good, reason = diagnose_posture(
            forward_angle=lm.forward_angle,
            shoulder_tilt=lm.shoulder_tilt,
            baseline_forward=baseline["forward_angle"],
            baseline_tilt=baseline["shoulder_tilt"],
            threshold=threshold,
            head_scale=lm.head_scale,
            baseline_scale=baseline.get("head_scale"),
            scale_threshold_pct=0.14,
            neck_height=lm.neck_height,
            baseline_neck=baseline.get("neck_height"),
            neck_drop_pct=0.18,
        )
        is_too_close = False
        if lm.head_scale and baseline.get("head_scale"):
            is_too_close = lm.head_scale > baseline["head_scale"] * 1.14
        return {
            "status": "good" if is_good else "bad",
            "is_good": is_good,
            "reason": reason,
            "forward_angle": lm.forward_angle,
            "shoulder_tilt": lm.shoulder_tilt,
            "is_too_close": is_too_close,
        }

    def set_current_as_baseline(self) -> Dict[str, float]:
        """Instantly calibrate the current posture as the user's good baseline."""
        with self._lock:
            if self._last_landmarks is not None:
                lm = self._last_landmarks
                baseline = {
                    "forward_angle": round(lm.forward_angle, 2),
                    "shoulder_tilt": round(lm.shoulder_tilt, 2),
                    "head_scale": round(lm.head_scale, 4),
                    "neck_height": round(lm.neck_height, 4),
                }
                self._config.set("posture", "baseline", baseline)
                self._auto_baseline = baseline.copy()
                self._db.log_posture_event(
                    "calibration",
                    forward_angle=baseline["forward_angle"],
                    shoulder_tilt=baseline["shoulder_tilt"],
                )
                self._status = "good"
                self._last_reason = "Baseline Calibrated"
                self._bus.publish(EventType.POSTURE_CALIBRATED, progress=1.0, baseline=baseline)
                self._publish_status(
                    "good",
                    forward_angle=baseline["forward_angle"],
                    shoulder_tilt=baseline["shoulder_tilt"],
                    distance_ratio=0.6,
                    distance_pct=100,
                    calibration_progress=1.0,
                    reason=self._last_reason,
                )
                logger.info("Immediate baseline set from current frame: %s", baseline)
                return baseline
            raise CalibrationError("No person currently detected in camera frame.")

    def _get_effective_baseline(self, landmarks: PostureLandmarks) -> Dict[str, float]:
        """Return saved baseline from config, or auto-calibrate an adaptive baseline."""
        saved_baseline = self._config.get("posture", "baseline")
        if saved_baseline and isinstance(saved_baseline, dict):
            # Fill missing keys if old calibration format
            if "head_scale" not in saved_baseline:
                saved_baseline["head_scale"] = landmarks.head_scale
            if "neck_height" not in saved_baseline:
                saved_baseline["neck_height"] = landmarks.neck_height
            return saved_baseline

        # No user calibration saved yet: use adaptive running baseline
        if self._auto_baseline is None:
            self._auto_baseline = {
                "forward_angle": min(landmarks.forward_angle, 15.0),
                "shoulder_tilt": min(landmarks.shoulder_tilt, 4.0),
                "head_scale": landmarks.head_scale,
                "neck_height": landmarks.neck_height,
            }
        else:
            # If the user is currently sitting in a good upright position (not abnormally close),
            # gently update the auto-baseline with an EMA (exponential moving average)
            if landmarks.head_scale <= self._auto_baseline["head_scale"] * 1.15:
                self._auto_baseline["head_scale"] = (
                    0.95 * self._auto_baseline["head_scale"] + 0.05 * landmarks.head_scale
                )
            if landmarks.neck_height >= self._auto_baseline["neck_height"] * 0.90:
                self._auto_baseline["neck_height"] = (
                    0.95 * self._auto_baseline["neck_height"] + 0.05 * landmarks.neck_height
                )

        return self._auto_baseline

    # ------------------------------------------------------------------
    # Internal — monitoring loop
    # ------------------------------------------------------------------

    def _monitor_loop(self) -> None:
        """Main loop executed on the background thread."""
        try:
            self._cap = self._open_camera()
            if not self._cap.isOpened():
                raise CameraError("Cannot open webcam.")

            self._pose = self._create_detector()
            if self._pose is None:
                raise CameraError("Failed to initialize posture detector.")
        except Exception as exc:
            logger.error("Camera init failed: %s", exc)
            self._status = "no_camera"
            self._last_reason = "Camera unavailable"
            self._publish_status("no_camera", reason=self._last_reason)
            with self._lock:
                self._running = False
            return

        try:
            while not self._stop_event.is_set():
                with self._lock:
                    paused = self._paused
                    calib_active = self._calib_active
                    preview_active = self._preview_active

                if paused:
                    self._stop_event.wait(0.5)
                    continue

                if self._cap is None or not self._cap.isOpened():
                    self._cap = self._open_camera()
                    if not self._cap.isOpened():
                        self._status = "no_camera"
                        self._last_reason = "Camera unavailable"
                        self._publish_status("no_camera", reason=self._last_reason)
                        self._stop_event.wait(1.0)
                        continue

                self._process_frame()

                interval = self._config.get("posture", "check_interval", default=2.0)
                if calib_active:
                    sleep_time = 0.08  # Fast sampling during guided calibration
                elif preview_active:
                    sleep_time = 0.066  # ~15 FPS live stream in Posture Studio
                else:
                    sleep_time = float(interval)
                self._stop_event.wait(sleep_time)
        finally:
            self._release_resources()

    def _flush_good_posture_duration(self, now: float, landmarks: Optional[PostureLandmarks]) -> None:
        """Persist accumulated good posture seconds to database."""
        if self._good_posture_start is not None:
            good_duration = now - self._good_posture_start
            if good_duration >= 2.0:
                self._db.log_posture_event(
                    "good",
                    forward_angle=landmarks.forward_angle if landmarks else None,
                    shoulder_tilt=landmarks.shoulder_tilt if landmarks else None,
                    duration_seconds=round(good_duration, 1),
                )
            self._good_posture_start = None

    def _process_frame(self) -> None:
        """Capture one frame, analyse posture, and publish status/alerts."""
        if self._cap is None or not self._cap.isOpened():
            self._status = "no_camera"
            self._last_reason = "Camera unavailable"
            self._publish_status("no_camera", reason=self._last_reason)
            return

        ret, frame = self._cap.read()
        if not ret or frame is None:
            self._status = "no_camera"
            self._last_reason = "Camera frame read failed"
            self._publish_status("no_camera", reason=self._last_reason)
            return

        self._warmup_frames += 1

        # Low-light check (debounced across warmup / 3 consecutive dark frames)
        if self._is_low_light(frame):
            self._consecutive_dark_frames += 1
            if self._warmup_frames <= 3 or self._consecutive_dark_frames < 3:
                return
            self._status = "low_light"
            self._last_reason = "Low light detected"
            self._publish_status("low_light", reason=self._last_reason)
            self._bad_posture_start = None
            self._good_posture_start = None
            with self._lock:
                preview_cb = self._preview_callback
                preview_active = self._preview_active
            if preview_cb is not None and preview_active:
                overlay = self._draw_posture_overlay(frame, None, False, "Low light detected", None)
                preview_cb(overlay, {"status": "low_light", "reason": "Low light detected"})
            return

        self._consecutive_dark_frames = 0

        landmarks = self._extract_landmarks(self._pose, frame)
        with self._lock:
            self._last_landmarks = landmarks
            preview_cb = self._preview_callback
            preview_active = self._preview_active
            calib_active = self._calib_active

        if landmarks is None:
            now = time.monotonic()
            self._missed_person_frames += 1
            # Debounce transient 1-2 frame detection drops so status doesn't flicker to no_person
            if not calib_active and self._missed_person_frames < 3 and self._last_landmarks is not None:
                if preview_cb is not None and preview_active:
                    overlay = self._draw_posture_overlay(
                        frame,
                        self._last_landmarks,
                        self._status == "good",
                        self._last_reason,
                        None,
                    )
                    preview_cb(overlay, {"status": self._status, "reason": self._last_reason})
                return

            self._flush_good_posture_duration(now, None)
            self._smoothed_metrics = None
            self._bad_streak_frames = 0
            self._status = "no_person"
            self._last_reason = "No person in frame"
            self._publish_status("no_person", reason=self._last_reason)
            self._bad_posture_start = None
            if calib_active and (now - self._calib_start_time) > (self._calib_duration + 3.0):
                with self._lock:
                    self._calib_active = False
                    self._calib_error = "No person detected during calibration."
                    self._calib_done_event.set()
            if preview_cb is not None and preview_active:
                overlay = self._draw_posture_overlay(frame, None, False, "No person in frame", None)
                preview_cb(overlay, {"status": "no_person", "reason": "No person in frame"})
            return

        self._missed_person_frames = 0
        now = time.monotonic()

        # Handle active non-blocking guided calibration inside monitor loop
        if calib_active:
            with self._lock:
                self._calib_samples.append((
                    landmarks.forward_angle,
                    landmarks.shoulder_tilt,
                    landmarks.head_scale,
                    landmarks.neck_height,
                ))
                elapsed = now - self._calib_start_time
                progress = min(1.0, elapsed / max(1.0, self._calib_duration))
                done = elapsed >= self._calib_duration
                samples_copy = list(self._calib_samples) if done else None

            if done and samples_copy:
                baseline = self._finalize_calibration(samples_copy)
                with self._lock:
                    self._calib_active = False
                    self._calib_result = baseline
                    self._calib_done_event.set()
                if preview_cb is not None and preview_active:
                    overlay = self._draw_posture_overlay(frame, landmarks, True, "Baseline Calibrated", baseline)
                    preview_cb(overlay, {"status": "good", "reason": "Baseline Calibrated", "baseline": baseline})
                return
            else:
                self._status = "calibrating"
                self._last_reason = f"Calibrating baseline ({int(progress * 100)}%)"
                self._bus.publish(EventType.POSTURE_CALIBRATED, progress=round(progress, 2), baseline=None)
                self._publish_status(
                    "calibrating",
                    forward_angle=landmarks.forward_angle,
                    shoulder_tilt=landmarks.shoulder_tilt,
                    distance_ratio=0.6,
                    distance_pct=100,
                    calibration_progress=round(progress, 2),
                    reason=self._last_reason,
                )
                if preview_cb is not None and preview_active:
                    overlay = self._draw_posture_overlay(frame, landmarks, True, self._last_reason, None)
                    preview_cb(overlay, {"status": "calibrating", "reason": self._last_reason})
                return

        baseline = self._get_effective_baseline(landmarks)
        threshold = self._config.get("posture", "alert_threshold_angle", default=15.0)

        # Temporal EMA smoothing + outlier clamping to eliminate single-frame MediaPipe/Haar jitter
        s_fwd, s_tilt, s_scale, s_neck = self._smooth_and_clamp_metrics(landmarks)

        raw_good, raw_diagnosis = diagnose_posture(
            forward_angle=s_fwd,
            shoulder_tilt=s_tilt,
            baseline_forward=baseline["forward_angle"],
            baseline_tilt=baseline["shoulder_tilt"],
            threshold=threshold,
            head_scale=s_scale,
            baseline_scale=baseline.get("head_scale"),
            scale_threshold_pct=0.22,
            neck_height=s_neck,
            baseline_neck=baseline.get("neck_height"),
            neck_drop_pct=0.22,
        )

        # Hysteresis: require 2 consecutive bad frames before flipping from good -> bad
        if raw_good:
            self._bad_streak_frames = 0
            posture_good = True
            diagnosis = "Good Posture"
        else:
            self._bad_streak_frames += 1
            if self._status == "good" and self._bad_streak_frames < 2:
                posture_good = True
                diagnosis = "Good Posture"
            else:
                posture_good = False
                diagnosis = raw_diagnosis

        # Compute quantitative screen proximity, cervical load & ML classifier confidence
        base_scale = max(0.01, float(baseline.get("head_scale") or s_scale or 0.1))
        scale_ratio = s_scale / base_scale
        distance_pct = max(40, min(250, int(round(scale_ratio * 100))))
        distance_ratio = round(max(0.15, min(1.0, 0.6 - max(0.0, scale_ratio - 1.0) * 1.3)), 2)
        neck_load_kg = compute_cervical_load_kg(s_fwd)

        ml_trained = bool(self._classifier and getattr(self._classifier, "is_trained", False))
        ml_confidence = 1.0
        if self._classifier is not None:
            try:
                _ml_ok, ml_confidence = self._classifier.predict(
                    forward_angle=landmarks.forward_angle,
                    shoulder_tilt=landmarks.shoulder_tilt,
                    head_scale=landmarks.head_scale,
                    threshold=threshold,
                    baseline_forward=baseline["forward_angle"],
                    baseline_tilt=baseline["shoulder_tilt"],
                )
            except Exception:
                ml_confidence = 1.0

        # Feed ocular FatigueMonitor on upper-face ROI when available
        self._sample_eye_fatigue(frame, landmarks, now)

        self._last_reason = diagnosis

        if preview_cb is not None and preview_active:
            with self._lock:
                ghost_on = self._show_ghost_baseline
            overlay = self._draw_posture_overlay(
                frame,
                landmarks,
                posture_good,
                diagnosis,
                baseline if ghost_on else None,
            )
            preview_cb(
                overlay,
                {
                    "status": "good" if posture_good else "bad",
                    "reason": diagnosis,
                    "forward_angle": round(s_fwd, 1),
                    "shoulder_tilt": round(s_tilt, 1),
                    "head_scale": s_scale,
                    "distance_ratio": distance_ratio,
                    "distance_pct": distance_pct,
                    "neck_load_kg": neck_load_kg,
                    "ml_trained": ml_trained,
                    "ml_confidence": ml_confidence,
                    "baseline": baseline,
                },
            )

        if posture_good:
            if self._bad_posture_start is not None:
                bad_duration = now - self._bad_posture_start
                self._db.log_posture_event(
                    "bad",
                    forward_angle=landmarks.forward_angle,
                    shoulder_tilt=landmarks.shoulder_tilt,
                    duration_seconds=round(bad_duration, 1),
                )
            self._bad_posture_start = None
            if self._good_posture_start is None:
                self._good_posture_start = now
            else:
                if (now - self._good_posture_start) >= 6.0:
                    # User corrected posture for >=6s: allow a fresh alert immediately on any new slouch episode
                    self._last_alert_time = 0.0
                if (now - self._good_posture_start) >= _GOOD_LOG_INTERVAL:
                    self._flush_good_posture_duration(now, landmarks)
                    self._good_posture_start = now

            self._status = "good"
            self._publish_status(
                "good",
                forward_angle=round(s_fwd, 1),
                shoulder_tilt=round(s_tilt, 1),
                distance_ratio=distance_ratio,
                distance_pct=distance_pct,
                neck_load_kg=neck_load_kg,
                ml_trained=ml_trained,
                ml_confidence=ml_confidence,
                reason=diagnosis,
            )
        else:
            self._flush_good_posture_duration(now, landmarks)
            if self._bad_posture_start is None:
                self._bad_posture_start = now

            bad_duration = now - self._bad_posture_start
            alert_duration = self._config.get("posture", "alert_duration", default=10.0)
            cooldown = self._config.get("posture", "cooldown", default=60.0)

            if (
                bad_duration >= alert_duration
                and (now - self._last_alert_time) >= cooldown
            ):
                self._last_alert_time = now
                self._db.log_posture_event(
                    "bad",
                    forward_angle=landmarks.forward_angle,
                    shoulder_tilt=landmarks.shoulder_tilt,
                    duration_seconds=round(bad_duration, 1),
                )
                self._bus.publish(
                    EventType.POSTURE_ALERT,
                    forward_angle=round(landmarks.forward_angle, 1),
                    shoulder_tilt=round(landmarks.shoulder_tilt, 1),
                    neck_load_kg=neck_load_kg,
                    duration=round(bad_duration, 1),
                    reason=diagnosis,
                )

            self._status = "bad"
            self._publish_status(
                "bad",
                forward_angle=round(s_fwd, 1),
                shoulder_tilt=round(s_tilt, 1),
                distance_ratio=distance_ratio,
                distance_pct=distance_pct,
                neck_load_kg=neck_load_kg,
                ml_trained=ml_trained,
                ml_confidence=ml_confidence,
                reason=diagnosis,
            )

    def _smooth_and_clamp_metrics(self, landmarks: PostureLandmarks) -> Tuple[float, float, float, float]:
        """Apply EMA smoothing and spike clamping to raw per-frame posture metrics."""
        fwd = max(0.0, min(65.0, float(landmarks.forward_angle)))
        tilt = max(0.0, min(45.0, float(landmarks.shoulder_tilt)))
        scale = max(0.015, min(0.45, float(landmarks.head_scale)))
        neck = max(0.02, min(0.75, float(landmarks.neck_height)))

        if self._smoothed_metrics is None:
            self._smoothed_metrics = {
                "forward_angle": fwd,
                "shoulder_tilt": tilt,
                "head_scale": scale,
                "neck_height": neck,
            }
            return fwd, tilt, scale, neck

        prev = self._smoothed_metrics
        # Reject extreme single-frame spikes (e.g. occluded shoulder jumping +30 deg in 1 frame)
        if abs(tilt - prev["shoulder_tilt"]) > 18.0:
            tilt = prev["shoulder_tilt"] + (6.0 if tilt > prev["shoulder_tilt"] else -6.0)
        if abs(fwd - prev["forward_angle"]) > 20.0:
            fwd = prev["forward_angle"] + (8.0 if fwd > prev["forward_angle"] else -8.0)
        if prev["head_scale"] > 0 and abs(scale - prev["head_scale"]) > prev["head_scale"] * 0.45:
            scale = prev["head_scale"] * (1.15 if scale > prev["head_scale"] else 0.85)

        alpha = 0.28
        prev["forward_angle"] = (1.0 - alpha) * prev["forward_angle"] + alpha * fwd
        prev["shoulder_tilt"] = (1.0 - alpha) * prev["shoulder_tilt"] + alpha * tilt
        prev["head_scale"] = (1.0 - alpha) * prev["head_scale"] + alpha * scale
        prev["neck_height"] = (1.0 - alpha) * prev["neck_height"] + alpha * neck
        return (
            prev["forward_angle"],
            prev["shoulder_tilt"],
            prev["head_scale"],
            prev["neck_height"],
        )

    def _sample_eye_fatigue(
        self,
        frame: np.ndarray,
        landmarks: PostureLandmarks,
        timestamp: float,
    ) -> None:
        """Estimate eye openness inside the upper-face ROI and feed FatigueMonitor."""
        with self._lock:
            fatigue = self._fatigue
        if fatigue is None or not getattr(fatigue, "is_running", False) or self._eye_cascade is None:
            return
        if landmarks.left_eye is None or landmarks.right_eye is None:
            return

        try:
            h, w = frame.shape[:2]
            ex = int(((landmarks.left_eye[0] + landmarks.right_eye[0]) * 0.5) * w)
            ey = int(((landmarks.left_eye[1] + landmarks.right_eye[1]) * 0.5) * h)
            roi_half_w = max(48, int(landmarks.head_scale * w * 0.65))
            roi_half_h = max(24, int(roi_half_w * 0.45))
            x0, x1 = max(0, ex - roi_half_w), min(w, ex + roi_half_w)
            y0, y1 = max(0, ey - roi_half_h), min(h, ey + roi_half_h)
            if x1 - x0 < 36 or y1 - y0 < 20:
                return

            roi_gray = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
            eyes = self._eye_cascade.detectMultiScale(roi_gray, scaleFactor=1.15, minNeighbors=3, minSize=(16, 12))
            # Open-eye polygon yields EAR ≈ 0.30; temporary closed/blink ROI yields EAR ≈ 0.14
            if len(eyes) >= 1:
                ear_offset = 0.15
            else:
                ear_offset = 0.07
            open_poly = [
                (0.0, 0.0), (0.25, ear_offset), (0.75, ear_offset),
                (1.0, 0.0), (0.75, -ear_offset), (0.25, -ear_offset),
            ]
            fatigue.process_eye_landmarks(open_poly, open_poly, timestamp=timestamp)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Helpers & Computer Vision Drawing
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_from_haar(face_cascade: Any, frame: np.ndarray, w_frame: int, h_frame: int) -> Optional[PostureLandmarks]:
        """Extract upper-body ergonomic landmarks from OpenCV Haar face bounding box."""
        if face_cascade is None or frame is None:
            return None
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(50, 50))
            if len(faces) == 0:
                return None
            # Pick largest face in frame
            fx, fy, fw, fh = max(faces, key=lambda r: r[2] * r[3])
            nose = ((fx + fw * 0.5) / w_frame, (fy + fh * 0.55) / h_frame)
            left_eye = ((fx + fw * 0.38) / w_frame, (fy + fh * 0.40) / h_frame)
            right_eye = ((fx + fw * 0.62) / w_frame, (fy + fh * 0.40) / h_frame)
            left_ear = ((fx + fw * 0.15) / w_frame, (fy + fh * 0.45) / h_frame)
            right_ear = ((fx + fw * 0.85) / w_frame, (fy + fh * 0.45) / h_frame)
            left_shoulder = ((fx - fw * 0.3) / w_frame, (fy + fh * 1.5) / h_frame)
            right_shoulder = ((fx + fw * 1.3) / w_frame, (fy + fh * 1.5) / h_frame)
            return PostureLandmarks(
                nose=nose,
                ear=left_ear,
                shoulder=left_shoulder,
                left_shoulder=left_shoulder,
                right_shoulder=right_shoulder,
                left_ear=left_ear,
                right_ear=right_ear,
                left_eye=left_eye,
                right_eye=right_eye,
            )
        except Exception:
            return None

    @staticmethod
    def _extract_landmarks(
        detector_info: Any,
        frame: np.ndarray,
    ) -> Optional[PostureLandmarks]:
        """Run posture detector on *frame* with seamless per-frame Haar fallback."""
        if detector_info is None or frame is None:
            return None

        dtype = detector_info[0]
        detector = detector_info[1]
        fallback_cascade = detector_info[2] if len(detector_info) > 2 else None
        h_frame, w_frame = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        if dtype == "tasks":
            try:
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                results = detector.detect(mp_image)
                if results.pose_landmarks:
                    lm = results.pose_landmarks[0]
                    nose = (lm[0].x, lm[0].y)
                    left_eye = (lm[2].x, lm[2].y)
                    right_eye = (lm[5].x, lm[5].y)
                    left_ear = (lm[7].x, lm[7].y)
                    right_ear = (lm[8].x, lm[8].y)
                    left_shoulder = (lm[11].x, lm[11].y)
                    right_shoulder = (lm[12].x, lm[12].y)

                    l_vis = float(getattr(lm[11], "visibility", 1.0) or 0.0)
                    r_vis = float(getattr(lm[12], "visibility", 1.0) or 0.0)
                    # If both shoulders are occluded/off-frame on laptop close-up, fall back to Haar face geometry
                    if l_vis < _MIN_LANDMARK_VISIBILITY and r_vis < _MIN_LANDMARK_VISIBILITY:
                        haar_lm = PostureMonitor._extract_from_haar(fallback_cascade, frame, w_frame, h_frame)
                        if haar_lm is not None:
                            return haar_lm

                    # Use bilateral midpoints when both sides are visible to prevent head-turn false positives
                    e_l_vis = float(getattr(lm[7], "visibility", 1.0) or 0.0)
                    e_r_vis = float(getattr(lm[8], "visibility", 1.0) or 0.0)
                    if e_l_vis >= _MIN_LANDMARK_VISIBILITY and e_r_vis >= _MIN_LANDMARK_VISIBILITY and l_vis >= _MIN_LANDMARK_VISIBILITY and r_vis >= _MIN_LANDMARK_VISIBILITY:
                        ear = ((left_ear[0] + right_ear[0]) * 0.5, (left_ear[1] + right_ear[1]) * 0.5)
                        shoulder = ((left_shoulder[0] + right_shoulder[0]) * 0.5, (left_shoulder[1] + right_shoulder[1]) * 0.5)
                    else:
                        ear = left_ear if e_l_vis >= e_r_vis else right_ear
                        shoulder = left_shoulder if ear is left_ear else right_shoulder

                    # If one shoulder is far off-screen, keep shoulder line level rather than reporting bogus tilt
                    if min(l_vis, r_vis) < _MIN_LANDMARK_VISIBILITY or not (0.0 <= left_shoulder[1] <= 1.25 and 0.0 <= right_shoulder[1] <= 1.25):
                        avg_y = left_shoulder[1] if l_vis >= r_vis else right_shoulder[1]
                        left_shoulder = (left_shoulder[0], avg_y)
                        right_shoulder = (right_shoulder[0], avg_y)

                    return PostureLandmarks(
                        nose=nose,
                        ear=ear,
                        shoulder=shoulder,
                        left_shoulder=left_shoulder,
                        right_shoulder=right_shoulder,
                        left_ear=left_ear,
                        right_ear=right_ear,
                        left_eye=left_eye,
                        right_eye=right_eye,
                        all_landmarks=lm,
                    )
            except Exception as exc:
                logger.debug("MediaPipe Tasks detect error: %s", exc)
            # Fall back to OpenCV Haar face detector if shoulders/body cropped out
            return PostureMonitor._extract_from_haar(fallback_cascade, frame, w_frame, h_frame)

        elif dtype == "solutions":
            try:
                results = detector.process(rgb)
                if results.pose_landmarks is not None:
                    lm = results.pose_landmarks.landmark
                    nose = (lm[0].x, lm[0].y)
                    left_eye = (lm[2].x, lm[2].y)
                    right_eye = (lm[5].x, lm[5].y)
                    left_ear = (lm[7].x, lm[7].y)
                    right_ear = (lm[8].x, lm[8].y)
                    left_shoulder = (lm[11].x, lm[11].y)
                    right_shoulder = (lm[12].x, lm[12].y)

                    ear = left_ear if (lm[7].visibility or 0) >= (lm[8].visibility or 0) else right_ear
                    shoulder = left_shoulder if ear is left_ear else right_shoulder

                    return PostureLandmarks(
                        nose=nose,
                        ear=ear,
                        shoulder=shoulder,
                        left_shoulder=left_shoulder,
                        right_shoulder=right_shoulder,
                        left_ear=left_ear,
                        right_ear=right_ear,
                        left_eye=left_eye,
                        right_eye=right_eye,
                        all_landmarks=lm,
                    )
            except Exception:
                pass
            return PostureMonitor._extract_from_haar(fallback_cascade, frame, w_frame, h_frame)

        elif dtype == "cascade":
            return PostureMonitor._extract_from_haar(detector, frame, w_frame, h_frame)

        return None

    @staticmethod
    def _draw_posture_overlay(
        frame: np.ndarray,
        landmarks: Optional[PostureLandmarks],
        is_good: bool,
        diagnosis: str,
        baseline: Optional[Dict[str, float]] = None,
    ) -> np.ndarray:
        """Draw crisp vector wireframe skeleton overlay without redundant text banners."""
        h, w = frame.shape[:2]
        canvas = frame.copy()

        # Subtle refined palette in BGR: Emerald (#10B981) or Amber/Coral (#F59E0B / #EF4444)
        COLOR_GOOD = (129, 185, 16)    # Emerald BGR
        COLOR_BAD = (11, 158, 245) if "Close" in diagnosis else (68, 68, 239)
        COLOR_WHITE = (248, 250, 252)
        COLOR_SKY = (248, 189, 56)     # Sky #38BDF8 in BGR

        status_color = COLOR_GOOD if is_good else COLOR_BAD

        if landmarks is not None:
            pt_nose = (int(landmarks.nose[0] * w), int(landmarks.nose[1] * h))
            pt_l_sh = (int(landmarks.left_shoulder[0] * w), int(landmarks.left_shoulder[1] * h))
            pt_r_sh = (int(landmarks.right_shoulder[0] * w), int(landmarks.right_shoulder[1] * h))
            pt_l_ear = (int(landmarks.left_ear[0] * w), int(landmarks.left_ear[1] * h))
            pt_r_ear = (int(landmarks.right_ear[0] * w), int(landmarks.right_ear[1] * h))
            mid_sh = (int((pt_l_sh[0] + pt_r_sh[0]) / 2), int((pt_l_sh[1] + pt_r_sh[1]) / 2))

            # Clean vector lines (shoulder bar, cervical axis, interaural guide)
            cv2.line(canvas, pt_l_sh, pt_r_sh, status_color, 2, cv2.LINE_AA)
            cv2.line(canvas, mid_sh, pt_nose, COLOR_SKY if is_good else status_color, 2, cv2.LINE_AA)
            cv2.line(canvas, pt_l_ear, pt_r_ear, status_color, 1, cv2.LINE_AA)

            # Precision joint rings
            for pt in [pt_nose, pt_l_sh, pt_r_sh, pt_l_ear, pt_r_ear]:
                cv2.circle(canvas, pt, 6, status_color, -1, cv2.LINE_AA)
                cv2.circle(canvas, pt, 2, COLOR_WHITE, -1, cv2.LINE_AA)

            # Subtle focus reticle ring
            face_rad = int(landmarks.head_scale * w * 0.85)
            if face_rad > 18:
                cv2.circle(canvas, pt_nose, face_rad, status_color, 1, cv2.LINE_AA)

            # Optional Ghost Baseline Overlay (Cyan reference alignment guides)
            if baseline is not None:
                ghost_neck_px = int(float(baseline.get("neck_height", landmarks.neck_height)) * h)
                ghost_nose = (mid_sh[0], max(24, mid_sh[1] - ghost_neck_px))
                ghost_rad = max(18, int(float(baseline.get("head_scale", landmarks.head_scale)) * w * 0.85))
                ghost_l_sh = (pt_l_sh[0], mid_sh[1])
                ghost_r_sh = (pt_r_sh[0], mid_sh[1])
                cv2.line(canvas, ghost_l_sh, ghost_r_sh, COLOR_SKY, 1, cv2.LINE_AA)
                cv2.line(canvas, mid_sh, ghost_nose, COLOR_SKY, 1, cv2.LINE_AA)
                cv2.circle(canvas, ghost_nose, ghost_rad, COLOR_SKY, 1, cv2.LINE_AA)
        else:
            # Minimal framing corner brackets when awaiting person
            m, b = 36, 26
            col = COLOR_SKY
            for x0, y0, sx, sy in [(m, m + 50, 1, 1), (w - m, m + 50, -1, 1), (m, h - m - 50, 1, -1), (w - m, h - m - 50, -1, -1)]:
                cv2.line(canvas, (x0, y0), (x0 + sx * b, y0), col, 2, cv2.LINE_AA)
                cv2.line(canvas, (x0, y0), (x0, y0 + sy * b), col, 2, cv2.LINE_AA)

        return canvas

    @staticmethod
    def _is_low_light(frame: np.ndarray) -> bool:
        """Return ``True`` if the frame's mean brightness is below the threshold."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return float(np.mean(gray)) < _LOW_LIGHT_THRESHOLD

    def _publish_status(self, status: str, **extra: Any) -> None:
        """Publish a ``POSTURE_STATUS`` event."""
        extra.setdefault("aligned", status == "good")
        self._bus.publish(EventType.POSTURE_STATUS, status=status, **extra)

    def _release_resources(self) -> None:
        """Release the webcam and MediaPipe resources immediately."""
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        if self._pose is not None:
            try:
                detector = self._pose[1]
                if hasattr(detector, "close"):
                    detector.close()
            except Exception:
                pass
            self._pose = None
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass
        logger.info("Posture camera and resources released.")
