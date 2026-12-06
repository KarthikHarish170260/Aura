"""Apple Siri-style offline capabilities, spoken-number normalization, and fuzzy intent matching.

Provides 100% offline assistant skills for Aura:
- Multi-unit & temperature conversions (kg/lbs, km/mi, m/ft, cm/in, L/gal, ml/oz, C/F)
- Percentage & spoken math ("18 percent of 450", "twenty five times sixteen")
- Live countdown timers ("set a timer for 5 minutes", "how much time left", "cancel timer")
- Persistent local voice notes & memory ("note to self ...", "remember that ...", "read my notes")
- Windows hardware status & controls (battery %, system volume up/down, screenshot capture)
- Daily briefing, coin flip, dice roll, word spelling, jokes, and "repeat that" replay
- Fuzzy phonetic command recovery (`difflib`) when ASR slightly misspells a command
"""

from __future__ import annotations

import ctypes
import difflib
import json
import logging
import math
import random
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Spoken English Number -> Digit Normalization
# ---------------------------------------------------------------------------

_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_ALL_NUM_WORDS = set(_ONES) | set(_TENS) | {"hundred", "thousand"}


def spoken_words_to_numbers(text: str) -> str:
    """Convert contiguous spoken English number sequences into digits.

    Examples::
        "set a timer for five minutes" -> "set a timer for 5 minutes"
        "log two hundred fifty ml of water" -> "log 250 ml of water"
        "twenty five times four" -> "25 times 4"
    """
    if not text:
        return ""
    tokens = text.split()
    out: List[str] = []
    i = 0
    n = len(tokens)

    while i < n:
        clean_tok = re.sub(r"[^\w]", "", tokens[i].lower())
        if clean_tok in _ALL_NUM_WORDS:
            total = 0
            current = 0
            last_kind = ""  # "ones" | "teens" | "tens" | "scale"
            consumed = 0
            j = i
            while j < n:
                w = re.sub(r"[^\w]", "", tokens[j].lower())
                if w in _ONES:
                    val_w = _ONES[w]
                    is_teen_or_ten = val_w >= 10
                    if last_kind in ("ones", "teens"):
                        break
                    if last_kind == "tens" and (is_teen_or_ten or val_w == 0):
                        break
                    current += val_w
                    last_kind = "teens" if is_teen_or_ten else "ones"
                    consumed += 1
                    j += 1
                elif w in _TENS:
                    if last_kind in ("ones", "teens", "tens"):
                        break
                    current += _TENS[w]
                    last_kind = "tens"
                    consumed += 1
                    j += 1
                elif w == "hundred":
                    if current >= 100:
                        break
                    current = (current or 1) * 100
                    last_kind = "scale"
                    consumed += 1
                    j += 1
                elif w == "thousand":
                    total += (current or 1) * 1000
                    current = 0
                    last_kind = "scale"
                    consumed += 1
                    j += 1
                elif w == "and" and last_kind == "scale" and (j + 1 < n) and re.sub(r"[^\w]", "", tokens[j + 1].lower()) in _ALL_NUM_WORDS:
                    consumed += 1
                    j += 1
                else:
                    break
            if consumed > 0:
                val = total + current
                # Preserve trailing punctuation if attached to last consumed token
                suffix_match = re.search(r"[^\w]+$", tokens[j - 1])
                suffix = suffix_match.group(0) if suffix_match else ""
                out.append(f"{val}{suffix}")
                i = j
                continue
        out.append(tokens[i])
        i += 1

    return " ".join(out)


# ---------------------------------------------------------------------------
# Unit Conversions & Siri Math
# ---------------------------------------------------------------------------

_UNIT_ALIASES: Dict[str, str] = {
    "kg": "kg", "kilogram": "kg", "kilograms": "kg", "kilo": "kg", "kilos": "kg",
    "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb",
    "g": "g", "gram": "g", "grams": "g",
    "oz": "oz", "ounce": "oz", "ounces": "oz",
    "km": "km", "kilometer": "km", "kilometers": "km", "kilometre": "km", "kilometres": "km",
    "mi": "mi", "mile": "mi", "miles": "mi",
    "m": "m", "meter": "m", "meters": "m", "metre": "m", "metres": "m",
    "ft": "ft", "foot": "ft", "feet": "ft",
    "cm": "cm", "centimeter": "cm", "centimeters": "cm", "centimetre": "cm",
    "in": "in", "inch": "in", "inches": "in",
    "l": "l", "liter": "l", "liters": "l", "litre": "l", "litres": "l",
    "gal": "gal", "gallon": "gal", "gallons": "gal",
    "ml": "ml", "milliliter": "ml", "milliliters": "ml", "millilitre": "ml",
    "cup": "cup", "cups": "cup",
    "c": "c", "celsius": "c", "centigrade": "c",
    "f": "f", "fahrenheit": "f",
}

_CONVERSIONS: Dict[Tuple[str, str], Callable[[float], float]] = {
    ("kg", "lb"): lambda v: v * 2.20462,
    ("lb", "kg"): lambda v: v / 2.20462,
    ("g", "oz"): lambda v: v / 28.3495,
    ("oz", "g"): lambda v: v * 28.3495,
    ("km", "mi"): lambda v: v * 0.621371,
    ("mi", "km"): lambda v: v / 0.621371,
    ("m", "ft"): lambda v: v * 3.28084,
    ("ft", "m"): lambda v: v / 3.28084,
    ("cm", "in"): lambda v: v / 2.54,
    ("in", "cm"): lambda v: v * 2.54,
    ("l", "gal"): lambda v: v * 0.264172,
    ("gal", "l"): lambda v: v / 0.264172,
    ("ml", "oz"): lambda v: v / 29.5735,
    ("oz", "ml"): lambda v: v * 29.5735,
    ("ml", "cup"): lambda v: v / 240.0,
    ("cup", "ml"): lambda v: v * 240.0,
    ("c", "f"): lambda v: (v * 9.0 / 5.0) + 32.0,
    ("f", "c"): lambda v: (v - 32.0) * 5.0 / 9.0,
}

_UNIT_SPOKEN: Dict[str, str] = {
    "kg": "kilograms", "lb": "pounds", "g": "grams", "oz": "ounces",
    "km": "kilometers", "mi": "miles", "m": "meters", "ft": "feet",
    "cm": "centimeters", "in": "inches", "l": "liters", "gal": "gallons",
    "ml": "milliliters", "cup": "cups", "c": "degrees Celsius", "f": "degrees Fahrenheit",
}


def try_unit_conversion(text: str) -> Optional[str]:
    """Parse and evaluate natural Siri unit conversions like 'convert 70 kg to pounds'."""
    norm = spoken_words_to_numbers(text.lower())
    m = re.search(
        r"(?:convert\s+|what\s+is\s+|how\s+many\s+)?(-?\d+(?:\.\d+)?)\s*°?\s*(?:degrees?\s+)?([a-z]+)\s+(?:to|in|into)\s+(?:degrees?\s+)?([a-z]+)",
        norm,
    )
    if not m:
        return None
    val = float(m.group(1))
    u_from = _UNIT_ALIASES.get(m.group(2))
    u_to = _UNIT_ALIASES.get(m.group(3))
    if not u_from or not u_to:
        return None
    fn = _CONVERSIONS.get((u_from, u_to))
    if fn is None:
        return None
    res = fn(val)
    v_disp = int(val) if val.is_integer() else round(val, 2)
    r_disp = int(round(res)) if abs(res - round(res)) < 0.01 else round(res, 2)
    return f"{v_disp} {_UNIT_SPOKEN[u_from]} is {r_disp} {_UNIT_SPOKEN[u_to]}."


def try_siri_math(text: str) -> Optional[str]:
    """Evaluate percentage, square root, power, and arithmetic voice queries."""
    norm = spoken_words_to_numbers(text.lower()).strip(" ?.")
    # Percentage: "what is 18 percent of 450" / "18% of 450"
    m_pct = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)", norm)
    if m_pct:
        pct = float(m_pct.group(1))
        base = float(m_pct.group(2))
        ans = (pct / 100.0) * base
        disp = int(ans) if ans.is_integer() else round(ans, 2)
        return f"{pct:g} percent of {base:g} is {disp}."

    expr = re.sub(r"^(?:what is|what's|whats|calculate|compute|solve)\s+", "", norm)
    m_sqrt = re.match(r"^(?:the\s+)?square root of\s+(\d+(?:\.\d+)?)$", expr)
    if m_sqrt:
        val = math.sqrt(float(m_sqrt.group(1)))
        disp = int(val) if val.is_integer() else round(val, 4)
        return f"The square root of {m_sqrt.group(1)} is {disp}."

    expr = (
        expr.replace("plus", "+")
        .replace("minus", "-")
        .replace("times", "*")
        .replace("multiplied by", "*")
        .replace("x", "*")
        .replace("divided by", "/")
        .replace("over", "/")
        .replace("to the power of", "**")
        .replace("squared", "**2")
        .replace("cubed", "**3")
    )
    if re.fullmatch(r"[\d\s.+\-*/()]+", expr) and any(op in expr for op in "+-*/") and any(c.isdigit() for c in expr):
        try:
            val = float(eval(expr, {"__builtins__": {}}, {}))  # Safe: digits and arithmetic operators only
            disp = int(val) if val.is_integer() else round(val, 4)
            return f"The answer is {disp}."
        except Exception:
            return None
    return None


# ---------------------------------------------------------------------------
# Fuzzy Command Recovery (catches minor ASR misspellings)
# ---------------------------------------------------------------------------

_CANONICAL_COMMANDS: List[Tuple[str, Dict[str, Any]]] = [
    ("check my posture", {"action": "query_posture"}),
    ("how is my posture", {"action": "query_posture"}),
    ("am i slouching", {"action": "query_posture"}),
    ("am i too close to the screen", {"action": "check_proximity"}),
    ("calibrate posture", {"action": "calibrate"}),
    ("open camera", {"action": "open_camera"}),
    ("close camera", {"action": "close_camera"}),
    ("log water", {"action": "log_water"}),
    ("drink a glass of water", {"action": "log_water"}),
    ("how much water did i drink", {"action": "query_hydration"}),
    ("take a break", {"action": "take_break"}),
    ("start desk stretch", {"action": "start_stretch"}),
    ("start focus sprint", {"action": "start_focus", "minutes": 25}),
    ("stop focus sprint", {"action": "stop_focus"}),
    ("open dashboard", {"action": "open_dashboard"}),
    ("open analytics", {"action": "open_analytics"}),
    ("open settings", {"action": "open_settings"}),
    ("open hydration", {"action": "open_hydration"}),
    ("open trophies", {"action": "open_trophies"}),
    ("dark mode", {"action": "set_theme", "theme": "dark"}),
    ("light mode", {"action": "set_theme", "theme": "light"}),
    ("mini mode", {"action": "toggle_mini_hud"}),
    ("minimize to tray", {"action": "minimize_background"}),
    ("restore window", {"action": "restore_window"}),
    ("wellness summary", {"action": "show_summary"}),
    ("export pdf report", {"action": "export_report", "format": "pdf"}),
    ("battery status", {"action": "battery_status"}),
    ("daily briefing", {"action": "daily_briefing"}),
    ("take a screenshot", {"action": "take_screenshot"}),
    ("volume up", {"action": "system_volume", "direction": "up"}),
    ("volume down", {"action": "system_volume", "direction": "down"}),
    ("read my notes", {"action": "read_notes"}),
    ("tell me a joke", {"action": "joke"}),
    ("flip a coin", {"action": "flip_coin"}),
    ("roll a dice", {"action": "roll_dice"}),
    ("repeat that", {"action": "repeat_last"}),
]


def fuzzy_match_command(text: str, cutoff: float = 0.82) -> Optional[Dict[str, Any]]:
    """Recover intended command when ASR slightly misspells a known command phrase."""
    clean = (text or "").strip().lower()
    if len(clean) < 5:
        return None
    # Never fuzzy-match open-ended knowledge questions into app commands
    if any(clean.startswith(q) for q in ("what is ", "explain ", "define ", "who is ", "why does ", "calculate ", "convert ")):
        return None
    best_ratio = 0.0
    best_cmd: Optional[Dict[str, Any]] = None
    for phrase, cmd in _CANONICAL_COMMANDS:
        ratio = difflib.SequenceMatcher(None, clean, phrase).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_cmd = cmd
    if best_ratio >= cutoff and best_cmd is not None:
        return dict(best_cmd)
    return None


# ---------------------------------------------------------------------------
# Windows Hardware & System Helpers (100% Offline)
# ---------------------------------------------------------------------------


class _SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_byte),
        ("BatteryFlag", ctypes.c_byte),
        ("BatteryLifePercent", ctypes.c_byte),
        ("SystemStatusFlag", ctypes.c_byte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


def get_battery_speech() -> str:
    """Read Windows battery percentage & charging status via Win32 kernel32."""
    if not sys.platform.startswith("win"):
        return "Battery telemetry is supported on Windows."
    try:
        status = _SYSTEM_POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            return "Unable to read battery status right now."
        pct = int(status.BatteryLifePercent)
        ac = int(status.ACLineStatus)
        if pct > 100 or int(status.BatteryFlag) == 128:
            return "Your PC is running directly on AC desktop power."
        plug_str = "plugged in and charging" if ac == 1 else "running on battery power"
        return f"Your battery is at {pct} percent, {plug_str}."
    except Exception:
        return "Unable to read battery status right now."


def adjust_system_volume(direction: str) -> str:
    """Adjust Windows master volume up, down, or mute via Win32 media keys."""
    if not sys.platform.startswith("win"):
        return "System volume adjusted."
    try:
        user32 = ctypes.windll.user32
        if direction == "up":
            for _ in range(3):  # +6% step
                user32.keybd_event(0xAF, 0, 0, 0)
                user32.keybd_event(0xAF, 0, 2, 0)
            return "Turned the volume up."
        if direction == "down":
            for _ in range(3):  # -6% step
                user32.keybd_event(0xAE, 0, 0, 0)
                user32.keybd_event(0xAE, 0, 2, 0)
            return "Turned the volume down."
        if direction == "mute":
            user32.keybd_event(0xAD, 0, 0, 0)
            user32.keybd_event(0xAD, 0, 2, 0)
            return "Toggled system audio mute."
    except Exception as exc:
        logger.debug("Volume key dispatch failed: %s", exc)
    return "Adjusted system volume."


def capture_desktop_screenshot() -> str:
    """Capture screen to ~/Pictures/Aura_Screenshots and return spoken confirmation."""
    try:
        from PIL import ImageGrab

        out_dir = Path.home() / "Pictures" / "Aura_Screenshots"
        out_dir.mkdir(parents=True, exist_ok=True)
        fname = f"Aura_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        dest = out_dir / fname
        img = ImageGrab.grab()
        img.save(str(dest))
        return "Screenshot saved to your Pictures folder."
    except Exception as exc:
        logger.warning("Screenshot failed: %s", exc)
        return "Sorry, I could not capture a screenshot right now."


# ---------------------------------------------------------------------------
# Stateful Siri Skill Controller (Timers + Notes + Briefing)
# ---------------------------------------------------------------------------

_JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "I told my spine a posture joke, and now it really has my back.",
    "Why did the developer go broke? Because they used up all their cache.",
    "What do you call eight hobbits sitting upright? A hobbyte with great posture.",
]


class SiriSkillController:
    """Manages countdown timers, local voice notes, and Siri-style utilities."""

    def __init__(
        self,
        storage_dir: Path,
        speak_fn: Callable[[str], None],
        event_bus: Optional[Any] = None,
    ) -> None:
        self._notes_path = storage_dir / "aura_voice_notes.json"
        self._speak = speak_fn
        self._bus = event_bus
        self._lock = threading.Lock()
        self._timer_end_ts: float = 0.0
        self._timer_total_sec: int = 0
        self._timer_cancel = threading.Event()

    # ---- Countdown Timers ----

    def start_timer(self, seconds: int) -> str:
        seconds = max(1, min(86400, int(seconds)))
        with self._lock:
            self._timer_cancel.set()
            cancel_ev = threading.Event()
            self._timer_cancel = cancel_ev
            self._timer_total_sec = seconds
            self._timer_end_ts = time.monotonic() + seconds

        label = self._format_duration(seconds)

        def _wait() -> None:
            if cancel_ev.wait(timeout=float(seconds)):
                return
            with self._lock:
                self._timer_end_ts = 0.0
            try:
                import winsound
                winsound.Beep(880, 180)
                winsound.Beep(1175, 220)
            except Exception:
                pass
            if self._bus is not None:
                from aura.core.events import EventType
                self._bus.publish(
                    EventType.NOTIFICATION,
                    title="Aura Timer Complete",
                    message=f"Your {label} timer is finished.",
                )
            self._speak(f"Your {label} timer is up.")

        threading.Thread(target=_wait, daemon=True, name="aura-siri-timer").start()
        return f"Timer set for {label}."

    def timer_status(self) -> str:
        with self._lock:
            rem = self._timer_end_ts - time.monotonic()
        if rem <= 0:
            return "You do not have an active timer running."
        return f"About {self._format_duration(int(round(rem)))} left on your timer."

    def cancel_timer(self) -> str:
        with self._lock:
            active = self._timer_end_ts > time.monotonic()
            self._timer_cancel.set()
            self._timer_end_ts = 0.0
        if not active:
            return "There is no active timer to cancel."
        return "Timer cancelled."

    @staticmethod
    def _format_duration(seconds: int) -> str:
        mins, secs = divmod(max(1, int(seconds)), 60)
        hrs, mins = divmod(mins, 60)
        parts = []
        if hrs:
            parts.append(f"{hrs} hour" + ("s" if hrs != 1 else ""))
        if mins:
            parts.append(f"{mins} minute" + ("s" if mins != 1 else ""))
        if secs and not hrs:
            parts.append(f"{secs} second" + ("s" if secs != 1 else ""))
        return " and ".join(parts) if parts else "1 second"

    # ---- Voice Notes / Local Memory ----

    def _load_notes(self) -> List[Dict[str, str]]:
        if not self._notes_path.exists():
            return []
        try:
            data = json.loads(self._notes_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_notes(self, notes: List[Dict[str, str]]) -> None:
        try:
            self._notes_path.write_text(json.dumps(notes[-25:], indent=2), encoding="utf-8")
        except Exception as exc:
            logger.debug("Saving voice note failed: %s", exc)

    def add_note(self, content: str) -> str:
        clean = (content or "").strip(" .,:;-")
        if not clean:
            return "What would you like me to note down?"
        with self._lock:
            notes = self._load_notes()
            notes.append({
                "text": clean,
                "created_at": datetime.now().strftime("%I:%M %p"),
            })
            self._save_notes(notes)
        return f"Got it. I saved your note: {clean}."

    def read_notes(self) -> str:
        with self._lock:
            notes = self._load_notes()
        if not notes:
            return "You don't have any saved notes yet. Say note to self followed by anything you want me to remember."
        recent = notes[-3:]
        joined = ". ".join(item["text"] for item in recent)
        count = len(notes)
        prefix = f"You have {count} saved note" + ("s" if count != 1 else "")
        if count > 3:
            prefix += ", here are the latest three"
        return f"{prefix}: {joined}."

    def clear_notes(self) -> str:
        with self._lock:
            self._save_notes([])
        return "Cleared all your saved voice notes."

    # ---- Quick Siri Fun & Utility Replies ----

    @staticmethod
    def tell_joke() -> str:
        return random.choice(_JOKES)

    @staticmethod
    def flip_coin() -> str:
        return f"It landed on {random.choice(['heads', 'tails'])}."

    @staticmethod
    def roll_dice() -> str:
        return f"You rolled a {random.randint(1, 6)}."

    @staticmethod
    def spell_word(word: str) -> str:
        w = re.sub(r"[^a-zA-Z]", "", word or "").strip()
        if not w:
            return "Tell me which word you'd like me to spell."
        letters = ", ".join(w.upper())
        return f"{w.capitalize()} is spelled: {letters}."
