"""Connect owned accounts, consent to publish, and manage the persistent local queue."""

from pathlib import Path
from time import monotonic

from PySide6.QtCore import QDateTime, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.branding import APP_NAME
from video_ai_studio.domain.social_flow import displayed_flow, error_flow
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers.facebook_session import preparation_error
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.progress import format_duration
from video_ai_studio.services.publishing import PostItem
from video_ai_studio.storage.openclaw import (
    OpenClawSettings,
    load_openclaw_settings,
    save_openclaw_settings,
)
from video_ai_studio.ui.content_task import ContentTaskDialog
from video_ai_studio.ui.network_status import NetworkStatus
from video_ai_studio.ui.social_flow import SocialFlowPanel
from video_ai_studio.ui.theme import literal_ampersands


class SocialDialog(ContentTaskDialog):
    def __init__(
        self, controller, text, parent=None, *, video=None, draft=None, open_url=None, items=()
    ):
        super().__init__(parent, authorize=controller.engine.authorize)
        self.controller, self.text = controller, text
        self.root = controller.store.root
        # Several videos: one post each, with its own text, spread over time.
        self._items = list(items)
        self._current_item = 0
        if self._items:
            video = self._items[0].video
        self._video = Path(video) if video else None
        self._open_url = open_url or QDesktopServices.openUrl
        self._bindings = []
        self._account_signature = None
        self._shown = []
        self._schedule_selection = None
        self._notice = ""
        self._runtime_status = None
        self._guide = None
        self.resize(940, 800)
        self.setMinimumSize(700, 560)
        outer = QVBoxLayout(self)
        self.network = NetworkStatus(text, self)
        header = QHBoxLayout()
        header.addWidget(self.network, 1)
        self.check_runtime = self.button("openclaw.check", self._check_runtime)
        header.addWidget(self.check_runtime)
        self.setup_model = self.button("ocsetup.open", self._open_model_setup)
        header.addWidget(self.setup_model)
        self.guide_button = self.button("social.guide.title", self._open_guide)
        header.addWidget(self.guide_button)
        outer.addLayout(header)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs)
        compose, accounts, queue = QWidget(), QWidget(), QWidget()
        for widget, key in (
            (compose, "social.compose"),
            (accounts, "social.accounts"),
            (queue, "social.queue"),
        ):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(widget)
            self.tabs.addTab(scroll, text(key))
        form = QFormLayout(compose)
        self.video_label = QLabel(str(self._video) if self._video else text("publish.no_video"))
        self.video_label.setWordWrap(True)
        self.choose = self.button("social.choose_video", self._choose)
        row = QHBoxLayout()
        row.addWidget(self.video_label, 1)
        row.addWidget(self.choose)
        form.addRow(self.label("publish.video"), row)
        self.item_list = QListWidget()
        self.item_list.setMinimumHeight(90)
        self.item_list.setMaximumHeight(150)
        self.item_list.currentRowChanged.connect(self._select_item)
        self.remove_item = self.button("social.remove_item", self._remove_item)
        self.remove_item.setProperty("variant", "secondary")
        self.items_hint = self.label("social.items_hint")
        form.addRow(self.items_hint)
        form.addRow(self.item_list)
        form.addRow(self.remove_item)
        self.targets = QListWidget()
        self.targets.setMinimumHeight(85)
        self.targets.setMaximumHeight(110)
        form.addRow(self.label("social.targets"), self.targets)
        target_actions = QHBoxLayout()
        self.select_all = self.button("social.select_all", lambda: self._select_targets(True))
        self.clear_all = self.button("social.clear_all", lambda: self._select_targets(False))
        target_actions.addWidget(self.select_all)
        target_actions.addWidget(self.clear_all)
        self.target_count = QLabel()
        target_actions.addWidget(self.target_count, 1)
        form.addRow(target_actions)
        self.title_input = QLineEdit(
            (draft.caption.splitlines()[0] if draft and draft.caption else "")[:100]
        )
        self.title_input.setMaxLength(100)
        self.description = QPlainTextEdit(draft.text() if draft else "")
        self.description.setMaximumHeight(110)
        self.privacy = QComboBox()
        for value in ("public", "unlisted", "private"):
            self.privacy.addItem(text("social.privacy." + value), value)
        self.children = QComboBox()
        for value in (None, False, True):
            self.children.addItem(text("social.children." + str(value).lower()), value)
        self.synthetic = QCheckBox()
        self._bindings.append((self.synthetic.setText, "social.synthetic"))
        self.schedule = QCheckBox()
        self._bindings.append((self.schedule.setText, "social.schedule"))
        self.when = QDateTimeEdit(QDateTime.currentDateTime().addSecs(600))
        self.when.setCalendarPopup(True)
        self.when.setDisplayFormat("dd/MM/yyyy HH:mm")
        self.when.setEnabled(False)
        self.schedule.toggled.connect(self.when.setEnabled)
        for key, widget in (
            ("social.video_title", self.title_input),
            ("publish.caption", self.description),
            ("social.privacy", self.privacy),
            ("social.children", self.children),
        ):
            form.addRow(self.label(key), widget)
        form.addRow(self.synthetic)
        form.addRow(self.schedule, self.when)
        self.spacing = QDoubleSpinBox()
        self.spacing.setRange(0, 720)
        self.spacing.setSingleStep(0.5)
        self.spacing.setDecimals(2)
        self.spacing.setValue(3)
        self.spacing_label = self.label("social.spacing")
        form.addRow(self.spacing_label, self.spacing)
        form.addRow(self.label("social.schedule_hint"))
        self.consent = QCheckBox()
        self._bindings.append((self.consent.setText, "social.consent"))
        form.addRow(self.consent)
        form.addRow(self.label("social.consent_hint"))
        self.submit = self.button("social.submit", self._enqueue)
        form.addRow(self.submit)
        account_layout = QVBoxLayout(accounts)
        account_layout.addWidget(self.label("social.account_hint"))
        buttons = QHBoxLayout()
        self.youtube = self.button("social.connect_youtube", lambda: self._connect("youtube"))
        self.facebook = self.button(
            "social.connect_facebook", lambda: self._connect("facebook_page")
        )
        buttons.addWidget(self.youtube)
        buttons.addWidget(self.facebook)
        self.tiktok = self.button("social.connect_tiktok", lambda: self._connect("tiktok"))
        account_layout.addLayout(buttons)
        account_layout.addWidget(self.tiktok)
        self.connection_hint = QLabel()
        self.connection_hint.setWordWrap(True)
        self.connection_hint.setTextFormat(Qt.TextFormat.PlainText)
        account_layout.addWidget(self.connection_hint)
        destination_form = QFormLayout()
        self.destination_platform = QComboBox()
        for platform in ("facebook_page", "youtube", "tiktok"):
            self.destination_platform.addItem(text("social.platform." + platform), platform)
        self.destination_name, self.destination_url = QLineEdit(), QLineEdit()
        for key, widget in (
            ("openclaw.destination_platform", self.destination_platform),
            ("openclaw.destination_name", self.destination_name),
            ("openclaw.destination_url", self.destination_url),
        ):
            destination_form.addRow(self.label(key), widget)
        self.add_destination = self.button("openclaw.add_destination", self._add_destination)
        destination_form.addRow(self.add_destination)
        account_layout.addLayout(destination_form)
        self.account_list = QListWidget()
        self.account_list.setMinimumHeight(90)
        self.account_list.setMaximumHeight(150)
        account_layout.addWidget(self.account_list)
        self.check_destination = self.button("openclaw.check_destination", self._check_destination)
        account_layout.addWidget(self.check_destination)
        self.disconnect = self.button("social.disconnect", self._disconnect)
        account_layout.addWidget(self.disconnect)
        self.config_box = QGroupBox()
        self.config_box.setCheckable(True)
        self.config_box.setChecked(True)
        config_layout = QVBoxLayout(self.config_box)
        self.config_body = QWidget()
        config_form = QFormLayout(self.config_body)
        self.cli_path, self.config_path = QLineEdit(), QLineEdit()
        for key, widget in (
            ("openclaw.cli_path", self.cli_path),
            ("openclaw.config_path", self.config_path),
        ):
            config_form.addRow(self.label(key), widget)
        config_form.addRow(self.label("social.config_hint"))
        self.config_guide_button = self.button("social.guide.owner", lambda: self._open_guide(1))
        config_form.addRow(self.config_guide_button)
        config_form.addRow(self.button("social.save_config", self._save_config))
        config_layout.addWidget(self.config_body)
        self.config_box.toggled.connect(self.config_body.setVisible)
        self.config_body.setVisible(True)
        account_layout.addWidget(self.config_box)
        try:
            config = load_openclaw_settings(self.root)
            self.cli_path.setText(config.executable)
            self.config_path.setText(config.config)
        except WorkflowError as error:
            self._task_error = error
        queue_layout = QVBoxLayout(queue)
        queue_layout.addWidget(self.label("social.queue_hint"))
        self.table = QTableWidget(0, 7)
        self.table.setMinimumHeight(140)
        self.table.setMaximumHeight(220)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(1, 220)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(5, 220)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        queue_layout.addWidget(self.table)
        self.follow_active = QCheckBox()
        self.follow_active.setChecked(True)
        self._bindings.append((self.follow_active.setText, "social.flow.follow"))
        self.follow_active.toggled.connect(self._changed)
        queue_layout.addWidget(self.follow_active)
        self.flow_panel = SocialFlowPanel(text)
        queue_layout.addWidget(self.flow_panel)
        schedule_row = QHBoxLayout()
        schedule_row.addWidget(self.label("social.reschedule_time"))
        self.queue_when = QDateTimeEdit()
        self.queue_when.setCalendarPopup(True)
        self.queue_when.setDisplayFormat("dd/MM/yyyy HH:mm")
        schedule_row.addWidget(self.queue_when, 1)
        self.reschedule = self.button("social.reschedule", self._reschedule)
        schedule_row.addWidget(self.reschedule)
        queue_layout.addLayout(schedule_row)
        queue_layout.addWidget(self.label("social.reschedule_hint"))
        self.queue_when.dateTimeChanged.connect(self.refresh)
        action_row = QHBoxLayout()
        self.retry = self.button("social.retry", self._retry)
        self.pause = self.button("social.pause", controller.pause)
        self.cancel_post = self.button("social.cancel", self._cancel)
        self.verify = self.button("social.verify", self._verify)
        self.open_post = self.button("social.open_post", self._open_post)
        for button in (self.retry, self.pause, self.cancel_post, self.verify, self.open_post):
            action_row.addWidget(button)
        queue_layout.addLayout(action_row)
        resolve_row = QHBoxLayout()
        self.open_channel = self.button("social.open_channel", self._open_channel)
        self.resolve = self.button("social.resolve", self._resolve)
        resolve_row.addWidget(self.open_channel)
        resolve_row.addWidget(self.resolve)
        queue_layout.addLayout(resolve_row)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        queue_layout.addWidget(self.details)
        self.progress = QProgressBar()
        outer.addWidget(self.progress)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        outer.addWidget(self.status)
        footer = QHBoxLayout()
        self.stop = self.button("workflow.cancel", self.stop_task)
        footer.addWidget(self.stop)
        footer.addStretch()
        footer.addWidget(self.button("publish.close", self.reject))
        outer.addLayout(footer)
        self.title_input.textChanged.connect(self._item_edited)
        self.description.textChanged.connect(self._item_edited)
        self._show_items()
        self.consent.toggled.connect(self.refresh)
        self.targets.itemChanged.connect(self.refresh)
        controller.changed.connect(self._changed)
        controller.progressed.connect(self.refresh)
        self.network.recheck.connect(self.refresh)
        from video_ai_studio.ui.connectivity import connectivity_monitor

        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self.refresh)
        self.retranslate()

    def label(self, key):
        label = QLabel(self.text(key))
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        self._bindings.append((label.setText, key))
        return label

    def button(self, key, action):
        button = QPushButton(self.text(key))
        button.clicked.connect(action)
        self._bindings.append((button.setText, key))
        return button

    def _choose(self):
        from video_ai_studio.ui.video_library import VideoLibraryDialog

        dialog = VideoLibraryDialog(self.root, self.text, self)
        if dialog.exec() and dialog.video is not None:
            self._items = []
            self._show_items()
            self._video = dialog.video
            self.video_label.setText(str(dialog.video))
            self.consent.setChecked(False)
            self._task_error = None
        self.refresh()

    def _show_items(self, row=0):
        many = len(self._items) > 1
        for widget in (
            self.items_hint,
            self.item_list,
            self.remove_item,
            self.spacing_label,
            self.spacing,
        ):
            widget.setVisible(many)
        self.item_list.blockSignals(True)
        self.item_list.clear()
        for item in self._items:
            entry = QListWidgetItem(item.title or item.video.name)
            entry.setToolTip(str(item.video))
            self.item_list.addItem(entry)
        self.item_list.setCurrentRow(min(row, len(self._items) - 1))
        self.item_list.blockSignals(False)
        if self._items:
            self._select_item(self.item_list.currentRow())

    def _select_item(self, row):
        if not 0 <= row < len(self._items):
            return
        self._current_item = row
        item = self._items[row]
        self._video = item.video
        self.video_label.setText(str(item.video))
        for widget, setter, value in (
            (self.title_input, self.title_input.setText, item.title),
            (self.description, self.description.setPlainText, item.description),
        ):
            widget.blockSignals(True)
            setter(value)
            widget.blockSignals(False)

    def _item_edited(self):
        row = self._current_item
        if 0 <= row < len(self._items):
            item = PostItem(
                self._items[row].video, self.title_input.text(), self.description.toPlainText()
            )
            self._items[row] = item
            self.item_list.item(row).setText(item.title or item.video.name)

    def _remove_item(self):
        row = self.item_list.currentRow()
        if not self.busy and len(self._items) > 1 and 0 <= row < len(self._items):
            self._items.pop(row)
            self._show_items(row)
            self.refresh()

    def _open_guide(self, section=0):
        from video_ai_studio.ui.social_guide import SocialGuideDialog

        if self._guide is None:
            self._guide = SocialGuideDialog(self.root, self.text, self, open_url=self._open_url)
        self._guide.tabs.setCurrentIndex(int(section))
        self._guide.show()
        self._guide.raise_()
        self._guide.activateWindow()

    def _connect(self, platform):
        self.run_task(
            lambda report, cancel: self.controller.runtime.open_login(platform, report, cancel),
            lambda _: self._show_notice("openclaw.login_opened"),
        )

    def _select_targets(self, selected):
        self.targets.blockSignals(True)
        try:
            for index in range(self.targets.count()):
                self.targets.item(index).setCheckState(
                    Qt.CheckState.Checked if selected else Qt.CheckState.Unchecked
                )
        finally:
            self.targets.blockSignals(False)
        self.refresh()

    def _add_destination(self):
        try:
            previous_ids = {a.id for a in self.controller.store.list_accounts()}
            accounts = self.controller.runtime.register(
                self.destination_platform.currentData(),
                self.destination_name.text(),
                self.destination_url.text(),
            )
            self.destination_name.clear()
            self.destination_url.clear()
            self._task_error = None
            self._notice = "openclaw.destination_saved"
            self.controller.changed.emit()
            added = {a.id for a in accounts} - previous_ids
            for index in range(self.account_list.count()):
                item = self.account_list.item(index)
                if item.data(Qt.ItemDataRole.UserRole) in added:
                    self.account_list.setCurrentItem(item)
                    self.account_list.scrollToItem(item)
                    break
        except WorkflowError as error:
            self._task_error = error
        self.refresh()

    def _show_notice(self, key):
        self._progress_event = None
        self._notice = key
        self.refresh()

    def _check_runtime(self):
        self.run_task(self.controller.runtime.check, self._runtime_checked)

    def _open_model_setup(self):
        if self.busy or self.controller.busy:
            return
        from video_ai_studio.ui.openclaw_settings import OpenClawSettingsDialog

        timer_active = self.controller.timer.isActive()
        self.controller.timer.stop()
        try:
            dialog = OpenClawSettingsDialog(self.root, self.text, self, authorize=self.authorize)
            dialog.exec()
            settings = load_openclaw_settings(self.root)
            self.cli_path.setText(settings.executable)
            self.config_path.setText(settings.config)
            self._runtime_status = None
        finally:
            if timer_active and not self.controller._closed:
                self.controller.timer.start()
        self.refresh()

    def _runtime_checked(self, result):
        self._runtime_status = (result["version"], result["configured"])
        self._show_notice(
            "openclaw.checked_config" if result["configured"] else "openclaw.setup_required"
        )

    def _check_destination(self):
        item = self.account_list.currentItem()
        if not item:
            return
        account, _ = self.controller.store.account(item.data(Qt.ItemDataRole.UserRole))

        def task(report, cancel):
            result = self.controller.runtime.run("prepare", account, {}, report, cancel)
            if result["status"] != "ready":
                raise preparation_error(result)
            if not self.controller.runtime.destination_ready(account, cancel):
                raise WorkflowError("openclaw.wrong_target")
            return result

        self.run_task(task, lambda _: self._show_notice("openclaw.destination_checked"))

    def _save_config(self):
        try:
            save_openclaw_settings(
                self.root,
                OpenClawSettings(self.cli_path.text().strip(), self.config_path.text().strip()),
            )
            self._task_error = None
            self._notice = "social.config_saved"
        except WorkflowError as error:
            self._task_error = error
        self.refresh()

    def _disconnect(self):
        item = self.account_list.currentItem()
        if not item:
            return
        identifier = item.data(Qt.ItemDataRole.UserRole)
        self.run_task(
            lambda report, cancel: self.controller.store.disconnect(identifier),
            lambda _: self.controller.changed.emit(),
        )

    def _enqueue(self):
        accounts = [
            self.targets.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.targets.count())
            if self.targets.item(i).checkState() == Qt.CheckState.Checked
        ]
        made_for_kids = self.children.currentData()
        has_youtube = any(
            self.controller.store.account(a)[0].platform == "youtube" for a in accounts
        )
        if not has_youtube:
            made_for_kids = False
        due = (
            self.when.dateTime().toSecsSinceEpoch()
            if self.schedule.isChecked()
            else self.controller.store.clock()
        )
        if made_for_kids is None or (
            self.schedule.isChecked() and due <= self.controller.store.clock()
        ):
            self._task_error = WorkflowError("social.fields_required")
            self.refresh()
            return
        fields = {
            "title": self.title_input.text().strip(),
            "description": self.description.toPlainText().strip(),
            "privacy": self.privacy.currentData(),
            "made_for_kids": made_for_kids,
            "synthetic": self.synthetic.isChecked(),
            "due": due,
        }
        source, consent = self._video, self.consent.isChecked()
        if len(self._items) > 1:
            items, gap = tuple(self._items), round(self.spacing.value() * 3600)
            self.run_task(
                lambda report, cancel: self._enqueue_items(
                    items, gap, accounts, fields, report, cancel, consent
                ),
                self._items_enqueued,
            )
            return
        self.run_task(
            lambda report, cancel: self.controller.engine.enqueue(
                source, accounts, fields, report, cancel, consent=consent
            ),
            self._enqueued,
        )

    def _enqueue_items(self, items, gap, accounts, fields, report, cancel, consent):
        """One refused video must not stop the others; only accepted ones use a time slot."""
        done, failure = [], None
        for item in items:
            values = fields | {
                "title": item.title.strip(),
                "description": item.description.strip(),
                "due": fields["due"] + gap * len(done),
            }
            try:
                self.controller.engine.enqueue(
                    item.video, accounts, values, report, cancel, consent=consent
                )
            except Cancelled:
                if not done:
                    raise
                break
            except (WorkflowError, OSError) as error:
                failure = failure or (
                    error
                    if isinstance(error, WorkflowError)
                    else WorkflowError("social.invalid_video")
                )
                continue
            done.append(item)
        if failure is not None and not done:
            raise failure
        return done, failure

    def _items_enqueued(self, value):
        done, failure = value
        left = [item for item in self._items if item not in done]
        self._enqueued(None)
        self._items = left
        self._show_items()
        if not left:
            # Everything is in the queue; posting the same files again would be refused.
            self._video = None
            self.video_label.setText(self.text("publish.no_video"))
        else:
            self._notice = "social.items_left"
            self.tabs.setCurrentIndex(0)
        if failure is not None:
            raise failure

    def _enqueued(self, _):
        self.consent.setChecked(False)
        self._progress_event = None
        self._notice = "social.enqueued"
        self.tabs.setCurrentIndex(2)
        self.controller.changed.emit()

    def selected(self):
        row = self.table.currentRow()
        item = self.table.item(row, 0) if row >= 0 else None
        return (
            self.controller.store.posts.get(item.data(Qt.ItemDataRole.UserRole)) if item else None
        )

    def _action(self, action):
        post = self.selected()
        if not post:
            return
        try:
            action(post.id)
            self._task_error = None
        except WorkflowError as error:
            self._task_error = error
        self.refresh()

    def _selection_changed(self):
        post = self.selected()
        if post and self.controller.active_id and post.id != self.controller.active_id:
            self.follow_active.setChecked(False)
        self.refresh()

    def _retry(self):
        post = self.selected()
        if not post:
            return
        try:
            confirm = self.controller.engine.retry_requires_confirmation(post.id)
        except WorkflowError as error:
            self._task_error = error
            self.refresh()
            return
        if confirm:
            if not self._confirm_retry("social.retry_confirm"):
                return
            self._action(
                lambda identifier: self.controller.engine.allow_retry_unpublished(
                    identifier, confirmed=True
                )
            )
            if self._task_error:
                return
        self._action(self.controller.engine.retry)

    def _reschedule(self):
        due = self.queue_when.dateTime().toSecsSinceEpoch()
        self._action(lambda identifier: self.controller.engine.reschedule(identifier, due))
        if not self._task_error:
            self._notice = "social.rescheduled"
            self.refresh()

    def _confirm_retry(self, message, title="social.retry"):
        box = QMessageBox(
            QMessageBox.Icon.Question,
            self.text(title),
            self.text(message),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            self,
        )
        box.button(QMessageBox.StandardButton.Yes).setText(self.text("social.retry_yes"))
        box.button(QMessageBox.StandardButton.No).setText(self.text("social.retry_no"))
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def _cancel(self):
        self._action(self.controller.engine.cancel)

    def _verify(self):
        self._action(lambda identifier: self.controller.start(identifier, verify=True))

    def _open_post(self):
        post = self.selected()
        if post and post.url:
            self._open_url(QUrl(post.url))

    def _open_channel(self):
        post = self.selected()
        if post:
            try:
                account, credentials = self.controller.store.account(post.account)
            except WorkflowError as error:
                self._task_error = error
                self.refresh()
                return
            if credentials.get("backend") == "openclaw" and credentials.get("target_url"):
                self.run_task(
                    lambda report, cancel: self.controller.runtime.open_destination(
                        account, report, cancel
                    ),
                    lambda _: self._show_notice("social.destination_opened"),
                )
                return
            url = (
                "https://www.youtube.com/channel/"
                if post.platform == "youtube"
                else "https://www.facebook.com/"
            ) + post.target
            self._open_url(QUrl(url))

    def _resolve(self):
        if self._confirm_retry("social.resolve_confirm", "social.resolve"):
            self._action(
                lambda identifier: self.controller.engine.allow_retry_unpublished(
                    identifier, confirmed=True
                )
            )

    def _changed(self):
        accounts = [
            account
            for account in self.controller.store.list_accounts()
            if self.controller.store.account(account.id)[1].get("backend") == "openclaw"
        ]
        signature = [(a.id, a.name, a.platform) for a in accounts]
        if signature != self._account_signature:
            checked = {
                self.targets.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.targets.count())
                if self.targets.item(i).checkState() == Qt.CheckState.Checked
            }
            self.targets.blockSignals(True)
            self.targets.clear()
            self.account_list.clear()
            for account in accounts:
                label = self.text("social.platform." + account.platform) + " · " + account.name
                destination = self.controller.store.account(account.id)[1].get("target_url", "")
                item = QListWidgetItem(label)
                item.setToolTip(destination)
                item.setData(Qt.ItemDataRole.UserRole, account.id)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(
                    Qt.CheckState.Checked if account.id in checked else Qt.CheckState.Unchecked
                )
                self.targets.addItem(item)
                plain = QListWidgetItem(label)
                plain.setToolTip(destination)
                plain.setData(Qt.ItemDataRole.UserRole, account.id)
                self.account_list.addItem(plain)
            self.targets.blockSignals(False)
            self._account_signature = signature
        selected = self.selected()
        selected_id = selected.id if selected else None
        if self.follow_active.isChecked() and self.controller.active_id:
            selected_id = self.controller.active_id
        self.table.blockSignals(True)
        with self.controller.store.lock:
            rows = sorted(
                self.controller.store.posts.values(), key=lambda p: (p.created, p.id), reverse=True
            )
        self.table.setRowCount(len(rows))
        for row, post in enumerate(rows):
            blocking = (
                self.controller.engine.queue_blocker(post.id) if post.state == "queued" else None
            )
            step = (
                (displayed_flow(post.flow_steps) or error_flow(post.error))
                if post.state != "queued"
                else None
            )
            values = (
                post.account_name,
                post.title,
                self.text("social.flow.wait_previous")
                if blocking
                else self.text(
                    "social.state.preparing"
                    if post.state == "uploading" and post.percent <= 5
                    else "social.state." + post.state
                ),
                f"{post.percent}%",
                QDateTime.fromSecsSinceEpoch(int(post.due)).toString("dd/MM/yyyy HH:mm"),
                post.url,
                self.text("social.flow." + step)
                if step
                else self.text(
                    "social.flow.state." + ("done" if post.state == "completed" else "pending")
                ),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, post.id)
                self.table.setItem(row, column, item)
            if post.id == selected_id:
                self.table.selectRow(row)
        self.table.blockSignals(False)
        self.refresh()

    def refresh(self, *_):
        if not hasattr(self, "submit") or not hasattr(self, "status"):
            return
        online = self.network.refresh() == "online" and network_policy().internet_allowed
        free = not self.busy and not self._pending_close
        self.submit.setEnabled(
            free
            and online
            and self._video is not None
            and self.consent.isChecked()
            and any(
                self.targets.item(i).checkState() == Qt.CheckState.Checked
                for i in range(self.targets.count())
            )
        )
        self.youtube.setEnabled(free and online)
        self.facebook.setEnabled(free and online)
        self.tiktok.setEnabled(free and online)
        hint = self.text("openclaw.browser_hint")
        if self._runtime_status:
            hint += "\n" + self.text("openclaw.version", version=self._runtime_status[0])
        self.connection_hint.setText(hint)
        self.add_destination.setEnabled(free)
        self.check_runtime.setEnabled(free and not self.controller.busy)
        self.setup_model.setEnabled(free and not self.controller.busy)
        self.check_destination.setEnabled(free and online and not self.controller.busy)
        self.disconnect.setEnabled(free and not self.controller.busy)
        self.stop.setEnabled(self.busy)
        self.choose.setEnabled(free)
        self.item_list.setEnabled(free)
        self.remove_item.setEnabled(free and len(self._items) > 1)
        self.spacing.setEnabled(free)
        self.config_box.setEnabled(free)
        self.targets.setEnabled(free)
        self.select_all.setEnabled(free)
        self.clear_all.setEnabled(free)
        selected_count = sum(
            self.targets.item(i).checkState() == Qt.CheckState.Checked
            for i in range(self.targets.count())
        )
        self.target_count.setText(self.text("social.target_count", count=selected_count))
        has_youtube = any(
            self.targets.item(i).checkState() == Qt.CheckState.Checked
            and self.controller.store.account(self.targets.item(i).data(Qt.ItemDataRole.UserRole))[
                0
            ].platform
            == "youtube"
            for i in range(self.targets.count())
        )
        has_tiktok = any(
            self.targets.item(i).checkState() == Qt.CheckState.Checked
            and self.controller.store.account(self.targets.item(i).data(Qt.ItemDataRole.UserRole))[
                0
            ].platform
            == "tiktok"
            for i in range(self.targets.count())
        )
        self.privacy.setEnabled(free and (has_youtube or has_tiktok))
        self.synthetic.setEnabled(free and (has_youtube or has_tiktok))
        self.children.setEnabled(free and has_youtube)
        post = self.selected()
        blocker_id = (
            self.controller.engine.queue_blocker(post.id)
            if post and post.state == "queued"
            else None
        )
        with self.controller.store.lock:
            total = (
                sum(p.batch_id == post.batch_id for p in self.controller.store.posts.values())
                if post and post.batch_id
                else 0
            )
            blocker = self.controller.store.posts.get(blocker_id)
        self.flow_panel.render(post, self.controller.store.clock(), total=total, blocker=blocker)
        selection = (post.id, post.due) if post else None
        if selection != self._schedule_selection:
            self._schedule_selection = selection
            self.queue_when.blockSignals(True)
            if post:
                due = (
                    post.due
                    if post.due > self.controller.store.clock()
                    else (int(self.controller.store.clock()) // 60 + 5) * 60
                )
                self.queue_when.setDateTime(QDateTime.fromSecsSinceEpoch(int(due)))
            self.queue_when.blockSignals(False)
        try:
            editable = bool(
                post
                and post.id != self.controller.active_id
                and self.controller.engine.can_reschedule(post.id)
            )
        except WorkflowError:
            editable = False
        self.queue_when.setEnabled(free and editable)
        self.reschedule.setEnabled(
            free
            and editable
            and self.queue_when.dateTime().toSecsSinceEpoch() > self.controller.store.clock()
        )
        self.reschedule.setToolTip(self.text("social.reschedule_hint"))
        self.retry.setEnabled(
            free
            and online
            and not self.controller.busy
            and bool(post and post.state in {"paused", "failed", "uncertain"})
        )
        self.verify.setEnabled(
            free
            and online
            and not self.controller.busy
            and bool(post and post.state in {"uncertain", "processing", "paused", "failed"})
        )
        self.pause.setEnabled(self.controller.busy)
        self.cancel_post.setEnabled(
            free
            and bool(
                post
                and post.id != self.controller.active_id
                and post.state in {"queued", "paused", "failed"}
                and not post.remote_id
            )
        )
        self.open_post.setEnabled(online and bool(post and post.url))
        self.open_channel.setEnabled(
            free and online and post is not None and not self.controller.busy
        )
        self.resolve.setEnabled(
            free
            and not self.controller.busy
            and bool(post and post.state == "uncertain" and not post.remote_id)
        )
        try:
            detail = self.text(post.error, **post.error_params) if post and post.error else ""
        except KeyError:
            detail = self.text("social.service_error")
        if post and post.id == self.controller.active_id and self.controller.busy and not detail:
            event = self.controller.progress_event
            detail = (
                self.text(event.message, **event.params)
                if event and event.message
                else self.text("social.state.preparing")
            )
            if self.controller.started_at is not None:
                now = monotonic()
                detail += "\n" + self.text(
                    "social.elapsed",
                    elapsed=format_duration(now - self.controller.started_at),
                    stage=format_duration(
                        now - (self.controller.stage_started_at or self.controller.started_at)
                    ),
                )
        self.details.setText(detail)
        self.progress.setVisible(self.busy)
        if self._task_error:
            self.status.setText(self.text(self._task_error.key, **self._task_error.params))
        elif self.controller.store.load_error:
            self.status.setText(self.text("social.storage_error"))
        elif self._progress_event:
            event = self._progress_event
            self.status.setText(self.text(event.message, **event.params))
            self.progress.setRange(0, 0 if event.percent is None else 100)
            if event.percent is not None:
                self.progress.setValue(event.percent)
        elif self._notice:
            self.status.setText(self.text(self._notice))

    def retranslate(self):
        if self._guide is not None:
            self._guide.text = self.text
            self._guide.retranslate()
        self.setWindowTitle(APP_NAME + " · " + self.text("social.title"))
        self.config_box.setTitle(self.text("social.config_title"))
        if self._video is None:
            self.video_label.setText(self.text("publish.no_video"))
        for setter, key in self._bindings:
            setter(self.text(key))
        for index, key in enumerate(("social.compose", "social.accounts", "social.queue")):
            self.tabs.setTabText(index, self.text(key))
        for index in range(self.destination_platform.count()):
            self.destination_platform.setItemText(
                index, self.text("social.platform." + self.destination_platform.itemData(index))
            )
        for index in range(self.privacy.count()):
            self.privacy.setItemText(
                index, self.text("social.privacy." + self.privacy.itemData(index))
            )
        for index in range(self.children.count()):
            self.children.setItemText(
                index, self.text("social.children." + str(self.children.itemData(index)).lower())
            )
        self.table.setHorizontalHeaderLabels(
            [
                self.text(k)
                for k in (
                    "social.targets",
                    "social.table_title",
                    "social.state",
                    "social.percent",
                    "social.when",
                    "social.link",
                    "social.flow.current",
                )
            ]
        )
        self.network.text = self.text
        self.flow_panel.text = self.text
        self._account_signature = None
        self._changed()
        literal_ampersands(self)
