"""Multi-Armed Bandit for Adaptive Reminder Scheduling and Tone Selection.

Uses Epsilon-Greedy reinforcement learning to identify the optimal reminder
cadence and communication tone for maximum user compliance.
"""

from __future__ import annotations

import json
import logging
import random
from pathlib import Path
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)

ARMS: List[Tuple[int, str]] = [
    (15, "gentle"),
    (20, "gentle"),
    (20, "direct"),
    (25, "gentle"),
    (25, "playful"),
    (30, "direct"),
]


class AdaptiveReminderBandit:
    """Epsilon-greedy bandit optimizing reminder interval and tone."""

    def __init__(
        self,
        epsilon: float = 0.1,
        state_file: Optional[Path] = None,
    ) -> None:
        self.epsilon = epsilon
        self.state_file = state_file or Path("models/bandit_state.json")
        self.counts = [0] * len(ARMS)
        self.values = [0.0] * len(ARMS)
        self._load()

    def _load(self) -> None:
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text(encoding="utf-8"))
                self.counts = data.get("counts", self.counts)
                self.values = data.get("values", self.values)
                logger.debug("Loaded bandit state: %s", self.values)
            except Exception as exc:
                logger.warning("Could not load bandit state: %s", exc)

    def _save(self) -> None:
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(
                json.dumps({"counts": self.counts, "values": self.values}, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning("Could not save bandit state: %s", exc)

    def select_arm(self) -> Tuple[int, int, str]:
        """Select an arm via epsilon-greedy strategy.

        Returns:
            Tuple of (arm_index, interval_minutes, tone).
        """
        if random.random() < self.epsilon:
            # Exploration
            idx = random.randrange(len(ARMS))
            reason = "Exploration (random test)"
        else:
            # Exploitation (choose highest estimated reward)
            max_val = max(self.values)
            best_arms = [i for i, v in enumerate(self.values) if v == max_val]
            idx = random.choice(best_arms)
            reason = f"Exploitation (highest compliance rate {max_val:.2f})"

        interval, tone = ARMS[idx]
        logger.debug("Bandit selected arm %d (%d min, %s) via %s", idx, interval, tone, reason)
        return idx, interval, tone

    def update(self, arm_idx: int, reward: float) -> None:
        """Update Q-value of arm_idx using incremental sample-average formula."""
        if 0 <= arm_idx < len(ARMS):
            self.counts[arm_idx] += 1
            n = self.counts[arm_idx]
            old_val = self.values[arm_idx]
            self.values[arm_idx] = old_val + (1.0 / n) * (reward - old_val)
            self._save()
            logger.info("Updated arm %d with reward %.2f -> new value: %.2f", arm_idx, reward, self.values[arm_idx])

    def explain_current_choice(self, arm_idx: int) -> str:
        """Return human-readable explanation of why this reminder cadence was chosen."""
        interval, tone = ARMS[arm_idx]
        val = self.values[arm_idx]
        cnt = self.counts[arm_idx]
        return (
            f"Chosen interval: {interval} min with '{tone}' tone. "
            f"Historical compliance score: {val:.2f} based on {cnt} prior interactions."
        )
