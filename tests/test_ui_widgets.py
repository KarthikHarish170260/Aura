"""Unit tests for Aura UI widgets and 3D Siri Orb."""

from __future__ import annotations

import os
import pathlib
import sys
import customtkinter as ctk
import pytest

from aura.ui.widgets import AuraOrbWidget, DeskStretchDialog, MetricCard, VoiceHudWidget

# Ensure TCL and TK libraries are properly located in Python 3.14 on Windows
_base = pathlib.Path(sys.base_prefix) / "tcl"
if (_base / "tcl8.6").exists() and "TCL_LIBRARY" not in os.environ:
    os.environ["TCL_LIBRARY"] = str(_base / "tcl8.6")
if (_base / "tk8.6").exists() and "TK_LIBRARY" not in os.environ:
    os.environ["TK_LIBRARY"] = str(_base / "tk8.6")


@pytest.fixture(scope="module")
def tk_root():
    root = ctk.CTk()
    root.withdraw()
    yield root
    try:
        root.destroy()
    except Exception:
        pass


def test_metric_card_instantiation_and_update(tk_root) -> None:
    """Verify 3D glassmorphic metric card renders and updates cleanly."""
    card = MetricCard(
        tk_root,
        title="Wellness Score",
        initial_value="85",
        unit="/ 100",
        subtext="Good alignment",
        accent_color="#00F0FF",
        has_progress=True,
    )
    card.pack()
    tk_root.update()

    card.update_value("92", subtext="Excellent", progress=0.92, color="#00FF9D")
    assert card._value_label.cget("text") == "92 / 100"
    assert card._subtext_label.cget("text") == "Excellent"


def test_aura_orb_widget_lifecycle(tk_root) -> None:
    """Verify 3D Siri AI orb instantiates, changes states, and reacts to energy."""
    energy_val = 0.5
    orb = AuraOrbWidget(
        tk_root,
        size=76,
        get_energy_func=lambda: energy_val,
    )
    orb.pack()
    tk_root.update()

    for st in ["idle", "listening", "heard", "speaking"]:
        orb.set_state(st)
        orb.set_energy(0.8)
        tk_root.update()

    assert orb._state == "speaking"


def test_voice_hud_widget_states(tk_root) -> None:
    """Verify VoiceHudWidget updates states, text, and speech button."""
    hud = VoiceHudWidget(tk_root)
    hud.pack()
    tk_root.update()

    hud.update_state("listening", "Listening for command...")
    assert "LISTENING" in hud._status_lbl.cget("text")

    hud.update_state("heard", "open analytics", action="open_analytics")
    assert "RECOGNIZED" in hud._status_lbl.cget("text")

    hud.update_state("speaking", "Opening analytics and telemetry charts.")
    assert "SPEAKING" in hud._status_lbl.cget("text")

    hud.update_state("idle")
    assert "READY" in hud._status_lbl.cget("text")


def test_desk_stretch_dialog_stages(tk_root) -> None:
    """Verify guided desk stretch dialog instantiates, cycles steps, and calls on_complete."""
    completed = []
    dialog = DeskStretchDialog(tk_root, on_complete=lambda: completed.append(True))
    tk_root.update()

    assert dialog._stage_idx == 0
    assert "Cervical" in dialog._stage_title.cget("text")

    dialog._next_stage()
    tk_root.update()
    assert dialog._stage_idx == 1
    assert "Scapular" in dialog._stage_title.cget("text")

    dialog._next_stage()
    tk_root.update()
    assert dialog._stage_idx == 2
    assert "Ocular" in dialog._stage_title.cget("text")

    dialog._next_stage()
    tk_root.update()
    assert len(completed) == 1
    dialog._on_close()
