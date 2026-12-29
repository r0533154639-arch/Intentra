from unittest.mock import call, patch

import pytest

import pyautogui

from input_control.mouse_controller import MouseController


def test_move_keeps_cursor_out_of_fail_safe_corners():
    with (
        patch("input_control.mouse_controller.pyautogui.size", return_value=(1920, 1080)),
        patch("input_control.mouse_controller.pyautogui.moveTo") as move_to,
    ):
        controller = MouseController()

        controller.move(0, 0)
        controller.move(1919, 1079)
        controller.move(640, 480)

    assert move_to.call_args_list == [
        call(8, 8),
        call(1911, 1071),
        call(640, 480),
    ]
    assert pyautogui.FAILSAFE is True


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (0, 0, (8, 8)),
        (1919, 1079, (1911, 1071)),
        (-1000, -500, (8, 8)),
        (5000, 3000, (1911, 1071)),
    ],
)
def test_move_clamps_all_boundary_positions(x, y, expected):
    with (
        patch("input_control.mouse_controller.pyautogui.size", return_value=(1920, 1080)),
        patch("input_control.mouse_controller.pyautogui.moveTo") as move_to,
    ):
        MouseController().move(x, y)
    move_to.assert_called_once_with(*expected)


@pytest.mark.parametrize("coordinate", [float("nan"), float("inf"), float("-inf")])
def test_move_rejects_non_finite_coordinates(coordinate):
    with patch("input_control.mouse_controller.pyautogui.size", return_value=(1920, 1080)):
        controller = MouseController()
        with pytest.raises(ValueError, match="finite"):
            controller.move(coordinate, 100)


def test_move_keeps_operating_during_repeated_boundary_contact():
    with (
        patch("input_control.mouse_controller.pyautogui.size", return_value=(1920, 1080)),
        patch("input_control.mouse_controller.pyautogui.moveTo") as move_to,
    ):
        controller = MouseController()
        for _ in range(100):
            controller.move(0, 0)
            controller.move(1919, 1079)

    assert move_to.call_count == 200


def test_scroll_rejects_invalid_amount_and_handles_both_directions():
    with patch("input_control.mouse_controller.pyautogui.scroll") as scroll:
        controller = MouseController()
        controller.scroll(3.0)
        controller.scroll(-3.0)

    assert scroll.call_count >= 2

    with pytest.raises(ValueError, match="finite"):
        controller.scroll(float("nan"))
