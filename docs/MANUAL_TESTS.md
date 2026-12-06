# Manual Verification Test Protocols - Aura

These test protocols must be verified manually on a physical host with actual hardware sensors (webcam, microphone, and hardware GPU) as automated test runners run headless.

---

### Test Case M-01: Physical Webcam Posture Tracking & 3D Skeleton
- **Requirement:** FR-1.1 & FR-1.2.
- **Hardware Needed:** Integrated or USB webcam.
- **Procedure:**
  1. Launch Aura via `Start-Aura.bat`.
  2. Navigate to **3D Posture** scene.
  3. Click **Guided Calibration** and sit upright for 10 seconds.
  4. Deliberately slouch forward toward the monitor.
- **Expected Outcome:**
  - The forward tilt angle increases past $15^\circ$.
  - The live skeleton turns from green to red.
  - After 10 seconds of slouching, an audible posture alert and Windows toast notification fire.

---

### Test Case M-02: Physical Microphone Wake Word & Voice HUD
- **Requirement:** FR-1.6.
- **Hardware Needed:** Default system microphone.
- **Procedure:**
  1. Ensure microphone is unmuted.
  2. Say clearly: *"Aura"*.
  3. Observe the 3D Aura Orb and HUD.
  4. Follow with: *"How is my posture?"* or *"Log water"*.
- **Expected Outcome:**
  - Aura Orb shifts from cyan to violet listening state.
  - Real-time spoken syllables stream into the Voice HUD.
  - Aura responds with spoken voice synthesis and logs water/queries posture.

---

### Test Case M-03: Real GPU Hardware 3D Acceleration
- **Requirement:** NFR-2.
- **Hardware Needed:** Intel Iris / AMD Radeon / NVIDIA GeForce GPU.
- **Procedure:**
  1. Open the Aura dashboard.
  2. Observe the FPS indicator in the top right header pill.
  3. Drag with mouse to orbit the 3D skeleton in the Posture scene.
- **Expected Outcome:**
  - Status pill displays `3D ACCELERATED (30 FPS)`.
  - Orbit rotation is fluid with zero stutter.

---

### Test Case M-04: System Tray Minimization & Background Operation
- **Requirement:** NFR-4.
- **Procedure:**
  1. Click the window close button (`X`) or tell Aura: *"Run in background"*.
  2. Verify window disappears from taskbar.
  3. Check Windows System Tray notification area.
- **Expected Outcome:**
  - Aura icon is visible in system tray.
  - Idle CPU usage drops below $3\%$.
  - Double-clicking tray icon restores window to foreground.
