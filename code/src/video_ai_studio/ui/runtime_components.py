"""GPU dependency checklist and an explicit download/install action."""

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.providers.cuda_runtime import restart_required
from video_ai_studio.providers.runtime_packages import PACKAGES
from video_ai_studio.providers.system_info import gpu_vendor
from video_ai_studio.services.connectivity import network_policy


class RuntimeComponentsBox(QGroupBox):
    def __init__(self, text, start, parent=None, *, cancel=None):
        super().__init__(parent)
        self.text, self.start = text, start
        self._hardware = None
        self._busy = self._read_only = False
        self._cancel = cancel
        self._progress_message = None
        box = QVBoxLayout(self)
        self.gpu_summary = QLabel()
        self.gpu_summary.setWordWrap(True)
        self.gpu_summary.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.gpu_summary)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.hint)
        self.rows = {}
        for package in PACKAGES:
            label = QLabel()
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            self.rows[package.id] = label
            box.addWidget(label)
        self.terms = QLabel()
        self.terms.setWordWrap(True)
        box.addWidget(self.terms)
        self.agreed = QCheckBox()
        box.addWidget(self.agreed)
        row = QHBoxLayout()
        self.install = QPushButton()
        self.install.clicked.connect(lambda: start("runtime_install"))
        self.driver = QPushButton()
        self.driver_vendor = QComboBox()
        self.driver_vendor.currentIndexChanged.connect(self._driver_label)
        self.driver.clicked.connect(self._open_driver)
        row.addWidget(self.install)
        row.addWidget(self.driver_vendor)
        row.addWidget(self.driver)
        box.addLayout(row)
        self.install_status = QLabel()
        self.install_status.setWordWrap(True)
        self.install_status.setTextFormat(Qt.TextFormat.PlainText)
        self.install_status.hide()
        box.addWidget(self.install_status)
        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.hide()
        self.install_stop = QPushButton()
        self.install_stop.clicked.connect(self._stop)
        self.install_stop.hide()
        progress_row.addWidget(self.progress, 1)
        progress_row.addWidget(self.install_stop)
        box.addLayout(progress_row)
        self.actions = {"runtime_install": self.install}
        self.retranslate()

    def begin_install(self):
        self.progress.setRange(0, 0)
        self.progress.show()
        self.install_stop.setEnabled(True)
        self.install_stop.show()
        self.show_progress("ai.working", {}, None)

    def show_progress(self, key, params, percent=None):
        self._progress_message = (key, params)
        self.install_status.setText(self.text(key, **params))
        self.install_status.show()
        self.progress.setRange(0, 0 if percent is None else 100)
        if percent is not None:
            self.progress.setValue(percent)

    def finish_install(self):
        self.progress.hide()
        self.install_stop.hide()

    def _stop(self):
        self.install_stop.setEnabled(False)
        self.show_progress("ai.stopping", {}, None)
        if self._cancel:
            self._cancel()

    def _open_driver(self):
        try:
            network_policy().require_internet()
        except WorkflowError:
            return
        links = {
            "nvidia": "https://www.nvidia.com/Download/index.aspx",
            "amd": "https://www.amd.com/en/support/download/drivers.html",
            "intel": "https://www.intel.com/content/www/us/en/support/detect.html",
        }
        if url := links.get(self.driver_vendor.currentData()):
            QDesktopServices.openUrl(QUrl(url))

    def _driver_label(self, *_):
        vendor = self.driver_vendor.currentText() or "GPU"
        self.driver.setText(self.text("runtime.driver_vendor", vendor=vendor))

    def refresh(self, hardware=None, *, busy=False, read_only=False):
        self._hardware, self._busy, self._read_only = hardware, busy, read_only
        internet = network_policy().internet_allowed
        libraries = (hardware or {}).get("cuda_runtime", {})
        devices = (hardware or {}).get("gpu_devices") or [
            {"name": name, "vendor": gpu_vendor(name), "status": "detected"}
            for name in (hardware or {}).get("adapters", [])
        ]
        vendors = {device["vendor"] for device in devices if device["vendor"] != "unknown"}
        if (hardware or {}).get("cuda_count") or (hardware or {}).get("nvidia_devices"):
            vendors.add("nvidia")
        old_vendor = self.driver_vendor.currentData()
        self.driver_vendor.blockSignals(True)
        self.driver_vendor.clear()
        for key, title in (("nvidia", "NVIDIA"), ("amd", "AMD"), ("intel", "Intel")):
            if key in vendors:
                self.driver_vendor.addItem(title, key)
        if self.driver_vendor.findData(old_vendor) >= 0:
            self.driver_vendor.setCurrentIndex(self.driver_vendor.findData(old_vendor))
        self.driver_vendor.blockSignals(False)
        self._driver_label()
        lines = []
        for device in devices:
            backend = (
                "runtime.cuda_capability"
                if device["vendor"] == "nvidia"
                else "runtime.cpu_capability"
            )
            status = self.text("runtime.device_" + device.get("status", "detected"))
            lines.append(f"{device['name']} · {status} · {self.text(backend)}")
        self.gpu_summary.setText("\n".join(lines))
        nvidia = (
            "nvidia" in vendors
            or bool((hardware or {}).get("cuda_count"))
            or any("nvidia" in name.lower() for name in (hardware or {}).get("adapters", []))
        )
        checked = "components" in libraries
        pending_restart = bool(libraries.get("restart_required") or restart_required())
        usable = bool(
            (hardware or {}).get("cuda_count")
            and (hardware or {}).get("cuda_types")
            and not (hardware or {}).get("cuda_error")
        )
        missing = [
            package
            for package in PACKAGES
            if not libraries.get("components", {}).get(package.id, {}).get("ready")
        ]
        if pending_restart:
            hint = self.text("runtime.restart_check")
        elif hardware is None or not checked:
            hint = self.text("runtime.unchecked")
        elif not nvidia:
            hint = self.text("runtime.cpu_only")
        elif not usable:
            hint = self.text("runtime.driver_required")
        elif libraries.get("ready"):
            hint = self.text("runtime.ready")
        else:
            hint = self.text(
                "runtime.plan", mib=round(sum(package.size for package in missing) / 1024**2)
            )
        self.hint.setText(hint)
        for widget in (self.terms, self.agreed, self.install):
            widget.setVisible(nvidia or not checked)
        for package in PACKAGES:
            item = libraries.get("components", {}).get(package.id, {})
            status = (
                "runtime.component_pending"
                if pending_restart
                else "runtime.component_ready"
                if item.get("ready")
                else "runtime.component_upgrade"
                if item.get("upgrade")
                else "runtime.component_missing"
                if checked and nvidia
                else "runtime.unchecked_short"
            )
            self.rows[package.id].setText(f"{package.name}: {self.text(status)}")
            self.rows[package.id].setVisible(nvidia or not checked)
        allowed = bool(
            checked
            and nvidia
            and usable
            and missing
            and internet
            and self.agreed.isChecked()
            and not busy
            and not read_only
            and not pending_restart
        )
        self.install.setEnabled(allowed)
        self.agreed.setEnabled(not busy and not read_only)
        self.install.setToolTip(
            self.text("settings.read_only")
            if read_only
            else self.text("network.offline")
            if not internet
            else ""
        )
        self.driver.setEnabled(internet and bool(vendors) and not busy and not read_only)
        self.driver_vendor.setEnabled(internet and bool(vendors) and not busy and not read_only)
        self.terms.setOpenExternalLinks(internet)

    def retranslate(self):
        self.setTitle(self.text("runtime.title"))
        self.terms.setText(self.text("runtime.terms"))
        self.agreed.setText(self.text("runtime.agree"))
        self.install.setText(self.text("runtime.install"))
        self.driver.setText(self.text("runtime.driver_download"))
        self.install_stop.setText(self.text("ai.stop"))
        if self._progress_message:
            key, params = self._progress_message
            self.install_status.setText(self.text(key, **params))
        self.refresh(self._hardware, busy=self._busy, read_only=self._read_only)
