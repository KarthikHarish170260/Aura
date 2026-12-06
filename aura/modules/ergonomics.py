"""Ergonomic Report Card combining self-assessment and measured posture telemetry.

Produces a holistic workstation evaluation grade (A+ through F) based on OSHA
computer workstation ergonomic guidelines.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus
from aura.core.health import ComponentHealth, HealthState
from aura.core.plugin import PluginBase

logger = logging.getLogger(__name__)


class ErgonomicReportCard(PluginBase):
    """Calculates comprehensive ergonomic grade from sensor data and self-assessments."""

    name = "ErgonomicReportCard"
    description = "OSHA-aligned ergonomic workstation report card and scoring"
    feature_flag = ""

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        **kwargs: Any,
    ) -> None:
        super().__init__(config, event_bus, **kwargs)
        self._db = db

    def perform_health_check(self) -> ComponentHealth:
        return ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Ready")

    def _start(self) -> None:
        logger.info("ErgonomicReportCard initialized.")

    def _stop(self) -> None:
        pass

    def evaluate_workstation(
        self,
        chair_height_ok: bool = True,
        feet_flat_on_floor: bool = True,
        monitor_eye_level: bool = True,
        elbows_at_90_deg: bool = True,
    ) -> Dict[str, Any]:
        """Combine user self-assessment responses with real measured posture data."""
        breakdown = self._db.get_wellness_breakdown()
        has_posture = (
            breakdown.get("posture", {}).get("good_seconds", 0) > 0
            or breakdown.get("posture", {}).get("bad_seconds", 0) > 0
        )
        sensor_score = float(breakdown.get("total_score", 100.0)) if has_posture else 100.0

        # Self-assessment checklist (max 40 points)
        checklist_points = sum([
            10 if chair_height_ok else 0,
            10 if feet_flat_on_floor else 0,
            10 if monitor_eye_level else 0,
            10 if elbows_at_90_deg else 0,
        ])

        # Combined composite score (60% measured sensors, 40% workstation physical setup)
        composite = (sensor_score * 0.6) + (checklist_points)
        composite = max(0.0, min(100.0, composite))

        # Letter grade
        if composite >= 93:
            grade = "A+"
        elif composite >= 85:
            grade = "A"
        elif composite >= 75:
            grade = "B"
        elif composite >= 65:
            grade = "C"
        else:
            grade = "Needs Improvement"

        recommendations = []
        if not monitor_eye_level:
            recommendations.append("Elevate your primary monitor so the top third is at eye level.")
        if not feet_flat_on_floor:
            recommendations.append("Use a footrest to support your lower limbs and align your pelvis.")
        if not elbows_at_90_deg:
            recommendations.append("Adjust your chair armrests to support your elbows at approximately 90°.")

        return {
            "grade": grade,
            "composite_score": round(composite, 1),
            "sensor_score": round(sensor_score, 1),
            "workstation_score": checklist_points,
            "recommendations": recommendations,
        }
