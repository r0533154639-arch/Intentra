from __future__ import annotations

import threading
import time
import math
from math import trunc

import pyautogui


class MouseController:
    SAFE_EDGE_MARGIN = 8

    def __init__(self):
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0
        self._scroll_remainder = 0.0
        self.sensitivity = 1.0

    def move(self, x: int, y: int) -> None:
        width, height = pyautogui.size()
        if width <= self.SAFE_EDGE_MARGIN * 2 or height <= self.SAFE_EDGE_MARGIN * 2:
            raise RuntimeError("Screen dimensions are too small for safe cursor movement")
        if not math.isfinite(float(x)) or not math.isfinite(float(y)):
            raise ValueError("Cursor coordinates must be finite")
        safe_x = min(max(int(round(float(x))), self.SAFE_EDGE_MARGIN), width - self.SAFE_EDGE_MARGIN - 1)
        safe_y = min(max(int(round(float(y))), self.SAFE_EDGE_MARGIN), height - self.SAFE_EDGE_MARGIN - 1)
        pyautogui.moveTo(safe_x, safe_y)

    def click(self) -> None:
        pyautogui.click()

    def double_click(self) -> None:
        pyautogui.doubleClick()

    def right_click(self) -> None:
        pyautogui.rightClick()

    def scroll(self, amount: float) -> None:
        amount = float(amount)
        if not math.isfinite(amount):
            raise ValueError("Scroll amount must be finite")
        amount = max(-100.0, min(100.0, amount))
        total = amount + self._scroll_remainder
        whole_steps = trunc(total)
        self._scroll_remainder = total - whole_steps
        if whole_steps:
            pyautogui.scroll(whole_steps)

    def fast_scroll(self, amount: float, duration_ms: int, stop_event: threading.Event) -> None:
        if duration_ms <= 0:
            raise ValueError("Fast-scroll duration must be greater than zero")
        steps = max(1, min(30, duration_ms // 20))
        interval = duration_ms / steps / 1000.0
        emitted = 0.0
        for index in range(steps):
            if stop_event.is_set():
                return
            target = amount * (index + 1) / steps
            self.scroll(target - emitted)
            emitted = target
            deadline = time.monotonic() + interval
            while not stop_event.is_set():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                stop_event.wait(remaining)
