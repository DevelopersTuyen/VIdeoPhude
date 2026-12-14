"""Responsive layout preview; local frame decoding runs in a worker."""

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import (
    ClipOptions,
    Segment,
    SubtitleAppearance,
    WorkflowError,
    check_cancel,
)
from video_ai_studio.media.clips import frame_size
from video_ai_studio.media.subtitles import caption_geometry
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.worker import Worker


class CaptionPreview(QWidget):
    position_changed = Signal(int)

    def __init__(self, sample, style, appearance, parent=None, *, clip=None):
        super().__init__(parent)
        self.sample, self.style, self.appearance = sample, style, appearance
        self.clip = clip or ClipOptions()
        self.image = QImage()
        self.segments = None
        self.active_index = 0
        self.show_caption = True
        self.source_box = None
        self.overlay = None
        self._geometry_key = self._geometry = None
        self.problem = None
        self._dragging = False
        self._drag_offset = 0.0
        self.setMouseTracking(True)
        self.setMinimumHeight(210)

    def frame_dimensions(self):
        return frame_size(self.clip) or (
            (self.image.width(), self.image.height()) if not self.image.isNull() else (640, 360)
        )

    def _placement(self):
        width, height = self.frame_dimensions()
        try:
            cues = (
                tuple(self.segments)
                if self.segments
                else (Segment(1, 0, 1, self.sample, self.sample),)
            )
            key = (
                width,
                height,
                self.style,
                self.appearance,
                cues,
                self.active_index,
                self.source_box,
            )
            if key != self._geometry_key:
                if self.style == "overlay" and self.appearance.auto_cover:
                    from video_ai_studio.media.caption_cover import adaptive_geometry

                    self._geometry = adaptive_geometry(
                        cues[min(self.active_index, len(cues) - 1)],
                        width,
                        height,
                        self.appearance,
                        self.source_box,
                    )
                else:
                    self._geometry = caption_geometry(
                        cues, width, height, self.style, self.appearance
                    )
                self._geometry_key = key
            geometry = self._geometry
            self.problem = None
        except WorkflowError as error:
            self.problem = error
            return None
        scale = min(self.width() / geometry.width, self.height() / geometry.height)
        return (
            geometry,
            scale,
            QPointF(
                (self.width() - geometry.width * scale) / 2,
                (self.height() - geometry.height * scale) / 2,
            ),
        )

    def _caption_point(self, point):
        placement = self._placement()
        if placement is None or placement[1] <= 0:
            return None
        geometry, scale, origin = placement
        return geometry, (point - origin) / scale

    def _drag_to(self, point):
        mapped = self._caption_point(point)
        if mapped is not None:
            geometry, point = mapped
            span = geometry.height - geometry.box_height
            percent = round((point.y() - self._drag_offset) * 100 / span) if span else 100
            self.position_changed.emit(max(0, min(100, percent)))

    def cancel_drag(self):
        self._dragging = False
        self.unsetCursor()

    def mousePressEvent(self, event):
        mapped = (
            self._caption_point(event.position())
            if self.style == "overlay" and self.show_caption
            else None
        )
        if event.button() == Qt.MouseButton.LeftButton and mapped is not None:
            geometry, point = mapped
            if QRectF(
                geometry.left, geometry.top, geometry.box_width, geometry.box_height
            ).contains(point):
                self._dragging = True
                self._drag_offset = point.y() - geometry.top
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._drag_to(event.position())
            event.accept()
            return
        mapped = (
            self._caption_point(event.position())
            if self.style == "overlay" and self.show_caption
            else None
        )
        hit = mapped is not None and QRectF(
            mapped[0].left, mapped[0].top, mapped[0].box_width, mapped[0].box_height
        ).contains(mapped[1])
        self.setCursor(Qt.CursorShape.OpenHandCursor if hit else Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._drag_to(event.position())
            self.cancel_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#08121f"))
        placement = self._placement()
        if placement is None:
            return
        geometry, scale, origin = placement
        width, height = self.frame_dimensions()
        painter.translate(origin)
        painter.scale(scale, scale)
        painter.fillRect(QRectF(0, 0, geometry.width, geometry.height), QColor("black"))
        if not self.image.isNull():
            image_width, image_height = self.image.width(), self.image.height()
            target = QRectF(0, 0, width, height)
            source = QRectF(0, 0, image_width, image_height)
            if self.clip.aspect != "original" and self.clip.framing == "crop":
                ratio = width / height
                if image_width / image_height > ratio:
                    crop = image_height * ratio
                    source = QRectF(
                        (image_width - crop) * self.clip.position_x / 100, 0, crop, image_height
                    )
                else:
                    crop = image_width / ratio
                    source = QRectF(
                        0, (image_height - crop) * self.clip.position_y / 100, image_width, crop
                    )
            else:
                fit = min(width / image_width, height / image_height)
                target = QRectF(
                    (width - image_width * fit) / 2,
                    (height - image_height * fit) / 2,
                    image_width * fit,
                    image_height * fit,
                )
            painter.drawImage(target, self.image, source)
        else:
            painter.fillRect(QRectF(0, 0, width, height), QColor("#264463"))
        if self.overlay is not None and self.overlay.enabled:
            from video_ai_studio.ui.video_overlay import paint_overlay

            try:
                paint_overlay(painter, self.overlay, width, height)
            except WorkflowError:
                pass
        if not self.show_caption:
            return
        color = QColor(self.appearance.background_color)
        color.setAlphaF(self.appearance.background_opacity / 100)
        painter.fillRect(
            QRectF(geometry.left, geometry.top, geometry.box_width, geometry.box_height), color
        )
        font = QFont("Arial")
        font.setBold(True)
        font.setPixelSize(geometry.font_size)
        painter.setFont(font)
        painter.setPen(QColor(self.appearance.text_color))
        painter.drawText(
            QRectF(
                geometry.left + geometry.margin,
                geometry.top + geometry.margin,
                max(1, geometry.box_width - geometry.margin * 2),
                max(1, geometry.box_height - geometry.margin * 2),
            ),
            Qt.AlignmentFlag.AlignHCenter
            | (
                Qt.AlignmentFlag.AlignVCenter
                if self.style == "overlay" and self.appearance.auto_cover
                else Qt.AlignmentFlag.AlignBottom
            ),
            "\n".join(geometry.lines[min(self.active_index, len(geometry.lines) - 1)]),
        )
        if self.style == "overlay" and self.appearance.auto_cover:
            from video_ai_studio.media.caption_cover import search_bounds

            x1, y1, x2, y2 = search_bounds(width, height, self.appearance)
            painter.setPen(QPen(QColor("#fbbf24"), 1 / max(scale, 0.01), Qt.PenStyle.DotLine))
            painter.drawRect(QRectF(x1, y1, x2 - x1, y2 - y1))
        if self.style == "overlay":
            painter.setPen(QPen(QColor("#38bdf8"), 1.5 / max(scale, 0.01), Qt.PenStyle.DashLine))
            painter.drawRect(
                QRectF(geometry.left, geometry.top, geometry.box_width, geometry.box_height)
            )


class SubtitleAppearanceDialog(BrandedDialog):
    def __init__(
        self,
        appearance: SubtitleAppearance,
        style,
        sample,
        text,
        video=None,
        parent=None,
        *,
        clip=None,
        preview_time=None,
    ):
        super().__init__(parent)
        self.text, self.saved, self.saved_style = text, None, None
        self._sample_is_placeholder = not sample
        self._thread = self._worker = None
        self._closing = False
        self._detect_pending = False
        self._cover_key = None
        self._cover_status = None
        self._bindings = []
        self.resize(740, 740)
        layout = QVBoxLayout(self)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self._bindings.append((self.hint.setText, "appearance.hint"))
        layout.addWidget(self.hint)
        self.preview = CaptionPreview(
            sample or text("appearance.sample"), style, appearance, self, clip=clip
        )
        layout.addWidget(self.preview, 1)
        controls = QWidget()
        controls.setProperty("artworkSurface", True)
        controls_layout = QVBoxLayout(controls)
        form = QFormLayout()
        self.style_selector = QComboBox()
        for key in ("burn", "overlay"):
            self.style_selector.addItem("", key)
        self.style_selector.setCurrentIndex(self.style_selector.findData(style))
        style_label = QLabel()
        self._bindings.append((style_label.setText, "appearance.style"))
        form.addRow(style_label, self.style_selector)
        self.auto_cover = QCheckBox()
        self.auto_cover.setChecked(appearance.auto_cover)
        self._bindings.append((self.auto_cover.setText, "appearance.auto_cover"))
        form.addRow(self.auto_cover)
        self.search_height = self._spin(
            form, "appearance.search_height", 10, 100, appearance.cover_search_height_percent
        )
        self.cover_padding = self._spin(
            form, "appearance.cover_padding", 0, 10, appearance.cover_padding_percent
        )
        self.detect_button = QPushButton()
        self._bindings.append((self.detect_button.setText, "appearance.detect_frame"))
        self.detect_button.clicked.connect(self._detect_current_frame)
        form.addRow(self.detect_button)
        self.position = self._spin(
            form, "appearance.position", 0, 100, appearance.vertical_position_percent
        )
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 100)
        self.position_slider.setValue(appearance.vertical_position_percent)
        self.position_slider.valueChanged.connect(self.position.setValue)
        self.position.valueChanged.connect(self.position_slider.setValue)
        self.preview.position_changed.connect(self.position.setValue)
        form.addRow(self.position_slider)
        presets = QHBoxLayout()
        self.position_presets = []
        for key, value in (("top", 0), ("middle", 50), ("bottom", 100)):
            button = QPushButton()
            self._bindings.append((button.setText, f"appearance.{key}"))
            button.clicked.connect(lambda checked=False, value=value: self.position.setValue(value))
            presets.addWidget(button)
            self.position_presets.append(button)
        form.addRow(presets)
        self.width_control = self._spin(form, "appearance.width", 10, 100, appearance.width_percent)
        self.height_control = self._spin(
            form, "appearance.height", 0, 60, appearance.height_percent
        )
        self.opacity = self._spin(form, "appearance.opacity", 0, 100, appearance.background_opacity)
        self.font_scale = self._spin(form, "appearance.font_scale", 50, 200, appearance.font_scale)
        self._colors = {
            "background_color": appearance.background_color,
            "text_color": appearance.text_color,
        }
        self._color_buttons = {}
        for field, key in (
            ("background_color", "appearance.background_color"),
            ("text_color", "appearance.text_color"),
        ):
            label, button = QLabel(), QPushButton()
            self._bindings.append((label.setText, key))
            button.clicked.connect(lambda checked=False, field=field: self._pick_color(field))
            self._color_buttons[field] = button
            form.addRow(label, button)
        controls_layout.addLayout(form)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self._bindings.append((self.note.setText, "appearance.note"))
        controls_layout.addWidget(self.note)
        self.auto_note = QLabel()
        self.auto_note.setWordWrap(True)
        self._bindings.append((self.auto_note.setText, "appearance.auto_note"))
        controls_layout.addWidget(self.auto_note)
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
        self.cancel = buttons.addButton("", QDialogButtonBox.ButtonRole.RejectRole)
        self._bindings.extend(
            ((self.apply.setText, "voice.apply"), (self.cancel.setText, "settings.cancel"))
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.style_selector.currentIndexChanged.connect(self._style_changed)
        self.auto_cover.toggled.connect(self._auto_changed)
        self.retranslate()
        self._style_changed()
        self._update_preview()
        if video is not None:
            # Capture immutable values on the GUI thread before starting frame decoding.
            preview_start = max(self.preview.clip.start, preview_time or 0)

            def decode(report, cancel):
                import av

                check_cancel(cancel)
                with av.open(
                    str(video), options={"protocol_whitelist": "file,pipe,crypto"}
                ) as media:
                    start = preview_start
                    if start:
                        media.seek(round(start * av.time_base), backward=True)
                    for frame in media.decode(video=0):
                        check_cancel(cancel)
                        if frame.time is not None and frame.time + 0.001 < start:
                            continue
                        return frame.width, frame.height, frame.to_ndarray(format="rgb24").tobytes()
                raise WorkflowError("appearance.preview_failed")

            self._thread = QThread(self)
            self._worker = Worker("caption-frame", 0, decode)
            self._worker.moveToThread(self._thread)
            self._thread.started.connect(self._worker.run)
            self._worker.succeeded.connect(self._frame_ready)
            self._worker.failed.connect(
                lambda *_: self.error.setText(self.text("appearance.preview_failed"))
            )
            self._worker.finished.connect(self._thread.quit)
            self._worker.finished.connect(self._worker.deleteLater)
            self._thread.finished.connect(self._finished)
            self._thread.finished.connect(self._thread.deleteLater)
            self._thread.start()

    def _spin(self, form, key, minimum, maximum, value):
        label, control = QLabel(), QSpinBox()
        control.setRange(minimum, maximum)
        control.setSuffix(" %")
        control.setValue(value)
        control.valueChanged.connect(self._update_preview)
        self._bindings.append((label.setText, key))
        form.addRow(label, control)
        return control

    def retranslate(self):
        self.setWindowTitle(self.text("appearance.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        self.height_control.setSpecialValueText(self.text("appearance.auto"))
        for index in range(self.style_selector.count()):
            self.style_selector.setItemText(
                index, self.text("subtitle_style." + self.style_selector.itemData(index))
            )
        self.preview.setToolTip(self.text("appearance.drag_hint"))
        self.position.setToolTip(self.text("appearance.position_hint"))
        self.position_slider.setToolTip(self.text("appearance.position_hint"))
        self.position_slider.setAccessibleName(self.text("appearance.position"))
        if self._cover_status is not None:
            key, params = self._cover_status
            self.error.setText(self.text(key, **params))
        if self._sample_is_placeholder:
            self.preview.sample = self.text("appearance.sample")
        self.preview.update()

    def _options(self):
        return SubtitleAppearance(
            width_percent=self.width_control.value(),
            height_percent=self.height_control.value(),
            background_opacity=self.opacity.value(),
            font_scale=self.font_scale.value(),
            vertical_position_percent=self.position.value(),
            auto_cover=self.auto_cover.isChecked(),
            cover_search_height_percent=self.search_height.value(),
            cover_padding_percent=self.cover_padding.value(),
            **self._colors,
        )

    def _style_changed(self, *_):
        self.preview.cancel_drag()
        self.preview.style = self.style_selector.currentData()
        enabled = self.preview.style == "overlay"
        for control in (self.position, self.position_slider, *self.position_presets):
            control.setEnabled(enabled)
        self._update_preview()

    def _pick_color(self, field):
        chosen = QColorDialog.getColor(
            QColor(self._colors[field]), self, self.text("appearance.choose_color")
        )
        if chosen.isValid():
            self._colors[field] = chosen.name()
            self._update_preview()

    def _update_preview(self, *_):
        # Spin boxes are populated before the rest of the dialog is constructed.
        if not hasattr(self, "_colors"):
            return
        self.preview.appearance = self._options()
        width, height = self.preview.frame_dimensions()
        auto = self.preview.style == "overlay" and self.preview.appearance.auto_cover
        self.auto_cover.setEnabled(self.preview.style == "overlay")
        self.height_control.setEnabled(not auto)
        self.search_height.setEnabled(auto)
        self.cover_padding.setEnabled(auto)
        self.detect_button.setEnabled(auto and not self.preview.image.isNull() and not self._worker)
        self.auto_note.setVisible(auto)
        if self._cover_key != self._detection_key():
            self.preview.source_box = None
        try:
            caption_geometry(
                [Segment(1, 0, 1, self.preview.sample, self.preview.sample)],
                width,
                height,
                self.preview.style,
                self.preview.appearance,
            )
            self.error.clear()
            self._cover_status = None
        except WorkflowError as error:
            self.error.setText(self.text(error.key))
        for field, button in self._color_buttons.items():
            color = self._colors[field]
            foreground = "black" if QColor(color).lightness() > 140 else "white"
            button.setText(color.upper())
            button.setStyleSheet(
                f"background: {color}; color: {foreground}; border: 1px solid #64748b; padding: 6px;"
            )
        self.preview.update()

    def _frame_ready(self, kind, token, value):
        width, height, pixels = value
        self.preview.image = QImage(
            pixels, width, height, width * 3, QImage.Format.Format_RGB888
        ).copy()
        self._detect_pending = self.auto_cover.isChecked()
        self._update_preview()

    def _detection_key(self):
        return (
            self.preview.image.cacheKey(),
            self.preview.frame_dimensions(),
            self.preview.clip,
            self.position.value(),
            self.search_height.value(),
        )

    def _auto_changed(self, enabled):
        self._update_preview()
        if enabled and self.preview.style == "overlay":
            if self._worker:
                self._detect_pending = True
            else:
                self._detect_current_frame()

    def _detect_current_frame(self):
        if self._closing or self._worker or self.preview.image.isNull():
            return
        image = self.preview.image.convertToFormat(QImage.Format.Format_RGB888)
        size, stride, pixels = (
            (image.width(), image.height()),
            image.bytesPerLine(),
            bytes(image.constBits()),
        )
        width, height = self.preview.frame_dimensions()
        appearance, clip, key = self._options(), self.preview.clip, self._detection_key()
        self._detect_pending = False
        self._set_cover_status("appearance.detecting")

        def detect(report, cancel):
            from PIL import Image

            from video_ai_studio.media.caption_cover import SourceTextDetector, framed_image

            check_cancel(cancel)
            frame = Image.frombytes("RGB", size, pixels, "raw", "RGB", stride, 1)
            return key, SourceTextDetector().detect(
                framed_image(frame, width, height, clip), appearance, cancel
            )

        self._thread = QThread(self)
        self._worker = Worker("caption-cover", 0, detect)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.succeeded.connect(self._cover_ready)
        self._worker.failed.connect(self._cover_failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self.detect_button.setEnabled(False)
        self._thread.start()

    def _cover_failed(self, kind, token, error):
        if isinstance(error, WorkflowError):
            self._set_cover_status(error.key, **error.params)
        else:
            self._set_cover_status("appearance.detector_failed", detail=str(error))

    def _set_cover_status(self, key, **params):
        self._cover_status = key, params
        self.error.setText(self.text(key, **params))

    def _cover_ready(self, kind, token, value):
        key, box = value
        if key != self._detection_key():
            return
        self._cover_key, self.preview.source_box = key, box
        self._update_preview()
        self._set_cover_status("appearance.detected" if box else "appearance.not_detected")

    def _save(self):
        options = self._options()
        options.validate()
        width, height = self.preview.frame_dimensions()
        try:
            caption_geometry(
                [Segment(1, 0, 1, self.preview.sample, self.preview.sample)],
                width,
                height,
                self.preview.style,
                options,
            )
        except WorkflowError as error:
            self.error.setText(self.text(error.key))
            return
        self.saved = replace(options)
        self.saved_style = self.preview.style
        self._closing = True
        if self._worker:
            self._worker.cancel.set()
        else:
            self.accept()

    def _finished(self):
        self._worker = self._thread = None
        if self._closing:
            self.accept() if self.saved else super().reject()
        elif self._detect_pending:
            self._detect_current_frame()
        else:
            self.detect_button.setEnabled(
                self.preview.style == "overlay"
                and self.auto_cover.isChecked()
                and not self.preview.image.isNull()
            )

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
