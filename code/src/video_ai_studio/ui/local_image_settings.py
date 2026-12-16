"""Install once and configure the offline image model from either AI or creation settings."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from video_ai_studio.providers.local_images import LocalImageEngine, save_settings, settings
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.content_task import ContentTaskDialog


class LocalImageSettingsDialog(ContentTaskDialog):
    def __init__(self, root, text, parent=None, *, authorize=None):
        super().__init__(parent, authorize=authorize)
        self.root, self.text = root, text
        self.engine = LocalImageEngine(root)
        self._bindings = []
        self._status_key = "art.setup_hint"
        self.resize(740, 470)
        layout = QVBoxLayout(self)
        hint = QLabel()
        hint.setWordWrap(True)
        self._bindings.append((hint.setText, "art.setup_hint"))
        layout.addWidget(hint)
        self.device = QComboBox()
        self.device.addItem("CPU", "cpu")
        self.device.addItem("GPU · Vulkan", "vulkan")
        self.steps = QComboBox()
        for number in (4, 6, 8):
            self.steps.addItem(str(number), number)
        config = settings(root)
        self.device.setCurrentIndex(self.device.findData(config["device"]))
        self.steps.setCurrentIndex(self.steps.findData(config["steps"]))
        form = QFormLayout()
        for key, item in (("art.device", self.device), ("art.steps", self.steps)):
            label = QLabel()
            self._bindings.append((label.setText, key))
            form.addRow(label, item)
        layout.addLayout(form)
        row = QHBoxLayout()
        self.install = self.button("art.install", self._install)
        self.check = self.button("art.check", self._check)
        row.addWidget(self.install)
        row.addWidget(self.check)
        layout.addLayout(row)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        layout.addWidget(self.progress)
        layout.addStretch()
        row = QHBoxLayout()
        self.save = self.button("settings.save", self._save)
        self.stop = self.button("workflow.cancel", self.stop_task)
        row.addWidget(self.save)
        row.addWidget(self.stop)
        row.addWidget(self.button("publish.close", self.reject))
        layout.addLayout(row)
        self.retranslate()

    def button(self, key, action):
        button = QPushButton()
        button.setAutoDefault(False)
        button.clicked.connect(action)
        self._bindings.append((button.setText, key))
        return button

    def _save(self):
        save_settings(self.root, self.device.currentData(), self.steps.currentData())
        self._status_key = "art.settings_saved"
        self.refresh()

    def _install(self):
        self._save()
        device = self.device.currentData()
        self.run_task(
            lambda report, cancel: self.engine.install(report, cancel, device=device),
            self._installed,
        )

    def _installed(self, _):
        self._status_key = "art.installed"

    def _check(self):
        self._save()

        def task(report, cancel):
            self.engine._verified = None
            self.engine.prepare(cancel)
            return True

        self.run_task(task, lambda _: self._checked())

    def _checked(self):
        self._status_key = "art.checked"

    def refresh(self):
        if not hasattr(self, "progress"):
            return
        free = not self.busy and not self._pending_close
        self.device.setEnabled(free)
        self.steps.setEnabled(free)
        self.install.setEnabled(free and network_policy().internet_allowed)
        self.check.setEnabled(free)
        self.save.setEnabled(free)
        self.stop.setVisible(self.busy)
        self.progress.setVisible(self.busy)
        message = self.text(self._status_key)
        if self._task_error:
            message = self.text(self._task_error.key, **self._task_error.params)
        elif self.busy and self._progress_event:
            event = self._progress_event
            self.progress.setRange(0, 100 if event.percent is not None else 0)
            if event.percent is not None:
                self.progress.setValue(event.percent)
            message = self.text(event.message, **event.params)
        self.status.setText(message)

    def retranslate(self):
        self.setWindowTitle(self.text("art.settings"))
        for setter, key in self._bindings:
            setter(self.text(key))
        self.refresh()
