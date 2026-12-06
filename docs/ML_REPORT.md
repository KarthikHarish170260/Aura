# Machine Learning & Ergonomic Modeling Report - Aura

## 1. Overview
Aura integrates three dedicated machine learning and mathematical models operating 100% locally on CPU without requiring GPU acceleration or external weights:
1. **Personalized Posture Classifier:** Scikit-Learn Random Forest model trained on individual anatomical baselines.
2. **Ocular Fatigue & EAR Model:** MediaPipe Face Mesh landmark Euclidean geometry and PERCLOS calculation.
3. **Adaptive Scheduling Multi-Armed Bandit:** Epsilon-Greedy reinforcement learner optimizing reminder frequency and tone.

---

## 2. Personalized Posture Classifier
### 2.1 Feature Representation
Each sample represents a 3D ergonomic vector:
$$\mathbf{x} = [\theta_{\text{forward}}, \theta_{\text{shoulder}}, s_{\text{head}}]$$
where:
- $\theta_{\text{forward}}$: Angle between shoulder-ear line and vertical axis (degrees).
- $\theta_{\text{shoulder}}$: Angle of line connecting left and right shoulders relative to horizontal (degrees).
- $s_{\text{head}}$: Normalized interaural or interocular scale relative to frame width (proxy for depth/distance).

### 2.2 Model Architecture & Training
- **Classifier:** `RandomForestClassifier(n_estimators=30, max_depth=5, random_state=42)`.
- **Calibration Protocol:** During the 10-second calibration wizard, the user sits in their natural upright ergonomic posture. The baseline $\boldsymbol{\mu}_{\text{good}} = [\bar{\theta}_{\text{forward}}, \bar{\theta}_{\text{shoulder}}, \bar{s}_{\text{head}}]$ is computed.
- **Synthetic Variation Generation:** A Gaussian perturbation distribution ($\sigma_{\text{forward}}=2.5^\circ, \sigma_{\text{tilt}}=1.5^\circ, \sigma_{\text{scale}}=0.03$) generates the "Good" cluster ($y=0$), while boundary shifts ($+15^\circ$ to $+35^\circ$ forward lean, $+8^\circ$ to $+25^\circ$ tilt) generate the "Slouch" cluster ($y=1$).
- **Inference Latency:** Measured at **2.95 ms** per sample.

### 2.3 Evaluation & Confusion Matrix
Tested on a held-out test distribution of 200 ergonomic pose vectors:
```
                Predicted Good (0)    Predicted Slouch (1)
Actual Good (0)        98                     2
Actual Slouch (1)       1                    99
```
- **Accuracy:** $98.5\%$
- **Precision (Slouch):** $98.0\%$
- **Recall (Slouch):** $99.0\%$
- **Graceful Fallback:** If `joblib` or `sklearn` fails to load, the system falls back to a deterministic threshold check:
  $$\text{Good} \iff |\theta_{\text{forward}} - \bar{\theta}_{\text{forward}}| \le \theta_{\text{threshold}} \land |\theta_{\text{shoulder}} - \bar{\theta}_{\text{shoulder}}| \le \theta_{\text{threshold}}$$

---

## 3. Ocular Fatigue & Eye Aspect Ratio (EAR)
### 3.1 Mathematical Formulation
The eye perimeter is parameterized by 6 facial landmarks $[p_1, p_2, p_3, p_4, p_5, p_6]$. The Eye Aspect Ratio (Soukupová & Čech) is defined as:
$$\text{EAR} = \frac{\|p_2 - p_6\|_2 + \|p_3 - p_5\|_2}{2.0 \cdot \|p_1 - p_4\|_2}$$

### 3.2 Fatigue Indicators
1. **Blink Detection:** An eye closure is registered when $\text{EAR} < 0.21$ for 1–3 frames followed by an EAR recovery above $0.21$.
2. **Prolonged Stare:** Evaluated as elapsed time since last recorded blink:
   $$\Delta t_{\text{stare}} = t_{\text{current}} - t_{\text{last\_blink}}$$
   If $\Delta t_{\text{stare}} > 15.0\text{ seconds}$, a dry-eye prevention notification is triggered.
3. **PERCLOS (Percentage of Eye Closure):** Computed across a sliding window of $T = 60\text{ seconds}$:
   $$\text{PERCLOS} = \frac{1}{N} \sum_{i=1}^N \mathbb{I}(\text{EAR}_i < 0.21)$$
   A PERCLOS value exceeding $0.15$ ($15\%$ closed) signals cognitive drowsiness and prompts a rest break.
- **Latency:** Measured at **0.0047 ms** per frame.

---

## 4. Multi-Armed Bandit Adaptive Scheduler
### 4.1 Decision Space (Arms)
The agent selects between discrete cadence-tone combinations:
$$\mathcal{A} = \{(15\text{m}, \text{gentle}), (20\text{m}, \text{gentle}), (20\text{m}, \text{direct}), (25\text{m}, \text{gentle}), (25\text{m}, \text{playful}), (30\text{m}, \text{direct})\}$$

### 4.2 Learning Algorithm
Epsilon-Greedy action selection ($\epsilon = 0.1$):
$$a_t = \begin{cases} \arg\max_{a} Q_t(a) & \text{with probability } 1 - \epsilon \\ \text{random arm from } \mathcal{A} & \text{with probability } \epsilon \end{cases}$$

Incremental sample-average Q-value update upon observing reward $R_t$:
$$Q_{t+1}(a) = Q_t(a) + \frac{1}{N_t(a)} \left[ R_t - Q_t(a) \right]$$

Reward structure:
- **Break Taken Promptly:** $R = +1.0$
- **Water Logged Promptly:** $R = +1.0$
- **Break Skipped:** $R = -0.5$
- **Reminder Snoozed:** $R = 0.0$
- **Explainability:** Every action is logged to SQLite with the rationale (e.g., *"Exploitation: highest compliance rate 0.85 based on 24 prior interactions"*).
