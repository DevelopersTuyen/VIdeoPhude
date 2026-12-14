"""Table, editor and background Google requests for a single-owner desktop app."""

import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from video_ai_studio.ui.background import CoverBackground

from key_manager.client import AdminClient, AdminError, Connection, random_key, valid_sheet_url
from key_manager.editor import RecordDialog, is_shared_trial
from key_manager.i18n import translate
from key_manager.settings import app_root, save_settings


def resource(name):
    return Path(getattr(sys, "_MEIPASS", app_root())) / name


def server_code():
    return (
        resource("server/Code.gs")
        if getattr(sys, "frozen", False)
        else app_root().parent / "license-server/Code.gs"
    )


def vn_now():
    return datetime.now(timezone(timedelta(hours=7)))


class Task(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, operation):
        super().__init__()
        self.operation, self.cancel = operation, Event()

    def run(self):
        try:
            self.succeeded.emit(self.operation(self.cancel))
        except AdminError as error:
            self.failed.emit(error.code)
        except Exception:
            self.failed.emit("server")
        finally:
            self.finished.emit()


class ConnectionDialog(QDialog):
    def __init__(self, connection, text, parent=None):
        super().__init__(parent)
        self.text = text
        self.setMinimumWidth(700)
        self.setWindowTitle(text("connection"))
        layout = QVBoxLayout(self)
        hint = QLabel(text("setup_hint"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        form = QFormLayout()
        self.inputs = {}
        for field, label in (
            ("spreadsheet_url", "sheet_url"),
            ("endpoint", "endpoint"),
            ("product_id", "product"),
            ("secret", "secret"),
        ):
            editor = QLineEdit(
                getattr(connection, field) or (secrets.token_hex(32) if field == "secret" else "")
            )
            if field == "secret":
                editor.setEchoMode(QLineEdit.EchoMode.Password)
            self.inputs[field] = editor
            form.addRow(text(label), editor)
        layout.addLayout(form)
        show = QCheckBox(text("show_secret"))
        show.toggled.connect(
            lambda checked: self.inputs["secret"].setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        layout.addWidget(show)
        row = QHBoxLayout()
        copy_secret = QPushButton(text("copy_secret"))
        copy_secret.clicked.connect(
            lambda: QApplication.clipboard().setText(self.inputs["secret"].text().strip())
        )
        row.addWidget(copy_secret)
        copy_code = QPushButton(text("copy_code"))
        copy_code.clicked.connect(
            lambda: QApplication.clipboard().setText(server_code().read_text(encoding="utf8"))
        )
        row.addWidget(copy_code)
        guide = QPushButton(text("guide"))
        guide.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(app_root() / "README.md")))
        )
        row.addWidget(guide)
        layout.addLayout(row)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setStyleSheet("color: #fb7185")
        layout.addWidget(self.feedback)
        buttons = QDialogButtonBox()
        buttons.addButton(text("save_connection"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(text("cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def value(self):
        return Connection(**{name: field.text().strip() for name, field in self.inputs.items()})

    def _validate(self):
        try:
            self.value().validate()
            save_settings(self.value(), self.parent().language)
        except AdminError as error:
            self.feedback.setText(self.text("error." + error.code))
            return
        self.accept()


class MainWindow(QMainWindow):
    columns = (
        "serial",
        "customer",
        "start",
        "end",
        "plan",
        "key",
        "device",
        "status",
        "notes",
    )

    def __init__(self, connection, language="vi", client_factory=AdminClient, auto_load=True):
        super().__init__()
        self.connection, self.language, self.client_factory = (
            connection,
            language,
            client_factory,
        )
        self.records, self.offset, self.total = [], 0, 0
        self._thread = self._worker = self._editor = None
        self._reload = self._closing = False
        self._operation, self._loaded_at = "", ""
        self.resize(1360, 790)
        self.setMinimumSize(1000, 650)
        icon = resource("assets/logo.png")
        if not icon.exists():
            icon = app_root().parent / "logo.png"
        self.setWindowIcon(QIcon(str(icon)))
        background = resource("assets/bg.png")
        if not background.is_file():
            background = app_root().parent / "bg.png"
        self._background = CoverBackground(background)
        body = QWidget()
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        header = QHBoxLayout()
        self.heading = QLabel()
        self.heading.setStyleSheet("font-size: 25px; font-weight: 600; color: #67e8f9")
        header.addWidget(self.heading)
        header.addStretch()
        self.owner_label = QLabel()
        header.addWidget(self.owner_label)
        self.language_box = QComboBox()
        self.language_box.addItem("Tiếng Việt", "vi")
        self.language_box.addItem("English", "en")
        self.language_box.setCurrentIndex(max(0, self.language_box.findData(language)))
        self.language_box.currentIndexChanged.connect(self._language_changed)
        header.addWidget(self.language_box)
        layout.addLayout(header)
        toolbar = QHBoxLayout()
        self.buttons = {}
        for key, action in (
            ("connection", self._settings),
            ("sheet", self._sheet),
            ("refresh", self.refresh),
            ("new", self._new),
            ("edit", self._edit),
            ("copy", self._copy),
        ):
            button = QPushButton()
            button.clicked.connect(lambda checked=False, fn=action: fn())
            self.buttons[key] = button
            toolbar.addWidget(button)
        toolbar.addStretch()
        layout.addLayout(toolbar)
        actions = QHBoxLayout()
        for key, value in (
            ("unlock", "Hoạt động"),
            ("lock", "Khóa"),
            ("revoke", "Thu hồi"),
            ("reset", None),
        ):
            button = QPushButton()
            button.clicked.connect(
                lambda checked=False, state=value: self._status(state) if state else self._reset()
            )
            self.buttons[key] = button
            actions.addWidget(button)
        actions.addStretch()
        self.search = QLineEdit()
        self.search.setMinimumWidth(280)
        self.search.returnPressed.connect(self._apply_filter)
        actions.addWidget(self.search, 1)
        self.status_filter = QComboBox()
        self.status_filter.currentIndexChanged.connect(self._apply_filter)
        actions.addWidget(self.status_filter)
        layout.addLayout(actions)
        self.table = QTableWidget(0, len(self.columns))
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemDoubleClicked.connect(lambda item: self._edit())
        self.table.itemSelectionChanged.connect(self._controls)
        layout.addWidget(self.table, 1)
        self.notice = QLabel()
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setStyleSheet("color: #fb7185")
        layout.addWidget(self.error)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setMaximumHeight(4)
        self.progress.hide()
        layout.addWidget(self.progress)
        footer = QHBoxLayout()
        self.footer = QLabel()
        footer.addWidget(self.footer, 1)
        for key, delta in (("previous", -200), ("next", 200)):
            button = QPushButton()
            button.clicked.connect(lambda checked=False, value=delta: self._page(value))
            self.buttons[key] = button
            footer.addWidget(button)
        layout.addLayout(footer)
        self.offline_note = QLabel()
        self.offline_note.setWordWrap(True)
        self.offline_note.setStyleSheet("color: #94a3b8")
        layout.addWidget(self.offline_note)
        self._retranslate()
        self._render()
        if auto_load and connection.endpoint:
            QTimer.singleShot(0, self.refresh)

    def text(self, key, **params):
        return translate(self.language, key, **params)

    def _language_changed(self):
        self.language = self.language_box.currentData()
        self._retranslate()
        try:
            save_settings(self.connection, self.language)
        except AdminError as error:
            self.error.setText(self.text("error." + error.code))

    def _retranslate(self):
        self.setWindowTitle(self.text("title"))
        self.heading.setText(self.text("title"))
        self.owner_label.setText(self.text("owner"))
        for key, button in self.buttons.items():
            button.setText(self.text(key))
        self.search.setPlaceholderText(self.text("search"))
        value = self.status_filter.currentData()
        self.status_filter.blockSignals(True)
        self.status_filter.clear()
        for key, data in (
            ("all", ""),
            ("active", "Hoạt động"),
            ("blocked", "Khóa"),
            ("revoked", "Thu hồi"),
        ):
            self.status_filter.addItem(self.text(key), data)
        self.status_filter.setCurrentIndex(max(0, self.status_filter.findData(value)))
        self.status_filter.blockSignals(False)
        self.table.setHorizontalHeaderLabels([self.text(key) for key in self.columns])
        for row, record in enumerate(self.records):
            if is_shared_trial(record):
                item = self.table.item(row, self.columns.index("device"))
                if item is not None:
                    item.setText(self.text("unlimited_devices"))
        if self._editor is not None:
            self._editor.retranslate(self.language)
        self.offline_note.setText(self.text("offline_note"))
        self._footer()
        self._controls()

    def _footer(self):
        self.footer.setText(
            self.text(
                "loaded",
                time=self._loaded_at,
                first=self.offset + 1 if self.records else 0,
                last=self.offset + len(self.records),
                total=self.total,
            )
            if self._loaded_at
            else self.text("empty")
        )

    def selected(self):
        index = self.table.currentRow()
        return self.records[index] if 0 <= index < len(self.records) else None

    def _controls(self):
        free, selected = self._thread is None, self.selected() is not None
        for key, button in self.buttons.items():
            button.setEnabled(
                free
                and (
                    selected
                    if key in {"edit", "copy", "lock", "unlock", "revoke", "reset"}
                    else True
                )
            )
        self.buttons["sheet"].setEnabled(free and valid_sheet_url(self.connection.spreadsheet_url))
        if selected and is_shared_trial(self.selected()):
            self.buttons["reset"].setEnabled(False)
        self.buttons["previous"].setEnabled(free and self.offset > 0)
        self.buttons["next"].setEnabled(free and self.offset + 200 < self.total)
        for widget in (self.table, self.search, self.status_filter, self.language_box):
            widget.setEnabled(free)
        if self._editor:
            self._editor.set_busy(not free)

    def _settings(self):
        dialog = ConnectionDialog(self.connection, self.text, self)
        if dialog.exec():
            self.connection = dialog.value()
            self.records, self.total, self.offset, self._loaded_at = [], 0, 0, ""
            self._render()
            self.error.clear()
            self.notice.setText(self.text("setup_saved"))

    def _sheet(self):
        if valid_sheet_url(self.connection.spreadsheet_url):
            QDesktopServices.openUrl(QUrl(self.connection.spreadsheet_url))

    def _apply_filter(self):
        self._load_page(0)

    def _page(self, delta):
        self._load_page(max(0, self.offset + delta))

    def refresh(self):
        self._load_page(self.offset)

    def _load_page(self, offset):
        self._run(
            "list",
            query=self.search.text().strip(),
            status=self.status_filter.currentData() or "",
            offset=offset,
        )

    def _render(self):
        self.table.setRowCount(len(self.records))
        for row, record in enumerate(self.records):
            for col, key in enumerate(self.columns):
                value = str(record.get(key, ""))
                if key == "device" and is_shared_trial(record):
                    value = self.text("unlimited_devices")
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if key == "status":
                    from PySide6.QtGui import QColor

                    item.setForeground(
                        QColor(
                            {
                                "Hoạt động": "#34d399",
                                "Khóa": "#fbbf24",
                                "Thu hồi": "#fb7185",
                            }.get(value, "#cbd5e1")
                        )
                    )
                self.table.setItem(row, col, item)
        for col, width in enumerate((55, 180, 115, 115, 110, 235, 160, 100, 180)):
            self.table.setColumnWidth(col, width)
        self._footer()
        self._controls()

    def _new(self):
        self._show_editor(None)

    def _edit(self):
        if self.selected():
            self._show_editor(self.selected())

    def _show_editor(self, record):
        if self._thread:
            return
        self._editor = RecordDialog(self.text, record, self)
        self._editor.save.clicked.connect(self._save_editor)
        self._editor.generate.clicked.connect(self._generate_key)
        self._editor.exec()
        self._editor.deleteLater()
        self._editor = None

    def _save_editor(self):
        record = self._editor.record
        self._editor.feedback.clear()
        self._run(
            ("save" if record.get("key") else "assign_key") if record else "create",
            key=self._editor.fields["key"].text(),
            fields=self._editor.values(),
            auto_duration=True,
            **({"revision": record["revision"], "row": record["row"]} if record else {}),
        )

    def _generate_key(self):
        if self._editor and self._editor.allow_generate:
            self._editor.feedback.clear()
            used = {row.get("key", "") for row in self.records}
            used.add(self._editor.fields["key"].text())
            candidate = random_key(used)
            self._editor.generated(candidate, checked=False)
            self._run("check_key", key=candidate)

    def _copy(self):
        if self.selected():
            QApplication.clipboard().setText(self.selected()["key"])
            self.notice.setText(self.text("copied"))

    def _status(self, status):
        record = self.selected()
        if not record or self._thread:
            return
        if (
            QMessageBox.question(
                self,
                self.text("confirm"),
                self.text("confirm_status", customer=record["customer"], status=status),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self._run("set_status", key=record["key"], revision=record["revision"], status=status)

    def _reset(self):
        record = self.selected()
        if not record or self._thread:
            return
        if is_shared_trial(record):
            self.notice.setText(self.text("error.trial_reset_unsupported"))
            return
        if (
            QMessageBox.question(
                self,
                self.text("confirm"),
                self.text("confirm_reset", customer=record["customer"]),
            )
            == QMessageBox.StandardButton.Yes
        ):
            self._run("reset_device", key=record["key"], revision=record["revision"])

    def _run(self, operation, **params):
        if self._thread:
            return
        try:
            self.connection.validate()
        except AdminError as error:
            self.error.setText(self.text("error." + error.code))
            if self._editor:
                self._editor.feedback.setStyleSheet("color: #fb7185")
                self._editor.feedback.setText(self.text("error." + error.code))
            return
        client = self.client_factory(self.connection)
        self._operation, self._reload = operation, False
        self._thread = QThread(self)
        self._worker = Task(lambda cancel: client.call(operation, cancel, **params))
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.succeeded.connect(self._success)
        self._worker.failed.connect(self._failure)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self.error.clear()
        self.progress.show()
        self.footer.setText(self.text("loading"))
        self._controls()
        self._thread.start()

    def _success(self, result):
        if self._closing:
            return
        if self._operation == "list":
            self.records, self.offset, self.total = (
                result["records"],
                result["offset"],
                result["total"],
            )
            self._loaded_at = vn_now().strftime("%H:%M:%S")
            self._render()
        elif self._operation == "check_key":
            if self._editor:
                self._editor.generated(result["key"])
        else:
            self._reload = True
            if self._editor:
                self._editor.accept()
            if self._operation == "reset_device":
                date = datetime.fromtimestamp(
                    result["transfer_after"], timezone(timedelta(hours=7))
                ).strftime("%d/%m/%Y %H:%M")
                self.notice.setText(self.text("reset_done", date=date))
            else:
                self.notice.setText(self.text("saved"))

    def _failure(self, code):
        message = self.text("error." + code)
        if self._operation not in {"list", "check_key"} and code not in {
            "upgrade",
            "duplicate_customer",
            "invalid_dates",
            "invalid_status",
        }:
            message += " " + self.text("uncertain")
        if self._operation == "check_key":
            message = self.text("key_unchecked") + " " + message
        self.error.setText(message)
        if self._editor:
            self._editor.feedback.setStyleSheet(
                "color: #fbbf24" if self._operation == "check_key" else "color: #fb7185"
            )
            self._editor.feedback.setText(message)

    def _finished(self):
        self._thread = self._worker = None
        self.progress.hide()
        self._footer()
        self._controls()
        if self._closing:
            self.close()
        elif self._reload:
            self._reload = False
            QTimer.singleShot(0, self.refresh)

    def paintEvent(self, event):
        self._background.paint(self)
        super().paintEvent(event)

    def closeEvent(self, event):
        if self._worker:
            self._closing = True
            self._worker.cancel.set()
            event.ignore()
        else:
            event.accept()
