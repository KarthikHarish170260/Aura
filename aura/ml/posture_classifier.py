"""Personalized Posture Classifier using Scikit-Learn.

Trains a tailored classifier on the user's calibration baseline and variations,
with seamless heuristic fallback if scikit-learn is unavailable or the model
is uncalibrated.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class PostureClassifier:
    """Classifies posture as Good (0) or Poor (1) using ML with fallback."""

    def __init__(self, model_path: Optional[Path] = None) -> None:
        self.model_path = model_path or Path("models/posture_user_model.joblib")
        self._model = None
        self._is_trained = False
        self._load_if_exists()

    @property
    def is_trained(self) -> bool:
        return self._is_trained

    def _load_if_exists(self) -> None:
        if self.model_path.exists():
            try:
                import joblib
                self._model = joblib.load(self.model_path)
                self._is_trained = True
                logger.info("Loaded personalized posture model from %s", self.model_path)
            except Exception as exc:
                logger.warning("Could not load posture model: %s", exc)

    def train_on_calibration(
        self,
        baseline_forward: float,
        baseline_tilt: float,
        baseline_scale: float,
        samples: Optional[List[Dict[str, float]]] = None,
    ) -> Dict[str, Any]:
        """Train classifier using baseline parameters and synthetic ergonomic perturbation samples."""
        try:
            from sklearn.ensemble import RandomForestClassifier
            import joblib
        except ImportError:
            logger.warning("scikit-learn or joblib not installed; training disabled.")
            return {"status": "unavailable", "accuracy": 0.0}

        # Generate training dataset: Good posture cluster vs Slouch cluster
        np.random.seed(42)
        n_samples = 200

        # Good samples (tight distribution around calibration baseline)
        good_forward = np.random.normal(baseline_forward, 2.5, n_samples)
        good_tilt = np.random.normal(baseline_tilt, 1.5, n_samples)
        good_scale = np.random.normal(baseline_scale, 0.03, n_samples)
        X_good = np.column_stack([good_forward, good_tilt, good_scale])
        y_good = np.zeros(n_samples)

        # Poor samples (exaggerated forward lean, tilted shoulders, excessive screen proximity)
        bad_forward = np.random.uniform(baseline_forward + 15.0, baseline_forward + 35.0, n_samples)
        bad_tilt = np.random.uniform(baseline_tilt + 8.0, baseline_tilt + 25.0, n_samples)
        bad_scale = np.random.uniform(baseline_scale * 1.25, baseline_scale * 1.6, n_samples)
        X_bad = np.column_stack([bad_forward, bad_tilt, bad_scale])
        y_bad = np.ones(n_samples)

        X = np.vstack([X_good, X_bad])
        y = np.concatenate([y_good, y_bad])

        clf = RandomForestClassifier(n_estimators=30, max_depth=5, random_state=42)
        clf.fit(X, y)

        self._model = clf
        self._is_trained = True

        # Save to disk
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(clf, self.model_path)

        # Evaluate self-accuracy
        train_acc = float(clf.score(X, y))
        logger.info("Trained personalized posture model with accuracy: %.2f", train_acc)

        return {
            "status": "trained",
            "accuracy": round(train_acc, 3),
            "samples": len(X),
        }

    def predict(
        self,
        forward_angle: float,
        shoulder_tilt: float,
        head_scale: float,
        threshold: float = 15.0,
        baseline_forward: float = 0.0,
        baseline_tilt: float = 0.0,
    ) -> Tuple[bool, float]:
        """Predict whether posture is good. Returns (is_good, confidence)."""
        if self._is_trained and self._model is not None:
            try:
                features = np.array([[forward_angle, shoulder_tilt, head_scale]])
                pred = self._model.predict(features)[0]
                proba = self._model.predict_proba(features)[0]
                is_good = bool(pred == 0)
                confidence = float(proba[0] if is_good else proba[1])
                return is_good, round(confidence, 2)
            except Exception as exc:
                logger.warning("ML prediction failed: %s; falling back to heuristic.", exc)

        # Fallback heuristic
        is_good = (abs(forward_angle - baseline_forward) <= threshold) and (abs(shoulder_tilt - baseline_tilt) <= threshold)
        return is_good, 1.0
