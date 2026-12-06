"""Analytics and Wellness Score visualization using embedded Matplotlib."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from tkinter import filedialog
from typing import Any, Dict, List, Optional

import customtkinter as ctk
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus

logger = logging.getLogger(__name__)


class AnalyticsFrame(ctk.CTkFrame):
    """Analytics view displaying graphs, scores, and CSV export."""

    def __init__(
        self,
        parent: Any,
        config: AuraConfig,
        event_bus: EventBus,
        db: DatabaseManager,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._config = config
        self._bus = event_bus
        self._db = db
        self._view_mode = "today"  # "today" or "week"

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_header()
        self._build_score_card()
        self._build_chart_container()
        self.after(50, self._render_chart)

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, corner_radius=12)
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            header,
            text="Ergonomics & Wellness Analytics",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, padx=20, pady=(12, 2), sticky="w")

        sub = ctk.CTkLabel(
            header,
            text="Track your posture habits, hydration consistency, and screen-break compliance over time",
            font=ctk.CTkFont(size=12),
            text_color="gray70",
        )
        sub.grid(row=1, column=0, padx=20, pady=(0, 12), sticky="w")

        # Top buttons
        btn_box = ctk.CTkFrame(header, fg_color="transparent")
        btn_box.grid(row=0, column=1, rowspan=2, padx=16, pady=12, sticky="e")

        self._btn_today = ctk.CTkButton(
            btn_box,
            text="Today",
            width=80,
            command=lambda: self._set_mode("today"),
        )
        self._btn_today.pack(side="left", padx=4)

        self._btn_week = ctk.CTkButton(
            btn_box,
            text="7 Days",
            width=80,
            fg_color="gray40",
            hover_color="gray30",
            command=lambda: self._set_mode("week"),
        )
        self._btn_week.pack(side="left", padx=4)

        btn_export = ctk.CTkButton(
            btn_box,
            text="Export CSV",
            width=100,
            fg_color="#8e44ad",
            hover_color="#71368a",
            command=self._handle_export,
        )
        btn_export.pack(side="left", padx=4)

    def _build_score_card(self) -> None:
        card = ctk.CTkFrame(self, corner_radius=14, fg_color=("#FFFFFF", "#0D1527"), border_width=1, border_color=("#E2E8F0", "#1E2D4A"))
        card.grid(row=1, column=0, sticky="ew", padx=16, pady=4)
        card.grid_columnconfigure(1, weight=1)

        # Big score indicator with tier pill
        score_box = ctk.CTkFrame(card, fg_color="transparent")
        score_box.grid(row=0, column=0, rowspan=2, padx=16, pady=12)

        self._lbl_score = ctk.CTkLabel(
            score_box,
            text="--",
            font=ctk.CTkFont(size=38, weight="bold"),
            text_color="#00FF9D",
            width=80,
        )
        self._lbl_score.pack()

        self._lbl_tier = ctk.CTkLabel(
            score_box,
            text="OPTIMAL",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color="#00FF9D",
        )
        self._lbl_tier.pack()

        # Center: Title & Subscore Breakdown Bars
        content_box = ctk.CTkFrame(card, fg_color="transparent")
        content_box.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=10, pady=10)
        content_box.grid_columnconfigure((0, 1, 2), weight=1)

        title = ctk.CTkLabel(
            content_box,
            text="✨ HOLISTIC WELLNESS & ERGONOMIC SCORE BREAKDOWN",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#00F0FF",
            anchor="w",
        )
        title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))

        # 3 Subscore Bars
        # 1. Posture (40 pts)
        col_p = ctk.CTkFrame(content_box, fg_color="transparent")
        col_p.grid(row=1, column=0, sticky="ew", padx=4)
        self._lbl_sub_p = ctk.CTkLabel(col_p, text="📐 Posture: --/40 pts", font=ctk.CTkFont(size=11, weight="bold"), anchor="w")
        self._lbl_sub_p.pack(anchor="w")
        self._bar_sub_p = ctk.CTkProgressBar(col_p, height=6, corner_radius=3, progress_color="#A855F7", fg_color="#1E293B")
        self._bar_sub_p.pack(fill="x", pady=(2, 0))
        self._bar_sub_p.set(0.0)

        # 2. Water (30 pts)
        col_w = ctk.CTkFrame(content_box, fg_color="transparent")
        col_w.grid(row=1, column=1, sticky="ew", padx=4)
        self._lbl_sub_w = ctk.CTkLabel(col_w, text="💧 Hydration: --/30 pts", font=ctk.CTkFont(size=11, weight="bold"), anchor="w")
        self._lbl_sub_w.pack(anchor="w")
        self._bar_sub_w = ctk.CTkProgressBar(col_w, height=6, corner_radius=3, progress_color="#00F0FF", fg_color="#1E293B")
        self._bar_sub_w.pack(fill="x", pady=(2, 0))
        self._bar_sub_w.set(0.0)

        # 3. Breaks (30 pts)
        col_b = ctk.CTkFrame(content_box, fg_color="transparent")
        col_b.grid(row=1, column=2, sticky="ew", padx=4)
        self._lbl_sub_b = ctk.CTkLabel(col_b, text="👀 Breaks: --/30 pts", font=ctk.CTkFont(size=11, weight="bold"), anchor="w")
        self._lbl_sub_b.pack(anchor="w")
        self._bar_sub_b = ctk.CTkProgressBar(col_b, height=6, corner_radius=3, progress_color="#00FF9D", fg_color="#1E293B")
        self._bar_sub_b.pack(fill="x", pady=(2, 0))
        self._bar_sub_b.set(0.0)

    def _build_chart_container(self) -> None:
        self._chart_frame = ctk.CTkFrame(self, corner_radius=12)
        self._chart_frame.grid(row=2, column=0, sticky="nsew", padx=16, pady=(8, 16))
        self._chart_frame.grid_columnconfigure(0, weight=1)
        self._chart_frame.grid_rowconfigure(0, weight=1)

        self._fig = Figure(figsize=(8, 3.8), dpi=100)
        self._canvas = FigureCanvasTkAgg(self._fig, master=self._chart_frame)
        self._canvas_widget = self._canvas.get_tk_widget()
        self._canvas_widget.pack(fill="both", expand=True, padx=8, pady=8)

    def _set_mode(self, mode: str) -> None:
        self._view_mode = mode
        if mode == "today":
            self._btn_today.configure(fg_color=("#3B8ED0", "#1F6AA5"))
            self._btn_week.configure(fg_color="gray40")
        else:
            self._btn_today.configure(fg_color="gray40")
            self._btn_week.configure(fg_color=("#3B8ED0", "#1F6AA5"))
        self._render_chart()

    def _render_chart(self) -> None:
        """Render the appropriate Matplotlib chart with cyberpunk dark aesthetic."""
        self._fig.clear()

        # Theme colors
        is_dark = ctk.get_appearance_mode().lower() == "dark"
        bg_color = "#070B14" if is_dark else "#F8FAFC"
        axis_color = "#0D1527" if is_dark else "#FFFFFF"
        text_color = "#F8FAFC" if is_dark else "#0F172A"
        grid_color = "#1E2D4A" if is_dark else "#E2E8F0"

        self._fig.patch.set_facecolor(bg_color)

        today = date.today()
        today_score = self._db.compute_wellness_score(today)
        self._lbl_score.configure(text=f"{today_score:.0f}")

        # Compute exact subscore points
        summary = self._db.get_today_summary()
        good_sec = summary.get("good_posture_seconds", 0)
        bad_sec = summary.get("bad_posture_seconds", 0)
        tot_p = good_sec + bad_sec
        p_sub = int((good_sec / tot_p * 40) if tot_p > 0 else 0)
        glasses = summary.get("glasses_drunk", 0)
        goal = self._config.get("hydration", "daily_goal", default=8)
        w_sub = int(min(1.0, glasses / max(1, goal)) * 30)
        taken = summary.get("breaks_taken", 0)
        b_sub = int(min(1.0, taken / 4.0) * 30)

        self._lbl_sub_p.configure(text=f"📐 Posture: {p_sub}/40 pts")
        self._bar_sub_p.set(p_sub / 40.0)
        self._lbl_sub_w.configure(text=f"💧 Hydration: {w_sub}/30 pts")
        self._bar_sub_w.set(w_sub / 30.0)
        self._lbl_sub_b.configure(text=f"👀 Breaks: {b_sub}/30 pts")
        self._bar_sub_b.set(b_sub / 30.0)

        if today_score >= 80:
            score_col = "#00FF9D"
            tier_str = "OPTIMAL"
        elif today_score >= 60:
            score_col = "#00F0FF"
            tier_str = "BALANCED"
        elif today_score >= 40:
            score_col = "#F59E0B"
            tier_str = "MODERATE"
        else:
            score_col = "#EF4444"
            tier_str = "NEEDS ATTENTION"

        self._lbl_score.configure(text_color=score_col)
        self._lbl_tier.configure(text=tier_str, text_color=score_col)

        if self._view_mode == "today":
            ax = self._fig.add_subplot(111)
            ax.set_facecolor(axis_color)

            # Get today's logs
            p_events = self._db.get_posture_events(today)
            w_events = self._db.get_water_log(today)
            b_events = self._db.get_break_log(today)

            # Hours 8:00 to 20:00 bins
            hours = list(range(8, 21))
            posture_counts = [0] * len(hours)
            water_counts = [0] * len(hours)
            break_counts = [0] * len(hours)

            for p in p_events:
                try:
                    ts = datetime.fromisoformat(p.get("timestamp", ""))
                    if ts.hour in hours:
                        idx = hours.index(ts.hour)
                        if p.get("event_type") == "good":
                            posture_counts[idx] += 1
                except Exception:
                    pass

            for w in w_events:
                try:
                    ts = datetime.fromisoformat(w.get("timestamp", ""))
                    if ts.hour in hours:
                        water_counts[hours.index(ts.hour)] += w.get("glasses", 1)
                except Exception:
                    pass

            for b in b_events:
                try:
                    ts = datetime.fromisoformat(b.get("timestamp", ""))
                    if ts.hour in hours and b.get("status") == "taken":
                        break_counts[hours.index(ts.hour)] += 1
                except Exception:
                    pass

            import numpy as np
            x = np.arange(len(hours))
            width = 0.25

            ax.bar(x - width, posture_counts, width, label="Good Posture", color="#A855F7", alpha=0.9)
            ax.bar(x, water_counts, width, label="Water Glasses", color="#00F0FF", alpha=0.9)
            ax.bar(x + width, break_counts, width, label="Breaks Taken", color="#00FF9D", alpha=0.9)

            ax.set_title("Today's Hourly Ergonomic & Health Telemetry", color=text_color, fontsize=11, pad=10, fontweight="bold")
            ax.set_xticks(x)
            ax.set_xticklabels([f"{h:02d}:00" for h in hours], color=text_color, fontsize=8, rotation=35)
            ax.tick_params(colors=text_color)
            ax.grid(True, linestyle="--", alpha=0.25, color=grid_color)
            leg = ax.legend(facecolor=axis_color, edgecolor=grid_color, labelcolor=text_color, fontsize=9)

            for spine in ax.spines.values():
                spine.set_color(grid_color)

        else:
            # 7-day view
            ax = self._fig.add_subplot(111)
            ax.set_facecolor(axis_color)

            dates = [today - timedelta(days=i) for i in reversed(range(7))]
            scores = [self._db.compute_wellness_score(d) for d in dates]
            labels = [d.strftime("%a %b %d") for d in dates]

            colors = ["#00FF9D" if s >= 80 else "#00F0FF" if s >= 60 else "#F59E0B" if s >= 40 else "#EF4444" for s in scores]
            bars = ax.bar(labels, scores, color=colors, width=0.48, alpha=0.9)

            for bar, s in zip(bars, scores):
                height = bar.get_height()
                ax.annotate(
                    f"{s:.0f}",
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    color=text_color,
                    fontsize=9,
                    fontweight="bold",
                )

            ax.set_ylim(0, 105)
            ax.set_title("7-Day Wellness Score Trajectory", color=text_color, fontsize=11, pad=10, fontweight="bold")
            ax.tick_params(colors=text_color)
            ax.grid(True, linestyle="--", alpha=0.25, color=grid_color, axis="y")

            for spine in ax.spines.values():
                spine.set_color(grid_color)

        self._fig.tight_layout()
        self._canvas.draw()

    def _handle_export(self) -> None:
        """Export table to CSV."""
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Export Aura Data to CSV",
            initialfile=f"aura_summary_{date.today().isoformat()}.csv",
        )
        if filepath:
            try:
                self._db.export_csv("sessions", filepath)
            except Exception as exc:
                logger.exception("Export CSV error")
