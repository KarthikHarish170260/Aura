# ⚠️ Aura Technical Limitations & Design Constraints

To provide transparent engineering documentation for capstone evaluation, this document outlines the algorithmic, hardware, and operational boundaries of **Aura**.

---

## 1. Computer Vision & Posture Monitoring Limitations

### A. 2D Monocular Camera Approximation
- **Limitation**: Aura operates on standard monocular (single-lens) 2D RGB webcams without depth sensors (such as LiDAR or RealSense).
- **Impact**: Z-axis depth (e.g., torso rotation towards or away from the camera) is estimated via relative 2D pixel coordinates and facial landmark scaling. Extreme angles (camera positioned far to the side of the display rather than centered) degrade forward-head measurement accuracy.
- **Mitigation**: Users must calibrate their baseline using the in-app wizard from their typical working position.

### B. Environmental Lighting & Occlusions
- **Limitation**: MediaPipe Pose relies on edge contrast and facial feature clarity.
- **Impact**: In environments with severe backlighting (e.g., sitting directly in front of an unshaded window) or very low ambient light ($<40$ mean grayscale brightness), facial landmarks may drop below the $0.5$ confidence score.
- **Graceful Failure**: Aura detects low-light and occluded conditions, transitions to a `"low_light"` or `"no_person"` state, avoids issuing false-positive alerts, and updates the dashboard without crashing.

### C. Multi-Person Scenarios
- **Limitation**: Aura's posture tracking is tuned for a single dedicated desktop workstation user. If multiple individuals enter the camera's field of view, MediaPipe may track the most prominent or nearest subject.

---

## 2. Speech-to-Text & Voice Recognition Limitations

### A. Small Offline Acoustic Model
- **Limitation**: Aura bundles `vosk-model-small-en-us-0.15` ($\approx 40$ MB) to ensure fast initialization and zero cloud dependency.
- **Impact**: While keyword and command intent recognition for the supported command set is $>95\%$ accurate in quiet environments, non-standard accents, colloquial speech, or fast mumbling may cause misrecognitions.
- **Mitigation**: A polite fallback response (*"I didn't understand that. Say 'help' for available commands."*) is provided, and push-to-talk (`Ctrl+Alt+A`) bypasses wake-word detection when acoustic noise is present.

### B. Acoustic Noise & Reverberation
- **Limitation**: Without server-side neural beamforming or noise cancellation, environments with loud mechanical keyboard clicks, open-plan office conversations, or continuous HVAC rumble can degrade STT transcription accuracy.

---

## 3. Platform & Input Detection Constraints

### A. Windows-Specific API Bindings
- **Limitation**: Natural break detection uses `ctypes.windll.user32.GetLastInputInfo`, which queries the Windows global hardware event subsystem.
- **Impact**: Aura is intentionally optimized for Windows 10 and Windows 11. Running on macOS or Linux requires replacing this call with X11/Wayland or Quartz equivalents.

### B. Passive Screen Consumption vs. Active Idle
- **Limitation**: `GetLastInputInfo` tracks physical keystrokes and mouse movements.
- **Edge Case**: If a user is passively watching a 30-minute training video or reading a lengthy document without touching the mouse or keyboard, Windows reports the user as idle after 2 minutes, which may prematurely reset the break countdown timer.

---

## 4. Concurrency & Storage Limitations

### A. SQLite Single-File Concurrency
- **Limitation**: SQLite operates as an embedded single-file database.
- **Impact**: While Write-Ahead Logging (`WAL`) allows concurrent readers and a serialized writer with millisecond latency, Aura is designed as a single-user desktop client and does not support multi-instance networked clustering.

### B. CPU Resource Usage
- **Optimization**: To prevent thermal throttling on ultra-low-power laptops, Aura samples webcam frames every **2.0 seconds** rather than processing every 30 FPS video frame. This reduces CPU utilization by over $90\%$ while preserving accurate ergonomics tracking.

---

## 5. 3D Graphics & GPU Driver Constraints

### A. Virtual Machines & Legacy Integrated Graphics
- **Limitation**: Qt Quick 3D requires a functional hardware-accelerated QRhi graphics context (Direct3D 11/12 or OpenGL 3.3+). Legacy integrated graphics or virtual machine environments with software-only rasterization may struggle with 3D viewports.
- **Graceful Mitigation**: Aura includes an automated sentinel (`SystemHealthInspector`). If 3D initialization fails or the live frame rate drops below 20 FPS, Aura automatically activates the **2D Fallback Mode** (`Fallback2D.qml`), ensuring the copilot remains responsive and functional without crashing.
