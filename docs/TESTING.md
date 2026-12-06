# Testing Strategy, Test Table & Benchmark Report - Aura

## 1. Overview
The Aura verification framework combines automated unit testing, synthetic data harnesses, headless QML rendering tests (`QT_QPA_PLATFORM=offscreen`), and performance benchmarks.

- **Total Test Cases:** **84 Passing Tests** (0 Failures, 0 Errors).
- **Execution Time:** **7.62 seconds**.
- **Coverage:** Core modules achieve $80\%-98\%$ unit coverage.

---

## 2. Test-Case Matrix

| Test ID | Module | Input / Scenario | Expected Outcome | Actual Outcome | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | `core/config` | Valid and invalid JSON config keys | Type enforcement, range validation, safe fallback | Validated cleanly | **PASS** |
| **TC-02** | `core/database`| Session lifecycle and event insertions | WAL transactions commit without lock contention | Database operations pass | **PASS** |
| **TC-03** | `core/database`| Explainable wellness formula breakdown | Subscores correctly calculated out of 40, 30, 30 | Exact point breakdown | **PASS** |
| **TC-04** | `core/events` | Multi-subscriber asynchronous publish | All handlers receive event without blocking publisher | Asynchronously executed | **PASS** |
| **TC-05** | `modules/posture` | Synthetic upright vs. $25^\circ$ forward lean | Forward head tilt exceeds threshold, alert dispatched | Slouch detected | **PASS** |
| **TC-06** | `modules/posture` | Synthetic slanted shoulders ($15^\circ$) | Shoulder slant flag triggered | Slanted detected | **PASS** |
| **TC-07** | `modules/posture` | Camera unplugged / permission denied | Graceful status "no_camera" published without crashing | Safe degradation | **PASS** |
| **TC-08** | `modules/breaks` | Screen time accumulation with idle detection | Idle time $>120\text{s}$ pauses active screen counter | Pauses accurately | **PASS** |
| **TC-09** | `modules/breaks` | 20-20-20 short break completion | `BREAK_TAKEN` logged, timer resets | Reset verified | **PASS** |
| **TC-10** | `modules/hydration`| Daily goal increment and midnight auto-reset | Daily count resets at 00:00 local calendar day | Auto-reset verified | **PASS** |
| **TC-11** | `modules/voice` | Wake word *"Aura"* exact & phonetic variants | Triggers listening state | Wake word recognized | **PASS** |
| **TC-12** | `modules/voice` | Word boundary matching (*"slouching"*) | Word containing 'hi' does NOT trigger greeting | Correct intent matched | **PASS** |
| **TC-13** | `ml/ear_fatigue` | Eye contour coordinates open vs closed | Open yields $\text{EAR} \ge 0.25$; closed yields $< 0.15$ | $\text{EAR}$ math exact | **PASS** |
| **TC-14** | `ml/ear_fatigue` | Blink sequence (open $\to$ closed $\to$ open) | Blink counter increments by 1 | Blink count updated | **PASS** |
| **TC-15** | `ml/ear_fatigue` | 18 seconds without blinks | `prolonged_stare` flag becomes True | Stare alert triggered | **PASS** |
| **TC-16** | `ml/posture` | Random forest training on user baseline | Model trains to $\ge 90\%$ accuracy and serializes | Model trained & saved | **PASS** |
| **TC-17** | `ml/posture` | Untrained / missing model file | Falls back to geometric threshold without exception | Heuristic fallback | **PASS** |
| **TC-18** | `ml/bandit` | Epsilon-greedy action selection | Valid arm chosen; Q-value updates incrementally | Reinforcement learning | **PASS** |
| **TC-19** | `modules/fatigue` | High PERCLOS / prolonged stare | `FATIGUE_ALERT` event dispatched to event bus | Alert fired | **PASS** |
| **TC-20** | `modules/context` | Foreground window title polling | Win32 window inspected safely without access error | Context evaluated | **PASS** |
| **TC-21** | `modules/insights`| Weekly historical summary analysis | ReportLab compiles formatted multi-page PDF audit | PDF generated cleanly | **PASS** |
| **TC-22** | `modules/game` | 8 glasses of water logged | "Hydro Champion" achievement unlocked in SQLite | Badge saved to DB | **PASS** |
| **TC-23** | `modules/stretch` | Stage 1 neck tilt angle | Evaluates form compliance | Form validated | **PASS** |
| **TC-24** | `modules/llm` | Ollama offline check | Gracefully returns curated ergonomic rule | Rule advice returned | **PASS** |
| **TC-25** | `modules/ergo` | Workstation self-checklist | Calculates composite OSHA-aligned letter grade | Grade computed | **PASS** |
| **TC-26** | `ui/qml` | Headless loading of `Main.qml` offscreen | QtQuick3D initializes, QWindow instantiated | Window created | **PASS** |
| **TC-27** | `ui/qml` | Scene switching across all 8 3D scenes | Active scene property updates smoothly | All scenes traversed | **PASS** |
| **TC-28** | `ui/qml` | Low-graphics mode toggle | `is3DActive` becomes False; 2D fallback activated | 2D mode verified | **PASS** |
| **TC-29** | `ui/qml` | Reduce motion toggle | `reduceMotion` becomes True; animations disabled | Setting persisted | **PASS** |
| **TC-30** | `ui/qml` | Aura Orb state transitions & audio energy | Orb shifts color and scales with audio energy | Reactive deformation | **PASS** |

---

## 3. Performance Benchmark Summary (`scripts/benchmark.py`)

```
============================================================
        AURA FLAGSHIP PERFORMANCE BENCHMARK SUITE
============================================================
[*] Posture Math Latency:         0.0003 ms per evaluation (Target: < 1.0 ms)   [PASS]
[*] Ocular EAR/Fatigue Latency:   0.0047 ms per evaluation (Target: < 0.5 ms)   [PASS]
[*] Posture ML Inference Latency: 2.9593 ms per inference  (Target: < 5.0 ms)   [PASS]
[*] Database Write Latency:       2.342 ms per transaction (Target: < 10.0 ms)  [PASS]
[*] Memory Footprint (RSS):       207.78 MB                (Target: < 500 MB)   [PASS]
[*] Frame Budget at 30 FPS:       33.33 ms | Pipeline: 2.96 ms | Headroom: 91.1% [PASS]
============================================================
ALL PERFORMANCE CRITERIA COMPLIED WITH FLAGSHIP BUDGETS!
============================================================
```
