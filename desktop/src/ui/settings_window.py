from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from app.configuration import DesktopConfig
from ui.theme import APP_STYLESHEET
from user.user_settings import UserSettings


class SettingsWindow(QDialog):
    def __init__(
        self,
        config: DesktopConfig,
        settings: UserSettings | None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Local settings · Intentra")
        self.setMinimumWidth(520)
        self.setStyleSheet(APP_STYLESHEET)

        form = QFormLayout()
        form.setHorizontalSpacing(28)
        form.setVerticalSpacing(15)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self._add_value(form, "Camera device", str(config.camera_index))
        self._add_value(form, "Backend", config.server_base_url)
        self._add_value(
            form,
            "Associated account",
            settings.user_id if settings and settings.user_id else "Not paired",
        )
        self._add_value(
            form,
            "Gaze calibration",
            "Complete" if settings and settings.calibration_data else "Required",
        )
        self._add_value(form, "Cursor smoothing", self._number(settings.smoothing) if settings else "Unavailable")
        self._add_value(form, "Cursor sensitivity", self._number(settings.sensitivity) if settings else "Unavailable")
        self._add_value(
            form,
            "Gesture configuration",
            "Configured" if settings and settings.pinch_threshold > 0 else "Not configured",
        )
        self._add_value(
            form,
            "Settings version",
            str(settings.version) if settings else "Unavailable",
        )

        settings_card = QFrame()
        settings_card.setObjectName("card")
        card_layout = QVBoxLayout(settings_card)
        card_layout.setContentsMargins(22, 20, 22, 22)
        heading = QLabel("This device")
        heading.setObjectName("sectionTitle")
        description = QLabel("Current desktop configuration and synced account values")
        description.setObjectName("rowCaption")
        card_layout.addWidget(heading)
        card_layout.addWidget(description)
        card_layout.addSpacing(8)
        card_layout.addLayout(form)

        explanation = QLabel(
            "Account and gesture settings are managed in the Intentra web app. "
            "Pause control or start gaze calibration from the main window."
        )
        explanation.setObjectName("rowCaption")
        explanation.setWordWrap(True)
        close_button = QPushButton("Close")
        close_button.setObjectName("primaryButton")
        close_button.clicked.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(18)
        layout.addWidget(settings_card)
        layout.addWidget(explanation)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    @staticmethod
    def _add_value(form: QFormLayout, name: str, value: str) -> None:
        key = QLabel(name)
        key.setObjectName("formKey")
        key.setWordWrap(True)
        label = QLabel(value)
        label.setObjectName("formValue")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow(key, label)

    @staticmethod
    def _number(value: float) -> str:
        return f"{value:g}"
