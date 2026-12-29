import numpy as np
import pytest

from vision.calibration import CalibrationSession
from vision.face_tracker import FaceTracker
from vision.gaze_estimator import GazeEstimator, GazeSample


def test_gaze_estimator_fits_and_persists_calibration():
    samples = []
    for x in (0.1, 0.5, 0.9):
        for y in (0.1, 0.5, 0.9):
            features = np.array([x, y, x * 0.8 + 0.1, y * 0.8 + 0.1])
            samples.append((features, (x, y)))

    estimator = GazeEstimator()
    calibration = estimator.calibrate(samples)
    sample = estimator.estimate(samples[4][0], sensitivity=1.0, smoothing=0.0)
    assert abs(sample.x - 0.5) < 0.01
    assert abs(sample.y - 0.5) < 0.01

    restored = GazeEstimator()
    assert restored.load(calibration)
    restored_sample = restored.estimate(samples[0][0], sensitivity=1.0, smoothing=0.0)
    assert abs(restored_sample.x - 0.1) < 0.01
    assert abs(restored_sample.y - 0.1) < 0.01


def test_calibration_session_requires_all_nine_targets():
    session = CalibrationSession()
    features = [np.array([0.5, 0.5, 0.5, 0.5]) for _ in range(15)]
    for _ in range(9):
        session.capture(features)
    assert session.complete
    assert len(session.samples) == 9


def test_invalid_estimate_features_are_rejected():
    estimator = GazeEstimator()
    samples = []
    for x in (0.1, 0.5, 0.9):
        for y in (0.1, 0.5, 0.9):
            samples.append((np.array([x, y, x, y]), (x, y)))
    estimator.calibrate(samples)

    try:
        estimator.estimate([0.5, 0.5, 0.5, np.nan], smoothing=0.5)
    except ValueError as exc:
        assert "invalid" in str(exc).lower()
    else:
        raise AssertionError("Invalid eye features must be rejected")


def test_screen_coordinate_mapping_covers_edges_and_resolutions():
    assert GazeEstimator.map_to_screen(GazeSample(0.0, 0.0), 1920, 1080) == (0, 0)
    assert GazeEstimator.map_to_screen(GazeSample(1.0, 1.0), 1920, 1080) == (1919, 1079)
    assert GazeEstimator.map_to_screen(GazeSample(0.5, 0.5), 1366, 768) == (683, 384)
    assert GazeEstimator.map_to_screen(GazeSample(-0.5, 2.0), 1366, 768) == (0, 767)


def test_small_movement_uses_dead_zone():
    estimator = GazeEstimator()
    samples = []
    for x in (0.1, 0.5, 0.9):
        for y in (0.1, 0.5, 0.9):
            samples.append((np.array([x, y, x, y]), (x, y)))
    estimator.calibrate(samples)

    first = estimator.estimate([0.5, 0.5, 0.5, 0.5], smoothing=0.5)
    second = estimator.estimate([0.5001, 0.5001, 0.5001, 0.5001], smoothing=0.5)
    assert second == first


def test_head_movement_is_compensated():
    reference_features = np.array([0.50, 0.50, 0.50, 0.50])
    baseline = (0.50, 0.50)
    moved = FaceTracker.compensate_for_head(reference_features, (0.52, 0.47), baseline)

    assert moved[0] == pytest.approx(0.48)
    assert moved[1] == pytest.approx(0.53)
    assert moved[2] == pytest.approx(0.48)
    assert moved[3] == pytest.approx(0.53)


def test_calibration_session_requires_stable_samples():
    session = CalibrationSession(stability_samples=15, max_feature_std=0.01)
    recent = [np.array([0.5, 0.5, 0.5, 0.5]) for _ in range(14)]
    try:
        session.capture(recent)
    except ValueError as exc:
        assert "more samples" in str(exc)
    else:
        raise AssertionError("Early capture must be rejected")

    stable = [np.array([0.5, 0.5, 0.5, 0.5]) for _ in range(15)]
    session.capture(stable)
    assert session.current_index == 1

    unstable = [np.array([0.5 + (index % 2) * 0.1, 0.5, 0.5, 0.5]) for index in range(15)]
    try:
        session.capture(unstable)
    except ValueError as exc:
        assert "not steady enough" in str(exc)
    else:
        raise AssertionError("Unstable gaze must be rejected")


def test_bad_calibration_does_not_replace_valid_calibration():
    estimator = GazeEstimator()
    good = []
    for x in (0.1, 0.5, 0.9):
        for y in (0.1, 0.5, 0.9):
            good.append((np.array([x, y, x, y]), (x, y)))
    valid = estimator.calibrate(good)

    good_targets = [(x, y) for x in (0.1, 0.5, 0.9) for y in (0.1, 0.5, 0.9)]
    bad = [(np.array([0.5, 0.5, 0.5, 0.5]), target) for target in good_targets]
    try:
        estimator.calibrate(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("Low-quality calibration must be rejected")
    assert estimator.to_dict()["coefficients"] == valid["coefficients"]


def test_large_jump_is_capped_and_invalid_recovery_is_bounded():
    estimator = GazeEstimator()
    samples = []
    for x in (0.1, 0.5, 0.9):
        for y in (0.1, 0.5, 0.9):
            samples.append((np.array([x, y, x, y]), (x, y)))
    estimator.calibrate(samples)

    first = estimator.estimate([0.5, 0.5, 0.5, 0.5], smoothing=0.0)
    estimator.mark_invalid()
    recovered = estimator.estimate([0.9, 0.9, 0.9, 0.9], smoothing=0.0)
    distance = ((recovered.x - first.x) ** 2 + (recovered.y - first.y) ** 2) ** 0.5
    assert distance <= 0.041
