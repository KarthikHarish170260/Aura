"""Unit tests for Two-Stage WakeWordListener QThread and Offline VoiceBrain Router."""

from __future__ import annotations

import json
import time
from unittest.mock import patch

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus, EventType
from aura.modules.voice_brain import VoiceBrain
from aura.modules.wake_listener import (
    WAKE_GRAMMAR,
    WakeWordListener,
    contains_wake_phrase,
    strip_wake_word_prefix,
)


class _FakeWakeRecognizer:
    """Simulates Vosk Stage 1 grammar-locked recognizer."""

    def __init__(self, partial_text: str = "", final_text: str = "") -> None:
        self.partial_text = partial_text
        self.final_text = final_text

    def AcceptWaveform(self, data: bytes) -> bool:
        return bool(self.final_text)

    def Result(self) -> str:
        return json.dumps({"text": self.final_text})

    def PartialResult(self) -> str:
        return json.dumps({"partial": self.partial_text})

    def Reset(self) -> None:
        pass


class _FakeCmdRecognizer:
    """Simulates Vosk Stage 2 full-vocabulary command recognizer."""

    def __init__(self, final_text: str = "", partial_text: str = "") -> None:
        self.final_text = final_text
        self.partial_text = partial_text

    def AcceptWaveform(self, data: bytes) -> bool:
        return bool(self.final_text)

    def Result(self) -> str:
        return json.dumps({"text": self.final_text})

    def PartialResult(self) -> str:
        return json.dumps({"partial": self.partial_text})

    def FinalResult(self) -> str:
        return json.dumps({"text": self.final_text or self.partial_text})

    def Reset(self) -> None:
        pass


def test_wake_grammar_and_hygiene() -> None:
    """Verify Stage 1 grammar lock and leading wake-word stripping."""
    assert json.loads(WAKE_GRAMMAR) == ["aura", "hey aura", "[unk]"]
    assert strip_wake_word_prefix("Hey Aura open hydration") == "open hydration"
    assert strip_wake_word_prefix("aura, log 500 ml of water") == "log 500 ml of water"
    matched, rem = contains_wake_phrase("hey aura check my posture")
    assert matched is True
    assert rem == "check my posture"


def test_two_stage_wake_to_command_and_autosleep(tmp_path) -> None:
    """Verify Stage 1 partial wake detection -> Stage 2 capture -> auto-sleep."""
    cfg = AuraConfig(str(tmp_path))
    cfg.set("voice", "always_listen", False)
    bus = EventBus()
    listener = WakeWordListener(cfg, event_bus=bus, silence_timeout=0.25)
    listener._play_chime = lambda: None  # silent in tests

    wakes = []
    commands = []
    listener.wake_word_detected.connect(lambda: wakes.append(True))
    listener.command_received.connect(lambda c: commands.append(c))

    listener._wake_recognizer = _FakeWakeRecognizer(partial_text="hey aura")
    listener._cmd_recognizer = _FakeCmdRecognizer(final_text="hey aura open analytics")

    assert listener.mode == "SLEEP"

    # Stage 1 partial wake word switches immediately to LISTENING
    listener.process_pcm_chunk(b"\x00\x00" * 400)
    assert listener.mode == "LISTENING"
    assert len(wakes) == 1

    # Stage 2 strips leading 'hey aura', emits clean command, and returns to SLEEP
    listener.process_pcm_chunk(b"\x00\x00" * 400)
    assert commands == ["open analytics"]
    assert listener.mode == "SLEEP"

    # Re-activate listening and verify silence timeout returns to SLEEP
    listener._cmd_recognizer = _FakeCmdRecognizer(final_text="", partial_text="")
    listener.activate_listening(play_chime=False)
    assert listener.mode == "LISTENING"
    time.sleep(0.30)
    listener._check_listening_timeouts("", 0.0)
    assert listener.mode == "SLEEP"


def test_echo_pause_followup_and_meeting_suppression(tmp_path) -> None:
    """Verify pyttsx3 echo pause, follow-up reopen, and Win32 meeting call auto-pause."""
    cfg = AuraConfig(str(tmp_path))
    cfg.set("voice", "always_listen", False)
    bus = EventBus()
    listener = WakeWordListener(cfg, event_bus=bus)
    listener._wake_recognizer = _FakeWakeRecognizer(partial_text="aura")
    listener._cmd_recognizer = _FakeCmdRecognizer()
    listener._play_chime = lambda: None

    # Echo prevention pauses listener and ignores wake audio
    listener.set_paused(True)
    assert listener.mode == "PAUSED"
    listener.process_pcm_chunk(b"\x01\x00" * 400)
    assert listener.mode == "PAUSED"

    # Schedule follow-up while TTS is speaking -> resumes straight into LISTENING
    listener.schedule_follow_up(True)
    listener.set_paused(False)
    assert listener.mode == "LISTENING"

    # Simulate Zoom/Teams/Meet call detected by ContextManager -> auto-pauses
    bus.publish(EventType.CONTEXT_CHANGED, is_meeting=True, is_fullscreen=False, dnd=True)
    time.sleep(0.06)
    assert listener.mode == "PAUSED"

    # Call ends -> automatically resumes Stage 1 SLEEP
    bus.publish(EventType.CONTEXT_CHANGED, is_meeting=False, is_fullscreen=False, dnd=False)
    time.sleep(0.06)
    assert listener.mode == "SLEEP"


def test_voice_brain_router_confirmation_and_ollama_json(tmp_path) -> None:
    """Verify VoiceBrain end-to-end routing, GDPR confirmation gate, and Ollama JSON mode."""
    cfg = AuraConfig(str(tmp_path))
    db = DatabaseManager(tmp_path / "brain.db")
    bus = EventBus()
    listener = WakeWordListener(cfg, event_bus=bus)
    listener._play_chime = lambda: None

    spoken_log = []
    dispatched = []
    bus.subscribe(EventType.VOICE_COMMAND, lambda e: dispatched.append(e.data))

    brain = VoiceBrain(
        cfg,
        bus,
        db=db,
        speak_callback=lambda txt, follow: spoken_log.append((txt, follow)),
        wake_listener=listener,
    )

    # 1. Deterministic hydration command
    res_water = brain.process_command("log 500 ml of water")
    time.sleep(0.05)
    assert res_water["command"] == {"name": "log_hydration", "parameters": {"amount_ml": 500}}
    assert any(d.get("action") == "log_water" and d.get("glasses") == 2 for d in dispatched)

    # 2. Destructive GDPR confirmation gate
    res_gdpr = brain.process_command("erase all my data")
    assert res_gdpr["requires_confirmation"] is True
    assert res_gdpr["orb_state"] == "red"
    assert brain.has_pending_confirmation is True
    assert spoken_log[-1][1] is True  # follow_up_listening=True
    assert not any(d.get("action") == "gdpr_erase_data" for d in dispatched)

    res_confirm = brain.process_command("yes confirm")
    time.sleep(0.05)
    assert res_confirm["orb_state"] == "cyan"
    assert brain.has_pending_confirmation is False
    assert any(d.get("action") == "gdpr_erase_data" and d.get("confirmed") is True for d in dispatched)

    # 3. Mocked local Ollama strict JSON response
    cfg.set("llm", "enabled", True)

    class _FakeHttpResp:
        status = 200

        def read(self) -> bytes:
            inner = json.dumps({
                "intent": "hybrid",
                "orb_state": "amber",
                "spoken_response": "**Opening** stretch studio to ease your neck.",
                "display_text": "Opening Stretch Studio",
                "command": {"name": "wellness_session", "parameters": {"mode": "stretch", "duration_min": 5}},
                "requires_confirmation": False,
                "follow_up_listening": False,
            })
            return json.dumps({"response": inner}).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with patch("urllib.request.urlopen", return_value=_FakeHttpResp()):
        res_llm = brain.process_command("my neck feels tight")
    time.sleep(0.05)
    assert res_llm["intent"] == "hybrid"
    assert res_llm["orb_state"] == "amber"
    assert "**" not in res_llm["spoken_response"]
    assert any(d.get("action") == "start_stretch" for d in dispatched)


def test_always_listen_direct_speech_without_wake_word(tmp_path) -> None:
    """Verify default always_listen=True captures commands directly without saying 'Aura'."""
    cfg = AuraConfig(str(tmp_path))
    assert cfg.get("voice", "always_listen") is True
    bus = EventBus()
    listener = WakeWordListener(cfg, event_bus=bus)
    listener._play_chime = lambda: None

    commands = []
    listener.command_received.connect(lambda c: commands.append(c))
    listener._wake_recognizer = _FakeWakeRecognizer()
    listener._cmd_recognizer = _FakeCmdRecognizer(final_text="check my posture")

    assert listener.mode == "LISTENING"
    listener.process_pcm_chunk(b"\x00\x00" * 400)
    assert commands == ["check my posture"]
    assert listener.mode == "LISTENING"

    # Single-word filler noise should be ignored in continuous mode
    listener._cmd_recognizer = _FakeCmdRecognizer(final_text="the")
    listener.process_pcm_chunk(b"\x00\x00" * 400)
    assert commands == ["check my posture"]

    # Valid single-word command still passes
    listener._cmd_recognizer = _FakeCmdRecognizer(final_text="help")
    listener.process_pcm_chunk(b"\x00\x00" * 400)
    assert commands == ["check my posture", "help"]
