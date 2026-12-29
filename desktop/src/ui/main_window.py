from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import httpx
from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.lifecycle import ApplicationLifecycle
from services.update_service import UpdateService
from ui.calibration_window import CalibrationWindow
from ui.pairing_panel import PairingPanel
from ui.settings_window import SettingsWindow
from ui.theme import APP_STYLESHEET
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
        self._status_grid: QGridLayout | None = None
        self._system_card: QFrame | None = None
        self._setup_card: QFrame | None = None
        self._update_button_layout: QGridLayout | None = None
        self._update_buttons: tuple[QPushButton, ...] = ()
        self._compact_layout: bool | None = None
        self._update_check_worker: UpdateWorker | None = None
        self._update_download_worker: UpdateWorker | None = None
        self._update_install_worker: UpdateWorker | None = None
        self.signals = PipelineSignals()

        self.camera_status = self._badge("Inactive", "neutral")
        self.face_status = self._badge("Not started", "neutral")
        self.hand_status = self._badge("Not started", "neutral")
        self.gaze_status = self._badge("Required", "warning")
        self.gesture_status = self._badge("Not configured", "warning")
        self.account_status = self._badge("Not paired", "neutral")
        self.server_status = self._badge("Connecting", "warning")
        self.control_status = QLabel("Mouse control is paused")
        self.control_status.setObjectName("controlDescription")
        self.message = QLabel()
        self.message.setObjectName("messageBanner")
        self.message.setWordWrap(True)
        self.message.setAccessibleName("Application error message")
        self.message.hide()
        self.pairing_panel = PairingPanel(lifecycle.config.web_app_url)
        self.pairing_panel.error_occurred.connect(self.show_error)
        self.control_button = QPushButton("Enable mouse control")
        self.control_button.setObjectName("controlButton")
        self.calibration_button = QPushButton("Calibrate gaze")
        self.calibration_button.setObjectName("primaryButton")
        self.camera_button = QPushButton("Start camera")
        self.camera_button.setObjectName("primaryButton")
        self.settings_button = QPushButton("Local settings")
        self.update_status = self._badge("Not checked", "neutral")
        self.check_updates_button = QPushButton("Check for updates")
        self.download_update_button = QPushButton("Download and verify")
        self.install_update_button = QPushButton("Install verified update")

        self.control_button.clicked.connect(self.toggle_control)
        self.calibration_button.clicked.connect(self.calibrate_gaze)
        self.camera_button.clicked.connect(self.toggle_camera)
        self.settings_button.clicked.connect(self.open_local_settings)
        self.check_updates_button.clicked.connect(self.check_for_updates)
        self.download_update_button.clicked.connect(self.download_update)
        self.install_update_button.clicked.connect(self.install_update)
        self.signals.status_changed.connect(self.update_pipeline_status)
        self.signals.error_occurred.connect(self.show_error)

        self.setObjectName("appWindow")
        self.setStyleSheet(APP_STYLESHEET)
        self.setWindowTitle("Intentra")
        self.setMinimumSize(720, 650)
        self.resize(960, 780)
        self.setCentralWidget(self._build_content())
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

    def _build_content(self) -> QScrollArea:
        page = QWidget()
        page.setObjectName("pageContent")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 24, 30, 30)
        layout.setSpacing(20)

        header = QHBoxLayout()
        header.setSpacing(13)
        brand_mark = QLabel("I")
        brand_mark.setObjectName("brandMark")
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_mark.setFixedSize(42, 42)
        header.addWidget(brand_mark)

        title_block = QVBoxLayout()
        title_block.setSpacing(1)
        title = QLabel("Intentra")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Hands-free computer control")
        subtitle.setObjectName("pageSubtitle")
        subtitle.setWordWrap(True)
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block)
        header.addStretch(1)
        self.settings_button.setAccessibleName("Open local settings")
        header.addWidget(self.settings_button)
        header.addWidget(self.server_status)
        layout.addLayout(header)

        layout.addWidget(self.message)
        self.pairing_card = self._card("Pair this desktop", "Connect this device to your Intentra account")
        pairing_layout = self.pairing_card.layout()
        pairing_layout.addWidget(self.pairing_panel)
        self.pairing_card.hide()
        layout.addWidget(self.pairing_card)

        control_card = QFrame()
        control_card.setObjectName("controlCard")
        control_layout = QHBoxLayout(control_card)
        control_layout.setContentsMargins(22, 18, 22, 18)
        control_layout.setSpacing(16)
        control_text = QVBoxLayout()
        control_text.setSpacing(5)
        control_title = QLabel("Mouse control")
        control_title.setObjectName("controlTitle")
        self.control_status.setStyleSheet("color: #c4cfdf;")
        control_text.addWidget(control_title)
        control_text.addWidget(self.control_status)
        control_layout.addLayout(control_text, 1)
        self.control_button.setMinimumWidth(190)
        self.control_button.setMinimumHeight(44)
        control_layout.addWidget(self.control_button)
        layout.addWidget(control_card)

        self._status_grid = QGridLayout()
        self._status_grid.setHorizontalSpacing(16)
        self._status_grid.setVerticalSpacing(16)
        self._system_card = self._status_card(
            "Live system",
            "Camera and tracking availability",
            [
                ("Camera", "Video input from this device", self.camera_status),
                ("Face tracking", "Face and eye landmarks", self.face_status),
                ("Hand tracking", "Gesture input detection", self.hand_status),
            ],
        )
        self._setup_card = self._status_card(
            "Setup and account",
            "Readiness for hands-free control",
            [
                ("Gaze calibration", "Personal cursor alignment", self.gaze_status),
                ("Gesture setup", "Gesture controls availability", self.gesture_status),
                ("Account", "Linked Intentra profile", self.account_status),
            ],
        )
        layout.addLayout(self._status_grid)

        action_row = QHBoxLayout()
        action_row.addWidget(self.calibration_button)
        action_row.addWidget(self.camera_button)
        action_row.addStretch(1)
        layout.addLayout(action_row)

        updates_card = self._card("Software updates", "Check, verify, and install a signed release")
        updates_layout = updates_card.layout()
        update_row = QHBoxLayout()
        update_row.addWidget(QLabel("Status"))
        update_row.addWidget(self.update_status)
        update_row.addStretch(1)
        updates_layout.addLayout(update_row)
        self._update_button_layout = QGridLayout()
        self._update_button_layout.setHorizontalSpacing(9)
        self._update_button_layout.setVerticalSpacing(9)
        self._update_buttons = (
            self.check_updates_button,
            self.download_update_button,
            self.install_update_button,
        )
        for column, button in enumerate(self._update_buttons):
            self._update_button_layout.addWidget(button, 0, column)
        updates_layout.addLayout(self._update_button_layout)
        layout.addWidget(updates_card)
        layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        self._apply_responsive_layout(self.width())
        return scroll

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_responsive_layout(event.size().width())

    def _apply_responsive_layout(self, width: int) -> None:
        if (
            self._status_grid is None
            or self._system_card is None
            or self._setup_card is None
            or self._update_button_layout is None
        ):
            return
        compact = width < 900
        if compact == self._compact_layout:
            return
        self._compact_layout = compact

        self._status_grid.removeWidget(self._system_card)
        self._status_grid.removeWidget(self._setup_card)
        if compact:
            self._status_grid.addWidget(self._system_card, 0, 0)
            self._status_grid.addWidget(self._setup_card, 1, 0)
            self._status_grid.setColumnStretch(1, 0)
            self._status_grid.setRowStretch(0, 0)
            self._status_grid.setRowStretch(1, 0)
        else:
            self._status_grid.addWidget(self._system_card, 0, 0)
            self._status_grid.addWidget(self._setup_card, 0, 1)
            self._status_grid.setColumnStretch(1, 1)
        self._status_grid.setColumnStretch(0, 1)

        for button in self._update_buttons:
            self._update_button_layout.removeWidget(button)
        if compact:
            for row, button in enumerate(self._update_buttons):
                self._update_button_layout.addWidget(button, row, 0)
        else:
            for column, button in enumerate(self._update_buttons):
                self._update_button_layout.addWidget(button, 0, column)

    @staticmethod
    def _badge(text: str, tone: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("statusBadge")
        label.setProperty("tone", tone)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        return label

    @staticmethod
    def _set_badge(label: QLabel, text: str, tone: str) -> None:
        label.setText(text)
        if label.property("tone") != tone:
            label.setProperty("tone", tone)
            label.style().unpolish(label)
            label.style().polish(label)

    @staticmethod
    def _card(title: str, subtitle: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 17, 18, 18)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        description = QLabel(subtitle)
        description.setObjectName("rowCaption")
        description.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(description)
        return card

    def _status_card(self, title: str, subtitle: str, rows: list[tuple[str, str, QLabel]]) -> QFrame:
        card = self._card(title, subtitle)
        layout = card.layout()
        for name, description, badge in rows:
            row = QHBoxLayout()
            row.setSpacing(10)
            text = QVBoxLayout()
            text.setSpacing(2)
            label = QLabel(name)
            label.setObjectName("rowTitle")
            caption = QLabel(description)
            caption.setObjectName("rowCaption")
            caption.setWordWrap(True)
            text.addWidget(label)
            text.addWidget(caption)
            row.addLayout(text, 1)
            row.addWidget(badge)
            layout.addLayout(row)
        return card

    def show_pairing(self, code: str, expires_at: str) -> None:
        self.pairing_panel.set_pairing(code, expires_at)
        self.pairing_card.show()
        self._set_badge(self.account_status, "Awaiting approval", "warning")
        self._set_badge(self.server_status, "Connected", "positive")
        self.server_status.setToolTip("Connected; waiting for account approval")

    def show_ready(self, settings: UserSettings, status: str) -> None:
        self.settings = settings
        self.pairing_card.hide()
        self.pairing_panel.clear()
        self._set_badge(self.account_status, "Paired", "positive")
        self.account_status.setToolTip(settings.user_id or "Paired desktop account")
        offline = status == "offline_cached"
        self._set_badge(
            self.server_status,
            "Offline cache" if offline else "Connected",
            "warning" if offline else "positive",
        )
        self.server_status.setToolTip(status.replace("_", " ").title())
        self._set_badge(
            self.gaze_status,
            "Complete" if settings.calibration_data else "Required",
            "positive" if settings.calibration_data else "warning",
        )
        self._refresh_controls()

    def set_pipeline(self, pipeline: FramePipeline) -> None:
        self.pipeline = pipeline
        answer = QMessageBox.question(
            self,
            "Allow camera access",
            "Intentra will use this computer's camera to detect your gaze and hand gestures. "
            "Start camera capture now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self._set_badge(self.camera_status, "Permission denied", "warning")
            self.control_status.setText("Camera is stopped; permission was not granted")
            self._refresh_controls()
            return
        try:
            pipeline.start()
        except (OSError, RuntimeError) as exc:
            self.show_error(str(exc))
            return
        self._refresh_controls()

    def toggle_camera(self) -> None:
        if self.pipeline is None:
            self.show_error("The camera pipeline is not available.")
            return
        if self.pipeline.camera_running:
            try:
                self.pipeline.stop_camera()
                self.control_status.setText("Camera stopped")
                self._refresh_controls()
            except (OSError, RuntimeError, TimeoutError) as exc:
                self.show_error(str(exc))
            return

        answer = QMessageBox.question(
            self,
            "Allow camera access",
            "Intentra will use this computer's camera to detect gaze and hand gestures.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self.control_status.setText("Camera remains stopped")
            self._refresh_controls()
            return
        try:
            self.pipeline.start()
        except (OSError, RuntimeError) as exc:
            self.show_error(str(exc))
        self._refresh_controls()

    def update_pipeline_status(self, status: dict) -> None:
        self._set_badge(
            self.camera_status,
            status["camera"].replace("_", " ").title(),
            "positive" if status["camera"] == "active" else "neutral",
        )
        for label, key in ((self.face_status, "face"), (self.hand_status, "hand")):
            value = status[key]
            self._set_badge(
                label,
                value.replace("_", " ").title(),
                "positive" if value == "detected" else "warning" if value == "not detected" else "neutral",
            )
        self._set_badge(
            self.gaze_status,
            "Complete" if status["gaze_calibrated"] else "Required",
            "positive" if status["gaze_calibrated"] else "warning",
        )
        if status["gesture_enabled"]:
            self._set_badge(self.gesture_status, "Configured", "positive")
            self.gesture_status.setToolTip("")
        else:
            self._set_badge(self.gesture_status, "Not configured", "warning")
            if status["gesture_message"]:
                self.gesture_status.setToolTip(status["gesture_message"])
        active = status["control_enabled"]
        notice = status.get("control_notice")
        self.control_status.setText(
            notice or ("Mouse control is active" if active else "Mouse control is paused")
        )
        self.control_status.setWordWrap(bool(notice))
        self._refresh_controls()

    def show_error(self, message: str) -> None:
        self.message.setText(message)
        self.message.show()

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

        saved = self.settings.calibration_data if self.settings else {}
        if saved:
            import pyautogui

            width, height = pyautogui.size()
            saved_width = saved.get("screen_width")
            saved_height = saved.get("screen_height")
            compatible = (
                saved_width is None
                or saved_height is None
                or (int(saved_width) == width and int(saved_height) == height)
            )
            if compatible:
                choice = QMessageBox.question(
                    self,
                    "Reuse gaze calibration",
                    "A saved calibration is available. Reuse it or perform a new calibration?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if choice == QMessageBox.StandardButton.Yes:
                    try:
                        self.pipeline.gaze_estimator.load(saved)
                        self.show_ready(self.settings, "calibration_reused")
                    except ValueError as exc:
                        self.show_error(str(exc))
                    self._refresh_controls()
                    return
            else:
                choice = QMessageBox.question(
                    self,
                    "Calibration screen changed",
                    "The saved calibration was created for a different resolution. "
                    "Reuse it anyway or perform a new calibration?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if choice == QMessageBox.StandardButton.Yes:
                    try:
                        self.pipeline.gaze_estimator.load(saved)
                        self.show_ready(self.settings, "calibration_reused")
                    except ValueError as exc:
                        self.show_error(str(exc))
                    self._refresh_controls()
                    return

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
        self.message.hide()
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
        self._set_badge(self.update_status, "Checking for updates...", "neutral")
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
        if not isinstance(result, dict):
            self._on_update_check_failed("The update check returned an invalid response")
            return
        if not result["update_available"]:
            blocked_version = result.get("recovery_blocked_version")
            if blocked_version is not None:
                self._set_badge(
                    self.update_status,
                    f"Update {blocked_version} failed startup validation; waiting for a newer release",
                    "warning",
                )
            elif self._verified_package is None:
                self._set_badge(self.update_status, "Up to date", "positive")
            else:
                self._set_badge(self.update_status, "Verified installer is ready", "positive")
            return
        self._pending_release = result["latest"]
        latest_version = result["latest_version"]
        self.download_update_button.setEnabled(True)
        channel_label = "development" if self.update_service.release_channel == "test" else "stable"
        self._set_badge(
            self.update_status,
            f"{channel_label.title()} update available: {latest_version}",
            "accent",
        )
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
        self._set_badge(self.update_status, "Update check failed", "negative")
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
        self._set_badge(self.update_status, "Downloading and verifying update...", "neutral")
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
        self._set_badge(self.update_status, "Package verified", "positive")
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
        self._set_badge(self.update_status, "Update verification failed", "negative")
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
        self._set_badge(self.update_status, "Launching installer...", "neutral")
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
        self._set_badge(self.update_status, "Installer launched", "positive")
        self.update_status.setToolTip("Approve the Windows prompt to continue.")
        QTimer.singleShot(500, self.close)

    def _on_update_install_failed(self, error: str) -> None:
        self.install_update_button.setEnabled(True)
        self._set_badge(self.update_status, "Install failed", "negative")
        self.show_error(f"The verified update could not be installed: {error}")

    def _refresh_controls(self) -> None:
        has_pipeline = self.pipeline is not None
        gaze_ready = self.pipeline.gaze_calibrated if self.pipeline else False
        self.calibration_button.setEnabled(has_pipeline)
        self.control_button.setEnabled(has_pipeline and gaze_ready)
        camera_running = self.pipeline.camera_running if self.pipeline else False
        self.camera_button.setEnabled(has_pipeline)
        self.camera_button.setText("Stop camera" if camera_running else "Start camera")
        active = self.pipeline is not None and self.pipeline.control_enabled
        self.control_button.setText("Pause mouse control" if active else "Enable mouse control")

    def closeEvent(self, event):
        if self.pipeline:
            self.pipeline.stop()
        self.lifecycle.close()
        self.update_service.api_client.close()
        event.accept()
