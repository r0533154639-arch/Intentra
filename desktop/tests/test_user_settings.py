from gestures.gesture_config import GestureConfig
from user.user_settings import UserSettings


def test_older_settings_payload_uses_safe_gesture_defaults():
    settings = UserSettings.from_server_payload(
        {
            "user_id": "user-1",
            "version": 2,
            "gaze": {"smoothing": 0.5, "sensitivity": 1.0, "calibration_data": {}},
            "gestures": {"pinch_threshold": 0.1},
            "scroll": {"precise_sensitivity": 1.0},
        }
    )

    assert settings.user_id == "user-1"
    assert settings.pinch_threshold == 0.1
    assert settings.short_pinch_max_duration_ms == 200
    assert settings.double_click_interval_ms == 400
    assert settings.right_click_hold_ms == 600
    assert settings.movement_threshold == 0.1
    assert settings.precise_sensitivity == 1.0
    config = GestureConfig.from_settings(settings.as_server_payload())
    assert config.pinch_threshold == 0.1
