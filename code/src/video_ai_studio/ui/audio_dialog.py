"""Review audio choices and listen before explicitly exporting a narrated video."""

from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import Qt, QThread, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import AudioOptions, WorkflowError
from video_ai_studio.licensing.manager import default_manager
from video_ai_studio.media.audio import validate_music
from video_ai_studio.providers.speech import VOICES, SpeechSynthesizer
from video_ai_studio.providers.voice_library import voice_display_name
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.worker import Worker


class AudioOptionsDialog(BrandedDialog):
    def __init__(
        self,
        root: Path,
        options: AudioOptions,
        language: str,
        sample: str,
        text,
        speech: SpeechSynthesizer,
        parent=None,
    ):
        super().__init__(parent)
        self.root, self.text, self.speech = root, text, speech
        self._speakers = options.speakers
        self._voice_id = options.voice_id
        self.target_language = language
        self.authorize = getattr(
            getattr(parent, "_licensing", None), "require_access", default_manager().require_access
        )
        self.saved = None
        self._thread = self._worker = None
        self._pending_close = False
        self.setWindowTitle(text("voice.title"))
        self.resize(730, 750)
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        box = QVBoxLayout(content)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        original = QGroupBox(text("voice.original"))
        form = QFormLayout(original)
        self.mute = QCheckBox(text("voice.mute"))
        self.mute.setChecked(options.mute_original)
        form.addRow(self.mute)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(round(options.original_volume * 100))
        self.volume_label = QLabel()
        volume_row = QHBoxLayout()
        volume_row.addWidget(self.volume, 1)
        volume_row.addWidget(self.volume_label)
        form.addRow(text("voice.volume"), volume_row)
        box.addWidget(original)
        music = QGroupBox(text("music.title"))
        form = QFormLayout(music)
        self.music_enabled = QCheckBox(text("music.enable"))
        self.music_enabled.setChecked(bool(options.music_path))
        form.addRow(self.music_enabled)
        self.music_path = QLineEdit(options.music_path)
        self.music_path.setReadOnly(True)
        self.music_path.setPlaceholderText(text("music.placeholder"))
        self.music_browse = QPushButton(text("music.browse"))
        self.music_remove = QPushButton(text("music.remove"))
        path_row = QHBoxLayout()
        for control in (self.music_path, self.music_browse, self.music_remove):
            path_row.addWidget(control)
        form.addRow(text("music.file"), path_row)
        self.music_volume = QSlider(Qt.Orientation.Horizontal)
        self.music_volume.setRange(0, 100)
        self.music_volume.setValue(round(options.music_volume * 100))
        self.music_volume_label = QLabel()
        music_volume_row = QHBoxLayout()
        music_volume_row.addWidget(self.music_volume, 1)
        music_volume_row.addWidget(self.music_volume_label)
        form.addRow(text("music.volume"), music_volume_row)
        self.music_loop = QCheckBox(text("music.loop"))
        self.music_loop.setChecked(options.music_loop)
        form.addRow(self.music_loop)
        self.music_listen = QPushButton(text("music.listen"))
        form.addRow(self.music_listen)
        music_hint = QLabel(text("music.hint"))
        music_hint.setWordWrap(True)
        form.addRow(music_hint)
        box.addWidget(music)
        narration = QGroupBox(text("voice.narration"))
        form = QFormLayout(narration)
        self.generate = QCheckBox(text("voice.enable"))
        self.generate.setChecked(options.generate_voice)
        form.addRow(self.generate)
        self.engine = QComboBox()
        self.engine.addItem(text("voice.engine.edge"), "edge")
        self.engine.addItem(text("voice.engine.windows"), "windows")
        self.engine.addItem(text("voice.engine.piper"), "piper")
        self.engine.addItem(text("voice.engine.vieneu"), "vieneu")
        self.engine.setCurrentIndex(self.engine.findData(options.engine))
        self.gender = QComboBox()
        self.gender.addItem(text("voice.female"), "female")
        self.gender.addItem(text("voice.male"), "male")
        self.gender.setCurrentIndex(self.gender.findData(options.gender))
        form.addRow(text("voice.engine"), self.engine)
        form.addRow(text("voice.gender"), self.gender)
        self.voice_name = QLineEdit(
            voice_display_name(options.voice_id) or text("voices.automatic")
        )
        self.voice_name.setReadOnly(True)
        self.library_button = QPushButton(text("voices.open"))
        self.automatic_voice = QPushButton(text("voices.automatic"))
        voice_row = QHBoxLayout()
        for widget in (self.voice_name, self.library_button, self.automatic_voice):
            voice_row.addWidget(widget)
        form.addRow(text("voices.column.name"), voice_row)
        self.library_button.clicked.connect(self._open_library)
        self.automatic_voice.clicked.connect(self._reset_voice)
        self.rate = QSpinBox()
        self.rate.setRange(-50, 50)
        self.rate.setSuffix(" %")
        self.rate.setValue(options.rate)
        self.pitch = QSpinBox()
        self.pitch.setRange(-20, 20)
        self.pitch.setSuffix(" %")
        self.pitch.setValue(options.pitch)
        self.pause = QSpinBox()
        self.pause.setRange(0, 1000)
        self.pause.setSingleStep(50)
        self.pause.setSuffix(" ms")
        self.pause.setValue(options.pause_ms)
        form.addRow(text("voice.rate"), self.rate)
        form.addRow(text("voice.pitch"), self.pitch)
        form.addRow(text("voice.pause"), self.pause)
        self.consent = QCheckBox(text("voice.consent"))
        self.consent.setChecked(options.allow_online)
        form.addRow(self.consent)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        form.addRow(self.hint)
        timing = QLabel(text("voice.timing_hint"))
        timing.setWordWrap(True)
        form.addRow(timing)
        box.addWidget(narration)
        self.language = QComboBox()
        for code in VOICES:
            self.language.addItem(code, code)
        self.language.setCurrentIndex(max(0, self.language.findData(language)))
        row = QHBoxLayout()
        row.addWidget(QLabel(text("voice.sample_language")))
        row.addWidget(self.language)
        box.addLayout(row)
        box.addWidget(QLabel(text("voice.sample_label")))
        self.sample = QPlainTextEdit(sample or text("voice.sample"))
        self.sample.setMaximumHeight(85)
        box.addWidget(self.sample)
        row = QHBoxLayout()
        self.listen = QPushButton(text("voice.listen"))
        self.stop = QPushButton(text("voice.stop"))
        self.listen.clicked.connect(self._listen)
        self.stop.clicked.connect(self._stop)
        row.addWidget(self.listen)
        row.addWidget(self.stop)
        row.addStretch()
        # Keep listening controls visible even on a small screen with a scrolled form.
        layout.addLayout(row)
        box.addStretch()
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox()
        self.apply = buttons.addButton(text("voice.apply"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(text("settings.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.player = QMediaPlayer(self)
        self._preview_kind = "voice"
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.errorOccurred.connect(
            lambda *_: self.status.setText(
                text(
                    "music.error" if self._preview_kind == "music" else "voice.error",
                    detail=self.player.errorString(),
                )
            )
        )
        self.generate.toggled.connect(self._toggle_voice)
        self.mute.toggled.connect(self._refresh)
        self.volume.valueChanged.connect(self._refresh)
        self.music_enabled.toggled.connect(self._refresh)
        self.music_volume.valueChanged.connect(self._refresh)
        self.music_browse.clicked.connect(self._browse_music)
        self.music_remove.clicked.connect(self._remove_music)
        self.music_listen.clicked.connect(self._listen_music)
        self.engine.currentIndexChanged.connect(self._reset_voice)
        self.gender.currentIndexChanged.connect(self._reset_voice)
        self.language.currentIndexChanged.connect(self._reset_voice)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self._refresh)
        self._refresh()

    def _options(self):
        if self.music_enabled.isChecked() and not self.music_path.text().strip():
            raise WorkflowError("music.choose_first")
        return AudioOptions(
            mute_original=self.mute.isChecked(),
            original_volume=self.volume.value() / 100,
            generate_voice=self.generate.isChecked(),
            engine=self.engine.currentData(),
            gender=self.gender.currentData(),
            rate=self.rate.value(),
            pitch=self.pitch.value(),
            pause_ms=self.pause.value(),
            allow_online=self.consent.isChecked(),
            music_path=self.music_path.text().strip() if self.music_enabled.isChecked() else "",
            music_volume=self.music_volume.value() / 100,
            music_loop=self.music_loop.isChecked(),
            speakers=self._speakers,
            voice_id=self._voice_id,
        )

    def _reset_voice(self, *_):
        self._voice_id = ""
        self.voice_name.setText(self.text("voices.automatic"))
        self._refresh()

    def _open_library(self):
        if self._thread:
            return
        from video_ai_studio.ui.voice_library_dialog import VoiceLibraryDialog

        try:
            options = self._options()
        except WorkflowError as error:
            self.status.setText(self.text(error.key, **error.params))
            return
        dialog = VoiceLibraryDialog(
            self.root,
            self.text,
            self.speech,
            self,
            options=options,
            language=self.language.currentData(),
            choice_language=self.target_language,
            authorize=self.authorize,
        )
        if dialog.exec() and dialog.chosen:
            entry = dialog.chosen
            for widget, value in (
                (self.engine, entry.engine),
                (self.gender, entry.gender or options.gender),
                (self.language, entry.language),
            ):
                widget.blockSignals(True)
                widget.setCurrentIndex(widget.findData(value))
                widget.blockSignals(False)
            self._voice_id = entry.id
            self.voice_name.setText(entry.name)
            self.consent.setChecked(dialog.consent.isChecked())
            self.generate.setChecked(True)
            self._refresh()

    def _browse_music(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self.text("music.browse"), "", self.text("music.filter")
        )
        if path:
            self.music_path.setText(path)
            self.music_enabled.setChecked(True)
            self._refresh()

    def _remove_music(self):
        self.music_path.clear()
        self.music_enabled.setChecked(False)
        self._refresh()

    def _listen_music(self):
        if self._thread or not self.music_enabled.isChecked() or not self.music_path.text():
            return
        try:
            self.authorize()
        except WorkflowError as error:
            self.status.setText(self.text(error.key, **error.params))
            return
        self.player.stop()
        self.player.setSource(QUrl())
        self._preview_kind = "music"
        path = self.music_path.text()

        def task(report, cancel):
            self.authorize()
            source = validate_music(path, cancel)
            self.authorize()
            return source

        self._start_preview(task)

    def _toggle_voice(self, checked):
        if checked:
            self.mute.setChecked(True)
        self._refresh()

    def _refresh(self, *_):
        free = self._thread is None
        enabled = self.generate.isChecked() and free
        self.mute.setEnabled(free)
        self.volume.setEnabled(free and not self.mute.isChecked())
        self.volume_label.setText(f"{self.volume.value()}%")
        music = self.music_enabled.isChecked() and bool(self.music_path.text())
        self.music_volume_label.setText(f"{self.music_volume.value()}%")
        for control in (self.music_enabled, self.music_browse, self.music_path):
            control.setEnabled(free)
        for control in (self.music_volume, self.music_loop, self.music_listen):
            control.setEnabled(free and music)
        self.music_remove.setEnabled(free and bool(self.music_path.text()))
        if self._preview_kind == "music":
            self.audio.setVolume(self.music_volume.value() / 100)
        self.generate.setEnabled(free)
        self.library_button.setEnabled(free)
        self.automatic_voice.setEnabled(free and bool(self._voice_id))
        for control in (
            self.engine,
            self.gender,
            self.rate,
            self.pitch,
            self.pause,
            self.language,
            self.sample,
            self.listen,
        ):
            control.setEnabled(enabled)
        online = self.engine.currentData() == "edge"
        internet = network_policy().internet_allowed
        self.engine.model().item(self.engine.findData("edge")).setEnabled(internet)
        self.consent.setVisible(online)
        self.consent.setEnabled(enabled and internet)
        self.hint.setText(
            self.text(
                "network.voice_blocked"
                if online and not internet
                else "vieneu.hint"
                if self.engine.currentData() == "vieneu"
                else "voices.piper_hint"
                if self.engine.currentData() == "piper"
                else "voice.online_hint"
                if online
                else "voice.offline_hint"
            )
        )
        self.listen.setEnabled(enabled and (not online or internet))
        self.apply.setEnabled(free and (not self.generate.isChecked() or not online or internet))

    def _listen(self):
        if self._thread:
            return
        try:
            self.authorize()
            options = self._options()
            options.validate()
            if options.engine == "edge":
                network_policy().require_internet()
            sample = self.sample.toPlainText().strip()
            if not sample:
                raise WorkflowError("voice.empty")
        except WorkflowError as exc:
            self.status.setText(self.text(exc.key, **exc.params))
            return
        self.player.stop()
        self._preview_kind = "voice"
        self.audio.setVolume(1.0)
        self.player.setSource(QUrl())
        folder = self.root / "cache" / "voice-preview"
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / f"{uuid4().hex}.wav"
        language = self.language.currentData()

        def task(report, cancel):
            self.authorize()
            self.speech.synthesize(sample, language, options, output, cancel, report=report)
            self.authorize()
            return output

        self._start_preview(task)

    def _start_preview(self, task):
        self._thread = QThread(self)
        self._worker = Worker("voice-preview", 0, task)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._progress)
        self._worker.succeeded.connect(self._ready)
        self._worker.failed.connect(self._failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self.status.setText(
            self.text("music.loading" if self._preview_kind == "music" else "voice.preview_loading")
        )
        self._refresh()
        self._thread.start()

    def _progress(self, kind, token, event):
        if not self._pending_close and event.message:
            self.status.setText(self.text(event.message, **event.params))

    def _ready(self, kind, token, output):
        if not self._pending_close:
            self.audio.setVolume(
                self.music_volume.value() / 100 if self._preview_kind == "music" else 1.0
            )
            self.player.setSource(QUrl.fromLocalFile(str(output)))
            self.player.play()
            self.status.setText(
                self.text(
                    "music.playing" if self._preview_kind == "music" else "voice.preview_ready"
                )
            )

    def _failed(self, kind, token, error):
        self.status.setText(self.text(error.key, **error.params))

    def _finished(self):
        self._thread = self._worker = None
        self._refresh()
        if self._pending_close:
            self.reject()

    def _stop(self):
        self.player.stop()
        if self._worker:
            self._worker.cancel.set()
            self.status.setText(self.text("ai.stopping"))

    def _save(self):
        if self._thread:
            return
        try:
            self.saved = self._options()
            self.saved.validate()
            if self.saved.generate_voice and self.saved.engine == "edge":
                network_policy().require_internet()
        except WorkflowError as exc:
            self.status.setText(self.text(exc.key, **exc.params))
            return
        self.player.stop()
        self.player.setSource(QUrl())
        self.accept()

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
