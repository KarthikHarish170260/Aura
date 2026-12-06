"""Windows-specific system utilities for Aura.

Provides helpers for detecting user idle time, querying system information,
and managing Windows startup entries.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import logging
import platform
import sys
import winreg
from typing import Any, Dict

logger = logging.getLogger(__name__)

_APP_NAME = "Aura Wellness Assistant"
_STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


# ------------------------------------------------------------------
# LASTINPUTINFO structure for GetLastInputInfo
# ------------------------------------------------------------------

class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.wintypes.UINT),
        ("dwTime", ctypes.wintypes.DWORD),
    ]


def is_windows() -> bool:
    """Return ``True`` when running on a Windows platform."""
    return sys.platform.startswith("win")


def get_idle_time() -> float:
    """Return seconds since the last user keyboard / mouse input.

    Uses the Win32 ``GetLastInputInfo`` API.  On non-Windows platforms
    this always returns ``0.0``.

    Returns:
        Idle duration in seconds.
    """
    if not is_windows():
        return 0.0

    try:
        lii = _LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(_LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            logger.warning("GetLastInputInfo failed.")
            return 0.0
        millis_now = ctypes.windll.kernel32.GetTickCount()
        idle_ms = millis_now - lii.dwTime
        # Handle tick-count wrap-around (every ~49.7 days).
        if idle_ms < 0:
            idle_ms += 0xFFFFFFFF + 1
        return idle_ms / 1000.0
    except Exception:
        logger.exception("Error reading system idle time.")
        return 0.0


def get_system_info() -> Dict[str, Any]:
    """Collect basic system information.

    Returns:
        A dictionary containing ``platform``, ``platform_version``,
        ``python_version``, ``architecture``, and ``machine``.
    """
    return {
        "platform": platform.system(),
        "platform_version": platform.version(),
        "python_version": platform.python_version(),
        "architecture": platform.architecture()[0],
        "machine": platform.machine(),
    }


def add_to_startup(enable: bool = True) -> bool:
    """Add or remove Aura from the Windows startup registry.

    Modifies ``HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Run``
    to launch Aura automatically on login.

    Args:
        enable: ``True`` to add Aura to startup; ``False`` to remove it.

    Returns:
        ``True`` on success, ``False`` on failure (also logs the error).
    """
    if not is_windows():
        logger.warning("add_to_startup is only supported on Windows.")
        return False

    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            _STARTUP_KEY,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE,
        )
        try:
            if enable:
                exe_path = sys.executable
                # When running as a frozen PyInstaller bundle, use the exe directly.
                script = getattr(sys, "_MEIPASS", None)
                if script is None:
                    # Running from source — launch via python -m aura
                    value = f'"{exe_path}" -m aura'
                else:
                    value = f'"{exe_path}"'
                winreg.SetValueEx(key, _APP_NAME, 0, winreg.REG_SZ, value)
                logger.info("Added Aura to Windows startup.")
            else:
                try:
                    winreg.DeleteValue(key, _APP_NAME)
                    logger.info("Removed Aura from Windows startup.")
                except FileNotFoundError:
                    logger.info("Aura was not in Windows startup; nothing to remove.")
        finally:
            winreg.CloseKey(key)
        return True
    except OSError:
        logger.exception("Failed to modify Windows startup registry.")
        return False
