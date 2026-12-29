from unittest.mock import Mock, patch

import pytest

from vision.camera import CameraManager


def test_camera_starts_only_when_explicitly_requested():
    capture = Mock()
    capture.isOpened.return_value = True
    with patch("vision.camera.cv2.VideoCapture", return_value=capture) as video_capture:
        camera = CameraManager(0)
        assert not camera.is_started
        camera.start()
        assert camera.is_started
        camera.start()

    assert video_capture.call_count == 1


def test_camera_stop_releases_capture():
    capture = Mock()
    capture.isOpened.return_value = True
    with patch("vision.camera.cv2.VideoCapture", return_value=capture):
        camera = CameraManager(0)
        camera.start()
        camera.stop()

    capture.release.assert_called_once_with()
    assert not camera.is_started


def test_camera_initialization_failure_is_reported():
    capture = Mock()
    capture.isOpened.return_value = False
    with patch("vision.camera.cv2.VideoCapture", return_value=capture):
        camera = CameraManager(7)
        with pytest.raises(RuntimeError, match="Could not open camera"):
            camera.start()

    capture.release.assert_called_once_with()
