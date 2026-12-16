"""One shared configuration, cancellable source checks, then explicit queue submission."""

from contextlib import suppress
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import TARGET_LANGUAGES, AudioOptions, WorkflowError
from video_ai_studio.services.batch import prepare_batch
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.clip_dialog import ClipDialog
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.worker import Worker


class BatchDialog(BrandedDialog):
    submitted = Signal(object, object)

    def __init__(self, options, pipeline, text, parent=None, *, sources=()):
        super().__init__(parent)
        self.baseline, self.pipeline, self.text = options, pipeline, text
        self.audio, self.clip = options.audio, options.clip
        self._thread = self._worker = None
        self._child = None
        self._pending_close = False
        self._checked = None
        self._run_after_check = False
        # A list left unfinished comes back next time; one handed over never replaces it.
        self._draft = Path(pipeline.root) / "cache" / "batch-sources.txt"
        self._remember = not sources
        self.items = []
        self._bindings = []
        self.resize(790, min(740, self.screen().availableGeometry().height() - 60))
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
        self.hint = self._label("batch.hint")
        layout.addWidget(self.hint)
        self.sources = QPlainTextEdit()
        self.sources.setMaximumHeight(115)
        layout.addWidget(self.sources)
        row = QHBoxLayout()
        self.files_button = self._button("batch.files", self._files)
        self.folder_button = self._button("batch.folder", self._folder)
        row.addWidget(self.files_button)
        row.addWidget(self.folder_button)
        row.addStretch()
        layout.addLayout(row)
        form = QFormLayout()
        self.mode = self._combo(("translate", "transcribe", "download"), options.mode)
        self.target = self._combo(tuple(TARGET_LANGUAGES), options.target_language)
        self.quality = self._combo(("480", "720", "1080", "best"), options.quality)
        self.model = QComboBox()
        self.model.addItems(["tiny", "base", "small", "medium", "large-v3"])
        self.model.setCurrentText(options.whisper_model)
        self.ollama = QLineEdit(options.ollama_model)
        self.embed = QCheckBox()
        self.embed.setChecked(options.embed_subtitles)
        self._bindings.append((self.embed.setText, "options.embed"))
        self.style = self._combo(("burn", "overlay", "soft"), options.subtitle_style)
        for key, widget in (
            ("mode", self.mode),
            ("target", self.target),
            ("model", self.model),
            ("translation_model", self.ollama),
            ("quality", self.quality),
            ("subtitle_style", self.style),
        ):
            form.addRow(self._label("options." + key), widget)
        form.addRow(self.embed)
        layout.addLayout(form)
        row = QHBoxLayout()
        self.audio_button = self._button("voice.title", self._audio)
        self.clip_button = self._button("clip.title", self._clip)
        row.addWidget(self.audio_button)
        row.addWidget(self.clip_button)
        layout.addLayout(row)
        layout = outer
        self.table = QTableWidget(0, 3)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        row = QHBoxLayout()
        self.prepare = self._button("batch.prepare", self._prepare)
        self.prepare.setProperty("variant", "secondary")
        self.submit = self._button("batch.enqueue", self._submit)
        self.stop = self._button("workflow.cancel", self.reject)
        for button in (self.prepare, self.submit, self.stop):
            row.addWidget(button)
        layout.addLayout(row)
        if sources:
            self.sources.setPlainText("\n".join(sources))
        else:
            with suppress(OSError, UnicodeDecodeError):
                self.sources.setPlainText(self._draft.read_text(encoding="utf8"))
        # Only the list decides what was checked; options can change at any time before running.
        self.sources.textChanged.connect(self._invalidate)
        self.embed.toggled.connect(self._refresh)
        for combo in (self.mode, self.target, self.quality, self.model, self.style):
            combo.currentIndexChanged.connect(self._refresh)
        self.retranslate()
        self._refresh()
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self._refresh)

    def _label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        self._bindings.append((label.setText, key))
        return label

    def _button(self, key, callback):
        button = QPushButton()
        self._bindings.append((button.setText, key))
        button.clicked.connect(callback)
        return button

    def _combo(self, values, current):
        combo = QComboBox()
        for value in values:
            combo.addItem("", value)
        combo.setCurrentIndex(combo.findData(current))
        return combo

    def options(self):
        download = self.mode.currentData() == "download"
        return replace(
            self.baseline,
            mode=self.mode.currentData(),
            target_language=self.target.currentData(),
            embed_subtitles=self.embed.isChecked() and not download,
            whisper_model=self.model.currentText(),
            ollama_model=self.ollama.text().strip(),
            quality=self.quality.currentData(),
            subtitle_style=self.style.currentData(),
            audio=AudioOptions() if download else self.audio,
            clip=self.clip,
        )

    def _invalidate(self, *_):
        self._checked = None
        self._refresh()

    def _refresh(self, *_):
        free = self._thread is None
        self.stop.setText(self.text("settings.cancel" if free else "workflow.cancel"))
        download = self.mode.currentData() == "download"
        for widget in (
            self.sources,
            self.files_button,
            self.folder_button,
            self.mode,
            self.quality,
            self.clip_button,
        ):
            widget.setEnabled(free)
        self.target.setEnabled(free and self.mode.currentData() == "translate")
        self.ollama.setEnabled(free and self.mode.currentData() == "translate")
        self.model.setEnabled(free and not download)
        self.audio_button.setEnabled(free and not download)
        self.embed.setEnabled(free and not download)
        self.style.setEnabled(free and not download and self.embed.isChecked())
        self.prepare.setEnabled(free and bool(self.sources.toPlainText().strip()))
        voice_allowed = (
            download
            or not self.audio.generate_voice
            or self.audio.engine != "edge"
            or network_policy().internet_allowed
        )
        self.submit.setEnabled(
            free
            and voice_allowed
            and bool(self.sources.toPlainText().strip())
            and (self._checked is None or any(item.info for item in self.items))
        )
        self.submit.setText(
            self.text("batch.enqueue" if self._checked is not None else "batch.check_run")
        )
        self.submit.setToolTip("" if voice_allowed else self.text("network.offline"))

    def _files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.text("batch.files"), "", self.text("batch.video_filter")
        )
        if paths:
            self.sources.appendPlainText("\n".join(paths))

    def _folder(self):
        path = QFileDialog.getExistingDirectory(self, self.text("batch.folder"))
        if path:
            self.sources.appendPlainText(path)

    def _audio(self):
        dialog = AudioOptionsDialog(
            self.pipeline.root,
            self.audio,
            self.target.currentData(),
            "",
            self.text,
            self.pipeline.speech,
            self,
        )
        self._child = dialog
        if dialog.exec() and dialog.saved is not None:
            self.audio = dialog.saved
            self._refresh()
        self._child = None

        dialog.deleteLater()

    def _clip(self):
        dialog = ClipDialog(self.clip, self.text, self)
        self._child = dialog
        if dialog.exec() and dialog.saved is not None:
            self.clip = dialog.saved
            self._refresh()
        self._child = None
        dialog.deleteLater()

    def _prepare(self):
        if self._thread:
            return
        try:
            self.options().validate()
        except WorkflowError as error:
            self._run_after_check = False
            self.status.setText(self.text(error.key, **error.params))
            return
        text = self.sources.toPlainText()
        self._checked = None
        self._checking = text
        self.items = []
        self.table.setRowCount(0)
        self.progress.setValue(0)
        self._thread = QThread(self)
        self._worker = Worker(
            "batch",
            0,
            lambda report, cancel: prepare_batch(text, self.pipeline.downloader, report, cancel),
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._progress)
        self._worker.succeeded.connect(self._ready)
        self._worker.failed.connect(
            lambda kind, token, error: self.status.setText(self.text(error.key, **error.params))
        )
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self._refresh()
        self._thread.start()

    def _progress(self, kind, token, event):
        self.progress.setValue(event.percent or 0)
        self.status.setText(self.text(event.message, **event.params))

    def _ready(self, kind, token, items):
        self.items = items
        self._checked = self._checking
        self._show_items()

    def _show_items(self):
        self.table.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            values = (
                item.source,
                item.info.title if item.info else "—",
                self.text("batch.ready")
                if item.info
                else self.text(item.error.key, **item.error.params),
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                self.table.setItem(row, column, cell)
        if self.items:
            self.status.setText(
                self.text(
                    "batch.checked",
                    ready=sum(bool(item.info) for item in self.items),
                    total=len(self.items),
                )
            )

    def _submit(self):
        if self._thread:
            return
        try:
            self.options().validate()
        except WorkflowError as error:
            self.status.setText(self.text(error.key, **error.params))
            return
        if (
            self.mode.currentData() != "download"
            and self.audio.generate_voice
            and self.audio.engine == "edge"
        ):
            try:
                network_policy().require_internet()
            except WorkflowError as error:
                self.status.setText(self.text(error.key, **error.params))
                self._refresh()
                return
        if self._checked != self.sources.toPlainText():
            self._run_after_check = True
            self._prepare()
            return
        self.submitted.emit([item.info for item in self.items if item.info], self.options())

    def retranslate(self):
        self.setWindowTitle(self.text("batch.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        for combo, prefix in (
            (self.mode, "mode."),
            (self.target, "target."),
            (self.quality, "quality."),
            (self.style, "subtitle_style."),
        ):
            for index in range(combo.count()):
                combo.setItemText(index, self.text(prefix + combo.itemData(index)))
        self.table.setHorizontalHeaderLabels(
            [self.text("batch." + key) for key in ("source", "video", "state")]
        )
        self._show_items()
        if self._child is not None and hasattr(self._child, "retranslate"):
            self._child.retranslate()
        self._refresh()

    def _finished(self):
        self._thread = self._worker = None
        self._refresh()
        run, self._run_after_check = self._run_after_check, False
        if self._pending_close:
            super().reject()
        elif run and self._checked is not None and any(item.info for item in self.items):
            self._submit()

    def done(self, result):
        if self._remember:
            # Losing this convenience file must never block closing the window.
            with suppress(OSError):
                text = self.sources.toPlainText().strip()
                if text and result != self.DialogCode.Accepted:
                    self._draft.parent.mkdir(parents=True, exist_ok=True)
                    self._draft.write_text(text, encoding="utf8")
                else:
                    self._draft.unlink(missing_ok=True)
        super().done(result)

    def reject(self):
        if self._worker:
            self._pending_close = True
            self._worker.cancel.set()
        else:
            super().reject()

    def closeEvent(self, event):
        if self._worker:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)
