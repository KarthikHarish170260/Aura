"""Offline Whisper speech recognition & refinement for Aura (faster-whisper / CTranslate2).

Combines low-latency Vosk streaming partials with high-accuracy offline Whisper
(`whisper-base.en` int8 on CPU) on complete utterances, including whole-utterance
gain normalization for distant/quiet laptop microphones. Runs 100% offline.
"""

from __future__ import annotations

import logging
import re
import sys
import threading
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

MODEL_DIR_NAME = "whisper-base.en"

# Neutral domain vocabulary hint — biases Whisper toward Aura wellness & Siri terms
# without ending on any destructive or exit phrase.
COMMAND_PROMPT = (
    "Aura voice assistant: check my posture, am I slouching, calibrate baseline, "
    "open camera, close camera, log water, 250 ml, 500 ml, how much water, "
    "take a break, eye break, desk stretch, focus sprint, wellness score, "
    "dashboard, analytics, settings, hydration, trophies, dark mode, light mode, "
    "mini HUD, timer, reminder, note to self, battery, volume, screenshot, "
    "convert, calculate, daily briefing."
)

_HALLUCINATIONS = frozenset({
    "",
    "you",
    "thank you",
    "thanks for watching",
    "thank you for watching",
    "thanks for listening",
    "bye",
    "okay",
    "ok",
    "so",
    "uh",
    "um",
    "hmm",
    "hm",
    "ah",
    "oh",
    "the",
    "a",
    "i'm sorry",
    "subtitles by the amara org community",
})


def resolve_whisper_model_path() -> Optional[Path]:
    """Locate bundled or local ``models/whisper-base.en`` across dev and PyInstaller runs."""
    candidates = [
        Path("models") / MODEL_DIR_NAME,
        Path(__file__).resolve().parent.parent.parent / "models" / MODEL_DIR_NAME,
    ]
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).parent
        candidates.insert(0, exe_dir / "_internal" / "models" / MODEL_DIR_NAME)
        candidates.insert(0, exe_dir / "models" / MODEL_DIR_NAME)
    if hasattr(sys, "_MEIPASS"):
        candidates.insert(0, Path(sys._MEIPASS) / "models" / MODEL_DIR_NAME)
    for p in candidates:
        if (p / "model.bin").exists():
            return p
    return None


def clean_whisper_text(text: str) -> str:
    """Normalize Whisper output for command & conversational parsing."""
    t = (text or "").strip().lower()
    # Keep letters, digits, spaces, apostrophes, percent, decimal points, and basic math symbols
    t = re.sub(r"[^\w\s'.%+\-*/]", " ", t)
    # Strip trailing periods while keeping decimal numbers intact (e.g. 2.5)
    t = re.sub(r"(?<!\d)\.(?!\d)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


class WhisperTranscriber:
    """Thread-safe local Whisper speech-to-text engine (`faster-whisper` int8 CPU)."""

    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()
        self._loading = False
        self._failed = False

    @property
    def ready(self) -> bool:
        return self._model is not None

    def load_async(self) -> None:
        if self._model is not None or self._loading or self._failed:
            return
        self._loading = True
        threading.Thread(target=self._load, daemon=True, name="aura-whisper-load").start()

    def _load(self) -> None:
        try:
            path = resolve_whisper_model_path()
            if path is None:
                logger.info("Whisper model not found; using Vosk-only recognition.")
                self._failed = True
                return
            from faster_whisper import WhisperModel  # type: ignore[import-untyped]

            self._model = WhisperModel(
                str(path),
                device="cpu",
                compute_type="int8",
                cpu_threads=4,
            )
            logger.info("Offline Whisper ASR loaded from %s.", path)
        except Exception as exc:
            logger.warning("Whisper ASR unavailable (%s); using Vosk-only recognition.", exc)
            self._failed = True
        finally:
            self._loading = False

    def transcribe(self, pcm16: bytes) -> str:
        """Transcribe 16 kHz mono int16 PCM; returns cleaned text or ``''``."""
        if self._model is None or len(pcm16) < int(16000 * 2 * 0.32):
            return ""

        audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        if audio.size == 0:
            return ""

        # Remove DC offset from laptop microphone preamps
        audio = audio - float(np.mean(audio))
        peak = float(np.max(np.abs(audio)))
        rms = float(np.sqrt(np.mean(audio * audio)))

        # Gate out pure silence / fan hiss so Whisper never hallucinates on quiet room noise
        if peak < 0.015 or rms < 0.004:
            return ""

        # Uniform whole-utterance gain normalization (zero chunk-boundary discontinuities)
        if peak < 0.55:
            gain = min(8.5, 0.72 / peak)
            audio = np.clip(audio * gain, -1.0, 1.0)

        try:
            with self._lock:
                segments, _info = self._model.transcribe(
                    audio,
                    language="en",
                    beam_size=5,
                    best_of=1,
                    temperature=0.0,
                    condition_on_previous_text=False,
                    initial_prompt=COMMAND_PROMPT,
                    without_timestamps=True,
                )
                parts = []
                for seg in segments:
                    if seg.no_speech_prob > 0.62 or seg.avg_logprob < -1.15:
                        continue
                    parts.append(seg.text)
        except Exception as exc:
            logger.debug("Whisper transcription failed: %s", exc)
            return ""

        text = clean_whisper_text(" ".join(parts))
        if text in _HALLUCINATIONS:
            return ""
        # Guard against prompt-echo hallucination on non-speech thuds
        if text.startswith("aura voice assistant"):
            return ""
        return text
