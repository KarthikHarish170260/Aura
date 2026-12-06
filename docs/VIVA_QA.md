# Flagship Viva Examination Q&A - Aura (40 Core Questions)

## Section 1: Architecture, Design & Concurrency
1. **Q: Why PySide6 and Qt Quick 3D instead of Electron or WebViews?**  
   *A:* WebViews incur heavy RAM overhead (300–800 MB), high idle CPU consumption, and sandbox limitations. PySide6 + Qt Quick 3D provides direct hardware-accelerated OpenGL/Direct3D rendering with a native C++ runtime, keeping memory footprint under 210 MB and idle CPU under 3%.

2. **Q: How does the event bus decouple modules?**  
   *A:* Modules publish events asynchronously to `EventBus` without holding direct object references to other modules. Callbacks run on a bounded `ThreadPoolExecutor`, preventing slow subscribers from blocking publishers or the Qt GUI thread.

3. **Q: How do you guarantee the Qt main GUI thread never freezes?**  
   *A:* Sensor capture (OpenCV, sounddevice) and ML inference execute on dedicated background daemon threads. Results are transferred to the GUI thread via thread-safe signals, properties, and slots on Qt ViewModels.

4. **Q: How does Aura manage graceful degradation?**  
   *A:* Every module inherits from `PluginBase` with an operational health check. If a camera, microphone, or model fails, that plugin disables itself with a clear UI status chip while the rest of Aura continues running without crashing.

5. **Q: What happens if the host machine has no dedicated GPU or OpenGL fails?**  
   *A:* `SystemHealthInspector` checks GPU capabilities on startup. If 3D acceleration is missing or the measured frame rate drops below 20 FPS, Aura instantly and automatically activates `Fallback2D.qml`, a clean, lightweight glassmorphic 2D UI.

---

## Section 2: Machine Learning & Computer Vision
6. **Q: How is forward head angle computed mathematically?**  
   *A:* Measured as the angle between the shoulder-to-ear vector and the vertical upward axis: $\theta = \text{atan2}(|\Delta x|, -\Delta y)$, where $\Delta x = x_{\text{ear}} - x_{\text{shoulder}}$ and $\Delta y = y_{\text{ear}} - y_{\text{shoulder}}$.

7. **Q: How does Aura compute shoulder slant?**  
   *A:* Computed as the absolute angle of the line connecting left and right shoulders relative to the horizontal: $\theta_{\text{slant}} = \text{atan2}(|\Delta y|, |\Delta x|)$.

8. **Q: How does screen proximity detection work without depth cameras?**  
   *A:* Normalized head scale is calculated by measuring the ratio of interaural (ear-to-ear) or interocular span relative to the frame width, compared against the user's calibration baseline.

9. **Q: How is the personalized posture classifier trained?**  
   *A:* A Scikit-Learn `RandomForestClassifier` is trained on the user's calibration baseline with synthetic Gaussian perturbations representing upright posture ($y=0$) and forward slouching ($y=1$).

10. **Q: What is the fallback if Scikit-Learn or model loading fails?**  
    *A:* The classifier falls back to deterministic threshold logic comparing angles against the user's baseline: $|\theta - \bar{\theta}| \le \text{threshold}$.

11. **Q: How does Eye Aspect Ratio (EAR) detect blinks?**  
    *A:* Using 6 eye contour landmarks: $\text{EAR} = (\|p_2 - p_6\| + \|p_3 - p_5\|) / (2 \|p_1 - p_4\|)$. When the eye closes, the vertical distance drops near zero ($\text{EAR} < 0.21$).

12. **Q: How does Aura define and measure PERCLOS?**  
    *A:* PERCLOS is the proportion of frames in a 60-second sliding window where eyes are closed ($\text{EAR} < 0.21$). A value exceeding $15\%$ indicates severe drowsiness.

13. **Q: How does the Multi-Armed Bandit adapt reminder cadence?**  
    *A:* Uses an $\epsilon$-greedy algorithm ($\epsilon=0.1$) across 6 discrete arms of intervals (15–30 min) and tones (gentle, direct, playful). Actions are rewarded (+1.0) when breaks are taken promptly and penalized (-0.5) when skipped.

14. **Q: What offline STT engine is used and why?**  
    *A:* Vosk small model (`vosk-model-small-en-us-0.15`). It requires only ~40 MB RAM, runs completely offline on CPU, supports real-time partial word streaming, and requires no API keys.

---

## Section 3: Privacy, Data & System Integration
15. **Q: Are camera frames ever saved to disk or sent to the cloud?**  
    *A:* Never. Frames reside strictly in RAM buffers, are analyzed on the fly, and are immediately overwritten. Zero bytes leave the machine.

16. **Q: How does Aura detect active screen time vs. idle time?**  
    *A:* Polling the Windows Win32 `GetLastInputInfo` API. If keyboard and mouse idle time exceeds 120–180 seconds, active screen counters pause automatically.

17. **Q: How does Aura detect meetings and fullscreen presentations?**  
    *A:* Calls Win32 `GetForegroundWindow()` and `GetWindowTextW()` to match meeting process titles (Zoom, Teams, Meet) and checks window bounds against screen dimensions (`SM_CXSCREEN`, `SM_CYSCREEN`).

18. **Q: How is the composite Wellness Score calculated?**  
    *A:* Posture ratio contributes up to 40 points, hydration up to 30 points, and screen breaks up to 30 points, summing to a transparent 0–100 score.

19. **Q: How does Aura support GDPR Right to Erasure?**  
    *A:* A dedicated "Delete All My Data" button in Settings executes a complete purge across all SQLite tables (`posture_events`, `water_log`, `break_log`, `sessions`, `fatigue_events`, etc.).

20. **Q: What is the packaging strategy for standalone distribution?**  
    *A:* PyInstaller bundles Python, PySide6, QtQuick3D, QML scenes, and models into `dist\Aura\Aura.exe`, and Inno Setup generates `Aura_Setup_v2.0.exe` for seamless Windows installation.
