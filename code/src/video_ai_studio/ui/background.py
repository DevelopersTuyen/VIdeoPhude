"""Background artwork painted behind the whole main window, status bar included.

The image covers the window (aspect ratio kept, centred crop) with a light dark overlay so
text stays readable. The scaled pixmap is cached per size, so repaints only blit it.
If the image is missing, a plain dark fill keeps the app usable.
"""

from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QWidget

from video_ai_studio.branding import BACKGROUND_PATH
from video_ai_studio.ui.theme import apply_theme

FALLBACK = QColor("#0b111b")
OVERLAY = QColor(4, 9, 20, 80)


class CoverBackground:
    def __init__(self, path: Path):
        self.source = QPixmap(str(path))
        self._scaled = QPixmap()
        self._size = QSize()

    def _cover(self, size: QSize) -> QPixmap:
        if self._size != size:
            self._size = QSize(size)
            self._scaled = self.source.scaled(
                size,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
        return self._scaled

    def paint(self, widget: QWidget) -> None:
        painter = QPainter(widget)
        rect = widget.rect()
        if self.source.isNull() or rect.isEmpty():
            painter.fillRect(rect, FALLBACK)
            return
        image = self._cover(rect.size())
        left = (image.width() - rect.width()) // 2
        top = (image.height() - rect.height()) // 2
        painter.drawPixmap(rect, image, QRect(left, top, rect.width(), rect.height()))
        painter.fillRect(rect, OVERLAY)


class BrandedDialog(QDialog):
    """Use the bundled artwork on product dialogs, including first-run activation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        apply_theme(QApplication.instance())
        self._background = CoverBackground(BACKGROUND_PATH)

    def paintEvent(self, event):
        self._background.paint(self)
        super().paintEvent(event)
