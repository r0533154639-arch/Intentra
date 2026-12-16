from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import httpx
from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.lifecycle import ApplicationLifecycle
from ui.calibration_window import CalibrationWindow
from ui.pairing_panel import PairingPanel
from ui.settings_window import SettingsWindow
from services.update_service import UpdateService
from user.user_settings import UserSettings
from vision.frame_pipeline import FramePipeline


class UpdateWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, operation: Callable[[], object]) -> None:
        super().__init__()
        self.operation = operation

    def run(self) -> None:
        try:
            result = self.operation()
        except (
            httpx.HTTPError,
            ImportError,
            OSError,
            KeyError,
            ValueError,
            RuntimeError,
        ) as exc:
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(result)


_ACTIVE_UPDATE_WORKERS: set[UpdateWorker] = set()


class PipelineSignals(QObject):
    status_changed = Signal(dict)
    eye_features = Signal(object)
    error_occurred = Signal(str)


class MainWindow(QMainWindow):
    def __init__(self, lifecycle: ApplicationLifecycle, update_service: UpdateService):
        super().__init__()
        self.lifecycle = lifecycle
        self.update_service = update_service
        self.pipeline: FramePipeline | None = None
        self.settings: UserSettings | None = None
        self._pending_release: dict | None = None
        self._verified_package: Path | None = None
        self._update_check_worker: UpdateWorker | None = None
        self._update_download_worker: UpdateWorker | None = None
        self._update_install_worker: UpdateWorker | None = None
        self.signals = PipelineSignals()
        self.camera_status = QLabel("Camera: inactive")
        self.face_status = QLabel("Face detection: not started")
        self.hand_status = QLabel("Hand detection: not started")
        self.gaze_status = QLabel("Gaze calibration: required")
        self.gesture_status = QLabel("Gesture configuration: not configured")
        self.account_status = QLabel("Associated account: not paired")
        self.server_status = QLabel("Server: connecting")
        self.control_status = QLabel("Mouse control: paused")
        self.message = QLabel()
        self.pairing_panel = PairingPanel(lifecycle.config.web_app_url)
        self.pairing_panel.error_occurred.connect(self.show_error)
        self.control_button = QPushButton("Enable mouse control")
        self.calibration_button = QPushButton("Calibrate gaze")
        self.settings_button = QPushButton("Local settings")
        self.update_status = QLabel("Updates: not checked")
        self.check_updates_button = QPushButton("Check for updates")
        self.download_update_button = QPushButton("Download and verify update")
        self.install_update_button = QPushButton("Install verified update")

        self.control_button.clicked.connect(self.toggle_control)
        self.calibration_button.clicked.connect(self.calibrate_gaze)
        self.settings_button.clicked.connect(self.open_local_settings)
        self.check_updates_button.clicked.connect(self.check_for_updates)
        self.download_update_button.clicked.connect(self.download_update)
        self.install_update_button.clicked.connect(self.install_update)
        self.signals.status_changed.connect(self.update_pipeline_status)
        self.signals.error_occurred.connect(self.show_error)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.addWidget(self.camera_status)
        layout.addWidget(self.face_status)
        layout.addWidget(self.hand_status)
        layout.addWidget(self.gaze_status)
        layout.addWidget(self.gesture_status)
        layout.addWidget(self.account_status)
        layout.addWidget(self.server_status)
        layout.addWidget(self.control_status)
        layout.addWidget(self.pairing_panel)
        layout.addWidget(self.calibration_button)
        layout.addWidget(self.control_button)
        layout.addWidget(self.settings_button)
        layout.addWidget(self.update_status)
        layout.addWidget(self.check_updates_button)
        layout.addWidget(self.download_update_button)
        layout.addWidget(self.install_update_button)
        layout.addWidget(self.message)
        self.setCentralWidget(content)
        self.setWindowTitle("Intentra")
        self.resize(520, 460)
        self.download_update_button.setEnabled(False)
        self.install_update_button.setEnabled(False)
        self._refresh_controls()
        self._initial_update_timer = QTimer(self)
        self._initial_update_timer.setSingleShot(True)
        self._initial_update_timer.timeout.connect(self._check_updates_automatically)
        self._initial_update_timer.start(5000)
        self._update_interval_timer = QTimer(self)
        self._update_interval_timer.setInterval(6 * 60 * 60 * 1000)
        self._update_interval_timer.timeout.connect(self._check_updates_automatically)
        self._update_interval_timer.start()

    def show_pairing(self, code: str, expires_at: str) -> None:
        self.pairing_panel.set_pairing(code, expires_at)
        self.resize(max(self.width(), 560), max(self.height(), 600))
        self.account_status.setText("Associated account: awaiting web pairing")
        self.server_status.setText("Server: connected; waiting for account approval")

    def show_ready(self, settings: UserSettings, status: str) -> None:
        self.settings = settings
        self.account_status.setText("Associated account: " + (settings.user_id or "paired"))
        self.pairing_panel.clear()
        self.server_status.setText(f"Server: {status.replace('_', ' ')}")
        self.gaze_status.setText(
            "Gaze calibration: complete" if settings.calibration_data else "Gaze calibration: required"
        )
        self._refresh_controls()

    def set_pipeline(self, pipeline: FramePipeline) -> None:
        self.pipeline = pipeline
        try:
            pipeline.start()
        except (OSError, RuntimeError) as exc:
            self.show_error(str(exc))
            return
        self._refresh_controls()

    def update_pipeline_status(self, status: dict) -> None:
        self.camera_status.setText(f"Camera: {status['camera']}")
        self.face_status.setText(f"Face detection: {status['face']}")
        self.hand_status.setText(f"Hand detection: {status['hand']}")
        self.gaze_status.setText(
            "Gaze calibration: complete" if status["gaze_calibrated"] else "Gaze calibration: required"
        )
        if status["gesture_enabled"]:
            self.gesture_status.setText("Gesture detection: configured and active")
        else:
            self.gesture_status.setText(
                f"Gesture detection: disabled ({status['gesture_message'] or 'not configured'})"
            )
        self.control_status.setText(
            "Mouse control: ACTIVE" if status["control_enabled"] else "Mouse control: paused"
        )
        self._refresh_controls()

    def show_error(self, message: str) -> None:
        self.message.setText(message)

    def toggle_control(self) -> None:
        if self.pipeline is None:
            self.show_error("The camera and detection pipeline are not available.")
            return
        enabled = not self.pipeline.control_enabled
        try:
            self.pipeline.set_control_enabled(enabled)
        except RuntimeError as exc:
            self.show_error(str(exc))

    def calibrate_gaze(self) -> None:
        if self.pipeline is None:
            self.show_error("The camera must be active before gaze calibration.")
            return
        self.pipeline.set_control_enabled(False)

        def save_calibration(data: dict):
            settings = self.lifecycle.save_calibration(data)
            self.pipeline.update_settings(settings)
            self.show_ready(settings, "synchronized")

        window = CalibrationWindow(
            self.pipeline.gaze_estimator,
            self.pipeline.recent_eye_features,
            save_calibration,
            self,
        )
        window.exec()
        self._refresh_controls()

    def open_local_settings(self) -> None:
        window = SettingsWindow(self.lifecycle.config, self.settings, self)
        window.exec()

    def update_settings(self, settings: UserSettings, status: str) -> None:
        self.settings = settings
        if self.pipeline:
            self.pipeline.update_settings(settings)
        self.show_ready(settings, status)

    def check_for_updates(self) -> None:
        self.message.clear()
        self._begin_update_check()

    def _check_updates_automatically(self) -> None:
        self._begin_update_check()

    def _begin_update_check(self) -> None:
        if any(
            worker is not None and worker.isRunning()
            for worker in (
                self._update_check_worker,
                self._update_download_worker,
                self._update_install_worker,
            )
        ):
            return
        self.download_update_button.setEnabled(False)
        self._pending_release = None
        self.install_update_button.setEnabled(self._verified_package is not None)
        self.check_updates_button.setEnabled(False)
        self.update_status.setText("Checking for updates...")
        worker = UpdateWorker(self.update_service.check_for_update)
        self._update_check_worker = worker
        _ACTIVE_UPDATE_WORKERS.add(worker)
        worker.succeeded.connect(self._on_update_check_succeeded)
        worker.failed.connect(self._on_update_check_failed)
        worker.finished.connect(self._on_update_worker_finished)
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(lambda worker=worker: _ACTIVE_UPDATE_WORKERS.discard(worker))
        worker.start()

    def _on_update_check_succeeded(self, result: object) -> None:
        self.check_updates_button.setEnabled(True)
        if not result["update_available"]:
            blocked_version = result.get("recovery_blocked_version")
            if blocked_version is not None:
                self.update_status.setText(
                    f"Update {blocked_version} failed startup validation; waiting for a newer release"
                )
            elif self._verified_package is None:
                self.update_status.setText("Updates: up to date")
            else:
                self.update_status.setText(
                    "No newer release found; a previously verified installer is ready"
                )
            return
        self._pending_release = result["latest"]
        latest_version = result["latest_version"]
        self.download_update_button.setEnabled(True)
        channel_label = "development" if self.update_service.release_channel == "test" else "stable"
        self.update_status.setText(f"{channel_label.title()} update available: {latest_version}")
        answer = QMessageBox.question(
            self,
            "Intentra update available",
            f"Intentra {latest_version} is available on the {channel_label} channel. "
            "Download and verify it now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.download_update()

    def _on_update_check_failed(self, error: str) -> None:
        self.check_updates_button.setEnabled(True)
        self._update_interval_timer.start()
        self.update_status.setText("Update check failed; the next automatic check is in 6 hours")
        self.show_error(f"Could not check for updates: {error}")

    def _on_update_worker_finished(self) -> None:
        worker = self.sender()
        if self._update_check_worker is worker:
            self._update_check_worker = None
        elif self._update_download_worker is worker:
            self._update_download_worker = None
        elif self._update_install_worker is worker:
            self._update_install_worker = None

    def download_update(self) -> None:
        if self._pending_release is None:
            self.show_error("Check for updates before downloading.")
            return
        if self._update_download_worker is not None and self._update_download_worker.isRunning():
            return
        release_envelope = self._pending_release
        self.download_update_button.setEnabled(False)
        self.check_updates_button.setEnabled(False)
        self.install_update_button.setEnabled(False)
        self.update_status.setText("Downloading and verifying the signed update...")
        worker = UpdateWorker(
            lambda: self.update_service.download_and_verify(release_envelope)
        )
        self._update_download_worker = worker
        _ACTIVE_UPDATE_WORKERS.add(worker)
        worker.succeeded.connect(self._on_update_download_succeeded)
        worker.failed.connect(self._on_update_download_failed)
        worker.finished.connect(self._on_update_worker_finished)
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(lambda worker=worker: _ACTIVE_UPDATE_WORKERS.discard(worker))
        worker.start()

    def _on_update_download_succeeded(self, package_path: object) -> None:
        if not isinstance(package_path, Path):
            self._on_update_download_failed("The verified package path is invalid")
            return
        self._verified_package = package_path
        self.check_updates_button.setEnabled(True)
        self.download_update_button.setEnabled(False)
        self.install_update_button.setEnabled(True)
        self.update_status.setText("Update package downloaded; signature, size, and SHA-256 verified")
        answer = QMessageBox.question(
            self,
            "Verified update ready",
            "The update passed signature and package verification. Install it now? "
            "Windows may request administrator approval for the existing installation location.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._launch_verified_installer()

    def _on_update_download_failed(self, error: str) -> None:
        self.check_updates_button.setEnabled(True)
        self.download_update_button.setEnabled(True)
        self.install_update_button.setEnabled(self._verified_package is not None)
        self.update_status.setText("Update download or verification failed")
        self.show_error(f"The update was not installed: {error}")

    def install_update(self) -> None:
        if self._verified_package is None:
            self.show_error("Download and verify the update before installing it.")
            return
        answer = QMessageBox.question(
            self,
            "Install Intentra update",
            "Install the verified update now? Windows may request administrator approval "
            "for the existing installation location.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._launch_verified_installer()

    def _launch_verified_installer(self) -> None:
        if self._verified_package is None:
            self.show_error("Download and verify the update before installing it.")
            return
        self.install_update_button.setEnabled(False)
        self.update_status.setText("Launching the verified Windows installer...")
        worker = UpdateWorker(lambda: self.update_service.install(self._verified_package))
        self._update_install_worker = worker
        _ACTIVE_UPDATE_WORKERS.add(worker)
        worker.succeeded.connect(self._on_update_install_succeeded)
        worker.failed.connect(self._on_update_install_failed)
        worker.finished.connect(self._on_update_worker_finished)
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(lambda worker=worker: _ACTIVE_UPDATE_WORKERS.discard(worker))
        worker.start()

    def _on_update_install_succeeded(self, _result: object) -> None:
        self.update_status.setText(
            "Verified installer launched; approve the Windows prompt to continue"
        )
        QTimer.singleShot(500, self.close)

    def _on_update_install_failed(self, error: str) -> None:
        self.install_update_button.setEnabled(True)
        self.update_status.setText("Verified installer could not be launched")
        self.show_error(f"The verified update could not be installed: {error}")

    def _refresh_controls(self) -> None:
        has_pipeline = self.pipeline is not None
        gaze_ready = self.pipeline.gaze_calibrated if self.pipeline else False
        self.calibration_button.setEnabled(has_pipeline)
        self.control_button.setEnabled(has_pipeline and gaze_ready)
        active = self.pipeline is not None and self.pipeline.control_enabled
        self.control_button.setText("Pause mouse control" if active else "Enable mouse control")

    def closeEvent(self, event):
        if self.pipeline:
            self.pipeline.stop()
        self.lifecycle.close()
        self.update_service.api_client.close()
        event.accept()
