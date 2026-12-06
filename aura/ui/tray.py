"""System tray integration using pystray and Pillow."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Callable, Optional

from PIL import Image, ImageDraw

logger = logging.getLogger(__name__)


def create_default_icon_image() -> Image.Image:
    """Generate a clean 64x64 icon in memory."""
    width = 64
    height = 64
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Circle background (vibrant blue/green gradient or solid teal)
    draw.ellipse([4, 4, width - 4, height - 4], fill="#16a085")
    # Inner ring
    draw.ellipse([8, 8, width - 8, height - 8], fill="#2ecc71")
    # Draw letter 'A'
    draw.polygon([(32, 14), (20, 50), (44, 50)], fill="#ffffff")
    draw.polygon([(32, 24), (25, 43), (39, 43)], fill="#2ecc71")

    return image


class SystemTray:
    """Windows system tray icon with menu actions and background execution."""

    def __init__(
        self,
        on_show: Callable[[], None],
        on_quit: Callable[[], None],
        on_log_water: Optional[Callable[[], None]] = None,
        on_take_break: Optional[Callable[[], None]] = None,
        on_summary: Optional[Callable[[], None]] = None,
        on_voice: Optional[Callable[[], None]] = None,
    ) -> None:
        self._on_show = on_show
        self._on_quit = on_quit
        self._on_log_water = on_log_water
        self._on_take_break = on_take_break
        self._on_summary = on_summary
        self._on_voice = on_voice

        self._icon: Any = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        """Start system tray on background thread."""
        try:
            import pystray

            # Try loading icon file from assets if available
            icon_img = None
            asset_path = Path(__file__).resolve().parent.parent.parent / "assets" / "icon.png"
            if asset_path.exists():
                try:
                    icon_img = Image.open(asset_path)
                except Exception:
                    pass

            if icon_img is None:
                icon_img = create_default_icon_image()

            menu_items = [
                pystray.MenuItem("Show Aura Studio", lambda: self._on_show(), default=True),
                pystray.MenuItem("Speak Command ('Hey Aura')", lambda: self._on_voice() if self._on_voice else None),
                pystray.MenuItem("Log Water (+250ml)", lambda: self._on_log_water() if self._on_log_water else None),
                pystray.MenuItem("Take 20s Eye Break", lambda: self._on_take_break() if self._on_take_break else None),
                pystray.MenuItem("Today's Analytics", lambda: self._on_summary() if self._on_summary else None),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Exit Aura", lambda: self._handle_quit()),
            ]

            self._icon = pystray.Icon("aura_tray", icon_img, "Aura - AI Wellness Assistant", menu=pystray.Menu(*menu_items))

            self._thread = threading.Thread(target=self._icon.run, daemon=True, name="aura-tray")
            self._thread.start()
            logger.info("System tray initialized.")
        except Exception:
            logger.warning("Could not initialize system tray (pystray). Tray will be disabled.", exc_info=True)

    def stop(self) -> None:
        """Stop tray icon."""
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None

    def notify(self, title: str, message: str) -> None:
        """Display native notification via the tray icon."""
        if self._icon is not None:
            try:
                self._icon.notify(message, title)
            except Exception as exc:
                logger.debug("Tray notify failed: %s", exc)

    def _handle_quit(self) -> None:
        self.stop()
        if self._on_quit:
            self._on_quit()
