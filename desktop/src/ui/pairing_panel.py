from __future__ import annotations

import math
from datetime import datetime, timezone

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget


class PairingPanel(QWidget):
    error_occurred = Signal(str)

    def __init__(self, web_app_url: str):
        super().__init__()
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        base_url = QUrl(web_app_url)
        if (
            not base_url.isValid()
            or base_url.scheme().lower() != "https"
            or not base_url.host()
            or base_url.host().lower() in {"localhost", "127.0.0.1", "::1"}
        ):
            raise ValueError("Intentra web app URL must be a public HTTPS URL")
        self._devices_url = base_url.resolved(QUrl("/devices"))
        self._pairing_code: str | None = None
        self._expires_at: datetime | None = None

        self.title = QLabel("חיבור המחשב לחשבון שלך")
        title_font = self.title.font()
        title_font.setPointSize(16)
        title_font.setBold(True)
        self.title.setFont(title_font)
        self.explanation = QLabel("היכנסו לאתר Intentra והזינו את קוד הצימוד")
        self.explanation.setWordWrap(True)
        self.code_label = QLabel()
        code_font = self.code_label.font()
        code_font.setPointSize(28)
        code_font.setBold(True)
        self.code_label.setFont(code_font)
        self.code_label.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.copy_button = QPushButton("העתקת הקוד")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_code)
        self.copy_confirmation = QLabel()
        self.expiration_label = QLabel()

        self.website_link = QPushButton(self._devices_url.toString())
        self.website_link.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.website_link.setFlat(True)
        self.website_link.setCursor(Qt.CursorShape.PointingHandCursor)
        self.website_link.setStyleSheet(
            "QPushButton { color: #1769aa; text-decoration: underline; border: none; }"
        )
        self.website_link.clicked.connect(self.open_website)

        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.explanation)
        layout.addWidget(self.code_label)
        layout.addWidget(self.copy_button)
        layout.addWidget(self.copy_confirmation)
        layout.addWidget(self.expiration_label)
        layout.addWidget(self.website_link)

        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._update_countdown)
        self.hide()

    def set_pairing(self, code: str, expires_at: str) -> None:
        if not code:
            raise ValueError("Pairing code cannot be empty")
        if code != self._pairing_code:
            self.copy_confirmation.clear()
        self._pairing_code = code
        self.code_label.setText(code)
        self.copy_button.setEnabled(True)
        try:
            expiration = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if expiration.tzinfo is None:
                expiration = expiration.replace(tzinfo=timezone.utc)
            self._expires_at = expiration.astimezone(timezone.utc)
        except (AttributeError, TypeError, ValueError):
            self._expires_at = None
            self.expiration_label.setText("לא ניתן לאמת את תוקף הקוד")
            self._countdown_timer.stop()
        else:
            self._countdown_timer.start()
            self._update_countdown()
        self.show()

    def copy_code(self) -> None:
        if self._pairing_code is None:
            return
        QApplication.clipboard().setText(self._pairing_code)
        self.copy_confirmation.setText("הקוד הועתק בהצלחה")

    def open_website(self) -> None:
        if not QDesktopServices.openUrl(self._devices_url):
            self.error_occurred.emit("לא ניתן לפתוח את אתר Intentra בדפדפן.")

    def clear(self) -> None:
        self._countdown_timer.stop()
        self._pairing_code = None
        self._expires_at = None
        self.code_label.clear()
        self.copy_confirmation.clear()
        self.expiration_label.clear()
        self.copy_button.setEnabled(False)
        self.hide()

    def _update_countdown(self) -> None:
        if self._expires_at is None:
            self._countdown_timer.stop()
            return
        remaining = max(
            0,
            math.ceil((self._expires_at - datetime.now(timezone.utc)).total_seconds()),
        )
        if remaining == 0:
            self.expiration_label.setText("תוקף הקוד פג; ממתינים לקוד חדש מהשרת")
            self._countdown_timer.stop()
            return
        minutes, seconds = divmod(remaining, 60)
        self.expiration_label.setText(f"הקוד בתוקף עוד: {minutes:02d}:{seconds:02d}")
