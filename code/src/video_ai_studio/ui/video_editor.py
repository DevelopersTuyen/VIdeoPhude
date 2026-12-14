"""Local cut/assemble editor: source playback, draggable captions and timed text."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QPushButton,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.timeline import Timeline, remap_cues, validate_parts
from video_ai_studio.domain.workflow import Segment, WorkflowError
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.subtitle_appearance import CaptionPreview, SubtitleAppearanceDialog


def clock(seconds):
    value = max(0, round(seconds * 1000))
    return f"{value // 60000:02d}:{value // 1000 % 60:02d}.{value % 1000:03d}"


class TimelineStrip(QWidget):
    seek_requested = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.timeline = Timeline(((0, 1),))
        self.position, self.selected = 0.0, 0
        self.setMinimumHeight(68)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#08121f"))
        scale = self.width() / max(0.001, self.timeline.duration)
        for index, (start, end) in enumerate(self.timeline.intervals()):
            rect = QRectF(
                start * scale + 1, 5, max(1, (end - start) * scale - 2), self.height() - 20
            )
            painter.fillRect(rect, QColor("#0284c7" if index == self.selected else "#1e405a"))
            painter.setPen(QColor("white"))
            painter.drawText(
                rect.adjusted(4, 0, -4, 0),
                Qt.AlignmentFlag.AlignCenter,
                f"{index + 1} · {clock(end - start)}",
            )
        painter.setPen(QPen(QColor("#fbbf24"), 2))
        x = min(self.width() - 1, self.position * scale)
        painter.drawLine(round(x), 0, round(x), self.height())

    def _seek(self, event):
        self.seek_requested.emit(
            max(
                0,
                min(
                    self.timeline.duration,
                    event.position().x() / max(1, self.width()) * self.timeline.duration,
                ),
            )
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._seek(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._seek(event)


class VideoEditorDialog(BrandedDialog):
    def __init__(self, result, cues, appearance, clip, style, text, parent=None, *, parts=None):
        super().__init__(parent)
        self.text, self.result = text, result
        self.appearance, self.clip, self.style = appearance, replace(clip, start=0, end=None), style
        self.saved = None
        self._bindings, self._undo, self._redo = [], [], []
        self._appearance_dialog = None
        self._position, self._active, self._seek_target = 0.0, 0, None
        self._media_ready = self._play_when_ready = self._closed = False
        self._loading, self._table_valid = False, True
        self._unknown_duration = result.info.duration is None and parts is None and clip.end is None
        self._initial_cues = tuple(cues)
        duration = result.info.duration or max(
            clip.start + 1, clip.end or 0, max((cue.end for cue in cues), default=1)
        )
        if parts is None:
            end = min(duration, clip.end) if clip.end is not None else duration
            parts = validate_parts([(clip.start, end)])
            cues = remap_cues(cues, parts)
        else:
            parts = validate_parts(parts)
        self.state = Timeline(parts, tuple(cues))
        available = self.screen().availableGeometry()
        self.resize(min(1180, available.width() - 50), min(900, available.height() - 70))
        outer = QVBoxLayout(self)
        outer.addWidget(self._label("edit_video.hint"))
        splitter = QSplitter(Qt.Orientation.Vertical)
        top = QWidget()
        top.setProperty("artworkSurface", True)
        playback = QVBoxLayout(top)
        playback.setContentsMargins(0, 0, 0, 0)
        self.canvas = CaptionPreview(
            "", "overlay" if style == "none" else style, appearance, clip=self.clip
        )
        self.canvas.overlay = self.result.options.overlay
        self.canvas.position_changed.connect(self._position_dragged)
        playback.addWidget(self.canvas, 1)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.7)
        self.player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._frame)
        self.player.durationChanged.connect(self._duration_ready)
        self.player.errorOccurred.connect(self._media_error)
        self.player.playbackStateChanged.connect(self._playback_state)
        self.player.mediaStatusChanged.connect(self._media_status)
        self.player.seekableChanged.connect(lambda _: self._apply_seek())
        controls = QHBoxLayout()
        self.play = self._button("preview.play", self._play)
        controls.addWidget(self.play)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.sliderMoved.connect(lambda value: self._timeline_seek(value / 1000))
        controls.addWidget(self.seek, 1)
        self.clock_label = QLabel()
        controls.addWidget(self.clock_label)
        playback.addLayout(controls)
        splitter.addWidget(top)
        bottom = QWidget()
        bottom.setProperty("artworkSurface", True)
        editing = QVBoxLayout(bottom)
        editing.setContentsMargins(0, 0, 0, 0)
        self.strip = TimelineStrip()
        self.strip.seek_requested.connect(self._timeline_seek)
        editing.addWidget(self.strip)
        tools = QHBoxLayout()
        self.split = self._button("edit_video.split", self._split)
        self.remove = self._button("edit_video.remove_part", self._remove)
        self.left = self._button("edit_video.left", lambda: self._move(-1))
        self.right = self._button("edit_video.right", lambda: self._move(1))
        self.undo = self._button("edit_video.undo", self._undo_edit)
        self.redo = self._button("edit_video.redo", self._redo_edit)
        for button in (self.split, self.remove, self.left, self.right, self.undo, self.redo):
            tools.addWidget(button)
        editing.addLayout(tools)
        panels = QSplitter(Qt.Orientation.Horizontal)
        clips = QWidget()
        clips.setProperty("artworkSurface", True)
        clip_layout = QVBoxLayout(clips)
        clip_layout.setContentsMargins(0, 0, 0, 0)
        self.parts = QListWidget()
        self.parts.currentRowChanged.connect(self._select_part)
        self.parts.itemDoubleClicked.connect(
            lambda _: self.seek_to(self.state.intervals()[max(0, self.parts.currentRow())][0])
        )
        clip_layout.addWidget(self.parts)
        form = QFormLayout()
        self.trim_start, self.trim_end = QDoubleSpinBox(), QDoubleSpinBox()
        for spin in (self.trim_start, self.trim_end):
            spin.setDecimals(3)
            spin.setRange(0, 604800)
        form.addRow(self._label("edit_video.source_in"), self.trim_start)
        form.addRow(self._label("edit_video.source_out"), self.trim_end)
        clip_layout.addLayout(form)
        clip_layout.addWidget(self._button("edit_video.trim", self._trim))
        panels.addWidget(clips)
        captions = QWidget()
        captions.setProperty("artworkSurface", True)
        caption_layout = QVBoxLayout(captions)
        caption_layout.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 4)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.cellChanged.connect(self._text_changed)
        self.table.cellDoubleClicked.connect(self._seek_cue)
        caption_layout.addWidget(self.table, 1)
        caption_tools = QHBoxLayout()
        caption_tools.addWidget(self._button("editor.add", self._add_cue))
        caption_tools.addWidget(self._button("editor.remove", self._remove_cues))
        self.style_selector = QComboBox()
        for value in ("overlay", "burn", "soft", "none"):
            self.style_selector.addItem("", value)
        self.style_selector.setCurrentIndex(self.style_selector.findData(style))
        self.style_selector.currentIndexChanged.connect(self._style_changed)
        caption_tools.addWidget(self.style_selector, 1)
        caption_tools.addWidget(self._button("appearance.title", self._appearance))
        caption_layout.addLayout(caption_tools)
        position_controls = QHBoxLayout()
        position_controls.addWidget(self._label("appearance.position"))
        self.caption_position = QSpinBox()
        self.caption_position.setRange(0, 100)
        self.caption_position.setSuffix(" %")
        self.caption_position.setValue(appearance.vertical_position_percent)
        self.caption_position.valueChanged.connect(self._position_dragged)
        position_controls.addWidget(self.caption_position)
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 100)
        self.position_slider.setValue(appearance.vertical_position_percent)
        self.position_slider.valueChanged.connect(self._position_dragged)
        position_controls.addWidget(self.position_slider, 1)
        caption_layout.addLayout(position_controls)
        panels.addWidget(captions)
        panels.setSizes([240, 840])
        editing.addWidget(panels, 1)
        splitter.addWidget(bottom)
        splitter.setSizes([340, 400])
        outer.addWidget(splitter, 1)
        self.error = QLabel()
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #fca5a5;")
        outer.addWidget(self.error)
        actions = QHBoxLayout()
        actions.addStretch()
        self.apply_button = self._button("edit_video.apply", lambda: self._save(False))
        self.export_button = self._button("edit_video.export", lambda: self._save(True))
        actions.addWidget(self.apply_button)
        actions.addWidget(self.export_button)
        actions.addWidget(self._button("settings.cancel", self.reject))
        outer.addLayout(actions)
        self.retranslate()
        self._show_state()
        self._editing_widgets = (bottom, self.apply_button, self.export_button)
        for widget in self._editing_widgets:
            widget.setEnabled(not self._unknown_duration)
        self.player.setSource(QUrl.fromLocalFile(str(Path(result.video_path).resolve())))
        QTimer.singleShot(0, lambda: self.seek_to(0))

    def _label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        self._bindings.append((label.setText, key))
        return label

    def _button(self, key, action):
        button = QPushButton()
        self._bindings.append((button.setText, key))
        button.clicked.connect(action)
        return button

    def retranslate(self):
        self.setWindowTitle(self.text("edit_video.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        self.table.setHorizontalHeaderLabels(
            [self.text("editor." + key) for key in ("start", "end", "text", "source")]
        )
        for index in range(self.style_selector.count()):
            self.style_selector.setItemText(
                index, self.text("subtitle_style." + self.style_selector.itemData(index))
            )
        self.canvas.setToolTip(self.text("appearance.drag_hint"))
        self.strip.setAccessibleName(self.text("edit_video.timeline"))
        self._playback_state()
        if self._appearance_dialog is not None:
            self._appearance_dialog.retranslate()

    def _show_state(self):
        self._loading = True
        selected = max(0, min(self.parts.currentRow(), len(self.state.parts) - 1))
        self.parts.clear()
        for index, (start, end) in enumerate(self.state.parts):
            self.parts.addItem(f"{index + 1:02d} · {clock(start)} → {clock(end)}")
        self.parts.setCurrentRow(selected)
        self.table.setRowCount(len(self.state.cues))
        for row, cue in enumerate(self.state.cues):
            for column, value in enumerate(
                (f"{cue.start:.3f}", f"{cue.end:.3f}", cue.text, cue.source_text)
            ):
                item = QTableWidgetItem(value)
                if column == 3:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, column, item)
        self._loading = False
        self._table_valid = True
        self.seek.setRange(0, round(self.state.duration * 1000))
        self.strip.timeline = self.state
        self._select_part(selected)
        self.undo.setEnabled(bool(self._undo))
        self.redo.setEnabled(bool(self._redo))
        self.error.clear()
        self._style_changed()
        self.seek_to(min(self._position, self.state.duration))

    def _select_part(self, index):
        if index < 0 or self._loading:
            return
        start, end = self.state.parts[index]
        self.trim_start.setValue(start)
        self.trim_end.setValue(end)
        self.strip.selected = index
        self.strip.update()
        self.remove.setEnabled(len(self.state.parts) > 1)
        self.left.setEnabled(index > 0)
        self.right.setEnabled(index + 1 < len(self.state.parts))

    def _set_state(self, state):
        if state == self.state:
            return
        self.player.pause()
        self._undo.append(self.state)
        self._undo = self._undo[-100:]
        self._redo.clear()
        self.state = state
        self._show_state()

    def _operation(self, operation):
        try:
            self._read_cues()
            self._set_state(operation())
        except WorkflowError as error:
            self.error.setText(self.text(error.key, **error.params))

    def _split(self):
        self._operation(lambda: self.state.split(self._position))

    def _remove(self):
        index = self.parts.currentRow()
        self._operation(
            lambda: self.state.rearrange([i for i in range(len(self.state.parts)) if i != index])
        )

    def _move(self, delta):
        index = self.parts.currentRow()
        order = list(range(len(self.state.parts)))
        if 0 <= index + delta < len(order):
            order[index], order[index + delta] = order[index + delta], order[index]
            self._operation(lambda: self.state.rearrange(order))
            self.parts.setCurrentRow(index + delta)

    def _trim(self):
        self._operation(
            lambda: self.state.trim(
                self.parts.currentRow(), self.trim_start.value(), self.trim_end.value()
            )
        )

    def _undo_edit(self):
        if self._undo:
            self._redo.append(self.state)
            self.state = self._undo.pop()
            self.player.pause()
            self._show_state()

    def _redo_edit(self):
        if self._redo:
            self._undo.append(self.state)
            self.state = self._redo.pop()
            self.player.pause()
            self._show_state()

    def _read_cues(self):
        cues = []
        for row, old in enumerate(self.state.cues):
            try:
                cue = replace(
                    old,
                    start=float(self.table.item(row, 0).text().replace(",", ".")),
                    end=float(self.table.item(row, 1).text().replace(",", ".")),
                    text=self.table.item(row, 2).text(),
                )
                cue.validate(row + 1)
                if cue.end > self.state.duration + 0.001:
                    raise ValueError("Cue outside assembled video")
                cues.append(cue)
            except (ValueError, WorkflowError):
                raise WorkflowError("error.segment", row=row + 1) from None
        return tuple(cues)

    def _text_changed(self, *_):
        if self._loading:
            return
        try:
            cues = self._read_cues()
            if cues != self.state.cues:
                self._undo.append(self.state)
                self._redo.clear()
                self.state = replace(self.state, cues=cues)
                self.strip.timeline = self.state
            self._table_valid = True
            self.error.clear()
            self.undo.setEnabled(bool(self._undo))
            self.redo.setEnabled(False)
            self._update_caption()
        except WorkflowError as error:
            self._table_valid = False
            self.error.setText(self.text(error.key, **error.params))

    def _add_cue(self):
        if self._position >= self.state.duration - 0.001:
            return
        identifier = max((cue.id for cue in self.state.cues), default=0) + 1
        cue = Segment(
            identifier,
            self._position,
            min(self.state.duration, self._position + 2),
            "",
            self.text("appearance.sample"),
        )
        self._operation(lambda: replace(self.state, cues=self.state.cues + (cue,)))
        if self.state.cues and self.result.options.mode == "download" and self.style == "none":
            self.style_selector.setCurrentIndex(self.style_selector.findData("overlay"))
        self.table.setCurrentCell(len(self.state.cues) - 1, 2)

    def _remove_cues(self):
        rows = {item.row() for item in self.table.selectedIndexes()}
        if rows:
            self._operation(
                lambda: replace(
                    self.state,
                    cues=tuple(cue for row, cue in enumerate(self.state.cues) if row not in rows),
                )
            )

    def seek_to(self, seconds):
        self._position = max(0, min(self.state.duration, seconds))
        self._active, source = self.state.locate(self._position)
        self._seek_target = source
        self._apply_seek()
        self._update_caption()

    def _apply_seek(self):
        if not self._closed and self._seek_target is not None and self.player.isSeekable():
            self.player.setPosition(round(self._seek_target * 1000))

    def _timeline_seek(self, seconds):
        self.seek_to(seconds)
        self.parts.setCurrentRow(self._active)

    def _seek_cue(self, row, _column):
        try:
            cues = self._read_cues()
            self._timeline_seek(cues[row].start)
        except WorkflowError as error:
            self.error.setText(self.text(error.key, **error.params))

    def _source_position(self, milliseconds):
        source = milliseconds / 1000
        if self._seek_target is not None:
            if abs(source - self._seek_target) > 0.15:
                return
            self._seek_target = None
        start, end = self.state.parts[self._active]
        if source < start - 0.15 or source > end + 0.3:
            return
        if (
            self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
            and source >= end - 0.015
        ):
            self._advance()
            return
        self._position = self.state.intervals()[self._active][0] + max(
            0, min(end - start, source - start)
        )
        self._update_caption()

    def _advance(self):
        if self._active + 1 < len(self.state.parts):
            self.seek_to(self.state.intervals()[self._active + 1][0])
            self.player.play()
        else:
            self.player.pause()
            self._position = self.state.duration
            self._update_caption()

    def _media_status(self, status):
        if self._closed:
            return
        if status in {QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia}:
            self._media_ready = True
            self._apply_seek()
            if self._play_when_ready:
                self._play_when_ready = False
                self.player.play()
        elif status == QMediaPlayer.MediaStatus.EndOfMedia and self._seek_target is None:
            if (
                self.player.position() / 1000 >= self.state.parts[self._active][1] - 0.05
                and self._position >= self.state.intervals()[self._active][1] - 0.1
            ):
                self._advance()

    def _play(self):
        if not self._media_ready:
            self._play_when_ready = not self._play_when_ready
            self._playback_state()
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            if self._position >= self.state.duration - 0.001:
                self.seek_to(0)
            self.player.play()

    def _playback_state(self, *_):
        if hasattr(self, "play"):
            key = (
                "preview.pause"
                if self._play_when_ready
                or self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
                else "preview.play"
            )
            self.play.setText(self.text(key))

    def _frame(self, frame):
        if self._closed or not frame.isValid():
            return
        source = (
            frame.startTime() / 1_000_000
            if frame.startTime() >= 0
            else self.player.position() / 1000
        )
        if self._seek_target is not None and abs(source - self._seek_target) > 0.15:
            return
        start, end = self.state.parts[self._active]
        if source < start - 0.15 or source > end + 0.3:
            return
        image = frame.toImage()
        if not image.isNull():
            self.canvas.image = image
            self._source_position(round(source * 1000))
            self.canvas.update()

    def _duration_ready(self, milliseconds):
        if self._unknown_duration and milliseconds > 0:
            self._unknown_duration = False
            self.state = Timeline(
                ((self.state.parts[0][0], milliseconds / 1000),),
                remap_cues(self._initial_cues, [(self.state.parts[0][0], milliseconds / 1000)]),
            )
            self._show_state()
            for widget in self._editing_widgets:
                widget.setEnabled(True)

    def _media_error(self, *_):
        self.error.setText(self.text("preview.error", detail=self.player.errorString()))

    def _update_caption(self):
        if not self.seek.isSliderDown():
            self.seek.setValue(round(self._position * 1000))
        self.clock_label.setText(f"{clock(self._position)} / {clock(self.state.duration)}")
        self.strip.position = self._position
        self.strip.update()
        cues = self.state.cues
        active = next(
            (index for index, cue in enumerate(cues) if cue.start <= self._position < cue.end), None
        )
        self.canvas.segments = cues if self.style != "none" and cues else None
        self.canvas.active_index = active or 0
        self.canvas.show_caption = active is not None and self.style != "none"
        self.canvas.update()

    def _style_changed(self, *_):
        self.style = self.style_selector.currentData()
        self.canvas.style = "overlay" if self.style in {"soft", "none"} else self.style
        for control in (self.caption_position, self.position_slider):
            control.setEnabled(self.style == "overlay")
        self._update_caption()

    def _position_dragged(self, value):
        self.appearance = replace(self.appearance, vertical_position_percent=value)
        for control in (self.caption_position, self.position_slider):
            was_blocked = control.blockSignals(True)
            control.setValue(value)
            control.blockSignals(was_blocked)
        self.canvas.appearance = self.appearance
        self.canvas.update()

    def _appearance(self):
        self.player.pause()
        sample = next(
            (cue.text for cue in self.state.cues if cue.start <= self._position < cue.end), ""
        )
        dialog = SubtitleAppearanceDialog(
            self.appearance,
            "overlay" if self.style in {"soft", "none"} else self.style,
            sample,
            self.text,
            parent=self,
            clip=self.clip,
        )
        dialog.preview.image = self.canvas.image.copy()
        dialog.preview.overlay = self.result.options.overlay
        dialog._update_preview()
        if self.appearance.auto_cover:
            QTimer.singleShot(0, dialog._detect_current_frame)
        self._appearance_dialog = dialog
        try:
            if dialog.exec() and dialog.saved is not None:
                self.appearance = dialog.saved
                self.canvas.appearance = dialog.saved
                self._position_dragged(dialog.saved.vertical_position_percent)
                self.style_selector.setCurrentIndex(
                    self.style_selector.findData(dialog.saved_style)
                )
        finally:
            self._appearance_dialog = None
            dialog.deleteLater()

    def _save(self, export):
        try:
            cues = self._read_cues()
            validate_parts(self.state.parts)
            if not cues and self.result.options.mode != "download":
                raise WorkflowError("error.empty_editor")
            self.appearance.validate()
            if self.style in {"burn", "overlay"}:
                self.canvas._placement()
                if self.canvas.problem:
                    raise self.canvas.problem
        except WorkflowError as error:
            self.error.setText(self.text(error.key, **error.params))
            return
        self.saved = {
            "parts": self.state.parts,
            "cues": list(cues),
            "appearance": self.appearance,
            "clip": self.clip,
            "style": self.style,
            "export": export,
        }
        self.accept()

    def done(self, result):
        self._closed = True
        self._play_when_ready = False
        self.player.stop()
        self.player.setSource(QUrl())
        super().done(result)
