"""Voice library: inspect, explicitly download, audition and choose a named voice."""

from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from PySide6.QtCore import Qt, QThread, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from video_ai_studio.domain.workflow import AudioOptions, WorkflowError
from video_ai_studio.licensing.manager import default_manager
from video_ai_studio.providers.piper_speech import RUNTIME, supported_platform
from video_ai_studio.providers.voice_library import SUPPORTED_LANGUAGES, VIENEU_SIZE, VoiceLibrary
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.worker import Worker


class VoiceLibraryDialog(BrandedDialog):
    def __init__(
        self,
        root,
        text,
        speech,
        parent=None,
        *,
        options=None,
        language="vi",
        authorize=None,
        selectable=True,
        choice_language=None,
    ):
        super().__init__(parent)
        self.root, self.text, self.speech = Path(root), text, speech
        self.library = VoiceLibrary(root)
        self.options = options or AudioOptions()
        self.authorize = authorize or default_manager().require_access
        self.chosen = None
        self.selectable = selectable
        self.choice_language = choice_language
        self._thread = self._worker = None
        self._pending_close = False
        self._windows = getattr(speech, "_installed", None) or []
        self._message = ("voices.ready", {})
        self.resize(1000, 740)
        layout = QVBoxLayout(self)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        filters.addWidget(self.search, 1)
        self.language = QComboBox()
        self.language.addItem("", "")
        for code in SUPPORTED_LANGUAGES:
            self.language.addItem(code, code)
        self.language.setCurrentIndex(max(0, self.language.findData(language)))
        self.engine = QComboBox()
        for code in ("", "edge", "vieneu", "piper", "windows"):
            self.engine.addItem(code, code)
        self.gender = QComboBox()
        self.gender.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        for code in ("", "female", "male"):
            self.gender.addItem(code, code)
        self.downloaded = QCheckBox()
        for widget in (self.language, self.engine):
            filters.addWidget(widget)
        layout.addLayout(filters)
        additional = QHBoxLayout()
        self.region = QComboBox()
        for code in ("", "north", "central", "south"):
            self.region.addItem(code, code)
        for widget in (self.gender, self.region, self.downloaded):
            additional.addWidget(widget)
        additional.addStretch()
        layout.addLayout(additional)
        row = QHBoxLayout()
        self.refresh_online = QPushButton()
        self.refresh_windows = QPushButton()
        row.addWidget(self.refresh_online)
        row.addWidget(self.refresh_windows)
        layout.addLayout(row)
        self.table = QTableWidget(0, 7)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        self.details = QLabel()
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        self.sample = QPlainTextEdit()
        self.sample.setMaximumHeight(75)
        layout.addWidget(self.sample)
        self.consent = QCheckBox()
        self.consent.setChecked(self.options.allow_online)
        layout.addWidget(self.consent)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        self.download = QPushButton()
        self.listen = QPushButton()
        self.stop = QPushButton()
        self.source = QPushButton()
        self.choose = QPushButton()
        self.choose.setVisible(selectable)
        self.close_button = QPushButton()
        for widget in (self.download, self.listen, self.stop, self.source):
            actions.addWidget(widget)
        layout.addLayout(actions)
        closing = QHBoxLayout()
        closing.addStretch()
        closing.addWidget(self.choose)
        closing.addWidget(self.close_button)
        layout.addLayout(closing)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.errorOccurred.connect(
            lambda *_: self._set_message("voice.error", detail=self.player.errorString())
        )
        self.search.textChanged.connect(self._render)
        for widget in (self.language, self.engine, self.gender, self.region):
            widget.currentIndexChanged.connect(self._render)
        self.language.currentIndexChanged.connect(self._sample_language)
        self.downloaded.toggled.connect(self._render)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.consent.toggled.connect(self._refresh)
        self.refresh_online.clicked.connect(self._refresh_edge)
        self.refresh_windows.clicked.connect(self._scan_windows)
        self.download.clicked.connect(self._download)
        self.listen.clicked.connect(self._listen)
        self.stop.clicked.connect(self._stop)
        self.source.clicked.connect(self._source)
        self.choose.clicked.connect(self._choose)
        self.close_button.clicked.connect(self.reject)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self._refresh)
        self._sample_language()
        self.retranslate()
        if self.options.voice_id:
            for row in range(self.table.rowCount()):
                if (
                    self.table.item(row, 0).data(Qt.ItemDataRole.UserRole).id
                    == self.options.voice_id
                ):
                    self.table.selectRow(row)
                    break

    def _sample_language(self, *_):
        selected = self._selected()
        language = self.language.currentData() or (selected.language if selected else "vi")
        self.sample.setPlainText(
            self.text("voices.sample." + (language if language in SUPPORTED_LANGUAGES else "en"))
        )

    def _selection_changed(self):
        entry = self._selected()
        if entry and not self.sample.document().isModified():
            language = entry.language if entry.language in SUPPORTED_LANGUAGES else "en"
            self.sample.setPlainText(self.text("voices.sample." + language))
        self._refresh()

    def retranslate(self):
        self.setWindowTitle(self.text("voices.title"))
        self.hint.setText(
            self.text("voices.hint")
            + ("\n" + self.text("voices.manage_hint") if not self.selectable else "")
        )
        self.search.setPlaceholderText(self.text("voices.search"))
        self.language.setItemText(0, self.text("voices.all_languages"))
        self.engine.setItemText(0, self.text("voices.all_engines"))
        for index in range(1, self.engine.count()):
            self.engine.setItemText(index, self.text("voice.engine." + self.engine.itemData(index)))
        self.gender.setItemText(0, self.text("voices.all_genders"))
        self.region.setItemText(0, self.text("vieneu.all_regions"))
        for index in range(1, self.region.count()):
            self.region.setItemText(
                index, self.text("vieneu.region." + self.region.itemData(index))
            )
        for index in range(1, self.gender.count()):
            self.gender.setItemText(index, self.text("voice." + self.gender.itemData(index)))
        for widget, key in (
            (self.downloaded, "voices.downloaded_only"),
            (self.refresh_online, "voices.refresh"),
            (self.refresh_windows, "voices.scan_windows"),
            (self.download, "voices.download"),
            (self.listen, "voice.listen"),
            (self.stop, "voice.stop"),
            (self.source, "voices.source"),
            (self.choose, "voices.choose"),
            (self.close_button, "settings.cancel"),
            (self.consent, "voice.consent"),
        ):
            widget.setText(self.text(key))
        self.table.setHorizontalHeaderLabels(
            [
                self.text("voices.column." + key)
                for key in ("name", "language", "region", "gender", "engine", "status", "size")
            ]
        )
        self.status.setText(self.text(self._message[0], **self._message[1]))
        self._render()

    def _selected(self):
        row = self.table.currentRow()
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 else None

    def _ready(self, entry):
        if entry.engine == "vieneu":
            return bool(getattr(self.speech, "vieneu", None) and self.speech.vieneu.ready())
        return entry.engine != "piper" or self.speech.piper.ready(entry.id)

    def _render(self, *_):
        previous = self._selected()
        language, engine, gender = (
            w.currentData() for w in (self.language, self.engine, self.gender)
        )
        query = self.search.text().casefold().strip()
        entries = [
            v
            for v in self.library.entries(self._windows)
            if (not language or v.language == language)
            and (not engine or v.engine == engine)
            and (not gender or v.gender == gender)
            and (not self.region.currentData() or v.region == self.region.currentData())
            and (not query or query in f"{v.id} {v.name} {v.locale}".casefold())
            and (not self.downloaded.isChecked() or v.engine != "edge" and self._ready(v))
        ]
        self.table.blockSignals(True)
        self.table.setRowCount(len(entries))
        selected = -1
        for row, entry in enumerate(entries):
            status = (
                "online"
                if entry.engine == "edge"
                else "installed"
                if self._ready(entry)
                else "available"
            )
            values = (
                entry.name,
                entry.locale,
                self.text("vieneu.region." + entry.region) if entry.region else "—",
                self.text("voice." + entry.gender)
                if entry.gender
                else self.text("voices.unspecified"),
                self.text("voice.engine." + entry.engine),
                self.text("voices." + status),
                self.text("vieneu.shared_size", mb=round(VIENEU_SIZE / 1024**2))
                if entry.engine == "vieneu"
                else f"{entry.size / 1024**2:.1f} MB"
                if entry.size
                else "—",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, entry)
                self.table.setItem(row, column, item)
            if previous and (entry.engine, entry.id) == (previous.engine, previous.id):
                selected = row
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        if entries:
            self.table.selectRow(max(0, selected))
        self.table.blockSignals(False)
        self._selection_changed()

    def _refresh(self, *_):
        entry, free = self._selected(), self._thread is None
        internet = network_policy().internet_allowed
        usable = bool(entry and self._ready(entry) and (entry.engine != "edge" or internet))
        self.refresh_online.setEnabled(free and internet)
        self.refresh_windows.setEnabled(free)
        self.download.setEnabled(
            bool(
                free
                and internet
                and entry
                and entry.engine in {"piper", "vieneu"}
                and supported_platform()
            )
        )
        self.download.setText(
            self.text(
                "voices.repair"
                if entry and entry.engine in {"piper", "vieneu"} and self._ready(entry)
                else "voices.download"
            )
        )
        language_matches = (
            not self.choice_language or entry and entry.language == self.choice_language
        )
        self.choose.setEnabled(bool(free and usable and language_matches))
        self.choose.setToolTip(
            self.text("voices.language_mismatch", language=self.choice_language)
            if entry and not language_matches
            else ""
        )
        self.listen.setEnabled(
            bool(free and usable and (entry.engine != "edge" or self.consent.isChecked()))
        )
        self.source.setEnabled(bool(entry) and internet)
        for widget in (
            self.language,
            self.engine,
            self.gender,
            self.region,
            self.search,
            self.downloaded,
            self.table,
            self.sample,
        ):
            widget.setEnabled(free)
        self.consent.setVisible(bool(entry and entry.engine == "edge"))
        self.consent.setEnabled(free and internet)
        if entry:
            self.details.setText(
                self.text(
                    "voices.details",
                    name=entry.name,
                    license=entry.license,
                    source=urlsplit(entry.source).hostname,
                )
                + (
                    "\n" + self.text("voices.piper_notice", mb=round(RUNTIME.size / 1024**2, 1))
                    if entry.engine == "piper"
                    else "\n"
                    + self.text("vieneu.notice", mb=round(VIENEU_SIZE / 1024**2), count=25)
                    + "\n"
                    + self.text("vieneu.region." + entry.region)
                    + " · "
                    + self.text("vieneu.character." + entry.character)
                    if entry.engine == "vieneu"
                    else ""
                )
            )
            self.source.setToolTip(entry.source)
        else:
            self.details.setText(self.text("voices.no_results"))

    def _set_message(self, key, **params):
        self._message = (key, params)
        self.status.setText(self.text(key, **params))

    def _start(self, action, task):
        if self._thread:
            return
        try:
            self.authorize()
        except WorkflowError as error:
            self._set_message(error.key, **error.params)
            return
        self.player.stop()
        self.player.setSource(QUrl())
        self._action = action
        self._thread = QThread(self)
        self._worker = Worker("voice-library", 0, task)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._progress)
        self._worker.succeeded.connect(self._success)
        self._worker.failed.connect(self._failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self.progress.setValue(0)
        self.progress.setVisible(action == "download")
        self._set_message("voices.working")
        self._refresh()
        self._thread.start()

    def _progress(self, kind, token, event):
        if self._pending_close:
            return
        if event.percent is not None:
            self.progress.setValue(round(event.percent))
        if event.message:
            self._set_message(event.message, **event.params)

    def _success(self, kind, token, result):
        if self._pending_close:
            return
        if self._action == "preview":
            self.player.setSource(QUrl.fromLocalFile(str(result)))
            self.player.play()
            self._set_message("voice.preview_ready")
        elif self._action == "windows":
            self._windows = result
            self._set_message("voices.scanned", count=len(result))
        elif self._action == "catalog":
            self._set_message("voices.scanned", count=result)
        elif self._action == "download" and getattr(self, "_download_engine", "") == "vieneu":
            self._set_message("vieneu.installed")
        else:
            self._set_message("voices.downloaded", name=result)
        self._render()

    def _failed(self, kind, token, error):
        if not self._pending_close:
            self._set_message(error.key, **error.params)

    def _finished(self):
        self._thread = self._worker = None
        self._refresh()
        if self._pending_close:
            self.reject()

    def _refresh_edge(self):
        def task(report, cancel):
            self.authorize()
            return self.library.refresh_edge(cancel)

        self._start("catalog", task)

    def _scan_windows(self):
        def task(report, cancel):
            self.authorize()
            self.speech._installed = None
            return self.speech.windows_voices(cancel)

        self._start("windows", task)

    def _download(self):
        entry = self._selected()
        if not entry or entry.engine not in {"piper", "vieneu"}:
            return
        self._download_engine = entry.engine

        def task(report, cancel):
            self.authorize()
            backend = self.speech.vieneu if entry.engine == "vieneu" else self.speech.piper
            backend.install(entry.id, report, cancel, accepted=True)
            self.authorize()
            return entry.name

        self._start("download", task)

    def _voice_options(self, entry):
        return replace(
            self.options,
            generate_voice=True,
            engine=entry.engine,
            voice_id=entry.id,
            gender=entry.gender or self.options.gender,
            speakers=(),
            allow_online=self.consent.isChecked(),
        )

    def _listen(self):
        entry, sample = self._selected(), self.sample.toPlainText().strip()
        if not entry or not sample:
            self._set_message("voice.empty")
            return
        options = self._voice_options(entry)

        def task(report, cancel):
            self.authorize()
            options.validate()
            folder = self.root / "cache" / "voice-preview"
            folder.mkdir(parents=True, exist_ok=True)
            output = folder / f"{uuid4().hex}.wav"
            self.speech.synthesize(sample, entry.language, options, output, cancel, report=report)
            self.authorize()
            return output

        self._start("preview", task)

    def _source(self):
        entry = self._selected()
        if entry:
            QDesktopServices.openUrl(QUrl(entry.source))

    def _choose(self):
        entry = self._selected()
        if not self.selectable or not entry or self._thread or not self._ready(entry):
            return
        try:
            self.authorize()
            if self.choice_language and entry.language != self.choice_language:
                raise WorkflowError("voices.language_mismatch", language=self.choice_language)
            if entry.engine == "edge":
                network_policy().require_internet()
            self.chosen = entry
        except WorkflowError as error:
            self._set_message(error.key, **error.params)
            return
        self.player.stop()
        self.player.setSource(QUrl())
        self.accept()

    def _stop(self):
        self.player.stop()
        if self._worker:
            self._worker.cancel.set()
            self._set_message("ai.stopping")

    def reject(self):
        self._stop()
        self.player.setSource(QUrl())
        if self._thread:
            self._pending_close = True
            return
        super().reject()

    def closeEvent(self, event):
        if self._thread:
            self.reject()
            event.ignore()
        else:
            self._stop()
            self.player.setSource(QUrl())
            super().closeEvent(event)
