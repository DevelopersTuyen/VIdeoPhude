"""Trim times and framing preview; original media is decoded only on a worker."""

from dataclasses import replace

from PySide6.QtCore import QRectF, Qt, QThread
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QLabel,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import ClipOptions, WorkflowError, check_cancel
from video_ai_studio.media.clips import clip_range, frame_size
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.worker import Worker


class ClipPreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.image = QImage()
        self.options = ClipOptions()
        self.setMinimumHeight(170)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#08121f"))
        width, height = (
            (self.image.width(), self.image.height()) if not self.image.isNull() else (640, 360)
        )
        target_w, target_h = frame_size(self.options) or (width, height)
        scale = min(self.width() / target_w, self.height() / target_h)
        target = QRectF(
            (self.width() - target_w * scale) / 2,
            (self.height() - target_h * scale) / 2,
            target_w * scale,
            target_h * scale,
        )
        painter.fillRect(target, QColor("black"))
        source = QRectF(0, 0, width, height)
        if self.options.aspect != "original" and self.options.framing == "crop":
            ratio = target_w / target_h
            if width / height > ratio:
                crop = height * ratio
                source = QRectF((width - crop) * self.options.position_x / 100, 0, crop, height)
            else:
                crop = width / ratio
                source = QRectF(0, (height - crop) * self.options.position_y / 100, width, crop)
        elif self.options.framing in {"fit", "blur"}:
            fit = min(target.width() / width, target.height() / height)
            target = QRectF(
                target.center().x() - width * fit / 2,
                target.center().y() - height * fit / 2,
                width * fit,
                height * fit,
            )
        if self.image.isNull():
            painter.fillRect(target, QColor("#264463"))
        else:
            painter.drawImage(target, self.image, source)


class ClipDialog(BrandedDialog):
    def __init__(self, options, text, parent=None, *, duration=None, video=None):
        super().__init__(parent)
        self.text, self.duration = text, duration
        self.saved = None
        self._thread = self._worker = None
        self._closing = False
        self._bindings = []
        self.resize(600, min(700, self.screen().availableGeometry().height() - 60))
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        for surface in (scroll, scroll.viewport(), content):
            surface.setProperty("artworkSurface", True)
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        outer.addWidget(scroll, 1)
        hint = self._label("clip.hint")
        layout.addWidget(hint)
        self.preview = ClipPreview(self)
        layout.addWidget(self.preview, 1)
        layout.addWidget(
            self._label(
                "clip.preview_hint"
                if video is not None and video.is_file()
                else "clip.preview_placeholder"
            )
        )
        form = QFormLayout()
        self.start = QDoubleSpinBox()
        self.end = QDoubleSpinBox()
        for control in (self.start, self.end):
            control.setDecimals(3)
            control.setRange(0, max(1, duration or 604800))
            control.setSingleStep(0.1)
        self.start.setValue(options.start)
        self.end.setValue(
            options.end if options.end is not None else (duration or options.start + 30)
        )
        form.addRow(self._label("clip.start"), self.start)
        form.addRow(self._label("clip.end"), self.end)
        self.to_end = QCheckBox()
        self._bindings.append((self.to_end.setText, "clip.to_end"))
        self.to_end.setChecked(options.end is None)
        form.addRow(self.to_end)
        self.aspect = self._combo(("original", "9:16", "1:1", "16:9"), options.aspect)
        self.framing = self._combo(("fit", "blur", "crop"), options.framing)
        self.size = QComboBox()
        for size in (480, 720, 1080):
            self.size.addItem(str(size), size)
        self.size.setCurrentIndex(self.size.findData(options.size))
        form.addRow(self._label("clip.aspect"), self.aspect)
        form.addRow(self._label("clip.framing"), self.framing)
        form.addRow(self._label("clip.size"), self.size)
        self.x, self.y = QSpinBox(), QSpinBox()
        for control, value, key in (
            (self.x, options.position_x, "clip.x"),
            (self.y, options.position_y, "clip.y"),
        ):
            control.setRange(0, 100)
            control.setSuffix(" %")
            control.setValue(value)
            form.addRow(self._label(key), control)
        layout.addLayout(form)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setStyleSheet("color: #fca5a5;")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        for key, role in (
            ("voice.apply", QDialogButtonBox.ButtonRole.AcceptRole),
            ("settings.cancel", QDialogButtonBox.ButtonRole.RejectRole),
        ):
            self._bindings.append((buttons.addButton("", role).setText, key))
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        for control in (self.start, self.end, self.x, self.y):
            control.valueChanged.connect(self._refresh)
        for control in (self.aspect, self.framing, self.size):
            control.currentIndexChanged.connect(self._refresh)
        self.to_end.toggled.connect(self._refresh)
        self.retranslate()
        self._refresh()
        if video is not None and video.is_file():

            def decode(report, cancel):
                import av

                with av.open(
                    str(video), options={"protocol_whitelist": "file,pipe,crypto"}
                ) as media:
                    for frame in media.decode(video=0):
                        check_cancel(cancel)
                        return frame.width, frame.height, frame.to_ndarray(format="rgb24").tobytes()
                raise WorkflowError("appearance.preview_failed")

            self._thread = QThread(self)
            self._worker = Worker("clip-preview", 0, decode)
            self._worker.moveToThread(self._thread)
            self._thread.started.connect(self._worker.run)
            self._worker.succeeded.connect(self._decoded)
            self._worker.failed.connect(
                lambda *_: self.error.setText(self.text("appearance.preview_failed"))
            )
            self._worker.finished.connect(self._thread.quit)
            self._worker.finished.connect(self._worker.deleteLater)
            self._thread.finished.connect(self._finished)
            self._thread.finished.connect(self._thread.deleteLater)
            self._thread.start()

    def _label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        self._bindings.append((label.setText, key))
        return label

    def _combo(self, values, current):
        combo = QComboBox()
        for value in values:
            combo.addItem("", value)
        combo.setCurrentIndex(combo.findData(current))
        return combo

    def values(self):
        return ClipOptions(
            self.start.value(),
            None if self.to_end.isChecked() else self.end.value(),
            self.aspect.currentData(),
            self.framing.currentData(),
            self.x.value(),
            self.y.value(),
            self.size.currentData(),
        )

    def _refresh(self, *_):
        self.end.setEnabled(not self.to_end.isChecked())
        crop = self.aspect.currentData() != "original" and self.framing.currentData() == "crop"
        self.x.setEnabled(crop)
        self.y.setEnabled(crop)
        self.size.setEnabled(self.aspect.currentData() != "original")
        self.preview.options = self.values()
        self.preview.update()

    def retranslate(self):
        self.setWindowTitle(self.text("clip.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        for combo in (self.aspect, self.framing):
            for index in range(combo.count()):
                value = combo.itemData(index)
                combo.setItemText(
                    index,
                    self.text("clip." + value)
                    if value in {"original", "fit", "blur", "crop"}
                    else value,
                )

    def _decoded(self, kind, token, value):
        width, height, pixels = value
        self.preview.image = QImage(
            pixels, width, height, width * 3, QImage.Format.Format_RGB888
        ).copy()
        self.preview.update()

    def _save(self):
        try:
            options = self.values()
            options.validate()
            if self.duration is not None:
                clip_range(options, self.duration)
        except WorkflowError as error:
            self.error.setText(self.text(error.key))
            return
        self.saved = replace(options)
        self._closing = True
        if self._worker:
            self._worker.cancel.set()
        else:
            self.accept()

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

    def _finished(self):
        self._thread = self._worker = None
        if self._closing:
            self.accept() if self.saved is not None else super().reject()
