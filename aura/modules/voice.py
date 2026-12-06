"""Offline voice assistant for Aura using Vosk STT and pyttsx3 TTS.

Supports continuous wake-word listening and push-to-talk, with keyword-based
command parsing that dispatches actions through the
:class:`~aura.core.events.EventBus`.
"""

from __future__ import annotations

import json
import logging
import math
import os
import queue
import random
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np

from aura.core.config import AuraConfig
from aura.core.events import EventBus, EventType
from aura.core.exceptions import VoiceError

logger = logging.getLogger(__name__)

# Default model path (relative to project root)
_DEFAULT_MODEL_PATH = os.path.join("models", "vosk-model-small-en-us-0.15")


# ===================================================================
# Module-level command parser & wake-word matcher (unit-testable)
# ===================================================================


def check_wake_word(text: str, custom_wake: str = "aura") -> tuple[bool, str]:
    """Check if *text* contains the wake word or recognized phonetic variants.

    Supports phonetic variations that offline Vosk models commonly produce
    for 'Aura' (e.g. 'ora', 'aurora', 'laura', 'or a', 'our a', 'arra', 'arrow', 'era').

    Args:
        text: Transcribed utterance string.
        custom_wake: User configured wake word (default: "aura").

    Returns:
        A tuple of ``(matched, remainder_text)``. If matched, the wake word
        phrase is stripped out and the remaining command text is returned.
    """
    clean = text.strip().lower()
    if not clean:
        return False, ""

    cw = custom_wake.strip().lower()
    candidates = [
        f"hey {cw}", f"ok {cw}", f"okay {cw}", f"hi {cw}", cw
    ]
    if cw in ("aura", "ora", "aurora"):
        candidates.extend([
            "hey aura", "ok aura", "okay aura", "hi aura",
            "hey ora", "ok ora", "okay ora", "hi ora",
            "hey aurora", "ok aurora", "hi aurora",
            "hey laura", "ok laura", "hi laura",
            "hey horror", "ok horror", "horror",
            "hey order", "ok order",
            "he oughta", "hey oughta", "oughta",
            "aura", "ora", "aurora", "laura", "fiona", "or a", "our a", "arra", "arrow", "era"
        ])

    # Sort candidates by length descending so longer phrases match first
    candidates = sorted(list(dict.fromkeys(candidates)), key=len, reverse=True)

    for cand in candidates:
        pattern = r"\b" + re.escape(cand) + r"\b"
        match = re.search(pattern, clean)
        if match:
            # Strip matched wake word
            remainder = (clean[:match.start()] + " " + clean[match.end():]).strip()
            remainder = re.sub(r"\s+", " ", remainder).strip()
            return True, remainder

    return False, clean


def clean_utterance(text: str) -> str:
    """Strip common polite conversational filler prefixes, repair Vosk slips, and convert number words."""
    from aura.modules.llm_coach import normalize_vosk_asr
    from aura.modules.siri_skills import spoken_words_to_numbers

    t = normalize_vosk_asr(text).strip().lower()
    prefixes = [
        r"^can you please\s+", r"^could you please\s+", r"^can you\s+", r"^could you\s+",
        r"^please\s+", r"^will you\s+", r"^would you\s+", r"^tell me\s+", r"^i want to\s+",
        r"^i want you to\s+", r"^help me\s+", r"^let me\s+", r"^how about\s+",
        r"^just\s+", r"^kindly\s+", r"^aura\s+", r"^hey\s+", r"^ok\s+", r"^okay\s+",
    ]
    for p in prefixes:
        t = re.sub(p, "", t)
    return spoken_words_to_numbers(t).strip()


def parse_command(text: str) -> Dict[str, Any]:
    """Parse a voice utterance into a structured command dictionary.

    Args:
        text: Transcribed text (lowercase, stripped).

    Returns:
        A dictionary with at least an ``action`` key.
    """
    raw = text.strip().lower()
    if not raw:
        return {"action": "unknown"}

    text = clean_utterance(raw)
    if not text:
        text = raw

    words = set(re.findall(r"\b\w+\b", text))
    raw_words = set(re.findall(r"\b\w+\b", raw))

    # 0. Siri Timers & Focus Cancel (checked before generic 'cancel' keyword)
    if any(kw in text for kw in ("cancel timer", "stop timer", "clear timer", "delete timer", "cancel my timer")):
        return {"action": "cancel_timer"}
    if any(kw in text for kw in ("timer status", "time left on timer", "how much time is left", "how much time left", "check timer", "remaining timer")):
        return {"action": "timer_status"}
    m_tmr = re.search(
        r"(?:set\s+(?:a\s+)?)?timer\s+(?:for\s+)?(\d+)\s*(hour|hours|hr|hrs|minute|minutes|min|mins|second|seconds|sec|secs)",
        text,
    )
    if not m_tmr:
        m_tmr = re.search(
            r"(?:set\s+(?:a\s+)?)?(\d+)\s*(hour|hours|hr|hrs|minute|minutes|min|mins|second|seconds|sec|secs)\s+timer",
            text,
        )
    if m_tmr:
        qty = int(m_tmr.group(1))
        unit = m_tmr.group(2)
        mult = 3600 if unit.startswith("h") else (60 if unit.startswith("m") else 1)
        return {"action": "set_timer", "seconds": max(1, qty * mult)}
    if any(kw in text for kw in ("stop focus", "end focus", "cancel focus", "exit focus", "finish focus")):
        return {"action": "stop_focus"}

    # 0b. Explicit Note-Taking & Word Spelling (before domain keyword rules so 'spell posture' or 'note to self drink water' aren't hijacked)
    m_note_early = re.match(r"^(?:note to self|take a note|save a note|add a note|remember that|remember to|jot down)\b[\s,:-]*(.+)$", raw)
    if not m_note_early:
        m_note_early = re.match(r"^(?:note to self|take a note|save a note|add a note|remember that|remember to|jot down)\b[\s,:-]*(.+)$", text)
    if m_note_early and m_note_early.group(1).strip():
        return {"action": "add_note", "note": m_note_early.group(1).strip()}

    m_spell_early = re.match(r"^(?:how do you spell|spell the word|spell)\s+([a-zA-Z]+)$", text)
    if m_spell_early:
        return {"action": "spell_word", "word": m_spell_early.group(1)}

    # 1. Cancel / Dismiss / Stop listening
    if any(kw in text for kw in ("cancel", "never mind", "stop listening", "dismiss", "forget it", "shut up", "be quiet", "stop speaking", "stop talking", "shush")):
        return {"action": "cancel"}

    # 2. Camera Controls (Strict order: close before open to avoid false positives)
    cam_terms = ("camera", "video", "cam", "webcam", "feed", "preview", "hud")
    close_terms = ("close", "stop", "hide", "shut", "turn off", "disable", "exit", "dismiss", "kill")
    open_terms = ("open", "show", "view", "start", "see", "turn on", "enable", "launch", "display")

    if any(w in text for w in close_terms) and any(c in text for c in cam_terms):
        return {"action": "close_camera"}
    if any(w in text for w in open_terms) and any(c in text for c in cam_terms):
        return {"action": "open_camera"}
    if text in ("camera", "posture camera", "webcam", "live camera", "camera hud", "open camera", "show camera"):
        return {"action": "open_camera"}

    # 3. Posture Calibration & Ghost Baseline
    if any(kw in text for kw in ("ghost baseline", "toggle ghost", "ghost overlay", "reference skeleton", "baseline ghost")):
        return {"action": "toggle_ghost_baseline"}
    if any(kw in text for kw in ("calibrate", "calibration", "baseline", "recalibrate", "re-calibrate", "reset posture", "save posture", "set baseline")):
        return {"action": "calibrate"}

    # 4. Posture Start / Stop
    if any(kw in text for kw in ("start posture", "enable posture", "turn on posture", "start posture tracking", "start monitoring posture", "track posture")):
        return {"action": "start_posture"}
    if any(kw in text for kw in ("stop posture", "disable posture", "turn off posture", "stop posture tracking", "stop monitoring posture", "stop tracking posture")):
        return {"action": "stop_posture"}

    # 5. Screen Distance / Proximity Check
    if any(kw in text for kw in (
        "am i too close", "screen distance", "am i bent towards the screen",
        "distance check", "proximity check", "am i leaning in", "screen proximity",
        "too close to screen", "distance to screen", "check distance", "how close am i",
        "am i too close to the screen", "am i leaning towards screen", "am i leaning forward"
    )) or ((words & {"distance", "proximity", "close"}) and (words & {"screen", "monitor", "laptop", "display", "check"})):
        return {"action": "check_proximity"}

    # 6. Posture Queries (Siri style - fuzzy matching & token boundary safe)
    if words & {"slouch", "slouching", "slouched"}:
        return {"action": "query_posture"}
    if any(kw in text for kw in (
        "how is my posture", "am i slouching", "check my posture", "posture check",
        "posture status", "check posture", "am i sitting straight", "am i sitting upright",
        "check my alignment", "how is my alignment", "how is my spine", "how's my posture",
        "check alignment", "how is my back", "how's my back", "how is my neck", "how's my neck",
        "am i straight", "is my posture good", "see if i'm slouching", "am i upright",
        "posture report", "posture score", "is my back straight"
    )):
        return {"action": "query_posture"}
    if (words & {"posture", "alignment", "spine"}) and (words & {"how", "check", "status", "is", "my", "score", "report", "good", "bad", "okay", "fine"}):
        return {"action": "query_posture"}

    # 7. Hydration Queries, Snooze & Log
    if any(kw in text for kw in ("snooze water", "snooze hydration", "delay water", "remind me later for water", "remind water later")):
        return {"action": "snooze_water"}

    if any(kw in text for kw in (
        "drank water", "i drank", "log water", "drink water", "drank a glass", "logged water",
        "had water", "i had water", "add water", "cup of water", "glass of water", "another glass",
        "drank some water", "finished my water", "finished a glass", "had a cup", "logged a glass",
        "record water", "add a glass", "more water", "log drink", "one glass of water", "one glass",
        "1 glass of water", "1 glass",
        "i drank a glass", "track water", "add drink", "have water", "have a water", "have a glass",
        "drinking water", "log a water", "add one glass"
    )):
        return {"action": "log_water"}
    if (words & {"water", "glass", "cup"}) and (words & {"drank", "drink", "drinking", "logged", "log", "had", "have", "finished", "plus", "another", "add"}):
        return {"action": "log_water"}

    m_w = re.search(r"(?:set\s+)?(?:water|hydration)\s+goal\s+(?:to\s+)?(\d+)", text)
    if m_w:
        return {"action": "set_water_goal", "goal": int(m_w.group(1))}

    if any(kw in text for kw in (
        "how much water", "water status", "am i hydrated", "water intake", "hydration status",
        "how many glasses", "how much did i drink", "water count", "did i drink enough",
        "how's my water", "water goal", "hydration goal", "how is my water", "check water", "water check"
    )):
        return {"action": "query_hydration"}
    if (words & {"water", "hydration"}) and (words & {"how", "much", "many", "status", "goal", "intake", "check", "count"}):
        return {"action": "query_hydration"}

    if any(kw in text for kw in ("start hydration", "enable hydration", "turn on hydration", "start reminders", "start reminder")):
        return {"action": "start_hydration"}
    if any(kw in text for kw in ("stop hydration", "disable hydration", "turn off hydration", "stop reminders", "stop reminder")):
        return {"action": "stop_hydration"}

    # 8. Breaks
    if any(kw in text for kw in ("snooze break", "delay break", "skip break", "remind me later for break", "not now break", "postpone break")):
        return {"action": "snooze_break"}

    if any(kw in text for kw in (
        "break status", "how many breaks", "break compliance", "when is my next break",
        "breaks taken", "how many breaks did i take", "check breaks"
    )):
        return {"action": "query_breaks"}
    if any(kw in text for kw in (
        "take a break", "break now", "start break", "rest now", "take break", "need a break",
        "i need a break", "give me a break", "screen break", "eye break", "rest my eyes",
        "take a rest", "20-20-20 break", "20 20 20 break", "20-20-20", "rest eyes", "eye rest",
        "pause work", "take a pause"
    )):
        return {"action": "take_break"}

    # 9. Time & Date
    if any(p in text for p in ("what time", "what is the time", "what's the time", "tell me the time", "current time", "what time is it")) or text == "time" or words == {"time"}:
        return {"action": "speak_time"}
    if any(p in text for p in ("what date", "what is the date", "what's the date", "what day is it", "tell me the date", "today's date", "what is today's date")) or text == "date" or words == {"date"}:
        return {"action": "speak_date"}

    # 10. Navigation (All 8 Scenes)
    if any(kw in text for kw in ("open hydration", "go to hydration", "hydration screen", "hydration tracker", "water tracker", "show hydration", "open water", "show water")):
        return {"action": "open_hydration"}
    if any(kw in text for kw in ("open break", "open breaks", "go to breaks", "go to break", "break screen", "show breaks", "rest screen")):
        return {"action": "open_breaks"}
    if any(kw in text for kw in ("open stretch", "go to stretch", "stretch screen", "stretch studio")):
        return {"action": "open_stretch"}
    if any(kw in text for kw in ("open trophies", "go to trophies", "trophy shelf", "show achievements", "open achievements", "my badges", "achievements", "trophies")):
        return {"action": "open_trophies"}
    if any(kw in text for kw in ("open posture", "go to posture", "posture studio", "posture screen", "posture hud")):
        return {"action": "open_posture"}
    if any(kw in text for kw in ("analytics", "charts", "stats", "statistics", "graphs", "telemetry", "show charts", "view charts", "open analytics", "go to analytics")):
        return {"action": "open_analytics"}
    if any(kw in text for kw in ("settings", "preferences", "config", "configuration", "options", "open settings", "go to settings")):
        return {"action": "open_settings"}
    if any(kw in text for kw in ("dashboard", "dashwood", "dash board", "home", "main screen", "main page", "go home", "open dashboard")):
        return {"action": "open_dashboard"}

    # 11. Theme
    if any(kw in text for kw in ("dark mode", "dark theme", "switch to dark", "enable dark", "night mode")):
        return {"action": "set_theme", "theme": "dark"}
    if any(kw in text for kw in ("light mode", "light theme", "switch to light", "enable light", "day mode")):
        return {"action": "set_theme", "theme": "light"}

    # 12. Window & Background Controls
    if any(kw in text for kw in ("restore window", "bring to front", "show app", "open app", "maximize", "show window", "bring app to front", "restore app", "open aura", "show aura")):
        return {"action": "restore_window"}
    if any(kw in text for kw in ("mini hud", "floating hud", "toggle mini", "compact mode", "switch to mini mode", "mini mode", "toggle hud", "open mini hud")):
        return {"action": "toggle_mini_hud"}
    if any(kw in text for kw in ("minimize", "run in background", "background mode", "minimize to tray", "hide app", "hide window", "tray mode", "go to background", "send to background", "hide the window", "tray")):
        return {"action": "minimize_background"}

    # 13. Destructive GDPR Erase, DND Override, PDF Export & 2D Fallback
    if "gdpr" in words or ((words & {"erase", "delete", "wipe", "purge"}) and (words & {"data", "telemetry", "history", "records"})):
        return {"action": "gdpr_erase_data", "requires_confirmation": True}
    if any(kw in text for kw in ("disable dnd", "turn off dnd", "turn off do not disturb", "disable do not disturb", "dnd off")):
        return {"action": "set_dnd_override", "enabled": False}
    if any(kw in text for kw in ("enable dnd", "turn on dnd", "do not disturb", "dnd override", "dnd on", "suppress alerts")):
        return {"action": "set_dnd_override", "enabled": True}
    if any(kw in text for kw in ("export report", "export pdf", "save pdf", "audit report", "weekly pdf", "generate pdf")):
        return {"action": "export_report", "format": "pdf"}
    if any(kw in text for kw in ("2d fallback", "toggle 2d", "2d mode", "low graphics mode", "accessible 2d")):
        return {"action": "toggle_2d_fallback"}
    if any(kw in text for kw in ("ocular relax", "ocular relaxation", "eye relaxation")):
        return {"action": "ocular_relax", "duration_min": 5}

    # 13b. Guided Desk Ergonomics & Stretch Routine
    if any(kw in text for kw in (
        "start stretch", "desk stretch", "guide me through a stretch", "neck stretch",
        "stretch routine", "guided stretch", "do a stretch", "stretching", "desk exercise",
        "eye stretch", "eye exercise", "relieve eye strain", "shoulder stretch", "desk routine"
    )):
        return {"action": "start_stretch"}

    # 14. Focus Sprints / Pomodoro Deep Work
    if any(kw in text for kw in ("stop focus", "end focus", "cancel focus", "exit focus", "finish focus")):
        return {"action": "stop_focus"}

    # 0b. Explicit Note-Taking & Word Spelling (before domain keyword rules so 'spell posture' or 'note to self drink water' aren't hijacked)
    m_note_early = re.match(r"^(?:note to self|take a note|save a note|add a note|remember that|remember to|jot down)\b[\s,:-]*(.+)$", raw)
    if not m_note_early:
        m_note_early = re.match(r"^(?:note to self|take a note|save a note|add a note|remember that|remember to|jot down)\b[\s,:-]*(.+)$", text)
    if m_note_early and m_note_early.group(1).strip():
        return {"action": "add_note", "note": m_note_early.group(1).strip()}

    m_spell_early = re.match(r"^(?:how do you spell|spell the word|spell)\s+([a-zA-Z]+)$", text)
    if m_spell_early:
        return {"action": "spell_word", "word": m_spell_early.group(1)}
    m_foc = re.search(r"focus(?:\s+sprint|\s+mode|\s+session)?\s+(?:for\s+)?(\d+)\s*minute", text)
    if m_foc:
        return {"action": "start_focus", "minutes": max(5, min(120, int(m_foc.group(1))))}
    m_foc2 = re.search(r"(\d+)\s*minute\s+(?:deep\s+)?(?:focus|work|pomodoro)", text)
    if m_foc2:
        return {"action": "start_focus", "minutes": max(5, min(120, int(m_foc2.group(1))))}
    if any(kw in text for kw in ("start focus", "focus mode", "focus sprint", "deep work", "deep focus", "pomodoro", "start pomodoro")):
        return {"action": "start_focus", "minutes": 25}

    # 15. Ocular Fatigue, Blink Rate & Cervical Load Queries
    if any(kw in text for kw in ("how are my eyes", "eye strain", "blink rate", "blinks", "am i staring", "eye fatigue", "ocular")):
        return {"action": "query_eyes"}
    if any(kw in text for kw in ("neck load", "spine load", "cervical load", "neck strain", "how much load")):
        return {"action": "query_neck_load"}

    # 16. Interactive AI Coach Query
    for prefix in ("ask coach ", "ask ai ", "ergonomic question ", "coach "):
        if text.startswith(prefix) and len(text) > len(prefix) + 2:
            return {"action": "ask_coach", "query": text[len(prefix):].strip()}

    # 14. Score Breakdown / In-depth Analysis
    if any(kw in text for kw in (
        "score breakdown", "breakdown my score", "detailed score", "analyze my score",
        "score analysis", "wellness breakdown", "why is my score", "score details"
    )):
        return {"action": "score_breakdown"}

    # 15. Sensitivity Configuration
    m_sens = re.search(r"sensitivity\s+(?:to\s+)?(high|medium|low|normal)", text)
    if m_sens:
        level = "medium" if m_sens.group(1) == "normal" else m_sens.group(1)
        return {"action": "set_sensitivity", "level": level}
    if "high sensitivity" in text:
        return {"action": "set_sensitivity", "level": "high"}
    if "low sensitivity" in text:
        return {"action": "set_sensitivity", "level": "low"}
    if "medium sensitivity" in text or "normal sensitivity" in text:
        return {"action": "set_sensitivity", "level": "medium"}

    # 16. Mute / Quiet Mode (Check unmute/enable before mute/silent to avoid substring clash)
    if any(kw in text for kw in ("unmute voice", "unmute audio", "unmute", "voice on", "enable voice")):
        return {"action": "set_mute", "mute": False}
    if any(kw in text for kw in ("mute voice", "mute audio", "quiet mode", "silent mode", "silence", "mute")):
        return {"action": "set_mute", "mute": True}

    # 17. Health Tips
    if any(kw in text for kw in ("health tip", "wellness advice", "posture tip", "give me a tip", "wellness tip", "advice", "ergonomic tip", "healthy tip", "give me advice", "healthy advice", "lifestyle tip")):
        return {"action": "health_tip"}

    # 18. Reminders
    m = re.search(r"reminder\s+(?:in|for)\s+(\d+)\s*minute", text)
    if m:
        return {"action": "set_reminder", "minutes": int(m.group(1))}
    m2 = re.search(r"remind\s+me\s+in\s+(\d+)\s*minute", text)
    if m2:
        return {"action": "set_reminder", "minutes": int(m2.group(1))}
    if "set reminder" in text or "reminder in" in text or "remind me in" in text:
        return {"action": "set_reminder", "minutes": 5}

    # 19. Summary & Wellness Score
    if any(kw in text for kw in ("summary", "wellness score", "how am i doing", "my score", "what is my score", "today's score", "daily summary", "how did i do", "wellness", "report", "daily report", "overall score")):
        return {"action": "show_summary"}

    # 20. Conversational Chit-Chat & Easter Eggs
    if any(kw in text for kw in ("who made you", "who created you", "who built you", "where did you come from", "who developed you")):
        return {"action": "creator"}
    if any(kw in text for kw in ("hey siri", "are you siri", "siri", "alexa", "cortana", "google assistant", "are you an ai", "are you ai")):
        return {"action": "assistant_easter_egg"}
    if any(kw in text for kw in ("how are you", "how are you doing", "what's up", "how's it going", "how are you today")):
        return {"action": "how_are_you"}
    if any(kw in text for kw in ("who are you", "what is your name", "what are you", "tell me about yourself")):
        return {"action": "identity"}
    if any(kw in text for kw in ("thank you", "thanks", "good job", "awesome", "great job", "you're great", "nice job", "thank you so much", "perfect", "well done")):
        return {"action": "appreciation"}

    # Strict token-based greeting check (prevents false matches like 'hi' inside 'slouching')
    if words & {"hello", "greetings"} or (raw_words & {"hello"}) or text in ("hi aura", "hi", "hey", "good morning", "good afternoon", "good evening", "hey there", "what's up") or words == {"hi"} or words == {"hey"}:
        return {"action": "greeting"}

    # 21. Siri Capabilities: Notes, System Controls, Briefing, Conversions, Math & Utilities
    if any(kw in text for kw in ("clear my notes", "delete my notes", "erase my notes", "clear notes")):
        return {"action": "clear_notes"}
    if any(kw in text for kw in ("read my notes", "show my notes", "what are my notes", "what did you remember", "my notes", "list notes")) or text == "notes":
        return {"action": "read_notes"}
    m_note = re.match(r"^(?:note to self|take a note|save a note|add a note|remember that|remember to|jot down)\b[\s,:-]*(.+)$", raw)
    if not m_note:
        m_note = re.match(r"^(?:note to self|take a note|save a note|add a note|remember that|remember to|jot down)\b[\s,:-]*(.+)$", text)
    if m_note and m_note.group(1).strip():
        return {"action": "add_note", "note": m_note.group(1).strip()}

    if any(kw in text for kw in ("battery status", "battery level", "battery percentage", "how much battery", "is my laptop charging", "check battery")) or text == "battery":
        return {"action": "battery_status"}
    if any(kw in text for kw in ("volume up", "turn up the volume", "turn volume up", "increase volume", "raise volume")) or text == "louder":
        return {"action": "system_volume", "direction": "up"}
    if any(kw in text for kw in ("volume down", "turn down the volume", "turn volume down", "decrease volume", "lower volume")) or text == "quieter":
        return {"action": "system_volume", "direction": "down"}
    if any(kw in text for kw in ("mute system volume", "mute speaker", "mute speakers", "mute pc")):
        return {"action": "system_volume", "direction": "mute"}
    if any(kw in text for kw in ("take a screenshot", "capture screen", "screen capture", "save screenshot")) or text == "screenshot":
        return {"action": "take_screenshot"}
    if any(kw in text for kw in ("daily briefing", "morning briefing", "my briefing", "give me a briefing", "status briefing")) or text == "briefing":
        return {"action": "daily_briefing"}
    if any(kw in text for kw in ("repeat that", "say that again", "what did you just say", "repeat last")) or text == "repeat":
        return {"action": "repeat_last"}

    m_spell = re.match(r"^(?:how do you spell|spell the word|spell)\s+([a-zA-Z]+)$", text)
    if m_spell:
        return {"action": "spell_word", "word": m_spell.group(1)}

    if any(kw in text for kw in ("flip a coin", "toss a coin", "heads or tails")):
        return {"action": "flip_coin"}
    if any(kw in text for kw in ("roll a dice", "roll a die", "roll dice", "throw a dice")):
        return {"action": "roll_dice"}
    if any(kw in raw for kw in ("tell me a joke", "make me laugh", "funny joke")) or text in ("joke", "a joke"):
        return {"action": "joke"}

    from aura.modules.siri_skills import fuzzy_match_command, try_siri_math, try_unit_conversion

    conv_ans = try_unit_conversion(raw)
    if conv_ans is not None:
        return {"action": "unit_conversion", "reply": conv_ans}
    math_ans = try_siri_math(raw)
    if math_ans is not None:
        return {"action": "siri_math", "reply": math_ans}

    # 22. Help & Exit
    if text in ("help", "commands", "what can you do", "voice commands", "list commands", "show commands") or text.startswith("help"):
        return {"action": "help"}
    if text in (
        "exit", "quit", "close app", "close application", "exit application",
        "quit application", "close the app", "close window", "stop aura",
        "exit aura", "close aura", "quit aura", "shut down aura",
    ) or text.startswith("exit ") or text.startswith("quit ") or "close application" in text or "exit application" in text:
        return {"action": "quit"}

    fuzzy_cmd = fuzzy_match_command(text, cutoff=0.84)
    if fuzzy_cmd is not None:
        return fuzzy_cmd

    return {"action": "unknown"}


# ===================================================================
# Help text
# ===================================================================

_HELP_TEXT = (
    "I can control the entire app by voice. Try saying: "
    "Check my posture, Am I too close to the screen, or Calibrate baseline. "
    "Log water, How much water, or Snooze water. "
    "Take a break, Break status, or Snooze break. "
    "Start stretch to begin a guided desk exercise routine. "
    "Score breakdown for detailed wellness telemetry. "
    "Open hydration, Open breaks, Open trophies, Dashboard, or Analytics. "
    "Mini HUD, Start focus sprint, How are my eyes, Neck load, Ask coach, Run in background, or Restore window. "
    "Dark mode or Light mode to switch themes. "
    "Give me a health tip, What time is it, or What is today's date."
)


class VoiceAssistant:
    """Offline voice assistant with wake-word and push-to-talk support.

    Parameters:
        config: Application configuration store.
        event_bus: Event bus for dispatching voice commands.
    """

    def __init__(
        self,
        config: AuraConfig,
        event_bus: EventBus,
        db: Any = None,
        scheduler: Any = None,
        copilot: Any = None,
    ) -> None:
        self._config = config
        self._bus = event_bus
        self._db = db
        self._scheduler = scheduler
        self._copilot = copilot
        self._context_manager: Any = None
        self._wake_listener: Any = None
        self._voice_brain: Any = None

        # State
        self._lock = threading.Lock()
        self._running = False
        self._stop_event = threading.Event()

        # Real-time audio energy for UI visualizer
        self._current_energy = 0.0

        # Threads
        self._listen_thread: Optional[threading.Thread] = None
        self._tts_thread: Optional[threading.Thread] = None
        self._tts_queue: queue.Queue[Optional[str]] = queue.Queue()

        # Vosk / sounddevice (lazy-loaded)
        self._recognizer: Any = None
        self._model: Any = None
        self._stream: Any = None
        self._audio_queue: queue.Queue[bytes] = queue.Queue()

        # Push-to-talk state
        self._ptt_active = False
        self._keyboard_hook: Any = None

        # Feedback prevention: mute mic during TTS playback
        self._is_speaking = False
        self._interrupt_tts_event = threading.Event()

        # Active listening & confirmation gate state
        self._awaiting_command = False
        self._command_timeout_start: Optional[float] = None
        self._pending_confirmation: Optional[Dict[str, Any]] = None
        self._follow_up_after_tts: bool = False
        self._last_spoken_text: str = ""
        self._siri_skills: Any = None

        # Subscribe to UI voice command events
        self._bus.subscribe(EventType.VOICE_COMMAND, self._on_voice_command_event)

    def set_copilot(self, copilot: Any) -> None:
        """Attach the LLMCoach copilot instance for structured JSON reasoning."""
        self._copilot = copilot

    def set_context_manager(self, context_manager: Any) -> None:
        """Attach ContextManager so WakeWordListener suppresses mic during Zoom/Teams/Meet calls."""
        self._context_manager = context_manager

    @property
    def wake_listener(self) -> Any:
        return self._wake_listener

    @property
    def voice_brain(self) -> Any:
        if self._voice_brain is None:
            from aura.modules.voice_brain import VoiceBrain
            self._voice_brain = VoiceBrain(
                self._config,
                self._bus,
                db=self._db,
                llm_coach=self._get_copilot(),
                speak_callback=self._speak_from_brain,
                wake_listener=self._wake_listener,
            )
        return self._voice_brain

    def _speak_from_brain(self, spoken_text: str, follow_up: bool) -> None:
        with self._lock:
            self._follow_up_after_tts = bool(follow_up)
        if self._wake_listener is not None and follow_up:
            self._wake_listener.schedule_follow_up(True)
        self.speak(spoken_text)

    def interrupt_speech(self) -> None:
        """Immediately cut off active SAPI5 speech and clear queued utterances."""
        while not self._tts_queue.empty():
            try:
                item = self._tts_queue.get_nowait()
                if item is None:
                    self._tts_queue.put(None)
                    break
            except queue.Empty:
                break
        self._interrupt_tts_event.set()

    def _on_stage2_command(self, cmd_text: str) -> None:
        with self._lock:
            explicit = bool(self._awaiting_command)
            self._awaiting_command = False
            self._command_timeout_start = None
        threading.Thread(
            target=self._handle_command,
            args=(cmd_text, explicit),
            daemon=True,
            name="aura-stage2-cmd",
        ).start()

    def _get_copilot(self) -> Any:
        if self._copilot is None:
            from aura.modules.llm_coach import LLMCoach
            self._copilot = LLMCoach(self._config, self._bus, db=self._db)
        return self._copilot

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        """``True`` while the voice assistant is active."""
        with self._lock:
            return self._running

    def set_always_listen(self, enabled: bool) -> None:
        """Toggle direct hands-free listening (no wake word) at runtime."""
        if self._wake_listener is not None:
            self._wake_listener.set_always_listen(bool(enabled))

    def get_audio_energy(self) -> float:
        """Return real-time RMS speech amplitude normalized to [0.0, 1.0]."""
        if self._is_speaking:
            # When TTS is active, synthesize rhythmic breathing wave for 3D visualizer
            t = time.monotonic() * 9.0
            return float(min(1.0, max(0.2, 0.45 + 0.35 * math.sin(t) * math.cos(t * 0.6))))
        wl_energy = self._wake_listener.get_audio_energy() if self._wake_listener is not None else 0.0
        return float(max(self._current_energy, wl_energy))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Initialise the two-stage WakeWordListener QThread, VoiceBrain, and TTS worker."""
        if not bool(self._config.get("voice", "enabled", default=True)):
            logger.info("VoiceAssistant is disabled in config.")
            return

        with self._lock:
            if self._running:
                logger.warning("VoiceAssistant is already running.")
                return
            self._stop_event.clear()

        try:
            from PySide6.QtCore import Qt
            from aura.modules.wake_listener import WakeWordListener
            from aura.modules.voice_brain import VoiceBrain

            self._wake_listener = WakeWordListener(
                self._config,
                event_bus=self._bus,
                context_manager=self._context_manager,
            )
            self._wake_listener.init_recognizers()
            self._voice_brain = VoiceBrain(
                self._config,
                self._bus,
                db=self._db,
                llm_coach=self._get_copilot(),
                speak_callback=self._speak_from_brain,
                wake_listener=self._wake_listener,
            )
            self._wake_listener.command_received.connect(
                self._on_stage2_command,
                Qt.ConnectionType.DirectConnection,
            )
        except VoiceError:
            raise
        except Exception as exc:
            raise VoiceError(f"Failed to initialise voice assistant: {exc}") from exc

        with self._lock:
            self._running = True

        # TTS worker thread
        self._tts_thread = threading.Thread(
            target=self._tts_worker, daemon=True, name="aura-tts"
        )
        self._tts_thread.start()

        # Always-on Two-Stage WakeWordListener QThread (Stage 1 SLEEP -> Stage 2 LISTENING)
        self._wake_listener.start()

        # Push-to-talk hotkey
        self._register_hotkey()

        logger.info("VoiceAssistant started with two-stage 'Aura' / 'Hey Aura' WakeWordListener.")

    def stop(self) -> None:
        """Stop two-stage wake listener, TTS worker, and release microphone resources."""
        with self._lock:
            if not self._running:
                return
            self._running = False
        self._stop_event.set()

        # Stop two-stage WakeWordListener QThread
        if self._wake_listener is not None:
            try:
                self._wake_listener.stop_listener()
            except Exception:
                pass
            self._wake_listener = None

        # Stop TTS queue
        self._tts_queue.put(None)

        # Stop legacy audio stream if opened
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

        # Unhook keyboard
        self._unregister_hotkey()

        # Join threads
        if self._listen_thread is not None:
            self._listen_thread.join(timeout=5)
            self._listen_thread = None
        if self._tts_thread is not None:
            self._tts_thread.join(timeout=5)
            self._tts_thread = None

        logger.info("VoiceAssistant stopped.")

    def _get_siri_skills(self) -> Any:
        if self._siri_skills is None:
            from aura.modules.siri_skills import SiriSkillController

            cfg_path = getattr(self._config, "_config_path", None)
            storage_dir = Path(cfg_path).parent if cfg_path else Path(".")
            self._siri_skills = SiriSkillController(
                storage_dir=storage_dir,
                speak_fn=self.speak,
                event_bus=self._bus,
            )
        return self._siri_skills

    def speak(self, text: str) -> None:
        """Queue TTS-sanitized plain *text* for speech and pause wake listener against echo."""
        from aura.modules.llm_coach import sanitize_for_tts
        clean = sanitize_for_tts(text)
        if clean:
            self._last_spoken_text = clean
        if not self._config.get("voice", "tts_enabled"):
            logger.debug("TTS disabled — not speaking: %s", text)
            return
        if clean:
            if self._wake_listener is not None:
                self._wake_listener.set_paused(True)
            self._tts_queue.put(clean)

    # ------------------------------------------------------------------
    # Initialisation helpers
    # ------------------------------------------------------------------

    def _init_model(self) -> None:
        """Load the Vosk speech-recognition model."""
        import sys

        # On Windows frozen PyInstaller builds, ensure vosk DLL directory is accessible
        if getattr(sys, "frozen", False):
            internal_vosk = Path(sys.executable).parent / "_internal" / "vosk"
            if internal_vosk.exists() and hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(str(internal_vosk))
                except Exception:
                    pass

        try:
            from vosk import Model, KaldiRecognizer  # type: ignore[import-untyped]
        except ImportError as exc:
            raise VoiceError(
                "vosk is not installed. Run: pip install vosk"
            ) from exc

        # Search for model in several candidate directories
        candidate_paths = [
            Path(_DEFAULT_MODEL_PATH),
            Path(__file__).resolve().parent.parent.parent / "models" / "vosk-model-small-en-us-0.15",
        ]
        if getattr(sys, "frozen", False):
            candidate_paths.insert(0, Path(sys.executable).parent / "models" / "vosk-model-small-en-us-0.15")
            candidate_paths.insert(1, Path(sys.executable).parent / "_internal" / "models" / "vosk-model-small-en-us-0.15")
        if hasattr(sys, "_MEIPASS"):
            candidate_paths.insert(0, Path(sys._MEIPASS) / "models" / "vosk-model-small-en-us-0.15")

        resolved_model_path: Optional[Path] = None
        for p in candidate_paths:
            if p.exists():
                resolved_model_path = p
                break

        if resolved_model_path is None:
            raise VoiceError(
                f"Vosk model not found. Checked: {[str(p) for p in candidate_paths]}. "
                "Run: python scripts/setup_vosk.py"
            )

        try:
            self._model = Model(str(resolved_model_path))
            self._recognizer = KaldiRecognizer(self._model, 16000)
        except Exception as exc:
            raise VoiceError(f"Failed to load Vosk model: {exc}") from exc

        logger.info("Vosk model loaded from %s.", resolved_model_path)

    def _init_mic(self) -> None:
        """Open the microphone audio stream via sounddevice."""
        try:
            import sounddevice as sd  # type: ignore[import-untyped]
        except ImportError as exc:
            raise VoiceError(
                "sounddevice is not installed. Run: pip install sounddevice"
            ) from exc

        try:
            # Verify a mic is available
            devices = sd.query_devices()
            default_input = sd.default.device[0]
            if default_input is None or default_input < 0:
                raise VoiceError("No default input device found.")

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
            raise VoiceError(f"Cannot open microphone: {exc}") from exc

        logger.info("Microphone stream started.")

    def _audio_callback(self, indata: bytes, frames: int, time_info: Any, status: Any) -> None:
        """Sounddevice callback — push raw audio with software AGC into the processing queue."""
        if status:
            logger.debug("Audio callback status: %s", status)
        # Drop mic frames while TTS is speaking to prevent self-triggering feedback loop
        if self._is_speaking:
            return

        # Calculate live audio energy and apply software AGC for clear speech
        if indata:
            try:
                samples = np.frombuffer(indata, dtype=np.int16)
                if len(samples) > 0:
                    peak = float(np.max(np.abs(samples)))
                    rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
                    norm = min(1.0, rms / 3800.0)
                    # Exponential smoothing (pass pure PCM to Vosk without gain jumps)
                    self._current_energy = 0.65 * self._current_energy + 0.35 * norm
            except Exception:
                pass

        self._audio_queue.put(bytes(indata))

    # ------------------------------------------------------------------
    # Listening loop
    # ------------------------------------------------------------------

    def _play_chime(self) -> None:
        """Play short non-blocking pleasant prompt tone (Windows standard)."""
        def _tone() -> None:
            try:
                import winsound
                winsound.Beep(988, 70)  # B5 70ms chime
            except Exception:
                pass
        threading.Thread(target=_tone, daemon=True, name="aura-chime").start()

    def _listen_loop(self) -> None:
        """Continuously consume audio, detect wake word, and process commands."""
        wake_word = self._config.get("voice", "wake_word").lower()
        command_timeout = 6.0  # seconds to wait for a command after wake word or UI trigger
        last_partial = ""
        last_partial_time = 0.0

        while not self._stop_event.is_set():
            try:
                data = self._audio_queue.get(timeout=0.1)
            except queue.Empty:
                now = time.monotonic()
                # Check for natural pause after speaking while awaiting command
                if self._awaiting_command and last_partial:
                    if (now - last_partial_time) >= 0.65:
                        cmd = parse_command(last_partial)
                        if cmd["action"] != "unknown":
                            logger.info("Speech pause detected with valid command: %r -> %s", last_partial, cmd["action"])
                            with self._lock:
                                self._awaiting_command = False
                                self._command_timeout_start = None
                            if self._recognizer is not None:
                                self._recognizer.Reset()
                            handled_text = last_partial
                            last_partial = ""
                            self._handle_command(handled_text)
                            continue

                if self._awaiting_command and self._command_timeout_start is not None:
                    if (now - self._command_timeout_start) > command_timeout:
                        # Flush FinalResult before timing out
                        candidate = ""
                        if self._recognizer is not None:
                            try:
                                fres = json.loads(self._recognizer.FinalResult())
                                candidate = fres.get("text", "").strip().lower()
                                self._recognizer.Reset()
                            except Exception:
                                pass
                        candidate = candidate or last_partial
                        if candidate:
                            cmd = parse_command(candidate)
                            if cmd["action"] != "unknown":
                                with self._lock:
                                    self._awaiting_command = False
                                    self._command_timeout_start = None
                                last_partial = ""
                                self._handle_command(candidate)
                                continue

                        logger.debug("Command window timed out.")
                        with self._lock:
                            self._awaiting_command = False
                            self._command_timeout_start = None
                        last_partial = ""
                        self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")
                continue

            if self._recognizer is None or self._is_speaking:
                continue

            now = time.monotonic()
            # Command timeout check
            if self._awaiting_command and self._command_timeout_start is not None:
                if (now - self._command_timeout_start) > command_timeout:
                    candidate = ""
                    try:
                        fres = json.loads(self._recognizer.FinalResult())
                        candidate = fres.get("text", "").strip().lower()
                        self._recognizer.Reset()
                    except Exception:
                        pass
                    candidate = candidate or last_partial
                    if candidate:
                        cmd = parse_command(candidate)
                        if cmd["action"] != "unknown":
                            with self._lock:
                                self._awaiting_command = False
                                self._command_timeout_start = None
                            last_partial = ""
                            self._handle_command(candidate)
                            continue

                    with self._lock:
                        self._awaiting_command = False
                        self._command_timeout_start = None
                    last_partial = ""
                    self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

            if self._recognizer.AcceptWaveform(data):
                try:
                    result = json.loads(self._recognizer.Result())
                    text = result.get("text", "").strip().lower()
                except Exception:
                    text = ""
                last_partial = ""

                if not text:
                    continue

                logger.info("Recognised utterance: %r (awaiting_command=%s)", text, self._awaiting_command)

                # Case 1: Already waiting for a command (from wake word, Orb, or Speak button)
                if self._awaiting_command:
                    matched, remainder = check_wake_word(text, wake_word)
                    cmd_text = remainder if matched and remainder else text
                    with self._lock:
                        self._awaiting_command = False
                        self._command_timeout_start = None
                    self._handle_command(cmd_text)
                    continue

                # Case 2: Wake word detected in continuous listening
                matched, remainder = check_wake_word(text, wake_word)
                if matched:
                    if remainder:
                        # Full utterance in one breath: e.g. "Aura close camera"
                        logger.info("Wake word matched with command in one breath: %r", remainder)
                        self._handle_command(remainder)
                    else:
                        # Only wake word spoken: e.g. "Aura"
                        logger.info("Wake word triggered; waiting for command...")
                        with self._lock:
                            self._awaiting_command = True
                            self._command_timeout_start = time.monotonic()
                        self._bus.publish(EventType.VOICE_STATUS, state="listening", text="Awake! Listening for command...")
                        self._play_chime()
                    continue

                # Case 3: Direct command spoken without wake word
                direct_cmd = parse_command(text)
                if direct_cmd["action"] not in ("unknown", "quit", "cancel"):
                    logger.info("Direct command recognized: %r -> %s", text, direct_cmd["action"])
                    self._handle_command(text)
            else:
                # Real-time partial feedback for responsive UI
                try:
                    partial = json.loads(self._recognizer.PartialResult()).get("partial", "").strip()
                    if partial:
                        if partial != last_partial:
                            last_partial = partial.lower()
                            last_partial_time = time.monotonic()

                        if self._awaiting_command:
                            self._bus.publish(
                                EventType.VOICE_STATUS,
                                state="listening",
                                text=partial,
                                is_partial=True,
                            )
                            # Natural pause check: if speech has paused for 0.65s and forms a valid command
                            if (time.monotonic() - last_partial_time) >= 0.65:
                                cmd = parse_command(last_partial)
                                if cmd["action"] != "unknown":
                                    logger.info("Partial command executed after pause: %r -> %s", last_partial, cmd["action"])
                                    with self._lock:
                                        self._awaiting_command = False
                                        self._command_timeout_start = None
                                    if self._recognizer is not None:
                                        self._recognizer.Reset()
                                    handled = last_partial
                                    last_partial = ""
                                    self._handle_command(handled)
                        else:
                            matched, rem = check_wake_word(partial.lower(), wake_word)
                            if matched:
                                with self._lock:
                                    self._awaiting_command = True
                                    self._command_timeout_start = time.monotonic()
                                self._play_chime()
                                last_partial = rem.lower() if rem else ""
                                last_partial_time = time.monotonic()
                                self._bus.publish(
                                    EventType.VOICE_STATUS,
                                    state="listening",
                                    text=rem if rem else partial,
                                    is_partial=True,
                                )
                except Exception:
                    pass

    def _dispatch_structured_command(self, command_obj: Dict[str, Any], confirmed: bool = False) -> None:
        """Translate a strict Copilot JSON command object onto Aura's EventBus."""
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
            self._bus.publish(EventType.VOICE_COMMAND, action=scene_action_map.get(scene, "open_dashboard"), scene=scene)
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
            self._bus.publish(EventType.VOICE_COMMAND, action="set_dnd_override", enabled=bool(params.get("enabled", True)))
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
                with self._lock:
                    self._awaiting_command = False
                    self._command_timeout_start = None
                    self._follow_up_after_tts = False
                self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

    def _execute_copilot_payload(self, turn: Dict[str, Any], raw_text: str) -> Dict[str, Any]:
        """Apply orb visual state, confirmation gate, speech output, and command dispatch."""
        orb_tone = turn.get("orb_state", "cyan")
        spoken = turn.get("spoken_response", "")
        display = turn.get("display_text") or spoken
        cmd_obj = turn.get("command", {"name": "none", "parameters": {}})
        needs_confirm = bool(turn.get("requires_confirmation", False))
        follow_up = bool(turn.get("follow_up_listening", False))

        self._bus.publish(EventType.ORB_STATE, orb_state=orb_tone)
        self._bus.publish(
            EventType.VOICE_STATUS,
            state="heard",
            text=display,
            utterance=raw_text,
            orb_state=orb_tone,
            action=cmd_obj.get("name", "none"),
        )

        if needs_confirm and cmd_obj.get("name", "none") != "none":
            with self._lock:
                self._pending_confirmation = cmd_obj
                self._follow_up_after_tts = True
                if not self._config.get("voice", "tts_enabled", default=True):
                    self._awaiting_command = True
                    self._command_timeout_start = time.monotonic()
            self.speak(spoken)
            return turn

        with self._lock:
            self._follow_up_after_tts = follow_up
        self._dispatch_structured_command(cmd_obj, confirmed=False)
        self.speak(spoken)
        return turn

    @staticmethod
    def _is_intentional_query(text: str) -> bool:
        """Return True if *text* looks like an intentional question rather than ambient background chatter."""
        low = clean_utterance(text)
        tokens = set(re.findall(r"\b\w+\b", low))
        question_starters = (
            "what ", "how ", "why ", "who ", "when ", "where ",
            "explain ", "define ", "tell me", "calculate ", "compute ", "solve ",
            "can you", "could you",
        )
        if any(low.startswith(p) for p in question_starters):
            return True
        domain_triggers = {
            "weather", "news", "stock", "stocks", "bitcoin", "temperature", "forecast",
            "mitochondria", "photosynthesis", "gravity", "relativity", "python", "sql",
            "algorithm", "binary", "cervical", "lumbar", "ergonomic", "ergonomics",
            "wrist", "carpal", "caffeine", "coffee",
        }
        return bool(tokens & domain_triggers)

    def _handle_command(self, text: str, from_explicit_prompt: bool = True) -> None:
        """Parse and dispatch a recognised command or copilot knowledge query."""
        # 1. Check active confirmation gate for destructive commands (e.g., gdpr_erase_data)
        with self._lock:
            pending = self._pending_confirmation
        if pending is not None:
            norm = clean_utterance(text)
            affirmative = any(w in norm for w in ("confirm", "yes", "proceed", "do it", "erase", "affirmative")) and not any(
                n in norm for n in ("no", "cancel", "don't", "do not", "stop", "abort")
            )
            with self._lock:
                self._pending_confirmation = None
                self._follow_up_after_tts = False
            if affirmative:
                self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
                self._dispatch_structured_command(pending, confirmed=True)
                self.speak("Confirmed. All local wellness data has been permanently erased.")
            else:
                self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
                self.speak("Cancelled. Your local wellness records are untouched.")
            return

        # 2. If Local Ollama Copilot is enabled in config, route full utterance through structured JSON brain
        if bool(self._config.get("llm", "enabled", default=False)):
            turn = self._get_copilot().process_copilot_turn(text)
            self._execute_copilot_payload(turn, text)
            return

        cmd = parse_command(text)
        action = cmd["action"]

        # Route destructive GDPR command through confirmation gate even in fast-rule mode
        if action == "gdpr_erase_data":
            turn = self._get_copilot().process_copilot_turn(text)
            self._execute_copilot_payload(turn, text)
            return

        logger.info("Voice command: %r -> %s", text, action)
        self._bus.publish(EventType.VOICE_STATUS, state="heard", text=text, action=action)

        if action == "speak_time":
            now = datetime.now()
            self.speak(f"The time is {now.strftime('%I:%M %p')}.")

        elif action == "speak_date":
            now = datetime.now()
            self.speak(f"Today is {now.strftime('%A, %B %d, %Y')}.")

        elif action == "greeting":
            self.speak("Hello! I am Aura, your AI wellness assistant. How can I help you today?")

        elif action == "open_analytics":
            self.speak("Opening analytics and telemetry charts.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "open_settings":
            self.speak("Opening settings and preferences.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "open_dashboard":
            self.speak("Switching to your dashboard.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "set_theme":
            theme = cmd.get("theme", "dark")
            self.speak(f"Switching to {theme} theme.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "minimize_background":
            self.speak("Minimizing Aura to the background tray.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "restore_window":
            self.speak("Restoring Aura window to foreground.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "toggle_mini_hud":
            self.speak("Toggling compact mini HUD mode.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "open_hydration":
            self.speak("Opening hydration coaching.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action in ("open_breaks", "open_break"):
            self.speak("Opening screen break coach.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "open_stretch":
            self.speak("Opening desk stretch routine.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "open_trophies":
            self.speak("Opening your achievements and trophy shelf.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "open_posture":
            self.speak("Opening posture studio.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "check_proximity":
            self.speak("Screen distance check: Maintain roughly an arm's length (50 to 70 centimeters) from your monitor to reduce neck and eye strain.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "snooze_water":
            self.speak("Hydration reminder snoozed for 10 minutes.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "snooze_break":
            self.speak("Screen break reminder snoozed for 5 minutes.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "open_camera":
            self.speak("Opening posture vision HUD.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "close_camera":
            self.speak("Closing posture vision feed.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "calibrate":
            self.speak("Starting posture calibration. Please sit comfortably upright.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "query_posture":
            if self._db is not None:
                summary = self._db.get_today_summary()
                good_sec = summary.get("good_posture_seconds", 0)
                bad_sec = summary.get("bad_posture_seconds", 0)
                total = good_sec + bad_sec
                pct = int((good_sec / total) * 100) if total > 0 else 100
                if pct >= 80:
                    self.speak(
                        f"Your posture is looking great today at {pct}% alignment. "
                        "Keep your spine tall and shoulders relaxed!"
                    )
                elif pct >= 60:
                    self.speak(
                        f"Your posture alignment is at {pct}%. "
                        "Try lifting your chest and keeping your neck centered."
                    )
                else:
                    self.speak(
                        f"Your posture score is currently at {pct}%. "
                        "You might be slouching or leaning in. Let's readjust and sit upright!"
                    )
            else:
                self.speak("Posture monitoring is active. Sit upright with your shoulders back and monitor at eye level.")

        elif action == "query_hydration":
            if self._db is not None:
                summary = self._db.get_today_summary()
                drank = summary.get("glasses_drunk", 0)
                goal = self._config.get("hydration", "daily_goal", default=8)
                pct = int((drank / max(1, goal)) * 100)
                rem = max(0, goal - drank)
                if rem == 0:
                    self.speak(f"Fantastic job! You've reached your daily goal of {goal} glasses of water.")
                else:
                    self.speak(
                        f"You have drank {drank} of {goal} glasses of water today, which is {pct}% of your daily goal. "
                        f"{rem} more glasses to go!"
                    )
            else:
                self.speak("Stay hydrated! Aim for at least 8 glasses of water throughout your workday.")

        elif action == "query_breaks":
            if self._db is not None:
                summary = self._db.get_today_summary()
                taken = summary.get("breaks_taken", 0)
                skipped = summary.get("breaks_skipped", 0)
                total_b = taken + skipped
                compliance = int((taken / total_b) * 100) if total_b > 0 else 100
                self.speak(
                    f"You have taken {taken} screen breaks today with {compliance}% compliance. "
                    "Remember the 20-20-20 rule to protect your vision."
                )
            else:
                self.speak("Remember the 20-20-20 rule: every 20 minutes, look 20 feet away for 20 seconds.")

        elif action == "health_tip":
            tips = [
                "Practice the 20-20-20 rule: every 20 minutes, look at an object 20 feet away for 20 seconds to prevent digital eye strain.",
                "Keep your computer screen an arm's length away and adjust the top of the monitor to eye level.",
                "Keep your elbows bent at roughly 90 degrees and support your forearms to relieve shoulder fatigue.",
                "Drink water consistently throughout the day. Even mild dehydration can decrease mental clarity.",
                "Take deep diaphragmatic breaths periodically to supply oxygen to your muscles and ease back tension.",
                "Keep your feet flat on the floor to maintain proper pelvic and lumbar spine alignment.",
            ]
            self.speak(random.choice(tips))

        elif action == "how_are_you":
            responses = [
                "I'm operating at peak performance and ready to help you thrive! How are you feeling?",
                "Feeling energetic and ready to help you maintain healthy habits today!",
                "All systems active and ready to support your posture, hydration, and focus.",
            ]
            self.speak(random.choice(responses))

        elif action == "identity":
            self.speak(
                "I am Aura, your offline AI wellness assistant. "
                "I monitor your posture, track hydration, guide screen breaks, and help you stay healthy at your desk."
            )

        elif action == "creator":
            self.speak(
                "I was engineered as Aura, an intelligent private wellness copilot "
                "dedicated to keeping your posture aligned, your mind refreshed, and your health optimal."
            )

        elif action == "assistant_easter_egg":
            self.speak(
                "I am Aura, your offline personal wellness and posture intelligence system. "
                "All your telemetry stays 100% private right here on your computer!"
            )

        elif action == "appreciation":
            responses = [
                "You're very welcome! Keep up the healthy habits.",
                "Happy to help! Supporting your well-being is what I'm here for.",
                "Anytime! Let's keep making great progress today.",
            ]
            self.speak(random.choice(responses))

        elif action == "start_focus":
            mins = int(cmd.get("minutes", 25))
            self.speak(f"Starting a {mins}-minute deep focus sprint. I'll protect your posture cleanly in the background.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "stop_focus":
            self.speak("Ending your current focus sprint.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "query_eyes":
            self.speak("Keep blinking naturally 15 to 20 times per minute. Opening ocular recovery telemetry.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "query_neck_load":
            self.speak("Each 15 degrees of forward tilt adds roughly 7 kilograms of load on your cervical spine. Opening posture studio.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "ask_coach":
            query = str(cmd.get("query", "ergonomic advice"))
            try:
                from aura.modules.llm_coach import LLMCoach
                advice = LLMCoach(self._config, self._bus, db=self._db).get_advice(query)
            except Exception:
                advice = "Keep shoulders relaxed back and screen top at eye level."
            self.speak(advice)
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "start_stretch":
            self.speak("Starting guided desk stretch and ocular relief routine. Relax your shoulders.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "score_breakdown":
            if self._db is not None:
                summary = self._db.get_today_summary()
                good_sec = summary.get("good_posture_seconds", 0)
                bad_sec = summary.get("bad_posture_seconds", 0)
                total_p = good_sec + bad_sec
                p_pts = int((good_sec / total_p * 40) if total_p > 0 else 0)

                glasses = summary.get("glasses_drunk", 0)
                goal = self._config.get("hydration", "daily_goal", default=8)
                w_pts = int(min(1.0, glasses / max(1, goal)) * 30)

                taken = summary.get("breaks_taken", 0)
                b_pts = int(min(1.0, taken / 4.0) * 30)
                total = p_pts + w_pts + b_pts

                self.speak(
                    f"Your wellness breakdown: Total score is {total} out of 100. "
                    f"Posture contributes {p_pts} of 40 points, hydration contributes {w_pts} of 30, "
                    f"and screen breaks contribute {b_pts} of 30."
                )
            else:
                self.speak("Score breakdown is based on 40 points for posture, 30 for hydration, and 30 for breaks.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "set_sensitivity":
            lvl = cmd.get("level", "medium")
            thresh_map = {"high": 12.0, "medium": 15.0, "low": 20.0}
            thresh = thresh_map.get(lvl, 15.0)
            self._config.set("posture", "alert_threshold_angle", thresh)
            self._config.save()
            self._bus.publish(EventType.CONFIG_CHANGED, section="posture", key="alert_threshold_angle", value=thresh)
            self.speak(f"Posture sensitivity adjusted to {lvl}. Threshold is now {thresh:.0f} degrees.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "set_water_goal":
            goal = cmd.get("goal", 8)
            self._config.set("hydration", "daily_goal", goal)
            self._config.save()
            self.speak(f"Daily water goal set to {goal} glasses.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "set_mute":
            mute = cmd.get("mute", True)
            self._config.set("voice", "tts_enabled", not mute)
            self._config.save()
            if mute:
                self.speak("Voice audio muted.")
            else:
                self.speak("Voice audio active.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "show_summary":
            if self._db is not None:
                summary = self._db.get_today_summary()
                score = self._db.compute_wellness_score()
                water = summary.get("glasses_drunk", 0)
                breaks = summary.get("breaks_taken", 0)
                self.speak(
                    f"Today's wellness score is {int(score)} out of 100. "
                    f"You have drank {water} glasses of water and taken {breaks} breaks."
                )
            else:
                self.speak("Showing today's summary.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "help":
            self.speak(_HELP_TEXT)

        elif action == "toggle_ghost_baseline":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak("Toggling calibrated ghost baseline overlay.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "export_report":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak("Exporting your weekly wellness PDF report to your Desktop.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "set_dnd_override":
            enabled = bool(cmd.get("enabled", True))
            self._bus.publish(EventType.ORB_STATE, orb_state="amber" if enabled else "cyan")
            self.speak(
                "Do not disturb override enabled." if enabled else "Do not disturb override disabled."
            )
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "toggle_2d_fallback":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak("Toggling 2D accessible graphics mode.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "ocular_relax":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak("Starting an ocular relaxation session. Look 20 feet away and blink slowly.")
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)

        elif action == "set_timer":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(self._get_siri_skills().start_timer(int(cmd.get("seconds", 60))))

        elif action == "timer_status":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(self._get_siri_skills().timer_status())

        elif action == "cancel_timer":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(self._get_siri_skills().cancel_timer())

        elif action == "add_note":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(self._get_siri_skills().add_note(str(cmd.get("note", ""))))

        elif action == "read_notes":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(self._get_siri_skills().read_notes())

        elif action == "clear_notes":
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(self._get_siri_skills().clear_notes())

        elif action == "battery_status":
            from aura.modules.siri_skills import get_battery_speech
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(get_battery_speech())

        elif action == "system_volume":
            from aura.modules.siri_skills import adjust_system_volume
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(adjust_system_volume(str(cmd.get("direction", "up"))))

        elif action == "take_screenshot":
            from aura.modules.siri_skills import capture_desktop_screenshot
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(capture_desktop_screenshot())

        elif action == "daily_briefing":
            from aura.modules.siri_skills import get_battery_speech
            now = datetime.now()
            bat = get_battery_speech()
            score_part = ""
            if self._db is not None:
                try:
                    s = self._db.get_today_summary()
                    goal = int(self._config.get("hydration", "daily_goal", default=8))
                    drank = int(s.get("glasses_drunk", 0))
                    sc = int(round(float(s.get("wellness_score", 0.0))))
                    score_part = f" Your wellness score is {sc} out of 100, with {drank} of {goal} glasses of water logged."
                except Exception:
                    score_part = ""
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(f"Good {('morning' if now.hour < 12 else ('afternoon' if now.hour < 17 else 'evening'))}. It is {now.strftime('%I:%M %p on %A, %B %d')}. {bat}{score_part}")

        elif action == "repeat_last":
            if self._last_spoken_text:
                self.speak(self._last_spoken_text)
            else:
                self.speak("I haven't spoken anything yet in this session.")

        elif action == "spell_word":
            self.speak(self._get_siri_skills().spell_word(str(cmd.get("word", ""))))

        elif action == "flip_coin":
            self.speak(self._get_siri_skills().flip_coin())

        elif action == "roll_dice":
            self.speak(self._get_siri_skills().roll_dice())

        elif action == "joke":
            self.speak(self._get_siri_skills().tell_joke())

        elif action in ("unit_conversion", "siri_math"):
            self._bus.publish(EventType.ORB_STATE, orb_state="cyan")
            self.speak(str(cmd.get("reply", "")))

        elif action == "cancel":
            self.interrupt_speech()
            self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

        elif action == "unknown":
            if not from_explicit_prompt and not self._is_intentional_query(text):
                logger.debug("Ignoring unrecognized passive ambient speech: %r", text)
                self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")
                return
            # Delegate general knowledge, coding, science, math & privacy guard queries to offline Copilot
            turn = self._get_copilot().process_copilot_turn(text)
            self._execute_copilot_payload(turn, text)

        else:
            # All other actions are dispatched through the event bus
            self._bus.publish(EventType.VOICE_COMMAND, **cmd)
            # Give audio feedback
            feedback = {
                "start_posture": "Starting posture monitor.",
                "stop_posture": "Stopping posture monitor.",
                "start_hydration": "Starting hydration reminders.",
                "stop_hydration": "Stopping hydration reminders.",
                "log_water": "Water logged!",
                "take_break": "Starting a break now.",
                "set_reminder": f"Reminder set for {cmd.get('minutes', 5)} minutes.",
                "quit": "Goodbye!",
            }
            msg = feedback.get(action)
            if msg:
                self.speak(msg)

    # ------------------------------------------------------------------
    # Push-to-talk
    # ------------------------------------------------------------------

    def _register_hotkey(self) -> None:
        """Register the push-to-talk keyboard hotkey."""
        try:
            import keyboard  # type: ignore[import-untyped]

            hotkey = self._config.get("voice", "push_to_talk_key")
            self._keyboard_hook = keyboard.add_hotkey(
                hotkey, self._on_push_to_talk
            )
            logger.info("Push-to-talk hotkey registered: %s", hotkey)
        except ImportError:
            logger.warning(
                "keyboard library not installed — push-to-talk disabled."
            )
        except Exception as exc:
            logger.warning("Failed to register hotkey: %s", exc)

    def _unregister_hotkey(self) -> None:
        """Remove the push-to-talk hotkey."""
        if self._keyboard_hook is not None:
            try:
                import keyboard  # type: ignore[import-untyped]
                keyboard.remove_hotkey(self._keyboard_hook)
            except Exception:
                pass
            self._keyboard_hook = None

    def trigger_listen(self) -> None:
        """Trigger Stage 2 command listening immediately (UI button, Orb, or hotkey)."""
        logger.info("Voice assistant listening triggered via UI/hotkey.")
        self.interrupt_speech()
        with self._lock:
            self._awaiting_command = True
            self._command_timeout_start = time.monotonic()
        if self._wake_listener is not None:
            self._wake_listener.activate_listening(play_chime=True)
            return
        if self._recognizer is not None:
            self._recognizer.Reset()
        self._bus.publish(EventType.VOICE_STATUS, state="listening", text="Listening... speak your command")
        self._play_chime()

    def _on_push_to_talk(self) -> None:
        """Callback for the push-to-talk hotkey or UI button."""
        self.trigger_listen()

    def _on_voice_command_event(self, event: Event) -> None:
        """Handle voice command events dispatched from UI buttons or ViewModels."""
        action = event.data.get("action", "")
        text = str(event.data.get("text", "") or "").strip()
        if action == "ask" and text:
            self.interrupt_speech()
            threading.Thread(
                target=self._handle_command,
                args=(text, True),
                daemon=True,
                name="aura-ui-prompt",
            ).start()
        elif action == "preview_voice":
            self.interrupt_speech()
            persona = str(self._config.get("voice", "voice_name", default="Susan"))
            self.speak(f"Hello, I am {persona}, your calm offline wellness assistant.")
        elif action in ("listen", "push_to_talk", "wake"):
            self.trigger_listen()
        elif action in ("cancel", "dismiss"):
            self.interrupt_speech()
            with self._lock:
                self._awaiting_command = False
                self._command_timeout_start = None
                self._follow_up_after_tts = False
            if self._wake_listener is not None:
                self._wake_listener.cancel_listening()
                return
            if self._recognizer is not None:
                self._recognizer.Reset()
            self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

    # ------------------------------------------------------------------
    # TTS worker
    # ------------------------------------------------------------------

    @staticmethod
    def _select_sapi_voice(sapi_voice: Any, preferred_name: str) -> str:
        """Select a warm Windows 11 OneCore or SAPI5 voice matching *preferred_name*."""
        import comtypes.client  # type: ignore[import-untyped]

        candidates: list[Any] = []
        # Prefer higher-quality Windows 10/11 OneCore neural/concatenative tokens first
        try:
            cat = comtypes.client.CreateObject("SAPI.SpObjectTokenCategory")
            cat.SetId(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", False)
            tokens = cat.EnumerateTokens()
            for idx in range(tokens.Count):
                candidates.append(tokens.Item(idx))
        except Exception:
            pass

        try:
            legacy = sapi_voice.GetVoices()
            for idx in range(legacy.Count):
                candidates.append(legacy.Item(idx))
        except Exception:
            pass

        search_order = [preferred_name, "Susan", "Zira", "Hazel", "Mark", "George"]
        for target in search_order:
            t_low = (target or "").strip().lower()
            if not t_low:
                continue
            for tok in candidates:
                try:
                    desc = str(tok.GetDescription())
                    if t_low in desc.lower():
                        sapi_voice.Voice = tok
                        return desc
                except Exception:
                    continue
        return "System Default"

    def _tts_worker(self) -> None:
        """Background thread that processes the TTS queue sequentially with instant cancel."""
        import sys

        try:
            import pythoncom
            pythoncom.CoInitialize()
        except Exception:
            pass

        sapi_voice = None
        engine = None
        active_voice_pref = ""
        if sys.platform.startswith("win"):
            try:
                import comtypes.client  # type: ignore[import-untyped]
                sapi_voice = comtypes.client.CreateObject("SAPI.SpVoice")
                sapi_voice.Rate = 0
                sapi_voice.Volume = 92
                active_voice_pref = str(self._config.get("voice", "voice_name", default="Susan"))
                chosen = self._select_sapi_voice(sapi_voice, active_voice_pref)
                logger.info("TTS worker initialised with OneCore/SAPI voice: %s", chosen)
            except Exception as exc:
                logger.warning("Direct SAPI.SpVoice init failed (%s); falling back to pyttsx3.", exc)
                sapi_voice = None

        if sapi_voice is None:
            try:
                import pyttsx3  # type: ignore[import-untyped]
                engine = pyttsx3.init()
                engine.setProperty("rate", 155)
                logger.info("TTS worker initialised with pyttsx3.")
            except Exception as exc:
                logger.error("pyttsx3 init failed: %s — TTS disabled.", exc)
                return

        while not self._stop_event.is_set():
            try:
                text = self._tts_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if text is None:
                # Poison pill — shut down
                break

            self._interrupt_tts_event.clear()
            try:
                self._is_speaking = True
                if self._wake_listener is not None:
                    self._wake_listener.set_paused(True)
                self._bus.publish(EventType.VOICE_STATUS, state="speaking", text=text)
                if sapi_voice is not None:
                    desired_pref = str(self._config.get("voice", "voice_name", default="Susan"))
                    if desired_pref != active_voice_pref:
                        active_voice_pref = desired_pref
                        self._select_sapi_voice(sapi_voice, active_voice_pref)
                    # SVSFlagsAsync = 1: non-blocking start so WaitUntilDone can poll interrupt event
                    sapi_voice.Speak(text, 1)
                    while not sapi_voice.WaitUntilDone(75):
                        if self._stop_event.is_set() or self._interrupt_tts_event.is_set():
                            # SVSFPurgeBeforeSpeak = 2: halt audio immediately
                            sapi_voice.Speak("", 2)
                            break
                elif engine is not None:
                    engine.say(text)
                    engine.runAndWait()
            except Exception:
                logger.exception("TTS error while speaking: %r", text)
            finally:
                if not self._interrupt_tts_event.is_set():
                    time.sleep(0.22)
                while not self._audio_queue.empty():
                    try:
                        self._audio_queue.get_nowait()
                    except queue.Empty:
                        break
                self._is_speaking = False
                with self._lock:
                    reopen = self._follow_up_after_tts and not self._interrupt_tts_event.is_set()
                    self._follow_up_after_tts = False
                    if reopen:
                        self._awaiting_command = True
                        self._command_timeout_start = time.monotonic()
                if self._wake_listener is not None:
                    if reopen:
                        self._wake_listener.schedule_follow_up(True)
                    self._wake_listener.set_paused(False)
                elif self._awaiting_command:
                    self._bus.publish(EventType.VOICE_STATUS, state="listening", text="Listening for follow-up...")
                else:
                    self._bus.publish(EventType.VOICE_STATUS, state="idle", text="")

        if engine is not None:
            try:
                engine.stop()
            except Exception:
                pass

        try:
            import pythoncom
            pythoncom.CoUninitialize()
        except Exception:
            pass
