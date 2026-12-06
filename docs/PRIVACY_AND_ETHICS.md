# Privacy & Ethics Charter - Aura

## 1. Core Commitment: Sovereignty of Personal Telemetry
Aura is designed under the strict architectural paradigm of **Zero-Knowledge Privacy**. Health, posture, and webcam telemetry represent sensitive biometric signals that belong exclusively to the user.

---

## 2. Hard Architectural Privacy Guarantees

### 2.1 In-Memory Ephemeral Video Frames
- Webcam frames captured by OpenCV are processed strictly within volatile system memory (RAM).
- **Zero frames are saved to disk storage.**
- **Zero frames are transmitted over network sockets or cloud APIs.**
- The camera frame buffer is immediately overwritten on the next tick and dereferenced upon module pause or shutdown.

### 2.2 100% Offline by Design
- Aura contains zero telemetry beacons, Google Analytics, telemetry pingbacks, or remote crash reporters.
- All machine learning inference (MediaPipe Pose, Scikit-Learn classifier, Vosk speech-to-text, PyTTSx3 text-to-speech) runs locally on the host CPU.

### 2.3 Explicit First-Run Consent
- Upon initial installation, Aura requires explicit consent before activating any camera or microphone sensors.
- Feature flags allow running Aura exclusively in audio-only mode, timer-only mode, or manual tracking mode.

### 2.4 GDPR Right to Erasure ("Delete All My Data")
- The user can permanently erase all historical session records, posture telemetry, water logs, fatigue metrics, and streaks with a single click in **Settings -> Delete All My Data** or via `analyticsViewModel.purgeAllData()`.
- Executes a complete database wipe:
  ```sql
  DELETE FROM posture_events;
  DELETE FROM water_log;
  DELETE FROM break_log;
  DELETE FROM sessions;
  DELETE FROM fatigue_events;
  DELETE FROM achievements;
  DELETE FROM user_streaks;
  DELETE FROM adaptive_logs;
  ```

---

## 3. Ethical Considerations
1. **Non-Punitive Ergonomic Coaching:** Aura never uses alarming, shame-based, or high-stress notifications. All prompts are constructive, gentle, and informative.
2. **Autonomous Control:** The user can mute, snooze, or disable any sensor at any time using voice or the 3D GUI.
3. **Workplace Surveillance Resistance:** Aura is intentionally engineered as an individual employee copilot. It provides zero multi-tenant export or remote employer monitoring hooks, safeguarding workers against digital surveillance.
