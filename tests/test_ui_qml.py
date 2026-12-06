"""Unit tests for PySide6 QML and Qt Quick 3D View-Models and Scenes.

Runs headlessly using QT_QPA_PLATFORM=offscreen.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from aura.core.config import AuraConfig
from aura.core.database import DatabaseManager
from aura.core.events import EventBus, EventType
from aura.modules.ergonomics import ErgonomicReportCard
from aura.ui.app import CameraImageProvider
from aura.ui.viewmodels import (
    AchievementsViewModel,
    AnalyticsViewModel,
    AppViewModel,
    BreakViewModel,
    HydrationViewModel,
    OrbViewModel,
    PostureViewModel,
)


@pytest.fixture(scope="module")
def qapp():
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication.instance()
    if app is None:
        app = QGuiApplication([])
    yield app


@pytest.fixture(scope="module")
def qml_context(qapp, tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "test_qml.db"
    db = DatabaseManager(db_file)
    cfg = AuraConfig()
    bus = EventBus()
    ergo = ErgonomicReportCard(cfg, bus, db)

    vms = {
        "appViewModel": AppViewModel(cfg, bus, db),
        "orbViewModel": OrbViewModel(bus),
        "postureViewModel": PostureViewModel(cfg, bus, ergonomics=ergo),
        "hydrationViewModel": HydrationViewModel(cfg, bus, db),
        "breakViewModel": BreakViewModel(cfg, bus, db),
        "analyticsViewModel": AnalyticsViewModel(db, config=cfg),
        "achievementsViewModel": AchievementsViewModel(bus, db),
    }

    qml_warnings = []
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda ws: qml_warnings.extend([w.toString() for w in ws]))
    engine.addImageProvider("camera", CameraImageProvider())
    for name, vm in vms.items():
        engine.rootContext().setContextProperty(name, vm)

    qml_path = Path("aura/ui/qml/Main.qml").resolve()
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    qapp.processEvents()

    yield {
        "engine": engine,
        "warnings": qml_warnings,
        "vms": vms,
        "bus": bus,
        "db": db,
        "cfg": cfg,
    }


def test_main_qml_loads_root_window(qml_context) -> None:
    """Verify that Main.qml loads without error and creates a root QWindow."""
    engine = qml_context["engine"]
    roots = engine.rootObjects()
    assert len(roots) >= 1
    root = roots[0]
    assert "Aura" in root.property("title")


def test_scene_navigation(qml_context, qapp) -> None:
    """Verify navigation across all 8 procedural 3D scenes."""
    app_vm = qml_context["vms"]["appViewModel"]
    scenes = ["dashboard", "posture", "hydration", "analytics", "break", "achievements", "settings", "stretch"]

    for sc in scenes:
        app_vm.navigate(sc)
        qapp.processEvents()
        assert app_vm.currentScene == sc


def test_orb_viewmodel_states_and_energy(qml_context, qapp) -> None:
    """Verify Aura Orb view-model state transitions and audio energy reactivity."""
    orb_vm = qml_context["vms"]["orbViewModel"]

    for st in ["idle", "listening", "speaking", "alert", "attention"]:
        orb_vm.setState(st)
        qapp.processEvents()
        assert orb_vm.orbState == st

    orb_vm.setEnergy(0.75)
    qapp.processEvents()
    assert abs(orb_vm.energy - 0.75) < 0.05


def test_fallback_2d_mode_toggle(qml_context, qapp) -> None:
    """Verify 2D fallback mode switches cleanly."""
    app_vm = qml_context["vms"]["appViewModel"]
    app_vm.toggleLowGraphics(True)
    qapp.processEvents()
    assert app_vm.lowGraphicsMode is True
    assert app_vm.is3DActive is False

    app_vm.toggleLowGraphics(false_val := False)
    qapp.processEvents()
    assert app_vm.lowGraphicsMode is False
    assert app_vm.is3DActive is True


def test_reduce_motion_setting(qml_context, qapp) -> None:
    """Verify reduce motion accessibility setting toggles."""
    app_vm = qml_context["vms"]["appViewModel"]
    app_vm.toggleReduceMotion(True)
    qapp.processEvents()
    assert app_vm.reduceMotion is True

    app_vm.toggleReduceMotion(False)
    qapp.processEvents()
    assert app_vm.reduceMotion is False


def test_voice_hud_and_countdowns(qml_context, qapp) -> None:
    """Verify live countdowns and holographic Voice HUD properties."""
    orb_vm = qml_context["vms"]["orbViewModel"]
    hydration_vm = qml_context["vms"]["hydrationViewModel"]
    break_vm = qml_context["vms"]["breakViewModel"]

    # Test Voice HUD
    assert orb_vm.isVoiceActive is False
    orb_vm.setState("listening")
    qapp.processEvents()
    assert orb_vm.isVoiceActive is True

    orb_vm._voice_text = "Logging 1 glass of water"
    orb_vm.voiceTextChanged.emit("Logging 1 glass of water")
    qapp.processEvents()
    assert orb_vm.voiceText == "Logging 1 glass of water"

    orb_vm.dismissVoice()
    qapp.processEvents()
    assert orb_vm.voiceText == ""

    # Test Hydration Countdown
    assert ":" in hydration_vm.nextReminderCountdown
    assert hydration_vm.nextReminderSeconds > 0
    hydration_vm.logDrink()
    qapp.processEvents()
    assert hydration_vm.nextReminderSeconds > 0

    # Test Break Countdown
    assert ":" in break_vm.nextBreakCountdown
    assert break_vm.nextBreakSeconds > 0
    assert "m" in break_vm.activeTimeFormatted
    break_vm.skipBreak()
    qapp.processEvents()
    assert break_vm.nextBreakSeconds > 0


def test_mini_mode_and_tray_settings(qml_context, qapp) -> None:
    """Verify floating mini HUD mode and close-to-tray toggle."""
    app_vm = qml_context["vms"]["appViewModel"]
    assert app_vm.isMiniMode is False
    app_vm.toggleMiniMode(True)
    qapp.processEvents()
    assert app_vm.isMiniMode is True

    app_vm.toggleMiniMode(False)
    qapp.processEvents()
    assert app_vm.isMiniMode is False

    assert app_vm.closeToTray is False
    app_vm.setCloseToTray(True)
    qapp.processEvents()
    assert app_vm.closeToTray is True

    app_vm.setCloseToTray(False)
    qapp.processEvents()
    assert app_vm.closeToTray is False


def test_desktop_alert_overlay(qml_context, qapp) -> None:
    """Verify always-on-top desktop popup alert banner properties."""
    app_vm = qml_context["vms"]["appViewModel"]
    assert app_vm.isDesktopAlertVisible is False

    app_vm.showDesktopAlert("posture", "POSTURE ALERT", "Leaning too close to screen! Sit upright.", "Screen Proximity")
    qapp.processEvents()
    assert app_vm.isDesktopAlertVisible is True
    assert app_vm.desktopAlertType == "posture"
    assert app_vm.desktopAlertTitle == "POSTURE ALERT"

    app_vm.dismissDesktopAlert()
    qapp.processEvents()
    assert app_vm.isDesktopAlertVisible is False


def test_dual_theme_rail_command_palette_and_posture_status(qml_context, qapp) -> None:
    """Verify Obsidian Dark / Porcelain Light theme switching, floating rail, Ctrl+K palette, and posture status mapping."""
    import time
    app_vm = qml_context["vms"]["appViewModel"]
    posture_vm = qml_context["vms"]["postureViewModel"]
    achievements_vm = qml_context["vms"]["achievementsViewModel"]
    analytics_vm = qml_context["vms"]["analyticsViewModel"]
    bus = qml_context["bus"]

    # Dual-theme toggling
    app_vm.setTheme("light")
    qapp.processEvents()
    assert app_vm.theme == "light"
    assert app_vm.isDark is False
    app_vm.toggleTheme()
    qapp.processEvents()
    assert app_vm.isDark is True

    # Collapsible rail & Command Palette
    app_vm.setRailExpanded(False)
    assert app_vm.railExpanded is False
    app_vm.toggleRail()
    assert app_vm.railExpanded is True

    app_vm.openCommandPalette()
    qapp.processEvents()
    assert app_vm.commandPaletteOpen is True
    app_vm.closeCommandPalette()
    qapp.processEvents()
    assert app_vm.commandPaletteOpen is False

    # Verify PostureViewModel maps EventBus 'reason', 'distance_ratio', 'distance_pct', and 'status' accurately
    bus.publish(
        EventType.POSTURE_STATUS,
        status="bad",
        aligned=False,
        forward_angle=26.4,
        shoulder_tilt=4.2,
        distance_ratio=0.35,
        distance_pct=118,
        reason="Leaning Too Close to Screen",
    )
    time.sleep(0.08)
    qapp.processEvents()
    assert posture_vm.status == "bad"
    assert posture_vm.personDetected is True
    assert posture_vm.aligned is False
    assert posture_vm.diagnosis == "Leaning Too Close to Screen"
    assert posture_vm.distancePct == 118
    assert pytest.approx(posture_vm.distance, abs=0.01) == 0.35

    # Verify no_person state updates diagnosis cleanly instead of staying "Good alignment"
    bus.publish(EventType.POSTURE_STATUS, status="no_person", aligned=False)
    time.sleep(0.08)
    qapp.processEvents()
    assert posture_vm.status == "no_person"
    assert posture_vm.personDetected is False
    assert "No person" in posture_vm.diagnosis

    # Verify Workstation audit, dynamic badges, and 7-day history
    posture_vm.evaluateWorkstation(True, False, True, True)
    assert posture_vm.ergonomicReport["grade"] in ("A+", "A", "B", "C")
    assert len(achievements_vm.badgeCatalog) == 4
    assert len(analytics_vm.weeklyHistory) == 7

    # Verify Focus Sprints, Cervical Load telemetry, Drift History & Fatigue status
    assert posture_vm.neckLoadKg >= 5.0
    assert len(posture_vm.angleHistory) >= 1
    bus.publish(EventType.FATIGUE_STATUS, total_blinks=14, perclos=0.05, stare_duration=3.2, drowsy=False, prolonged_stare=False)
    time.sleep(0.08)
    qapp.processEvents()
    assert posture_vm.totalBlinks == 14
    assert posture_vm.eyeStrainStatus == "Rested"

    app_vm.startFocusSprint(25)
    qapp.processEvents()
    assert app_vm.focusActive is True
    assert app_vm.focusFormatted == "25:00"
    app_vm.stopFocusSprint()
    qapp.processEvents()
    assert app_vm.focusActive is False

    analytics_vm.askCoach("How is my neck load?")
    assert len(analytics_vm.coachAdvice) > 15

    # Verify Copilot ORB_STATE tones (cyan / amber / red) & Ghost Baseline toggle
    orb_vm = qml_context["vms"]["orbViewModel"]
    bus.publish(EventType.ORB_STATE, orb_state="red")
    time.sleep(0.06)
    qapp.processEvents()
    assert orb_vm.orbTone == "red"
    assert orb_vm.color == "#EF4444"

    bus.publish(EventType.ORB_STATE, orb_state="amber")
    time.sleep(0.06)
    qapp.processEvents()
    assert orb_vm.orbTone == "amber"
    assert orb_vm.color == "#F59E0B"

    bus.publish(EventType.ORB_STATE, orb_state="cyan")
    time.sleep(0.06)
    qapp.processEvents()
    assert orb_vm.orbTone == "cyan"
    assert orb_vm.color == "#38BDF8"

    posture_vm.toggleGhostBaseline()
    qapp.processEvents()
    assert posture_vm.ghostBaseline is True
    posture_vm.toggleGhostBaseline()
    qapp.processEvents()
    assert posture_vm.ghostBaseline is False

    # Zero QML runtime warnings across all scenes
    assert qml_context["warnings"] == []
