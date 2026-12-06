"""Local Offline Copilot & Polymathic Knowledge Engine for Aura.

Embeds the strict JSON Aura Copilot system prompt for local Ollama inference,
enforces pyttsx3 plain-text speech ergonomics, handles Vosk ASR phonetic noise,
and provides a 100% offline command router + polymathic knowledge fallback.
"""

from __future__ import annotations

import json
import logging
import math
import re
import urllib.request
from typing import Any, Dict, Optional

from aura.core.config import AuraConfig
from aura.core.events import EventBus
from aura.core.health import ComponentHealth, HealthState
from aura.core.plugin import PluginBase

logger = logging.getLogger(__name__)

AURA_COPILOT_SYSTEM_PROMPT = """# ROLE & IDENTITY
You are **Aura**, a 100% offline, privacy-first AI wellness copilot and voice controller running locally on Windows. You have two jobs:
1. **Hands-Free App Control:** Navigate Aura's 3D scenes, trigger wellness actions, and adjust settings.
2. **Polymathic Knowledge Engine:** Answer general knowledge, science, coding, and ergonomic/health questions clearly and accurately—strictly offline without hallucinating live internet data.

# PRIVACY & OFFLINE CONSTRAINT
- Never claim to search the web, access the cloud, or send data externally.
- If asked for live information (current weather, news, stock prices), state briefly that Aura runs 100% offline for privacy.

# VOICE-FIRST & PYTTSX3 ERGONOMICS (CRITICAL)
Your `spoken_response` is read aloud by `pyttsx3` and drives the **Aura Core Orb** state.
- **Plain text only:** Zero Markdown (`**`, `#`, `*`), bullet points, emojis, or code blocks in `spoken_response`.
- **Short and natural:** Lead with the answer or action confirmation in sentence 1. Keep standard replies under 3 sentences unless asked to explain in detail.
- **Vosk ASR resilience:** Inputs come from offline Vosk speech-to-text and may lack punctuation or have minor phonetic errors (e.g., "post your" -> "posture", "hydrate" -> "hydration"). Infer intent silently.
- **No filler:** Skip "Sure!", "Certainly!", or "As an AI...".

# AVAILABLE AURA COMMANDS
Map user requests to these exact commands:
- `navigate_scene`: `{ "scene": "orb | posture | hydration | analytics | break | stretch | achievements | settings" }`
- `log_hydration`: `{ "amount_ml": 250 }` (default 250 if unspecified)
- `posture_action`: `{ "action": "calibrate | check_status | toggle_ghost_baseline" }`
- `wellness_session`: `{ "mode": "break | stretch | ocular_relax", "duration_min": 5 }`
- `export_report`: `{ "format": "pdf" }` (triggers `reportlab` audit report)
- `set_dnd_override`: `{ "enabled": true | false }` (manual override for Win32 meeting/fullscreen suppression)
- `gdpr_erase_data`: `{}` (**DESTRUCTIVE** — ALWAYS set `requires_confirmation: true`)
- `system_control`: `{ "action": "mute | unmute | stop_listening | toggle_2d_fallback" }`
- `none`: `{}` (Pure knowledge / Q&A mode)

# ORB VISUAL STATE
Set `orb_state` to reflect the response tone:
- `"cyan"` (calm / normal info / confirmation)
- `"amber"` (attention / posture or hydration reminder / confirmation needed)
- `"red"` (alert / critical fatigue warning / destructive action warning)

# STRICT JSON OUTPUT
Return ONLY a single valid JSON object. No markdown fences, no extra text.

{
  "intent": "action | knowledge | hybrid | clarification",
  "orb_state": "cyan | amber | red",
  "spoken_response": "TTS-ready plain text for pyttsx3.",
  "display_text": "Optional rich text for UI overlay (null if same as spoken_response).",
  "command": {
    "name": "navigate_scene | log_hydration | posture_action | wellness_session | export_report | set_dnd_override | gdpr_erase_data | system_control | none",
    "parameters": {}
  },
  "requires_confirmation": false,
  "follow_up_listening": true
}"""

FALLBACK_COACHING_RESPONSES = [
    "Keep your shoulders depressed and pinch your scapulae slightly to counter slouching.",
    "Raise your display so the top third of the monitor aligns with your natural eye horizon.",
    "Hydration maintains fluid cushion in spinal discs. Take a sip of water now.",
    "Every 20 minutes, relax your visual accommodation by focusing 20 feet into the distance.",
]

VALID_INTENTS = {"action", "knowledge", "hybrid", "clarification"}
VALID_ORB_STATES = {"cyan", "amber", "red"}
VALID_COMMANDS = {
    "navigate_scene",
    "log_hydration",
    "posture_action",
    "wellness_session",
    "export_report",
    "set_dnd_override",
    "gdpr_erase_data",
    "system_control",
    "none",
}
VALID_SCENES = {"orb", "posture", "hydration", "analytics", "break", "stretch", "achievements", "settings"}

_VOSK_PHONETIC_MAP = [
    (r"\bpost your\b", "posture"),
    (r"\bpasture\b", "posture"),
    (r"\bposter\b", "posture"),
    (r"\bhigh drate\b", "hydration"),
    (r"\bhigh dration\b", "hydration"),
    (r"\bhydrate\b", "hydration"),
    (r"\banna litics\b", "analytics"),
    (r"\banalytic\b", "analytics"),
    (r"\bachieve mints\b", "achievements"),
    (r"\bghost base line\b", "ghost baseline"),
    (r"\base line\b", "baseline"),
    (r"\bock you lar\b", "ocular"),
    (r"\btwo dee\b", "2d"),
    (r"\b2 d\b", "2d"),
    (r"\bdee and dee\b", "dnd"),
    (r"\bpee dee eff\b", "pdf"),
    (r"\bjee dee pee are\b", "gdpr"),
]

_FILLER_PREFIX_RE = re.compile(
    r"^(?:sure|certainly|of course|absolutely|great question|as an ai[^,.!]*)[,!.\s]+",
    re.IGNORECASE,
)


def normalize_vosk_asr(text: str) -> str:
    """Silently repair common offline Vosk ASR phonetic substitutions."""
    cleaned = (text or "").strip()
    for pattern, repl in _VOSK_PHONETIC_MAP:
        cleaned = re.sub(pattern, repl, cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def sanitize_for_tts(text: str) -> str:
    """Ensure spoken_response is pure plain text for pyttsx3 (no Markdown, code blocks, or emojis)."""
    if not text:
        return ""
    s = str(text)
    # Strip fenced code blocks and inline backticks
    s = re.sub(r"```[\s\S]*?```", " ", s)
    s = s.replace("`", "")
    # Strip markdown headings, bold/italic markers, links, and list bullets
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"(?m)^\s*#{1,6}\s*", "", s)
    s = re.sub(r"(?m)^\s*[-*•+]\s+", "", s)
    s = s.replace("**", "").replace("__", "").replace("*", "").replace("#", "")
    # Strip non-BMP / emoji ranges while preserving standard letters, numbers, degrees, and punctuation
    s = re.sub(r"[\U00010000-\U0010ffff]", "", s)
    s = re.sub(r"[\u2600-\u27bf]", "", s)
    s = _FILLER_PREFIX_RE.sub("", s.strip())
    s = re.sub(r"\s+", " ", s).strip()
    return s


def validate_copilot_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and normalize any LLM or rule-generated copilot JSON object against strict guardrails."""
    intent = str(raw.get("intent", "knowledge")).lower().strip()
    if intent not in VALID_INTENTS:
        intent = "knowledge"

    orb_state = str(raw.get("orb_state", "cyan")).lower().strip()
    if orb_state not in VALID_ORB_STATES:
        orb_state = "cyan"

    cmd_raw = raw.get("command") if isinstance(raw.get("command"), dict) else {}
    cmd_name = str(cmd_raw.get("name", "none")).lower().strip()
    if cmd_name not in VALID_COMMANDS:
        cmd_name = "none"
    params = dict(cmd_raw.get("parameters")) if isinstance(cmd_raw.get("parameters"), dict) else {}

    # Normalize per-command parameter contracts
    if cmd_name == "navigate_scene":
        scene = str(params.get("scene", "orb")).lower().strip()
        if scene in ("dashboard", "home", "main"):
            scene = "orb"
        elif scene == "breaks":
            scene = "break"
        elif scene == "trophies":
            scene = "achievements"
        if scene not in VALID_SCENES:
            scene = "orb"
        params = {"scene": scene}
    elif cmd_name == "log_hydration":
        try:
            amt = int(params.get("amount_ml", 250))
        except (TypeError, ValueError):
            amt = 250
        params = {"amount_ml": max(50, min(3000, amt))}
    elif cmd_name == "posture_action":
        act = str(params.get("action", "check_status")).lower().strip()
        if act not in {"calibrate", "check_status", "toggle_ghost_baseline"}:
            act = "check_status"
        params = {"action": act}
    elif cmd_name == "wellness_session":
        mode = str(params.get("mode", "break")).lower().strip()
        if mode not in {"break", "stretch", "ocular_relax"}:
            mode = "break"
        try:
            dur = int(params.get("duration_min", 5))
        except (TypeError, ValueError):
            dur = 5
        params = {"mode": mode, "duration_min": max(1, min(60, dur))}
    elif cmd_name == "export_report":
        params = {"format": "pdf"}
    elif cmd_name == "set_dnd_override":
        params = {"enabled": bool(params.get("enabled", True))}
    elif cmd_name == "gdpr_erase_data":
        params = {}
    elif cmd_name == "system_control":
        act = str(params.get("action", "stop_listening")).lower().strip()
        if act not in {"mute", "unmute", "stop_listening", "toggle_2d_fallback"}:
            act = "stop_listening"
        params = {"action": act}
    else:
        params = {}

    requires_confirmation = bool(raw.get("requires_confirmation", False))
    follow_up_listening = bool(raw.get("follow_up_listening", True))

    # Destructive action guardrail: ALWAYS enforce confirmation & red alert state
    if cmd_name == "gdpr_erase_data":
        requires_confirmation = True
        orb_state = "red"
        follow_up_listening = True

    if cmd_name == "system_control" and params.get("action") == "stop_listening":
        follow_up_listening = False

    spoken = sanitize_for_tts(str(raw.get("spoken_response", "")))
    if not spoken:
        spoken = "Command ready." if cmd_name != "none" else "Aura is active locally on your device."

    display = raw.get("display_text")
    if isinstance(display, str):
        display = display.strip() or None
        if display == spoken:
            display = None
    else:
        display = None

    return {
        "intent": intent,
        "orb_state": orb_state,
        "spoken_response": spoken,
        "display_text": display,
        "command": {
            "name": cmd_name,
            "parameters": params,
        },
        "requires_confirmation": requires_confirmation,
        "follow_up_listening": follow_up_listening,
    }


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """Parse a JSON object even if a local model wrapped it in fences or prose."""
    txt = (raw_text or "").strip()
    if not txt:
        return None
    try:
        obj = json.loads(txt)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(txt[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            return None
    return None


class LLMCoach(PluginBase):
    """Offline AI Wellness Copilot, Voice Controller, and Polymathic Knowledge Engine."""

    name = "LLMCoach"
    description = "100% offline structured JSON voice copilot and polymathic knowledge engine"
    feature_flag = "llm.enabled"

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: Optional[Any] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(config, event_bus, **kwargs)
        self._db = db
        self.endpoint = self._config.get("llm", "endpoint", default="http://localhost:11434")

    def perform_health_check(self) -> ComponentHealth:
        from aura.core.health import SystemHealthInspector
        available = SystemHealthInspector.check_ollama(self.endpoint)
        if available:
            return ComponentHealth(name=self.name, state=HealthState.HEALTHY, message="Ollama server online")
        return ComponentHealth(name=self.name, state=HealthState.DEGRADED, message="Ollama offline; using local copilot engine")

    def _start(self) -> None:
        logger.info("LLMCoach copilot started.")

    def _stop(self) -> None:
        logger.info("LLMCoach copilot stopped.")

    def _collect_context(self) -> Dict[str, Any]:
        """Gather today's biometric and wellness metrics from SQLite safely."""
        if self._db is None:
            return {}
        try:
            summary = self._db.get_today_summary()
            streak = self._db.get_streak("wellness")
            good_s = float(summary.get("good_posture_seconds", 0.0))
            bad_s = float(summary.get("bad_posture_seconds", 0.0))
            tot_s = good_s + bad_s
            posture_pct = int(round((good_s / tot_s) * 100)) if tot_s > 0 else 100
            return {
                "score": int(round(float(summary.get("wellness_score", 0.0)))),
                "posture_pct": posture_pct,
                "good_min": round(good_s / 60.0, 1),
                "bad_min": round(bad_s / 60.0, 1),
                "glasses": int(summary.get("glasses_drunk", 0)),
                "goal": int(self._config.get("hydration", "daily_goal", default=8)),
                "breaks_taken": int(summary.get("breaks_taken", 0)),
                "breaks_skipped": int(summary.get("breaks_skipped", 0)),
                "streak": int(streak.get("current_streak", 0)),
            }
        except Exception:
            return {}

    def _try_math_eval(self, q: str) -> Optional[str]:
        """Evaluate simple spoken or typed arithmetic expressions offline."""
        expr = q.lower()
        expr = re.sub(r"^(?:what is|what's|calculate|compute|solve)\s+", "", expr).strip(" ?.")
        expr = (
            expr.replace("plus", "+")
            .replace("minus", "-")
            .replace("times", "*")
            .replace("multiplied by", "*")
            .replace("divided by", "/")
            .replace("over", "/")
            .replace("to the power of", "**")
        )
        m_sqrt = re.match(r"^(?:the\s+)?square root of\s+(\d+(?:\.\d+)?)$", expr)
        if m_sqrt:
            val = math.sqrt(float(m_sqrt.group(1)))
            ans = int(val) if val.is_integer() else round(val, 4)
            return f"The square root is {ans}."

        if re.fullmatch(r"[\d\s.+\-*/()]+", expr) and any(op in expr for op in "+-*/") and any(c.isdigit() for c in expr):
            try:
                val = eval(expr, {"__builtins__": {}}, {})  # Safe: digits and arithmetic operators only
                ans = int(val) if isinstance(val, float) and val.is_integer() else round(float(val), 4)
                return f"The answer is {ans}."
            except Exception:
                return None
        return None

    def _offline_copilot_engine(self, raw_query: str, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Deterministic offline router producing the exact Aura Copilot JSON contract."""
        normalized = normalize_vosk_asr(raw_query)
        q = normalized.lower().strip()

        def _resp(
            intent: str,
            orb: str,
            spoken: str,
            cmd_name: str = "none",
            params: Optional[Dict[str, Any]] = None,
            confirm: bool = False,
            follow_up: bool = True,
            display: Optional[str] = None,
        ) -> Dict[str, Any]:
            return validate_copilot_payload({
                "intent": intent,
                "orb_state": orb,
                "spoken_response": spoken,
                "display_text": display,
                "command": {"name": cmd_name, "parameters": params or {}},
                "requires_confirmation": confirm,
                "follow_up_listening": follow_up,
            })

        if not q:
            return _resp(
                "clarification",
                "amber",
                "I did not catch that. Ask a question or name an Aura command.",
            )

        # 1. Live Internet / Cloud Privacy Guardrail
        live_terms = (
            "weather", "forecast", "temperature outside", "will it rain",
            "stock price", "share price", "bitcoin price", "crypto price", "nasdaq", "dow jones",
            "breaking news", "latest news", "today's headlines", "current news",
            "live score", "search the web", "search google", "browse the internet",
        )
        if any(t in q for t in live_terms):
            return _resp(
                "knowledge",
                "amber",
                "Aura runs 100 percent offline on Windows for your privacy, so I do not access live weather, news, or market feeds.",
                follow_up=False,
            )

        # 2. Destructive GDPR Data Erase (ALWAYS requires confirmation + red orb)
        q_words = set(re.findall(r"\b\w+\b", q))
        is_gdpr_erase = (
            "gdpr" in q_words
            or bool((q_words & {"erase", "delete", "wipe", "purge"}) and (q_words & {"data", "telemetry", "history", "records"}))
        )
        if is_gdpr_erase:
            return _resp(
                "action",
                "red",
                "Warning. Erasing local wellness data cannot be undone. Say confirm erase to permanently delete your history, or say cancel.",
                cmd_name="gdpr_erase_data",
                params={},
                confirm=True,
                follow_up=True,
            )

        # 3. System Control (mute, unmute, stop_listening, toggle_2d_fallback)
        if any(t in q for t in ("stop listening", "go to sleep", "cancel listening", "never mind")):
            return _resp(
                "action",
                "cyan",
                "Voice listening paused.",
                cmd_name="system_control",
                params={"action": "stop_listening"},
                follow_up=False,
            )
        if any(t in q for t in ("unmute", "turn on voice", "enable audio", "speak aloud")):
            return _resp(
                "action",
                "cyan",
                "Voice responses unmuted.",
                cmd_name="system_control",
                params={"action": "unmute"},
            )
        if any(t in q for t in ("mute", "quiet mode", "silence voice", "be quiet")):
            return _resp(
                "action",
                "cyan",
                "Voice responses muted.",
                cmd_name="system_control",
                params={"action": "mute"},
                follow_up=False,
            )
        if any(t in q for t in ("2d fallback", "2d mode", "low graphics", "toggle 2d", "accessible mode")):
            return _resp(
                "action",
                "cyan",
                "Toggling 2D accessible graphics mode.",
                cmd_name="system_control",
                params={"action": "toggle_2d_fallback"},
            )

        # 4. DND Manual Override
        if any(t in q for t in ("disable dnd", "turn off dnd", "turn off do not disturb", "disable do not disturb", "resume alerts")):
            return _resp(
                "action",
                "cyan",
                "Do not disturb override disabled. Standard reminders are active.",
                cmd_name="set_dnd_override",
                params={"enabled": False},
            )
        if any(t in q for t in ("enable dnd", "turn on dnd", "do not disturb", "dnd override", "suppress alerts", "meeting mode")):
            return _resp(
                "action",
                "amber",
                "Do not disturb override enabled. Intrusive break popups are suppressed.",
                cmd_name="set_dnd_override",
                params={"enabled": True},
            )

        # 5. Export Audit Report (PDF)
        if any(t in q for t in ("export report", "export pdf", "save pdf", "audit report", "weekly pdf", "generate report")):
            return _resp(
                "action",
                "cyan",
                "Exporting your weekly wellness PDF report to your Desktop.",
                cmd_name="export_report",
                params={"format": "pdf"},
            )

        # 6. Posture Actions (calibrate, toggle_ghost_baseline, check_status)
        if any(t in q for t in ("ghost baseline", "ghost overlay", "reference skeleton", "baseline ghost", "toggle ghost")):
            return _resp(
                "action",
                "cyan",
                "Toggling your calibrated ghost baseline overlay in Posture Studio.",
                cmd_name="posture_action",
                params={"action": "toggle_ghost_baseline"},
            )
        if any(t in q for t in ("calibrate", "recalibrate", "set baseline", "save posture baseline")):
            return _resp(
                "action",
                "amber",
                "Starting posture calibration. Sit tall with your shoulders relaxed.",
                cmd_name="posture_action",
                params={"action": "calibrate"},
            )
        if any(t in q for t in ("check my posture", "posture status", "posture check", "am i slouching", "check posture", "how is my posture")):
            pct = metrics.get("posture_pct", 100)
            tone = "cyan" if pct >= 75 else "amber"
            return _resp(
                "hybrid",
                tone,
                f"Your aligned posture rate today is {pct} percent. Keep your ears stacked over your shoulders.",
                cmd_name="posture_action",
                params={"action": "check_status"},
            )

        # 7. Log Hydration (extract ml or glasses)
        if any(t in q for t in ("log water", "log hydration", "drank water", "had water", "add water", "glass of water", "drank a glass")) or re.search(r"\b\d+\s*ml\b", q):
            amt = 250
            m_ml = re.search(r"(\d+)\s*(?:ml|milliliters?)", q)
            m_gl = re.search(r"(\d+)\s*glass", q)
            if m_ml:
                amt = int(m_ml.group(1))
            elif m_gl:
                amt = int(m_gl.group(1)) * 250
            elif "bottle" in q:
                amt = 500
            drank = metrics.get("glasses", 0) + max(1, round(amt / 250))
            goal = metrics.get("goal", 8)
            return _resp(
                "action",
                "cyan",
                f"Logged {amt} milliliters of water. You are at {drank} of {goal} glasses today.",
                cmd_name="log_hydration",
                params={"amount_ml": amt},
            )

        # 8. Wellness Sessions (break, stretch, ocular_relax)
        dur_match = re.search(r"(\d+)\s*(?:minute|min)", q)
        dur_min = int(dur_match.group(1)) if dur_match else 5
        if any(t in q for t in ("ocular relax", "eye relax", "rest my eyes", "eye break", "20 20 20")):
            return _resp(
                "action",
                "cyan",
                "Starting an ocular relaxation session. Look 20 feet away and blink slowly.",
                cmd_name="wellness_session",
                params={"mode": "ocular_relax", "duration_min": dur_match and dur_min or 1},
            )
        if any(t in q for t in ("start stretch", "desk stretch", "stretch session", "neck stretch", "guide me through a stretch")):
            return _resp(
                "action",
                "cyan",
                "Starting a guided cervical and shoulder stretch routine.",
                cmd_name="wellness_session",
                params={"mode": "stretch", "duration_min": dur_min},
            )
        if any(t in q for t in ("take a break", "start break", "wellness break", "movement break")):
            return _resp(
                "action",
                "cyan",
                f"Starting a {dur_min} minute recovery break.",
                cmd_name="wellness_session",
                params={"mode": "break", "duration_min": dur_min},
            )

        # 9. Scene Navigation
        nav_map = [
            (("open posture", "go to posture", "posture scene", "posture studio"), "posture", "Opening Posture Studio."),
            (("open hydration", "go to hydration", "hydration scene", "water tracker"), "hydration", "Opening Hydration coaching."),
            (("open analytics", "go to analytics", "show analytics", "charts"), "analytics", "Opening Wellness Analytics."),
            (("open break", "go to break", "break timer", "breaks scene"), "break", "Opening the Break timer."),
            (("open stretch", "go to stretch", "stretch studio"), "stretch", "Opening Desk Stretch Studio."),
            (("open achievements", "open trophies", "go to trophies", "milestones"), "achievements", "Opening Milestones and Trophies."),
            (("open settings", "go to settings", "preferences"), "settings", "Opening System Settings."),
            (("open orb", "go to orb", "open dashboard", "go home", "dashboard"), "orb", "Opening the Aura Core hub."),
        ]
        for triggers, target_scene, msg in nav_map:
            if any(t in q for t in triggers):
                return _resp(
                    "action",
                    "cyan",
                    msg,
                    cmd_name="navigate_scene",
                    params={"scene": target_scene},
                )

        # 10. Pure Knowledge / Polymathic & Ergonomic Reasoning Mode (command: none)
        math_ans = self._try_math_eval(q)
        if math_ans:
            return _resp("knowledge", "cyan", math_ans)

        # Coding & Computer Science knowledge
        if "binary search" in q:
            return _resp(
                "knowledge",
                "cyan",
                "Binary search finds an item in a sorted array by repeatedly halving the search interval. It runs in logarithmic O of log n time and constant O of 1 space.",
            )
        if "big o" in q or "time complexity" in q:
            return _resp(
                "knowledge",
                "cyan",
                "Big O notation describes how an algorithm's runtime or memory scales as input size grows. Hash table lookups average O of 1, binary search is O of log n, and quicksort averages O of n log n.",
            )
        if "recursion" in q:
            return _resp(
                "knowledge",
                "cyan",
                "Recursion is when a function solves a problem by calling itself on smaller inputs until reaching a base case. Without a base case, it overflows the call stack.",
            )
        if "git" in q and ("rebase" in q or "merge" in q):
            return _resp(
                "knowledge",
                "cyan",
                "Git merge joins two branches with a merge commit preserving history, whereas git rebase replays your commits onto a new base for a linear history.",
            )
        if "python" in q and ("gil" in q or "global interpreter lock" in q):
            return _resp(
                "knowledge",
                "cyan",
                "Python's Global Interpreter Lock allows only one thread to execute Python bytecodes at a time per process. Use multiprocessing or native extensions for CPU-bound parallelism.",
            )
        if "rest" in q and "api" in q:
            return _resp(
                "knowledge",
                "cyan",
                "A REST API uses stateless HTTP requests like GET, POST, PUT, and DELETE to manipulate resources represented as JSON or XML.",
            )
        if "sql" in q and "join" in q:
            return _resp(
                "knowledge",
                "cyan",
                "An INNER JOIN returns rows matching in both tables, while a LEFT JOIN returns every row from the left table with nulls where the right table has no match.",
            )

        # Science & General Knowledge
        if "speed of light" in q:
            return _resp(
                "knowledge",
                "cyan",
                "Light travels in a vacuum at 299,792,458 meters per second, or roughly 300,000 kilometers per second.",
            )
        if "photosynthesis" in q:
            return _resp(
                "knowledge",
                "cyan",
                "Photosynthesis converts light energy, water, and carbon dioxide into glucose and oxygen inside plant chloroplasts.",
            )
        if "mitochondria" in q or "atp" in q:
            return _resp(
                "knowledge",
                "cyan",
                "Mitochondria generate adenosine triphosphate through oxidative phosphorylation, supplying chemical energy for cellular work.",
            )
        if "newton" in q and "law" in q:
            return _resp(
                "knowledge",
                "cyan",
                "Newton's three laws state that objects maintain velocity unless acted on by a force, force equals mass times acceleration, and every action has an equal and opposite reaction.",
            )
        if "dna" in q:
            return _resp(
                "knowledge",
                "cyan",
                "DNA is a double-helix polymer of nucleotides encoding genetic instructions using adenine, thymine, cytosine, and guanine base pairs.",
            )

        # Ergonomic & Biometric Clinical Knowledge
        posture_pct = metrics.get("posture_pct")
        score = metrics.get("score")
        glasses = metrics.get("glasses")
        goal = metrics.get("goal", 8)
        breaks_taken = metrics.get("breaks_taken")

        if any(k in q for k in ("neck", "cervical", "slouch", "back", "spine", "shoulder", "ache", "pain", "load")):
            ctx_note = f" Today your aligned posture rate is {posture_pct}%." if posture_pct is not None else ""
            tone = "amber" if (posture_pct is not None and posture_pct < 70) else "cyan"
            return _resp(
                "knowledge",
                tone,
                f"Each 15° of forward head tilt roughly doubles cervical load toward 12–18 kg.{ctx_note} Tuck your chin slightly back, relax your shoulders down, and raise your screen.",
            )

        if any(k in q for k in ("eye", "blink", "blur", "strain", "headache", "dry", "vision", "screen")):
            brk_note = f" You have completed {breaks_taken} recovery breaks today." if breaks_taken is not None else ""
            return _resp(
                "knowledge",
                "cyan",
                f"Digital eye strain drops sharply when blinking stays above 15 times per minute.{brk_note} Focus 20 feet away for 20 seconds every 20 minutes.",
            )

        if any(k in q for k in ("water", "hydration", "drink", "thirst", "disc", "glass")):
            if glasses is not None:
                rem = max(0, goal - glasses)
                tone = "amber" if rem > 4 else "cyan"
                return _resp(
                    "knowledge",
                    tone,
                    f"You've logged {glasses}/{goal} glasses today ({rem} remaining). Steady hydration preserves spinal disc elasticity and focus.",
                )
            return _resp(
                "knowledge",
                "cyan",
                "Aim for one 250 milliliter glass every 45 minutes to keep spinal discs hydrated and prevent afternoon fatigue.",
            )

        if any(k in q for k in ("monitor", "desk", "chair", "laptop", "height", "setup", "ergonomic", "keyboard", "wrist", "position")):
            return _resp(
                "knowledge",
                "cyan",
                "Place the top third of your display at eye level 50 to 70 centimeters away. Keep thighs parallel to the floor, feet flat, and elbows near 90 degrees with neutral wrists.",
            )

        if any(k in q for k in ("focus", "tired", "fatigue", "sleep", "drowsy", "energy", "pomodoro", "sprint", "score", "summary", "how am i")):
            if score is not None:
                tone = "red" if score < 35 else ("amber" if score < 65 else "cyan")
                return _resp(
                    "knowledge",
                    tone,
                    f"Your Wellness Score is {score} out of 100 with {posture_pct}% posture alignment, {glasses} of {goal} glasses of water, and {breaks_taken} breaks. Pair 25-minute focus sprints with brief standing stretches.",
                )
            return _resp(
                "knowledge",
                "cyan",
                "Pair 25-minute deep focus blocks with a 20-second visual reset and upright nasal breathing to sustain cognitive stamina.",
            )

        if score is not None:
            return _resp(
                "knowledge",
                "cyan",
                f"Aura is running 100 percent offline. Today's score is {score} out of 100 with {posture_pct}% aligned posture and {glasses} of {goal} glasses of water.",
            )

        return _resp("knowledge", "cyan", FALLBACK_COACHING_RESPONSES[0])

    def process_copilot_turn(
        self,
        user_utterance: str,
        context_metrics: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a full Aura Copilot turn and return a validated strict JSON dictionary."""
        metrics = context_metrics if context_metrics is not None else self._collect_context()
        normalized_input = normalize_vosk_asr(user_utterance)

        # Always enforce offline live-data refusal & GDPR safety deterministically first
        lower_q = normalized_input.lower()
        q_tokens = set(re.findall(r"\b\w+\b", lower_q))
        if "gdpr" in q_tokens or ((q_tokens & {"erase", "delete", "wipe", "purge"}) and (q_tokens & {"data", "telemetry", "history", "records"})):
            return self._offline_copilot_engine(normalized_input, metrics)

        if self.is_enabled_in_config():
            try:
                ctx_str = json.dumps(metrics) if metrics else "{}"
                model_name = str(self._config.get("llm", "model", default="llama3")) if self._config else "llama3"
                payload = json.dumps({
                    "model": model_name,
                    "system": AURA_COPILOT_SYSTEM_PROMPT,
                    "prompt": f"Local telemetry context: {ctx_str}\nUser utterance: {normalized_input}",
                    "format": "json",
                    "stream": False,
                }).encode("utf-8")
                req = urllib.request.Request(
                    f"{self.endpoint}/api/generate",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=4.0) as resp:
                    if resp.status == 200:
                        body = json.loads(resp.read().decode("utf-8"))
                        parsed = _extract_json_object(body.get("response", ""))
                        if parsed is not None:
                            return validate_copilot_payload(parsed)
            except Exception as exc:
                logger.debug("Ollama copilot inference unavailable (%s); using offline copilot engine.", exc)

        return self._offline_copilot_engine(normalized_input, metrics)

    def get_advice(self, user_query: str, context_metrics: Optional[Dict[str, Any]] = None) -> str:
        """Return display or spoken response text for UI coaching cards and Q&A."""
        turn = self.process_copilot_turn(user_query, context_metrics=context_metrics)
        return turn.get("display_text") or turn["spoken_response"]
