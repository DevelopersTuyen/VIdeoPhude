"""Model controls hosted by AI Settings, with one cancellable background operation."""

from dataclasses import replace

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.providers.model_manager import manage_ollama, manage_whisper
from video_ai_studio.services.connectivity import is_loopback, network_policy
from video_ai_studio.storage.config import parse_settings
from video_ai_studio.ui.catalog_models import CatalogModelsBox
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.network_status import NetworkStatus
from video_ai_studio.ui.worker import Worker


class AISettingsPanel(QWidget):
    idle = Signal()
    models_changed = Signal()

    def __init__(self, settings, endpoint, text, parent=None):
        super().__init__(parent)
        self.settings, self.endpoint, self.text = settings, endpoint, text
        self._thread = self._worker = None
        self._action = ""
        self._buttons = []
        self._actions = {}
        layout = QVBoxLayout(self)
        guide = QLabel(text("ai.guide"))
        guide.setWordWrap(True)
        guide.setOpenExternalLinks(True)
        self.guide = guide
        layout.addWidget(guide)
        # Hidden while online; a red/amber dot and short message explain locked downloads.
        self.network_status = NetworkStatus(text, self, hide_when_online=True)
        self.network_status.recheck.connect(self._network_changed)
        layout.addWidget(self.network_status)
        ollama = QGroupBox(text("ai.translation"))
        box = QVBoxLayout(ollama)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(
            list(dict.fromkeys([settings.ollama_model, "qwen3.5:4b", "qwen2.5:3b", "qwen2.5:1.5b"]))
        )
        self.model.setCurrentText(settings.ollama_model)
        box.addWidget(self.model)
        row = QHBoxLayout()
        for action, key in (
            ("service", "ai.service"),
            ("check", "ai.check"),
            ("load", "ai.load"),
            ("pull", "ai.pull"),
        ):
            button = QPushButton(text(key))
            button.clicked.connect(lambda checked=False, action=action: self._start(action))
            self._buttons.append(button)
            self._actions[action] = button
            row.addWidget(button)
        box.addLayout(row)
        self.inventory = QPlainTextEdit(text("ai.unchecked"))
        self.inventory.setReadOnly(True)
        self.inventory.setMaximumHeight(105)
        box.addWidget(self.inventory)
        layout.addWidget(ollama)
        # Planned models: info, cache check and download share this panel's single worker.
        self.catalog = CatalogModelsBox(text, self._start, self)
        for action, button in self.catalog.actions.items():
            self._buttons.append(button)
            self._actions[action] = button
        layout.addWidget(self.catalog)
        speech = QGroupBox(text("ai.speech"))
        box = QVBoxLayout(speech)
        hint = QLabel(text("ai.whisper_guide"))
        hint.setWordWrap(True)
        box.addWidget(hint)
        row = QHBoxLayout()
        self.whisper = QComboBox()
        self.whisper.addItems(["tiny", "base", "small", "medium", "large-v3"])
        self.whisper.setCurrentText(settings.whisper_model)
        row.addWidget(self.whisper, 1)
        for action, key in (("whisper_check", "ai.whisper_check"), ("whisper_pull", "ai.pull")):
            button = QPushButton(text(key))
            button.clicked.connect(lambda checked=False, action=action: self._start(action))
            row.addWidget(button)
            self._buttons.append(button)
            self._actions[action] = button
        box.addLayout(row)
        layout.addWidget(speech)
        narration = QGroupBox(text("voice.title"))
        narration_layout = QVBoxLayout(narration)
        narration_hint = QLabel(text("voice.setup_hint"))
        narration_hint.setWordWrap(True)
        narration_layout.addWidget(narration_hint)
        layout.addWidget(narration)
        self.status = QLabel(text("ai.ready"))
        self.status.setWordWrap(True)
        from PySide6.QtCore import Qt

        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.hide()
        self.stop = QPushButton(text("ai.stop"))
        self.stop.clicked.connect(self.cancel)
        self.stop.hide()
        row.addWidget(self.progress, 1)
        row.addWidget(self.stop)
        layout.addLayout(row)
        layout.addStretch()
        self.endpoint.textChanged.connect(self._network_changed)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self._network_changed)
        self._network_changed()

    def _network_changed(self, *_):
        internet = network_policy().internet_allowed
        self.network_status.refresh()
        for action, button in self._actions.items():
            allowed = (
                internet
                if action in {"pull", "whisper_pull"} or action.startswith("catalog_pull:")
                else True
                if action == "whisper_check" or action.startswith("catalog_check:")
                else internet or is_loopback(self.endpoint.text())
            )
            button.setEnabled(not self.busy and allowed)
            button.setToolTip("" if allowed else self.text("network.offline"))
        self.guide.setOpenExternalLinks(internet)

    @property
    def busy(self):
        return self._thread is not None

    def _start(self, action):
        if self.busy:
            return
        try:
            if action in {"pull", "whisper_pull"} or action.startswith("catalog_pull:"):
                network_policy().require_internet()
            elif action != "whisper_check" and not action.startswith("catalog_check:"):
                network_policy().require_url(self.endpoint.text())
            validated = parse_settings(
                self.settings.output_dir, {"ollama_url": self.endpoint.text()}
            )
            settings = replace(self.settings, ollama_url=validated.ollama_url)
        except WorkflowError as exc:
            self.status.setText(self.text(exc.key, **exc.params))
            return
        except ValueError as exc:
            self.status.setText(self.text("ai.error", detail=str(exc)))
            return
        name = (
            self.whisper.currentText()
            if action.startswith("whisper")
            else self.model.currentText().strip()
        )
        self._action = action
        task = (
            (lambda report, cancel: manage_whisper(name, action == "whisper_pull", report, cancel))
            if action.startswith("whisper")
            else (lambda report, cancel: manage_ollama(settings, action, name, report, cancel))
        )
        if action.startswith("catalog_"):
            task = self.catalog.task(action)
        self._thread = QThread(self)
        self._worker = Worker("ai", 0, task)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._finished)
        self._thread.finished.connect(self._thread.deleteLater)
        for button in self._buttons:
            button.setEnabled(False)
        self.model.setEnabled(False)
        self.whisper.setEnabled(False)
        self.endpoint.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.stop.show()
        self.stop.setEnabled(True)
        self.status.setText(self.text("ai.working"))
        self._thread.start()

    def _on_progress(self, kind, token, event):
        self.status.setText(self.text(event["key"], **event.get("params", {})))
        percent = event.get("percent")
        self.progress.setRange(0, 0 if percent is None else 100)
        if percent is not None:
            self.progress.setValue(percent)

    def _on_success(self, kind, token, result):
        if self._action.startswith("catalog_"):
            key = self.catalog.finished(self._action, result)
            self.status.setText(self.text(key, model=result["model"]))
            return
        if "installed" in result:
            current = self.model.currentText()
            self.model.clear()
            self.model.addItems(list(dict.fromkeys([*result["installed"], current])))
            self.model.setCurrentText(current)
            installed = "\n".join(result["installed"]) or self.text("ai.none")
            running = ", ".join(result.get("running", [])) or self.text("ai.none")
            self.inventory.setPlainText(
                self.text("ai.inventory", installed=installed, running=running)
            )
        key = {
            "check": "ai.checked",
            "service": "ai.service_ready",
            "load": "ai.loaded",
            "pull": "ai.downloaded",
            "whisper_pull": "ai.whisper_ready",
        }.get(self._action)
        if self._action == "whisper_check":
            key = "ai.whisper_ready" if result["ready"] else "ai.whisper_missing"
        self.status.setText(self.text(key, model=result.get("model", "")))
        if self._action == "pull":
            self.inventory.appendPlainText(self.text("ai.downloaded", model=result["model"]))
        self.models_changed.emit()

    def _on_error(self, kind, token, error):
        self.status.setText(self.text(error.key, **error.params))

    def _finished(self):
        self._thread = self._worker = None
        for button in self._buttons:
            button.setEnabled(True)
        self._network_changed()
        self.model.setEnabled(True)
        self.whisper.setEnabled(True)
        self.endpoint.setEnabled(True)
        self.stop.hide()
        self.progress.hide()
        self.idle.emit()

    def cancel(self):
        if self._worker:
            self._worker.cancel.set()
            self.stop.setEnabled(False)
            self.status.setText(self.text("ai.stopping"))
