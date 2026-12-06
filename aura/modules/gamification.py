"""Gamification module managing streaks, achievements, and challenges in Aura.

Provides tasteful, non-intrusive motivational feedback displayed in the 3D Trophy Shelf.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import Event, EventBus, EventType
from aura.core.health import ComponentHealth, HealthState
from aura.core.plugin import PluginBase

logger = logging.getLogger(__name__)


class GamificationManager(PluginBase):
    """Tracks wellness streaks, evaluates achievements, and unlocks 3D trophies."""

    name = "GamificationManager"
    description = "Streaks, levels, and achievement unlocks for the 3D trophy shelf"
    feature_flag = "gamification.enabled"

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        **kwargs: Any,
    ) -> None:
        super().__init__(config, event_bus, **kwargs)
        self._db = db

        # Subscribe to wellness milestone events
        self._bus.subscribe(EventType.HYDRATION_LOGGED, self._on_hydration)
        self._bus.subscribe(EventType.BREAK_TAKEN, self._on_break_taken)
        self._bus.subscribe(EventType.POSTURE_STATUS, self._on_posture_status)

    def perform_health_check(self) -> ComponentHealth:
        return ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Ready")

    def _start(self) -> None:
        # Check and update daily streak
        streak = self._db.update_streak("wellness")
        self._bus.publish(EventType.STREAK_UPDATED, streak=streak)
        logger.info("GamificationManager started. Current streak: %d days.", streak)

    def _stop(self) -> None:
        logger.info("GamificationManager stopped.")

    def _on_hydration(self, event: Event) -> None:
        total = int(event.data.get("today_total", 0))
        goal = int(event.data.get("goal", 8))
        if total >= goal:
            unlocked = self._db.unlock_achievement(
                key="hydro_champ",
                title="Hydro Champion",
                description="Achieved your complete daily hydration target of 8 glasses.",
                icon="💧",
            )
            if unlocked:
                self._bus.publish(
                    EventType.ACHIEVEMENT_UNLOCKED,
                    key="hydro_champ",
                    title="Hydro Champion",
                )
                logger.info("Achievement unlocked: Hydro Champion")

    def _on_break_taken(self, event: Event) -> None:
        summary = self._db.get_today_summary()
        breaks = summary.get("breaks_taken", 0)
        if breaks >= 4:
            unlocked = self._db.unlock_achievement(
                key="vision_guardian",
                title="Vision Defender",
                description="Completed 4 scheduled 20-20-20 screen breaks.",
                icon="👁️",
            )
            if unlocked:
                self._bus.publish(
                    EventType.ACHIEVEMENT_UNLOCKED,
                    key="vision_guardian",
                    title="Vision Defender",
                )
                logger.info("Achievement unlocked: Vision Defender")

    def _on_posture_status(self, event: Event) -> None:
        pass
