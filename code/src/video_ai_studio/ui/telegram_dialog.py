"""Per-customer bot configuration and explicit pairing; closing keeps the bot running."""

from dataclasses import replace

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.telegram import bot_token
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.content_task import ContentTaskDialog
from video_ai_studio.ui.i18n import LANGUAGES


class TelegramDialog(ContentTaskDialog):
    def __init__(self, controller, text, parent=None):
        super().__init__(parent, authorize=controller.licensing.require_access)
        self.controller, self.text = controller, text
        self._bindings = []
        self.resize(720, 620)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setTextFormat(Qt.TextFormat.PlainText)
        self._bindings.append((self.hint.setText, "telegram.setup_hint"))
        layout.addWidget(self.hint)
        form = QFormLayout()
        self.token = QLineEdit(controller.store.settings.token)
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.token.setMaxLength(160)
        self.show_token = QCheckBox()
        self._bindings.append((self.show_token.setText, "telegram.show_token"))
        self.show_token.toggled.connect(
            lambda visible: self.token.setEchoMode(
                QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
            )
        )
        self.owner, self.bot_name, self.pair = QLineEdit(), QLineEdit(), QLineEdit()
        for field in (self.owner, self.bot_name, self.pair):
            field.setReadOnly(True)
        self.language = QComboBox()
        for code, name in LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(self.language.findData(controller.store.settings.language))
        for key, field in (
            ("token", self.token),
            ("bot_name", self.bot_name),
            ("owner", self.owner),
            ("pair_command", self.pair),
            ("bot_language", self.language),
        ):
            form.addRow(text("telegram." + key), field)
            self._bindings.append((form.labelForField(field).setText, "telegram." + key))
        layout.addLayout(form)
        layout.addWidget(self.show_token)
        self.autostart, self.compress = QCheckBox(), QCheckBox()
        self.autostart.setChecked(controller.store.settings.autostart)
        self.compress.setChecked(controller.store.settings.compress)
        self._bindings += [
            (self.autostart.setText, "telegram.autostart"),
            (self.compress.setText, "telegram.compress_option"),
        ]
        layout.addWidget(self.autostart)
        layout.addWidget(self.compress)
        pair_row = QHBoxLayout()
        self.open_bot = self._button("telegram.open_bot", self._open_bot)
        self.copy_pair = self._button(
            "telegram.copy_pair", lambda: QGuiApplication.clipboard().setText(self.pair.text())
        )
        self.new_pair = self._button("telegram.new_pair", self._new_pair)
        for button in (self.open_bot, self.copy_pair, self.new_pair):
            pair_row.addWidget(button)
        layout.addLayout(pair_row)
        self.unlink = self._button("telegram.unlink", self._unlink)
        layout.addWidget(self.unlink)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        controls = QHBoxLayout()
        self.save_button = self._button("telegram.save", self._save)
        self.test_button = self._button("telegram.test", self._test)
        self.start_button = self._button("telegram.connect", self._start)
        self.stop_button = self._button("telegram.stop", self._stop)
        for button in (self.save_button, self.test_button, self.start_button, self.stop_button):
            controls.addWidget(button)
        outer.addLayout(controls)
        outer.addWidget(self._button("publish.close", self.reject))
        controller.changed.connect(self.refresh)
        self.token.textChanged.connect(self.refresh)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self.refresh)
        self.retranslate()

    def _button(self, key, action):
        button = QPushButton()
        self._bindings.append((button.setText, key))
        button.clicked.connect(action)
        return button

    def _save(self):
        try:
            token = bot_token(self.token.text())
            self.controller.configure(
                replace(
                    self.controller.store.settings,
                    token=token,
                    autostart=self.autostart.isChecked(),
                    compress=self.compress.isChecked(),
                    language=self.language.currentData(),
                )
            )
            self._task_error = None
            self.controller.status = ("telegram.saved", {})
            self.refresh()
            return True
        except WorkflowError as error:
            self._task_error = error
            self.refresh()
            return False

    def _start(self):
        if self._save():
            self.controller.start()

    def _stop(self):
        self.controller.stop(disable=True)

    def _unlink(self):
        try:
            self.controller.configure(
                replace(self.controller.store.settings, owner_id=0, enabled=False)
            )
            self.controller.status = ("telegram.unlinked", {})
        except WorkflowError as error:
            self._task_error = error
        self.refresh()

    def _test(self):
        try:
            token = bot_token(self.token.text())
        except WorkflowError as error:
            self._task_error = error
            self.refresh()
            return

        def ready(bot):
            if not isinstance(bot, dict) or not bot.get("is_bot"):
                self._task_error = WorkflowError("telegram.token_invalid")
                return
            self.controller.status = ("telegram.bot_checked", {"username": bot.get("username", "")})

        self.run_task(
            lambda report, cancel: self.controller.api_factory(token).call("getMe", cancel=cancel),
            ready,
        )

    def _new_pair(self):
        if self.controller.engine and not self.controller.store.settings.owner_id:
            self.controller.engine.commands.put(("pair", "", {}))

    def _open_bot(self):
        if self.controller.pair_code and self.controller.username:
            QDesktopServices.openUrl(
                QUrl(
                    "https://t.me/"
                    + self.controller.username
                    + "?start="
                    + self.controller.pair_code
                )
            )

    def refresh(self, *_):
        if not hasattr(self, "save_button"):
            return
        editable = not self.busy and not self.controller.busy
        online = network_policy().internet_allowed
        for widget in (self.token, self.language, self.autostart, self.compress):
            widget.setEnabled(editable)
        self.save_button.setEnabled(editable and bool(self.token.text().strip()))
        self.test_button.setEnabled(editable and online and bool(self.token.text().strip()))
        self.start_button.setEnabled(editable and online and bool(self.token.text().strip()))
        self.stop_button.setEnabled(self.controller.busy)
        self.unlink.setEnabled(editable and bool(self.controller.store.settings.owner_id))
        pair = bool(self.controller.running and self.controller.pair_code)
        for button in (self.open_bot, self.copy_pair, self.new_pair):
            button.setEnabled(pair)
        settings = self.controller.store.settings
        self.owner.setText(
            str(settings.owner_id) if settings.owner_id else self.text("telegram.not_paired")
        )
        self.bot_name.setText("@" + settings.username if settings.username else "—")
        self.pair.setText("/start " + self.controller.pair_code if pair else "")
        key, params = self.controller.status
        if self._task_error:
            key, params = self._task_error.key, self._task_error.params
        self.status.setText(self.text(key, **params))

    def retranslate(self):
        self.setWindowTitle(self.text("telegram.title"))
        for setter, key in self._bindings:
            setter(self.text(key))
        self.refresh()
