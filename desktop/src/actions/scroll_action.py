from actions.base_action import BaseAction
import math


class ScrollAction(BaseAction):
    def __init__(self, mouse_controller):
        self.mouse_controller = mouse_controller

    def execute(self, context):
        amount = context.get("amount", 0)
        amount = float(amount)
        if not math.isfinite(amount):
            raise ValueError("Scroll amount must be finite")
        amount = max(-100.0, min(100.0, amount))
        if context.get("mode") == "fast":
            self.mouse_controller.fast_scroll(
                amount,
                int(context["duration_ms"]),
                context["cancel_event"],
            )
        else:
            self.mouse_controller.scroll(amount)
        return {"status": "scrolled", "amount": amount}
