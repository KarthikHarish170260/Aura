"""Unit tests for Apple Siri-style skills, spoken numbers, fuzzy matching, and Whisper ASR."""

from __future__ import annotations

import numpy as np

from aura.modules.siri_skills import (
    SiriSkillController,
    fuzzy_match_command,
    spoken_words_to_numbers,
    try_siri_math,
    try_unit_conversion,
)
from aura.modules.voice import parse_command
from aura.modules.whisper_asr import WhisperTranscriber, clean_whisper_text


def test_spoken_words_to_numbers_accuracy() -> None:
    assert spoken_words_to_numbers("set a timer for five minutes") == "set a timer for 5 minutes"
    assert spoken_words_to_numbers("log two hundred fifty ml of water") == "log 250 ml of water"
    assert spoken_words_to_numbers("twenty five times four") == "25 times 4"
    assert spoken_words_to_numbers("twenty twenty twenty") == "20 20 20"


def test_siri_unit_conversions_and_math() -> None:
    c1 = try_unit_conversion("convert 70 kg to pounds")
    assert c1 is not None and "154.32" in c1
    c2 = try_unit_conversion("100 fahrenheit in celsius")
    assert c2 is not None and "37.78" in c2
    c3 = try_unit_conversion("5 miles to km")
    assert c3 is not None and "8.05" in c3

    m1 = try_siri_math("what is 18 percent of 450")
    assert m1 == "18 percent of 450 is 81."
    m2 = try_siri_math("square root of 144")
    assert m2 == "The square root of 144 is 12."
    m3 = try_siri_math("what is twenty five times four")
    assert m3 == "The answer is 100."


def test_parse_siri_commands_and_fuzzy_recovery() -> None:
    assert parse_command("set a timer for five minutes") == {"action": "set_timer", "seconds": 300}
    assert parse_command("30 second timer") == {"action": "set_timer", "seconds": 30}
    assert parse_command("cancel timer") == {"action": "cancel_timer"}
    assert parse_command("how much time is left") == {"action": "timer_status"}

    assert parse_command("note to self call dentist at 4") == {"action": "add_note", "note": "call dentist at 4"}
    assert parse_command("read my notes") == {"action": "read_notes"}
    assert parse_command("clear my notes") == {"action": "clear_notes"}

    assert parse_command("battery status") == {"action": "battery_status"}
    assert parse_command("turn up the volume") == {"action": "system_volume", "direction": "up"}
    assert parse_command("volume down") == {"action": "system_volume", "direction": "down"}
    assert parse_command("take a screenshot") == {"action": "take_screenshot"}
    assert parse_command("daily briefing") == {"action": "daily_briefing"}
    assert parse_command("repeat that") == {"action": "repeat_last"}
    assert parse_command("how do you spell posture") == {"action": "spell_word", "word": "posture"}
    assert parse_command("flip a coin") == {"action": "flip_coin"}
    assert parse_command("roll a dice") == {"action": "roll_dice"}
    assert parse_command("tell me a joke") == {"action": "joke"}
    assert parse_command("convert 10 km to miles")["action"] == "unit_conversion"
    assert parse_command("what is 20% of 150")["action"] == "siri_math"

    # Fuzzy recovery of slightly misspelled spoken command
    assert fuzzy_match_command("chack my poschure") == {"action": "query_posture"}
    assert parse_command("open setings") == {"action": "open_settings"}


def test_siri_skill_controller_notes_and_timers(tmp_path) -> None:
    spoken = []
    ctrl = SiriSkillController(storage_dir=tmp_path, speak_fn=spoken.append)

    assert "saved your note" in ctrl.add_note("drink green tea").lower()
    assert "drink green tea" in ctrl.read_notes().lower()
    assert "cleared" in ctrl.clear_notes().lower()
    assert "don't have any saved notes" in ctrl.read_notes().lower()

    msg = ctrl.start_timer(120)
    assert "2 minutes" in msg
    assert "left on your timer" in ctrl.timer_status()
    assert ctrl.cancel_timer() == "Timer cancelled."


def test_whisper_silence_gate_and_text_cleaner() -> None:
    assert clean_whisper_text("  Check my posture!  ") == "check my posture"
    assert clean_whisper_text("Convert 2.5 kg to lbs.") == "convert 2.5 kg to lbs"

    wt = WhisperTranscriber()
    # Even if model were set, pure silence is gated before inference
    silent_pcm = np.zeros(16000, dtype=np.int16).tobytes()
    assert wt.transcribe(silent_pcm) == ""
