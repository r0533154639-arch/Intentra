from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class UserSettings:
    user_id: str | None = None
    version: int = 0
    smoothing: float = 0.5
    sensitivity: float = 1.0
    calibration_data: dict = field(default_factory=dict)
    pinch_threshold: float = 0.1
    short_pinch_max_duration_ms: int = 200
    double_click_interval_ms: int = 400
    right_click_hold_ms: int = 600
    movement_threshold: float = 0.1
    jitter_threshold: float = 0.001
    precise_sensitivity: float = 100.0
    movement_smoothing: float = 0.0
    max_scroll_speed: float = 10.0
    fast_scroll_threshold: float = 1.5
    fast_scroll_acceleration_threshold: float = 10.0
    fast_scroll_duration_ms: int = 300
    fast_scroll_intensity: float = 2.0

    @classmethod
    def from_server_payload(cls, payload: dict) -> "UserSettings":
        gaze = payload.get("gaze", {})
        gestures = payload.get("gestures", {})
        scroll = payload.get("scroll", {})
        pinch_threshold = gestures.get("pinch_threshold", 0.1)
        short_pinch = gestures.get("short_pinch_max_duration_ms", 200)
        double_click = gestures.get("double_click_interval_ms", 400)
        right_click = gestures.get("right_click_hold_ms", 600)
        movement_threshold = gestures.get("movement_threshold", 0.1)
        jitter_threshold = gestures.get("jitter_threshold", 0.001)
        precise_sensitivity = scroll.get("precise_sensitivity", 100.0)
        max_scroll_speed = scroll.get("max_scroll_speed", 10.0)
        fast_scroll_threshold = scroll.get("fast_scroll_threshold", 1.5)
        fast_acceleration = scroll.get("fast_scroll_acceleration_threshold", 10.0)
        fast_duration = scroll.get("fast_scroll_duration_ms", 300)
        fast_intensity = scroll.get("fast_scroll_intensity", 2.0)
        return cls(
            user_id=payload.get("user_id"),
            version=int(payload.get("version", 0)),
            smoothing=gaze.get("smoothing", 0.5),
            sensitivity=gaze.get("sensitivity", 1.0),
            calibration_data=gaze.get("calibration_data", {}),
            pinch_threshold=pinch_threshold or 0.1,
            short_pinch_max_duration_ms=short_pinch or 200,
            double_click_interval_ms=double_click or 400,
            right_click_hold_ms=right_click or 600,
            movement_threshold=movement_threshold or 0.1,
            jitter_threshold=jitter_threshold if jitter_threshold is not None else 0.001,
            precise_sensitivity=precise_sensitivity or 100.0,
            movement_smoothing=scroll.get("movement_smoothing", 0.0),
            max_scroll_speed=max_scroll_speed or 10.0,
            fast_scroll_threshold=fast_scroll_threshold or 1.5,
            fast_scroll_acceleration_threshold=fast_acceleration or 10.0,
            fast_scroll_duration_ms=fast_duration or 300,
            fast_scroll_intensity=fast_intensity or 2.0,
        )

    def as_server_payload(self) -> dict:
        values = asdict(self)
        return {
            "gaze": {
                "smoothing": values["smoothing"],
                "sensitivity": values["sensitivity"],
                "calibration_data": values["calibration_data"],
            },
            "gestures": {
                "pinch_threshold": values["pinch_threshold"],
                "short_pinch_max_duration_ms": values["short_pinch_max_duration_ms"],
                "double_click_interval_ms": values["double_click_interval_ms"],
                "right_click_hold_ms": values["right_click_hold_ms"],
                "movement_threshold": values["movement_threshold"],
                "jitter_threshold": values["jitter_threshold"],
            },
            "scroll": {
                "precise_sensitivity": values["precise_sensitivity"],
                "movement_smoothing": values["movement_smoothing"],
                "max_scroll_speed": values["max_scroll_speed"],
                "fast_scroll_threshold": values["fast_scroll_threshold"],
                "fast_scroll_acceleration_threshold": values["fast_scroll_acceleration_threshold"],
                "fast_scroll_duration_ms": values["fast_scroll_duration_ms"],
                "fast_scroll_intensity": values["fast_scroll_intensity"],
            },
        }
