"""Unit tests for offline voice command parsing."""

from __future__ import annotations

import pytest

from aura.modules.voice import check_wake_word, parse_command


def test_parse_time_command() -> None:
    """Verify time requests map to speak_time."""
    assert parse_command("what time is it") == {"action": "speak_time"}
    assert parse_command("time") == {"action": "speak_time"}


def test_parse_date_command() -> None:
    """Verify date requests map to speak_date."""
    assert parse_command("what date is it") == {"action": "speak_date"}
    assert parse_command("date") == {"action": "speak_date"}


def test_parse_posture_commands() -> None:
    """Verify posture control commands."""
    assert parse_command("start posture monitoring")["action"] == "start_posture"
    assert parse_command("stop posture")["action"] == "stop_posture"


def test_parse_water_command() -> None:
    """Verify hydration intake commands."""
    assert parse_command("i drank water")["action"] == "log_water"
    assert parse_command("log water")["action"] == "log_water"
    assert parse_command("i drank")["action"] == "log_water"


def test_parse_break_command() -> None:
    """Verify break trigger commands."""
    assert parse_command("take a break")["action"] == "take_break"
    assert parse_command("break now")["action"] == "take_break"


def test_parse_reminder_with_minutes() -> None:
    """Verify natural language reminder interval extraction."""
    cmd = parse_command("set reminder in 15 minutes")
    assert cmd["action"] == "set_reminder"
    assert cmd["minutes"] == 15

    cmd_default = parse_command("set reminder")
    assert cmd_default["action"] == "set_reminder"
    assert cmd_default["minutes"] == 5


def test_parse_summary_and_dashboard() -> None:
    """Verify summary and navigation commands."""
    assert parse_command("show today's summary")["action"] == "show_summary"
    assert parse_command("open dashboard")["action"] == "open_dashboard"


def test_parse_help_and_quit() -> None:
    """Verify help and application exit commands."""
    assert parse_command("help")["action"] == "help"
    assert parse_command("quit")["action"] == "quit"
    assert parse_command("exit")["action"] == "quit"


def test_parse_unknown() -> None:
    """Verify unrecognized phrases return unknown action for polite fallback."""
    assert parse_command("play heavy metal music")["action"] == "unknown"
    assert parse_command("")["action"] == "unknown"


def test_check_wake_word_exact() -> None:
    """Verify standard 'aura' wake word detection."""
    matched, remainder = check_wake_word("aura")
    assert matched is True
    assert remainder == ""

    matched, remainder = check_wake_word("hey aura")
    assert matched is True
    assert remainder == ""


def test_check_wake_word_phonetic_variants() -> None:
    """Verify offline Vosk acoustic variations (ora, aurora, laura, or a) are caught."""
    for variant in ["ora", "aurora", "laura", "or a", "our a", "arra", "arrow", "hey ora"]:
        matched, remainder = check_wake_word(variant)
        assert matched is True, f"Failed to match phonetic variant: {variant}"
        assert remainder == ""


def test_check_wake_word_with_command_in_one_breath() -> None:
    """Verify single-utterance wake word + command extraction."""
    matched, remainder = check_wake_word("aura what time is it")
    assert matched is True
    assert remainder == "what time is it"
    assert parse_command(remainder)["action"] == "speak_time"

    matched, remainder = check_wake_word("hey aura take a break")
    assert matched is True
    assert remainder == "take a break"
    assert parse_command(remainder)["action"] == "take_break"

    matched, remainder = check_wake_word("ora i drank water")
    assert matched is True
    assert remainder == "i drank water"
    assert parse_command(remainder)["action"] == "log_water"


def test_check_wake_word_no_match() -> None:
    """Verify unrelated phrases do not trigger wake word."""
    matched, remainder = check_wake_word("good morning everyone")
    assert matched is False
    assert remainder == "good morning everyone"


def test_parse_camera_and_extra_commands() -> None:
    """Verify camera, dashboard phonetic variations, and greetings."""
    assert parse_command("open camera")["action"] == "open_camera"
    assert parse_command("open the camera")["action"] == "open_camera"
    assert parse_command("turn on the camera")["action"] == "open_camera"
    assert parse_command("show camera")["action"] == "open_camera"
    assert parse_command("close camera")["action"] == "close_camera"
    assert parse_command("close the camera")["action"] == "close_camera"
    assert parse_command("turn off the camera")["action"] == "close_camera"
    assert parse_command("stop the camera")["action"] == "close_camera"
    assert parse_command("hide the camera")["action"] == "close_camera"
    assert parse_command("can you open the camera")["action"] == "open_camera"
    assert parse_command("please close the camera")["action"] == "close_camera"
    assert parse_command("open dashwood")["action"] == "open_dashboard"
    assert parse_command("hello")["action"] == "greeting"
    assert parse_command("calibrate posture")["action"] == "calibrate"
    assert parse_command("cancel")["action"] == "cancel"
    assert parse_command("never mind")["action"] == "cancel"


def test_parse_full_app_navigation_and_theme() -> None:
    """Verify full-app voice control for navigation and themes."""
    assert parse_command("open analytics")["action"] == "open_analytics"
    assert parse_command("show charts")["action"] == "open_analytics"
    assert parse_command("stats")["action"] == "open_analytics"
    assert parse_command("open settings")["action"] == "open_settings"
    assert parse_command("preferences")["action"] == "open_settings"
    assert parse_command("dark mode") == {"action": "set_theme", "theme": "dark"}
    assert parse_command("light mode") == {"action": "set_theme", "theme": "light"}
    assert parse_command("switch to dark theme") == {"action": "set_theme", "theme": "dark"}
    assert parse_command("run in background")["action"] == "minimize_background"
    assert parse_command("minimize to tray")["action"] == "minimize_background"
    assert parse_command("restore window")["action"] == "restore_window"
    assert parse_command("bring to front")["action"] == "restore_window"
    assert parse_command("mini hud")["action"] == "toggle_mini_hud"
    assert parse_command("open hydration")["action"] == "open_hydration"
    assert parse_command("open breaks")["action"] == "open_breaks"
    assert parse_command("open stretch")["action"] == "open_stretch"
    assert parse_command("open trophies")["action"] == "open_trophies"
    assert parse_command("open posture")["action"] == "open_posture"
    assert parse_command("am i too close")["action"] == "check_proximity"
    assert parse_command("screen distance")["action"] == "check_proximity"
    assert parse_command("snooze water")["action"] == "snooze_water"
    assert parse_command("snooze break")["action"] == "snooze_break"


def test_parse_siri_health_queries_and_dialogue() -> None:
    """Verify Siri-like health status queries and chit-chat."""
    assert parse_command("how is my posture")["action"] == "query_posture"
    assert parse_command("am i slouching")["action"] == "query_posture"
    assert parse_command("how much water")["action"] == "query_hydration"
    assert parse_command("water status")["action"] == "query_hydration"
    assert parse_command("break status")["action"] == "query_breaks"
    assert parse_command("how many breaks")["action"] == "query_breaks"
    assert parse_command("give me a health tip")["action"] == "health_tip"
    assert parse_command("wellness advice")["action"] == "health_tip"
    assert parse_command("how are you")["action"] == "how_are_you"
    assert parse_command("who are you")["action"] == "identity"
    assert parse_command("who made you")["action"] == "creator"
    assert parse_command("who created you")["action"] == "creator"
    assert parse_command("hey siri")["action"] == "assistant_easter_egg"
    assert parse_command("see if i'm slouching")["action"] == "query_posture"
    assert parse_command("how is my back")["action"] == "query_posture"
    assert parse_command("how's my neck")["action"] == "query_posture"
    assert parse_command("finished my water")["action"] == "log_water"
    assert parse_command("i had a glass of water")["action"] == "log_water"
    assert parse_command("need a break")["action"] == "take_break"
    assert parse_command("thank you")["action"] == "appreciation"

    # Crucial test: Ensure words containing 'hi' like 'slouching' NEVER trigger greeting
    assert parse_command("slouching")["action"] == "query_posture"
    assert parse_command("am i slouching right now")["action"] == "query_posture"


def test_parse_advanced_wellness_and_stretch() -> None:
    """Verify guided stretch and score breakdown commands."""
    assert parse_command("start stretch")["action"] == "start_stretch"
    assert parse_command("desk stretch")["action"] == "start_stretch"
    assert parse_command("guide me through a stretch")["action"] == "start_stretch"
    assert parse_command("neck stretch")["action"] == "start_stretch"
    assert parse_command("score breakdown")["action"] == "score_breakdown"
    assert parse_command("detailed score")["action"] == "score_breakdown"
    assert parse_command("analyze my score")["action"] == "score_breakdown"


def test_parse_config_and_mute_voice() -> None:
    """Verify voice-driven sensitivity, water goal, and mute controls."""
    cmd_h = parse_command("set sensitivity to high")
    assert cmd_h["action"] == "set_sensitivity"
    assert cmd_h["level"] == "high"

    cmd_l = parse_command("low sensitivity")
    assert cmd_l["action"] == "set_sensitivity"
    assert cmd_l["level"] == "low"

    cmd_w = parse_command("set water goal to 10")
    assert cmd_w["action"] == "set_water_goal"
    assert cmd_w["goal"] == 10

    assert parse_command("mute voice") == {"action": "set_mute", "mute": True}
    assert parse_command("unmute voice") == {"action": "set_mute", "mute": False}


def test_voice_audio_energy_calculation() -> None:
    """Verify real-time audio RMS energy is calculated from incoming PCM buffer."""
    import numpy as np
    from aura.core.config import AuraConfig
    from aura.core.events import EventBus
    from aura.modules.voice import VoiceAssistant

    cfg = AuraConfig()
    bus = EventBus()
    va = VoiceAssistant(config=cfg, event_bus=bus)
    assert va.get_audio_energy() == 0.0

    # Simulate PCM audio chunk
    samples = (np.sin(np.linspace(0, 50, 4000)) * 8000).astype(np.int16)
    va._audio_callback(samples.tobytes(), 4000, None, None)
    energy = va.get_audio_energy()
    assert energy > 0.0


def test_voice_command_trigger_listen() -> None:
    """Verify that publishing VOICE_COMMAND with action='listen' triggers listening."""
    from aura.core.config import AuraConfig
    from aura.core.events import EventBus, EventType
    from aura.modules.voice import VoiceAssistant

    cfg = AuraConfig()
    bus = EventBus()
    va = VoiceAssistant(config=cfg, event_bus=bus)
    assert va._awaiting_command is False

    bus.publish(EventType.VOICE_COMMAND, action="listen")
    assert va._awaiting_command is True


def test_parse_focus_fatigue_and_coach_commands() -> None:
    """Verify advanced focus sprints, ocular fatigue, cervical load, and coach queries."""
    assert parse_command("start focus") == {"action": "start_focus", "minutes": 25}
    assert parse_command("50 minute deep work") == {"action": "start_focus", "minutes": 50}
    assert parse_command("stop focus") == {"action": "stop_focus"}
    assert parse_command("how are my eyes")["action"] == "query_eyes"
    assert parse_command("neck load")["action"] == "query_neck_load"
    coach_cmd = parse_command("ask coach how to adjust my laptop")
    assert coach_cmd["action"] == "ask_coach"
    assert "laptop" in coach_cmd["query"]


def test_parse_copilot_commands_and_vosk_phonetics() -> None:
    """Verify new Aura Copilot actions and Vosk phonetic normalization in parse_command."""
    assert parse_command("check my post your")["action"] == "query_posture"
    assert parse_command("open high dration")["action"] == "open_hydration"
    assert parse_command("toggle ghost baseline")["action"] == "toggle_ghost_baseline"
    assert parse_command("export pdf") == {"action": "export_report", "format": "pdf"}
    assert parse_command("enable dnd") == {"action": "set_dnd_override", "enabled": True}
    assert parse_command("disable dnd") == {"action": "set_dnd_override", "enabled": False}
    assert parse_command("toggle 2d fallback")["action"] == "toggle_2d_fallback"
    assert parse_command("ocular relax")["action"] == "ocular_relax"
    gdpr_cmd = parse_command("erase all my data")
    assert gdpr_cmd["action"] == "gdpr_erase_data"
    assert gdpr_cmd["requires_confirmation"] is True


def test_voice_copilot_confirmation_gate_for_gdpr_erase(tmp_path) -> None:
    """Verify gdpr_erase_data requires spoken confirmation before dispatching."""
    import time
    from aura.core.config import AuraConfig
    from aura.core.events import EventBus, EventType
    from aura.modules.voice import VoiceAssistant

    cfg = AuraConfig(str(tmp_path))
    cfg.set("voice", "tts_enabled", False)
    bus = EventBus()
    va = VoiceAssistant(config=cfg, event_bus=bus)

    dispatched = []
    orb_states = []
    bus.subscribe(EventType.VOICE_COMMAND, lambda e: dispatched.append(e.data))
    bus.subscribe(EventType.ORB_STATE, lambda e: orb_states.append(e.data.get("orb_state")))

    # Step 1: Destructive request sets red orb & pending confirmation without firing erase
    va._handle_command("erase all my data")
    time.sleep(0.05)
    assert va._pending_confirmation is not None
    assert not any(d.get("action") == "gdpr_erase_data" for d in dispatched)
    assert "red" in orb_states

    # Step 2: Saying 'cancel' aborts cleanly
    va._handle_command("cancel")
    time.sleep(0.05)
    assert va._pending_confirmation is None
    assert not any(d.get("action") == "gdpr_erase_data" for d in dispatched)

    # Step 3: Trigger again and explicitly confirm
    va._handle_command("gdpr erase data")
    assert va._pending_confirmation is not None
    va._handle_command("confirm erase")
    time.sleep(0.05)
    assert va._pending_confirmation is None
    assert any(d.get("action") == "gdpr_erase_data" and d.get("confirmed") is True for d in dispatched)

