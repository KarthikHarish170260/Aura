# User Guide & Manual - Aura 3D Wellness Copilot

Welcome to **Aura**, your private, AI-powered desktop ergonomics and wellness assistant! This guide walks you through daily usage, spatial 3D scenes, voice controls, customization, and analytics.

---

## 1. Quick Start

1. **Launch Aura**: Double-click `Start-Aura.bat` (or run `python -m aura` in terminal).
2. The main 3D dashboard appears displaying the central **3D Aura Orb**, real-time **Wellness Score**, posture status, water progress, and quick action chips.
3. Aura automatically runs in the background and minimizes to your system tray when desired.

---

## 2. Navigating the Procedural 3D Scenes

The top navigation header lets you switch between 7 dedicated spatial scenes:

- **🔮 Dashboard:**
  - Features the **3D Aura Orb** whose color and particle behavior reflect your real-time wellness.
  - Glass cards show your daily composite score ($0-100$), current head tilt, water consumed, and break timer.
  - Interactive prompt chips allow instant 1-click execution.

- **🎯 3D Posture:**
  - Displays a live 3D skeletal mannequin constructed from MediaPipe landmarks.
  - Click and drag anywhere in the viewport to **orbit and inspect your posture from any 3D angle**.
  - An **Ideal Ghost Baseline** is drawn in translucent green beside your live skeleton for instant posture comparison.
  - Click **"Guided Calibration"** to sit upright for 10 seconds and calibrate your personal baseline.

- **💧 Hydration:**
  - Features a procedural 3D glass water bottle with real-time fluid simulation and rising bubble effervescence.
  - Click **"Log 1 Glass"** to watch the fluid column smoothly rise toward your daily target.

- **📊 Analytics:**
  - Displays extruded 3D weekly bar charts showing your 7-day health trend.
  - Click **"2D Table View"** to switch into an accessible high-density data table.
  - Click **"Export CSV"** to save raw data for external medical or personal analysis.

- **👁️ 3D Break Mode (The 20-20-20 Rule):**
  - Features a guided **breathing guide sphere** that rhythmically expands (inhalation) and contracts (exhalation).
  - An **eye-focus depth target** translates into distance to relax optical ciliary muscles.
  - Displays an on-screen countdown timer with **Complete** and **Skip** buttons.

- **🏆 Trophies (Trophy Shelf):**
  - An illuminated 3D trophy shelf featuring rotating metallic gold, cyan, and violet medallions.
  - Tracks your current daily streak and unlocked wellness achievements.

- **⚙️ Settings:**
  - Manage sensitivity thresholds, break intervals, hydration goals, and accessibility modes.
  - Toggle **3D Viewport**, **Reduce Motion**, or **Low-Graphics Mode**.
  - Access the privacy-compliant **"Delete All My Data"** button to purge all local SQLite tables.

---

## 3. Conversational Voice Assistant
Aura features a 100% offline speech recognition pipeline using Vosk.

- **Wake Word:** Say *"Aura"*.
- **Push-to-Talk Hotkey:** Press `Ctrl+Alt+A`.
- **Supported Commands:**
  - *"How is my posture?"* $\to$ Spoken alignment audit.
  - *"Score breakdown"* $\to$ Full breakdown of posture (/40), hydration (/30), and breaks (/30).
  - *"Start stretch"* $\to$ Launches the 3-stage guided desk stretch routine.
  - *"I drank water"* or *"Log water"* $\to$ Increments water log and refills 3D bottle.
  - *"Take a break"* $\to$ Enters 3D Break Mode immediately.
  - *"Set water goal to 10"* $\to$ Updates daily target.
  - *"Set sensitivity to high / medium / low"* $\to$ Calibrates angle threshold.
  - *"Mute voice"* / *"Unmute voice"* $\to$ Toggles speech audio synthesis.
  - *"Open dashboard"*, *"Open analytics"*, *"Open settings"* $\to$ Voice navigation.

---

## 4. Accessibility & 2D Fallback Mode
If your computer has an integrated GPU or if you prefer a flat interface:
1. Open **Settings** and toggle **Low-Graphics Mode (Pure 2D Fallback)**.
2. Aura instantly switches to `Fallback2D.qml`, suspending the 3D render thread to conserve CPU/battery while preserving all health monitoring and alerts.
3. Enabling **Reduce Motion** disables parallax, orbital sweeps, and particle simulations.
