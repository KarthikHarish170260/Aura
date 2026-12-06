"""Adaptive reminder module learning personalized timing and tone using Multi-Armed Bandits.

Adjusts notification cadence dynamically and logs explainable rationales.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Tuple

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import Event, EventBus, EventType
from aura.core.health import ComponentHealth, HealthState
from aura.core.plugin import PluginBase
from aura.ml.bandit import AdaptiveReminderBandit

logger = logging.getLogger(__name__)


class AdaptiveScheduler(PluginBase):
    """Dynamically personalizes reminder intervals and communication tone."""

    name = "AdaptiveScheduler"
    description = "Reinforcement learning-driven adaptive reminder cadence and tone"
    feature_flag = "adaptive.enabled"

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        **kwargs: Any,
    ) -> None:
        super().__init__(config, event_bus, **kwargs)
        self._db = db
        eps = float(self._config.get("adaptive", "exploration_rate", default=0.1))
        self._bandit = AdaptiveReminderBandit(epsilon=eps)
        self._current_arm: int = 1  # (20m, gentle)

        # Listen to compliance events
        self._bus.subscribe(EventType.BREAK_TAKEN, self._on_break_taken)
        self._bus.subscribe(EventType.BREAK_SKIPPED, self._on_break_skipped)
        self._bus.subscribe(EventType.HYDRATION_LOGGED, self._on_water_logged)

    def perform_health_check(self) -> ComponentHealth:
        return ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Ready")

    def _start(self) -> None:
        logger.info("AdaptiveScheduler started.")

    def _stop(self) -> None:
        logger.info("AdaptiveScheduler stopped.")

    def get_next_recommendation(self) -> Tuple[int, str, str]:
        """Query bandit for next reminder interval and tone.

        Returns:
            Tuple of (interval_minutes, tone, explainable_reason).
        """
        arm_idx, interval, tone = self._bandit.select_arm()
        self._current_arm = arm_idx
        explanation = self._bandit.explain_current_choice(arm_idx)
        self._db.log_adaptive(
            action_chosen=f"{interval}m_{tone}",
            reward=0.0,
            tone=tone,
            context=explanation,
        )
        return interval, tone, explanation

    def _on_break_taken(self, event: Event) -> None:
        # Prompt compliance rewarded with +1.0
        self._bandit.update(self._current_arm, reward=1.0)

    def _on_break_skipped(self, event: Event) -> None:
        # Skipped break receives penalty of -0.5
        self._bandit.update(self._current_arm, reward=-0.5)

    def _on_water_logged(self, event: Event) -> None:
        # Prompt water logging rewarded with +1.0
        self._bandit.update(self._current_arm, reward=1.0)
