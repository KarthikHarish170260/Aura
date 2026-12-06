"""Eye-strain, blink rate, and fatigue detection module for Aura.

Uses facial landmarks to calculate Eye Aspect Ratio (EAR), detect prolonged stare,
and alert on drowsiness (PERCLOS).
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict, Optional

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus, EventType
from aura.core.health import ComponentHealth, HealthState
from aura.core.plugin import PluginBase
from aura.ml.ear_fatigue import FatigueDetector

logger = logging.getLogger(__name__)


class FatigueMonitor(PluginBase):
    """Monitors ocular fatigue and drowsiness in real time."""

    name = "FatigueMonitor"
    description = "Eye-strain and drowsiness detector using EAR and PERCLOS"
    feature_flag = "fatigue.enabled"

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        **kwargs: Any,
    ) -> None:
        super().__init__(config, event_bus, **kwargs)
        self._db = db
        blink_thresh = float(self._config.get("fatigue", "blink_threshold", default=0.21))
        perclos_thresh = float(self._config.get("fatigue", "perclos_threshold", default=0.15))
        self._detector = FatigueDetector(blink_threshold=blink_thresh, perclos_threshold=perclos_thresh)
        self._last_alert_time = 0.0
        self._alert_cooldown = 120.0

    def perform_health_check(self) -> ComponentHealth:
        return ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Ready")

    def _start(self) -> None:
        logger.info("FatigueMonitor started.")

    def _stop(self) -> None:
        logger.info("FatigueMonitor stopped.")

    def process_eye_landmarks(
        self,
        left_eye: list,
        right_eye: list,
        timestamp: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Process eye landmarks from a camera frame and evaluate fatigue metrics."""
        if not self.is_running:
            return {}

        now = timestamp or time.monotonic()
        res = self._detector.process_frame(left_eye, right_eye, now)

        self._bus.publish(
            EventType.FATIGUE_STATUS,
            ear=res["ear"],
            perclos=res["perclos"],
            total_blinks=res["total_blinks"],
            drowsy=res["drowsy"],
            prolonged_stare=res["prolonged_stare"],
        )

        # Trigger alert if prolonged stare or drowsiness detected
        if (res["prolonged_stare"] or res["drowsy"]) and (now - self._last_alert_time) > self._alert_cooldown:
            self._last_alert_time = now
            reason = "High Drowsiness (PERCLOS > 15%)" if res["drowsy"] else "Prolonged Screen Stare (>15s without blink)"
            self._db.log_fatigue_event(
                event_type="alert",
                ear_value=res["ear"],
                perclos_value=res["perclos"],
                duration_seconds=res["stare_duration"],
            )
            self._bus.publish(
                EventType.FATIGUE_ALERT,
                reason=reason,
                ear=res["ear"],
                perclos=res["perclos"],
            )
            logger.info("Fatigue alert published: %s", reason)

        return res
