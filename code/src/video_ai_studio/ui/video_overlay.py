"""Editable static cover/text, with local-frame preview and draggable positioning."""

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import ClipOptions, VideoOverlay, WorkflowError, check_cancel
from video_ai_studio.media.video_overlay import overlay_font, overlay_geometry
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.worker import Worker


def paint_overlay(painter, overlay, width, height):
    if not overlay.enabled:
        return
    geometry = overlay_geometry(overlay, width, height)
    color = QColor(overlay.background_color)
    color.setAlphaF(overlay.background_opacity / 100)
    painter.fillRect(QRectF(geometry.left, geometry.top, geometry.width, geometry.height), color)
    font = QFont(overlay_font(overlay.text)[0])
    font.setPixelSize(geometry.font_size)
    painter.setFont(font)
    painter.setPen(QColor(overlay.text_color))
    painter.drawText(
        QRectF(geometry.left, geometry.top, geometry.width, geometry.height),
        Qt.AlignmentFlag.AlignCenter,
        "\n".join(geometry.lines),
    )


class OverlayPreview(QWidget):
    moved = Signal(int, int)

    def __init__(self, overlay, parent=None):
        super().__init__(parent)
        self.overlay, self.image = overlay, QImage()
        self._drag = None
        self.setMinimumHeight(220)

    def dimensions(self):
        return (self.image.width(), self.image.height()) if not self.image.isNull() else (720, 960)

    def mapping(self):
        width, height = self.dimensions()
        scale = min(self.width() / width, self.height() / height)
        return scale, QPointF(
            (self.width() - width * scale) / 2, (self.height() - height * scale) / 2
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#08121f"))
        width, height = self.dimensions()
        scale, origin = self.mapping()
        painter.translate(origin)
        painter.scale(scale, scale)
        if self.image.isNull():
            painter.fillRect(QRectF(0, 0, width, height), QColor("#264463"))
        else:
            painter.drawImage(QRectF(0, 0, width, height), self.image)
        try:
            paint_overlay(painter, self.overlay, width, height)
        except WorkflowError:
            return
        if self.overlay.enabled:
            painter.setPen(QPen(QColor("#38bdf8"), 1.5 / max(scale, 0.01), Qt.PenStyle.DashLine))
            painter.drawRect(
                QRectF(
                    width * self.overlay.left_percent / 100,
                    height * self.overlay.top_percent / 100,
                    width * self.overlay.width_percent / 100,
                    height * self.overlay.height_percent / 100,
                )
            )

    def mousePressEvent(self, event):
        scale, origin = self.mapping()
        width, height = self.dimensions()
        point = (event.position() - origin) / max(scale, 0.01)
        box = QRectF(
            width * self.overlay.left_percent / 100,
            height * self.overlay.top_percent / 100,
            width * self.overlay.width_percent / 100,
            height * self.overlay.height_percent / 100,
        )
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.overlay.enabled
            and box.contains(point)
        ):
            self._drag = point - box.topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is None:
            return super().mouseMoveEvent(event)
        scale, origin = self.mapping()
        width, height = self.dimensions()
        point = (event.position() - origin) / max(scale, 0.01) - self._drag
        self.moved.emit(
            max(0, min(100 - self.overlay.width_percent, round(point.x() * 100 / width))),
            max(0, min(100 - self.overlay.height_percent, round(point.y() * 100 / height))),
        )
        event.accept()

    def mouseReleaseEvent(self, event):
        self._drag = None
        self.unsetCursor()
        super().mouseReleaseEvent(event)


class VideoOverlayDialog(BrandedDialog):
    def __init__(self, overlay, text, video=None, parent=None, *, clip=None):
        super().__init__(parent)
        self.text, self.saved = text, None
        self._worker = self._thread = None
        self._closing = self._updating = False
        self._bindings = []
        self.resize(780, 780)
        layout = QVBoxLayout(self)
        hint = QLabel()
        hint.setWordWrap(True)
        self._bindings.append((hint.setText, "cover.hint"))
        layout.addWidget(hint)
        self.preview = OverlayPreview(overlay)
        self.preview.moved.connect(self._moved)
        layout.addWidget(self.preview, 1)
        controls = QWidget()
        controls.setProperty("artworkSurface", True)
        form = QFormLayout(controls)
        self.enabled = QCheckBox()
        self.enabled.setChecked(overlay.enabled)
        self._bindings.append((self.enabled.setText, "cover.enabled"))
        form.addRow(self.enabled)
        self.content = QPlainTextEdit(overlay.text)
        self.content.setMaximumHeight(75)
        label = QLabel()
        self._bindings.append((label.setText, "cover.text"))
        form.addRow(label, self.content)
        self._spins = {}
        for field, maximum in (
            ("left_percent", 99),
            ("top_percent", 99),
            ("width_percent", 100),
            ("height_percent", 100),
            ("background_opacity", 100),
            ("font_scale", 200),
        ):
            label, control = QLabel(), QSpinBox()
            control.setRange(
                50
                if field == "font_scale"
                else 1
                if field in {"width_percent", "height_percent"}
                else 0,
                maximum,
            )
            control.setValue(getattr(overlay, field))
            control.setSuffix(" %")
            control.valueChanged.connect(self._update)
            self._spins[field] = control
            self._bindings.append((label.setText, "cover." + field))
            form.addRow(label, control)
        self._colors = {
            "background_color": overlay.background_color,
            "text_color": overlay.text_color,
        }
        self._color_buttons = {}
        for field in self._colors:
            label, button = QLabel(), QPushButton()
            self._bindings.append((label.setText, "cover." + field))
            button.clicked.connect(lambda checked=False, field=field: self._choose_color(field))
            self._color_buttons[field] = button
            form.addRow(label, button)
        scroll = QScrollArea()
        scroll.setProperty("artworkSurface", True)
        scroll.viewport().setProperty("artworkSurface", True)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(controls)
        layout.addWidget(scroll, 1)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #fca5a5;")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        self.apply = buttons.addButton("", QDialogButtonBox.ButtonRole.AcceptRole)
        close = buttons.addButton("", QDialogButtonBox.ButtonRole.RejectRole)
        self._bindings.extend(
            ((self.apply.setText, "voice.apply"), (close.setText, "settings.cancel"))
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.content.textChanged.connect(self._update)
        self.enabled.toggled.connect(self._update)
        self.retranslate()
        self._update()
        if video is not None:
            framing = clip or ClipOptions()

            def decode(report, cancel):
                import av

                from video_ai_studio.media.caption_cover import framed_image
                from video_ai_studio.media.clips import frame_size

                with av.open(
                    str(video), options={"protocol_whitelist": "file,pipe,crypto"}
                ) as media:
                    if framing.start:
                        media.seek(round(framing.start * av.time_base), backward=True)
                    for frame in media.decode(video=0):
                        check_cancel(cancel)
                        if frame.time is not None and frame.time < framing.start:
                            continue
                        width, height = frame_size(framing) or (
                            frame.width // 2 * 2,
                            frame.height // 2 * 2,
                        )
                        image = framed_image(frame.to_image(), width, height, framing)
                        return width, height, image.tobytes()
                raise WorkflowError("cover.preview_failed")

            self._thread = QThread(self)
            self._worker = Worker("overlay-frame", 0, decode)
            self._worker.moveToThread(self._thread)
            self._thread.started.connect(self._worker.run)
            self._worker.succeeded.connect(self._frame_ready)
            self._worker.failed.connect(
                lambda *_: self.error.setText(self.text("cover.preview_failed"))
            )
            self._worker.finished.connect(self._thread.quit)
            self._worker.finished.connect(self._worker.deleteLater)
            self._thread.finished.connect(self._finished)
            self._thread.finished.connect(self._thread.deleteLater)
            self._thread.start()

    def retranslate(self):
        self.setWindowTitle(self.text("cover.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        self.content.setPlaceholderText(self.text("cover.placeholder"))
        self._update()

    def _options(self):
        return VideoOverlay(
            enabled=self.enabled.isChecked(),
            text=self.content.toPlainText(),
            **{key: control.value() for key, control in self._spins.items()},
            **self._colors,
        )

    def _update(self, *_):
        if self._updating or not hasattr(self, "error"):
            return
        self._updating = True
        self._spins["left_percent"].setMaximum(100 - self._spins["width_percent"].value())
        self._spins["top_percent"].setMaximum(100 - self._spins["height_percent"].value())
        overlay = self._options()
        valid = True
        try:
            overlay.validate()
            if overlay.enabled:
                overlay_geometry(overlay, *self.preview.dimensions())
            self.error.clear()
        except WorkflowError as error:
            self.error.setText(self.text(error.key))
            valid = False
        self.apply.setEnabled(valid)
        self.preview.overlay = overlay
        for field, button in self._color_buttons.items():
            color = self._colors[field]
            button.setText(color)
            foreground = "black" if QColor(color).lightness() > 140 else "white"
            button.setStyleSheet(f"background: {color}; color: {foreground}; padding: 6px;")
        self.preview.update()
        self._updating = False

    def _choose_color(self, field):
        chosen = QColorDialog.getColor(
            QColor(self._colors[field]), self, self.text("appearance.choose_color")
        )
        if chosen.isValid():
            self._colors[field] = chosen.name()
            self._update()

    def _moved(self, x, y):
        self._spins["left_percent"].setValue(x)
        self._spins["top_percent"].setValue(y)

    def _frame_ready(self, kind, token, value):
        width, height, pixels = value
        self.preview.image = QImage(
            pixels, width, height, width * 3, QImage.Format.Format_RGB888
        ).copy()
        self._update()

    def _save(self):
        if not self.apply.isEnabled():
            return
        self.saved = replace(self._options())
        self._closing = True
        if self._worker:
            self._worker.cancel.set()
        else:
            self.accept()

    def _finished(self):
        self._worker = self._thread = None
        if self._closing:
            self.accept() if self.saved else super().reject()

    def reject(self):
        self._closing = True
        if self._worker:
            self._worker.cancel.set()
        else:
            super().reject()

    def closeEvent(self, event):
        if self._worker:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)
