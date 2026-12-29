from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CalibrationTarget:
    x: float
    y: float


class CalibrationSession:
    def __init__(self, stability_samples: int = 15, max_feature_std: float = 0.035):
        if stability_samples < 5:
            raise ValueError("Calibration stability requires at least five camera samples")
        if max_feature_std <= 0:
            raise ValueError("Calibration stability threshold must be greater than zero")
        self.stability_samples = stability_samples
        self.max_feature_std = max_feature_std
        self.targets = [
            CalibrationTarget(x, y)
            for y in (0.1, 0.5, 0.9)
            for x in (0.1, 0.5, 0.9)
        ]
        self.samples: list[tuple[np.ndarray, tuple[float, float]]] = []
        self.current_index = 0

    @property
    def complete(self) -> bool:
        return self.current_index >= len(self.targets)

    @property
    def current_target(self) -> CalibrationTarget:
        if self.complete:
            raise RuntimeError("Calibration session is complete")
        return self.targets[self.current_index]

    def capture(self, recent_features: list[np.ndarray]) -> None:
        if self.complete:
            raise RuntimeError("Calibration session is complete")
        if len(recent_features) < self.stability_samples:
            raise ValueError(
                f"Keep looking steadily at the target for more samples "
                f"({len(recent_features)} of {self.stability_samples})"
            )
        target = self.current_target
        features = np.asarray(recent_features[-self.stability_samples:], dtype=np.float64)
        if features.shape != (self.stability_samples, 4) or not np.isfinite(features).all():
            raise ValueError("Camera did not provide valid eye-tracking samples")
        stability = float(np.mean(np.std(features, axis=0)))
        if stability > self.max_feature_std:
            raise ValueError(
                "Gaze is not steady enough. Hold your head and eyes still, then retry."
            )
        self.samples.append((features.mean(axis=0), (target.x, target.y)))
        self.current_index += 1
