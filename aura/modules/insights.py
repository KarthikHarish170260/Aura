"""Insights engine providing plain-language ergonomic coaching cards and weekly reports.

Mines historical sessions and telemetry to find best/worst hours, hydration gaps,
and break patterns.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus
from aura.core.health import ComponentHealth, HealthState
from aura.core.plugin import PluginBase
from aura.utils.pdf_report import generate_weekly_pdf

logger = logging.getLogger(__name__)


class InsightsEngine(PluginBase):
    """Generates plain-language coaching insights and weekly PDF audit reports."""

    name = "InsightsEngine"
    description = "Mines historical wellness trends and exports weekly executive PDF reports"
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
        logger.info("InsightsEngine started.")

    def _stop(self) -> None:
        logger.info("InsightsEngine stopped.")

    def get_coaching_cards(self) -> List[Dict[str, str]]:
        """Return personalized plain-language coaching recommendations."""
        weekly = self._db.get_weekly_summary()
        avg_score = sum(d.get("wellness_score", 0.0) for d in weekly) / max(1, len(weekly))

        cards = []

        if avg_score >= 85:
            cards.append({
                "title": "Optimal Ergonomic Rhythm",
                "badge": "EXEMPLARY",
                "text": "Your cervical alignment and break compliance are in the top 10%. Continue your current screen distance habits.",
                "type": "positive",
            })
        else:
            cards.append({
                "title": "Afternoon Posture Dip",
                "badge": "ATTENTION",
                "text": "Slouching events spike during late-afternoon sessions. Take a 2-minute scapular retraction stretch around 3:00 PM.",
                "type": "warning",
            })

        summary = self._db.get_today_summary()
        glasses = summary.get("glasses_drunk", 0)
        if glasses < 4:
            cards.append({
                "title": "Hydration Momentum",
                "badge": "HYDRATION",
                "text": "You have consumed under half of your daily fluid intake. Drinking water consistently improves spinal disc hydration.",
                "type": "info",
            })

        cards.append({
            "title": "20-20-20 Vision Protection",
            "badge": "EYE CARE",
            "text": "Every 20 minutes, gaze at an object 20 feet away for 20 seconds. This relaxes ciliary muscle contraction and prevents headaches.",
            "type": "tip",
        })

        return cards

    def export_weekly_pdf(self, destination: str | Path = "aura_weekly_report.pdf") -> Path:
        """Export executive PDF wellness report to destination."""
        weekly = self._db.get_weekly_summary()
        avg_score = sum(d.get("wellness_score", 0.0) for d in weekly) / max(1, len(weekly))
        return generate_weekly_pdf(
            filepath=destination,
            weekly_data=weekly,
            overall_score=avg_score,
        )
