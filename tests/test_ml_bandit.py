"""Unit tests for Multi-Armed Bandit adaptive scheduling."""

from pathlib import Path
from aura.ml.bandit import AdaptiveReminderBandit, ARMS


def test_bandit_arm_selection(tmp_path):
    """Verify bandit selects valid arm within bounds."""
    state_file = tmp_path / "bandit.json"
    bandit = AdaptiveReminderBandit(epsilon=0.0, state_file=state_file)

    arm_idx, interval, tone = bandit.select_arm()
    assert 0 <= arm_idx < len(ARMS)
    assert interval in (15, 20, 25, 30)
    assert tone in ("gentle", "direct", "playful")


def test_bandit_learning_update(tmp_path):
    """Verify arm Q-value updates incrementally on observed reward."""
    state_file = tmp_path / "bandit.json"
    bandit = AdaptiveReminderBandit(epsilon=0.0, state_file=state_file)

    # Initial value 0.0
    assert bandit.values[0] == 0.0

    # Reward of +1.0
    bandit.update(arm_idx=0, reward=1.0)
    assert bandit.counts[0] == 1
    assert bandit.values[0] == 1.0

    # Second reward of 0.0 -> average should be 0.5
    bandit.update(arm_idx=0, reward=0.0)
    assert bandit.counts[0] == 2
    assert bandit.values[0] == 0.5


def test_bandit_explanation(tmp_path):
    """Verify explainable audit string contains interval and historical compliance."""
    state_file = tmp_path / "bandit.json"
    bandit = AdaptiveReminderBandit(state_file=state_file)
    explanation = bandit.explain_current_choice(0)
    assert "Chosen interval:" in explanation
    assert "compliance score:" in explanation
