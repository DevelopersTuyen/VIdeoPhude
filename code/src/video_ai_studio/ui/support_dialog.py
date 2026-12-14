"""Local contact QR, available before activation and without network access."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialogButtonBox, QLabel, QVBoxLayout

from video_ai_studio.branding import APP_NAME, application_icon, support_qr_path
from video_ai_studio.ui.background import BrandedDialog


class SupportDialog(BrandedDialog):
    def __init__(self, text, parent=None, *, registration=False):
        super().__init__(parent)
        self.text = text
        self.registration = registration
        self.setWindowIcon(application_icon())
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setStyleSheet("""
            QDialog { background: #0b1220; }
            QLabel { color: #e2e8f0; background: transparent; }
            QLabel#supportTitle { font-size: 20px; font-weight: bold; color: #38bdf8; }
            QLabel#supportQr { background: white; border: 10px solid white; border-radius: 8px; }
            QPushButton { background: #0284c7; color: white; padding: 9px 16px; border: 0; border-radius: 5px; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        self.heading = QLabel()
        self.heading.setObjectName("supportTitle")
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.qr = QLabel()
        self.qr.setObjectName("supportQr")
        self.qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.missing = QLabel()
        self.missing.setWordWrap(True)
        self.contact = QLabel("Tuyến • Zalo: 035.303.1101")
        self.contact.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for label in (self.heading, self.hint, self.qr, self.missing, self.contact):
            label.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(label)
        buttons = QDialogButtonBox()
        self.close_button = buttons.addButton("", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        # Keep the original QR and its quiet zone; never crop or regenerate it.
        original = QPixmap(str(support_qr_path()))
        self.has_qr = not original.isNull()
        if self.has_qr:
            screen = self.screen().availableGeometry()
            height = min(520, max(180, screen.height() - 300))
            self.qr.setPixmap(
                original.scaled(
                    min(430, max(180, screen.width() - 100)),
                    height,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        self.qr.setVisible(self.has_qr)
        self.missing.setVisible(not self.has_qr)
        self.setMinimumWidth(360)
        self.retranslate()

    def retranslate(self):
        title = self.text("support.register" if self.registration else "support.title")
        self.setWindowTitle(APP_NAME + " • " + title)
        self.heading.setText(title)
        self.hint.setText(
            self.text("support.register_hint" if self.registration else "support.hint")
        )
        self.qr.setAccessibleName(self.text("support.qr_description"))
        self.missing.setText(self.text("support.missing"))
        self.close_button.setText(self.text("settings.cancel"))
