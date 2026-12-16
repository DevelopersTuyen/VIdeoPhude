"""Idea → reviewed scenes → local video preview → explicit final approval."""

import json
from contextlib import nullcontext
from dataclasses import asdict, replace
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QLabel,
    QPushButton,
    QTableWidgetItem,
)

from video_ai_studio.domain.creation import (
    ChannelProfile,
    CreativeProject,
    CreativeScene,
    creative_project,
)
from video_ai_studio.domain.creative_templates import template_by_id
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.providers.actor_animation import ASSETS
from video_ai_studio.providers.blender_animation import BlenderRuntime
from video_ai_studio.providers.lumreels import LumReelsRuntime
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.creation import CreationService
from video_ai_studio.services.job_queue import job_context
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.jobs import write_json
from video_ai_studio.storage.series import SeriesStore
from video_ai_studio.ui.actor_actions import ActorActionsDialog, action_summary
from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
from video_ai_studio.ui.content_task import ContentTaskDialog
from video_ai_studio.ui.creation_layout import build_creation_layout
from video_ai_studio.ui.local_image_settings import LocalImageSettingsDialog
from video_ai_studio.ui.series_dialog import SeriesDialog
from video_ai_studio.ui.template_gallery import TemplateGalleryDialog


class CreationDialog(ContentTaskDialog):
    selected_result = Signal(object)

    def __init__(
        self,
        root,
        speech,
        text,
        parent=None,
        *,
        source=None,
        idea="",
        images=(),
        gate=None,
        authorize=None,
        service=None,
    ):
        super().__init__(parent, gate=gate, authorize=authorize)
        self.root, self.text, self.speech = Path(root), text, speech
        self.store = CreationStore(root)
        self.series_store = SeriesStore(root)
        self._series_dialog = None
        self._series_profiles = []
        self.service = service or CreationService(root, speech, self.authorize)
        self._loading, self._bindings, self._profiles = True, [], []
        self._result = self._rendered_project = None
        self._audio_dialog = None
        self._image_dialog = None
        self._actions_dialog = None
        self._template_dialog = None
        self._image_task = False
        self._last_step = 0
        # Which request each open project's script was written from (see _auto_storyboard).
        self._script_basis = {}
        self._status_key = "creation.hint"
        try:
            last = self.store.load()
        except (OSError, ValueError, KeyError, TypeError, WorkflowError):
            last = CreativeProject(template="cinematic", profile=ChannelProfile(motion="template"))
        self.project = (
            last
            if source is None and not idea and not images
            else self._started_from(last, source, idea, images)
        )
        build_creation_layout(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._save)
        self.table.cellChanged.connect(self._changed)
        for entry in (
            self.title,
            self.profile_name,
            self.color,
            self.logo,
            self.cta,
            self.hashtags,
        ):
            entry.textChanged.connect(self._changed)
        for entry in (self.brief, self.facts, self.caption):
            entry.textChanged.connect(self._changed)
        for entry in (self.style, self.motion, self.aspect, self.size, self.language):
            entry.currentIndexChanged.connect(self._changed)
        self.seconds.valueChanged.connect(self._changed)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.approved.toggled.connect(self._approve)
        self.profiles.currentIndexChanged.connect(self._load_profile)
        self.recent.currentIndexChanged.connect(self._load_recent)
        self._populate()
        self._reload_profiles()
        self._reload_recent()
        self.retranslate()
        self.tabs.setCurrentIndex(
            1 if self.project.brief or self.project.scenes or self.project.series else 0
        )
        self.run_task(
            lambda report, cancel: self.service.restore_preview(self.project), self._restored
        )

    def label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        self._bindings.append((label.setText, key))
        return label

    @property
    def busy(self):
        audio = getattr(self, "_audio_dialog", None)
        image = getattr(self, "_image_dialog", None)
        gallery = getattr(self, "_template_dialog", None)
        return (
            super().busy
            or bool(audio is not None and audio._thread is not None)
            or bool(image is not None and image.busy)
            or bool(gallery is not None and gallery.busy)
        )

    def button(self, key, action):
        button = QPushButton()
        button.setAutoDefault(False)
        button.clicked.connect(action)
        self._bindings.append((button.setText, key))
        return button

    def _previous_step(self):
        if not self.busy:
            self.tabs.setCurrentIndex(max(0, self.tabs.currentIndex() - 1))

    def _primary(self):
        if self.busy or self._pending_close:
            return
        if self.tabs.currentIndex() == 0:
            if not self._commit_setup():
                return
            self.tabs.setCurrentIndex(1)
            self.brief.setFocus()
        elif self.tabs.currentIndex() == 1:
            self._auto_storyboard()
        elif self._preview_current():
            if self._status_key == "creation.done":
                self._preview()
                return
            self.approved.setChecked(True)
            if self.project.approved:
                self._finalize()
        else:
            self._continue_preview()

    def _commit_setup(self):
        selected = self._selected_series() if self.project.mode != "images" else None
        if selected is not None and (
            self.project.series is None or self.project.series.id != selected.id
        ):
            self._apply_series(new=False)
            return self._task_error is None
        if selected is None and self.project.series is not None:
            self.project = replace(self._read(), series=None, episode_number=0, approved_hash="")
            self._populate()
            self._save()
        return True

    def _step_changed(self, index):
        previous, self._last_step = self._last_step, index
        if (
            not self._loading
            and not self.busy
            and previous == 0
            and index == 1
            and not self._commit_setup()
        ):
            self.tabs.blockSignals(True)
            self.tabs.setCurrentIndex(0)
            self._last_step = 0
            self.tabs.blockSignals(False)
        elif (
            not self._loading
            and not self.busy
            and previous == 0
            and index == 1
            and self._task_error is None
        ):
            self._status_key = "creation.hint"
        self.refresh()

    def _preview_current(self):
        return self._result is not None and self._rendered_project == self._content_snapshot()

    def _continue_preview(self):
        self._save()
        project = self.project
        self._image_task = True

        def task(report, cancel):
            with job_context(self.gate, "creative-" + project.id) if self.gate else nullcontext():
                with self.ai_slot(report, cancel):
                    prepared = self.service.generate_images(project, report, cancel)
                return prepared, self.service.render(prepared, report, cancel, preview_only=True)

        def done(value):
            prepared, result = value
            self._generated(prepared)
            self._rendered(result)

        self.run_task(task, done)

    def _show_tools(self):
        key = self._task_error.key if self._task_error else ""
        if key.startswith(("voice.", "voices.", "vieneu.", "piper.")):
            self._voice()
        elif key.startswith("art."):
            self._image_settings()
        else:
            self.tabs.setCurrentIndex(0)
            self.runtime_box.setChecked(True)

    def _read(self):
        scenes = []
        for row in range(self.table.rowCount()):
            cells = [self.table.item(row, col) for col in range(5)]
            identifier = cells[0].data(Qt.ItemDataRole.UserRole)
            old = next(
                (s for s in self.project.scenes if s.id == identifier), CreativeScene(id=identifier)
            )
            scenes.append(
                replace(
                    old,
                    title=cells[0].text(),
                    narration=cells[1].text(),
                    visual=cells[2].text(),
                    image=cells[3].data(Qt.ItemDataRole.UserRole) or "",
                    image_prompt=old.image_prompt
                    if self.project.mode != "images"
                    else cells[4].text(),
                    duration=self.table.cellWidget(row, 5).value() or None,
                )
            )
        return replace(
            self.project,
            title=self.title.text(),
            brief=self.brief.toPlainText(),
            facts=self.facts.toPlainText(),
            language=self.language.currentData(),
            seconds=self.seconds.value(),
            aspect=self.aspect.currentText(),
            size=self.size.currentData(),
            profile=ChannelProfile(
                self.profile_name.text(),
                self.style.currentData(),
                self.color.text(),
                self.logo.text(),
                self.cta.text(),
                self.language.currentData(),
                self.project.profile.audio,
                self.motion.currentData(),
            ),
            scenes=tuple(scenes),
            template="cinematic"
            if self.project.template == "legacy" and self.motion.currentData() == "template"
            else self.project.template,
            caption=self.caption.toPlainText(),
            hashtags=self.hashtags.text(),
            mode=self.mode.currentData(),
        )

    def _populate(self):
        self._loading = True
        p = self.project
        if p.scenes and all(s.narration.strip() for s in p.scenes):
            # A new script always has new scene ids; edits and reordering keep them.
            ids = {s.id for s in p.scenes}
            basis = self._script_basis.get(p.id)
            if basis is None or not basis[1] & ids:
                self._script_basis[p.id] = (self._script_request(p), ids)
        self.mode.setCurrentIndex(self.mode.findData(p.mode))
        self.title.setText(p.title)
        self.brief.setPlainText(p.brief)
        self.facts.setPlainText(p.facts)
        self.profile_name.setText(p.profile.name)
        self.color.setText(p.profile.color)
        self.logo.setText(p.profile.logo)
        self.cta.setText(p.profile.cta)
        self.style.setCurrentIndex(self.style.findData(p.profile.style))
        self.motion.setCurrentIndex(self.motion.findData(p.profile.motion))
        self.language.setCurrentIndex(self.language.findData(p.language))
        self.size.setCurrentIndex(self.size.findData(p.size))
        self.aspect.setCurrentText(p.aspect)
        self.seconds.setValue(p.seconds)
        self.caption.setPlainText(p.caption)
        self.hashtags.setText(p.hashtags)
        self.table.setRowCount(len(p.scenes))
        for row, scene in enumerate(p.scenes):
            for col, value in enumerate(
                (scene.title, scene.narration, scene.visual, scene.image, scene.image_prompt)
            ):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                if col == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, scene.id)
                if col == 3:
                    cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    cell.setToolTip(value)
                    cell.setData(Qt.ItemDataRole.UserRole, value)
                    cell.setText(
                        self.text("art.scene_image", number=row + 1)
                        if value and scene.image_origin == "generated"
                        else Path(value).name
                        if value
                        else "—"
                    )
                if col == 4 and p.mode != "images":
                    cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    cell.setText(
                        action_summary(
                            scene.actions,
                            self.text,
                            self.project.series.names if self.project.series else None,
                        )
                    )
                    cell.setToolTip(cell.text())
                self.table.setItem(row, col, cell)
            duration = QDoubleSpinBox()
            duration.setRange(0, 60)
            duration.setDecimals(2)
            duration.setSpecialValueText(self.text("art.duration_auto"))
            duration.setSuffix(" s")
            duration.setValue(scene.duration or 0)
            duration.valueChanged.connect(self._changed)
            self.table.setCellWidget(row, 5, duration)
        for row in range(self.table.rowCount()):
            self.table.setRowHeight(row, 42)
        self.approved.setChecked(p.approved)
        self.source_note.setText(
            self.text("creation.source_hint", title=p.source.get("title", "")) if p.source else ""
        )
        self._loading = False
        self._changed()
        self._scene_preview()
        self._template_note()
        self._mode_ui()
        self._reload_series()

    def _mode_changed(self):
        if self._loading or self.busy:
            return
        self.project = replace(self._read(), approved_hash="")
        selected = template_by_id(self.project.template)
        if selected is None or selected.mode != self.project.mode:
            self.project = replace(
                self.project,
                template={
                    "images": "cinematic",
                    "animation2d": "cartoon2d_garden",
                    "animation3d": "cartoon3d_garden",
                }[self.project.mode],
            )
        if self.project.mode == "animation3d":
            self.project = replace(self.project, size=480)
        if self.project.mode != "images":
            self.project = replace(self.project, aspect="9:16")
        self._result = self._rendered_project = None
        self._populate()
        self._save()

    def _mode_ui(self):
        animated = self.project.mode != "images"
        self.series_box.setVisible(animated)
        self.animation_note.setVisible(animated)
        three_d = self.project.mode == "animation3d"
        self.animation_note.setText(self.text("blender.hint" if three_d else "animation.hint"))
        self.animation_install.setText(
            self.text("blender.install" if three_d else "animation.install")
        )
        self.animation_check.setText(self.text("blender.check" if three_d else "motion.check"))
        self.local_note.setText(
            self.text("animation.local_hint" if animated else "creation.local_hint")
        )
        self.scene_note.setText(
            self.text("animation.scene_hint" if animated else "creation.scene_hint")
        )
        self.animation_install.setVisible(animated)
        self.animation_check.setVisible(animated)
        for widget in (
            self.image_settings_button,
            self.product_images_button,
            *self.photo_buttons,
        ):
            widget.setVisible(not animated)
        self.aspect.setEnabled(not animated)
        self.motion.setEnabled(not animated)
        for field in (self.style, self.motion, self.color, self.logo_row, self.cta):
            self.profile_form.setRowVisible(field, not animated)
        self.actions_button.setVisible(animated)
        for button, image_key, animation_key in (
            (self.auto_button, "art.auto_storyboard", "animation.auto"),
            (self.generate_button, "creation.generate", "animation.script"),
            (self.images_button, "art.generate_all", "animation.direct"),
            (self.image_regenerate, "art.regenerate", "animation.redirect"),
        ):
            button.setText(self.text(animation_key if animated else image_key))
        header = self.table.horizontalHeaderItem(4)
        if header is not None:
            header.setText(self.text("animation.actions" if animated else "creation.image_prompt"))
        header = self.table.horizontalHeaderItem(2)
        if header is not None:
            header.setText(self.text("animation.visual" if animated else "creation.visual"))
        self.table.setColumnHidden(3, animated)

    def _edit_actions(self):
        row = self.table.currentRow()
        if self.busy or row < 0:
            return
        self.project = self._read()
        dialog = ActorActionsDialog(
            self.project.scenes[row].actions,
            self.text,
            self,
            names=self.project.series.names if self.project.series else None,
        )
        self._actions_dialog = dialog
        try:
            dialog.exec()
            if dialog.saved is not None:
                scenes = list(self.project.scenes)
                scenes[row] = replace(scenes[row], actions=dialog.saved)
                self.project = replace(self.project, scenes=tuple(scenes), approved_hash="")
                self._populate()
                self.table.selectRow(row)
                self._save()
        finally:
            self._actions_dialog = None
            dialog.deleteLater()

    def _changed(self, *_):
        if self._loading:
            return
        self.project = self._read()
        if self.approved.isChecked() and not self.project.approved:
            self.approved.blockSignals(True)
            self.approved.setChecked(False)
            self.approved.blockSignals(False)
            self.project = replace(self.project, approved_hash="")
        self._timer.start()
        self.refresh()

    def _save(self):
        self._timer.stop()
        if self._image_task and self.busy:
            return
        try:
            self.store.save(self.project)
        except (OSError, WorkflowError) as error:
            self._task_error = (
                error
                if isinstance(error, WorkflowError)
                else WorkflowError("error.draft", detail=str(error))
            )
            self.refresh()

    def _approve(self, checked):
        if self._loading:
            return
        try:
            self.project = (
                self._read().approve() if checked else replace(self._read(), approved_hash="")
            )
            self._task_error = None
        except WorkflowError as error:
            self._task_error = error
            self.approved.blockSignals(True)
            self.approved.setChecked(False)
            self.approved.blockSignals(False)
        self._save()
        self.refresh()

    def _generate(self):
        self._save()
        project = self.project
        self.run_task(
            lambda report, cancel: self.service.generate(project, report, cancel),
            self._generated,
            ai=True,
        )

    def _generated(self, project):
        self.project = project
        self._task_error = None
        self._status_key = (
            "animation.directed"
            if project.mode != "images" and self._image_task
            else "art.storyboard_ready"
            if self._image_task
            else "creation.generated"
        )
        self._populate()
        self.tabs.setCurrentIndex(2)
        self._save()
        self._reload_recent()

    def _reload_series(self, preferred=None):
        previous = self.series_choice.currentData()
        self._series_profiles = self.series_store.list()
        if self.project.series and not any(
            p.id == self.project.series.id for p in self._series_profiles
        ):
            self._series_profiles.append(self.project.series)
        self.series_choice.blockSignals(True)
        self.series_choice.clear()
        self.series_choice.addItem(self.text("series.none"), "")
        for profile in self._series_profiles:
            self.series_choice.addItem(profile.name, profile.id)
        target = preferred or (self.project.series.id if self.project.series else previous)
        self.series_choice.setCurrentIndex(max(0, self.series_choice.findData(target)))
        self.series_choice.blockSignals(False)
        self.refresh()

    def _selected_series(self):
        return next(
            (p for p in self._series_profiles if p.id == self.series_choice.currentData()), None
        )

    def _edit_series(self):
        if self.busy:
            return
        dialog = SeriesDialog(self._selected_series(), self.series_store, self.text, self)
        self._series_dialog = dialog
        try:
            dialog.exec()
            if dialog.saved:
                self._reload_series(dialog.saved.id)
                self._task_error = None
                self._status_key = "series.saved"
        finally:
            self._series_dialog = None
            dialog.deleteLater()
            self.refresh()

    def _apply_series(self, *, new):
        profile = self._selected_series()
        if self.busy or profile is None:
            return
        try:
            self._save()
            self.project = self.service.apply_series(self.project, profile, new=new)
            self._result = self._rendered_project = None
            self._task_error = None
            self._status_key = "series.episode_ready" if new else "series.applied"
            self._populate()
            self._reload_recent()
            if new:
                self.tabs.setCurrentIndex(1)
                self.brief.setFocus()
        except (OSError, ValueError, WorkflowError) as error:
            self._task_error = (
                error if isinstance(error, WorkflowError) else WorkflowError("series.save_failed")
            )
        self.refresh()

    def _templates(self):
        dialog = TemplateGalleryDialog(self.root, self.project, self.text, self)
        self._template_dialog = dialog
        try:
            dialog.exec()
            template = template_by_id(dialog.selected_template)
            if template:
                self.project = replace(
                    self._read(),
                    template=template.id,
                    mode=template.mode,
                    aspect="9:16" if template.mode != "images" else self.project.aspect,
                    size=480 if template.mode == "animation3d" else self.project.size,
                    profile=replace(
                        self.project.profile,
                        style=template.style,
                        color=template.color,
                        motion="template" if template.mode == "images" else "still",
                    ),
                )
                self._result = self._rendered_project = None
                self._populate()
                self._save()
        finally:
            self._template_dialog = None
            dialog.deleteLater()
            self.refresh()

    def _template_note(self):
        selected = template_by_id(self.project.template)
        if self.project.mode != "images" and (not selected or selected.mode != self.project.mode):
            identifier = (
                "cartoon3d_garden" if self.project.mode == "animation3d" else "cartoon2d_garden"
            )
        else:
            identifier = self.project.template
        self.template_note.setText(
            self.text("template.selected", name=self.text("template." + identifier))
        )
        picture = (
            ASSETS / (identifier + ".png")
            if identifier.startswith("cartoon")
            else ASSETS / "template-demo.png"
        )
        self.template_preview.setPixmap(
            QPixmap(str(picture)).scaled(
                104,
                150,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.template_preview.setToolTip(self.text("creation.template_picture_hint"))

    def _image_settings(self):
        dialog = LocalImageSettingsDialog(self.root, self.text, self, authorize=self.authorize)
        self._image_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._image_dialog = None
            dialog.deleteLater()
        self.refresh()

    @staticmethod
    def _script_request(project):
        return (
            project.brief,
            project.facts,
            project.language,
            project.seconds,
            project.mode,
            project.series,
            project.episode_number,
        )

    def _auto_storyboard(self):
        self._save()
        project = self.project
        if project.scenes and all(s.narration.strip() for s in project.scenes):
            basis = self._script_basis.get(project.id)
            if basis and basis[0] == self._script_request(project):
                # Same request: carry on with the script, including the user's own edits.
                self._continue_preview()
                return
            # A new request writes a new script; the current one stays in the recent list.
            previous = replace(
                project,
                id=uuid4().hex,
                title=(project.title or project.brief)[:150]
                + " · "
                + self.text("creation.previous_version"),
                approved_hash="",
            )
            try:
                self.store.save(previous)
                self.store.save(project)
            except (OSError, WorkflowError) as error:
                self._task_error = (
                    error
                    if isinstance(error, WorkflowError)
                    else WorkflowError("error.draft", detail=str(error))
                )
                self.refresh()
                return
        self._image_task = True

        def task(report, cancel):
            with job_context(self.gate, "creative-" + project.id) if self.gate else nullcontext():
                with self.ai_slot(report, cancel):
                    prepared = self.service.storyboard(project, report, cancel)
                return prepared, self.service.render(prepared, report, cancel, preview_only=True)

        def done(value):
            if isinstance(value, tuple):
                prepared, result = value
                self._generated(prepared)
                self._rendered(result)
            else:
                self._generated(value)

        self.run_task(task, done)

    def _generate_images(self, *, selected=False):
        self._save()
        project = self.project
        indices = [self.table.currentRow()] if selected else None
        if selected and indices[0] < 0:
            return
        self._image_task = True

        def task(report, cancel):
            with job_context(self.gate, "creative-" + project.id) if self.gate else nullcontext():
                with self.ai_slot(report, cancel):
                    return self.service.generate_images(
                        project, report, cancel, indices=indices, force=selected
                    )

        self.run_task(task, self._generated)

    def _task_finished(self):
        if self._image_task:
            self._image_task = False
            try:
                self.project = self.store.load(self.project.id)
                self._populate()
                if self.project.scenes:
                    self.tabs.setCurrentIndex(2)
            except (OSError, ValueError, WorkflowError, TypeError, KeyError):
                pass
        super()._task_finished()

    def _scene_preview(self):
        if self._loading or not hasattr(self, "image_preview"):
            return
        row = self.table.currentRow()
        animated = self.project.mode != "images"
        if animated or (0 <= row < len(self.project.scenes) and self.project.scenes[row].image):
            selected = template_by_id(self.project.template)
            preview = (
                ASSETS / (selected.id + ".png")
                if selected and selected.mode != "images"
                else ASSETS / "animal-cast-2d.png"
            )
            pixmap = QPixmap(str(preview) if animated else self.project.scenes[row].image)
            self.image_preview.setPixmap(
                pixmap.scaled(
                    self.image_preview.width(),
                    self.image_preview.height(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.image_preview.clear()

    def _add(self):
        if self.busy or len(self.project.scenes) >= 20:
            return
        self.project = replace(self._read(), scenes=(*self._read().scenes, CreativeScene()))
        self._populate()
        self.table.setCurrentCell(self.table.rowCount() - 1, 1)
        self.tabs.setCurrentIndex(2)

    def _remove(self):
        row = self.table.currentRow()
        if not self.busy and row >= 0:
            self.table.removeRow(row)
            self._changed()

    def _move(self, delta):
        row = self.table.currentRow()
        scenes = list(self._read().scenes)
        if not self.busy and 0 <= row < len(scenes) and 0 <= row + delta < len(scenes):
            scenes[row], scenes[row + delta] = scenes[row + delta], scenes[row]
            self.project = replace(self._read(), scenes=tuple(scenes))
            self._populate()
            self.table.selectRow(row + delta)

    def _image(self):
        row = self.table.currentRow()
        if row >= 0 and not self.busy:
            path, _ = QFileDialog.getOpenFileName(
                self,
                self.text("creation.scene_image"),
                "",
                "Images (*.png *.jpg *.jpeg *.webp *.bmp)",
            )
            if path:
                self._set_scene_image(row, path)

    def _set_scene_image(self, row, path):
        scenes = list(self.project.scenes)
        scenes[row] = replace(
            scenes[row], image_origin="user" if path else "", image_fingerprint=""
        )
        self.project = replace(self.project, scenes=tuple(scenes))
        self.table.blockSignals(True)
        cell = self.table.item(row, 3)
        cell.setData(Qt.ItemDataRole.UserRole, path)
        cell.setText(Path(path).name if path else "—")
        cell.setToolTip(path)
        self.table.blockSignals(False)
        self._changed()
        self._scene_preview()

    def _product_images(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            self.text("creation.product_images"),
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if paths:
            scenes = (*self._read().scenes, *(CreativeScene(image=path) for path in paths))
            if len(scenes) > 20:
                self._task_error = WorkflowError("creation.invalid")
                self.refresh()
                return
            self.project = replace(self._read(), scenes=scenes)
            self._populate()

    def _clear_image(self):
        row = self.table.currentRow()
        if row >= 0 and not self.busy:
            self._set_scene_image(row, "")

    def _logo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self.text("creation.logo"), "", "Images (*.png *.jpg *.jpeg *.webp)"
        )
        if path:
            self.logo.setText(path)

    def _reload_profiles(self):
        self.profiles.blockSignals(True)
        self.profiles.clear()
        self.profiles.addItem(self.text("creation.current_profile"))
        self._profiles = self.store.profiles()
        self.profiles.addItems([p.name for p in self._profiles])
        self.profiles.blockSignals(False)

    def _load_profile(self, index):
        if index > 0 and not self.busy:
            profile = self._profiles[index - 1]
            self.project = replace(
                self._read(), profile=profile, language=profile.language, audio=profile.audio
            )
            self._populate()

    def _save_profile(self):
        try:
            self.store.save_profile(replace(self._read().profile, audio=self.project.audio))
            self._reload_profiles()
            self._task_error = None
            self._status_key = "creation.profile_saved"
        except (WorkflowError, OSError) as error:
            self._task_error = (
                error
                if isinstance(error, WorkflowError)
                else WorkflowError("error.draft", detail=str(error))
            )
        self.refresh()

    def _new(self):
        if not self.busy:
            self._save()
            self._reload_recent()
            self.project = CreativeProject(
                profile=self.project.profile,
                audio=self.project.audio,
                language=self.project.language,
                template=self.project.template,
                mode=self.project.mode,
                aspect=self.project.aspect,
                size=self.project.size,
            )
            self._result = self._rendered_project = None
            self._task_error = None
            self._status_key = "creation.hint"
            self._populate()
            self.tabs.setCurrentIndex(0)

    def _reload_recent(self):
        self.recent.blockSignals(True)
        self.recent.clear()
        self.recent.addItem(self.text("creation.current_profile"), "")
        for identifier, label in self.store.recent():
            self.recent.addItem(label, identifier)
        self.recent.blockSignals(False)

    def _load_recent(self, index):
        if index > 0 and not self.busy:
            self.project_menu.close()
            identifier = self.recent.itemData(index)
            try:
                self._save()
                self.project = self.store.load(identifier)
                self._result = self._rendered_project = None
                self._populate()
                self.tabs.setCurrentIndex(1)
                project = self.project
                self.run_task(
                    lambda report, cancel: self.service.restore_preview(project), self._restored
                )
            except (OSError, ValueError, WorkflowError) as error:
                self._task_error = (
                    error if isinstance(error, WorkflowError) else WorkflowError("creation.invalid")
                )
                self.refresh()

    def _open(self):
        path, _ = QFileDialog.getOpenFileName(self, self.text("creation.open"), "", "JSON (*.json)")
        if path:
            try:
                if Path(path).stat().st_size > 256000:
                    raise WorkflowError("creation.invalid")
                project = creative_project(json.loads(Path(path).read_text(encoding="utf8")))
                self._save()
                self.project = project
                self._result = self._rendered_project = None
                self._populate()
                self.tabs.setCurrentIndex(1)
                self.run_task(
                    lambda report, cancel: self.service.restore_preview(project), self._restored
                )
            except (OSError, ValueError, WorkflowError) as error:
                self._task_error = (
                    error if isinstance(error, WorkflowError) else WorkflowError("creation.invalid")
                )
                self.refresh()

    def _save_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, self.text("creation.save"), "creative-project.json", "JSON (*.json)"
        )
        if path:
            try:
                self.project.validate()
                write_json(Path(path), {"kind": "creative-v1", "project": asdict(self.project)})
            except (OSError, WorkflowError) as error:
                self._task_error = (
                    error if isinstance(error, WorkflowError) else WorkflowError("creation.invalid")
                )
                self.refresh()

    def _voice(self):
        if self.busy:
            return
        dialog = AudioOptionsDialog(
            self.root,
            self.project.audio,
            self.project.language,
            self.project.scenes[0].narration if self.project.scenes else "",
            self.text,
            self.speech,
            self,
        )
        dialog.authorize = self.authorize
        self._audio_dialog = dialog
        dialog.mute.parentWidget().hide()
        dialog.generate.hide()
        dialog.generate.setChecked(True)
        try:
            dialog.exec()
            if dialog.saved:
                audio = replace(
                    dialog.saved, generate_voice=True, mute_original=False, original_volume=1
                )
                self.project = replace(
                    self.project,
                    audio=audio,
                    profile=replace(self.project.profile, audio=audio),
                )
                self._changed()
        finally:
            self._audio_dialog = None
            dialog.deleteLater()

    def _render(self):
        if self.busy:
            return
        self._save()
        project = self.project

        def task(report, cancel):
            with job_context(self.gate, "creative-" + project.id) if self.gate else nullcontext():
                return self.service.render(project, report, cancel)

        self.run_task(task, self._rendered)

    def _install_motion(self):
        runtime = (
            BlenderRuntime(self.root)
            if self.project.mode == "animation3d"
            else LumReelsRuntime(self.root)
        )
        self.run_task(
            lambda report, cancel: runtime.install(report, cancel),
            lambda _: self._motion_ready(),
        )

    def _check_motion(self):
        runtime = (
            BlenderRuntime(self.root)
            if self.project.mode == "animation3d"
            else LumReelsRuntime(self.root)
        )

        def task(report, cancel):
            runtime.prepare(cancel)
            return True

        self.run_task(task, lambda _: self._motion_ready())

    def _motion_ready(self):
        self._status_key = "blender.ready" if self.project.mode == "animation3d" else "motion.ready"

    def _rendered(self, result):
        self._result = result
        self._rendered_project = self._content_snapshot()
        self._status_key = "creation.preview_ready"
        self.tabs.setCurrentIndex(2)

    def _restored(self, result):
        if result is not None:
            self._rendered(result)

    @staticmethod
    def _started_from(last, source=None, idea="", images=()):
        """A new project that keeps the channel's look; only the material is new."""
        images = tuple(str(path) for path in images)[:20]
        project = CreativeProject(
            brief=(idea or (source or {}).get("title", ""))[:2000],
            source=source or {},
            scenes=tuple(CreativeScene(image=path, image_origin="user") for path in images),
            profile=last.profile,
            audio=last.audio,
            language=last.language,
            aspect=last.aspect,
            size=last.size,
            template=last.template,
            mode=last.mode,
        )
        if images and project.mode != "images":
            # Photos cannot play the prebuilt characters: show them in a photo layout instead.
            project = replace(
                project,
                mode="images",
                template="cinematic",
                profile=replace(project.profile, motion="template"),
            )
        return project

    def start_from_source(self, source=None, *, idea="", images=()):
        if self.busy:
            raise WorkflowError("content.waiting")
        self._save()
        self.project = self._started_from(self.project, source, idea, images)
        self._result = self._rendered_project = None
        self._task_error = None
        self._status_key = "creation.hint"
        self._populate()
        self.tabs.setCurrentIndex(1)

    def _preview(self):
        if self._result:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._result.export_path)))

    def _finalize(self):
        if not self.busy and self._result:
            project = self.project
            self.run_task(
                lambda report, cancel: self.service.finalize(project, report, cancel),
                self._finalized,
            )

    def _finalized(self, result):
        self._result = result
        self._status_key = "creation.done"
        self.selected_result.emit(result.output_dir)

    def refresh(self, *_):
        if not hasattr(self, "primary_button"):
            return
        free = not self.busy and not self._pending_close
        self.series_apply.setEnabled(free and self._selected_series() is not None)
        self.episode_new.setEnabled(free and self._selected_series() is not None)
        self.series_note.setText(
            self.text(
                "series.episode_note",
                name=self.project.series.name,
                number=self.project.episode_number,
            )
            if self.project.series
            else self.text("series.start_hint")
        )
        self.tabs.setEnabled(free)
        self.project_button.setEnabled(free)
        self.back_button.setVisible(self.tabs.currentIndex() > 0)
        self.back_button.setEnabled(free)
        self.series_apply.setVisible(self._selected_series() is not None)
        self.episode_new.setVisible(self._selected_series() is not None)
        self.selection_summary.setText(
            self.text(
                "creation.selection_summary",
                mode=self.text("animation.mode." + self.project.mode),
                series=self.text(
                    "creation.episode_summary",
                    name=self.project.series.name,
                    number=self.project.episode_number,
                )
                if self.project.series
                else self.text("creation.single_video"),
            )
        )
        current = self._preview_current()
        step = self.tabs.currentIndex()
        key = (
            "creation.next"
            if step == 0
            else "creation.create_video"
            if step == 1
            else "creation.watch"
            if current and self._status_key == "creation.done"
            else "creation.accept_video"
            if current
            else "creation.update_video"
            if self._result is not None
            else "creation.continue_video"
        )
        self.primary_button.setText(self.text(key))
        self.primary_button.setEnabled(
            free
            and (
                step == 0 or bool(self.project.brief.strip())
                if step < 2
                else bool(self.project.scenes)
                and all(s.narration.strip() for s in self.project.scenes)
            )
        )
        duration = getattr(getattr(self._result, "info", None), "duration", None)
        self.review_summary.setText(
            self.text(
                "creation.review_ready", count=len(self.project.scenes), seconds=round(duration, 1)
            )
            if current and isinstance(duration, (int, float))
            else self.text("creation.review_dirty", count=len(self.project.scenes))
            if self.project.scenes
            else self.text("creation.review_empty")
        )
        error_key = self._task_error.key if self._task_error else ""
        recoverable = error_key.startswith(
            ("motion.", "blender.", "art.", "voice.", "voices.", "vieneu.", "piper.")
        )
        self.recovery_button.setVisible(recoverable and not self.busy)
        self.recovery_button.setText(
            self.text(
                "creation.voice_short"
                if error_key.startswith(("voice.", "voices.", "vieneu.", "piper."))
                else "art.settings"
                if error_key.startswith("art.")
                else "creation.prepare_tools"
            )
        )
        self.approved.setEnabled(free)
        self.voice_button.setEnabled(free)
        self.motion_install.setEnabled(free and network_policy().connected)
        self.animation_install.setEnabled(free and network_policy().connected)
        self.auto_button.setEnabled(free)
        self.images_button.setEnabled(free and bool(self.project.scenes))
        self.image_regenerate.setEnabled(free and self.table.currentRow() >= 0)
        self.actions_button.setEnabled(free and self.table.currentRow() >= 0)
        self.render_button.setEnabled(free and self.project.approved)
        self.preview_button.setEnabled(free and self._result is not None)
        self.use_button.setEnabled(
            free
            and self.project.approved
            and self._result is not None
            and self._rendered_project == self._content_snapshot()
        )
        self.stop_button.setVisible(self.busy)
        self.progress.setVisible(self.busy)
        message = self.text(
            ("creation.setup_hint", "creation.input_hint", "creation.review_hint")[step]
            if self._status_key == "creation.hint"
            else self._status_key
        )
        if self._task_error:
            message = self.text(self._task_error.key, **self._task_error.params)
        elif self.busy and self._progress_event:
            event = self._progress_event
            self.progress.setRange(0, 100 if event.percent is not None else 0)
            if event.percent is not None:
                self.progress.setValue(event.percent)
            message = self.text(event.message, **event.params) if event.message else message
        self.status.setText(message)
        if self._result is not None and not self.busy and not self._task_error:
            self.status.setText(
                message
                + "\n"
                + self.text(
                    "creation.actual_duration", seconds=round(self._result.info.duration, 1)
                )
            )

    def retranslate(self):
        self.setWindowTitle(self.text("creation.title"))
        self.brief.setPlaceholderText(self.text("creation.brief_example"))
        self.title.setPlaceholderText(self.text("creation.name_example"))
        for setter, key in self._bindings:
            setter(self.text(key))
        for index, key in enumerate(
            ("creation.step_setup", "creation.step_content", "creation.step_review")
        ):
            self.tabs.setTabText(index, self.text(key))
        self.table.setHorizontalHeaderLabels(
            [
                self.text("creation." + key)
                for key in (
                    "scene_title",
                    "narration",
                    "visual",
                    "image",
                    "image_prompt",
                    "duration",
                )
            ]
        )
        self.source_note.setText(
            self.text("creation.source_hint", title=self.project.source.get("title", ""))
            if self.project.source
            else ""
        )
        for index in range(self.style.count()):
            self.style.setItemText(index, self.text("creation.style." + self.style.itemData(index)))
        for index in range(self.motion.count()):
            self.motion.setItemText(index, self.text("motion." + self.motion.itemData(index)))
        for index in range(self.language.count()):
            self.language.setItemText(index, self.text("target." + self.language.itemData(index)))
        self.profiles.setItemText(0, self.text("creation.current_profile"))
        self.recent.setItemText(0, self.text("creation.current_profile"))
        self._template_note()
        for i in range(self.mode.count()):
            self.mode.setItemText(i, self.text("animation.mode." + self.mode.itemData(i)))
        if self._actions_dialog is not None:
            self._actions_dialog.retranslate()
        if self._template_dialog is not None:
            self._template_dialog.retranslate()
        if self._series_dialog is not None:
            self._series_dialog.retranslate()
        if self.series_choice.count():
            self.series_choice.setItemText(0, self.text("series.none"))
        if self.project.mode != "images":
            for row, scene in enumerate(self.project.scenes):
                self.table.item(row, 4).setText(
                    action_summary(
                        scene.actions,
                        self.text,
                        self.project.series.names if self.project.series else None,
                    )
                )
        self._mode_ui()
        for row in range(self.table.rowCount()):
            self.table.cellWidget(row, 5).setSpecialValueText(self.text("art.duration_auto"))
        self.refresh()

    def _content_snapshot(self):
        return {k: v for k, v in asdict(self.project).items() if k != "approved_hash"}

    def reject(self):
        self._save()
        if self._template_dialog is not None:
            self._template_dialog.reject()
            if self._template_dialog.busy:
                QTimer.singleShot(100, self.reject)
                return
        if self._image_dialog is not None:
            self._image_dialog.reject()
            if self._image_dialog.busy:
                QTimer.singleShot(100, self.reject)
                return
        if self._audio_dialog is not None:
            self._audio_dialog.reject()
            if self._audio_dialog._thread is not None:
                QTimer.singleShot(100, self.reject)
                return
        super().reject()
