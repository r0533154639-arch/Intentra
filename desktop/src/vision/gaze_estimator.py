from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np


@dataclass(frozen=True)
class GazeSample:
    x: float
    y: float


class GazeEstimator:
    MAX_CALIBRATION_ERROR = 0.08

    def __init__(self):
        self._coefficients: np.ndarray | None = None
        self._previous: np.ndarray | None = None
        self.sample_count = 0
        self.dead_zone = 0.0015
        self.calibration_quality: dict | None = None
        self.max_normalized_step = 0.08
        self._invalid_recovery = False

    @property
    def is_calibrated(self) -> bool:
        return self._coefficients is not None

    def calibrate(
        self,
        samples: Iterable[tuple[Sequence[float], tuple[float, float]]],
    ) -> dict:
        observations = list(samples)
        if len(observations) < 5:
            raise ValueError("Gaze calibration requires at least five screen-point samples")

        features = np.asarray([sample[0] for sample in observations], dtype=np.float64)
        targets = np.asarray([sample[1] for sample in observations], dtype=np.float64)
        if features.ndim != 2 or features.shape[1] != 4 or targets.shape != (len(observations), 2):
            raise ValueError("Gaze calibration samples have invalid dimensions")
        if not np.isfinite(features).all() or not np.isfinite(targets).all():
            raise ValueError("Gaze calibration samples must contain finite values")

        design = np.column_stack((np.ones(len(features)), features))
        coefficients, _, rank, _ = np.linalg.lstsq(design, targets, rcond=None)
        if rank < 3:
            raise ValueError("Gaze calibration points do not provide enough independent variation")
        predicted = design @ coefficients
        error = float(np.mean(np.linalg.norm(predicted - targets, axis=1)))
        feature_std = float(np.mean(np.std(features, axis=0)))
        if error > self.MAX_CALIBRATION_ERROR:
            raise ValueError(
                f"Calibration quality is too low (average error {error:.3f}). "
                "Keep looking steadily at each target and retry."
            )
        if len(observations) < 9:
            raise ValueError("Calibration requires all nine targets")

        previous_coefficients = self._coefficients
        previous_sample_count = self.sample_count
        previous_quality = self.calibration_quality
        candidate_quality = {
            "average_error": error,
            "feature_stability": feature_std,
        }
        self._coefficients = coefficients
        self._previous = None
        self.sample_count = len(observations)
        self.calibration_quality = candidate_quality
        return self.to_dict()

    def load(self, calibration_data: dict | None) -> bool:
        if not calibration_data:
            self._coefficients = None
            self._previous = None
            self.sample_count = 0
            return False
        coefficients = calibration_data.get("coefficients")
        if not isinstance(coefficients, list):
            self._coefficients = None
            self._previous = None
            self.sample_count = 0
            raise ValueError("Stored gaze calibration is missing its coefficients")
        array = np.asarray(coefficients, dtype=np.float64)
        if array.shape != (5, 2) or not np.isfinite(array).all():
            raise ValueError("Stored gaze calibration coefficients are invalid")
        self._coefficients = array
        self.sample_count = int(calibration_data.get("sample_count", 0))
        if self.sample_count < 9:
            raise ValueError("Stored calibration is incomplete")
        self._previous = None
        self.calibration_quality = calibration_data.get("quality")
        return True

    def is_compatible_with_screen(self, width: int, height: int) -> bool:
        if width <= 0 or height <= 0:
            return False
        return True

    def mark_invalid(self) -> None:
        self._invalid_recovery = True

    def to_dict(self) -> dict:
        if self._coefficients is None:
            return {}
        return {
            "coefficients": self._coefficients.tolist(),
            "sample_count": self.sample_count,
            "quality": self.calibration_quality,
        }

    @staticmethod
    def map_to_screen(gaze: "GazeSample", width: int, height: int) -> tuple[int, int]:
        if width <= 0 or height <= 0:
            raise ValueError("Screen dimensions must be positive")
        x = float(np.clip(gaze.x, 0.0, 1.0)) * (width - 1)
        y = float(np.clip(gaze.y, 0.0, 1.0)) * (height - 1)
        return int(x + 0.5), int(y + 0.5)

    def estimate(
        self,
        eye_features: Sequence[float],
        sensitivity: float = 1.0,
        smoothing: float = 0.5,
    ) -> GazeSample:
        if self._coefficients is None:
            raise RuntimeError("Gaze must be calibrated before estimating screen coordinates")
        if not 0 <= smoothing < 1:
            raise ValueError("Smoothing must be at least 0 and less than 1")
        if not np.isfinite(sensitivity) or sensitivity <= 0:
            raise ValueError("Sensitivity must be positive")
        sensitivity = float(min(max(sensitivity, 0.01), 10.0))
        values = np.asarray(eye_features, dtype=np.float64)
        if values.shape != (4,) or not np.isfinite(values).all():
            raise ValueError("Eye feature vector is invalid")
        design = np.concatenate(([1.0], values))
        predicted = design @ self._coefficients
        predicted = 0.5 + (predicted - 0.5) * sensitivity
        predicted = np.clip(predicted, 0.0, 1.0)
        if self._previous is None:
            self._previous = predicted
        else:
            alpha = 1.0 - smoothing
            distance = float(np.linalg.norm(predicted - self._previous))
            if distance < self.dead_zone:
                return GazeSample(float(self._previous[0]), float(self._previous[1]))
            if distance > self.max_normalized_step:
                direction = predicted - self._previous
                predicted = self._previous + direction * (self.max_normalized_step / distance)
            if self._invalid_recovery:
                recovery_step = min(0.04, self.max_normalized_step)
                recovery_distance = float(np.linalg.norm(predicted - self._previous))
                if recovery_distance > recovery_step:
                    direction = predicted - self._previous
                    predicted = self._previous + direction * (recovery_step / recovery_distance)
                self._invalid_recovery = False
            adaptive_factor = 1.0 + min(distance * 5.0, 1.0)
            alpha = min(0.9, alpha * adaptive_factor)
            self._previous = alpha * predicted + (1.0 - alpha) * self._previous
            self._previous = np.clip(self._previous, 0.0, 1.0)
        return GazeSample(float(self._previous[0]), float(self._previous[1]))
