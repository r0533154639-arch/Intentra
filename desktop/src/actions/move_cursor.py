from actions.base_action import BaseAction


class MoveCursorAction(BaseAction):
    def __init__(self, mouse_controller):
        self.mouse_controller = mouse_controller

    def execute(self, context):
        if "x" not in context or "y" not in context:
            raise ValueError("Move-cursor action requires x and y coordinates")
        target_x = float(context["x"])
        target_y = float(context["y"])
        self.mouse_controller.move(target_x, target_y)
        return {"status": "moved", "x": target_x, "y": target_y}
