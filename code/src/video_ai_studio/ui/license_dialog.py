"""Activation, renewal refresh and device release without blocking the Qt event loop."""

from datetime import datetime, timedelta, timezone

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.branding import APP_NAME, application_icon
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.network_status import NetworkStatus
from video_ai_studio.ui.support_dialog import SupportDialog
from video_ai_studio.ui.worker import Worker


def license_date(value):
    return datetime.fromtimestamp(value, timezone(timedelta(hours=7))).strftime(
        "%d/%m/%Y %H:%M (UTC+7)"
    )


class LicenseDialog(BrandedDialog):
    def __init__(self, manager, text, parent=None, auto_refresh=False, startup_check=False):
        super().__init__(parent)
        self.manager, self.text = manager, text
        self._support_dialog = None
        self._thread = self._worker = None
        self._pending_close = False
        self._retry_on_network = False
        self._startup_check = startup_check
        self._refresh_queued = bool(
            auto_refresh and manager.policy.enabled and manager.has_credentials
        )
        self.setWindowTitle(APP_NAME + " • " + text("license.title"))
        self.setWindowIcon(application_icon())
        self.setMinimumWidth(620)
        layout = QVBoxLayout(self)
        title_row = QHBoxLayout()
        title = QLabel(APP_NAME)
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #38bdf8;")
        title_row.addWidget(title)
        # License checks need a connection only, so the dot ignores license state here.
        self.network_status = NetworkStatus(text, self, require_license=False)
        self.network_status.recheck.connect(self._check_network)
        title_row.addWidget(self.network_status, 1)
        layout.addLayout(title_row)
        hint = QLabel(text("license.hint"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        form = QFormLayout()
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("VOT-…")
        self.key.setMaxLength(120)
        self.key.setText(manager.saved_key)
        key_container = QWidget()
        key_row = QHBoxLayout(key_container)
        key_row.setContentsMargins(0, 0, 0, 0)
        key_row.addWidget(self.key, 1)
        self.clear_key = QPushButton(text("license.clear_key"))
        self.clear_key.clicked.connect(lambda: self._start("clear"))
        key_row.addWidget(self.clear_key)
        self.show_key = QCheckBox(text("license.show_key"))
        self.show_key.toggled.connect(
            lambda show: self.key.setEchoMode(
                QLineEdit.EchoMode.Normal if show else QLineEdit.EchoMode.Password
            )
        )
        form.addRow(text("license.key"), key_container)
        form.addRow(self.show_key)
        device_container = QWidget()
        device_row = QHBoxLayout(device_container)
        device_row.setContentsMargins(0, 0, 0, 0)
        self.device = QLineEdit(manager.device)
        self.device.setReadOnly(True)
        copy = QPushButton(text("license.copy_device"))
        copy.clicked.connect(lambda: QApplication.clipboard().setText(manager.device))
        device_row.addWidget(self.device, 1)
        device_row.addWidget(copy)
        form.addRow(text("license.device_label"), device_container)
        layout.addLayout(form)
        key_hint = QLabel(text("license.saved_key_hint"))
        key_hint.setWordWrap(True)
        layout.addWidget(key_hint)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        layout.addWidget(self.details)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setStyleSheet("color: #fca5a5;")
        layout.addWidget(self.error)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setStyleSheet("color: #34d399;")
        layout.addWidget(self.feedback)
        row = QHBoxLayout()
        self.save_key = QPushButton(text("license.save_key"))
        self.refresh = QPushButton(text("license.refresh"))
        self.release = QPushButton(text("license.release"))
        self.save_key.clicked.connect(lambda: self._start("save"))
        self.refresh.clicked.connect(lambda: self._start("refresh"))
        self.release.clicked.connect(self._release)
        for button in (self.save_key, self.refresh, self.release):
            row.addWidget(button)
        layout.addLayout(row)
        note = QLabel(text("license.offline_hint"))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.register_button = QPushButton(text("support.register"))
        self.register_button.clicked.connect(self._open_registration)
        layout.addWidget(self.register_button)
        buttons = QDialogButtonBox()
        self.continue_button = buttons.addButton(
            text("license.continue"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        buttons.addButton(text("settings.cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._continue)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self._network_changed)
        self.key.textChanged.connect(self._update)
        self._update()
        self.ensurePolished()
        self.resize(max(self.minimumWidth(), self.sizeHint().width()), self.sizeHint().height())
        if self._refresh_queued:
            QTimer.singleShot(0, self._refresh_on_open)

    def _open_registration(self):
        if self._support_dialog is None:
            self._support_dialog = SupportDialog(self.text, self, registration=True)
            self._support_dialog.finished.connect(self._support_closed)
            self._support_dialog.open()

    def _support_closed(self, _result):
        self._support_dialog = None

    def _check_network(self):
        monitor = connectivity_monitor()
        if monitor:
            monitor.check()
        if network_policy().connected and self.manager.has_credentials and not self._thread:
            self._start("refresh")
        elif not self.manager.has_credentials:
            self.error.setText(self.text("license.save_first"))

    def _network_changed(self, *_):
        if not network_policy().connected:
            self.manager.mark_offline()
        elif self._startup_check and self.manager.has_credentials and not self._pending_close:
            if self._thread:
                self._retry_on_network = True
            elif not self._refresh_queued:
                self._refresh_queued = True
                QTimer.singleShot(0, self._refresh_on_open)
        self._update()

    def _refresh_on_open(self):
        self._refresh_queued = False
        if not self._pending_close:
            self._start("refresh")

    def _update(self):
        status = self.manager.status()
        self.status.setText(self.text("license." + status.kind))
        lines = []
        if status.customer:
            lines.append(self.text("license.customer", name=status.customer))
        if self.manager.policy.enabled and (status.allowed or status.license_exp is not None):
            lines.append(
                self.text(
                    "license.ends",
                    date=license_date(status.license_exp)
                    if status.license_exp
                    else self.text("license.lifetime"),
                )
            )
        if status.allowed and self.manager.policy.enabled:
            lines.append(
                self.text("license.offline_until", date=license_date(status.offline_until))
            )
            lines.append(self.text("license.online" if status.online else "license.using_offline"))
        if status.transfer_after:
            lines.append(
                self.text("license.transfer_after", date=license_date(status.transfer_after))
            )
        self.details.setText("\n".join(lines))
        free = self._thread is None and not self._refresh_queued
        enabled = self.manager.policy.enabled
        connected = network_policy().connected
        self.network_status.refresh()
        saved = bool(self.manager.saved_key)
        self.save_key.setEnabled(free and enabled and not saved and bool(self.key.text().strip()))
        self.clear_key.setEnabled(free and enabled and saved)
        self.refresh.setEnabled(free and enabled and connected and self.manager.has_credentials)
        self.release.setEnabled(free and enabled and connected and self.manager.has_credentials)
        self.key.setEnabled(free and enabled)
        self.key.setReadOnly(saved)
        self.continue_button.setEnabled(free and status.allowed)
        if self._refresh_queued or self._thread is not None:
            self.status.setText(self.text("license.checking"))
        color = "#7dd3fc" if not free else "#34d399" if status.allowed else "#fca5a5"
        self.status.setStyleSheet(f"font-weight: bold; color: {color};")

    def _start(self, action):
        if self._thread or self._refresh_queued or self._pending_close:
            return
        if action in {"activate", "deactivate"}:
            try:
                network_policy().require_connection()
            except WorkflowError:
                self.error.setText(self.text("network.offline"))
                return
        key = self.key.text()
        if action == "activate" and not key.strip():
            self.error.setText(self.text("license.enter_key"))
            return
        task = (
            (lambda report, cancel: self.manager.activate(key, cancel))
            if action == "activate"
            else (lambda report, cancel: self.manager.deactivate(cancel))
            if action == "deactivate"
            else (lambda report, cancel: self.manager.save_key(key))
            if action == "save"
            else (lambda report, cancel: self.manager.clear_key())
            if action == "clear"
            else (lambda report, cancel: self.manager.refresh(cancel))
        )
        self._action = action
        self._thread = QThread(self)
        self._worker = Worker("license", 0, task)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.succeeded.connect(self._success)
        self._worker.failed.connect(self._failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self.error.clear()
        self.feedback.clear()
        self._update()
        self.status.setText(self.text("license.checking"))
        self._thread.start()

    def _success(self, kind, token, value):
        self.key.setText(self.manager.saved_key)
        if self._action in {"save", "clear"}:
            self.feedback.setText(
                self.text("license.key_saved" if self._action == "save" else "license.key_cleared")
            )
        self._update()

    def _failed(self, kind, token, error):
        self._update()
        self.error.setText(self.text(error.key, **error.params))

    def _finished(self):
        self._thread = self._worker = None
        self._update()
        if self._pending_close:
            self.reject()
        elif self._retry_on_network:
            self._retry_on_network = False
            if (
                network_policy().connected
                and self.manager.has_credentials
                and not self.manager.status().online
            ):
                self._refresh_queued = True
                self._update()
                QTimer.singleShot(0, self._refresh_on_open)
            elif (
                self._startup_check
                and self.manager.status().allowed
                and self.manager.status().online
            ):
                self.accept()
        elif self._startup_check:
            status = self.manager.status()
            if status.allowed and status.online:
                self.accept()

    def _release(self):
        if (
            QMessageBox.question(
                self, self.text("license.release"), self.text("license.release_warning")
            )
            == QMessageBox.StandardButton.Yes
        ):
            self._start("deactivate")

    def _continue(self):
        if (
            not self._thread
            and not self._refresh_queued
            and not self._pending_close
            and self.manager.status().allowed
        ):
            self.accept()

    def reject(self):
        self._pending_close = True
        if self._worker:
            self._worker.cancel.set()
            return
        super().reject()

    def closeEvent(self, event):
        if self._worker:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)
