# Software Requirements Specification (SRS) - Aura

## 1. Introduction
### 1.1 Purpose
Aura is an offline, privacy-preserving AI wellness copilot for desktop computer users (Windows 10/11) featuring an immersive 3D procedural interface. The system counteracts musculoskeletal disorders (MSDs), computer vision syndrome (CVS), dehydration, and cognitive fatigue resulting from prolonged sedentary work.

### 1.2 Scope
Aura operates strictly on the local machine with zero cloud connectivity. It processes live camera frames in volatile memory (RAM) and computes real-time ergonomic telemetry, blink dynamics, and hydration tracking.

### 1.3 Alignment with UN Sustainable Development Goals (SDGs)
- **Primary Goal - SDG 3 (Good Health and Well-being):** Target 3.4 (reducing non-communicable diseases and promoting mental health and well-being through proactive ergonomic health).
- **Secondary Goal - SDG 8 (Decent Work and Economic Growth):** Target 8.8 (promoting safe and secure working environments for desk-bound and remote knowledge workers).

---

## 2. Overall Description
### 2.1 Product Perspective
Aura operates as a background desktop agent with an interactive Qt Quick 3D procedural user interface and a system tray presence.

### 2.2 User Characteristics
Knowledge workers, software developers, researchers, and students who spend 6+ hours daily seated at computer displays.

### 2.3 Operating Environment & Constraints
- **Operating System:** Windows 10 / 11 (64-bit).
- **Runtime Environment:** Python 3.11+ / PySide6 (Qt Quick 3D).
- **Privacy Hard Boundary:** Zero transmission of video frames or biometric identifiers across any network interface; zero frame persistence to disk storage.
- **Offline Self-Sufficiency:** Complete functionality without internet access.

---

## 3. Specific Functional Requirements

### 3.1 Tier 1 - Core Sensing & Automation
- **FR-1.1 Posture Telemetry:** Compute forward head angle (°), shoulder tilt (°), and screen distance ratio using MediaPipe Pose landmarks every 2.0 seconds.
- **FR-1.2 Ergonomic Calibration:** Provide a 10-second guided wizard to establish the user's neutral anatomical baseline.
- **FR-1.3 Posture Alerts:** Dispatch corrective notifications and spoken voice guidance after 10 seconds of sustained slouching, bounded by a 60-second cooldown.
- **FR-1.4 Hydration Tracking:** Maintain a countdown timer toward an 8-glass daily target, with manual logging, voice logging, snooze, and auto-reset at 00:00 local time.
- **FR-1.5 20-20-20 Screen Breaks:** Enforce active screen-time tracking via Win32 `GetLastInputInfo`, prompting a 20-second ocular pause every 20 minutes and a 5-minute physical break every 60 minutes.
- **FR-1.6 Offline Voice Assistant:** Recognize spoken commands via offline Vosk STT on wake word *"Aura"* or push-to-talk hotkey (`Ctrl+Alt+A`).
- **FR-1.7 Explainable Wellness Score:** Compute composite score ($0-100$) weighted as:
  $$\text{Score} = (\text{Posture Ratio} \times 40) + (\text{Hydration Ratio} \times 30) + (\text{Break Compliance} \times 30)$$

### 3.2 Tier 2 - Advanced Intelligence
- **FR-2.1 Eye-Strain & Fatigue Detection:** Calculate Eye Aspect Ratio (EAR) using facial landmarks. Detect prolonged stares ($>15\text{ s}$ without blink) and drowsiness ($\text{PERCLOS} > 15\%$).
- **FR-2.2 Personalized Posture Model:** Train an individualized scikit-learn classifier on baseline samples, with automatic fallback to geometric threshold heuristics.
- **FR-2.3 Context-Aware Scheduling:** Detect meeting applications (Zoom, Teams, Meet) and fullscreen windows via Win32 API; suppress disruptive alerts during presentations.
- **FR-2.4 Adaptive Reinforcement Scheduling:** Adjust reminder cadence and tone using an $\epsilon$-greedy multi-armed bandit optimizing for prompt compliance.
- **FR-2.5 Historical Insights & PDF Audit:** Mine SQLite historical sessions and compile an executive weekly ReportLab PDF audit report.
- **FR-2.6 Gamification & 3D Trophy Shelf:** Track continuous wellness streaks, unlock milestones, and display lit 3D rotating badges.

### 3.3 Tier 3 - Feature-Flagged Capabilities
- **FR-3.1 Guided Desk Stretch Coaching:** Provide interactive 3-stage desk stretches with form validation.
- **FR-3.2 Local LLM Ergonomic Copilot:** Interface with local Ollama LLM with strict rule-based fallback.
- **FR-3.3 Workstation Report Card:** Combine self-assessment checklist with sensor telemetry to output OSHA-aligned letter grades ($A+$ through $F$).

---

## 4. Non-Functional Requirements
- **NFR-1 Latency:** Posture math computation $<1.0\text{ ms}$; ML inference $<5.0\text{ ms}$; Voice recognition response $<300\text{ ms}$.
- **NFR-2 Frame Rate:** Maintain stable 30 FPS render cap on integrated graphics; throttle to 5 FPS or pause when window is hidden.
- **NFR-3 Memory Budget:** Resident Set Size (RAM) $<500\text{ MB}$.
- **NFR-4 CPU Budget:** Idle CPU utilization $<8\%$ with 3D active; $<3\%$ when minimized to system tray.
- **NFR-5 Graceful Degradation:** Automatic transition to clean 2D UI if OpenGL/GPU fails or frame rate drops below 20 FPS.
