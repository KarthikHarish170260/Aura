"""Unit tests for Scikit-Learn personalized posture classifier."""

from pathlib import Path
from aura.ml.posture_classifier import PostureClassifier


def test_posture_classifier_training_and_prediction(tmp_path):
    """Verify classifier trains on baseline, predicts, and saves model."""
    model_file = tmp_path / "test_model.joblib"
    clf = PostureClassifier(model_path=model_file)
    assert clf.is_trained is False

    train_res = clf.train_on_calibration(
        baseline_forward=12.0,
        baseline_tilt=2.0,
        baseline_scale=0.35,
    )
    assert train_res["status"] == "trained"
    assert train_res["accuracy"] >= 0.85
    assert clf.is_trained is True
    assert model_file.exists()

    # Test Good posture sample (close to baseline)
    is_good, conf = clf.predict(forward_angle=13.0, shoulder_tilt=2.5, head_scale=0.36)
    assert is_good is True

    # Test Bad posture sample (severe forward slouch)
    is_bad, conf = clf.predict(forward_angle=35.0, shoulder_tilt=18.0, head_scale=0.55)
    assert is_bad is False


def test_posture_classifier_heuristic_fallback(tmp_path):
    """Verify untrained classifier gracefully falls back to geometric threshold."""
    clf = PostureClassifier(model_path=tmp_path / "non_existent.joblib")
    assert clf.is_trained is False

    # Within 15 deg threshold -> True
    good, conf = clf.predict(forward_angle=10.0, shoulder_tilt=5.0, head_scale=0.3, threshold=15.0)
    assert good is True

    # Beyond 15 deg threshold -> False
    bad, conf = clf.predict(forward_angle=25.0, shoulder_tilt=5.0, head_scale=0.3, threshold=15.0)
    assert bad is False
