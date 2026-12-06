"""Two-Stage Always-On Offline Wake-Word Engine for Aura.

Implements :class:`WakeWordListener` (a PySide6 ``QThread``) using ``vosk`` and
``sounddevice``:
- Stage 1 (``SLEEP`` — Low CPU): Grammar-constrained ``KaldiRecognizer`` locked
  to ``["aura", "hey aura", "[unk]"]`` checking partial results for low latency.
- Stage 2 (``LISTENING`` — Command Capture): Full-vocabulary ``KaldiRecognizer``
  capturing the user's utterance with 6-second auto-sleep, wake-word prefix
  hygiene, TTS echo pause (``set_paused``), and Win32 meeting suppression.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal

from aura.core.config import AuraConfig
from aura.core.events import Event, EventBus, EventType
from aura.core.exceptions import VoiceError

logger = logging.getLogger(__name__)

WAKE_GRAMMAR = json.dumps(["aura", "hey aura", "[unk]"])
SILENCE_TIMEOUT_SECONDS = 6.0
UTTERANCE_PAUSE_SECONDS = 1.05

COMMAND_GRAMMAR = json.dumps([
    "aura", "hey aura",
    "check my posture", "how is my posture", "posture check", "posture status", "am i slouching",
    "am i too close", "check distance", "calibrate posture", "set baseline", "ghost baseline",
    "start posture", "stop posture",
    "open camera", "close camera", "start camera", "stop camera", "show camera", "hide camera",
    "turn on camera", "turn off camera",
    "log water", "drink water", "drank water", "had water", "have water", "glass of water",
    "log a glass of water", "log two hundred fifty ml of water", "log five hundred ml of water",
    "how much water", "water status", "snooze water", "start hydration", "stop hydration",
    "take a break", "start break", "break now", "eye break", "rest my eyes", "snooze break",
    "break status", "ocular relax",
    "start stretch", "desk stretch", "open stretch",
    "open dashboard", "dashboard", "go home",
    "open posture", "posture studio",
    "open hydration", "show hydration",
    "open breaks", "show breaks",
    "open analytics", "analytics", "show charts",
    "open achievements", "open trophies", "trophies",
    "open settings", "settings",
    "dark mode", "light mode", "mini mode", "mini hud",
    "minimize to tray", "run in background", "restore window", "show window",
    "start focus", "focus sprint", "stop focus", "end focus",
    "how are my eyes", "eye strain", "neck load", "cervical load",
    "wellness score", "wellness summary", "how am i doing", "score breakdown",
    "export report", "export pdf",
    "enable do not disturb", "disable do not disturb", "turn on dnd", "turn off dnd",
    "toggle two d", "low graphics mode",
    "erase all my data", "delete my data",
    "mute voice", "unmute voice", "quiet mode", "stop talking", "stop speaking", "be quiet",
    "what time is it", "what is the time", "what is the date", "what can you do",
    "set a timer for five minutes", "timer status", "cancel timer", "stop timer",
    "battery status", "how much battery", "volume up", "volume down", "take a screenshot",
    "daily briefing", "morning briefing", "read my notes", "clear my notes",
    "flip a coin", "roll a dice", "tell me a joke", "repeat that", "say that again",
    "give me a tip", "health tip", "hello", "thank you",
    "help", "cancel", "dismiss", "yes", "yes confirm", "no",
    "close application", "exit application", "close app", "quit aura", "exit", "quit",
    "[unk]",
])

_SINGLE_WORD_COMMANDS = frozenset({
    "help", "status", "posture", "water", "hydrate", "hydration",
    "break", "stretch", "dashboard", "analytics", "settings",
    "trophies", "achievements", "mute", "unmute", "yes", "no",
    "cancel", "confirm", "stop", "quit", "time", "date", "focus",
    "battery", "screenshot", "briefing", "notes", "repeat", "joke",
    "louder", "quieter",
})

_LEADING_WAKE_RE = re.compile(
    r"^(?:hey\s+aura|ok\s+aura|okay\s+aura|hi\s+aura|he\s+oughta|hey\s+oughta|hey\s+ora|hey\s+order|hi\s+ora|aura|ora)\b[\s,.:;!?-]*",
    re.IGNORECASE,
)


def strip_wake_word_prefix(text: str) -> str:
    """Strip leading 'hey aura' or 'aura' prefix from a captured command string."""
    cleaned = (text or "").strip()
    while True:
        updated = _LEADING_WAKE_RE.sub("", cleaned).strip()
        if updated == cleaned:
            break
        cleaned = updated
    return cleaned


def contains_wake_phrase(text: str, custom_wake_word: str = "aura") -> tuple[bool, str]:
    """Check whether *text* contains 'aura' or 'hey aura' and return (matched, remainder)."""
    raw = (text or "").strip().lower()
    if not raw:
        return False, ""
    tokens = re.findall(r"[a-z']+", raw)
    if not tokens:
        return False, ""

    wake = (custom_wake_word or "aura").strip().lower()
    wake_tokens = {wake, "aura", "ora"}

    for idx, tok in enumerate(tokens):
        if tok in wake_tokens:
            remainder = " ".join(tokens[idx + 1 :]).strip()
            remainder = strip_wake_word_prefix(remainder)
            return True, remainder

    return False, raw


def resolve_vosk_model_path() -> Optional[Path]:
    """Locate the bundled or local Vosk model directory across dev and PyInstaller layouts."""
    if getattr(sys, "frozen", False):
        internal_vosk = Path(sys.executable).parent / "_internal" / "vosk"
        if internal_vosk.exists() and hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(str(internal_vosk))
            except Exception:
                pass

    candidates = [
        Path("models/vosk-model-small-en-us-0.15"),
        Path(__file__).resolve().parent.parent.parent / "models" / "vosk-model-small-en-us-0.15",
    ]
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).parent
        candidates.insert(0, exe_dir / "models" / "vosk-model-small-en-us-0.15")
        candidates.insert(1, exe_dir / "_internal" / "models" / "vosk-model-small-en-us-0.15")
    if hasattr(sys, "_MEIPASS"):
        candidates.insert(0, Path(sys._MEIPASS) / "models" / "vosk-model-small-en-us-0.15")

    for path in candidates:
        if path.exists():
            return path
    return None


class WakeWordListener(QThread):
    """Two-stage offline Vosk wake-word and command capture ``QThread``."""

    wake_word_detected = Signal()
    command_received = Signal(str)
    partial_transcript = Signal(str)
    state_changed = Signal(str)  # "SLEEP" | "LISTENING" | "PAUSED"
    audio_energy_changed = Signal(float)

    def __init__(
        self,
        config: AuraConfig,
        event_bus: Optional[EventBus] = None,
        context_manager: Optional[Any] = None,
        parent: Optional[QObject] = None,
        silence_timeout: float = SILENCE_TIMEOUT_SECONDS,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._bus = event_bus
        self._context = context_manager
        self._silence_timeout = float(silence_timeout)

        self._lock = threading.Lock()
        self._rec_lock = threading.Lock()
        self._pending_reset: bool = False
        self._stop_event = threading.Event()
        self._always_listen: bool = bool(self._config.get("voice", "always_listen", default=True))
        self._mode: str = "LISTENING" if self._always_listen else "SLEEP"
        self._tts_paused: bool = False
        self._meeting_paused: bool = False
        self._follow_up_pending: bool = False
        self._listen_deadline: float = 0.0
        self._current_energy: float = 0.0

        self._audio_queue: queue.Queue[bytes] = queue.Queue()
        self._model: Any = None
        self._wake_recognizer: Any = None
        self._cmd_grammar_recognizer: Any = None
        self._cmd_recognizer: Any = None
        self._stream: Any = None

        # Utterance audio capture + adaptive RMS VAD for offline Whisper refinement
        from collections import deque
        self._preroll: Any = deque(maxlen=3)
        self._utt_audio: list[bytes] = []
        self._utt_active: bool = False
        self._voiced_chunks: int = 0
        self._last_vad_voice_ts: float = 0.0
        self._noise_floor_rms: float = 110.0
        self._whisper: Any = None

        if self._context is not None:
            try:
                if bool(getattr(self._context, "is_meeting", False)) and bool(
                    self._config.get("context", "dnd_meetings", default=True)
                ):
                    self._meeting_paused = True
            except Exception:
                pass

        if self._bus is not None:
            self._bus.subscribe(EventType.CONTEXT_CHANGED, self._on_context_changed)

    # ------------------------------------------------------------------
    # Public Control & State API
    # ------------------------------------------------------------------

    @property
    def mode(self) -> str:
        """Current engine state: ``'SLEEP'``, ``'LISTENING'``, or ``'PAUSED'``."""
        with self._lock:
            if self._tts_paused or self._meeting_paused:
                return "PAUSED"
            return self._mode

    @property
    def is_paused(self) -> bool:
        with self._lock:
            return self._tts_paused or self._meeting_paused

    @property
    def always_listen(self) -> bool:
        with self._lock:
            return self._always_listen

    def set_always_listen(self, enabled: bool) -> None:
        """Switch between direct continuous listening (no wake word) and Stage 1 wake-word mode."""
        with self._lock:
            self._always_listen = bool(enabled)
            self._listen_deadline = 0.0
            self._mode = "LISTENING" if self._always_listen else "SLEEP"
            self._drain_audio_queue()
            self._pending_reset = True
            new_mode = "PAUSED" if (self._tts_paused or self._meeting_paused) else self._mode
        self.state_changed.emit(new_mode)
        if self._bus is not None:
            self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

    def get_audio_energy(self) -> float:
        with self._lock:
            return float(self._current_energy)

    def set_paused(self, paused: bool) -> None:
        """Immediately pause or resume capture for pyttsx3 echo prevention."""
        emit_state: Optional[str] = None
        enter_followup = False
        with self._lock:
            was_paused = self._tts_paused or self._meeting_paused
            self._tts_paused = bool(paused)
            now_paused = self._tts_paused or self._meeting_paused

            if now_paused:
                self._current_energy = 0.0
                self._drain_audio_queue()
                self._pending_reset = True
                if not was_paused:
                    emit_state = "PAUSED"
            elif was_paused and not now_paused:
                self._drain_audio_queue()
                self._pending_reset = True
                if self._follow_up_pending:
                    self._follow_up_pending = False
                    self._mode = "LISTENING"
                    self._listen_deadline = 0.0 if self._always_listen else (time.monotonic() + self._silence_timeout)
                    enter_followup = not self._always_listen
                    emit_state = "LISTENING" if self._always_listen else "LISTENING"
                elif self._always_listen:
                    self._mode = "LISTENING"
                    self._listen_deadline = 0.0
                    emit_state = "LISTENING"
                else:
                    self._mode = "SLEEP"
                    emit_state = "SLEEP"

        if emit_state is not None:
            self.state_changed.emit(emit_state)
            if self._bus is not None:
                if enter_followup:
                    self._bus.publish(
                        EventType.VOICE_STATUS,
                        state="listening",
                        text="Listening for follow-up...",
                    )
                elif emit_state == "SLEEP" or self._always_listen:
                    self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

    def schedule_follow_up(self, enabled: bool) -> None:
        """Keep or re-enter Stage 2 LISTENING mode for follow-up questions/confirmations."""
        activate_now = False
        with self._lock:
            if enabled:
                if self._tts_paused:
                    # TTS is about to speak or currently speaking; re-open right when TTS ends
                    self._follow_up_pending = True
                elif not self._meeting_paused:
                    self._mode = "LISTENING"
                    self._listen_deadline = time.monotonic() + self._silence_timeout
                    self._pending_reset = True
                    activate_now = True
            else:
                self._follow_up_pending = False

        if activate_now:
            self.state_changed.emit("LISTENING")
            if self._bus is not None:
                self._bus.publish(
                    EventType.VOICE_STATUS,
                    state="listening",
                    text="Listening for follow-up...",
                )

    def activate_listening(self, play_chime: bool = True) -> None:
        """Manually enter Stage 2 LISTENING mode (e.g., UI mic click or hotkey)."""
        with self._lock:
            if self._meeting_paused:
                logger.info("WakeWordListener suppressed during active meeting call.")
                return
            self._tts_paused = False
            self._mode = "LISTENING"
            self._listen_deadline = time.monotonic() + self._silence_timeout
            self._drain_audio_queue()
            self._pending_reset = True

        if play_chime:
            self._play_chime()
        self.wake_word_detected.emit()
        self.state_changed.emit("LISTENING")
        if self._bus is not None:
            self._bus.publish(
                EventType.VOICE_STATUS,
                state="listening",
                text="Listening... speak your command",
            )

    def cancel_listening(self) -> None:
        """Return from an active prompt back to idle/sleep (keeping direct listening if enabled)."""
        with self._lock:
            self._follow_up_pending = False
            self._listen_deadline = 0.0
            self._mode = "LISTENING" if self._always_listen else "SLEEP"
            self._drain_audio_queue()
            self._pending_reset = True
            next_mode = self._mode
        self.state_changed.emit(next_mode)
        if self._bus is not None:
            self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

    def stop_listener(self) -> None:
        """Signal the QThread loop to exit and release the microphone stream cleanly."""
        self._stop_event.set()
        self._close_stream()
        if self.isRunning() and QThread.currentThread() is not self:
            self.wait(3000)

    # ------------------------------------------------------------------
    # Context Suppression Hook (Zoom / Teams / Meet)
    # ------------------------------------------------------------------

    def _on_context_changed(self, event: Event) -> None:
        is_meeting = bool(event.data.get("is_meeting", False))
        dnd_meetings = bool(self._config.get("context", "dnd_meetings", default=True))
        should_pause = is_meeting and dnd_meetings

        emit_state: Optional[str] = None
        with self._lock:
            if should_pause == self._meeting_paused:
                return
            was_paused = self._tts_paused or self._meeting_paused
            self._meeting_paused = should_pause
            now_paused = self._tts_paused or self._meeting_paused

            if now_paused and not was_paused:
                self._mode = "SLEEP"
                self._follow_up_pending = False
                self._current_energy = 0.0
                self._drain_audio_queue()
                self._pending_reset = True
                emit_state = "PAUSED"
                logger.info("WakeWordListener auto-paused during active meeting call.")
            elif not now_paused and was_paused:
                self._mode = "LISTENING" if self._always_listen else "SLEEP"
                self._listen_deadline = 0.0
                self._drain_audio_queue()
                self._pending_reset = True
                emit_state = self._mode
                logger.info("WakeWordListener resumed after meeting call ended.")

        if emit_state is not None:
            self.state_changed.emit(emit_state)
            if self._bus is not None and emit_state == "PAUSED":
                self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

    # ------------------------------------------------------------------
    # Recognizer & Audio Setup
    # ------------------------------------------------------------------

    def init_recognizers(self) -> None:
        """Load the offline Vosk model and construct both Stage 1 and Stage 2 recognizers."""
        if self._model is not None and self._wake_recognizer is not None and self._cmd_recognizer is not None:
            return
        try:
            from vosk import KaldiRecognizer, Model  # type: ignore[import-untyped]
        except ImportError as exc:
            raise VoiceError("vosk is not installed. Run: pip install vosk") from exc

        model_path = resolve_vosk_model_path()
        if model_path is None:
            raise VoiceError("Vosk model not found under models/vosk-model-small-en-us-0.15.")

        try:
            self._model = Model(str(model_path))
            # Stage 1: Grammar-constrained low-CPU wake-word recognizer
            self._wake_recognizer = KaldiRecognizer(self._model, 16000, WAKE_GRAMMAR)
            # Stage 2A: High-precision command grammar recognizer
            self._cmd_grammar_recognizer = KaldiRecognizer(self._model, 16000, COMMAND_GRAMMAR)
            # Stage 2B: Full-vocabulary recognizer for open-ended knowledge questions
            self._cmd_recognizer = KaldiRecognizer(self._model, 16000)
        except Exception as exc:
            raise VoiceError(f"Failed to initialise Vosk recognizers: {exc}") from exc

        logger.info("Two-stage Vosk recognizers initialised from %s.", model_path)

        if self._whisper is None and str(self._config.get("voice", "asr_engine", default="whisper")) == "whisper":
            try:
                from aura.modules.whisper_asr import WhisperTranscriber
                self._whisper = WhisperTranscriber()
                self._whisper.load_async()
            except Exception as exc:
                logger.debug("Whisper refinement disabled: %s", exc)

    def _open_stream(self) -> None:
        try:
            import sounddevice as sd  # type: ignore[import-untyped]
        except ImportError as exc:
            raise VoiceError("sounddevice is not installed. Run: pip install sounddevice") from exc

        try:
            sd.query_devices()
            default_input = sd.default.device[0]
            if default_input is None or default_input < 0:
                raise VoiceError("No default microphone input device found.")

            self._stream = sd.RawInputStream(
                samplerate=16000,
                blocksize=4000,
                dtype="int16",
                channels=1,
                callback=self._audio_callback,
            )
            self._stream.start()
        except VoiceError:
            raise
        except Exception as exc:
            raise VoiceError(f"Cannot open microphone stream: {exc}") from exc

    def _close_stream(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def _audio_callback(self, indata: bytes, frames: int, time_info: Any, status: Any) -> None:
        """Sounddevice real-time PCM callback with echo drop and gentle speech AGC."""
        with self._lock:
            if self._tts_paused or self._meeting_paused:
                return

        if indata:
            try:
                samples = np.frombuffer(indata, dtype=np.int16)
                if len(samples) > 0:
                    peak = float(np.max(np.abs(samples)))
                    rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
                    norm = min(1.0, rms / 3800.0)
                    with self._lock:
                        self._current_energy = 0.65 * self._current_energy + 0.35 * norm
                        in_listen = self._mode == "LISTENING"
                    if in_listen:
                        self.audio_energy_changed.emit(self._current_energy)
            except Exception:
                pass

        self._audio_queue.put(bytes(indata))

    # ------------------------------------------------------------------
    # QThread Main Loop & Two-Stage Processing
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Execute continuous two-stage wake-word and command capture loop."""
        self._stop_event.clear()
        try:
            self.init_recognizers()
            self._open_stream()
        except Exception as exc:
            logger.error("WakeWordListener startup failed: %s", exc)
            return

        logger.info("WakeWordListener started in Stage 1 SLEEP mode.")
        self.state_changed.emit(self.mode)

        last_cmd_partial = ""
        last_speech_ts = 0.0

        try:
            while not self._stop_event.is_set():
                try:
                    pcm = self._audio_queue.get(timeout=0.1)
                except queue.Empty:
                    last_cmd_partial = self._check_listening_timeouts(last_cmd_partial, last_speech_ts)
                    continue

                last_cmd_partial, last_speech_ts = self.process_pcm_chunk(
                    pcm, last_cmd_partial, last_speech_ts
                )
        finally:
            self._close_stream()
            logger.info("WakeWordListener stopped.")

    @staticmethod
    def _choose_best_transcript(gram_raw: str, free_raw: str) -> str:
        """Prefer high-precision grammar command match unless free recognizer hears an open-ended question."""
        free_clean = strip_wake_word_prefix(free_raw)
        if not gram_raw:
            return free_clean

        unk_count = len(re.findall(r"\[unk\]", gram_raw))
        gram_no_unk = re.sub(r"\s+", " ", re.sub(r"\[unk\]", " ", gram_raw)).strip()
        gram_clean = strip_wake_word_prefix(gram_no_unk)

        if free_clean:
            low_free = free_clean.lower()
            open_q_prefixes = (
                "what is ", "what are ", "explain ", "define ", "why ", "who ",
                "how does ", "how do ", "calculate ", "compute ", "solve ",
            )
            if any(low_free.startswith(p) for p in open_q_prefixes):
                from aura.modules.voice import parse_command
                if parse_command(free_clean)["action"] == "unknown":
                    return free_clean

        if gram_clean:
            gram_words = gram_clean.split()
            if unk_count <= len(gram_words):
                from aura.modules.voice import parse_command
                if parse_command(gram_clean)["action"] != "unknown":
                    return gram_clean

        return free_clean or gram_clean

    def process_pcm_chunk(
        self,
        pcm: bytes,
        last_cmd_partial: str = "",
        last_speech_ts: float = 0.0,
    ) -> tuple[str, float]:
        """Process a single 16kHz PCM frame through Stage 1 (SLEEP) or Stage 2 (LISTENING)."""
        with self._lock:
            if self._tts_paused or self._meeting_paused:
                return "", 0.0
            current_mode = self._mode
            needs_reset = self._pending_reset
            self._pending_reset = False

        if needs_reset:
            with self._rec_lock:
                self._reset_recognizers_unlocked()
            self._clear_utterance_audio()
            last_cmd_partial = ""
            last_speech_ts = 0.0

        wake_word = str(self._config.get("voice", "wake_word", default="aura")).lower()
        now = time.monotonic()

        if current_mode == "SLEEP":
            if self._wake_recognizer is None:
                return "", 0.0

            matched = False
            with self._rec_lock:
                if self._wake_recognizer.AcceptWaveform(pcm):
                    res_txt = json.loads(self._wake_recognizer.Result()).get("text", "").strip().lower()
                    matched, _ = contains_wake_phrase(res_txt, wake_word)
                else:
                    part_txt = json.loads(self._wake_recognizer.PartialResult()).get("partial", "").strip().lower()
                    matched, _ = contains_wake_phrase(part_txt, wake_word)
            if matched:
                self._transition_to_listening(now)
            return "", 0.0

        # Stage 2: LISTENING (Dual Grammar + Free-Speech Command Capture)
        if self._cmd_recognizer is None:
            return last_cmd_partial, last_speech_ts

        gram_final = ""
        gram_part = ""
        raw_txt = ""
        part_txt = ""
        accepted_cmd = False
        with self._rec_lock:
            if self._cmd_grammar_recognizer is not None:
                if self._cmd_grammar_recognizer.AcceptWaveform(pcm):
                    gram_final = json.loads(self._cmd_grammar_recognizer.Result()).get("text", "").strip()
                else:
                    gram_part = json.loads(self._cmd_grammar_recognizer.PartialResult()).get("partial", "").strip()

            if self._cmd_recognizer.AcceptWaveform(pcm):
                accepted_cmd = True
                raw_txt = json.loads(self._cmd_recognizer.Result()).get("text", "").strip()
                if not gram_final and self._cmd_grammar_recognizer is not None:
                    try:
                        gram_final = json.loads(self._cmd_grammar_recognizer.FinalResult()).get("text", "").strip()
                    except Exception:
                        gram_final = ""
            else:
                part_txt = json.loads(self._cmd_recognizer.PartialResult()).get("partial", "").strip()

        # Adaptive RMS energy Voice Activity Detection (captures speech even when Vosk misses words)
        vad_voiced = False
        if len(pcm) >= 64:
            try:
                s_arr = np.frombuffer(pcm, dtype=np.int16)
                if s_arr.size > 0:
                    f_arr = s_arr.astype(np.float32)
                    c_rms = float(np.sqrt(np.mean(f_arr * f_arr)))
                    c_peak = float(np.max(np.abs(f_arr)))
                    thresh = max(210.0, self._noise_floor_rms * 2.4)
                    if c_rms > thresh and c_peak > 480.0:
                        vad_voiced = True
                    elif c_rms < self._noise_floor_rms * 1.6:
                        self._noise_floor_rms = max(50.0, min(400.0, 0.96 * self._noise_floor_rms + 0.04 * c_rms))
            except Exception:
                vad_voiced = False

        has_vosk_speech = bool(part_txt or raw_txt or gram_part or gram_final)

        # Buffer raw utterance audio (with 0.75s pre-roll) for Whisper refinement
        if self._utt_active:
            if len(self._utt_audio) < 64:
                self._utt_audio.append(pcm)
            if vad_voiced or has_vosk_speech:
                self._voiced_chunks += 1
                self._last_vad_voice_ts = now
        else:
            self._preroll.append(pcm)
            if vad_voiced or has_vosk_speech:
                self._utt_active = True
                self._voiced_chunks = 1
                self._last_vad_voice_ts = now
                self._utt_audio = list(self._preroll)
                if not has_vosk_speech and self._whisper is not None and self._whisper.ready and self._bus is not None:
                    self._bus.publish(
                        EventType.VOICE_STATUS,
                        state="listening",
                        text="Listening...",
                        is_partial=True,
                    )

        if accepted_cmd:
            clean_cmd = self._choose_best_transcript(gram_final, raw_txt)
            has_whisper_audio = bool(self._utt_active and self._voiced_chunks >= 2 and self._whisper is not None and self._whisper.ready)
            if clean_cmd or has_whisper_audio:
                self._finalize_command(clean_cmd)
                return "", 0.0
            self._clear_utterance_audio()
        else:
            clean_part = self._choose_best_transcript(gram_part or gram_final, part_txt)
            if clean_part:
                if clean_part.lower() != last_cmd_partial.lower():
                    last_cmd_partial = clean_part
                    last_speech_ts = now
                    with self._lock:
                        self._listen_deadline = now + self._silence_timeout
                    self.partial_transcript.emit(clean_part)
                    if self._bus is not None:
                        self._bus.publish(
                            EventType.VOICE_STATUS,
                            state="listening",
                            text=clean_part,
                            is_partial=True,
                        )
                elif last_speech_ts > 0.0 and (now - last_speech_ts) >= UTTERANCE_PAUSE_SECONDS:
                    # Flush complete command on natural speech pause
                    with self._rec_lock:
                        final_txt = json.loads(self._cmd_recognizer.FinalResult()).get("text", "").strip()
                        if not gram_final and self._cmd_grammar_recognizer is not None:
                            try:
                                gram_final = json.loads(self._cmd_grammar_recognizer.FinalResult()).get("text", "").strip()
                            except Exception:
                                gram_final = ""
                    candidate = self._choose_best_transcript(gram_final, final_txt) or clean_part
                    if candidate or (self._utt_active and self._voiced_chunks >= 2):
                        self._finalize_command(candidate)
                        return "", 0.0
            elif (
                self._utt_active
                and self._whisper is not None
                and self._whisper.ready
                and self._last_vad_voice_ts > 0.0
                and (now - self._last_vad_voice_ts) >= 0.85
            ):
                # Vosk emitted no text, but VAD captured a spoken phrase followed by silence -> transcribe via Whisper
                if self._voiced_chunks >= 2:
                    with self._rec_lock:
                        self._reset_recognizers_unlocked()
                    self._finalize_command("")
                    return "", 0.0
                self._clear_utterance_audio()

        last_cmd_partial = self._check_listening_timeouts(last_cmd_partial, last_speech_ts)
        return last_cmd_partial, last_speech_ts

    def _check_listening_timeouts(self, last_cmd_partial: str, last_speech_ts: float) -> str:
        now = time.monotonic()
        with self._lock:
            if self._tts_paused or self._meeting_paused or self._mode != "LISTENING":
                return ""
            deadline = self._listen_deadline

        # Natural speech pause flush when queue is quiet
        if last_cmd_partial and last_speech_ts > 0.0 and (now - last_speech_ts) >= UTTERANCE_PAUSE_SECONDS:
            flushed = ""
            gram_flushed = ""
            with self._rec_lock:
                if self._cmd_recognizer is not None:
                    try:
                        flushed = json.loads(self._cmd_recognizer.FinalResult()).get("text", "").strip()
                    except Exception:
                        flushed = ""
                if self._cmd_grammar_recognizer is not None:
                    try:
                        gram_flushed = json.loads(self._cmd_grammar_recognizer.FinalResult()).get("text", "").strip()
                    except Exception:
                        gram_flushed = ""
            candidate = self._choose_best_transcript(gram_flushed, flushed) or strip_wake_word_prefix(last_cmd_partial)
            if candidate:
                self._finalize_command(candidate)
                return ""

        # 6-second auto-sleep timeout (only when not in continuous direct listening mode)
        if deadline > 0.0 and now >= deadline and not self.always_listen:
            flushed = ""
            gram_flushed = ""
            with self._rec_lock:
                if self._cmd_recognizer is not None:
                    try:
                        flushed = json.loads(self._cmd_recognizer.FinalResult()).get("text", "").strip()
                    except Exception:
                        flushed = ""
                if self._cmd_grammar_recognizer is not None:
                    try:
                        gram_flushed = json.loads(self._cmd_grammar_recognizer.FinalResult()).get("text", "").strip()
                    except Exception:
                        gram_flushed = ""
            candidate = self._choose_best_transcript(gram_flushed, flushed) or strip_wake_word_prefix(last_cmd_partial)
            if candidate:
                self._finalize_command(candidate)
                return ""

            with self._lock:
                self._mode = "SLEEP"
                self._pending_reset = True
            logger.debug("WakeWordListener auto-slept after %.1fs of silence.", self._silence_timeout)
            self.state_changed.emit("SLEEP")
            if self._bus is not None:
                self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")
            return ""

        return last_cmd_partial

    def _transition_to_listening(self, now: float) -> None:
        with self._lock:
            self._mode = "LISTENING"
            self._listen_deadline = now + self._silence_timeout
            self._pending_reset = True

        logger.info("Wake word detected -> switching to Stage 2 LISTENING mode.")
        self._play_chime()
        self.wake_word_detected.emit()
        self.state_changed.emit("LISTENING")
        if self._bus is not None:
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self._bus.publish(
                EventType.VOICE_STATUS,
                state="listening",
                text="Listening... speak your command",
            )

    def _is_valid_utterance(self, clean_cmd: str) -> bool:
        """Filter out accidental 1-word background noise bursts in continuous always-on mode."""
        if not clean_cmd:
            return False
        if not self.always_listen or self._listen_deadline > 0.0:
            return True
        words = clean_cmd.lower().split()
        if len(words) >= 2:
            return True
        return words[0] in _SINGLE_WORD_COMMANDS

    def _clear_utterance_audio(self) -> None:
        self._utt_audio = []
        self._utt_active = False
        self._voiced_chunks = 0
        self._last_vad_voice_ts = 0.0
        self._preroll.clear()

    def _refine_with_whisper(self, vosk_cmd: str) -> str:
        """Re-transcribe the buffered utterance with offline Whisper and pick the best text."""
        audio = b"".join(self._utt_audio)
        self._clear_utterance_audio()
        if self._whisper is None or not self._whisper.ready or not audio:
            return vosk_cmd
        w_text = strip_wake_word_prefix(self._whisper.transcribe(audio))
        if not w_text:
            return vosk_cmd
        from aura.modules.voice import parse_command
        if parse_command(w_text)["action"] != "unknown":
            chosen = w_text
        elif vosk_cmd and parse_command(vosk_cmd)["action"] != "unknown":
            chosen = vosk_cmd
        else:
            chosen = w_text
        if chosen != vosk_cmd:
            logger.info("Whisper refined %r -> %r", vosk_cmd, chosen)
        return chosen

    def _finalize_command(self, clean_cmd: str) -> None:
        clean_cmd = self._refine_with_whisper(clean_cmd)
        if not self._is_valid_utterance(clean_cmd):
            with self._lock:
                self._pending_reset = True
            if self._bus is not None:
                self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")
            return

        with self._lock:
            self._mode = "LISTENING" if self._always_listen else "SLEEP"
            self._listen_deadline = 0.0
            self._pending_reset = True
            next_mode = self._mode

        logger.info("Stage 2 command captured: %r", clean_cmd)
        self.state_changed.emit(next_mode)
        self.command_received.emit(clean_cmd)

    def _drain_audio_queue(self) -> None:
        while not self._audio_queue.empty():
            try:
                self._audio_queue.get_nowait()
            except queue.Empty:
                break

    def _reset_recognizers_unlocked(self) -> None:
        for rec in (self._wake_recognizer, self._cmd_grammar_recognizer, self._cmd_recognizer):
            if rec is not None:
                try:
                    rec.Reset()
                except Exception:
                    pass

    @staticmethod
    def _play_chime() -> None:
        def _beep() -> None:
            try:
                import winsound
                winsound.Beep(988, 65)
            except Exception:
                pass

        threading.Thread(target=_beep, daemon=True, name="aura-wake-chime").start()
