from unittest.mock import call, patch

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
        call(1, 1),
        call(1918, 1078),
        call(640, 480),
    ]
    assert pyautogui.FAILSAFE is True
