"""Integration tests for Tier 2 modules: Fatigue, Context, Adaptive, Insights, Gamification."""

from pathlib import Path
from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus, EventType
from aura.modules.fatigue import FatigueMonitor
from aura.modules.context import ContextManager
from aura.modules.adaptive import AdaptiveScheduler
from aura.modules.insights import InsightsEngine
from aura.modules.gamification import GamificationManager


def test_fatigue_monitor_lifecycle_and_events(tmp_path):
    """Verify FatigueMonitor publishes status and alerts."""
    db = DatabaseManager(tmp_path / "fatigue.db")
    cfg = AuraConfig()
    bus = EventBus()

    monitor = FatigueMonitor(cfg, bus, db)
    assert monitor.safe_start() is True

    received_events = []
    bus.subscribe(EventType.FATIGUE_STATUS, lambda e: received_events.append(e))

    open_eye = [(0.0, 0.0), (2.0, 2.0), (4.0, 2.0), (6.0, 0.0), (4.0, -2.0), (2.0, -2.0)]
    monitor.process_eye_landmarks(open_eye, open_eye)

    import time
    time.sleep(0.1)
    assert len(received_events) >= 1
    monitor.safe_stop()


def test_context_manager_lifecycle(tmp_path):
    """Verify ContextManager starts and stops without crashing."""
    cfg = AuraConfig()
    bus = EventBus()
    ctx = ContextManager(cfg, bus)
    assert ctx.safe_start() is True
    assert ctx.is_dnd_active is False
    ctx.safe_stop()


def test_adaptive_scheduler_recommendations(tmp_path):
    """Verify AdaptiveScheduler yields interval and explanation."""
    db = DatabaseManager(tmp_path / "adaptive.db")
    cfg = AuraConfig()
    bus = EventBus()
    scheduler = AdaptiveScheduler(cfg, bus, db)
    scheduler.safe_start()

    interval, tone, explanation = scheduler.get_next_recommendation()
    assert interval in (15, 20, 25, 30)
    assert len(explanation) > 0
    scheduler.safe_stop()


def test_insights_engine_coaching_and_pdf(tmp_path):
    """Verify InsightsEngine produces coaching cards and ReportLab PDF."""
    db = DatabaseManager(tmp_path / "insights.db")
    cfg = AuraConfig()
    bus = EventBus()
    insights = InsightsEngine(cfg, bus, db)
    insights.safe_start()

    cards = insights.get_coaching_cards()
    assert len(cards) >= 2

    pdf_file = tmp_path / "test_report.pdf"
    res = insights.export_weekly_pdf(destination=pdf_file)
    assert res.exists()
    assert res.stat().st_size > 1000
    insights.safe_stop()


def test_gamification_streaks_and_achievements(tmp_path):
    """Verify GamificationManager updates streaks and unlocks trophies."""
    db = DatabaseManager(tmp_path / "game.db")
    cfg = AuraConfig()
    bus = EventBus()
    game = GamificationManager(cfg, bus, db)
    game.safe_start()

    # Simulate 8 glasses of water logged
    bus.publish(EventType.HYDRATION_LOGGED, today_total=8, goal=8)

    import time
    time.sleep(0.1)
    achievements = db.get_achievements()
    assert any(a["key"] == "hydro_champ" for a in achievements)
    game.safe_stop()
