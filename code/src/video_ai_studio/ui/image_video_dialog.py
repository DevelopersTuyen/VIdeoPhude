"""Reviewed OCR/translation and a local image-to-narration video workspace."""

import json
from contextlib import nullcontext
from dataclasses import asdict, replace
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QDateTime, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QImage
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.image_video import (
    ImageRect,
    ImageScene,
    ImageVideoProject,
    comment_layout,
    image_project,
)
from video_ai_studio.domain.workflow import AudioOptions, WorkflowError
from video_ai_studio.media.image_video import load_image
from video_ai_studio.providers.image_reader import OllamaImageReader
from video_ai_studio.providers.voice_library import voice_display_name
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.image_video import ImageVideoService
from video_ai_studio.services.job_queue import job_context
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import write_json
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.content_task import ContentTaskDialog
from video_ai_studio.ui.image_video_canvas import ImageVideoCanvas


class ImageVideoDialog(ContentTaskDialog):
    selected_result = Signal(object)

    def __init__(
        self, root, speech, text, parent=None, *, gate=None, authorize=None, service=None, models=()
    ):
        super().__init__(parent, gate=gate, authorize=authorize)
        self.root, self.speech, self.text = Path(root), speech, text
        self.service = service or ImageVideoService(root, speech, self.authorize)
        self._bindings, self._loading, self._current = [], True, -1
        self._project = comment_layout(
            ImageVideoProject(
                title=text("image_video.default_title"), model=load_settings(self.root).ollama_model
            )
        )
        self._directory = self._result = None
        self._preview_paths, self._preview_pending = None, False
        self._draft = self.root / "cache" / "image-video-draft.json"
        self._draft_timer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.setInterval(500)
        self._draft_timer.timeout.connect(self._save_draft)
        self.idle.connect(self._after_task)
        self.resize(
            min(1180, self.screen().availableGeometry().width() - 40),
            min(930, self.screen().availableGeometry().height() - 60),
        )
        outer = QVBoxLayout(self)
        outer.addWidget(self._label("image_video.hint"))
        header = QHBoxLayout()
        self.title = QLineEdit()
        header.addWidget(self._label("image_video.name"))
        header.addWidget(self.title, 1)
        self.new_project_button = self._button("image_video.new_project", self._new_project)
        header.addWidget(self.new_project_button)
        self.open_project_button = self._button("image_video.open_project", self._open_project)
        self.save_project_button = self._button("image_video.save_project", self._save_project)
        header.addWidget(self.open_project_button)
        self.recent_menu = QMenu(self)
        self.recent_menu.aboutToShow.connect(self._list_recent)
        self.recent_button = QPushButton()
        self.recent_button.setMenu(self.recent_menu)
        self._bindings.append((self.recent_button.setText, "image_video.recent"))
        header.addWidget(self.recent_button)
        header.addWidget(self.save_project_button)
        outer.addLayout(header)
        self.editor_panel = QWidget()
        self.editor_panel.setProperty("artworkSurface", True)
        body = QVBoxLayout(self.editor_panel)
        body.setContentsMargins(0, 0, 0, 0)
        assets = QFormLayout()
        self.asset_paths = {}
        for field in ("background", "base"):
            row = QHBoxLayout()
            line = QLineEdit()
            line.setReadOnly(True)
            self.asset_paths[field] = line
            row.addWidget(line, 1)
            row.addWidget(
                self._button("workflow.file", lambda checked=False, field=field: self._asset(field))
            )
            row.addWidget(
                self._button(
                    "image_video.clear",
                    lambda checked=False, field=field: self._set_asset(field, ""),
                )
            )
            assets.addRow(self._label("image_video." + field), row)
        body.addLayout(assets)
        self.workspace_splitter = QSplitter(Qt.Orientation.Vertical)
        body.addWidget(self.workspace_splitter, 1)
        top = QSplitter(Qt.Orientation.Horizontal)
        self.canvas = ImageVideoCanvas()
        self.canvas.moved.connect(self._move_rect)
        top.addWidget(self.canvas)
        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_box = QWidget()
        settings_box.setProperty("artworkSurface", True)
        settings_form = QFormLayout(settings_box)
        self.comment_preset = self._button("image_video.comment_preset", self._apply_comment_layout)
        settings_form.addRow(self.comment_preset)
        self.aspect = self._combo(("9:16", "16:9", "1:1"))
        self.size = QComboBox()
        for size in (480, 720, 1080):
            self.size.addItem(str(size), size)
        settings_form.addRow(self._label("clip.aspect"), self.aspect)
        settings_form.addRow(self._label("clip.size"), self.size)
        self.base_fit = self._combo(("contain", "cover"))
        settings_form.addRow(self._label("image_video.base_fit"), self.base_fit)
        self.layer = self._combo(("base", "scene"))
        self.layer.setCurrentIndex(self.layer.findData("scene"))
        settings_form.addRow(self._label("image_video.layer"), self.layer)
        self.per_image = QCheckBox()
        self._bindings.append((self.per_image.setText, "image_video.per_image"))
        self.per_image.toggled.connect(self._per_image_changed)
        settings_form.addRow(self.per_image)
        self.rect_controls = {}
        for field in ("x", "y", "width", "height"):
            spin = QSpinBox()
            spin.setRange(0 if field in {"x", "y"} else 5, 95 if field in {"x", "y"} else 100)
            spin.setSuffix(" %")
            self.rect_controls[field] = spin
            settings_form.addRow(self._label("image_video." + field), spin)
            spin.valueChanged.connect(self._rect_changed)
        self.gap = QDoubleSpinBox()
        self.gap.setRange(0, 5)
        self.gap.setDecimals(2)
        settings_form.addRow(self._label("image_video.gap"), self.gap)
        self.intro = QDoubleSpinBox()
        self.intro.setRange(0, 10)
        self.intro.setDecimals(2)
        settings_form.addRow(self._label("image_video.intro"), self.intro)
        self.text_scope = self._combo(("body", "all"))
        settings_form.addRow(self._label("image_video.text_scope"), self.text_scope)
        settings_form.addRow(self._label("image_video.layout_hint"))
        settings_scroll.setWidget(settings_box)
        top.addWidget(settings_scroll)
        top.setSizes([760, 330])
        self.workspace_splitter.addWidget(top)
        bottom = QSplitter(Qt.Orientation.Horizontal)
        list_box = QWidget()
        list_box.setProperty("artworkSurface", True)
        list_layout = QVBoxLayout(list_box)
        list_layout.setContentsMargins(0, 0, 0, 0)
        self.scenes = QListWidget()
        self.scenes.currentRowChanged.connect(self._select_scene)
        list_layout.addWidget(self.scenes, 1)
        row = QHBoxLayout()
        row.addWidget(self._button("image_video.add", self._add_images))
        row.addWidget(self._button("image_video.remove", self._remove_scene))
        row.addWidget(self._button("image_video.up", lambda: self._reorder(-1)))
        row.addWidget(self._button("image_video.down", lambda: self._reorder(1)))
        list_layout.addLayout(row)
        bottom.addWidget(list_box)
        text_box = QWidget()
        text_box.setProperty("artworkSurface", True)
        text_layout = QVBoxLayout(text_box)
        text_layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.original, self.spoken = QPlainTextEdit(), QPlainTextEdit()
        self.tabs.addTab(self.original, "")
        self.tabs.addTab(self.spoken, "")
        text_layout.addWidget(self.tabs, 1)
        options = QHBoxLayout()
        self.mode = self._combo(("original", "translate"))
        self.language = self._combo(("vi", "en", "zh", "ja", "ko"))
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(list(dict.fromkeys([self._project.model, *models])))
        options.addWidget(self.mode)
        options.addWidget(self.language)
        options.addWidget(self.model, 1)
        self.check_model = self._button("image_video.check_model", self._check_model)
        options.addWidget(self.check_model)
        text_layout.addLayout(options)
        actions = QHBoxLayout()
        self.read_one = self._button("image_video.read_one", lambda: self._read_images(False))
        self.read_all = self._button("image_video.read_all", lambda: self._read_images(True))
        self.use_text = self._button("image_video.use_text", self._use_text)
        for button in (self.read_one, self.read_all, self.use_text):
            actions.addWidget(button)
        text_layout.addLayout(actions)
        text_layout.addWidget(self._label("image_video.text_hint"))
        bottom.addWidget(text_box)
        bottom.setSizes([300, 800])
        self.workspace_splitter.addWidget(bottom)
        self.workspace_splitter.setSizes([330, 260])
        voice_box = QGroupBox()
        self._bindings.append((voice_box.setTitle, "image_video.voice"))
        voice = QHBoxLayout(voice_box)
        self.engine = self._combo(("edge", "windows", "piper", "vieneu"))
        self.gender = self._combo(("female", "male"))
        voice.addWidget(self.engine)
        voice.addWidget(self.gender)
        self.rate = QSpinBox()
        self.rate.setRange(-50, 50)
        self.rate.setSuffix(" %")
        voice.addWidget(self._label("voice.rate"))
        voice.addWidget(self.rate)
        self.pause = QSpinBox()
        self.pause.setRange(0, 1000)
        self.pause.setSuffix(" ms")
        voice.addWidget(self._label("voice.pause"))
        voice.addWidget(self.pause)
        self.listen = self._button("voice.listen", self._listen)
        voice.addWidget(self.listen)
        body.addWidget(voice_box)
        self.voice_library_button = self._button("voices.open", self._open_voice_library)
        body.addWidget(self.voice_library_button)
        self.consent = QCheckBox()
        self._bindings.append((self.consent.setText, "image_video.consent"))
        body.addWidget(self.consent)
        self.voice_hint = QLabel()
        self.voice_hint.setWordWrap(True)
        body.addWidget(self.voice_hint)
        self.editor_scroll = QScrollArea()
        self.editor_scroll.setWidgetResizable(True)
        self.editor_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.editor_scroll.setProperty("artworkSurface", True)
        self.editor_scroll.viewport().setProperty("artworkSurface", True)
        self.editor_scroll.setWidget(self.editor_panel)
        outer.addWidget(self.editor_scroll, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        outer.addWidget(self.progress)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        actions = QHBoxLayout()
        self.export_button = self._button("image_video.export", self._export)
        self.stop_button = self._button("workflow.cancel", self.stop_task)
        self.open_video = self._button(
            "result.video",
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._result.export_path))),
        )
        self.open_folder = self._button(
            "result.folder",
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._result.output_dir))),
        )
        self.use_result = self._button("image_video.use_result", self._use_result)
        self.close_button = self._button("settings.cancel", self.reject)
        for button in (
            self.export_button,
            self.stop_button,
            self.open_video,
            self.open_folder,
            self.use_result,
            self.close_button,
        ):
            actions.addWidget(button)
        outer.addLayout(actions)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.errorOccurred.connect(
            lambda *_: self._show_error(
                WorkflowError("preview.error", detail=self.player.errorString())
            )
        )
        self.title.textChanged.connect(self._changed)
        self.original.textChanged.connect(self._texts_changed)
        self.spoken.textChanged.connect(self._texts_changed)
        for combo in (self.language, self.engine, self.gender):
            combo.currentIndexChanged.connect(self._reset_voice)
        for combo in (
            self.aspect,
            self.size,
            self.mode,
            self.language,
            self.engine,
            self.gender,
            self.base_fit,
            self.text_scope,
        ):
            combo.currentIndexChanged.connect(self._changed)
        self.model.currentTextChanged.connect(self._changed)
        for spin in (self.rate, self.pause, self.gap, self.intro):
            spin.valueChanged.connect(self._changed)
        self.consent.toggled.connect(self._changed)
        self.layer.currentIndexChanged.connect(self._layer_changed)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self.refresh)
        self._load_draft()
        self._populate()
        self.retranslate()
        self.refresh()
        QTimer.singleShot(0, self._reload_preview)

    def _label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        self._bindings.append((label.setText, key))
        return label

    def _button(self, key, action):
        button = QPushButton()
        button.clicked.connect(action)
        self._bindings.append((button.setText, key))
        return button

    @staticmethod
    def _combo(values):
        combo = QComboBox()
        for value in values:
            combo.addItem("", value)
        return combo

    def retranslate(self):
        self.setWindowTitle(self.text("image_video.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        self.tabs.setTabText(0, self.text("image_video.original"))
        self.tabs.setTabText(1, self.text("image_video.spoken"))
        for combo, prefix in (
            (self.layer, "image_video."),
            (self.mode, "image_video.mode_"),
            (self.language, "target."),
            (self.engine, "voice.engine."),
            (self.gender, "voice."),
            (self.base_fit, "image_video.fit_"),
            (self.text_scope, "image_video.scope_"),
        ):
            for index in range(combo.count()):
                combo.setItemText(index, self.text(prefix + combo.itemData(index)))
        for index in range(self.aspect.count()):
            self.aspect.setItemText(index, self.aspect.itemData(index))
        self.canvas.setToolTip(self.text("image_video.drag_hint"))
        self.model.setToolTip(self.text("image_video.model_hint"))
        self.language.setToolTip(self.text("image_video.language_hint"))
        self.refresh()

    def _populate(self):
        self._loading = True
        p = self._project
        self.title.setText(p.title)
        for field, line in self.asset_paths.items():
            line.setText(getattr(p, field))
        for combo, value in (
            (self.aspect, p.aspect),
            (self.size, p.size),
            (self.mode, "translate" if p.translate else "original"),
            (self.language, p.language),
            (self.engine, p.audio.engine),
            (self.gender, p.audio.gender),
            (self.base_fit, p.base_fit),
            (self.text_scope, p.text_scope),
        ):
            combo.setCurrentIndex(combo.findData(value))
        self.model.setCurrentText(p.model)
        self.rate.setValue(p.audio.rate)
        self.pause.setValue(p.audio.pause_ms)
        self.gap.setValue(p.gap)
        self.intro.setValue(p.intro)
        self.consent.setChecked(p.audio.allow_online)
        self._current = -1
        self.scenes.clear()
        for index, scene in enumerate(p.scenes):
            self.scenes.addItem(f"{index + 1:02d} · {Path(scene.image).name}")
        self._loading = False
        if p.scenes:
            self.scenes.setCurrentRow(0)
        else:
            self.original.clear()
            self.spoken.clear()
            self.canvas.scene = ""
        self._layer_changed()
        self._changed()

    def _values(self):
        return replace(
            self._project,
            title=self.title.text(),
            aspect=self.aspect.currentData(),
            size=self.size.currentData(),
            language=self.language.currentData(),
            translate=self.mode.currentData() == "translate",
            model=self.model.currentText().strip(),
            gap=self.gap.value(),
            intro=self.intro.value(),
            base_fit=self.base_fit.currentData(),
            text_scope=self.text_scope.currentData(),
            audio=AudioOptions(
                generate_voice=True,
                engine=self.engine.currentData(),
                gender=self.gender.currentData(),
                rate=self.rate.value(),
                pause_ms=self.pause.value(),
                allow_online=self.consent.isChecked(),
                voice_id=self._project.audio.voice_id,
            ),
        )

    def _reset_voice(self, *_):
        if not self._loading:
            self._project = replace(self._project, audio=replace(self._project.audio, voice_id=""))

    def _open_voice_library(self):
        if self.busy:
            return
        from video_ai_studio.ui.voice_library_dialog import VoiceLibraryDialog

        dialog = VoiceLibraryDialog(
            self.root,
            self.text,
            self.speech,
            self,
            options=self._values().audio,
            language=self.language.currentData(),
            authorize=self.authorize,
        )
        if dialog.exec() and dialog.chosen:
            entry = dialog.chosen
            for widget, value in (
                (self.engine, entry.engine),
                (self.gender, entry.gender or self.gender.currentData()),
                (self.language, entry.language),
            ):
                widget.blockSignals(True)
                widget.setCurrentIndex(widget.findData(value))
                widget.blockSignals(False)
            self._project = replace(
                self._project, audio=replace(self._project.audio, voice_id=entry.id)
            )
            self.consent.setChecked(dialog.consent.isChecked())
            self._changed()

    def _changed(self, *_):
        if self._loading:
            return
        self._project = self._values()
        self._task_error = None
        self.canvas.project = self._project
        self.canvas.scene_rect = (
            self._project.scenes[self._current].rect
            if 0 <= self._current < len(self._project.scenes)
            else None
        )
        self.canvas.update()
        self._draft_timer.start()
        self.refresh()

    def _texts_changed(self):
        if self._loading or self._current < 0:
            return
        scenes = list(self._project.scenes)
        scenes[self._current] = replace(
            scenes[self._current],
            original=self.original.toPlainText(),
            text=self.spoken.toPlainText(),
        )
        self._project = replace(self._project, scenes=tuple(scenes))
        self._changed()

    def _select_scene(self, row):
        if self._loading:
            return
        if hasattr(self, "player"):
            self.player.stop()
            self.player.setSource(QUrl())
        self._current = row
        self._loading = True
        scene = self._project.scenes[row] if 0 <= row < len(self._project.scenes) else None
        self.original.setPlainText(scene.original if scene else "")
        self.spoken.setPlainText(scene.text if scene else "")
        self._loading = False
        self.canvas.scene = scene.image if scene else ""
        self._layer_changed()
        self._preview_pending = True
        self._reload_preview()
        self.refresh()

    def _asset(self, field):
        path, _ = QFileDialog.getOpenFileName(
            self, self.text("image_video." + field), "", self.text("image_video.filter")
        )
        if path:
            self._set_asset(field, path)

    def _set_asset(self, field, path):
        self._project = replace(self._project, **{field: path})
        self.asset_paths[field].setText(path)
        self._changed()
        self._preview_paths = None
        self._preview_pending = True
        self._reload_preview()

    def _add_images(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.text("image_video.add"), "", self.text("image_video.filter")
        )
        if paths:
            self.add_images(paths)

    def add_images(self, paths):
        if len(paths) + len(self._project.scenes) > 100:
            self._show_error(WorkflowError("image_video.invalid"))
            return
        self._project = replace(
            self._project,
            scenes=self._project.scenes
            + tuple(ImageScene(str(Path(path).resolve())) for path in paths),
        )
        self._populate()

    def _remove_scene(self):
        if self._current >= 0:
            scenes = list(self._project.scenes)
            scenes.pop(self._current)
            self._project = replace(self._project, scenes=tuple(scenes))
            self._populate()

    def _reorder(self, delta):
        row = self._current
        if 0 <= row + delta < len(self._project.scenes):
            scenes = list(self._project.scenes)
            scenes[row], scenes[row + delta] = scenes[row + delta], scenes[row]
            self._project = replace(self._project, scenes=tuple(scenes))
            self._populate()
            self.scenes.setCurrentRow(row + delta)

    def _layer_changed(self, *_):
        layer = self.layer.currentData() or "base"
        self.canvas.layer = layer
        scene = (
            self._project.scenes[self._current]
            if 0 <= self._current < len(self._project.scenes)
            else None
        )
        self.canvas.scene_rect = scene.rect if scene else None
        blocked = self.per_image.blockSignals(True)
        self.per_image.setChecked(scene is not None and scene.rect is not None)
        self.per_image.blockSignals(blocked)
        self.per_image.setVisible(layer == "scene")
        self.per_image.setEnabled(scene is not None)
        rect = (
            self._project.base_rect
            if layer == "base"
            else (self.canvas.scene_rect or self._project.scene_rect)
        )
        for field, spin in self.rect_controls.items():
            blocked = spin.blockSignals(True)
            spin.setValue(getattr(rect, field))
            spin.blockSignals(blocked)
        self.canvas.project = self._project
        self.canvas.update()

    def _rect_changed(self, *_):
        if self._loading:
            return
        values = {key: spin.value() for key, spin in self.rect_controls.items()}
        values["width"] = min(values["width"], 100 - values["x"])
        values["height"] = min(values["height"], 100 - values["y"])
        self._move_rect(ImageRect(**values))

    def _move_rect(self, rect):
        if self.canvas.layer == "scene" and self.per_image.isChecked() and self._current >= 0:
            scenes = list(self._project.scenes)
            scenes[self._current] = replace(scenes[self._current], rect=rect)
            self._project = replace(self._project, scenes=tuple(scenes))
        else:
            self._project = replace(self._project, **{self.canvas.layer + "_rect": rect})
        self._layer_changed()
        self._changed()

    def _per_image_changed(self, checked):
        if self._loading or self._current < 0:
            return
        scenes = list(self._project.scenes)
        scenes[self._current] = replace(
            scenes[self._current], rect=self._project.scene_rect if checked else None
        )
        self._project = replace(self._project, scenes=tuple(scenes))
        self._layer_changed()
        self._changed()

    def _apply_comment_layout(self):
        row = self._current
        self._project = comment_layout(self._values())
        self._populate()
        self.scenes.setCurrentRow(max(0, row))
        self.layer.setCurrentIndex(self.layer.findData("scene"))
        self._set_status("image_video.comment_ready")

    def _reload_preview(self):
        if self.busy or self._pending_close:
            return
        paths = tuple(
            dict.fromkeys(
                path
                for path in (self._project.background, self._project.base, self.canvas.scene)
                if path
            )
        )
        if paths == self._preview_paths:
            self._preview_pending = False
            return
        self._preview_pending = False
        if not paths:
            self._preview_paths = paths
            self.canvas.images = {}
            self.canvas.update()
            return

        def task(report, cancel):
            images = {}
            for path in paths:
                image = load_image(path, maximum=1280)
                images[path] = image.width, image.height, image.tobytes()
            return images

        def ready(images):
            self._preview_paths = paths
            self.canvas.images = {
                path: QImage(pixels, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
                for path, (w, h, pixels) in images.items()
            }
            self.canvas.update()

        self.run_task(task, ready)

    def _after_task(self):
        if not self._pending_close and self._preview_pending:
            QTimer.singleShot(0, self._reload_preview)

    def _read_images(self, all_images):
        if self.busy:
            return
        indices = tuple(range(len(self._project.scenes))) if all_images else (self._current,)
        project = self._values()
        self.run_task(
            lambda report, cancel: self.service.prepare_text(
                project, indices, report, cancel, force=not all_images
            ),
            self._text_ready,
            ai=True,
        )

    def _use_text(self):
        if self._current >= 0 and not self.busy:
            project, index = self._values(), self._current
            self.run_task(
                lambda report, cancel: self.service.prepare_text(
                    project, (index,), report, cancel, ocr=False
                ),
                self._text_ready,
                ai=project.translate,
            )

    def _text_ready(self, project):
        row = self._current
        self._project = project
        self._populate()
        self.scenes.setCurrentRow(max(0, row))
        self.tabs.setCurrentIndex(1)
        self._save_draft()

    def _check_model(self):
        settings = replace(load_settings(self.root), ollama_model=self.model.currentText().strip())

        def task(report, cancel):
            OllamaImageReader(settings).prepare(cancel)
            return True

        self.run_task(task, lambda _: self._set_status("image_video.model_checked"), ai=True)

    def _listen(self):
        if self.busy or self._current < 0:
            return
        project = self._values()
        sample = project.scenes[self._current].text.strip()
        if not sample:
            self._show_error(WorkflowError("voice.empty"))
            return
        self.player.stop()
        self.player.setSource(QUrl())

        def task(report, cancel):
            project.audio.validate()
            folder = self.root / "cache" / "image-preview"
            folder.mkdir(parents=True, exist_ok=True)
            output = folder / f"{uuid4().hex}.wav"
            self.speech.synthesize(
                sample[:500], project.language, project.audio, output, cancel, report=report
            )
            return output

        def ready(path):
            self.player.setSource(QUrl.fromLocalFile(str(path.resolve())))
            self.player.play()

        self.run_task(task, ready)

    def _export(self):
        if self.busy:
            return
        project = self._values()
        try:
            project.validate(export=True)
            if project.audio.engine == "edge":
                network_policy().require_internet()
        except WorkflowError as error:
            self._show_error(error)
            return
        self.player.stop()
        self.player.setSource(QUrl())
        if self._directory is None:
            self._directory = load_settings(self.root).output_dir / uuid4().hex
        self._save_draft()
        directory = self._directory

        def task(report, cancel):
            with job_context(self.gate, "images-" + directory.name) if self.gate else nullcontext():
                return self.service.export(project, directory, report, cancel)

        def ready(result):
            self._result = result
            self.progress.setValue(100)
            self._set_status("image_video.saved", path=str(result.export_path))
            self._save_draft()

        self.run_task(task, ready)

    def _use_result(self):
        if self._result:
            self.selected_result.emit(self._result.output_dir)
            self.reject()

    def _set_status(self, key, **params):
        self._status_message = key, params
        self.status.setText(self.text(key, **params))

    def _show_error(self, error):
        self._task_error = error
        self.status.setText(self.text(error.key, **error.params))

    def refresh(self, *_):
        if not hasattr(self, "export_button"):
            return
        free = not self.busy and not self._pending_close
        self.editor_panel.setEnabled(free)
        self.title.setEnabled(free)
        self.open_project_button.setEnabled(free)
        self.recent_button.setEnabled(free)
        self.new_project_button.setEnabled(free)
        self.save_project_button.setEnabled(free)
        self.stop_button.setEnabled(self.busy and not self._pending_close)
        has_scene = self._current >= 0 and bool(self._project.scenes)
        for button in (self.read_one, self.use_text):
            button.setEnabled(free and has_scene)
        self.read_all.setEnabled(free and bool(self._project.scenes))
        self.voice_library_button.setEnabled(free)
        self.voice_library_button.setText(
            self.text("voices.open")
            + (
                f" · {voice_display_name(self._project.audio.voice_id)}"
                if self._project.audio.voice_id
                else ""
            )
        )
        online = self.engine.currentData() == "edge"
        internet = network_policy().internet_allowed
        self.engine.model().item(self.engine.findData("edge")).setEnabled(internet)
        self.consent.setVisible(online)
        self.consent.setEnabled(free and internet)
        self.voice_hint.setText(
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
        allowed = free and (not online or (internet and self.consent.isChecked()))
        self.listen.setEnabled(allowed and has_scene)
        self.export_button.setEnabled(allowed and bool(self._project.scenes))
        for button in (self.open_video, self.open_folder, self.use_result):
            button.setEnabled(free and self._result is not None)
        if self._task_error:
            self.status.setText(self.text(self._task_error.key, **self._task_error.params))
        elif self._progress_event and self.busy:
            event = self._progress_event
            if event.percent is not None:
                self.progress.setValue(event.percent)
            if event.message:
                self.status.setText(self.text(event.message, **event.params))
        elif hasattr(self, "_status_message"):
            key, params = self._status_message
            self.status.setText(self.text(key, **params))

    def _save_draft(self):
        if self._loading:
            return
        try:
            self._draft.parent.mkdir(parents=True, exist_ok=True)
            write_json(
                self._draft,
                {
                    "version": 1,
                    "project": asdict(self._values()),
                    "directory": str(self._directory) if self._directory else None,
                },
            )
        except OSError as error:
            self._show_error(WorkflowError("error.draft", detail=str(error)))

    def _load_draft(self, path=None):
        try:
            data = json.loads((path or self._draft).read_text(encoding="utf8"))
            self._project = image_project(data)
            if data.get("directory"):
                directory = Path(data["directory"]).resolve()
                if directory.is_relative_to(load_settings(self.root).output_dir):
                    self._directory = directory
            return True
        except (OSError, ValueError, TypeError, KeyError, WorkflowError):
            return False

    def start_from_images(self, paths):
        """Photos handed over by another function open in their own project."""
        if self.busy:
            raise WorkflowError("content.waiting")
        if self._project.scenes:
            self._new_project()
            if self._project.scenes:
                return  # The current project could not be saved, so it was kept.
        self.add_images(paths)

    @property
    def _drafts_folder(self):
        return self.root / "cache" / "image-project-drafts"

    def _list_recent(self):
        self.recent_menu.clear()
        rows = []
        for path in self._drafts_folder.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf8"))
                project = data["project"]
                rows.append(
                    (path.stat().st_mtime, str(project["title"]), len(project["scenes"]), path)
                )
            except (OSError, ValueError, KeyError, TypeError):
                continue
        for stamp, title, count, path in sorted(rows, key=lambda row: row[0], reverse=True)[:20]:
            when = QDateTime.fromSecsSinceEpoch(int(stamp)).toString("dd/MM/yyyy HH:mm")
            action = self.recent_menu.addAction(
                self.text("image_video.recent_item", title=title, count=count, when=when).replace(
                    "&", "&&"
                )
            )
            action.triggered.connect(lambda _=False, draft=path: self._open_recent(draft))
        if not rows:
            self.recent_menu.addAction(self.text("image_video.recent_empty")).setEnabled(False)

    def _open_recent(self, path):
        if self.busy or not self._stash():
            return
        self.player.stop()
        self.player.setSource(QUrl())
        previous, self._directory = self._directory, None
        if not self._load_draft(path):
            self._directory = previous
            self._show_error(WorkflowError("image_video.invalid"))
            return
        # It is the working draft now and will be set aside again by the next switch.
        path.unlink(missing_ok=True)
        self._result = self._preview_paths = None
        self._status_message = ("image_video.hint", {})
        self._populate()
        self._save_draft()
        self._reload_preview()

    def _stash(self):
        """Set the current project aside so switching never loses it."""
        if not (self._project.scenes or self._project.base or self._project.background):
            return True
        try:
            self._drafts_folder.mkdir(parents=True, exist_ok=True)
            write_json(
                self._drafts_folder / f"{uuid4().hex}.json",
                {
                    "version": 1,
                    "project": asdict(self._values()),
                    "directory": str(self._directory) if self._directory else None,
                },
            )
            return True
        except OSError as error:
            self._show_error(WorkflowError("error.draft", detail=str(error)))
            return False

    def _save_project(self):
        path, _ = QFileDialog.getSaveFileName(
            self, self.text("image_video.save_project"), "image-project.json", "JSON (*.json)"
        )
        if path:
            try:
                write_json(Path(path), {"version": 1, "project": asdict(self._values())})
            except OSError as error:
                self._show_error(WorkflowError("error.draft", detail=str(error)))

    def _new_project(self):
        if self.busy:
            return
        self.player.stop()
        self.player.setSource(QUrl())
        if not self._stash():
            return
        self._project = comment_layout(
            ImageVideoProject(
                title=self.text("image_video.default_title"),
                model=self.model.currentText().strip(),
                audio=self._values().audio,
                language=self.language.currentData(),
            )
        )
        self._directory = self._result = None
        self._preview_paths = None
        self._preview_pending = True
        self._status_message = ("image_video.hint", {})
        self.progress.setValue(0)
        self._populate()
        self._reload_preview()

    def _open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self.text("image_video.open_project"), "", "JSON (*.json)"
        )
        if path:
            try:
                project = image_project(json.loads(Path(path).read_text(encoding="utf8")))

                def resolve(value):
                    return (
                        str((Path(path).parent / value).resolve())
                        if value and not Path(value).is_absolute()
                        else value
                    )

                self._project = replace(
                    project,
                    background=resolve(project.background),
                    base=resolve(project.base),
                    scenes=tuple(
                        replace(scene, image=resolve(scene.image)) for scene in project.scenes
                    ),
                )
                self._directory = self._result = None
                self._preview_paths = None
                self._populate()
                self._preview_pending = True
                self._reload_preview()
            except (OSError, ValueError, KeyError, TypeError, WorkflowError) as error:
                self._show_error(
                    error
                    if isinstance(error, WorkflowError)
                    else WorkflowError("image_video.invalid")
                )

    def reject(self):
        self._save_draft()
        self.player.stop()
        self.player.setSource(QUrl())
        super().reject()
