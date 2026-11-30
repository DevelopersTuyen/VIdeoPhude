"""Settings and job history dialogs for the desktop workflow."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.storage.config import Settings, save_settings
from video_ai_studio.ui.ai_settings import AISettingsPanel


class SettingsDialog(QDialog):
    def __init__(self, root: Path, settings: Settings, text, parent=None):
        super().__init__(parent)
        self.root, self.text = root, text
        self.saved: Settings | None = None
        self._pending_close = False
        self.setWindowTitle(text("settings.title"))
        self.setMinimumWidth(760)
        self.resize(820, 740)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        general = QWidget()
        general_layout = QVBoxLayout(general)
        form = QFormLayout()
        self.endpoint = QLineEdit(settings.ollama_url)
        self.output = QLineEdit(str(settings.output_dir))
        browse = QPushButton(text("settings.browse"))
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
        for key, widget in (
            ("endpoint", self.endpoint),
            ("device", self.device),
            ("compute", self.compute),
            ("source", self.source_language),
        ):
            form.addRow(text(f"settings.{key}"), widget)
        form.addRow(text("settings.output"), folder)
        general_layout.addLayout(form)
        hint = QLabel(text("settings.hint"))
        hint.setWordWrap(True)
        general_layout.addWidget(hint)
        general_layout.addStretch()
        self.ai = AISettingsPanel(settings, self.endpoint, text, self)
        self.ai.idle.connect(self._ai_idle)
        ai_scroll = QScrollArea()
        ai_scroll.setWidgetResizable(True)
        ai_scroll.setFrameShape(QFrame.Shape.NoFrame)
        ai_scroll.setWidget(self.ai)
        tabs.addTab(ai_scroll, text("ai.models_tab"))
        tabs.addTab(general, text("ai.general_tab"))
        layout.addWidget(tabs, 1)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setStyleSheet("color: #fca5a5;")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        buttons.addButton(text("settings.save"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(text("settings.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self):
        path = QFileDialog.getExistingDirectory(
            self, self.text("settings.output"), self.output.text()
        )
        if path:
            self.output.setText(path)

    def _save(self):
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

    def reject(self):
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


class HistoryDialog(QDialog):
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
