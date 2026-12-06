# ✨ Aura — AI-Powered 3D Desktop Wellness & Voice Copilot

[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.14-blue.svg)](https://www.python.org/)
[![UI Architecture](https://img.shields.io/badge/UI-PySide6%20%7C%20Qt%20Quick%203D-purple.svg)](https://www.qt.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![SDG 3](https://img.shields.io/badge/SDG%203-Good%20Health%20%26%20Well--being-green.svg)](https://sdgs.un.org/goals/goal3)
[![SDG 8](https://img.shields.io/badge/SDG%208-Decent%20Work-orange.svg)](https://sdgs.un.org/goals/goal8)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078d7.svg)](https://www.microsoft.com/windows)
[![Tests](https://img.shields.io/badge/tests-84%20passed-brightgreen.svg)]()

> **Aura** is an offline, privacy-first AI wellness copilot for Windows 10/11 desktops featuring an immersive procedural 3D interface, spatial ergonomics, ocular fatigue detection, and reinforcement-learned adaptive scheduling.

---

## 🎯 Problem Statement & SDG Alignment
Knowledge workers spend 8 to 12 hours seated before computer displays daily, causing:
1. **Musculoskeletal Disorders (MSDs):** Severe forward-head protrusion and cervical compression.
2. **Computer Vision Syndrome (CVS):** Ocular strain, reduced blink rates, and dry eyes.
3. **Cognitive Fatigue & Dehydration:** Impaired alertness and metabolic slowdown.

### UN Sustainable Development Goals:
- **SDG 3 (Good Health and Well-being):** Target 3.4 (preventative non-communicable health and well-being).
- **SDG 8 (Decent Work and Economic Growth):** Target 8.8 (safe and ergonomic digital work environments).

---

## 🔒 Hard Privacy Guarantees
- **100% Offline:** Zero external network calls or cloud dependencies.
- **In-Memory Volatile Processing:** Webcam frames are analyzed in transient RAM and never written to disk or transmitted.
- **GDPR Right to Erasure:** Complete 1-click data purge in Settings.

---

## 🌟 Flagship Feature Highlights

### 1. Spatial Procedural 3D Interface (PySide6 + Qt Quick 3D)
- **Aura Orb:** Central 3D avatar reflecting health status (calm cyan, attention amber, alert red) with audio-reactive deformation during voice synthesis.
- **3D Posture Viewer:** Live orbit-able 3D skeletal rig juxtaposed against an ideal green ghost baseline.
- **3D Hydration Bottle:** Procedural glass vessel with liquid dynamics and rising effervescence.
- **3D Extruded Analytics:** 3D bar charts with camera orbit and instant toggle to 2D data tables.
- **3D Break Mode:** Immersive breathing guide sphere and depth-motion ocular relaxation target.
- **3D Trophy Shelf:** Rotating lit gold, cyan, and violet achievement medals.
- **Graceful Degradation:** Automatic switch to `Fallback2D.qml` if GPU acceleration is unavailable or frame rate drops below 20 FPS.

### 2. Tier 2 Advanced Intelligence
- **Ocular Fatigue & EAR Model:** MediaPipe Face Mesh calculating Eye Aspect Ratio (EAR), blink rates, prolonged stares ($>15\text{s}$), and drowsiness ($\text{PERCLOS} > 15\%$).
- **Personalized Posture Model:** Individualized Scikit-Learn `RandomForestClassifier` trained on the user's calibration baseline with synthetic perturbation.
- **Context-Aware Scheduling:** Win32 API detection of meetings (Zoom, Teams, Meet) and borderless fullscreen windows to suppress intrusive alerts.
- **Adaptive Reinforcement Scheduler:** $\epsilon$-Greedy Multi-Armed Bandit personalizing reminder cadence and tone based on user compliance.
- **Executive PDF Audit Report:** Automated multi-page report generation via ReportLab.

---

## 🚀 Quick Start

### Option 1: Double-Click Launcher
Double-click `Start-Aura.bat` in the project root.

### Option 2: Python Command Line
```bash
# Install dependencies
pip install -r requirements.txt

# Launch Aura
python -m aura
```

### Option 3: Run Standalone Executable
```powershell
.\dist\Aura\Aura.exe
```

---

## 🧪 Verification & Benchmarks
```bash
# Run the complete test suite (84 automated tests)
python -m pytest tests -v

# Run performance and resource benchmarks
python scripts/benchmark.py
```

### Benchmark Results
- **Posture Math Latency:** $0.0003\text{ ms}$ (Target: $< 1.0\text{ ms}$)
- **Ocular EAR Latency:** $0.0047\text{ ms}$ (Target: $< 0.5\text{ ms}$)
- **ML Inference Latency:** $2.9593\text{ ms}$ (Target: $< 5.0\text{ ms}$)
- **Memory Footprint (RSS):** $207.78\text{ MB}$ (Target: $< 500\text{ MB}$)
- **Frame Budget Headroom (30 FPS):** $91.1\%$ Headroom

---

## 📚 Comprehensive Documentation
- [Architecture & Sequence Diagrams](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/ARCHITECTURE.md)
- [Software Requirements Specification (SRS)](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/SRS.md)
- [UX & 3D Design Tokens](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/UX_DESIGN.md)
- [Machine Learning Report](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/ML_REPORT.md)
- [Privacy & Ethics Charter](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/PRIVACY_AND_ETHICS.md)
- [UN SDG Alignment](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/SDG_IMPACT.md)
- [Testing Matrix & Benchmarks](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/TESTING.md)
- [7-Minute Faculty Demo Script](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/DEMO_SCRIPT.md)
- [Viva Examination Q&A (40 Questions)](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/VIVA_QA.md)
- [Technical Limitations](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/LIMITATIONS.md)
- [Manual Test Protocols](file:///c:/Users/karthik%20harish/Downloads/Aura/docs/MANUAL_TESTS.md)
