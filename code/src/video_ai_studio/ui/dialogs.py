"""Settings and job history dialogs for the desktop workflow."""

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.services.hardware_advice import recommend_hardware
from video_ai_studio.storage.config import Settings, save_settings
from video_ai_studio.ui.ai_settings import AISettingsPanel
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.theme import literal_ampersands


class SettingsDialog(BrandedDialog):
    def __init__(
        self,
        root: Path,
        settings: Settings,
        text,
        parent=None,
        *,
        read_only=False,
        runtime_info=None,
    ):
        super().__init__(parent)
        self.root, self.text = root, text
        self.social_controller = getattr(parent, "_social", None)
        self.saved: Settings | None = None
        self.read_only = read_only
        self._labels = []
        self._pending_close = False
        self.setWindowTitle(text("settings.title"))
        self.setMinimumWidth(760)
        self.resize(820, 740)
        layout = QVBoxLayout(self)
        self.read_only_hint = QLabel(text("settings.read_only"))
        self.read_only_hint.setWordWrap(True)
        self.read_only_hint.setVisible(read_only)
        layout.addWidget(self.read_only_hint)
        # One tab per job, each setting in exactly one place: translation (Ollama),
        # speech recognition (Whisper), hardware/GPU, and general. The AI panel's status,
        # progress and Stop stay below the tabs because its actions can start from any tab.
        tabs = QTabWidget()
        self.tabs = tabs
        tabs.setProperty("artworkSurface", True)
        tabs.setDocumentMode(True)
        self.endpoint = QLineEdit(settings.ollama_url)
        self.output = QLineEdit(str(settings.output_dir))
        browse = QPushButton(text("settings.browse"))
        browse.setProperty("variant", "secondary")
        browse.clicked.connect(self._browse)
        folder = QHBoxLayout()
        folder.addWidget(self.output, 1)
        folder.addWidget(browse)
        self.device = QComboBox()
        self.device.addItems(["cpu", "cuda", "auto"])
        self.device.setCurrentText(settings.device)
        self.compute = QComboBox()
        self.compute.addItems(["int8", "float16", "float32", "int8_float16", "auto"])
        self.compute.setCurrentText(settings.compute_type)
        self.source_language = QLineEdit(settings.source_language)
        self.ai = AISettingsPanel(
            settings, self.endpoint, text, self, read_only=read_only, runtime_info=runtime_info
        )
        self.ai.setProperty("artworkSurface", True)
        self.ai.idle.connect(self._ai_idle)
        self._hardware_timer = QTimer(self)
        self._hardware_timer.setSingleShot(True)
        self._hardware_timer.timeout.connect(self._auto_hardware)
        self._runtime_scroll_timer = QTimer(self)
        self._runtime_scroll_timer.setSingleShot(True)
        self._runtime_scroll_timer.timeout.connect(self._scroll_runtime_control)
        self.ai.idle.connect(self._schedule_hardware)
        self.device.currentTextChanged.connect(self.ai.set_requested_device)
        self.hardware_box = QGroupBox(text("advice.title"))
        hardware_layout = QVBoxLayout(self.hardware_box)
        self.hardware_summary = QLabel(text("advice.reading"))
        self.device_advice = QLabel()
        for label in (self.hardware_summary, self.device_advice):
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            hardware_layout.addWidget(label)
        hardware_row = QHBoxLayout()
        self.hardware_refresh = QPushButton(text("advice.refresh"))
        self.hardware_refresh.setProperty("variant", "secondary")
        self.hardware_refresh.clicked.connect(lambda: self.ai._start("hardware"))
        self.device_apply = QPushButton(text("advice.apply_device"))
        self.device_apply.clicked.connect(self._apply_device_advice)
        hardware_row.addWidget(self.hardware_refresh)
        hardware_row.addWidget(self.device_apply)
        hardware_row.addStretch()
        hardware_layout.addLayout(hardware_row)
        self.advice_note = QLabel(text("advice.estimate"))
        self.advice_note.setObjectName("muted")
        self.advice_note.setWordWrap(True)
        hardware_layout.addWidget(self.advice_note)
        self.runtime_setup = QPushButton(text("runtime.open"))
        self.runtime_setup.setProperty("variant", "secondary")
        self.runtime_setup.clicked.connect(self._open_runtime_setup)
        hardware_layout.addWidget(self.runtime_setup, alignment=Qt.AlignmentFlag.AlignLeft)
        self.ai.hardware_changed.connect(self._render_device_advice)
        self.ai.busy_changed.connect(self._render_device_advice)
        self.ai.busy_changed.connect(self._show_runtime_progress)
        self._render_device_advice()

        def page(intro_key):
            content = QWidget()
            content.setProperty("artworkSurface", True)
            column = QVBoxLayout(content)
            intro = QLabel(text(intro_key))
            intro.setObjectName("muted")
            intro.setWordWrap(True)
            self._labels.append((intro, intro_key))
            column.addWidget(intro)
            scroll = QScrollArea()
            scroll.setProperty("artworkSurface", True)
            scroll.viewport().setProperty("artworkSurface", True)
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidget(content)
            return scroll, column

        def form_rows(column, rows):
            form = QFormLayout()
            for key, field in rows:
                form.addRow(text(f"settings.{key}"), field)
                self._labels.append((form.labelForField(field), f"settings.{key}"))
            column.addLayout(form)

        ollama_box, speech_box, panel_hardware, narration_box = (
            group for group, _ in self.ai._groups
        )
        translation, column = page("settings.tab.translation_hint")
        form_rows(column, [("endpoint", self.endpoint)])
        column.addWidget(self.ai.guide)
        column.addWidget(ollama_box)
        column.addWidget(self.ai.catalog)
        column.addStretch()
        speech, column = page("settings.tab.speech_hint")
        column.addWidget(speech_box)
        form_rows(
            column,
            [("device", self.device), ("compute", self.compute), ("source", self.source_language)],
        )
        hint = QLabel(text("settings.hint"))
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        column.addWidget(hint)
        column.addStretch()
        hardware, column = page("settings.tab.hardware_hint")
        column.addWidget(self.hardware_box)
        column.addWidget(panel_hardware)
        column.addWidget(self.ai.runtime_components)
        column.addStretch()
        general, column = page("settings.tab.general_hint")
        form_rows(column, [("output", folder)])
        column.addWidget(self.ai.openclaw_button, alignment=Qt.AlignmentFlag.AlignLeft)
        column.addWidget(narration_box)
        column.addStretch()
        self._tab_pages = {
            "translation": translation,
            "speech": speech,
            "hardware": hardware,
            "general": general,
        }
        for name, scroll in self._tab_pages.items():
            tabs.addTab(scroll, text(f"settings.tab.{name}"))
        self._labels.extend([(browse, "settings.browse"), (hint, "settings.hint")])
        layout.addWidget(tabs, 1)
        # What is left in the panel (network dot, status, progress, Stop) is the shared strip.
        self.ai.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        layout.addWidget(self.ai)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setStyleSheet("color: #fca5a5;")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        self.save_button = buttons.addButton(
            text("settings.save"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.cancel_button = buttons.addButton(
            text("settings.cancel"), QDialogButtonBox.ButtonRole.RejectRole
        )
        self.save_button.setEnabled(not read_only)
        for field in (
            self.endpoint,
            self.output,
            browse,
            self.device,
            self.compute,
            self.source_language,
        ):
            field.setEnabled(not read_only)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        # Save is the one primary action; suggestions, checks and guides are secondary.
        self.save_button.setProperty("variant", "primary")
        self.cancel_button.setProperty("variant", "secondary")
        for button in (
            self.ai.translation_apply,
            self.ai.whisper_apply,
            self.ai.hardware_button,
            self.ai.cuda_help_button,
            self.ai.driver_update,
        ):
            button.setProperty("variant", "secondary")
        for button in (self.ai.hardware_button, self.ai.cuda_help_button):
            self.ai.hardware_button.parentWidget().layout().setAlignment(
                button, Qt.AlignmentFlag.AlignLeft
            )
        literal_ampersands(self)

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_hardware()

    def _schedule_hardware(self):
        if self.isVisible() and not self._pending_close and not self.ai._hardware_attempted:
            self._hardware_timer.start(0)

    def _auto_hardware(self):
        if self.isVisible() and not self._pending_close:
            self.ai.ensure_hardware()

    def _render_device_advice(self, *_):
        self.hardware_summary.setText(self.ai.hardware_summary())
        data = self.ai._hardware
        if data is not None:
            advice = recommend_hardware(data)
            lines = [
                self.text(
                    "advice.device",
                    device=advice.device,
                    compute=advice.compute,
                    reason=self.text(advice.reason),
                )
            ]
            lines.extend(self.text(key) for key in advice.warnings)
            self.device_advice.setText("\n".join(lines))
        else:
            self.device_advice.clear()
        self.hardware_refresh.setEnabled(not self.ai.busy)
        self.device_apply.setEnabled(data is not None and not self.ai.busy and not self.read_only)
        self.device_apply.setToolTip(self.text("settings.read_only") if self.read_only else "")

    def _apply_device_advice(self):
        if self.read_only or self.ai.busy or self.ai._hardware is None:
            return
        advice = recommend_hardware(self.ai._hardware)
        self.device.setCurrentText(advice.device)
        self.compute.setCurrentText(advice.compute)

    def show_tab(self, name: str) -> None:
        self.tabs.setCurrentWidget(self._tab_pages[name])

    def _open_runtime_setup(self):
        self.show_tab("hardware")
        self._runtime_scroll_timer.start(0)

    def _scroll_runtime_control(self):
        if not self.isVisible():
            return
        component = self.ai.runtime_components
        target = (
            component.progress
            if not component.progress.isHidden()
            else component.install
            if not component.install.isHidden()
            else component.driver
        )
        self.ai.layout().activate()
        self._tab_pages["hardware"].ensureWidgetVisible(target, 0, 30)

    def _show_runtime_progress(self, busy):
        if busy and self.ai._action == "runtime_install":
            self._open_runtime_setup()

    def _browse(self):
        path = QFileDialog.getExistingDirectory(
            self, self.text("settings.output"), self.output.text()
        )
        if path:
            self.output.setText(path)

    def _save(self):
        if self.read_only:
            self.error.setText(self.text("settings.read_only"))
            return
        if self.ai.busy:
            self.error.setText(self.text("ai.wait"))
            return
        try:
            self.saved = save_settings(
                self.root,
                {
                    "ollama_url": self.endpoint.text(),
                    "output_dir": self.output.text(),
                    "device": self.device.currentText(),
                    "compute_type": self.compute.currentText(),
                    "source_language": self.source_language.text(),
                    "ollama_model": self.ai.model.currentText().strip(),
                    "whisper_model": self.ai.whisper.currentText(),
                },
            )
        except WorkflowError as exc:
            self.error.setText(self.text(exc.key, **exc.params))
            return
        self.accept()

    def retranslate(self):
        self.setWindowTitle(self.text("settings.title"))
        self.read_only_hint.setText(self.text("settings.read_only"))
        self.save_button.setText(self.text("settings.save"))
        self.cancel_button.setText(self.text("settings.cancel"))
        for index, name in enumerate(self._tab_pages):
            self.tabs.setTabText(index, self.text(f"settings.tab.{name}"))
        self.hardware_box.setTitle(self.text("advice.title"))
        self.hardware_refresh.setText(self.text("advice.refresh"))
        self.device_apply.setText(self.text("advice.apply_device"))
        self.advice_note.setText(self.text("advice.estimate"))
        self.runtime_setup.setText(self.text("runtime.open"))
        for widget, key in self._labels:
            if widget is not None:
                widget.setText(self.text(key))
        self.ai.retranslate()
        self._render_device_advice()
        literal_ampersands(self)

    def reject(self):
        self._hardware_timer.stop()
        self._runtime_scroll_timer.stop()
        if self.ai.busy:
            self._pending_close = True
            self.ai.cancel()
            return
        super().reject()

    def closeEvent(self, event):
        if self.ai.busy:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)

    def _ai_idle(self):
        if self._pending_close:
            self.reject()


class HistoryDialog(BrandedDialog):
    def __init__(self, jobs: list[dict], text, parent=None):
        super().__init__(parent)
        self.jobs = jobs
        self.directory: Path | None = None
        self.setWindowTitle(text("history.title"))
        self.resize(820, 460)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(len(jobs), 3)
        self.table.setHorizontalHeaderLabels(
            [text("history.video"), text("history.status"), text("history.date")]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for row, job in enumerate(jobs):
            for column, value in enumerate(
                (
                    job["title"],
                    text(f"history.{job['status']}")
                    if job["status"] in {"completed", "failed", "cancelled", "running", "queued"}
                    else job["status"],
                    job["updated_at"][:19].replace("T", " "),
                )
            ):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 350)
        self.table.setColumnWidth(1, 150)
        layout.addWidget(self.table, 1)
        if not jobs:
            layout.addWidget(QLabel(text("history.empty")))
        buttons = QDialogButtonBox()
        self.open_button = buttons.addButton(
            text("history.open"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.open_button.setEnabled(bool(jobs))
        buttons.addButton(text("settings.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._open)
        buttons.rejected.connect(self.reject)
        self.table.cellDoubleClicked.connect(lambda *_: self._open())
        layout.addWidget(buttons)
        if jobs:
            self.table.setCurrentCell(0, 0)

    def _open(self):
        index = self.table.currentRow()
        if index >= 0:
            self.directory = self.jobs[index]["directory"]
            self.accept()
