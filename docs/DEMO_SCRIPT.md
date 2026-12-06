# Faculty Capstone Demo Script (7-Minute Live Walkthrough) - Aura

**Presenter Strategy:** Clean, confident, continuous demonstration highlighting real-time sensing, spatial 3D interactivity, and privacy engineering.

---

### Minute 0:00 - 1:00 | The Problem & The 3D Cyber Dashboard
- **Speaker:** "Distinguished committee, modern knowledge workers spend over 8 hours a day seated at computer displays. Existing health tools are dumb notification clocks. Aura is an intelligent, privacy-first wellness copilot featuring an immersive procedural 3D interface."
- **Action:** Launch Aura (`Start-Aura.bat` or `dist\Aura\Aura.exe`).
- **Showcase:**
  - The central **3D Aura Orb** breathing gently in cyan.
  - Point out that all 3D content is 100% procedural—zero external models or network downloads.
  - Highlight the 4 glassmorphic telemetry cards: Wellness Score (explainable composite), Posture, Hydration, and Breaks.
- **Fallback Plan:** If the projector or external display experiences GPU driver issues, toggle the **2D Fallback Mode** switch in Settings live to show the accessible high-contrast UI.

---

### Minute 1:00 - 2:30 | 3D Posture Tracking & Real-Time Computer Vision
- **Speaker:** "Aura monitors posture using MediaPipe Pose. Notice how our webcam processing occurs strictly in volatile RAM. No image frames are ever saved to disk or transmitted."
- **Action:**
  - Click **3D Posture** on the top navigation bar.
  - Drag the mouse across the viewport to show the **orbit-able 3D skeletal mannequin**.
  - Point out the **Ideal Ghost Baseline** rendered beside the live pose.
  - Slouch forward: show the skeleton turn red and the live forward-head angle increase past $15^\circ$.
  - Demonstrate recovery: sit upright, angles return to green, diagnosis switches to "Optimal Alignment".
- **Fallback Plan:** If physical webcam is busy or unavailable, open `tests/test_posture.py` or synthetic playback to demonstrate geometric mathematics.

---

### Minute 2:30 - 3:45 | Offline Conversational Voice Intelligence
- **Speaker:** "Aura features a 100% offline speech recognition pipeline using a local Vosk acoustic model. Zero cloud APIs, zero audio recordings saved."
- **Action:**
  - Say: *"Aura"*.
  - Show the 3D Orb immediately react, shifting to purple with an accelerated orbital particle velocity.
  - Say: *"How is my posture?"* or *"Score breakdown"*.
  - Aura synthesizes spoken speech: *"Your wellness score is 85 out of 100. Posture contributes 38 of 40 points..."*
- **Fallback Plan:** If the lecture hall is noisy, press the push-to-talk hotkey (`Ctrl+Alt+A`) or click the interactive quick prompt chips on the dashboard.

---

### Minute 3:45 - 4:45 | 3D Hydration & 3D Trophy Gamification
- **Speaker:** "Hydration directly influences spinal disc elasticity and cognitive focus."
- **Action:**
  - Click **Hydration**: showcase the procedural 3D glass water bottle with internal fluid dynamics and rising bubble particles.
  - Click **Log 1 Glass**: watch the water column rise with smooth easing.
  - Click **Trophies**: navigate to the **3D Trophy Shelf** showing the rotating, lit gold and cyan medallions representing the user's active streak.
- **Fallback Plan:** If 3D fluid animation is disabled, demonstrate the 2D progress bar fill.

---

### Minute 4:45 - 5:45 | Context-Aware DND & Adaptive Learning
- **Speaker:** "Health tools fail when they interrupt crucial presentations. Aura uses Win32 context awareness."
- **Action:**
  - Open a simulated Zoom or Teams window / fullscreen presentation.
  - Show Aura's top status indicator shift to **DO NOT DISTURB (Meeting Detected)**.
  - Explain how the Multi-Armed Bandit reinforcement learner chooses the optimal reminder frequency based on user compliance.
- **Fallback Plan:** Show `aura/modules/context.py` test cases proving window title inspection.

---

### Minute 5:45 - 6:30 | Explainable Analytics & Weekly PDF Audit
- **Speaker:** "Every metric in Aura is transparent and explainable."
- **Action:**
  - Navigate to **Analytics**: show the 3D extruded weekly bar charts.
  - Click **2D Table View** to show raw data density.
  - Click **Export CSV** and open the generated CSV file.
  - Showcase the generated **Weekly Executive Wellness Report (PDF)** generated via ReportLab.
- **Fallback Plan:** Open the pre-generated `test_report.pdf` from the test suite.

---

### Minute 6:30 - 7:00 | Conclusion & Q&A Transition
- **Speaker:** "In summary, Aura combines offline computer vision, procedural 3D spatial computing, reinforcement learning, and strict zero-knowledge privacy to promote UN Sustainable Development Goal 3 (Good Health and Well-being). Thank you, and I invite your questions."
