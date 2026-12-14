"""In-app OpenClaw installation and model setup, with cancellable workers."""

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.providers.openclaw_setup import OpenClawSetup
from video_ai_studio.services.connectivity import is_loopback, network_policy
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.openclaw import OpenClawModel, load_openclaw_model
from video_ai_studio.ui.content_task import ContentTaskDialog
from video_ai_studio.ui.network_status import NetworkStatus


class OpenClawSettingsDialog(ContentTaskDialog):
    def __init__(self, root, text, parent=None, *, service=None, authorize=None):
        super().__init__(parent, authorize=authorize)
        self.root, self.text = root, text
        self.service = service or OpenClawSetup(root)
        self._bindings = []
        self._notice = ("ocsetup.start_hint", {})
        self._runtime = None
        self._saved_model = None
        self.resize(820, 760)
        self.setMinimumSize(650, 500)
        outer = QVBoxLayout(self)
        self.network = NetworkStatus(text, self)
        self.network.recheck.connect(self.refresh)
        outer.addWidget(self.network)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        layout = QVBoxLayout(body)
        layout.addWidget(self.label("ocsetup.guide"))
        runtime_box = QGroupBox()
        self._bindings.append((runtime_box.setTitle, "ocsetup.runtime"))
        runtime_layout = QVBoxLayout(runtime_box)
        self.runtime_status = QLabel()
        self.runtime_status.setWordWrap(True)
        self.runtime_status.setTextFormat(Qt.TextFormat.PlainText)
        runtime_layout.addWidget(self.runtime_status)
        row = QHBoxLayout()
        self.inspect = self.button("openclaw.check", lambda: self.start("inspect"))
        self.install = self.button("ocsetup.install", lambda: self.start("install"))
        self.node = self.button("ocsetup.node", self.open_node)
        for button in (self.inspect, self.install, self.node):
            row.addWidget(button)
        runtime_layout.addLayout(row)
        layout.addWidget(runtime_box)
        model_box = QGroupBox()
        self._bindings.append((model_box.setTitle, "ocsetup.model_title"))
        model_layout = QVBoxLayout(model_box)
        form = QFormLayout()
        self.model_form = form
        self.provider = QComboBox()
        self.provider.addItem("", "ollama")
        self.provider.addItem("", "compatible")
        self.endpoint = QLineEdit()
        self.model = QComboBox()
        self.model.setEditable(True)
        self.context = QSpinBox()
        self.context.setRange(16384, 262144)
        self.context.setSingleStep(4096)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setMaxLength(4096)
        self.clear_key = QCheckBox()
        self._bindings.append((self.clear_key.setText, "ocsetup.clear_key"))
        for key, field in (
            ("provider", self.provider),
            ("endpoint", self.endpoint),
            ("model", self.model),
            ("context", self.context),
            ("key", self.key),
        ):
            form.addRow(self.label("ocsetup." + key), field)
        form.addRow(self.clear_key)
        model_layout.addLayout(form)
        model_layout.addWidget(self.label("ocsetup.key_hint"))
        self.local_row = QWidget()
        row = QHBoxLayout(self.local_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.local_buttons = []
        for action, key in (
            ("service", "ai.service"),
            ("check", "ocsetup.inventory"),
            ("pull", "ai.pull"),
            ("load", "ai.load"),
        ):
            button = self.button(key, lambda checked=False, action=action: self.start(action))
            row.addWidget(button)
            self.local_buttons.append((action, button))
        model_layout.addWidget(self.local_row)
        model_layout.addWidget(self.label("ocsetup.model_hint"))
        row = QHBoxLayout()
        self.save = self.button("ocsetup.save", lambda: self.start("save"))
        self.test = self.button("ocsetup.test", lambda: self.start("test"))
        row.addWidget(self.save)
        row.addWidget(self.test)
        model_layout.addLayout(row)
        model_layout.addWidget(self.label("ocsetup.test_hint"))
        layout.addWidget(model_box)
        layout.addStretch()
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.progress = QProgressBar()
        outer.addWidget(self.progress)
        row = QHBoxLayout()
        self.stop = self.button("workflow.cancel", self.stop_task)
        row.addWidget(self.stop)
        row.addStretch()
        row.addWidget(self.button("publish.close", self.reject))
        outer.addLayout(row)
        try:
            self._saved_model = load_openclaw_model(root)
            settings = load_settings(root)
            initial = self._saved_model or OpenClawModel(
                endpoint=settings.ollama_url, model=settings.ollama_model
            )
        except (WorkflowError, ValueError, OSError) as error:
            self._task_error = (
                error if isinstance(error, WorkflowError) else WorkflowError("ocsetup.invalid")
            )
            initial = OpenClawModel()
        self.provider.setCurrentIndex(self.provider.findData(initial.provider))
        self.endpoint.setText(initial.endpoint)
        self.model.setCurrentText(initial.model)
        self.context.setValue(initial.context)
        self.provider.activated.connect(self.provider_changed)
        self.provider.currentIndexChanged.connect(self.refresh)
        self.endpoint.textChanged.connect(self.refresh)
        self.model.currentTextChanged.connect(self.refresh)
        self.context.valueChanged.connect(self.refresh)
        self.key.textChanged.connect(self.refresh)
        self.clear_key.toggled.connect(self.refresh)
        from video_ai_studio.ui.connectivity import connectivity_monitor

        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self.refresh)
        self.retranslate()

    def label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        self._bindings.append((label.setText, key))
        return label

    def button(self, key, slot):
        button = QPushButton()
        button.setAutoDefault(False)
        self._bindings.append((button.setText, key))
        button.clicked.connect(slot)
        return button

    def current(self):
        return OpenClawModel(
            self.provider.currentData(),
            self.endpoint.text().strip(),
            self.model.currentText().strip(),
            self.context.value(),
        )

    def provider_changed(self):
        self.endpoint.setText(
            "http://127.0.0.1:11434" if self.provider.currentData() == "ollama" else ""
        )
        self.model.setCurrentText("")
        self.key.clear()
        self.clear_key.setChecked(False)
        self.refresh()

    def open_node(self):
        if network_policy().internet_allowed:
            QDesktopServices.openUrl(QUrl("https://nodejs.org/en/download"))

    def start(self, action):
        if self.busy:
            return
        model, key, clear = self.current(), self.key.text(), self.clear_key.isChecked()
        if action in {"install", "pull"}:
            question = self.text(
                "ocsetup.install_confirm" if action == "install" else "ocsetup.pull_confirm",
                model=model.model,
            )
            if (
                QMessageBox.question(
                    self,
                    self.text("ocsetup.title"),
                    question,
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
        if action == "test" and (model != self._saved_model or key or clear):
            self._task_error = WorkflowError("ocsetup.save_first")
            self.refresh()
            return
        task = {
            "inspect": lambda report, cancel: self.service.inspect(report, cancel),
            "install": lambda report, cancel: self.service.install(report, cancel),
            "save": lambda report, cancel: self.service.configure(
                model, key, clear, report, cancel
            ),
            "test": lambda report, cancel: self.service.probe(report, cancel),
        }.get(action, lambda report, cancel: self.service.ollama(model, action, report, cancel))
        self._notice = ("ocsetup.working", {})
        self.run_task(task, lambda result: self.done_action(action, result))

    def done_action(self, action, result):
        self._progress_event = None
        if action in {"inspect", "install"}:
            self._runtime = result
            self._notice = ("ocsetup.inspected", {})
        elif action == "save":
            self._saved_model = result
            self.key.clear()
            self.clear_key.setChecked(False)
            self._notice = ("ocsetup.saved", {})
        elif action in {"check", "service"}:
            current = self.model.currentText()
            self.model.clear()
            self.model.addItems(list(dict.fromkeys([*result.get("installed", []), current])))
            self.model.setCurrentText(current)
            self._notice = ("ocsetup.inventory_done", {"count": len(result.get("installed", []))})
        elif action == "test":
            self._notice = ("ocsetup.test_ok", {"model": result["model"]})
        else:
            self._notice = (
                "ai.loaded" if action == "load" else "ai.downloaded",
                {"model": result["model"]},
            )

    def refresh(self, *_):
        if not hasattr(self, "stop"):
            return
        free = not self.busy and not self._pending_close
        online = network_policy().internet_allowed
        local = self.provider.currentData() == "ollama"
        self.network.refresh()
        for field in (
            self.provider,
            self.endpoint,
            self.model,
            self.context,
            self.key,
            self.clear_key,
        ):
            field.setEnabled(free)
        self.key.setVisible(not local)
        self.model_form.setRowVisible(self.key, not local)
        self.clear_key.setVisible(not local)
        self.local_row.setVisible(local)
        for action, button in self.local_buttons:
            button.setEnabled(free and (action != "pull" or online))
        self.inspect.setEnabled(free)
        self.install.setEnabled(free and online)
        self.node.setEnabled(free and online)
        self.save.setEnabled(free)
        clean = (
            self.current() == self._saved_model
            and not self.key.text()
            and not self.clear_key.isChecked()
        )
        self.test.setEnabled(free and clean and (online or is_loopback(self.endpoint.text())))
        self.stop.setEnabled(self.busy)
        self.progress.setVisible(self.busy)
        if self.busy and self._progress_event is None:
            self.progress.setRange(0, 0)
        if self._runtime:
            self.runtime_status.setText(
                self.text(
                    "ocsetup.runtime_status",
                    node=self._runtime["node"] or self.text("ai.none"),
                    version=self._runtime["version"] or self.text("ai.none"),
                )
            )
        else:
            self.runtime_status.setText(self.text("ocsetup.start_hint"))
        if self._task_error:
            message = self.text(self._task_error.key, **self._task_error.params)
        elif self._progress_event:
            event = self._progress_event
            message = self.text(event.message, **event.params)
            self.progress.setRange(0, 100 if event.percent is not None else 0)
            if event.percent is not None:
                self.progress.setValue(event.percent)
        else:
            message = self.text(self._notice[0], **self._notice[1])
        self.status.setText(message)

    def retranslate(self):
        self.setWindowTitle(self.text("ocsetup.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        for index in range(self.provider.count()):
            self.provider.setItemText(
                index, self.text("ocsetup.provider." + self.provider.itemData(index))
            )
        self.key.setPlaceholderText(self.text("ocsetup.key_placeholder"))
        self.refresh()
