"""Model controls hosted by AI Settings, with one cancellable background operation."""

from dataclasses import replace

from PySide6.QtCore import Qt, QThread, Signal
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
from video_ai_studio.providers.acceleration import device_error, hardware_info
from video_ai_studio.providers.cuda_runtime import install_runtime
from video_ai_studio.providers.model_manager import manage_ollama, manage_whisper
from video_ai_studio.services.connectivity import is_loopback, network_policy
from video_ai_studio.services.hardware_advice import (
    GIB,
    TRANSLATION_MODELS,
    WHISPER_MODELS,
    model_warning,
    ollama_driver_advice,
    recommend_hardware,
)
from video_ai_studio.storage.config import parse_settings
from video_ai_studio.ui.catalog_models import CatalogModelsBox
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.network_status import NetworkStatus
from video_ai_studio.ui.runtime_components import RuntimeComponentsBox
from video_ai_studio.ui.worker import Worker


class AISettingsPanel(QWidget):
    idle = Signal()
    models_changed = Signal()
    hardware_changed = Signal(object)
    busy_changed = Signal(bool)

    def __init__(
        self, settings, endpoint, text, parent=None, *, read_only=False, runtime_info=None
    ):
        super().__init__(parent)
        self.settings, self.endpoint, self.text = settings, endpoint, text
        self._openclaw_root = getattr(parent, "root", None)
        self._openclaw_controller = getattr(parent, "social_controller", None)
        self.read_only, self.runtime_info = read_only, runtime_info
        self._hardware = None
        self._hardware_attempted = False
        self._requested_device = settings.device
        self._button_keys = {}
        self._status_message = ("ai.ready", {})
        self._inventory_result = None
        self._thread = self._worker = None
        self._action = ""
        self._image_dialog = None
        self._buttons = []
        self._actions = {}
        layout = QVBoxLayout(self)
        guide = QLabel(text("ai.guide"))
        guide.setWordWrap(True)
        guide.setOpenExternalLinks(True)
        self.guide = guide
        layout.addWidget(guide)
        self.openclaw_button = QPushButton(text("ocsetup.open"))
        self.openclaw_button.clicked.connect(self._open_openclaw)
        layout.addWidget(self.openclaw_button)
        self.image_settings_button = QPushButton(text("art.settings"))
        self.image_settings_button.clicked.connect(self._open_image_settings)
        layout.addWidget(self.image_settings_button)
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
        self.translation_advice, self.translation_apply = self._model_advice_row(box, "translation")
        self.driver_advice = QLabel()
        self.driver_advice.setWordWrap(True)
        self.driver_advice.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.driver_advice)
        self.driver_update = QPushButton(text("driver.open"))
        self.driver_update.clicked.connect(self._open_nvidia_driver)
        box.addWidget(self.driver_update)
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
            self._button_keys[action] = key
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
            self._button_keys[action] = key
        box.addLayout(row)
        self.whisper_advice, self.whisper_apply = self._model_advice_row(box, "whisper")
        layout.addWidget(speech)
        hardware = QGroupBox(text("ai.hardware_title"))
        hardware_layout = QVBoxLayout(hardware)
        self.hardware_status = QLabel()
        self.hardware_status.setWordWrap(True)
        self.hardware_status.setTextFormat(Qt.TextFormat.PlainText)
        hardware_layout.addWidget(self.hardware_status)
        self.hardware_button = QPushButton(text("ai.hardware_check"))
        self.hardware_button.clicked.connect(lambda: self._start("hardware"))
        hardware_layout.addWidget(self.hardware_button)
        self._buttons.append(self.hardware_button)
        self._actions["hardware"] = self.hardware_button
        self._button_keys["hardware"] = "ai.hardware_check"
        self.cuda_help_button = QPushButton(text("ai.cuda_help"))
        self.cuda_help_button.setCheckable(True)
        hardware_layout.addWidget(self.cuda_help_button)
        self.cuda_guide = QLabel(text("ai.cuda_guide"))
        self.cuda_guide.setWordWrap(True)
        self.cuda_guide.setVisible(False)
        self.cuda_help_button.toggled.connect(self.cuda_guide.setVisible)
        hardware_layout.addWidget(self.cuda_guide)
        layout.insertWidget(2, hardware)
        self.runtime_components = RuntimeComponentsBox(text, self._start, self, cancel=self.cancel)
        for action, button in self.runtime_components.actions.items():
            self._buttons.append(button)
            self._actions[action] = button
        self.runtime_components.agreed.toggled.connect(self._network_changed)
        layout.insertWidget(3, self.runtime_components)
        narration = QGroupBox(text("voice.title"))
        narration_layout = QVBoxLayout(narration)
        narration_hint = QLabel(text("voice.setup_hint"))
        narration_hint.setWordWrap(True)
        narration_layout.addWidget(narration_hint)
        self.voice_library_button = QPushButton(text("voices.open"))
        self.voice_library_button.clicked.connect(self._open_voice_library)
        narration_layout.addWidget(self.voice_library_button)
        layout.addWidget(narration)
        self._groups = [
            (ollama, "ai.translation"),
            (speech, "ai.speech"),
            (hardware, "ai.hardware_title"),
            (narration, "voice.title"),
        ]
        self._labels = [
            (guide, "ai.guide"),
            (hint, "ai.whisper_guide"),
            (narration_hint, "voice.setup_hint"),
            (self.voice_library_button, "voices.open"),
            (self.cuda_help_button, "ai.cuda_help"),
            (self.cuda_guide, "ai.cuda_guide"),
            (self.driver_update, "driver.open"),
        ]
        self.status = QLabel(text("ai.ready"))
        self.status.setWordWrap(True)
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
        self._render_hardware()
        self.model.currentTextChanged.connect(self._render_advice)
        self.whisper.currentTextChanged.connect(self._render_advice)
        if self._openclaw_controller is not None:
            self._openclaw_controller.changed.connect(self._network_changed)
        self._render_advice()

    def _model_advice_row(self, layout, kind):
        row = QHBoxLayout()
        label = QLabel()
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        button = QPushButton(self.text("advice.apply_model"))
        button.clicked.connect(lambda: self._apply_model(kind))
        row.addWidget(label, 1)
        row.addWidget(button)
        layout.addLayout(row)
        return label, button

    def ensure_hardware(self):
        if not self._hardware_attempted and not self.busy:
            self._start("hardware")

    def set_requested_device(self, device):
        self._requested_device = device
        self._render_advice()

    def _apply_model(self, kind):
        if self.read_only or self.busy or self._hardware is None:
            return
        advice = recommend_hardware(self._hardware, self._requested_device)
        field, model = (
            (self.whisper, advice.whisper_model)
            if kind == "whisper"
            else (self.model, advice.translation_model)
        )
        field.setCurrentText(model)
        self._status("advice.model_applied", model=model)

    def _render_advice(self, *_):
        if self._hardware is None:
            message = self.text("advice.reading" if self.busy else "advice.unavailable")
            self.whisper_advice.setText(message)
            self.translation_advice.setText(message)
        else:
            advice = recommend_hardware(self._hardware, self._requested_device)
            for label, field, model, choices, reason in (
                (
                    self.whisper_advice,
                    self.whisper,
                    advice.whisper_model,
                    WHISPER_MODELS,
                    advice.reason,
                ),
                (
                    self.translation_advice,
                    self.model,
                    advice.translation_model,
                    TRANSLATION_MODELS,
                    "advice.reason_translation",
                ),
            ):
                lines = [self.text("advice.model", model=model, reason=self.text(reason))]
                if warning := model_warning(field.currentText(), model, choices):
                    lines.append(self.text(warning))
                if (
                    self._requested_device == "cuda"
                    and advice.device != "cuda"
                    and field is self.whisper
                ):
                    lines.append(self.text("advice.cuda_setup"))
                for warning in advice.warnings:
                    if field is self.whisper or warning in {
                        "advice.memory_unknown",
                        "advice.low_ram",
                        "advice.low_available",
                    }:
                        lines.append(self.text(warning))
                label.setText("\n".join(dict.fromkeys(lines)))
        self._advice_buttons()

    def _advice_buttons(self):
        for button in (self.whisper_apply, self.translation_apply):
            button.setEnabled(self._hardware is not None and not self.busy and not self.read_only)
            button.setToolTip(self.text("settings.read_only") if self.read_only else "")

    def hardware_summary(self):
        if self._hardware is None:
            return self.text("advice.reading" if self.busy else "advice.unavailable")
        data = self._hardware
        unknown = self.text("advice.unknown")

        def memory(value):
            return f"{value / GIB:.1f} GiB" if value is not None else unknown

        lines = [
            self.text(
                "advice.cpu",
                name=data.get("cpu_name") or unknown,
                threads=data.get("cpu_threads") or unknown,
            ),
            self.text(
                "advice.ram",
                total=memory(data.get("ram_total")),
                available=memory(data.get("ram_available")),
            ),
            self.text("ai.hardware_adapters", names=", ".join(data.get("adapters", [])) or unknown),
        ]
        for board in data.get("nvidia_devices", []):
            lines.append(
                self.text(
                    "advice.gpu_memory",
                    name=board["name"],
                    memory=memory(board.get("memory_total")),
                )
            )
        if message := self._driver_text():
            lines.append(message)
        return "\n".join(lines)

    def _driver_text(self):
        if self._hardware is None:
            return ""
        advice = ollama_driver_advice(self._hardware)
        if advice["state"] == "not_applicable":
            return ""
        if advice["state"] == "unknown":
            return self.text("driver.unknown")
        return (
            self.text("driver.version", version=advice["version"])
            + "\n"
            + self.text("driver." + advice["state"], **advice)
            + "\n"
            + self.text("driver.policy")
        )

    def _render_driver_advice(self):
        message = self._driver_text()
        self.driver_advice.setText(message)
        self.driver_advice.setVisible(bool(message))
        self.driver_update.setVisible(bool(message))
        self.driver_update.setEnabled(
            bool(message) and network_policy().internet_allowed and not self.busy
        )

    def _open_nvidia_driver(self):
        # Reuse the guarded official vendor link; the app never executes a driver installer.
        if not network_policy().internet_allowed or self.busy or not self._driver_text():
            return
        combo = self.runtime_components.driver_vendor
        if (index := combo.findData("nvidia")) >= 0:
            combo.setCurrentIndex(index)
            self.runtime_components._open_driver()

    def _network_changed(self, *_):
        internet = network_policy().internet_allowed
        self.image_settings_button.setEnabled(not self.busy and not self.read_only)
        if self._image_dialog is not None:
            self._image_dialog.refresh()
        self.voice_library_button.setEnabled(not self.busy)
        self.network_status.refresh()
        self.openclaw_button.setEnabled(
            not self.busy
            and not self.read_only
            and self._openclaw_root is not None
            and not getattr(self._openclaw_controller, "busy", False)
        )
        for action, button in self._actions.items():
            allowed = (
                internet
                if action in {"pull", "whisper_pull", "runtime_install"}
                or action.startswith("catalog_pull:")
                else True
                if action in {"whisper_check", "hardware"} or action.startswith("catalog_check:")
                else internet or is_loopback(self.endpoint.text())
            )
            mutable = action not in {
                "hardware",
                "check",
                "whisper_check",
            } and not action.startswith("catalog_check:")
            blocked = self.read_only and mutable
            button.setEnabled(not self.busy and allowed and not blocked)
            button.setToolTip(
                self.text("settings.read_only")
                if blocked
                else ""
                if allowed
                else self.text("network.offline")
            )
        for field in (self.model, self.whisper, self.endpoint):
            field.setEnabled(not self.busy and not self.read_only)
        self.guide.setOpenExternalLinks(internet)
        self.cuda_guide.setOpenExternalLinks(internet)
        self.cuda_guide.setToolTip("" if internet else self.text("network.offline"))
        self._advice_buttons()
        self.runtime_components.refresh(self._hardware, busy=self.busy, read_only=self.read_only)
        self._render_driver_advice()

    def _open_openclaw(self):
        if (
            self.busy
            or self.read_only
            or self._openclaw_root is None
            or getattr(self._openclaw_controller, "busy", False)
        ):
            return
        from video_ai_studio.ui.openclaw_settings import OpenClawSettingsDialog

        controller = self._openclaw_controller
        timer_active = controller is not None and controller.timer.isActive()
        if controller is not None:
            controller.timer.stop()
        try:
            OpenClawSettingsDialog(self._openclaw_root, self.text, self).exec()
        finally:
            if timer_active and not controller._closed:
                controller.timer.start()

    def _open_voice_library(self):
        if self.busy:
            return
        from video_ai_studio.providers.speech import SpeechSynthesizer
        from video_ai_studio.runtime import project_root
        from video_ai_studio.ui.voice_library_dialog import VoiceLibraryDialog

        root = self._openclaw_root or project_root()
        speech = SpeechSynthesizer(root)
        try:
            VoiceLibraryDialog(root, self.text, speech, self, selectable=False).exec()
        finally:
            speech.vieneu.close()

    def _open_image_settings(self):
        if self.busy or self.read_only:
            return
        from video_ai_studio.runtime import project_root
        from video_ai_studio.ui.local_image_settings import LocalImageSettingsDialog

        dialog = LocalImageSettingsDialog(self._openclaw_root or project_root(), self.text, self)
        self._image_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._image_dialog = None
            dialog.deleteLater()
            self.idle.emit()

    @property
    def busy(self):
        return self._thread is not None or self._image_dialog is not None

    def _start(self, action):
        if self.busy:
            return
        if (
            self.read_only
            and action not in {"hardware", "check", "whisper_check"}
            and not action.startswith("catalog_check:")
        ):
            self._status("settings.read_only")
            return
        try:
            if action in {"pull", "whisper_pull", "runtime_install"} or action.startswith(
                "catalog_pull:"
            ):
                network_policy().require_internet()
            elif action not in {
                "hardware",
                "whisper_check",
                "runtime_install",
            } and not action.startswith("catalog_check:"):
                network_policy().require_url(self.endpoint.text())
            settings = self.settings
            if action in {"service", "check", "load", "pull"}:
                validated = parse_settings(
                    self.settings.output_dir, {"ollama_url": self.endpoint.text()}
                )
                settings = replace(self.settings, ollama_url=validated.ollama_url)
        except WorkflowError as exc:
            self._status(exc.key, **exc.params)
            return
        except ValueError as exc:
            self._status("ai.error", detail=str(exc))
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
        if action == "hardware":
            self._hardware_attempted = True

            def task(report, cancel):
                return {"hardware": hardware_info(cancel)}

        if action == "runtime_install":
            accepted = self.runtime_components.agreed.isChecked()

            def task(report, cancel):
                return install_runtime(report, cancel, accepted=accepted)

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
        self._status("ai.working")
        self._render_advice()
        self.runtime_components.refresh(self._hardware, busy=True, read_only=self.read_only)
        if action == "runtime_install":
            self.runtime_components.begin_install()
        self.busy_changed.emit(True)
        self._thread.start()

    def _on_progress(self, kind, token, event):
        self._status(event["key"], **event.get("params", {}))
        percent = event.get("percent")
        self.progress.setRange(0, 0 if percent is None else 100)
        if percent is not None:
            self.progress.setValue(percent)
        if self._action == "runtime_install":
            self.runtime_components.show_progress(event["key"], event.get("params", {}), percent)

    def _on_success(self, kind, token, result):
        if "hardware" in result:
            self._hardware = result["hardware"]
            self._render_hardware()
            self._render_advice()
            self.hardware_changed.emit(self._hardware)
            self.runtime_components.refresh(
                self._hardware, busy=self.busy, read_only=self.read_only
            )
            if self._action == "runtime_install":
                self._status(
                    "runtime.restart"
                    if result.get("runtime_restart")
                    else "runtime.installed"
                    if self._hardware.get("cuda_libraries_ready")
                    else "runtime.verify_failed"
                )
            else:
                self._status("ai.hardware_checked")
            if self._action == "runtime_install":
                key, params = self._status_message
                self.runtime_components.show_progress(key, params, 100)
            return
        if self._action.startswith("catalog_"):
            key = self.catalog.finished(self._action, result)
            self._status(key, model=result["model"])
            return
        if "installed" in result:
            self._inventory_result = result
            current = self.model.currentText()
            self.model.clear()
            self.model.addItems(list(dict.fromkeys([*result["installed"], current])))
            self.model.setCurrentText(current)
            installed = "\n".join(result["installed"]) or self.text("ai.none")
            running = ", ".join(result.get("running", [])) or self.text("ai.none")
            self.inventory.setPlainText(
                self.text("ai.inventory", installed=installed, running=running)
            )
            self._render_ollama_devices(result)
        key = {
            "check": "ai.checked",
            "service": "ai.service_ready",
            "load": "ai.loaded",
            "pull": "ai.downloaded",
            "whisper_pull": "ai.whisper_ready",
        }.get(self._action)
        if self._action == "whisper_check":
            key = "ai.whisper_ready" if result["ready"] else "ai.whisper_missing"
        self._status(key, model=result.get("model", ""))
        if self._action == "pull":
            self.inventory.appendPlainText(self.text("ai.downloaded", model=result["model"]))
        self.models_changed.emit()

    def _on_error(self, kind, token, error):
        self._status(error.key, **error.params)
        if self._action == "runtime_install":
            self.runtime_components.show_progress(error.key, error.params)

    def _finished(self):
        self._thread = self._worker = None
        for button in self._buttons:
            button.setEnabled(True)
        self._network_changed()
        self.model.setEnabled(not self.read_only)
        self.whisper.setEnabled(not self.read_only)
        self.endpoint.setEnabled(not self.read_only)
        self.stop.hide()
        self.progress.hide()
        if self._action == "runtime_install":
            self.runtime_components.finish_install()
        self._render_advice()
        self.busy_changed.emit(False)
        self.idle.emit()

    def cancel(self):
        if self._image_dialog is not None:
            self._image_dialog.reject()
        if self._worker:
            self._worker.cancel.set()
            self.stop.setEnabled(False)
            self._status("ai.stopping")

    def _status(self, key, **params):
        self._status_message = (key, params)
        self.status.setText(self.text(key, **params))

    def _render_hardware(self):
        self._render_driver_advice()
        lines = [self.text("ai.hardware_scope")]
        runtime = self.runtime_info() if callable(self.runtime_info) else self.runtime_info
        lines.append(
            self.text("ai.hardware_loaded", **runtime)
            if runtime
            else self.text("ai.hardware_not_loaded")
        )
        if self._hardware is not None:
            data = self._hardware
            lines.append(self.hardware_summary())
            lines.append(
                self.text(
                    "ai.hardware_cuda",
                    count=data["cuda_count"],
                    types=", ".join(data["cuda_types"]) or "—",
                )
            )
            lines.append(self.text("ai.hardware_cpu", types=", ".join(data["cpu_types"])))
            lines.append(
                self.text("ai.hardware_auto_cuda" if data["cuda_count"] else "ai.hardware_auto_cpu")
            )
            if data.get("cuda_error"):
                issue = device_error(RuntimeError(data["cuda_error"]), "cuda", "auto")
                lines.append(self.text(issue.key, **issue.params))
        self.hardware_status.setText("\n".join(lines))

    def _render_ollama_devices(self, result):
        self.inventory.appendPlainText(
            self.text(
                "driver.ollama_version",
                version=result.get("ollama_version") or self.text("advice.unknown"),
            )
        )
        if "running_devices" not in result:
            return
        if not result["running_devices"]:
            self.inventory.appendPlainText(self.text("ai.ollama_not_loaded"))
        for model in result["running_devices"]:
            size = model.get("size_vram")
            key = (
                "ai.ollama_vram"
                if isinstance(size, (int, float)) and size > 0
                else "ai.ollama_cpu"
                if size == 0
                else "ai.ollama_unknown"
            )
            self.inventory.appendPlainText(
                self.text(key, model=model["name"], mib=round((size or 0) / 1024**2))
            )

    def retranslate(self):
        self.openclaw_button.setText(self.text("ocsetup.open"))
        self.image_settings_button.setText(self.text("art.settings"))
        if self._image_dialog is not None:
            self._image_dialog.retranslate()
        for widget, key in self._labels:
            widget.setText(self.text(key))
        for widget, key in self._groups:
            widget.setTitle(self.text(key))
        for action, key in self._button_keys.items():
            self._actions[action].setText(self.text(key))
        self.stop.setText(self.text("ai.stop"))
        self.whisper_apply.setText(self.text("advice.apply_model"))
        self.translation_apply.setText(self.text("advice.apply_model"))
        self.catalog.retranslate()
        self.runtime_components.retranslate()
        if self._inventory_result is not None:
            data = self._inventory_result
            self.inventory.setPlainText(
                self.text(
                    "ai.inventory",
                    installed="\n".join(data["installed"]) or self.text("ai.none"),
                    running=", ".join(data.get("running", [])) or self.text("ai.none"),
                )
            )
            self._render_ollama_devices(data)
        else:
            self.inventory.setPlainText(self.text("ai.unchecked"))
        key, params = self._status_message
        self._status(key, **params)
        self._render_hardware()
        self._render_advice()
        self._network_changed()
