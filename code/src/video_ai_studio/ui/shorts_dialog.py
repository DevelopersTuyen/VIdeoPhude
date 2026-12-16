"""Select, review and export highlights without reprocessing completed clips."""

from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.flow import Material
from video_ai_studio.domain.shorts import (
    ShortCandidate,
    ShortsProject,
    clock_seconds,
    clock_text,
)
from video_ai_studio.domain.workflow import ClipOptions, WorkflowError
from video_ai_studio.services.job_queue import job_context
from video_ai_studio.services.shorts import ShortsService
from video_ai_studio.storage.config import load_settings
from video_ai_studio.ui.content_task import ContentTaskDialog
from video_ai_studio.ui.flow_menu import FlowButton
from video_ai_studio.ui.video_library import VideoLibraryDialog


class ShortsDialog(ContentTaskDialog):
    selected_result = Signal(object)

    def __init__(
        self,
        root,
        text,
        parent=None,
        *,
        gate=None,
        authorize=None,
        service=None,
        transcriber=None,
        downloader=None,
        flow=None,
        run_flow=None,
    ):
        super().__init__(parent, gate=gate, authorize=authorize)
        self.root, self.text = Path(root), text
        self.service = service or ShortsService(
            root, self.authorize, transcriber=transcriber, downloader=downloader
        )
        self._bindings, self._loading, self._results = [], True, []
        self._picker = None
        self._partial = None
        self._validation_error = None
        self._status_key = "shorts.hint"
        try:
            self.project = self.service.store.load()
        except (OSError, ValueError, KeyError, TypeError, WorkflowError):
            self.project = ShortsProject()
        self.resize(1060, 800)
        outer = QVBoxLayout(self)
        content = QWidget()
        body = QVBoxLayout(content)
        row = QHBoxLayout()
        self.choose = self.button("shorts.choose", self._choose)
        row.addWidget(self.choose)
        self.source = QLabel()
        self.source.setTextFormat(Qt.TextFormat.PlainText)
        self.source.setWordWrap(True)
        row.addWidget(self.source, 1)
        body.addLayout(row)
        self.recent = QComboBox()
        self.recent.currentIndexChanged.connect(self._load_recent)
        body.addWidget(self.recent)
        self.automatic = self.button("shorts.automatic", self._automatic)
        self.automatic.setProperty("variant", "primary")
        body.addWidget(self.automatic)
        body.addWidget(self.label("shorts.automatic_hint"))
        form = QFormLayout()
        self.model = QComboBox()
        self.model.addItems(["tiny", "base", "small", "medium", "large-v3"])
        self.model.setCurrentText(load_settings(root).whisper_model)
        self.minimum, self.maximum, self.count = QSpinBox(), QSpinBox(), QSpinBox()
        self.minimum.setRange(1, 180)
        self.maximum.setRange(1, 180)
        self.count.setRange(1, 20)
        self.free_choice = QCheckBox()
        self._bindings.append((self.free_choice.setText, "shorts.free_choice"))
        summary = QHBoxLayout()
        for key, entry in (
            ("shorts.minimum", self.minimum),
            ("shorts.maximum", self.maximum),
            ("shorts.count", self.count),
        ):
            column = QVBoxLayout()
            column.addWidget(self.label(key))
            column.addWidget(entry)
            summary.addLayout(column)
        self.options_box = QGroupBox()
        self.options_box.setCheckable(True)
        self.options_box.setChecked(False)
        self._bindings.append((self.options_box.setTitle, "shorts.options"))
        options_layout = QVBoxLayout(self.options_box)
        options_body = QWidget()
        options = QVBoxLayout(options_body)
        options.addWidget(self.free_choice)
        options.addLayout(summary)
        self.aspect, self.framing, self.size = QComboBox(), QComboBox(), QComboBox()
        self.aspect.addItems(["9:16", "1:1", "16:9", "original"])
        for value in ("blur", "fit", "crop"):
            self.framing.addItem("", value)
        for n in (480, 720, 1080):
            self.size.addItem(str(n), n)
        self.x, self.y = QSpinBox(), QSpinBox()
        for position in (self.x, self.y):
            position.setRange(0, 100)
            position.setSuffix(" %")
        for key, widget in (
            ("shorts.model", self.model),
            ("creation.aspect", self.aspect),
            ("clip.framing", self.framing),
            ("creation.size", self.size),
            ("shorts.x", self.x),
            ("shorts.y", self.y),
        ):
            form.addRow(self.label(key), widget)
        options.addLayout(form)
        self.captions = QCheckBox()
        self._bindings.append((self.captions.setText, "shorts.captions"))
        options.addWidget(self.captions)
        options.addWidget(self.label("shorts.frame_hint"))
        options_layout.addWidget(options_body)
        options_body.hide()
        self.options_box.toggled.connect(options_body.setVisible)
        self.options_box.toggled.connect(
            lambda checked: self.options_box.setMaximumHeight(16777215 if checked else 44)
        )
        self.options_box.setMaximumHeight(44)
        body.addWidget(self.options_box)
        row = QHBoxLayout()
        self.transcribe = self.button("shorts.transcribe", self._transcribe)
        self.analyse = self.button("shorts.suggest", self._suggest)
        self.manual = self.button("shorts.manual", self._manual)
        for button in (self.transcribe, self.analyse, self.manual):
            row.addWidget(button)
        body.addLayout(row)
        body.addWidget(self.label("shorts.review_hint"))
        self.table = QTableWidget(0, 6)
        self.table.setMinimumHeight(190)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for col, width in ((0, 55), (1, 115), (2, 115), (4, 70), (5, 190)):
            self.table.setColumnWidth(col, width)
        self.table.cellChanged.connect(self._changed)
        self.table.itemSelectionChanged.connect(self._selection)
        body.addWidget(self.table)
        self.caption, self.tags = QPlainTextEdit(), QLineEdit()
        self.caption.setMaximumHeight(100)
        self.tags.setMaxLength(500)
        self.caption.textChanged.connect(self._details_changed)
        self.tags.textChanged.connect(self._details_changed)
        form = QFormLayout()
        form.addRow(self.label("publish.caption"), self.caption)
        form.addRow(self.label("publish.hashtags"), self.tags)
        body.addLayout(form)
        row = QHBoxLayout()
        self.remove = self.button("shorts.remove", self._remove)
        self.source_preview = self.button("shorts.source_preview", self._source_preview)
        self.cut_preview = self.button("shorts.cut_preview", self._cut_preview)
        row.addWidget(self.remove)
        row.addWidget(self.cut_preview)
        row.addWidget(self.source_preview)
        body.addLayout(row)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        self.content = content
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.progress = QProgressBar()
        outer.addWidget(self.progress)
        row = QHBoxLayout()
        self.export_button = self.button("shorts.export", self._export)
        self.outputs = QComboBox()
        self.preview = self.button("creation.preview", self._preview)
        self.use = self.button("shorts.open_editor", self._use)
        for widget in (self.export_button, self.outputs, self.preview, self.use):
            row.addWidget(widget)
        self.next = None
        if flow is not None:
            self.next = FlowButton(text, flow, self._next_groups, run_flow)
            self.next.setProperty("variant", "primary")
            self._bindings.append((self.next.setText, "flow.continue"))
            row.addWidget(self.next)
        outer.addLayout(row)
        row = QHBoxLayout()
        self.stop = self.button("workflow.cancel", self.stop_task)
        row.addWidget(self.stop)
        row.addWidget(self.button("publish.close", self.reject))
        outer.addLayout(row)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._save)
        for item in (self.minimum, self.maximum, self.count, self.x, self.y):
            item.valueChanged.connect(self._changed)
        for item in (self.aspect, self.framing, self.size):
            item.currentIndexChanged.connect(self._changed)
        self.captions.toggled.connect(self._changed)
        self.free_choice.toggled.connect(self._changed)
        self._populate()
        self._reload_recent()
        self.retranslate()

    @property
    def busy(self):
        return super().busy or bool(self._picker and self._picker.busy)

    def button(self, key, callback):
        button = QPushButton()
        button.setProperty("variant", "secondary")
        button.setAutoDefault(False)
        button.clicked.connect(callback)
        self._bindings.append((button.setText, key))
        return button

    def label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        self._bindings.append((label.setText, key))
        return label

    def _read(self):
        clips = []
        for row in range(self.table.rowCount()):
            cells = [self.table.item(row, col) for col in range(6)]
            old = next(
                c for c in self.project.clips if c.id == cells[0].data(Qt.ItemDataRole.UserRole)
            )
            # The table shows rounded times: an untouched cell keeps its exact value.
            start, end = (
                value if cell.text() == clock_text(value) else clock_seconds(cell.text())
                for cell, value in ((cells[1], old.start), (cells[2], old.end))
            )
            title = cells[3].text()
            clips.append(
                replace(
                    old,
                    start=start,
                    end=end,
                    title=title,
                    selected=cells[0].checkState() == Qt.CheckState.Checked,
                    kept=old.kept or (start, end, title) != (old.start, old.end, old.title),
                )
            )
        project = replace(
            self.project,
            clips=tuple(clips),
            minimum=self.minimum.value(),
            maximum=self.maximum.value(),
            count=self.count.value(),
            captions=self.captions.isChecked(),
            auto=self.free_choice.isChecked(),
            frame=ClipOptions(
                aspect=self.aspect.currentText(),
                framing=self.framing.currentData(),
                size=self.size.currentData(),
                position_x=self.x.value(),
                position_y=self.y.value(),
            ),
        )
        project.validate()
        return project

    def _changed(self, *_):
        if self._loading:
            return
        try:
            self.project = self._read()
            self._validation_error = None
            self._timer.start()
        except (ValueError, StopIteration, WorkflowError):
            self._validation_error = WorkflowError("shorts.invalid")
        self.refresh()

    def _save(self):
        self._timer.stop()
        # While an automatic run advances, its saved steps are newer than what is on screen.
        if self._validation_error or self._partial is not None:
            return
        try:
            self.service.store.save(self.project)
        except (OSError, WorkflowError) as error:
            self._task_error = (
                error
                if isinstance(error, WorkflowError)
                else WorkflowError("error.draft", detail=str(error))
            )
            self.refresh()

    def _populate(self):
        self._loading = True
        p = self.project
        self.source.setText(p.title + (f" · {clock_text(p.duration)}" if p.source else ""))
        self.source.setToolTip(p.source)
        for item, value in (
            (self.minimum, p.minimum),
            (self.maximum, p.maximum),
            (self.count, p.count),
            (self.x, p.frame.position_x),
            (self.y, p.frame.position_y),
        ):
            item.setValue(value)
        self.aspect.setCurrentText(p.frame.aspect)
        self.size.setCurrentIndex(self.size.findData(p.frame.size))
        self.framing.setCurrentIndex(self.framing.findData(p.frame.framing))
        self.captions.setChecked(p.captions)
        self.free_choice.setChecked(p.auto)
        self.table.setRowCount(len(p.clips))
        for row, clip in enumerate(p.clips):
            for col, value in enumerate(
                (
                    "",
                    clock_text(clip.start),
                    clock_text(clip.end),
                    clip.title,
                    str(clip.score) if clip.score is not None else "—",
                    clip.reason,
                )
            ):
                cell = QTableWidgetItem(value)
                if col in (0, 4, 5):
                    cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if col == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, clip.id)
                    cell.setFlags(cell.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    cell.setCheckState(
                        Qt.CheckState.Checked if clip.selected else Qt.CheckState.Unchecked
                    )
                cell.setToolTip(value)
                self.table.setItem(row, col, cell)
        self._loading = False
        self._validation_error = None
        if p.clips:
            self.table.setCurrentCell(0, 3)
        self._selection()
        self.refresh()

    def _selection(self):
        if self._loading:
            return
        row = self.table.currentRow()
        self._loading = True
        clip = self.project.clips[row] if 0 <= row < len(self.project.clips) else None
        self.caption.setPlainText(clip.caption if clip else "")
        self.tags.setText(clip.hashtags if clip else "")
        self._loading = False
        self.refresh()

    def _details_changed(self):
        if self._loading:
            return
        row = self.table.currentRow()
        if 0 <= row < len(self.project.clips):
            clips = list(self.project.clips)
            clips[row] = replace(
                clips[row],
                caption=self.caption.toPlainText(),
                hashtags=self.tags.text(),
                kept=True,
            )
            self.project = replace(self.project, clips=tuple(clips))
            self._changed()

    def _choose(self):
        picker = VideoLibraryDialog(self.root, self.text, self)
        self._picker = picker
        try:
            picker.exec()
            if picker.video:
                self.use_source(picker.video)
        finally:
            self._picker = None
            picker.deleteLater()

    def use_source(self, source):
        """A video file or link handed over by the picker or by another function."""
        if self.busy:
            raise WorkflowError("content.waiting")
        self._save()

        def task(report, cancel):
            with job_context(self.gate, "shorts-source") if self.gate else nullcontext():
                return self.service.source(source, report, cancel)

        self.run_task(task, self._loaded)

    def _automatic(self):
        if not self.project.source:
            self._choose()
            return
        self._save()
        project, model = self.project, self.model.currentText()
        self._partial = None

        def keep(value):
            self._partial = value

        def task(report, cancel):
            with job_context(self.gate, "shorts-" + project.id) if self.gate else nullcontext():
                return self.service.auto(
                    project,
                    model,
                    report,
                    cancel,
                    ai_slot=lambda: self.ai_slot(report, cancel),
                    saved=keep,
                )

        def done(value):
            finished, results = value
            self._partial = None
            self.project = finished
            self._populate()
            self._exported(results)

        self.run_task(task, done)

    def _task_finished(self):
        # Stopped or failed half-way: show the steps that did finish instead of losing them.
        partial, self._partial = self._partial, None
        if partial is not None and not self._pending_close:
            self.project = partial
            self._populate()
        super()._task_finished()

    def _next_groups(self):
        videos = [
            Material("video", str(result.export_path), result.info.title)
            for result in self._results
        ]
        index = self.outputs.currentIndex()
        groups = [(self.text("flow.all", count=len(videos)), videos, ("shorts",))]
        if len(videos) > 1 and 0 <= index < len(videos):
            groups.append(
                (
                    self.text("flow.only", title=videos[index].title),
                    [videos[index]],
                    ("shorts",),
                )
            )
        return groups

    def _loaded(self, project):
        self.project = project
        self._status_key = "shorts.reused" if project.cues else "shorts.hint"
        self._results = []
        self.outputs.clear()
        self._populate()
        self._reload_recent()

    def _reload_recent(self):
        self.recent.blockSignals(True)
        self.recent.clear()
        self.recent.addItem(self.text("shorts.recent"), "")
        for item in self.service.store.recent():
            self.recent.addItem(item["title"], item["id"])
        self.recent.blockSignals(False)

    def _load_recent(self, index):
        if self._loading or self.busy or not self.recent.itemData(index):
            return
        try:
            self._save()
            self._loaded(self.service.store.load(self.recent.itemData(index)))
        except (OSError, ValueError, WorkflowError):
            self._task_error = WorkflowError("shorts.invalid")
            self.refresh()

    def _transcribe(self):
        self._save()
        project, model = self.project, self.model.currentText()

        def task(report, cancel):
            with job_context(self.gate, "shorts-" + project.id) if self.gate else nullcontext():
                return self.service.transcribe(project, model, report, cancel)

        self.run_task(task, self._loaded)

    def _suggest(self):
        self._save()
        project = self.project
        self.run_task(
            lambda report, cancel: self.service.suggest(project, report, cancel),
            self._suggested,
            ai=True,
        )

    def _suggested(self, project):
        self.project = project
        self._status_key = (
            "shorts.review_partial" if self.service.skipped_parts else "shorts.review"
        )
        self._populate()

    def _manual(self):
        if self._validation_error or not self.project.duration or len(self.project.clips) >= 100:
            return
        clip = ShortCandidate(
            end=min(self.project.maximum, self.project.duration),
            title=self.project.title,
            kept=True,
        )
        self.project = replace(self.project, clips=(*self.project.clips, clip))
        self._populate()
        self.table.setCurrentCell(len(self.project.clips) - 1, 1)
        self._save()

    def _remove(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.project.clips):
            self.project = replace(
                self.project, clips=tuple(c for i, c in enumerate(self.project.clips) if i != row)
            )
            self._populate()
            self._save()

    def _source_preview(self):
        if self.project.source:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.project.source))

    def _cut_preview(self):
        row = self.table.currentRow()
        if self._validation_error or not 0 <= row < len(self.project.clips):
            return
        project, clip = self.project, self.project.clips[row]

        def task(report, cancel):
            with job_context(self.gate, "shorts-" + project.id) if self.gate else nullcontext():
                return self.service.preview(project, clip, report, cancel)

        self.run_task(task, lambda path: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))

    def _export(self):
        self._save()
        project = self.project

        def task(report, cancel):
            with job_context(self.gate, "shorts-" + project.id) if self.gate else nullcontext():
                return self.service.export(project, report, cancel)

        self.run_task(task, self._exported)

    def _exported(self, results):
        self._results = results
        self.outputs.clear()
        for result in results:
            self.outputs.addItem(result.info.title, result.output_dir)
        self._status_key = "shorts.done_partial" if self.service.skipped_parts else "shorts.done"

    def _preview(self):
        index = self.outputs.currentIndex()
        if 0 <= index < len(self._results):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._results[index].export_path)))

    def _use(self):
        if self.outputs.currentData():
            self.selected_result.emit(self.outputs.currentData())

    def refresh(self, *_):
        if not hasattr(self, "export_button"):
            return
        free = not self.busy and not self._pending_close
        valid = free and not self._validation_error
        self.content.setEnabled(free)
        self.automatic.setEnabled(valid)
        for entry in (self.minimum, self.maximum, self.count):
            entry.setEnabled(not self.free_choice.isChecked())
        if self.next is not None:
            self.next.setEnabled(free and self.next.usable())
        self.transcribe.setEnabled(valid and bool(self.project.source) and not self.project.cues)
        self.analyse.setEnabled(valid and bool(self.project.cues))
        self.manual.setEnabled(valid and bool(self.project.duration))
        self.export_button.setEnabled(valid and any(c.selected for c in self.project.clips))
        self.remove.setEnabled(free and self.table.currentRow() >= 0)
        self.cut_preview.setEnabled(valid and self.table.currentRow() >= 0)
        self.preview.setEnabled(free and bool(self._results))
        self.use.setEnabled(free and bool(self._results))
        self.outputs.setEnabled(free)
        self.stop.setVisible(self.busy)
        self.progress.setVisible(self.busy)
        message = (
            self.text(self._status_key, count=self.service.skipped_parts)
            if self._status_key.endswith("_partial")
            else self.text(self._status_key)
        )
        error = self._validation_error or self._task_error
        if error:
            message = self.text(error.key, **error.params)
        elif self.busy and self._progress_event:
            event = self._progress_event
            self.progress.setRange(0, 100 if event.percent is not None else 0)
            if event.percent is not None:
                self.progress.setValue(event.percent)
            message = self.text(event.message, **event.params) if event.message else message
        self.status.setText(message)

    def retranslate(self):
        self.setWindowTitle(self.text("shorts.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        for index in range(self.framing.count()):
            self.framing.setItemText(index, self.text("shorts." + self.framing.itemData(index)))
        self.table.setHorizontalHeaderLabels(
            [
                self.text("shorts." + key)
                for key in ("select", "start", "end", "name", "score", "reason")
            ]
        )
        if self.recent.count():
            self.recent.setItemText(0, self.text("shorts.recent"))
        self.refresh()

    def reject(self):
        self._save()
        if self._picker and self._picker.busy:
            self._picker.reject()
            QTimer.singleShot(100, self.reject)
            return
        super().reject()
