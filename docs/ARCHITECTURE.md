# System Architecture & Technical Design - Aura

## 1. Architectural Overview & Layered Structure
Aura follows strict **Layered Architecture** principles coupled with an asynchronous **Event-Driven Architecture (EDA)** and the **Model-View-ViewModel (MVVM)** pattern for PySide6 / Qt Quick 3D. Modules never import or access each other directly; all state notifications, sensor events, and commands flow through the centralized, thread-safe `EventBus`.

```mermaid
flowchart TD
    subgraph UI_Layer["Presentation Layer (PySide6 + QML + Qt Quick 3D)"]
        MainQML["Main.qml (Root Window)"]
        Fallback2D["Fallback2D.qml (Accessible 2D Mode)"]
        VM["QObject View-Models (App, Orb, Posture, Hydro, Break, Analytics, Trophy)"]
        Scenes["3D Procedural Scenes (Aura Orb, 3D Skeleton, Bottle, Bar Charts, Breathing Sphere)"]
        MainQML --> Scenes
        MainQML --> Fallback2D
        Scenes --> VM
        Fallback2D --> VM
    end

    subgraph Core_Bus["Central Communication Hub"]
        Bus["EventBus (ThreadPoolExecutor Dispatch)"]
        PlugMgr["PluginManager (Lifecycle, Health Checks, Watchdog)"]
    end

    subgraph ML_Layer["Machine Learning & Analytics Layer (/aura/ml)"]
        RF["PostureClassifier (Scikit-Learn Random Forest)"]
        EAR["FatigueDetector (Facial Mesh EAR & PERCLOS)"]
        MAB["AdaptiveReminderBandit (Epsilon-Greedy Reinforcement)"]
    end

    subgraph Module_Layer["Domain Modules (/aura/modules)"]
        Post["PostureMonitor (MediaPipe Pose)"]
        Hyd["HydrationManager (RepeatTimer)"]
        Brk["BreakManager (Win32 Idle Poller)"]
        Voc["VoiceAssistant (Vosk STT & pyttsx3 TTS)"]
        Fat["FatigueMonitor (Eye-Strain Tracker)"]
        Ctx["ContextManager (Meeting & Fullscreen DND)"]
        Adapt["AdaptiveScheduler (Bandit Learning)"]
        Ins["InsightsEngine & PDF ReportLab"]
        Game["GamificationManager (Streaks & Trophies)"]
    end

    subgraph Core_Layer["Core Persistence & Infrastructure (/aura/core)"]
        Cfg["AuraConfig (JSON Store & Validation)"]
        DB["DatabaseManager (SQLite3 WAL Mode)"]
        Health["SystemHealthInspector (GPU, Audio, Camera Diagnostics)"]
    end

    VM -.-> Bus
    Module_Layer --> Bus
    Bus --> VM
    PlugMgr --> Module_Layer
    Post --> RF
    Fat --> EAR
    Adapt --> MAB
    Post --> DB
    Hyd --> DB
    Brk --> DB
    Fat --> DB
    Game --> DB
    Ins --> DB
```

---

## 2. Sequence Diagram: Posture Alert & 3D Orb Reaction
```mermaid
sequenceDiagram
    autonumber
    participant Camera as Webcam Frame (RAM)
    participant Posture as PostureMonitor
    participant Bus as EventBus
    participant OrbVM as OrbViewModel
    participant QML as View3D (Aura Orb)
    participant Voice as VoiceAssistant

    Camera->>Posture: Feed 30 FPS Raw RGB Frame (Volatile RAM)
    Posture->>Posture: Compute forward tilt & shoulder slant
    Posture->>Posture: Evaluate against baseline (> 10s slouch)
    Posture->>Bus: publish(POSTURE_ALERT, angle, diagnosis)
    Bus->>OrbVM: _on_posture_alert()
    OrbVM->>QML: emit stateChanged("alert"), colorChanged("#EF4444")
    QML->>QML: Procedural sphere pulses red with rapid emission
    Bus->>Voice: speak("Posture alert: Sit up straight")
    Voice->>Voice: Offline pyttsx3 speech synthesis
```

---

## 3. Database Entity-Relationship (ER) Diagram
```mermaid
erDiagram
    POSTURE_EVENTS {
        int id PK
        string timestamp
        string event_type
        float forward_angle
        float shoulder_tilt
        float duration_seconds
    }
    WATER_LOG {
        int id PK
        string timestamp
        int glasses
    }
    BREAK_LOG {
        int id PK
        string timestamp
        string break_type
        string status
        float duration_seconds
    }
    SESSIONS {
        int id PK
        string start_time
        string end_time
        float total_good_posture_seconds
        float total_bad_posture_seconds
        int glasses_drunk
        int breaks_taken
        int breaks_skipped
        float wellness_score
    }
    FATIGUE_EVENTS {
        int id PK
        string timestamp
        string event_type
        float ear_value
        float perclos_value
        float duration_seconds
    }
    ACHIEVEMENTS {
        int id PK
        string key UK
        string title
        string description
        string unlocked_at
        string icon
    }
    USER_STREAKS {
        int id PK
        string streak_type UK
        int current_streak
        int max_streak
        string last_date
    }
    ADAPTIVE_LOGS {
        int id PK
        string timestamp
        string action_chosen
        float reward
        string tone
        string context
    }
```
