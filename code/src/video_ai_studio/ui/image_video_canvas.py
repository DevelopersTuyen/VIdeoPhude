"""Image layer placement preview, sharing export rectangle geometry."""

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from video_ai_studio.media.image_video import canvas_size, pixel_rect


class ImageVideoCanvas(QWidget):
    moved = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.project, self.images, self.scene, self.layer = None, {}, "", "scene"
        self.scene_rect = None
        self._grab = None
        self.setMinimumSize(220, 220)

    def placement(self):
        width, height = canvas_size(self.project)
        scale = min(self.width() / width, self.height() / height)
        origin = QPointF((self.width() - width * scale) / 2, (self.height() - height * scale) / 2)
        return width, height, scale, origin

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#08121f"))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.project is None:
            return
        width, height, scale, origin = self.placement()
        painter.translate(origin)
        painter.scale(scale, scale)
        background = self.images.get(self.project.background)
        if background is not None:
            factor = max(width / background.width(), height / background.height())
            sw, sh = width / factor, height / factor
            painter.drawImage(
                QRectF(0, 0, width, height),
                background,
                QRectF((background.width() - sw) / 2, (background.height() - sh) / 2, sw, sh),
            )
        for path, rect, fit in (
            (self.project.base, self.project.base_rect, self.project.base_fit),
            (self.scene, self.scene_rect or self.project.scene_rect, "contain"),
        ):
            image = self.images.get(path)
            if image is not None:
                x, y, w, h = pixel_rect(rect, width, height)
                if fit == "cover":
                    factor = max(w / image.width(), h / image.height())
                    sw, sh = w / factor, h / factor
                    painter.drawImage(
                        QRectF(x, y, w, h),
                        image,
                        QRectF((image.width() - sw) / 2, (image.height() - sh) / 2, sw, sh),
                    )
                else:
                    factor = min(w / image.width(), h / image.height())
                    iw, ih = image.width() * factor, image.height() * factor
                    painter.drawImage(QRectF(x + (w - iw) / 2, y + (h - ih) / 2, iw, ih), image)
        rect = self._rect()
        painter.setPen(QPen(QColor("#38bdf8"), 1.5 / max(0.01, scale), Qt.PenStyle.DashLine))
        painter.drawRect(QRectF(*pixel_rect(rect, width, height)))

    def _point(self, event):
        width, height, scale, origin = self.placement()
        point = (event.position() - origin) / scale
        return QPointF(point.x() * 100 / width, point.y() * 100 / height)

    def _rect(self):
        return (
            self.project.base_rect
            if self.layer == "base"
            else (self.scene_rect or self.project.scene_rect)
        )

    def mousePressEvent(self, event):
        if self.project is not None and event.button() == Qt.MouseButton.LeftButton:
            rect = self._rect()
            point = self._point(event)
            if QRectF(rect.x, rect.y, rect.width, rect.height).contains(point):
                self._grab = point - QPointF(rect.x, rect.y)
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self._grab is not None:
            rect = self._rect()
            point = self._point(event) - self._grab
            self.moved.emit(
                replace(
                    rect,
                    x=max(0, min(100 - rect.width, round(point.x()))),
                    y=max(0, min(100 - rect.height, round(point.y()))),
                )
            )

    def mouseReleaseEvent(self, event):
        self._grab = None
        self.unsetCursor()
