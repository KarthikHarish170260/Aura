"""Unit tests for Tier 3 modules: Stretch Coaching, LLM Coach, Ergonomic Report Card."""

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus
from aura.modules.stretch import GuidedStretchManager
from aura.modules.llm_coach import LLMCoach
from aura.modules.ergonomics import ErgonomicReportCard


def test_guided_stretch_manager():
    """Verify GuidedStretchManager evaluates stretch posture stages."""
    cfg = AuraConfig()
    bus = EventBus()
    stretch = GuidedStretchManager(cfg, bus)
    stretch.safe_start()

    res = stretch.evaluate_stretch_pose(forward_angle=5.0, shoulder_tilt=12.0)
    assert res["stage"] == 0
    assert "instruction" in res
    assert res["good_form"] is True
    stretch.safe_stop()


def test_llm_coach_rule_fallback(tmp_path):
    """Verify LLMCoach returns topic-aware, database-grounded advice when offline."""
    db = DatabaseManager(tmp_path / "coach.db")
    db.log_water(3)
    cfg = AuraConfig(str(tmp_path))
    bus = EventBus()
    coach = LLMCoach(cfg, bus, db=db)
    coach.safe_start()

    chair_advice = coach.get_advice("How should I position my chair and monitor?")
    assert "display" in chair_advice.lower() or "90" in chair_advice

    water_advice = coach.get_advice("How is my water intake today?")
    assert "3/" in water_advice

    neck_advice = coach.get_advice("Why does my neck feel strained?")
    assert "12–18 kg" in neck_advice or "load" in neck_advice.lower()
    coach.safe_stop()


def test_ergonomic_report_card(tmp_path):
    """Verify ErgonomicReportCard scores workstation setup."""
    db = DatabaseManager(tmp_path / "ergo.db")
    cfg = AuraConfig()
    bus = EventBus()
    card = ErgonomicReportCard(cfg, bus, db)
    card.safe_start()

    res = card.evaluate_workstation(
        chair_height_ok=True,
        feet_flat_on_floor=True,
        monitor_eye_level=True,
        elbows_at_90_deg=True,
    )
    assert res["grade"] in ("A+", "A", "B", "C")
    assert res["composite_score"] >= 80.0
    card.safe_stop()


def test_copilot_strict_json_contract_and_privacy_guard(tmp_path):
    """Verify Aura Copilot JSON schema, TTS sanitization, Vosk ASR resilience, and GDPR confirmation."""
    from aura.modules.llm_coach import (
        AURA_COPILOT_SYSTEM_PROMPT,
        sanitize_for_tts,
        validate_copilot_payload,
    )

    assert "# ROLE & IDENTITY" in AURA_COPILOT_SYSTEM_PROMPT
    assert "# STRICT JSON OUTPUT" in AURA_COPILOT_SYSTEM_PROMPT

    # TTS sanitizer strips Markdown, bullets, code fences, and filler
    cleaned = sanitize_for_tts("Sure! **Sit tall** and avoid `#slouching`:\n- Keep eyes level")
    assert "**" not in cleaned and "`" not in cleaned and "#" not in cleaned
    assert not cleaned.lower().startswith("sure")

    db = DatabaseManager(tmp_path / "copilot.db")
    cfg = AuraConfig(str(tmp_path))
    bus = EventBus()
    coach = LLMCoach(cfg, bus, db=db)

    # 1. Privacy offline refusal on live internet queries
    weather = coach.process_copilot_turn("What is the weather outside today?")
    assert weather["intent"] == "knowledge"
    assert weather["orb_state"] == "amber"
    assert weather["command"]["name"] == "none"
    assert "offline" in weather["spoken_response"].lower()

    # 2. Vosk ASR phonetic error resilience ("post your" -> posture, "high dration" -> hydration)
    vosk_nav = coach.process_copilot_turn("open high dration")
    assert vosk_nav["command"] == {"name": "navigate_scene", "parameters": {"scene": "hydration"}}

    vosk_pos = coach.process_copilot_turn("check my post your")
    assert vosk_pos["command"] == {"name": "posture_action", "parameters": {"action": "check_status"}}

    # 3. Polymathic offline math & CS knowledge
    cs_ans = coach.process_copilot_turn("Explain binary search")
    assert cs_ans["command"]["name"] == "none"
    assert "log n" in cs_ans["spoken_response"].lower()

    math_ans = coach.process_copilot_turn("What is 15 times 12")
    assert "180" in math_ans["spoken_response"]

    # 4. Destructive GDPR erase ALWAYS forces requires_confirmation=True and red orb
    gdpr = validate_copilot_payload({
        "intent": "action",
        "orb_state": "cyan",
        "spoken_response": "Deleting data.",
        "command": {"name": "gdpr_erase_data", "parameters": {}},
        "requires_confirmation": False,
    })
    assert gdpr["requires_confirmation"] is True
    assert gdpr["orb_state"] == "red"
