import pytest
from pydantic import ValidationError

from app.schemas.settings import GestureSettings, ScrollSettings, SettingsPayload


def test_new_settings_use_safe_gesture_defaults():
    payload = SettingsPayload().model_dump()
    assert payload["gestures"]["pinch_threshold"] == 0.1
    assert payload["gestures"]["short_pinch_max_duration_ms"] == 200
    assert payload["gestures"]["double_click_interval_ms"] == 400
    assert payload["gestures"]["right_click_hold_ms"] == 600
    assert payload["gestures"]["movement_threshold"] == 0.1
    assert payload["scroll"]["precise_sensitivity"] == 100.0
    assert payload["scroll"]["fast_scroll_threshold"] == 1.5


def test_missing_and_zero_fields_receive_safe_defaults():
    payload = SettingsPayload.model_validate(
        {
            "gestures": {
                "pinch_threshold": 0,
                "short_pinch_max_duration_ms": 0,
                "double_click_interval_ms": 0,
                "right_click_hold_ms": 0,
                "movement_threshold": 0,
                "jitter_threshold": 0,
            },
            "scroll": {
                "precise_sensitivity": 0,
                "fast_scroll_threshold": 0,
                "fast_scroll_acceleration_threshold": 0,
                "fast_scroll_duration_ms": 0,
                "max_scroll_speed": 0,
                "fast_scroll_intensity": 0,
            },
        }
    )
    assert payload.gestures.pinch_threshold == 0.1
    assert payload.scroll.precise_sensitivity == 100.0
    assert payload.scroll.max_scroll_speed == 10.0


def test_existing_valid_settings_are_preserved():
    gestures = GestureSettings(
        pinch_threshold=0.2,
        short_pinch_max_duration_ms=250,
        double_click_interval_ms=450,
        right_click_hold_ms=700,
        movement_threshold=0.12,
        jitter_threshold=0.002,
    )
    assert gestures.pinch_threshold == 0.2
    assert gestures.short_pinch_max_duration_ms == 250


def test_invalid_parameter_ranges_are_rejected():
    with pytest.raises(ValidationError):
        GestureSettings(pinch_threshold=-1)
    with pytest.raises(ValidationError):
        ScrollSettings(fast_scroll_intensity=-1)
    with pytest.raises(ValidationError):
        GestureSettings(right_click_hold_ms=100, short_pinch_max_duration_ms=200)
