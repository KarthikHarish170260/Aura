"""Offline Voice Brain & Command Router for Aura.

Processes utterances emitted by :class:`~aura.modules.wake_listener.WakeWordListener`:
- Connects to a 100% local LLM backend (Ollama JSON API at ``http://localhost:11434``
  or ``llama-cpp-python`` when a local GGUF model is present) with an embedded
  voice-first system prompt.
- Falls back instantaneously to a deterministic offline keyword + polymathic
  knowledge router when the local LLM service is offline.
- Enforces spoken confirmation gates for destructive commands (``gdpr_erase_data``),
  updates Orb visual tone (``cyan`` / ``amber`` / ``red``), routes all 9 Aura
  commands onto :class:`~aura.core.events.EventBus`, and coordinates follow-up
  listening windows after ``pyttsx3`` speech completes.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import QObject, Qt, Signal, Slot

from aura.core.config import AuraConfig
from aura.core.events import EventBus, EventType
from aura.modules.llm_coach import (
    AURA_COPILOT_SYSTEM_PROMPT,
    LLMCoach,
    _extract_json_object,
    normalize_vosk_asr,
    sanitize_for_tts,
    validate_copilot_payload,
)

logger = logging.getLogger(__name__)

VOICE_BRAIN_SYSTEM_PROMPT = AURA_COPILOT_SYSTEM_PROMPT


class VoiceBrain(QObject):
    """Local offline LLM + deterministic command routing controller."""

    response_ready = Signal(dict)
    orb_state_changed = Signal(str)
    speak_requested = Signal(str, bool)  # (spoken_response, follow_up_listening)

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: Optional[Any] = None,
        llm_coach: Optional[LLMCoach] = None,
        speak_callback: Optional[Callable[[str, bool], None]] = None,
        wake_listener: Optional[Any] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._bus = event_bus
        self._db = db
        self._coach = llm_coach or LLMCoach(config, event_bus, db=db)
        self._speak_callback = speak_callback
        self._wake_listener = wake_listener

        self._lock = threading.Lock()
        self._pending_confirmation: Optional[Dict[str, Any]] = None
        self._llama_cpp_model: Any = None

    # ------------------------------------------------------------------
    # Wiring Helpers
    # ------------------------------------------------------------------

    def attach_wake_listener(self, listener: Any) -> None:
        """Connect ``WakeWordListener.command_received`` to this brain."""
        self._wake_listener = listener
        if listener is not None and hasattr(listener, "command_received"):
            listener.command_received.connect(
                self.handle_utterance_async,
                Qt.ConnectionType.DirectConnection,
            )

    def set_speak_callback(self, callback: Optional[Callable[[str, bool], None]]) -> None:
        """Register TTS speaker callback ``fn(spoken_text, follow_up_listening)``."""
        self._speak_callback = callback

    @property
    def has_pending_confirmation(self) -> bool:
        with self._lock:
            return self._pending_confirmation is not None

    # ------------------------------------------------------------------
    # Slots & Asynchronous Dispatch
    # ------------------------------------------------------------------

    @Slot(str)
    def handle_utterance_async(self, utterance: str) -> None:
        """Process a captured voice utterance on a worker thread so audio/UI stay non-blocking."""
        threading.Thread(
            target=self.process_command,
            args=(utterance,),
            daemon=True,
            name="aura-voice-brain",
        ).start()

    def _try_llama_cpp(self, normalized_input: str, metrics: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Optional local GGUF inference via llama-cpp-python if configured."""
        gguf_path = str(self._config.get("llm", "gguf_path", default="") or "").strip()
        if not gguf_path or not Path(gguf_path).exists():
            return None
        try:
            from llama_cpp import Llama  # type: ignore[import-untyped]

            if self._llama_cpp_model is None:
                self._llama_cpp_model = Llama(model_path=gguf_path, n_ctx=2048, verbose=False)
            ctx_str = json.dumps(metrics) if metrics else "{}"
            out = self._llama_cpp_model.create_chat_completion(
                messages=[
                    {"role": "system", "content": VOICE_BRAIN_SYSTEM_PROMPT},
                    {"role": "user", "content": f"Local telemetry: {ctx_str}\nUser utterance: {normalized_input}"},
                ],
                response_format={"type": "json_object"},
                max_tokens=256,
                temperature=0.2,
            )
            content = out["choices"][0]["message"]["content"]
            parsed = _extract_json_object(content)
            if parsed is not None:
                return validate_copilot_payload(parsed)
        except Exception as exc:
            logger.debug("llama-cpp-python inference skipped: %s", exc)
        return None

    def infer_json(self, utterance: str) -> Dict[str, Any]:
        """Run offline LLM (Ollama / llama-cpp) or deterministic fallback and return validated JSON."""
        normalized = normalize_vosk_asr(utterance)
        metrics = self._coach._collect_context()

        # Optional local GGUF model first if configured, then Ollama/deterministic coach
        gguf_res = self._try_llama_cpp(normalized, metrics)
        if gguf_res is not None:
            return gguf_res

        return self._coach.process_copilot_turn(normalized, context_metrics=metrics)

    def process_command(self, utterance: str) -> Dict[str, Any]:
        """Process *utterance* end-to-end: confirmation gate, LLM/fallback JSON, command dispatch, and TTS."""
        clean_text = normalize_vosk_asr(utterance).strip()

        # 1. Check active confirmation gate for destructive actions (e.g., gdpr_erase_data)
        with self._lock:
            pending_cmd = self._pending_confirmation

        if pending_cmd is not None:
            low = clean_text.lower()
            words = set(low.split())
            negated = bool(words & {"no", "cancel", "stop", "abort", "never", "dont", "don't"})
            confirmed = (
                not negated
                and any(tok in low for tok in ("confirm", "yes", "proceed", "do it", "erase", "sure", "go ahead"))
            )
            with self._lock:
                self._pending_confirmation = None

            if confirmed:
                result = validate_copilot_payload({
                    "intent": "action",
                    "orb_state": "cyan",
                    "spoken_response": "Confirmed. All local wellness data has been permanently erased.",
                    "display_text": None,
                    "command": pending_cmd,
                    "requires_confirmation": False,
                    "follow_up_listening": False,
                })
                # Force requires_confirmation False ONLY on the post-confirmation execution payload
                result["requires_confirmation"] = False
                result["orb_state"] = "cyan"
                self._apply_orb_and_status(result, clean_text)
                self.dispatch_command(pending_cmd, confirmed=True)
                self._deliver_speech(result["spoken_response"], follow_up=False)
                self.response_ready.emit(result)
                return result

            cancelled = validate_copilot_payload({
                "intent": "action",
                "orb_state": "cyan",
                "spoken_response": "Cancelled. Your local wellness records remain intact.",
                "display_text": None,
                "command": {"name": "none", "parameters": {}},
                "requires_confirmation": False,
                "follow_up_listening": False,
            })
            self._apply_orb_and_status(cancelled, clean_text)
            self._deliver_speech(cancelled["spoken_response"], follow_up=False)
            self.response_ready.emit(cancelled)
            return cancelled

        # 2. Infer structured JSON response (Ollama / GGUF / Offline deterministic engine)
        payload = self.infer_json(clean_text)
        cmd_obj = payload["command"]
        spoken = sanitize_for_tts(payload["spoken_response"])
        payload["spoken_response"] = spoken
        needs_confirm = bool(payload.get("requires_confirmation", False))
        follow_up = bool(payload.get("follow_up_listening", False))

        self._apply_orb_and_status(payload, clean_text)

        # 3. Hold destructive commands behind confirmation gate
        if needs_confirm and cmd_obj.get("name", "none") != "none":
            with self._lock:
                self._pending_confirmation = cmd_obj
            self._deliver_speech(spoken, follow_up=True)
            self.response_ready.emit(payload)
            return payload

        # 4. Execute safe action / hybrid command & speak response
        self.dispatch_command(cmd_obj, confirmed=False)
        self._deliver_speech(spoken, follow_up=follow_up)
        self.response_ready.emit(payload)
        return payload

    # ------------------------------------------------------------------
    # EventBus Command Execution & Speech Delivery
    # ------------------------------------------------------------------

    def _apply_orb_and_status(self, payload: Dict[str, Any], raw_utterance: str) -> None:
        tone = payload.get("orb_state", "cyan")
        display = payload.get("display_text") or payload.get("spoken_response", "")
        cmd_name = payload.get("command", {}).get("name", "none")

        self.orb_state_changed.emit(tone)
        self._bus.publish(EventType.ORB_STATE, orb_state=tone)
        self._bus.publish(
            EventType.VOICE_STATUS,
            state="heard",
            text=display,
            utterance=raw_utterance,
            orb_state=tone,
            action=cmd_name,
            requires_confirmation=bool(payload.get("requires_confirmation", False)),
        )

    def _deliver_speech(self, spoken_text: str, follow_up: bool) -> None:
        if not spoken_text:
            if self._wake_listener is not None:
                self._wake_listener.schedule_follow_up(follow_up)
            return

        self.speak_requested.emit(spoken_text, follow_up)
        if self._speak_callback is not None:
            self._speak_callback(spoken_text, follow_up)
        elif self._wake_listener is not None:
            self._wake_listener.schedule_follow_up(follow_up)

    def dispatch_command(self, command_obj: Dict[str, Any], confirmed: bool = False) -> None:
        """Map the 9 strict Aura Copilot JSON commands onto Aura's EventBus."""
        name = str(command_obj.get("name", "none")).lower()
        params = command_obj.get("parameters") if isinstance(command_obj.get("parameters"), dict) else {}
        if name == "none":
            return

        if name == "navigate_scene":
            scene = str(params.get("scene", "orb")).lower()
            scene_action_map = {
                "orb": "open_dashboard",
                "posture": "open_posture",
                "hydration": "open_hydration",
                "analytics": "open_analytics",
                "break": "open_breaks",
                "stretch": "open_stretch",
                "achievements": "open_trophies",
                "settings": "open_settings",
            }
            self._bus.publish(
                EventType.VOICE_COMMAND,
                action=scene_action_map.get(scene, "open_dashboard"),
                scene=scene,
            )
        elif name == "log_hydration":
            amt_ml = int(params.get("amount_ml", 250))
            glasses = max(1, round(amt_ml / 250))
            self._bus.publish(EventType.VOICE_COMMAND, action="log_water", amount_ml=amt_ml, glasses=glasses)
        elif name == "posture_action":
            sub = str(params.get("action", "check_status")).lower()
            if sub == "calibrate":
                self._bus.publish(EventType.VOICE_COMMAND, action="calibrate")
            elif sub == "toggle_ghost_baseline":
                self._bus.publish(EventType.VOICE_COMMAND, action="toggle_ghost_baseline")
            else:
                self._bus.publish(EventType.VOICE_COMMAND, action="open_posture")
        elif name == "wellness_session":
            mode = str(params.get("mode", "break")).lower()
            dur = int(params.get("duration_min", 5))
            if mode == "stretch":
                self._bus.publish(EventType.VOICE_COMMAND, action="start_stretch", duration_min=dur)
            elif mode == "ocular_relax":
                self._bus.publish(EventType.VOICE_COMMAND, action="ocular_relax", duration_min=dur)
            else:
                self._bus.publish(EventType.VOICE_COMMAND, action="take_break", duration_min=dur)
        elif name == "export_report":
            self._bus.publish(EventType.VOICE_COMMAND, action="export_report", format=params.get("format", "pdf"))
        elif name == "set_dnd_override":
            self._bus.publish(
                EventType.VOICE_COMMAND,
                action="set_dnd_override",
                enabled=bool(params.get("enabled", True)),
            )
        elif name == "gdpr_erase_data":
            if confirmed:
                self._bus.publish(EventType.VOICE_COMMAND, action="gdpr_erase_data", confirmed=True)
        elif name == "system_control":
            sub = str(params.get("action", "stop_listening")).lower()
            if sub == "mute":
                self._config.set("voice", "tts_enabled", False)
                self._config.save()
                self._bus.publish(EventType.VOICE_COMMAND, action="set_mute", mute=True)
            elif sub == "unmute":
                self._config.set("voice", "tts_enabled", True)
                self._config.save()
                self._bus.publish(EventType.VOICE_COMMAND, action="set_mute", mute=False)
            elif sub == "toggle_2d_fallback":
                self._bus.publish(EventType.VOICE_COMMAND, action="toggle_2d_fallback")
            elif sub == "stop_listening":
                if self._wake_listener is not None:
                    self._wake_listener.cancel_listening()
                self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")
