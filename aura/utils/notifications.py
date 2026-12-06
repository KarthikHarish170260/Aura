"""Desktop notification and overlay helpers for Aura.

Provides :func:`send_notification` (toast / plyer / tkinter fallback) and
:func:`show_overlay` (full-screen break-reminder overlay).  All public
functions are thread-safe.
"""

from __future__ import annotations

import logging
import threading
import tkinter as tk
from typing import Callable, Optional

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Toast / system notification
# ------------------------------------------------------------------

def send_notification(
    title: str,
    message: str,
    timeout: int = 10,
) -> None:
    """Display a desktop toast notification.

    Resolution order:

    1. **win10toast** — native Windows 10/11 toast.
    2. **plyer** — cross-platform fallback.
    3. **tkinter Toplevel** — last-resort overlay that auto-dismisses.

    All approaches are executed on background threads so the caller is
    never blocked by the notification lifecycle.

    Args:
        title: Notification title.
        message: Body text.
        timeout: Seconds before the notification auto-dismisses.
    """

    def _try_win10toast() -> bool:
        import importlib.util

        if importlib.util.find_spec("win10toast") is None:
            return False
        try:
            from win10toast import ToastNotifier  # type: ignore[import-untyped]

            toaster = ToastNotifier()
            toaster.show_toast(
                title,
                message,
                duration=timeout,
                threaded=True,
            )
            logger.debug("Notification sent via win10toast.")
            return True
        except Exception:
            logger.debug("win10toast failed.", exc_info=True)
            return False

    def _try_plyer() -> bool:
        try:
            from plyer import notification as plyer_notification  # type: ignore[import-untyped]

            plyer_notification.notify(
                title=title,
                message=message,
                timeout=timeout,
                app_name="Aura",
            )
            logger.debug("Notification sent via plyer.")
            return True
        except Exception:
            logger.debug("plyer unavailable or failed.", exc_info=True)
            return False

    def _fallback_tkinter() -> None:
        _show_tkinter_notification(title, message, timeout)

    def _dispatch() -> None:
        if _try_win10toast():
            return
        if _try_plyer():
            return
        _fallback_tkinter()

    thread = threading.Thread(target=_dispatch, daemon=True, name="notification")
    thread.start()


def _show_tkinter_notification(title: str, message: str, timeout: int) -> None:
    """Show a simple tkinter Toplevel as a notification popup.

    This runs its own short-lived mainloop on the calling thread.
    """
    try:
        root = tk.Tk()
        root.withdraw()

        popup = tk.Toplevel(root)
        popup.title("Aura")
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)

        # Position in the bottom-right corner of the screen.
        screen_w = popup.winfo_screenwidth()
        screen_h = popup.winfo_screenheight()
        win_w, win_h = 320, 100
        x = screen_w - win_w - 20
        y = screen_h - win_h - 60
        popup.geometry(f"{win_w}x{win_h}+{x}+{y}")
        popup.configure(bg="#2b2b2b")

        tk.Label(
            popup,
            text=title,
            font=("Segoe UI", 11, "bold"),
            fg="#ffffff",
            bg="#2b2b2b",
            anchor="w",
        ).pack(fill="x", padx=10, pady=(10, 2))

        tk.Label(
            popup,
            text=message,
            font=("Segoe UI", 10),
            fg="#cccccc",
            bg="#2b2b2b",
            anchor="w",
            wraplength=300,
        ).pack(fill="x", padx=10, pady=(0, 10))

        popup.after(timeout * 1000, root.destroy)
        popup.bind("<Button-1>", lambda _e: root.destroy())
        root.mainloop()
        logger.debug("Notification shown via tkinter fallback.")
    except Exception:
        logger.exception("tkinter notification fallback failed.")


# ------------------------------------------------------------------
# Full-screen break overlay
# ------------------------------------------------------------------

def show_overlay(
    title: str,
    message: str,
    duration: int,
    on_dismiss: Optional[Callable[[], None]] = None,
) -> None:
    """Show a semi-transparent full-screen overlay for break reminders.

    The overlay displays a countdown timer and a *Dismiss* button.  It
    runs on a dedicated thread with its own tkinter mainloop so it never
    blocks the caller.

    Args:
        title: Large heading text.
        message: Supporting instruction text.
        duration: Countdown length in seconds.
        on_dismiss: Optional callback invoked when the user dismisses
            the overlay or the countdown expires.
    """
    thread = threading.Thread(
        target=_overlay_thread,
        args=(title, message, duration, on_dismiss),
        daemon=True,
        name="break-overlay",
    )
    thread.start()


def _overlay_thread(
    title: str,
    message: str,
    duration: int,
    on_dismiss: Optional[Callable[[], None]],
) -> None:
    """Create and run the break overlay window."""
    try:
        root = tk.Tk()
        root.attributes("-fullscreen", True)
        root.attributes("-topmost", True)
        root.configure(bg="#1a1a2e")
        # Semi-transparent on Windows.
        try:
            root.attributes("-alpha", 0.92)
        except tk.TclError:
            pass

        remaining = [duration]

        # Title label
        tk.Label(
            root,
            text=title,
            font=("Segoe UI", 36, "bold"),
            fg="#e0e0ff",
            bg="#1a1a2e",
        ).pack(pady=(root.winfo_screenheight() // 4, 10))

        # Message label
        tk.Label(
            root,
            text=message,
            font=("Segoe UI", 18),
            fg="#b0b0d0",
            bg="#1a1a2e",
            wraplength=600,
        ).pack(pady=(0, 30))

        # Countdown label
        countdown_var = tk.StringVar(value=_format_time(remaining[0]))
        countdown_label = tk.Label(
            root,
            textvariable=countdown_var,
            font=("Segoe UI", 48, "bold"),
            fg="#ffffff",
            bg="#1a1a2e",
        )
        countdown_label.pack(pady=(0, 40))

        def _dismiss() -> None:
            root.destroy()
            if on_dismiss is not None:
                try:
                    on_dismiss()
                except Exception:
                    logger.exception("Error in overlay on_dismiss callback.")

        # Dismiss button
        dismiss_btn = tk.Button(
            root,
            text="Dismiss",
            font=("Segoe UI", 14),
            fg="#ffffff",
            bg="#4a4a8a",
            activebackground="#6a6aaa",
            activeforeground="#ffffff",
            relief="flat",
            padx=30,
            pady=10,
            command=_dismiss,
        )
        dismiss_btn.pack()

        def _tick() -> None:
            remaining[0] -= 1
            if remaining[0] <= 0:
                _dismiss()
                return
            countdown_var.set(_format_time(remaining[0]))
            root.after(1000, _tick)

        root.after(1000, _tick)
        root.bind("<Escape>", lambda _e: _dismiss())

        root.mainloop()
        logger.debug("Break overlay closed.")
    except Exception:
        logger.exception("Break overlay failed.")


def _format_time(seconds: int) -> str:
    """Format *seconds* as ``M:SS``."""
    minutes, secs = divmod(max(0, seconds), 60)
    return f"{minutes}:{secs:02d}"
