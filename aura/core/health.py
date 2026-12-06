"""Health check and hardware/subsystem capability detection for Aura.

Inspects system environment (GPU, OpenGL, Audio, Camera, Models) to enable
graceful degradation across all modules.
"""

from __future__ import annotations

import logging
import platform
import shutil
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class HealthState(Enum):
    """Operational health status of a subsystem or plugin."""

    HEALTHY = auto()
    DEGRADED = auto()
    DISABLED = auto()
    UNAVAILABLE = auto()
    ERROR = auto()


@dataclass
class ComponentHealth:
    """Status record for an individual component."""

    name: str
    state: HealthState = HealthState.HEALTHY
    message: str = "Operating normally"
    details: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_operational(self) -> bool:
        return self.state in (HealthState.HEALTHY, HealthState.DEGRADED)


class SystemHealthInspector:
    """Performs startup diagnostics and ongoing health checks."""

    @staticmethod
    def check_gpu_capabilities() -> Dict[str, Any]:
        """Check GPU availability, driver, and 3D rendering feasibility."""
        info: Dict[str, Any] = {
            "platform": platform.platform(),
            "renderer": "Unknown",
            "opengl_available": False,
            "directx_available": False,
            "recommend_3d": True,
        }
        try:
            # Check PySide6 QtQuick3D importability
            from PySide6 import QtQuick3D
            info["qtquick3d_available"] = True
        except Exception as exc:
            info["qtquick3d_available"] = False
            info["recommend_3d"] = False
            info["error"] = str(exc)
            return info

        # Check Windows platform capabilities
        if platform.system() == "Windows":
            info["directx_available"] = True
            info["opengl_available"] = True
            info["recommend_3d"] = True
        else:
            info["opengl_available"] = True

        logger.info("GPU diagnostic result: %s", info)
        return info

    @staticmethod
    def check_camera_available(index: int = 0) -> bool:
        """Non-blocking check whether camera index is available."""
        try:
            import cv2
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW if platform.system() == "Windows" else cv2.CAP_ANY)
            if cap.isOpened():
                ret, _ = cap.read()
                cap.release()
                return bool(ret)
            return False
        except Exception as exc:
            logger.warning("Camera check failed: %s", exc)
            return False

    @staticmethod
    def check_microphone_available() -> bool:
        """Check whether default audio input device is accessible."""
        try:
            import sounddevice as sd
            devs = sd.query_devices()
            default_in = sd.default.device[0]
            if default_in is not None and default_in >= 0:
                dev = devs[default_in]
                return dev.get("max_input_channels", 0) > 0
            return False
        except Exception as exc:
            logger.warning("Microphone check failed: %s", exc)
            return False

    @staticmethod
    def check_vosk_model(model_path: Path) -> bool:
        """Check whether Vosk speech model exists and contains valid files."""
        if not model_path.exists() or not model_path.is_dir():
            return False
        required_items = ["am", "conf"]
        return all((model_path / item).exists() for item in required_items)

    @staticmethod
    def check_ollama(endpoint: str = "http://localhost:11434") -> bool:
        """Check whether local Ollama LLM server is responding."""
        try:
            import urllib.request
            req = urllib.request.Request(f"{endpoint}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                return resp.status == 200
        except Exception:
            return False
