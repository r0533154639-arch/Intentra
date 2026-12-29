from __future__ import annotations

import httpx
import pyautogui
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from ui.theme import APP_STYLESHEET
from vision.calibration import CalibrationSession
from vision.gaze_estimator import GazeEstimator


class CalibrationWindow(QDialog):
    def __init__(
        self,
        gaze_estimator: GazeEstimator,
        sample_provider,
        save_callback,
        parent=None,
    ):
        super().__init__(parent)
        self.gaze_estimator = gaze_estimator
        self.sample_provider = sample_provider
        self.save_callback = save_callback
        self.session = CalibrationSession()
        self.instruction = QLabel()
        self.instruction.setObjectName("calibrationInstruction")
        self.message = QLabel()
        self.message.setObjectName("calibrationMessage")
        self.message.setWordWrap(True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.hide()
        self.progress = QProgressBar()
        self.progress.setRange(0, len(self.session.targets))
        self.progress.setTextVisible(True)
        self.progress.setFormat("%v of %m")
        self.progress.setAccessibleName("Gaze calibration progress")
        self.marker = QLabel(" ", self)
        self.marker.setFixedSize(30, 30)
        self.marker.setStyleSheet(
            "background: #ffffff; border: 5px solid #3b82f6; border-radius: 15px;"
        )
        self.capture_button = QPushButton("Capture target · Space")
        self.capture_button.setObjectName("primaryButton")
        self.capture_button.setMinimumWidth(210)
        self.capture_button.clicked.connect(self.capture_target)
        self.cancel_button = QPushButton("Cancel · Esc")
        self.cancel_button.clicked.connect(self.reject)

        top_bar = QHBoxLayout()
        title = QLabel("GAZE CALIBRATION")
        title.setObjectName("calibrationEyebrow")
        top_bar.addWidget(title)
        top_bar.addStretch(1)
        top_bar.addWidget(self.progress)

        buttons = QHBoxLayout()
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)
        buttons.addWidget(self.capture_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(38, 28, 38, 28)
        layout.setSpacing(14)
        layout.addLayout(top_bar)
        layout.addWidget(self.instruction)
        layout.addStretch(1)
        layout.addWidget(self.message)
        layout.addLayout(buttons)
        self.setWindowTitle("Gaze calibration · Intentra")
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
        )
        self.setWindowState(self.windowState() | Qt.WindowState.WindowFullScreen)
        self.setStyleSheet(
            APP_STYLESHEET
            + """
            QDialog { background: #101a2b; }
            QLabel#calibrationInstruction {
                color: #f4f7fc;
                font-size: 15pt;
                font-weight: 600;
            }
            QLabel#calibrationEyebrow {
                color: #9fb0c9;
                font-size: 9pt;
                font-weight: 700;
                letter-spacing: 1px;
            }
            QLabel#calibrationMessage {
                background: #3a2027;
                border: 1px solid #71404b;
                border-radius: 10px;
                color: #ffd9dc;
                padding: 10px 14px;
            }
            QProgressBar {
                background: #25344a;
                border: none;
                border-radius: 5px;
                color: #f4f7fc;
                height: 10px;
                min-width: 150px;
                text-align: center;
            }
            QProgressBar::chunk {
                background: #4b8aff;
                border-radius: 5px;
            }
            QPushButton {
                background: #25344a;
                border-color: #3a4b64;
                color: #ecf2fb;
            }
            QPushButton:hover {
                background: #30425c;
                border-color: #536986;
            }
            QPushButton#primaryButton {
                background: #3478f6;
                border-color: #3478f6;
                color: #ffffff;
            }
            QPushButton#primaryButton:hover {
                background: #2464db;
                border-color: #2464db;
            }
            """
        )
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._position_target()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_target()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            self.capture_target()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _position_target(self):
        if self.width() <= 0 or self.height() <= 0:
            return
        target = self.session.current_target
        x = int(target.x * self.width() - self.marker.width() / 2)
        y = int(target.y * self.height() - self.marker.height() / 2)
        self.marker.move(x, y)
        self.marker.raise_()
        self.instruction.setText(
            f"Look at target {self.session.current_index + 1} of "
            f"{len(self.session.targets)}. Hold your gaze steady, then capture."
        )
        self.progress.setValue(self.session.current_index)

    def capture_target(self):
        try:
            self.session.capture(self.sample_provider())
            if self.session.complete:
                self.gaze_estimator.calibrate(self.session.samples)
                calibration = self.gaze_estimator.to_dict()
                width, height = pyautogui.size()
                calibration["screen_width"] = width
                calibration["screen_height"] = height
                quality = calibration.get("quality") or {}
                self.message.setStyleSheet(
                    "background: #1f3a2d; border: 1px solid #4b7a61;"
                    " border-radius: 10px; color: #d8f4e4; padding: 10px 14px;"
                )
                self.message.setText(
                    f"Calibration complete. Quality accepted "
                    f"(average error {quality.get('average_error', 0.0):.3f})."
                )
                self.message.show()
                self.save_callback(calibration)
                self.accept()
                return
            self.message.clear()
            self.message.hide()
            self._position_target()
        except (ValueError, ConnectionError, httpx.HTTPError, OSError) as exc:
            self.message.setText(str(exc))
            self.message.show()
