from types import SimpleNamespace
from unittest.mock import Mock, patch

import pyautogui

from user.user_settings import UserSettings
from vision.frame_pipeline import FramePipeline


class FakeCamera:
    def __init__(self):
        self.pipeline = None
        self.read_count = 0

    def read_frame(self):
        self.read_count += 1
        if self.read_count == 2:
            self.pipeline._stop_event.set()
        return object()

    def stop(self):
        pass


class FakeFaceTracker:
    def __init__(self):
        self.process_count = 0

    def process(self, frame, timestamp_ms):
        self.process_count += 1
        return [0.1, 0.2, 0.3, 0.4]


class FakeHandTracker:
    def process(self, frame, timestamp_ms):
        return None


class FakeGazeEstimator:
    is_calibrated = True

    def estimate(self, features, sensitivity, smoothing):
        return SimpleNamespace(x=0.5, y=0.5)

    @staticmethod
    def map_to_screen(gaze, width, height):
        return int(gaze.x * (width - 1)), int(gaze.y * (height - 1))


def test_failsafe_pauses_control_without_stopping_eye_detection():
    camera = FakeCamera()
    face_tracker = FakeFaceTracker()
    statuses = []
    errors = []
    pipeline = FramePipeline(
        camera=camera,
        face_tracker=face_tracker,
        hand_tracker=FakeHandTracker(),
        gaze_estimator=FakeGazeEstimator(),
        mouse_controller=Mock(),
        settings=UserSettings(),
        on_status=statuses.append,
        on_eye_features=Mock(),
        on_error=errors.append,
    )
    camera.pipeline = pipeline
    pipeline._control_enabled.set()
    pipeline.dispatcher.dispatch = Mock(side_effect=pyautogui.FailSafeException())

    with patch("vision.frame_pipeline.pyautogui.size", return_value=(100, 100)):
        pipeline._run()

    assert face_tracker.process_count == 2
    assert camera.read_count == 2
    assert not pipeline.control_enabled
    assert errors == []
    assert statuses[-1]["control_notice"] == (
        "Paused: cursor reached a screen corner. Move it away, then re-enable control."
    )


def test_camera_stop_releases_frame_resources():
    camera = Mock()
    camera.stop = Mock()
    face_tracker = Mock()
    hand_tracker = Mock()
    pipeline = FramePipeline(
        camera=camera,
        face_tracker=face_tracker,
        hand_tracker=hand_tracker,
        gaze_estimator=FakeGazeEstimator(),
        mouse_controller=Mock(),
        settings=UserSettings(),
        on_status=Mock(),
        on_eye_features=Mock(),
        on_error=Mock(),
    )
    pipeline.stop_camera()
    camera.stop.assert_called_once_with()
