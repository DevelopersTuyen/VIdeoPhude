"""Searchable template library with actual previews rendered off the Qt thread."""

import unicodedata
from dataclasses import asdict, replace
from pathlib import Path
from uuid import uuid4

from PIL import Image
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QMovie
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from video_ai_studio.domain.creation import CreativeScene, signature
from video_ai_studio.domain.creative_templates import (
    ALL_TEMPLATES,
    GALLERY_CATEGORIES,
    template_by_id,
)
from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.media.creative_templates import TEMPLATE_LAYOUT_VERSION
from video_ai_studio.media.story_cards import render_card
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.content_task import ContentTaskDialog

ASSETS = Path(__file__).resolve().parents[1] / "assets"


class MotionDemoDialog(BrandedDialog):
    def __init__(self, template, text, parent=None):
        super().__init__(parent)
        self.template, self.text = template, text
        self.resize(500, 690)
        layout = QVBoxLayout(self)
        self.title = QLabel()
        self.title.setWordWrap(True)
        layout.addWidget(self.title)
        self.picture = QLabel()
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.picture.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        layout.addWidget(self.picture, 1)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.close = QPushButton()
        self.close.clicked.connect(self.reject)
        layout.addWidget(self.close)
        self.movie = QMovie(str(ASSETS / (template.id + ".gif")), parent=self)
        self.picture.setMovie(self.movie)
        self.movie.setScaledSize(QSize(280, 497))
        self.movie.start()
        self.retranslate()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "movie"):
            available = QSize(max(100, self.width() - 40), max(150, self.height() - 160))
            self.movie.setScaledSize(
                QSize(320, 568).scaled(available, Qt.AspectRatioMode.KeepAspectRatio)
            )

    def retranslate(self):
        self.setWindowTitle(self.text("template.motion_preview"))
        self.title.setText(self.text("template." + self.template.id))
        self.hint.setText(self.text("template.motion_hint"))
        self.close.setText(self.text("publish.close"))

    def reject(self):
        self.movie.stop()
        super().reject()

    def closeEvent(self, event):
        self.movie.stop()
        super().closeEvent(event)


def search_text(value):
    return "".join(
        c for c in unicodedata.normalize("NFD", value.casefold()) if not unicodedata.combining(c)
    ).replace("đ", "d")


class TemplateGalleryDialog(ContentTaskDialog):
    def __init__(self, root, project, text, parent=None):
        super().__init__(parent)
        self.text, self.project = text, project
        self.selected_template = None
        self._demo_dialog = None
        self._running_key = self._requested_key = ""
        self._completed_key = ""
        self._preview_folder = Path(root) / "cache/template-previews"
        self._demo = Path(__file__).resolve().parents[1] / "assets/template-demo.png"
        self.resize(1000, 760)
        layout = QVBoxLayout(self)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.category = QComboBox()
        self.category.addItem("", "all")
        for category in GALLERY_CATEGORIES:
            self.category.addItem("", category)
        row.addWidget(self.search, 1)
        row.addWidget(self.category)
        layout.addLayout(row)
        self.counter = QLabel()
        layout.addWidget(self.counter)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list.setMovement(QListWidget.Movement.Static)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setIconSize(QSize(180, 280))
        self.list.setGridSize(QSize(225, 340))
        self.list.setSpacing(4)
        self.list.setWordWrap(True)
        selected = template_by_id(project.template)
        target = (
            selected.id
            if selected and selected.mode == project.mode
            else {
                "images": "cinematic",
                "animation2d": "cartoon2d_garden",
                "animation3d": "cartoon3d_garden",
            }[project.mode]
        )
        for template in ALL_TEMPLATES:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, template.id)
            self.list.addItem(item)
            if target == template.id:
                self.list.setCurrentItem(item)
        if self.list.currentRow() < 0:
            self.list.setCurrentRow(0)
        self.list.itemDoubleClicked.connect(lambda _: self._use())
        layout.addWidget(self.list, 1)
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.description.setTextFormat(Qt.TextFormat.PlainText)
        self.list.currentItemChanged.connect(self._description)
        layout.addWidget(self.description)
        self.preview_status = QLabel()
        self.preview_status.setWordWrap(True)
        self.preview_status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.preview_status)
        row = QHBoxLayout()
        self.use, self.close = QPushButton(), QPushButton()
        self.motion_demo = QPushButton()
        self.motion_demo.clicked.connect(self._motion_demo)
        self.use.clicked.connect(self._use)
        self.close.clicked.connect(self.reject)
        row.addWidget(self.use)
        row.addWidget(self.motion_demo)
        row.addWidget(self.close)
        layout.addLayout(row)
        self.search.textChanged.connect(self._filter)
        self.category.currentIndexChanged.connect(self._filter)
        self.retranslate()

    def _filter(self, *_):
        query, category = search_text(self.search.text()), self.category.currentData()
        first = None
        for index, template in enumerate(ALL_TEMPLATES):
            item = self.list.item(index)
            content = " ".join(
                (
                    template.id,
                    self.text("template." + template.id),
                    self.text("template.description." + template.id),
                    self.text("template.category." + template.category),
                )
            )
            visible = (category == "all" or template.category == category) and all(
                word in search_text(content) for word in query.split()
            )
            item.setHidden(not visible)
            if visible and first is None:
                first = item
        current = self.list.currentItem()
        if current is None or current.isHidden():
            self.list.setCurrentItem(first)
        if self.list.currentItem() is not None:
            self.list.scrollToItem(self.list.currentItem())
        self._description()
        self.refresh()

    def _description(self, *_):
        item = self.list.currentItem()
        self.description.setText(
            self.text("template.description." + item.data(Qt.ItemDataRole.UserRole))
            if item and not item.isHidden()
            else self.text("template.no_results")
        )

    def _use(self):
        item = self.list.currentItem()
        if (
            item
            and not item.isHidden()
            and not self.busy
            and not self._task_error
            and self._completed_key == self._requested_key
        ):
            self.selected_template = item.data(Qt.ItemDataRole.UserRole)
            self.accept()

    def _request_previews(self):
        samples = {
            category: (
                self.text("template.sample_title." + category),
                self.text("template.sample_visual." + category),
            )
            for category in GALLERY_CATEGORIES
        }
        self._requested_key = signature({"samples": samples, "aspect": self.project.aspect})
        if self.busy:
            if self._running_key != self._requested_key:
                self.stop_task()
            return
        if self._completed_key == self._requested_key and not self._task_error:
            return
        key = self._running_key = self._requested_key
        project, folder, demo = self.project, self._preview_folder, self._demo

        def task(report, cancel):
            folder.mkdir(parents=True, exist_ok=True)
            source_sha = file_digest(demo) if demo.is_file() else ""
            paths = {}
            for template in ALL_TEMPLATES:
                check_cancel(cancel)
                if template.mode != "images":
                    preview = ASSETS / (template.id + ".png")
                    motion = ASSETS / (template.id + ".gif")
                    if not preview.is_file() or not motion.is_file():
                        raise WorkflowError("animation.preview_missing")
                    paths[template.id] = str(preview)
                    continue
                title, visual = samples[template.category]
                identity = signature(
                    {
                        "template": asdict(template),
                        "aspect": project.aspect,
                        "source": source_sha,
                        "title": title,
                        "visual": visual,
                        "renderer": TEMPLATE_LAYOUT_VERSION,
                    }
                )
                path = folder / (template.id + "-" + identity[:24] + ".png")
                try:
                    with Image.open(path) as image:
                        image.verify()
                    ready = True
                except (OSError, ValueError):
                    ready = False
                if not ready:
                    scene = CreativeScene(title=title, visual=visual)
                    preview = replace(
                        project,
                        mode="images",
                        template=template.id,
                        size=480,
                        scenes=(scene,),
                        profile=replace(
                            project.profile,
                            logo="",
                            name="",
                            color=template.color,
                            style=template.style,
                        ),
                    )
                    temporary = folder / ("." + uuid4().hex + ".png")
                    try:
                        render_card(
                            preview, scene, temporary, str(demo) if demo.is_file() else None
                        )
                        check_cancel(cancel)
                        temporary.replace(path)
                    finally:
                        temporary.unlink(missing_ok=True)
                paths[template.id] = str(path)
            return key, paths

        self.run_task(task, self._previews_ready)

    def _previews_ready(self, result):
        key, paths = result
        if key == self._requested_key:
            self._completed_key = key
            for index, template in enumerate(ALL_TEMPLATES):
                self.list.item(index).setIcon(QIcon(paths[template.id]))

    def _task_finished(self):
        super()._task_finished()
        if (
            not self._pending_close
            and self._completed_key != self._requested_key
            and (self._task_error is None or self._task_error.key == "status.cancelled")
        ):
            self._task_error = None
            self._request_previews()

    def refresh(self):
        if not hasattr(self, "preview_status"):
            return
        visible = sum(not self.list.item(i).isHidden() for i in range(self.list.count()))
        self.counter.setText(self.text("template.count", count=visible, total=len(ALL_TEMPLATES)))
        item = self.list.currentItem()
        self.use.setEnabled(
            not self.busy
            and not self._pending_close
            and not self._task_error
            and self._completed_key == self._requested_key
            and item is not None
            and not item.isHidden()
        )
        template = (
            template_by_id(item.data(Qt.ItemDataRole.UserRole))
            if item and not item.isHidden()
            else None
        )
        self.motion_demo.setEnabled(
            not self.busy
            and template is not None
            and template.mode != "images"
            and (ASSETS / (template.id + ".gif")).is_file()
        )
        self.preview_status.setText(
            self.text(self._task_error.key, **self._task_error.params)
            if self._task_error
            else self.text("template.preparing")
            if self.busy
            else ""
        )

    def retranslate(self):
        self.setWindowTitle(self.text("template.gallery"))
        self.hint.setText(self.text("template.library_hint"))
        self.search.setPlaceholderText(self.text("template.search"))
        self.category.blockSignals(True)
        for i in range(self.category.count()):
            self.category.setItemText(
                i, self.text("template.category." + self.category.itemData(i))
            )
        self.category.blockSignals(False)
        self.use.setText(self.text("template.use"))
        self.motion_demo.setText(self.text("template.motion_preview"))
        self.close.setText(self.text("publish.close"))
        for index, template in enumerate(ALL_TEMPLATES):
            item = self.list.item(index)
            item.setText(
                self.text("template." + template.id)
                + "\n"
                + self.text("template.category." + template.category)
            )
            item.setToolTip(self.text("template.description." + template.id))
        self._filter()
        self._request_previews()
        if self._demo_dialog is not None:
            self._demo_dialog.retranslate()

    def _motion_demo(self):
        item = self.list.currentItem()
        template = template_by_id(item.data(Qt.ItemDataRole.UserRole)) if item else None
        if template is None or template.mode == "images" or self.busy:
            return
        dialog = MotionDemoDialog(template, self.text, self)
        self._demo_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._demo_dialog = None
            dialog.deleteLater()

    def reject(self):
        if self._demo_dialog is not None:
            self._demo_dialog.reject()
        super().reject()
