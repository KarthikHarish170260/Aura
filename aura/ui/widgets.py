"""Reusable CustomTkinter UI widgets for Aura."""

from __future__ import annotations

import logging
import math
import random
import tkinter as tk
from typing import Any, Callable, Optional

import customtkinter as ctk

logger = logging.getLogger(__name__)

# Color palette constants
COLOR_ACTIVE = "#2ecc71"    # Green
COLOR_WARNING = "#f39c12"   # Orange / Yellow
COLOR_ERROR = "#e74c3c"     # Red
COLOR_STOPPED = "#7f8c8d"   # Gray
COLOR_PRIMARY = "#3498db"   # Accent Blue


class StatusCard(ctk.CTkFrame):
    """Card displaying a module's status, live metrics, and a toggle button."""

    def __init__(
        self,
        parent: Any,
        title: str,
        on_toggle: Optional[Callable[[bool], None]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            parent,
            corner_radius=14,
            fg_color=("#FFFFFF", "#141B26"),
            border_width=1,
            border_color=("#E2E8F0", "#212D3F"),
            **kwargs,
        )
        self._title = title
        self._on_toggle = on_toggle
        self._is_active = False

        self.grid_columnconfigure(1, weight=1)

        # Status indicator circle / pill
        self._indicator = ctk.CTkLabel(
            self,
            text="●",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=COLOR_STOPPED,
            width=22,
        )
        self._indicator.grid(row=0, column=0, padx=(16, 6), pady=(14, 4), sticky="w")

        # Module Title
        self._title_label = ctk.CTkLabel(
            self,
            text=self._title,
            font=ctk.CTkFont(size=15, weight="bold"),
            anchor="w",
        )
        self._title_label.grid(row=0, column=1, padx=4, pady=(14, 4), sticky="w")

        # Start / Stop Toggle Switch or Button
        self._toggle_btn = ctk.CTkButton(
            self,
            text="Start",
            width=76,
            height=28,
            corner_radius=14,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._handle_toggle,
        )
        self._toggle_btn.grid(row=0, column=2, padx=16, pady=(14, 4), sticky="e")

        # Status text & description
        self._status_label = ctk.CTkLabel(
            self,
            text="Inactive",
            font=ctk.CTkFont(size=12, weight="normal"),
            text_color="gray70",
            anchor="w",
        )
        self._status_label.grid(row=1, column=1, columnspan=2, padx=4, pady=(0, 3), sticky="w")

        # Extra info line
        self._info_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="gray50",
            anchor="w",
        )
        self._info_label.grid(row=2, column=1, columnspan=2, padx=4, pady=(0, 14), sticky="w")

    def _handle_toggle(self) -> None:
        new_state = not self._is_active
        if self._on_toggle:
            self._on_toggle(new_state)

    def set_active(self, active: bool) -> None:
        """Set toggle state without triggering callback."""
        self._is_active = active
        if active:
            self._toggle_btn.configure(text="Stop", fg_color="#EF4444", hover_color="#DC2626")
        else:
            self._toggle_btn.configure(text="Start", fg_color=("#3B8ED0", "#2563EB"), hover_color=("#36719F", "#1D4ED8"))

    def set_status(
        self,
        status_text: str,
        state_type: str = "stopped",
        info_text: Optional[str] = None,
    ) -> None:
        """Update the card status display."""
        color_map = {
            "active": COLOR_ACTIVE,
            "good": COLOR_ACTIVE,
            "warning": COLOR_WARNING,
            "bad": COLOR_WARNING,
            "error": COLOR_ERROR,
            "no_camera": COLOR_ERROR,
            "no_person": COLOR_WARNING,
            "stopped": COLOR_STOPPED,
        }
        color = color_map.get(state_type, COLOR_STOPPED)
        self._indicator.configure(text_color=color)
        self._status_label.configure(text=status_text)
        if info_text is not None:
            self._info_label.configure(text=info_text)


class MetricCard(ctk.CTkFrame):
    """3D Glassmorphic card displaying a single key metric with specular highlight, recessed progress & inline action."""

    def __init__(
        self,
        parent: Any,
        title: str,
        initial_value: str = "--",
        unit: str = "",
        subtext: str = "",
        accent_color: str = "#00F0FF",
        action_text: Optional[str] = None,
        action_callback: Optional[Callable[[], None]] = None,
        has_progress: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            parent,
            corner_radius=14,
            fg_color=("#FFFFFF", "#0B1020"),
            border_width=1,
            border_color=("#E2E8F0", "#1E2A42"),
            **kwargs,
        )
        self._unit = unit
        self._accent_color = accent_color
        self._action_callback = action_callback

        self.grid_columnconfigure(0, weight=1)

        # 3D Specular top highlight bevel line
        self._specular = ctk.CTkFrame(
            self,
            height=2,
            corner_radius=1,
            fg_color=("#F1F5F9", "#1E293B"),
        )
        self._specular.grid(row=0, column=0, sticky="ew", padx=10, pady=(2, 0))

        # Header Row: Title & Optional mini action button
        header_row = ctk.CTkFrame(self, fg_color="transparent")
        header_row.grid(row=1, column=0, sticky="ew", padx=14, pady=(8, 2))
        header_row.grid_columnconfigure(0, weight=1)

        self._title_label = ctk.CTkLabel(
            header_row,
            text=title,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="gray65",
            anchor="w",
        )
        self._title_label.grid(row=0, column=0, sticky="w")

        if action_text and action_callback:
            self._action_btn = ctk.CTkButton(
                header_row,
                text=action_text,
                font=ctk.CTkFont(size=11, weight="bold"),
                width=66,
                height=24,
                corner_radius=12,
                fg_color=("#E2E8F0", "#162032"),
                hover_color=("#CBD5E1", "#253450"),
                text_color=("gray10", "gray90"),
                border_width=1,
                border_color=("#CBD5E1", "#2A3A58"),
                command=self._action_callback,
            )
            self._action_btn.grid(row=0, column=1, sticky="e")
        else:
            self._action_btn = None

        # Value label
        self._value_label = ctk.CTkLabel(
            self,
            text=f"{initial_value} {unit}".strip(),
            font=ctk.CTkFont(size=25, weight="bold"),
            text_color=self._accent_color,
            anchor="w",
        )
        self._value_label.grid(row=2, column=0, padx=14, pady=(2, 2), sticky="w")

        # Optional Progress Bar (Recessed 3D groove)
        self._has_progress = has_progress
        if has_progress:
            self._progress = ctk.CTkProgressBar(
                self,
                height=6,
                corner_radius=3,
                progress_color=self._accent_color,
                fg_color=("#E2E8F0", "#060913"),
                border_width=1,
                border_color=("#CBD5E1", "#121A2B"),
            )
            self._progress.grid(row=3, column=0, sticky="ew", padx=14, pady=(4, 6))
            self._progress.set(0.0)

        # Subtext label
        self._subtext_label = ctk.CTkLabel(
            self,
            text=subtext,
            font=ctk.CTkFont(size=11),
            text_color="gray55",
            anchor="w",
        )
        self._subtext_label.grid(row=4 if has_progress else 3, column=0, padx=14, pady=(0, 12), sticky="w")

    def update_value(
        self,
        value: Any,
        subtext: Optional[str] = None,
        progress: Optional[float] = None,
        color: Optional[str] = None,
    ) -> None:
        """Update value, subtext, progress bar, and accent color."""
        val_str = f"{value} {self._unit}".strip()
        self._value_label.configure(text=val_str)
        if color is not None:
            self._value_label.configure(text_color=color)
            if self._has_progress:
                self._progress.configure(progress_color=color)
        if subtext is not None:
            self._subtext_label.configure(text=subtext)
        if self._has_progress and progress is not None:
            clamped = max(0.0, min(1.0, float(progress)))
            self._progress.set(clamped)


class AuraOrbWidget(ctk.CTkFrame):
    """Interactive 3D Animated Siri AI Orb on a Tkinter Canvas with real-time speech reactivity."""

    def __init__(
        self,
        parent: Any,
        size: int = 76,
        on_click: Optional[Callable[[], None]] = None,
        get_energy_func: Optional[Callable[[], float]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._size = size
        self._half = size / 2.0
        self._on_click = on_click
        self._get_energy = get_energy_func
        self._state = "idle"  # idle, listening, heard, speaking
        self._phase = 0.0
        self._energy = 0.0

        self._canvas = tk.Canvas(
            self,
            width=size,
            height=size,
            bg="#080B14",
            highlightthickness=0,
            cursor="hand2" if on_click else "",
        )
        self._canvas.pack(fill="both", expand=True)
        if on_click:
            self._canvas.bind("<Button-1>", lambda e: self._on_click())

        # Ambient floating orbital particles: [angle, radius_ratio, speed, size]
        self._particles = [
            [random.uniform(0, 6.28), random.uniform(0.65, 1.25), random.uniform(0.02, 0.045), random.choice([1.5, 2.0, 2.5])]
            for _ in range(7)
        ]

        self._animate()

    def set_state(self, state: str, text: str = "") -> None:
        self._state = state

    def set_energy(self, energy: float) -> None:
        self._energy = max(0.0, min(1.0, energy))

    def set_audio_source(self, get_energy_func: Callable[[], float]) -> None:
        self._get_energy = get_energy_func

    def _animate(self) -> None:
        if not self.winfo_exists():
            return

        try:
            # Query real-time audio energy if source is attached
            if self._get_energy is not None:
                live_e = self._get_energy()
                self._energy = 0.6 * self._energy + 0.4 * max(0.0, min(1.0, live_e))

            self._phase += 0.08 + self._energy * 0.12
            self._canvas.delete("all")
            cx, cy = self._half, self._half

            # Base radius and energy pulse
            if self._state == "listening":
                base_r = self._size * 0.30 + self._energy * (self._size * 0.14)
                core_fill = "#042F4A"
                border_col = "#00F0FF"
                glow_col1 = "#00F0FF"
                glow_col2 = "#38BDF8"
                specular_col = "#E0F7FF"
            elif self._state == "heard":
                base_r = self._size * 0.32
                core_fill = "#064E3B"
                border_col = "#00FF9D"
                glow_col1 = "#00FF9D"
                glow_col2 = "#10B981"
                specular_col = "#ECFDF5"
            elif self._state == "speaking":
                base_r = self._size * 0.28 + self._energy * (self._size * 0.16)
                core_fill = "#4A044E"
                border_col = "#D946EF"
                glow_col1 = "#D946EF"
                glow_col2 = "#8B5CF6"
                specular_col = "#FDF4FF"
            else:  # idle
                # Gentle celestial breathing
                breath = math.sin(self._phase * 0.7) * (self._size * 0.02)
                base_r = self._size * 0.26 + breath
                core_fill = "#0B1020"
                border_col = "#00F0FF"
                glow_col1 = "#00F0FF"
                glow_col2 = "#8B5CF6"
                specular_col = "#E0F2FE"

            # 1. Outer ethereal glow ring
            glow_r = base_r * 1.38 + math.sin(self._phase * 1.2) * 2.5
            self._canvas.create_oval(
                cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r,
                outline=glow_col2, width=1
            )

            # Secondary subtle concentric aura ring
            glow_r2 = base_r * 1.18 + math.cos(self._phase * 0.9) * 1.5
            self._canvas.create_oval(
                cx - glow_r2, cy - glow_r2, cx + glow_r2, cy + glow_r2,
                outline=glow_col1, width=1
            )

            # 2. Ambient orbiting 3D particles on tilted plane
            part_colors = ["#00F0FF", "#8B5CF6", "#00FF9D", "#FF007F", "#38BDF8", "#F472B6", "#A7F3D0"]
            for idx, p in enumerate(self._particles):
                p[0] = (p[0] + p[2]) % 6.28
                pr = base_r * p[1]
                px = cx + math.cos(p[0]) * pr
                py = cy + math.sin(p[0]) * pr * 0.72  # 3D tilted plane
                ps = p[3]
                p_col = part_colors[idx % len(part_colors)]
                self._canvas.create_oval(
                    px - ps, py - ps, px + ps, py + ps,
                    fill=p_col, outline=""
                )

            # 3. Four Intertwined Harmonic Siri Wave Ribbons
            ribbons = [
                # (color, width, freq1, freq2, phase_scale, phase_shift)
                ("#00F0FF", 2.2, 3.0, 2.0, 1.0, 0.0),
                ("#8B5CF6", 1.8, 2.0, 4.0, 1.3, 1.2),
                ("#00FF9D", 1.6, 4.0, 1.5, 0.8, 2.5),
                ("#FF007F", 1.5, 3.5, 2.5, 1.1, 3.8),
            ]
            steps = 28
            for r_col, r_w, f1, f2, p_scale, p_shift in ribbons:
                pts = []
                for i in range(steps):
                    theta = (i / steps) * 2 * math.pi
                    harm = (
                        math.sin(theta * f1 + self._phase * p_scale + p_shift) * 2.8 +
                        math.cos(theta * f2 - self._phase * (p_scale * 1.2)) * 2.2
                    ) * (0.35 + self._energy * 2.2)
                    wr = base_r + harm
                    pts.extend([cx + wr * math.cos(theta), cy + wr * math.sin(theta)])
                if len(pts) >= 6:
                    self._canvas.create_polygon(
                        pts, outline=r_col, fill="", width=r_w
                    )

            # 4. Central 3D sphere body with deep gradient core
            self._canvas.create_oval(
                cx - base_r, cy - base_r, cx + base_r, cy + base_r,
                fill=core_fill, outline=border_col, width=1.5
            )

            # 5. 3D specular glass reflection highlight
            spec_w = base_r * 0.42
            spec_h = base_r * 0.22
            off_x = cx - base_r * 0.40
            off_y = cy - base_r * 0.45
            self._canvas.create_oval(
                off_x, off_y, off_x + spec_w, off_y + spec_h,
                fill=specular_col, outline=""
            )

        except Exception:
            pass

        self.after(30, self._animate)


class VoiceHudWidget(ctk.CTkFrame):
    """Interactive glassmorphic voice assistant HUD with 3D Siri AI Orb, live EQ & speech controls."""

    def __init__(
        self,
        parent: Any,
        on_trigger_speak: Optional[Callable[[], None]] = None,
        get_energy_func: Optional[Callable[[], float]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            parent,
            corner_radius=14,
            fg_color=("#F8FAFC", "#0B1020"),
            border_width=1,
            border_color=("#CBD5E1", "#1E2A42"),
            **kwargs,
        )
        self._on_trigger_speak = on_trigger_speak

        self.grid_columnconfigure(1, weight=1)

        # 3D Animated Siri AI Orb
        self._orb = AuraOrbWidget(
            self,
            size=74,
            on_click=self._handle_click_speak,
            get_energy_func=get_energy_func,
        )
        self._orb.grid(row=0, column=0, rowspan=2, padx=(8, 6), pady=6, sticky="w")

        # Center Column: State Badge, Equalizer & Dynamic Siri Subtitle
        text_container = ctk.CTkFrame(self, fg_color="transparent")
        text_container.grid(row=0, column=1, rowspan=2, padx=4, pady=6, sticky="nsew")
        text_container.grid_columnconfigure(0, weight=1)

        # Top row: Status label + Live Equalizer bars
        top_row = ctk.CTkFrame(text_container, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="w")

        # AI Status Line
        self._status_lbl = ctk.CTkLabel(
            top_row,
            text="● AURA AI • READY",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#00F0FF",
            anchor="w",
        )
        self._status_lbl.pack(side="left")

        # Live 5-bar Equalizer canvas
        self._eq_canvas = tk.Canvas(
            top_row,
            width=32,
            height=14,
            bg="#0B1020",
            highlightthickness=0,
        )
        self._eq_canvas.pack(side="left", padx=(8, 0))

        # Dynamic Siri Transcript Subtitle
        self._subtitle_lbl = ctk.CTkLabel(
            text_container,
            text="Say 'Aura', ask 'How is my posture?', or tap Speak",
            font=ctk.CTkFont(size=11),
            text_color="gray65",
            anchor="w",
        )
        self._subtitle_lbl.grid(row=1, column=0, sticky="w")

        # Interactive 3D Action Button
        self._speak_btn = ctk.CTkButton(
            self,
            text="🎤 Speak",
            width=84,
            height=30,
            corner_radius=15,
            fg_color=("#2563EB", "#1D4ED8"),
            hover_color=("#1D4ED8", "#2563EB"),
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._handle_click_speak,
        )
        self._speak_btn.grid(row=0, column=2, rowspan=2, padx=(6, 12), pady=8, sticky="e")

        self._animate_eq()

    def _animate_eq(self) -> None:
        """Animate live reactive audio equalizer bars synchronized with Orb."""
        if not self.winfo_exists():
            return
        try:
            energy = self._orb._energy
            phase = self._orb._phase
            self._eq_canvas.delete("all")
            colors = ["#00F0FF", "#8B5CF6", "#00FF9D", "#38BDF8", "#FF007F"]
            w = 3
            gap = 3
            for i, col in enumerate(colors):
                x = 2 + i * (w + gap)
                pulse = math.sin(phase * 2.2 + i * 1.3) * 2.5
                h = max(3, min(14, int(3 + energy * 10 + pulse)))
                y0 = 14 - h
                self._eq_canvas.create_rectangle(x, y0, x + w, 14, fill=col, outline="")
        except Exception:
            pass
        self.after(40, self._animate_eq)

    def _handle_click_speak(self) -> None:
        if self._on_trigger_speak:
            self._on_trigger_speak()

    def set_audio_source(self, get_energy_func: Callable[[], float]) -> None:
        """Attach audio energy source to 3D orb."""
        self._orb.set_audio_source(get_energy_func)

    def update_state(
        self,
        state: str,
        text: str = "",
        action: str = "",
        is_partial: bool = False,
    ) -> None:
        """Update live voice HUD display according to voice assistant events."""
        self._orb.set_state(state, text)
        if state == "listening":
            if is_partial:
                self._status_lbl.configure(text="● AURA AI • HEARING...", text_color="#00F0FF")
                self._subtitle_lbl.configure(text=f'"{text}..."')
                self._speak_btn.configure(fg_color="#0891B2", text="Hearing")
            else:
                self._status_lbl.configure(text="● AURA AI • LISTENING...", text_color="#00F0FF")
                self._subtitle_lbl.configure(text=text or "Listening for command... speak clearly")
                self._speak_btn.configure(fg_color="#0891B2", text="Listening")
        elif state == "heard":
            act_text = f" • {action.replace('_', ' ').title()}" if action else ""
            self._status_lbl.configure(text=f"● RECOGNIZED{act_text}", text_color="#00FF9D")
            self._subtitle_lbl.configure(text=f'"{text}"')
            self._speak_btn.configure(fg_color="#059669", text="Done")
        elif state == "speaking":
            self._status_lbl.configure(text="● AURA AI • SPEAKING", text_color="#D946EF")
            self._subtitle_lbl.configure(text=text[:65] + ("..." if len(text) > 65 else ""))
            self._speak_btn.configure(fg_color="#7C3AED", text="Speaking")
        else:  # idle
            self._status_lbl.configure(text="● AURA AI • READY", text_color="#00F0FF")
            self._subtitle_lbl.configure(text="Say 'Aura', ask 'How is my posture?', or tap Speak")
            self._speak_btn.configure(fg_color=("#2563EB", "#1D4ED8"), text="🎤 Speak")


class CountdownOverlay(tk.Toplevel):
    """Full-screen break countdown overlay."""

    def __init__(
        self,
        duration_seconds: int = 20,
        break_type: str = "20-20-20 Screen Break",
        message: str = "Look at an object at least 20 feet away for 20 seconds.",
        on_complete: Optional[Callable[[], None]] = None,
        on_skip: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._remaining = duration_seconds
        self._duration = duration_seconds
        self._on_complete = on_complete
        self._on_skip = on_skip
        self._cancelled = False

        self.title("Aura - Rest Your Eyes")
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.92)
        self.configure(bg="#1a1a24")

        # Container frame
        container = tk.Frame(self, bg="#1a1a24")
        container.place(relx=0.5, rely=0.5, anchor="center")

        title_lbl = tk.Label(
            container,
            text=break_type,
            font=("Segoe UI", 28, "bold"),
            fg="#61afef",
            bg="#1a1a24",
        )
        title_lbl.pack(pady=(0, 16))

        msg_lbl = tk.Label(
            container,
            text=message,
            font=("Segoe UI", 16),
            fg="#abb2bf",
            bg="#1a1a24",
            wraplength=600,
        )
        msg_lbl.pack(pady=(0, 30))

        self._timer_lbl = tk.Label(
            container,
            text=str(self._remaining),
            font=("Segoe UI", 64, "bold"),
            fg="#98c379",
            bg="#1a1a24",
        )
        self._timer_lbl.pack(pady=(0, 40))

        skip_btn = tk.Button(
            container,
            text="Skip Break",
            font=("Segoe UI", 12),
            bg="#3e4451",
            fg="#ffffff",
            activebackground="#4b5263",
            activeforeground="#ffffff",
            relief="flat",
            padx=20,
            pady=8,
            cursor="hand2",
            command=self._handle_skip,
        )
        skip_btn.pack()

        self._tick()

    def _tick(self) -> None:
        if self._cancelled:
            return
        if self._remaining <= 0:
            if self._on_complete:
                self._on_complete()
            self.destroy()
            return

        self._timer_lbl.configure(text=str(self._remaining))
        self._remaining -= 1
        self.after(1000, self._tick)

    def _handle_skip(self) -> None:
        self._cancelled = True
        if self._on_skip:
            self._on_skip()
        self.destroy()


class CalibrationDialog(ctk.CTkToplevel):
    """Modal dialog guiding the user through 10-second posture calibration."""

    def __init__(
        self,
        parent: Any,
        on_start_calibration: Callable[[], None],
        on_cancel: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._on_start = on_start_calibration
        self._on_cancel = on_cancel

        self.title("Aura - Posture Calibration")
        self.geometry("450x320")
        self.resizable(False, False)
        self.attributes("-topmost", True)

        self.grid_columnconfigure(0, weight=1)

        self._title = ctk.CTkLabel(
            self,
            text="Calibrate Your Good Posture",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        self._title.pack(padx=20, pady=(20, 10))

        self._desc = ctk.CTkLabel(
            self,
            text=(
                "1. Sit comfortably upright facing your monitor.\n"
                "2. Relax your shoulders and keep your head straight.\n"
                "3. Ensure your webcam can see your face and shoulders.\n"
                "4. Click Start and hold your posture for 10 seconds."
            ),
            font=ctk.CTkFont(size=13),
            justify="left",
        )
        self._desc.pack(padx=20, pady=10)

        self._progress = ctk.CTkProgressBar(self, width=320)
        self._progress.pack(padx=20, pady=10)
        self._progress.set(0)

        self._status = ctk.CTkLabel(
            self,
            text="Ready when you are",
            font=ctk.CTkFont(size=12),
            text_color="gray70",
        )
        self._status.pack(padx=20, pady=5)

        self._btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._btn_frame.pack(padx=20, pady=(10, 20))

        self._start_btn = ctk.CTkButton(
            self._btn_frame,
            text="Start Calibration",
            command=self._start,
        )
        self._start_btn.pack(side="left", padx=5)

        self._close_btn = ctk.CTkButton(
            self._btn_frame,
            text="Cancel",
            fg_color="gray40",
            hover_color="gray30",
            command=self._close,
        )
        self._close_btn.pack(side="left", padx=5)

    def _start(self) -> None:
        self._start_btn.configure(state="disabled")
        self._status.configure(text="Calibrating... Hold still")
        self._progress.set(0.0)
        self._on_start()

    def update_progress(self, ratio: float, text: str) -> None:
        """Update progress bar (0.0 - 1.0) and status message."""
        self._progress.set(min(1.0, max(0.0, ratio)))
        self._status.configure(text=text)

    def finish_calibration(self, success: bool, message: str) -> None:
        """Indicate completion."""
        self._progress.set(1.0 if success else 0.0)
        self._status.configure(
            text=message,
            text_color=COLOR_ACTIVE if success else COLOR_ERROR,
        )
        self._start_btn.configure(text="Done", state="normal", command=self._close)

    def _close(self) -> None:
        if self._on_cancel:
            self._on_cancel()
        self.destroy()


class ToastNotification(ctk.CTkToplevel):
    """CustomTkinter popup toast notification in the bottom right corner."""

    def __init__(
        self,
        title: str,
        message: str,
        duration_ms: int = 5000,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.overrideredirect(True)
        self.attributes("-topmost", True)

        width = 320
        height = 90

        # Position at bottom right of primary screen
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        pos_x = screen_w - width - 20
        pos_y = screen_h - height - 60

        self.geometry(f"{width}x{height}+{pos_x}+{pos_y}")

        card = ctk.CTkFrame(self, corner_radius=10, border_width=1, border_color="#3498db")
        card.pack(fill="both", expand=True, padx=2, pady=2)

        lbl_title = ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#61afef",
            anchor="w",
        )
        lbl_title.pack(fill="x", padx=12, pady=(8, 2))

        lbl_msg = ctk.CTkLabel(
            card,
            text=message,
            font=ctk.CTkFont(size=12),
            wraplength=290,
            justify="left",
            anchor="w",
        )
        lbl_msg.pack(fill="x", padx=12, pady=(0, 8))

        self.after(duration_ms, self.destroy)


class LiveCameraDialog(ctk.CTkToplevel):
    """Interactive real-time webcam visualizer displaying 3D futuristic computer vision posture HUD."""

    def __init__(
        self,
        parent: Any,
        posture_mod: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._posture_mod = posture_mod
        self._current_photo: Optional[Any] = None

        self.title("Aura - 3D Posture Computer Vision HUD")
        self.geometry("760x680")
        self.minsize(720, 620)
        self.attributes("-topmost", True)
        self.configure(fg_color="#080B14")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(12, 6))

        title = ctk.CTkLabel(
            header,
            text="⚡  AURA AI VISION // POSTURE HUD",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#00F0FF",
            anchor="w",
        )
        title.pack(fill="x")

        sub = ctk.CTkLabel(
            header,
            text="Real-time 3D pose alignment & screen distance analysis (RAM-only • Zero disk storage)",
            font=ctk.CTkFont(size=11),
            text_color="gray65",
            anchor="w",
        )
        sub.pack(fill="x")

        # Camera frame display (3D Glass container)
        self._video_card = ctk.CTkFrame(
            self,
            corner_radius=14,
            fg_color="#050811",
            border_width=1,
            border_color="#1E2A42",
        )
        self._video_card.pack(fill="both", expand=True, padx=16, pady=8)

        self._video_lbl = ctk.CTkLabel(
            self._video_card,
            text="Initializing 3D neural posture feed...",
            font=ctk.CTkFont(size=14),
            text_color="gray60",
        )
        self._video_lbl.pack(fill="both", expand=True, padx=8, pady=8)

        # Telemetry footer & Controls
        footer = ctk.CTkFrame(
            self,
            corner_radius=12,
            fg_color="#0D1120",
            border_width=1,
            border_color="#1E2A42",
        )
        footer.pack(fill="x", padx=16, pady=(0, 14))

        self._telemetry_lbl = ctk.CTkLabel(
            footer,
            text="Waiting for live telemetry...",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#00F0FF",
            anchor="w",
        )
        self._telemetry_lbl.pack(side="left", fill="x", expand=True, padx=16, pady=10)

        btn_close = ctk.CTkButton(
            footer,
            text="Close Feed",
            width=100,
            height=32,
            corner_radius=16,
            fg_color="#1E293B",
            hover_color="#334155",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_close,
        )
        btn_close.pack(side="right", padx=(6, 12), pady=10)

        btn_calibrate = ctk.CTkButton(
            footer,
            text="📐 Calibrate Baseline",
            height=32,
            corner_radius=16,
            fg_color="#6D28D9",
            hover_color="#7C3AED",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._calibrate_now,
        )
        btn_calibrate.pack(side="right", padx=6, pady=10)

        # Register callback with posture monitor
        if self._posture_mod and hasattr(self._posture_mod, "set_preview_callback"):
            self._posture_mod.set_preview_callback(self._on_frame_update)

    def _draw_hud(self, frame: Any, telemetry: dict) -> Any:
        """Render high-tech 3D Cyberpunk Posture HUD overlay onto frame."""
        import cv2

        h, w = frame.shape[:2]
        status = telemetry.get("status", "good")
        reason = telemetry.get("reason", "Good Posture")
        forward = telemetry.get("forward_angle", 0.0)
        tilt = telemetry.get("shoulder_tilt", 0.0)

        # Colors in BGR
        c_cyan = (255, 240, 0)      # #00F0FF
        c_green = (157, 255, 0)     # #00FF9D
        c_coral = (102, 51, 255)    # Coral Alert
        c_primary = c_green if status == "good" else c_coral

        # 1. Target bounding reticle in center
        bx_w, bx_h = int(w * 0.44), int(h * 0.58)
        bx1 = (w - bx_w) // 2
        by1 = int(h * 0.16)
        bx2 = bx1 + bx_w
        by2 = by1 + bx_h

        # Draw 4 corner brackets
        corner_len = 22
        t = 2
        cv2.line(frame, (bx1, by1), (bx1 + corner_len, by1), c_primary, t)
        cv2.line(frame, (bx1, by1), (bx1, by1 + corner_len), c_primary, t)
        cv2.line(frame, (bx2, by1), (bx2 - corner_len, by1), c_primary, t)
        cv2.line(frame, (bx2, by1), (bx2, by1 + corner_len), c_primary, t)
        cv2.line(frame, (bx1, by2), (bx1 + corner_len, by2), c_primary, t)
        cv2.line(frame, (bx1, by2), (bx1, by2 - corner_len), c_primary, t)
        cv2.line(frame, (bx2, by2), (bx2 - corner_len, by2), c_primary, t)
        cv2.line(frame, (bx2, by2), (bx2, by2 - corner_len), c_primary, t)

        # 2. Center crosshair
        cx, cy = w // 2, h // 2
        cv2.drawMarker(frame, (cx, cy), c_cyan, cv2.MARKER_CROSS, 16, 1)

        # 3. Top HUD Banner
        overlay = frame.copy()
        cv2.rectangle(overlay, (14, 12), (w - 14, 42), (15, 12, 8), -1)
        cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)
        cv2.rectangle(frame, (14, 12), (w - 14, 42), (50, 40, 30), 1)

        hud_title = "AURA AI VISION // POSTURE HUD TELEMETRY"
        cv2.putText(frame, hud_title, (24, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.48, c_cyan, 1, cv2.LINE_AA)
        stat_badge = f"STATUS: {reason.upper()}"
        cv2.putText(frame, stat_badge, (w - 230, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.44, c_primary, 1, cv2.LINE_AA)

        # 4. Vertical 3D Proximity Depth Gauge on right edge
        gx = w - 30
        gy1, gy2 = 65, h - 55
        cv2.line(frame, (gx, gy1), (gx, gy2), (40, 35, 30), 3)
        opt_y1 = int(gy1 + (gy2 - gy1) * 0.3)
        opt_y2 = int(gy1 + (gy2 - gy1) * 0.7)
        cv2.line(frame, (gx, opt_y1), (gx, opt_y2), c_green, 4)
        cv2.putText(frame, "OPT", (gx - 26, (opt_y1 + opt_y2) // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.32, c_green, 1)

        prox_ratio = max(0.0, min(1.0, 0.5 + (forward - 15.0) / 40.0))
        cur_y = int(gy1 + (gy2 - gy1) * prox_ratio)
        cv2.circle(frame, (gx, cur_y), 5, c_primary, -1)
        cv2.putText(frame, "DEPTH", (gx - 34, gy1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.32, c_cyan, 1)

        # 5. Bottom Telemetry Banner
        overlay_bot = frame.copy()
        cv2.rectangle(overlay_bot, (14, h - 44), (w - 55, h - 14), (15, 12, 8), -1)
        cv2.addWeighted(overlay_bot, 0.65, frame, 0.35, 0, frame)
        cv2.rectangle(frame, (14, h - 44), (w - 55, h - 14), (50, 40, 30), 1)

        bot_txt = f"HEAD LEAN: {forward:.1f}deg   |   SHOULDER TILT: {tilt:.1f}deg   |   3D TRACKING: ACTIVE"
        cv2.putText(frame, bot_txt, (24, h - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (220, 220, 220), 1, cv2.LINE_AA)

        return frame

    def _on_frame_update(self, frame_bgr: Any, telemetry: dict) -> None:
        try:
            from PIL import Image, ImageTk
            import cv2

            # Render 3D HUD directly onto the frame in RAM
            hud_frame = self._draw_hud(frame_bgr.copy(), telemetry)

            h, w = hud_frame.shape[:2]
            display_w = 680
            display_h = int(h * (display_w / w))
            resized = cv2.resize(hud_frame, (display_w, display_h))
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            img_tk = ImageTk.PhotoImage(pil_img)

            self.after(0, lambda: self._apply_frame(img_tk, telemetry))
        except Exception:
            pass

    def _apply_frame(self, photo: Any, telemetry: dict) -> None:
        try:
            if not self.winfo_exists():
                return
            self._current_photo = photo
            self._video_lbl.configure(image=photo, text="")
            reason = telemetry.get("reason", "Good Posture")
            status = telemetry.get("status", "good")
            forward = telemetry.get("forward_angle", 0.0)
            tilt = telemetry.get("shoulder_tilt", 0.0)

            color = "#00FF9D" if status == "good" else "#FF4B8B"
            txt = f"Status: {reason.upper()}  |  Head Lean: {forward:.1f}°  |  Tilt: {tilt:.1f}°"
            self._telemetry_lbl.configure(text=txt, text_color=color)
        except Exception:
            pass

    def _calibrate_now(self) -> None:
        try:
            if self._posture_mod and hasattr(self._posture_mod, "set_current_as_baseline"):
                baseline = self._posture_mod.set_current_as_baseline()
                ToastNotification(
                    "Posture Calibrated",
                    f"Saved new baseline: Head {baseline.get('forward_angle', 0):.1f}°, Tilt {baseline.get('shoulder_tilt', 0):.1f}°",
                )
        except Exception as exc:
            ToastNotification("Calibration Failed", str(exc))

    def _on_close(self) -> None:
        if self._posture_mod and hasattr(self._posture_mod, "set_preview_callback"):
            self._posture_mod.set_preview_callback(None)
        self.destroy()


class DeskStretchDialog(ctk.CTkToplevel):
    """Interactive voice-guided 3-stage desk ergonomics & ocular muscle decompression routine."""

    STAGES = [
        {
            "step": 1,
            "title": "Cervical Spine & Neck Release",
            "subtitle": "Decompress suboccipital & levator scapulae muscles",
            "instruction": "Sit tall with feet flat. Gently tilt your head toward your right shoulder for 7 seconds, then tilt toward your left shoulder. Inhale deeply and let your shoulders melt downward.",
            "voice_cue": "Step one: Cervical spine release. Gently tilt your head toward your right shoulder, hold, and breathe deeply.",
            "color": "#00F0FF",
            "duration": 15,
        },
        {
            "step": 2,
            "title": "Scapular Retraction & Chest Opener",
            "subtitle": "Counteract rounded shoulders & thoracic hunching",
            "instruction": "Interlace your fingers behind your back or place hands on your hips. Roll your shoulders back and firmly pinch your shoulder blades together while lifting your chest.",
            "voice_cue": "Step two: Scapular retraction. Roll your shoulders back, pinch your shoulder blades together, and open your chest.",
            "color": "#8B5CF6",
            "duration": 15,
        },
        {
            "step": 3,
            "title": "20-20-20 Ocular Muscle Refresh",
            "subtitle": "Release digital eye strain & ciliary muscle fatigue",
            "instruction": "Look away from your screen at an object at least 20 feet away. Blink slowly 5 times to lubricate your corneas and restore visual sharpness.",
            "voice_cue": "Step three: Ocular refresh. Look at an object 20 feet away and take slow, relaxing blinks.",
            "color": "#00FF9D",
            "duration": 15,
        },
    ]

    def __init__(
        self,
        parent: Any,
        voice_mod: Optional[Any] = None,
        on_complete: Optional[Callable[[], None]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._voice = voice_mod
        self._on_complete = on_complete
        self._stage_idx = 0
        self._remaining = self.STAGES[0]["duration"]
        self._is_paused = False
        self._timer_job: Optional[str] = None

        self.title("Aura - Guided Desk Ergonomics & Stretch")
        self.geometry("560x510")
        self.minsize(520, 480)
        self.configure(fg_color="#070B14")
        self.attributes("-topmost", True)

        self._build_ui()
        self._load_stage(0)
        self._tick()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header
        header = ctk.CTkFrame(self, fg_color=("#F1F5F9", "#0D1527"), corner_radius=12, border_width=1, border_color=("#CBD5E1", "#1E2D4A"))
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        header.grid_columnconfigure(0, weight=1)

        top_left = ctk.CTkFrame(header, fg_color="transparent")
        top_left.pack(side="left", padx=16, pady=12)

        title_lbl = ctk.CTkLabel(
            top_left,
            text="✨ GUIDED DESK ERGONOMICS COACH",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#00F0FF",
        )
        title_lbl.pack(anchor="w")

        self._stage_step_lbl = ctk.CTkLabel(
            top_left,
            text="Stage 1 of 3",
            font=ctk.CTkFont(size=11),
            text_color="gray60",
        )
        self._stage_step_lbl.pack(anchor="w")

        btn_close = ctk.CTkButton(
            header,
            text="✕",
            width=28,
            height=28,
            corner_radius=14,
            fg_color="transparent",
            hover_color="#1E293B",
            text_color="gray70",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_close,
        )
        btn_close.pack(side="right", padx=12, pady=12)

        # Main Central Card
        self._card = ctk.CTkFrame(self, fg_color=("#FFFFFF", "#0D1527"), corner_radius=14, border_width=1, border_color=("#E2E8F0", "#1E2D4A"))
        self._card.grid(row=1, column=0, sticky="nsew", padx=16, pady=4)
        self._card.grid_columnconfigure(0, weight=1)

        self._stage_title = ctk.CTkLabel(
            self._card,
            text="Cervical Spine & Neck Release",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#00F0FF",
        )
        self._stage_title.pack(padx=20, pady=(20, 2))

        self._stage_sub = ctk.CTkLabel(
            self._card,
            text="Decompress suboccipital & levator scapulae muscles",
            font=ctk.CTkFont(size=12),
            text_color="gray60",
        )
        self._stage_sub.pack(padx=20, pady=(0, 16))

        # Big Countdown Timer
        self._timer_lbl = ctk.CTkLabel(
            self._card,
            text="15s",
            font=ctk.CTkFont(size=52, weight="bold"),
            text_color="#00F0FF",
        )
        self._timer_lbl.pack(pady=4)

        # Progress bar
        self._progress = ctk.CTkProgressBar(
            self._card,
            height=8,
            corner_radius=4,
            progress_color="#00F0FF",
            fg_color="#1E293B",
        )
        self._progress.pack(fill="x", padx=40, pady=(6, 18))
        self._progress.set(1.0)

        # Instruction text box
        self._instruction_lbl = ctk.CTkLabel(
            self._card,
            text="Sit tall with feet flat...",
            font=ctk.CTkFont(size=13),
            text_color=("#1E293B", "#CBD5E1"),
            wraplength=460,
            justify="center",
        )
        self._instruction_lbl.pack(padx=24, pady=(0, 20))

        # Bottom Action Bar
        bottom_bar = ctk.CTkFrame(self, fg_color="transparent")
        bottom_bar.grid(row=2, column=0, sticky="ew", padx=16, pady=16)
        bottom_bar.grid_columnconfigure((0, 1, 2), weight=1)

        self._btn_pause = ctk.CTkButton(
            bottom_bar,
            text="⏸️ Pause",
            height=36,
            corner_radius=10,
            fg_color="#1E293B",
            hover_color="#334155",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._toggle_pause,
        )
        self._btn_pause.grid(row=0, column=0, padx=4, sticky="ew")

        self._btn_next = ctk.CTkButton(
            bottom_bar,
            text="Next Step ⏩",
            height=36,
            corner_radius=10,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._next_stage,
        )
        self._btn_next.grid(row=0, column=1, padx=4, sticky="ew")

        btn_finish = ctk.CTkButton(
            bottom_bar,
            text="Finish Routine ✕",
            height=36,
            corner_radius=10,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(size=12),
            command=self._finish_routine,
        )
        btn_finish.grid(row=0, column=2, padx=4, sticky="ew")

    def _load_stage(self, idx: int) -> None:
        if idx >= len(self.STAGES):
            self._finish_routine()
            return

        self._stage_idx = idx
        st = self.STAGES[idx]
        self._remaining = st["duration"]
        col = st["color"]

        self._stage_step_lbl.configure(text=f"Stage {st['step']} of {len(self.STAGES)}")
        self._stage_title.configure(text=st["title"], text_color=col)
        self._stage_sub.configure(text=st["subtitle"])
        self._timer_lbl.configure(text=f"{self._remaining}s", text_color=col)
        self._instruction_lbl.configure(text=st["instruction"])
        self._progress.configure(progress_color=col)
        self._progress.set(1.0)

        # Spoken coaching cue
        if self._voice and hasattr(self._voice, "speak"):
            self._voice.speak(st["voice_cue"])

    def _tick(self) -> None:
        if not self.winfo_exists():
            return

        if not self._is_paused:
            self._remaining -= 1
            st = self.STAGES[self._stage_idx]
            total = st["duration"]
            ratio = max(0.0, self._remaining / total)
            self._progress.set(ratio)
            self._timer_lbl.configure(text=f"{max(0, self._remaining)}s")

            if self._remaining <= 0:
                if self._stage_idx + 1 < len(self.STAGES):
                    self._load_stage(self._stage_idx + 1)
                else:
                    self._finish_routine()
                    return

        self._timer_job = self.after(1000, self._tick)

    def _toggle_pause(self) -> None:
        self._is_paused = not self._is_paused
        self._btn_pause.configure(text="▶️ Resume" if self._is_paused else "⏸️ Pause")

    def _next_stage(self) -> None:
        if self._stage_idx + 1 < len(self.STAGES):
            self._load_stage(self._stage_idx + 1)
        else:
            self._finish_routine()

    def _finish_routine(self) -> None:
        if self._timer_job is not None:
            try:
                self.after_cancel(self._timer_job)
            except Exception:
                pass
            self._timer_job = None

        self._stage_title.configure(text="🎉 Routine Complete! Desk Tension Relieved", text_color="#00FF9D")
        self._stage_sub.configure(text="Great work! Your neck, shoulders, and eyes are revitalized.")
        self._timer_lbl.configure(text="✓", text_color="#00FF9D")
        self._instruction_lbl.configure(text="Continue working with upright posture, relaxed shoulders, and monitor at eye level.")
        self._progress.set(1.0)
        self._progress.configure(progress_color="#00FF9D")

        if self._voice and hasattr(self._voice, "speak"):
            self._voice.speak("Fantastic work! Your neck, shoulders, and eyes are revitalized. Keep sitting tall!")

        if self._on_complete:
            try:
                self._on_complete()
            except Exception:
                pass

        self.after(2200, self._on_close)

    def _on_close(self) -> None:
        if self._timer_job is not None:
            try:
                self.after_cancel(self._timer_job)
            except Exception:
                pass
            self._timer_job = None
        self.destroy()
