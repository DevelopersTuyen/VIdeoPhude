"""Research actual indexed links and keep a local idea library."""

import csv
import io
from collections import Counter
from dataclasses import replace

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.content import (
    RESEARCH_PLATFORMS,
    ResearchQuery,
    ResearchResults,
    VideoReference,
)
from video_ai_studio.domain.creation import source_reference
from video_ai_studio.domain.workflow import Progress, WorkflowError
from video_ai_studio.providers.contracts import PlatformSessionProvider, ResearchProvider
from video_ai_studio.providers.platform_search import PlatformBrowserSearch
from video_ai_studio.providers.platform_sessions import PlatformSessions
from video_ai_studio.providers.research_search import CombinedVideoSearch
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.content import ContentAssistant
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.content import ContentStore
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.content_task import ContentTaskDialog

PLATFORM_NAMES = {
    "tiktok": "TikTok",
    "douyin": "Douyin",
    "youtube": "YouTube",
    "rednote": "Rednote",
}


def csv_text(items):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["platform", "title", "url", "hashtags", "source_url", "retrieved_at"])
    for item in items:
        values = (
            item.platform,
            item.title,
            item.url,
            " ".join(item.hashtags),
            item.source_url,
            item.retrieved_at,
        )
        writer.writerow(
            ["'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v for v in values]
        )
    return stream.getvalue()


class ResearchDialog(ContentTaskDialog):
    selected_video = Signal(str)
    selected_hashtags = Signal(object)
    selected_idea = Signal(object)

    def __init__(
        self,
        root,
        text,
        parent=None,
        *,
        query="",
        gate=None,
        authorize=None,
        search_factory=CombinedVideoSearch,
        browser_search_factory=PlatformBrowserSearch,
        assistant_factory=ContentAssistant,
        sessions=None,
        open_url=None,
    ):
        super().__init__(parent, gate=gate, authorize=authorize)
        self.root, self.text = root, text
        self.store = ContentStore(root)
        self.sessions: PlatformSessionProvider = sessions or PlatformSessions(root)
        self.browser_search_factory = (
            (lambda: PlatformBrowserSearch(session_factory=self.sessions.session))
            if browser_search_factory is PlatformBrowserSearch
            else browser_search_factory
        )
        self.search_factory = (
            (lambda key: CombinedVideoSearch(key, platform_factory=self.browser_search_factory))
            if search_factory is CombinedVideoSearch
            else search_factory
        )
        self.assistant_factory = assistant_factory
        self.login_states = {code: "unchecked" for code in ("douyin", "rednote")}
        self.open_url = open_url or QDesktopServices.openUrl
        self.results = None
        self.items = []
        self._bindings = []
        self._history = []
        self._search_results = None
        self._selected_identity = None
        self._preferences = self.store.search_preferences()
        self._allowed_platforms = set(self._preferences.get("allowed_platforms", ()))
        self._loading_preferences = True
        self._translated_for = None
        self._message = ("discovery.start_hint", {})
        self.setMinimumWidth(640)
        self.resize(1040, 780)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        self.scroll = scroll
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        form = QFormLayout()
        self.query_input = QLineEdit(query[:300])
        self.query_input.setMaxLength(300)
        self.query_input.returnPressed.connect(self._search)
        self._bindings.append((self.query_input.setPlaceholderText, "discovery.placeholder"))
        search_row = QHBoxLayout()
        search_row.addWidget(self.query_input, 1)
        self.search_button = self._button("content.search", self._search)
        search_row.addWidget(self.search_button)
        self.stop_button = self._button("workflow.cancel", self.stop_task)
        search_row.addWidget(self.stop_button)
        layout.addLayout(search_row)
        summary_row = QHBoxLayout()
        self.platform_summary = QLabel()
        self.platform_summary.setWordWrap(True)
        summary_row.addWidget(self.platform_summary, 1)
        self.filters_button = QPushButton()
        self.filters_button.setAutoDefault(False)
        self.filters_button.setCheckable(True)
        self._bindings.append((self.filters_button.setText, "discovery.filters"))
        summary_row.addWidget(self.filters_button)
        layout.addLayout(summary_row)
        self.consent = QCheckBox(text("content.search_consent"))
        self._bindings.append((self.consent.setText, "content.search_consent"))
        layout.addWidget(self.consent)
        self.filters_panel = QWidget()
        filter_layout = QVBoxLayout(self.filters_panel)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.filters_panel)
        self.filters_panel.hide()
        self.filters_button.toggled.connect(self.filters_panel.setVisible)
        self.filters_button.toggled.connect(self.refresh)
        self.platforms = {}
        platform_row = QHBoxLayout()
        for code in RESEARCH_PLATFORMS:
            box = QCheckBox(PLATFORM_NAMES[code])
            box.setChecked(code in {"tiktok", "youtube"})
            self.platforms[code] = box
            platform_row.addWidget(box)
            box.toggled.connect(self._platform_changed)
        self.country = QComboBox()
        for name, code in (
            ("Việt Nam", "VN"),
            ("United States", "US"),
            ("中国", "CN"),
            ("—", "ALL"),
        ):
            self.country.addItem(name, code)
        self.language = QComboBox()
        for code in ("vi", "en", "zh"):
            self.language.addItem(text("target." + code), code)
        self.search_language = QComboBox()
        for code in ("original", "vi", "en", "zh", "all"):
            key = (
                "target." + code
                if code in {"vi", "en", "zh"}
                else "content.search_language." + code
            )
            self.search_language.addItem(text(key), code)
        self.period = QComboBox()
        for code in (0, 7, 30):
            self.period.addItem(text("content.days." + str(code)), code)
        self.limit = QSpinBox()
        self.limit.setRange(1, 20)
        self.limit.setValue(10)
        for key, widget in (("content.platforms", platform_row),):
            form.addRow(text(key), widget)
            self._bindings.append((form.labelForField(widget).setText, key))
        filter_layout.addLayout(form)
        self.login_box = QGroupBox(text("content.login_title"))
        self._bindings.append((self.login_box.setTitle, "content.login_title"))
        login_layout = QVBoxLayout(self.login_box)
        login_layout.addWidget(self._label("content.login_hint"))
        self.login_rows = {}
        for code in ("douyin", "rednote"):
            container = QWidget()
            row = QHBoxLayout(container)
            row.setContentsMargins(0, 0, 0, 0)
            label = QLabel()
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            check = self._button(
                "content.login_check", lambda _=False, code=code: self._check_login(code)
            )
            login = self._button(
                "content.login_open", lambda _=False, code=code: self._check_login(code, login=True)
            )
            row.addWidget(label, 1)
            row.addWidget(check)
            row.addWidget(login)
            self.login_rows[code] = container, label, check, login
            login_layout.addWidget(container)
        layout.addWidget(self.login_box)
        filters = QGridLayout()
        for index, (key, widget) in enumerate(
            (
                ("content.country", self.country),
                ("content.search_language", self.search_language),
                ("content.result_language", self.language),
                ("content.period", self.period),
                ("content.limit", self.limit),
            )
        ):
            column = QVBoxLayout()
            column.addWidget(self._label(key))
            column.addWidget(widget)
            filters.addLayout(column, index // 3, index % 3)
        filter_layout.addLayout(filters)
        self.translation_box = QGroupBox(text("content.translated_keywords"))
        self._bindings.append((self.translation_box.setTitle, "content.translated_keywords"))
        self.translation_form = QFormLayout(self.translation_box)
        self.translation_inputs = {}
        for code in ("vi", "en", "zh"):
            entry = QLineEdit()
            entry.setMaxLength(300)
            self.translation_inputs[code] = entry
            self.translation_form.addRow(text("target." + code), entry)
            self._bindings.append(
                (self.translation_form.labelForField(entry).setText, "target." + code)
            )
            entry.textEdited.connect(self._translation_edited)
        filter_layout.addWidget(self.translation_box)
        self.translation_box.hide()
        self.query_input.textChanged.connect(self._invalidate_translations)
        self.search_language.currentIndexChanged.connect(self._invalidate_translations)
        self.remember_consent = QCheckBox(text("discovery.remember_consent"))
        self._bindings.append((self.remember_consent.setText, "discovery.remember_consent"))
        self._bindings.append((self.remember_consent.setToolTip, "discovery.remember_hint"))
        filter_layout.addWidget(self.remember_consent)
        settings_box = QGroupBox(text("content.search_settings"))
        settings_box.setCheckable(True)
        settings_box.setChecked(False)
        settings_box.setMaximumHeight(42)
        settings_box.toggled.connect(
            lambda checked: settings_box.setMaximumHeight(16777215 if checked else 42)
        )
        settings_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self._bindings.append((settings_box.setTitle, "content.search_settings"))
        settings_layout = QVBoxLayout(settings_box)
        settings_body = QWidget()
        settings_content = QVBoxLayout(settings_body)
        self.key_input = QLineEdit()
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_input.setMaxLength(512)
        self.key_input.setPlaceholderText("Brave Search API key")
        self.save_key_button = self._button("content.save_search_key", self._save_key)
        settings_content.addWidget(self._label("content.search_provider_hint"))
        settings_content.addWidget(self.key_input)
        settings_content.addWidget(self.save_key_button)
        settings_layout.addWidget(settings_body)
        settings_body.hide()
        settings_box.toggled.connect(settings_body.setVisible)
        filter_layout.addWidget(settings_box)
        # Credentials are read on explicit Search/Save, not while constructing widgets.
        self.expand_button = self._button("content.expand", self._expand)
        self.explain_button = self._button("content.explain", self._explain)
        self.native_button = self._button("content.native_search", self._native_search)
        self._bindings.append((self.native_button.setToolTip, "content.native_search_hint"))
        self.trends_button = self._button("content.verify_trends", self._trends)
        advanced = QHBoxLayout()
        for button in (self.expand_button, self.native_button):
            advanced.addWidget(button)
        filter_layout.addLayout(advanced)
        self.view_tabs = QTabBar()
        for key in ("discovery.results", "discovery.saved", "discovery.history"):
            self.view_tabs.addTab(text(key))
        layout.addWidget(self.view_tabs)
        self.history_panel = QWidget()
        history_layout = QVBoxLayout(self.history_panel)
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_row = QHBoxLayout()
        self.history = QComboBox()
        self.history.setMinimumWidth(180)
        history_row.addWidget(self.history, 1)
        self.history_button = self._button("content.history", self._show_history)
        self.library_button = self._button("content.library", self._show_library)
        self.history_button.setParent(self)
        self.library_button.setParent(self)
        self.history_button.hide()
        self.library_button.hide()
        history_layout.addLayout(history_row)
        layout.addWidget(self.history_panel)
        self.history_panel.hide()
        self.query_summary = QLabel()
        self.query_summary.setWordWrap(True)
        self.query_summary.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.query_summary)
        split = QSplitter(Qt.Orientation.Vertical)
        self.table = QTableWidget(0, 5)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 100)
        self.table.setColumnWidth(2, 180)
        self.table.setColumnWidth(3, 150)
        self.table.setColumnWidth(4, 95)
        self.table.itemSelectionChanged.connect(self._selection)
        self.table.cellDoubleClicked.connect(lambda *_: self._open())
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        split.addWidget(self.table)
        split.addWidget(self.detail)
        split.setSizes([240, 150])
        split.setMinimumHeight(240)
        layout.addWidget(split, 1)
        self.evidence = self._label("content.evidence_hint")
        filter_layout.addWidget(self.evidence)
        self.notes = QLineEdit()
        self.notes.setMaxLength(5000)
        self.state = QComboBox()
        for code in ("todo", "doing", "done"):
            self.state.addItem(text("content.state." + code), code)
        self.idea_details = QGroupBox(text("discovery.idea_details"))
        self._bindings.append((self.idea_details.setTitle, "discovery.idea_details"))
        idea_form = QFormLayout(self.idea_details)
        for key, widget in (("content.notes", self.notes), ("content.state", self.state)):
            idea_form.addRow(text(key), widget)
            self._bindings.append((idea_form.labelForField(widget).setText, key))
        layout.addWidget(self.idea_details)
        self.open_button = self._button("content.open_video", self._open)
        self.copy_button = self._button("content.copy_link", self._copy)
        self.task_button = self._button("discovery.process", self._new_task)
        self.idea_button = self._button("content.save_idea", self._save_idea)
        self.remove_button = self._button("content.remove_idea", self._remove_idea)
        self.export_button = self._button("content.export", self._export)
        self.tags_button = self._button("content.use_tags", self._use_tags)
        self.creation_button = self._button("creation.from_idea", self._create_content)
        primary = QHBoxLayout()
        for button in (self.open_button, self.task_button, self.idea_button):
            primary.addWidget(button)
        self.more_button = QPushButton()
        self.more_button.setAutoDefault(False)
        self._bindings.append((self.more_button.setText, "discovery.more"))
        menu = QMenu(self.more_button)
        self.more_button.setMenu(menu)
        self._menu_actions = []
        for button in (
            self.creation_button,
            self.explain_button,
            self.copy_button,
            self.tags_button,
            self.export_button,
            self.trends_button,
            self.remove_button,
        ):
            button.setParent(self)
            button.hide()
            action = menu.addAction(button.text())
            action.triggered.connect(button.click)
            self._menu_actions.append((button, action))
        primary.addWidget(self.more_button)
        outer.addLayout(primary)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        outer.addWidget(self.status)
        self.progress = QProgressBar()
        outer.addWidget(self.progress)
        outer.addWidget(self._button("publish.close", self.reject))
        self._restore_preferences()
        self._loading_preferences = False
        self.consent.toggled.connect(self._consent_changed)
        self.remember_consent.toggled.connect(self._remember_consent)
        for widget in (self.country, self.language, self.search_language, self.period):
            widget.currentIndexChanged.connect(self._save_preferences)
        self.limit.valueChanged.connect(self._save_preferences)
        self.view_tabs.currentChanged.connect(self._view_changed)
        self.history.currentIndexChanged.connect(self._show_history)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self.refresh)
        self._reload_history()
        self.retranslate()

    def _restore_preferences(self):
        prefs = self._preferences
        for code, box in self.platforms.items():
            box.setChecked(code in prefs.get("platforms", ("tiktok", "youtube")))
        for widget, key in (
            (self.country, "country"),
            (self.language, "language"),
            (self.search_language, "search_language"),
            (self.period, "days"),
        ):
            if key in prefs:
                widget.setCurrentIndex(widget.findData(prefs[key]))
        self.limit.setValue(prefs.get("limit", 10))
        selected = {code for code, box in self.platforms.items() if box.isChecked()}
        permitted = bool(selected) and selected <= self._allowed_platforms
        self.consent.setChecked(permitted)
        self.remember_consent.setChecked(permitted)

    def _save_preferences(self, *_):
        if self._loading_preferences:
            return
        data = {
            "platforms": [code for code, box in self.platforms.items() if box.isChecked()],
            "country": self.country.currentData(),
            "language": self.language.currentData(),
            "search_language": self.search_language.currentData(),
            "days": self.period.currentData(),
            "limit": self.limit.value(),
            "allowed_platforms": sorted(self._allowed_platforms),
        }
        try:
            self.store.save_search_preferences(data)
        except OSError:
            self._message = ("discovery.preferences_failed", {})
        self.refresh()

    def _platform_changed(self, *_):
        if self._loading_preferences:
            return
        # Adding another platform needs a new explicit permission, even in this window.
        selected = {code for code, box in self.platforms.items() if box.isChecked()}
        if not selected <= getattr(self, "_consent_platforms", self._allowed_platforms):
            self.consent.setChecked(False)
        self._save_preferences()

    def _consent_changed(self, checked):
        self._consent_platforms = (
            {code for code, box in self.platforms.items() if box.isChecked()} if checked else set()
        )
        if not checked:
            self._allowed_platforms.clear()
            self.remember_consent.setChecked(False)
        self._save_preferences()

    def _remember_consent(self, checked):
        self._allowed_platforms = (
            {code for code, box in self.platforms.items() if box.isChecked()}
            if checked and self.consent.isChecked()
            else set()
        )
        self._save_preferences()

    def _activate_tab(self, index):
        self.view_tabs.blockSignals(True)
        self.view_tabs.setCurrentIndex(index)
        self.view_tabs.blockSignals(False)
        self.history_panel.setVisible(index == 2)

    def _view_changed(self, index):
        if self.busy:
            return
        if index == 1:
            self._show_library()
        elif index == 2:
            self.history_panel.show()
            self._show_history()
        else:
            self.history_panel.hide()
            self.results = self._search_results
            self.items = list(self.results.items) if self.results else []
            self._task_error = self._progress_event = None
            self._message = (
                ("content.search_done", {"count": len(self.items)})
                if self.results
                else ("discovery.start_hint", {})
            )
            self._show_items()

    def _button(self, key, action):
        button = QPushButton(self.text(key))
        button.setAutoDefault(False)
        self._bindings.append((button.setText, key))
        button.clicked.connect(action)
        return button

    def _label(self, key):
        label = QLabel(self.text(key))
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        self._bindings.append((label.setText, key))
        return label

    def _query(self):
        text = self.query_input.text().strip()
        languages = self._selected_languages()
        translations = (
            tuple(
                (code, self.translation_inputs[code].text().strip())
                for code in languages
                if self.translation_inputs[code].text().strip()
            )
            if self._translated_for == (text, languages)
            else ()
        )
        return ResearchQuery(
            text,
            tuple(k for k, v in self.platforms.items() if v.isChecked()),
            self.country.currentData(),
            self.language.currentData(),
            self.period.currentData(),
            self.limit.value(),
            search_languages=languages,
            translations=translations,
        )

    def _selected_languages(self):
        selected = self.search_language.currentData()
        return (
            ("vi", "en", "zh")
            if selected == "all"
            else ()
            if selected == "original"
            else (selected,)
        )

    def _invalidate_translations(self, *_):
        self._translated_for = None
        languages = self._selected_languages()
        for code, entry in self.translation_inputs.items():
            entry.clear()
            self.translation_form.setRowVisible(entry, code in languages)
        self.translation_box.setVisible(bool(languages))
        self.refresh()

    def _translation_edited(self, *_):
        self._translated_for = (self.query_input.text().strip(), self._selected_languages())

    def _set_translations(self, pairs):
        for code, phrase in pairs:
            self.translation_inputs[code].setText(phrase)
        self._translated_for = (self.query_input.text().strip(), self._selected_languages())

    def _prepare_query(self, query, report, cancel):
        translated = dict(query.translations)
        missing = tuple(code for code in query.search_languages if code not in translated)
        if missing:
            with self.ai_slot(report, cancel):
                translated.update(
                    self.assistant_factory(load_settings(self.root)).translate_query(
                        query.text, missing, report, cancel
                    )
                )
        prepared = replace(
            query, translations=tuple((code, translated[code]) for code in query.search_languages)
        )
        if prepared.translations:
            report(
                Progress(
                    "content",
                    message="content.translation_ready",
                    params={
                        "query": prepared.text,
                        "search_languages": prepared.search_languages,
                        "translations": prepared.translations,
                    },
                )
            )
        return prepared

    def _task_progress(self, kind, token, event):
        if event.message == "content.translation_ready" and not self._pending_close:
            context = (event.params.get("query"), tuple(event.params.get("search_languages", ())))
            if context == (self.query_input.text().strip(), self._selected_languages()):
                self._set_translations(event.params["translations"])
        if "research_results" in event.params and not self._pending_close:
            partial = ResearchResults.from_dict(event.params["research_results"])
            partial.cached = False
            self.results, self.items = partial, list(partial.items)
            self._search_results = partial
            self._show_items()
        super()._task_progress(kind, token, event)

    def _search(self):
        if self.busy:
            return
        try:
            query = self._query()
            query.validate()
            if not self.consent.isChecked():
                raise WorkflowError("content.consent_required")
            network_policy().require_internet()
        except WorkflowError as error:
            self._task_error = error
            self.refresh()
            return
        # Snapshot widget input before leaving the Qt thread.
        entered_key = self.key_input.text().strip()
        self._activate_tab(0)

        def task(report, cancel):
            prepared = self._prepare_query(query, report, cancel)
            key = entered_key or self.store.key()
            provider: ResearchProvider = self.search_factory(key)
            results = provider.search(prepared, report, cancel)
            self.store.save_search(results)
            return results

        self.run_task(task, self._searched)

    def _searched(self, results):
        self._activate_tab(0)
        self._search_results = results
        self.results = results
        self.items = list(results.items)
        if (
            results.query.text == self.query_input.text().strip()
            and results.query.search_languages == self._selected_languages()
        ):
            self._set_translations(results.query.translations)
        self._message = (
            "content.browser_done"
            if results.method == "platform_browser"
            else "content.search_done",
            {"count": len(self.items)},
        )
        self._reload_history()
        self._show_items()
        self.scroll.ensureWidgetVisible(self.table)

    def _expand(self):
        query = self._query()
        if not query.text or self.busy:
            return
        if not query.search_languages:
            self._task_error = WorkflowError("content.select_search_language")
            self.refresh()
            return
        # A dedicated Translate button also lets users regenerate an edited translation.
        query = replace(query, translations=())

        def ready(prepared):
            self._set_translations(prepared.translations)
            self._message = ("content.translation_ready", {})

        self.run_task(
            lambda report, cancel: self._prepare_query(query, report, cancel),
            ready,
        )

    def _explain(self):
        if self.results and self.results.items and not self.busy:
            results = self.results

            def task(report, cancel):
                value = self.assistant_factory(load_settings(self.root)).explain(
                    results, report, cancel
                )
                self.store.save_search(value)
                return value

            self.run_task(task, self._searched, ai=True)

    def _save_key(self):
        key = self.key_input.text().strip()

        def task(report, cancel):
            self.store.save_key(key)

        def ready(_):
            self.key_input.clear()
            self._message = ("content.search_key_saved", {})

        self.run_task(task, ready)

    def _reload_history(self):
        self._history = self.store.history()
        self.history.blockSignals(True)
        self.history.clear()
        for result in self._history:
            self.history.addItem(result.query.text + " · " + result.retrieved_at[:16])
        self.history.blockSignals(False)

    def _show_history(self, *_):
        self._activate_tab(2)
        index = self.history.currentIndex()
        if not self.busy and 0 <= index < len(self._history):
            self.results = self._history[index]
            self.items = list(self.results.items)
            self._message = ("content.cached", {"time": self.results.retrieved_at})
            self._task_error = self._progress_event = None
            self._show_items()
            self.refresh()
        elif not self.busy:
            self.results, self.items = None, []
            self._task_error = self._progress_event = None
            self._message = ("discovery.empty_history", {})
            self._show_items()

    def _show_library(self):
        if self.busy:
            return
        self._activate_tab(1)
        self.results = None
        self._task_error = self._progress_event = None
        self.items = []
        for row in sorted(
            self.store.library().values(),
            key=lambda row: str(row.get("saved_at", "")),
            reverse=True,
        ):
            fields = {k: v for k, v in row.items() if k in VideoReference.__dataclass_fields__}
            fields["hashtags"] = tuple(fields.get("hashtags", ()))
            self.items.append(VideoReference(**fields))
        self._message = ("content.library_count", {"count": len(self.items)})
        self._show_items()
        self.refresh()

    def _show_items(self):
        self._show_query_summary()
        self.table.blockSignals(True)
        self.table.clearContents()
        self.table.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            translated = (
                self.results.translated_titles.get(item.identity, "") if self.results else ""
            )
            for col, value in enumerate(
                (
                    PLATFORM_NAMES[item.platform],
                    translated or item.title,
                    " ".join(item.hashtags) or "—",
                    item.retrieved_at[:16],
                    str(self.results.query.score(item.title, item.snippet)) + "/100"
                    if self.results
                    else "—",
                )
            ):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                if col == 4:
                    cell.setToolTip(self.text("content.match_hint"))
                self.table.setItem(row, col, cell)
        self.table.resizeRowsToContents()
        self.table.blockSignals(False)
        if self.items:
            self.table.selectRow(0)
            self._selection()
        else:
            self._selected_identity = None
            self.detail.clear()
        self.refresh()

    def selected(self):
        row = self.table.currentRow()
        return self.items[row] if 0 <= row < len(self.items) else None

    def _show_query_summary(self):
        if self.results:
            used = self.results.query.translations or (("original", self.results.query.text),)
            self.query_summary.setText(
                self.text("content.results_for", query=self.results.query.text)
                + "\n"
                + self.text(
                    "content.used_queries",
                    queries=" · ".join(f"{code}: {phrase}" for code, phrase in used),
                )
            )
        else:
            self.query_summary.setText(
                self.text("content.library_count", count=len(self.items))
                if self.view_tabs.currentIndex() == 1
                else self.text(
                    "discovery.empty_history"
                    if self.view_tabs.currentIndex() == 2
                    else "discovery.start_hint"
                )
            )

    def _selection(self):
        item = self.selected()
        if item:
            saved = self.store.library().get(item.identity, {})
            if item.identity != self._selected_identity:
                self.notes.setText(saved.get("notes", ""))
                self.state.setCurrentIndex(max(0, self.state.findData(saved.get("state", "todo"))))
                self._selected_identity = item.identity
            reason = self.results.explanations.get(item.identity, "") if self.results else ""
            self.detail.setPlainText(
                item.title
                + "\n"
                + item.url
                + "\n\n"
                + item.snippet
                + "\n\n"
                + self.text("content.source")
                + ": "
                + item.source_url
                + "\n"
                + self.text("content.retrieved")
                + ": "
                + item.retrieved_at
                + ("\n\n" + self.text("content.ai_reason") + ": " + reason if reason else "")
                + ("\n\n" + self.text("content.match_hint") if self.results else "")
            )
        self.refresh()

    def _open(self):
        if self.selected() and network_policy().internet_allowed:
            self.open_url(QUrl(self.selected().url))

    def _copy(self):
        if self.selected():
            QGuiApplication.clipboard().setText(self.selected().url)

    def _use_tags(self):
        item = self.selected()
        if item and item.hashtags and not self.busy:
            QGuiApplication.clipboard().setText(" ".join(item.hashtags))
            self.selected_hashtags.emit(item.hashtags)
            self._message = ("content.tags_copied", {})
            self.refresh()

    def _trends(self):
        if network_policy().internet_allowed:
            self.open_url(
                QUrl(
                    "https://ads.tiktok.com/business/creativecenter/inspiration/popular/hashtag/pc/en"
                )
            )

    def _new_task(self):
        if self.selected() and network_policy().internet_allowed and not self.busy:
            self.selected_video.emit(self.selected().url)

    def _create_content(self):
        if self.selected() and not self.busy:
            self.selected_idea.emit(source_reference(self.selected()))

    def _save_idea(self):
        if self.selected():
            self.store.save_idea(self.selected(), self.notes.text(), self.state.currentData())
            self._message = ("content.idea_saved", {})
            self.refresh()

    def _remove_idea(self):
        if self.selected():
            self.store.remove_idea(self.selected().identity)
            if self.results is None:
                self._show_library()
            self.refresh()

    def _export(self):
        if not self.items:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.text("content.export"), "video-ideas.csv", "CSV (*.csv)"
        )
        if path:
            from pathlib import Path

            try:
                Path(path).write_text(csv_text(self.items), encoding="utf-8-sig", newline="")
                self._message = ("content.saved", {"path": path})
            except OSError as exc:
                self._task_error = WorkflowError("publish.save_error", error=str(exc))
            self.refresh()

    def _native_search(self):
        if self.busy or not self.consent.isChecked() or not network_policy().internet_allowed:
            return
        query = self._query()
        try:
            query.validate()
        except WorkflowError as error:
            self._task_error = error
            self.refresh()
            return

        self._activate_tab(0)

        def task(report, cancel):
            prepared = self._prepare_query(query, report, cancel)
            results = self.browser_search_factory().search(prepared, report, cancel)
            self.store.save_search(results)
            return results

        self.run_task(task, self._searched)

    def _check_login(self, platform, *, login=False):
        if self.busy or self._pending_close or not self.platforms[platform].isChecked():
            return
        if not network_policy().internet_allowed:
            self.refresh()
            return
        operation = self.sessions.login if login else self.sessions.check

        def ready(state):
            self.login_states[platform] = state
            self._message = ("content.login_result", {"platform": PLATFORM_NAMES[platform]})
            self.refresh()

        self.run_task(lambda report, cancel: operation(platform, report, cancel), ready)

    def refresh(self, *_):
        if not hasattr(self, "status"):
            return
        free = not self.busy and not self._pending_close
        internet = network_policy().internet_allowed
        any_login = False
        for code, (row, label, check, login) in self.login_rows.items():
            selected_platform = self.platforms[code].isChecked()
            issue = self.results.issues.get(code, "") if self.results else ""
            needs_login = issue == "content.platform_login" or self.login_states[code] == "required"
            visible = selected_platform and (self.filters_button.isChecked() or needs_login)
            any_login = any_login or visible
            row.setVisible(visible)
            state = self.login_states[code]
            if issue == "content.platform_login" and state == "unchecked":
                state = "required"
            label.setText(PLATFORM_NAMES[code] + ": " + self.text("content.login_state." + state))
            check.setEnabled(free and internet)
            check.setVisible(self.filters_button.isChecked())
            login.setEnabled(free and internet)
        self.login_box.setVisible(any_login)
        self.platform_summary.setText(
            self.text(
                "discovery.platform_summary",
                platforms=", ".join(
                    PLATFORM_NAMES[code] for code, box in self.platforms.items() if box.isChecked()
                )
                or "—",
            )
        )
        self.search_button.setEnabled(free and internet and self.consent.isChecked())
        self.native_button.setEnabled(free and internet and self.consent.isChecked())
        self.trends_button.setEnabled(free and internet)
        self.tags_button.setEnabled(free and bool(self.selected() and self.selected().hashtags))
        self.expand_button.setEnabled(free and bool(self._selected_languages()))
        self.explain_button.setEnabled(free and bool(self.results and self.results.items))
        self.stop_button.setEnabled(self.busy)
        self.stop_button.setVisible(self.busy)
        self.view_tabs.setEnabled(free)
        self.filters_button.setEnabled(free)
        self.history.setEnabled(free)
        self.remember_consent.setEnabled(free and self.consent.isChecked())
        self.save_key_button.setEnabled(free)
        for widget in (
            self.query_input,
            self.country,
            self.language,
            self.search_language,
            self.period,
            self.limit,
            self.consent,
            self.history_button,
            self.library_button,
            self.key_input,
            *self.platforms.values(),
            *self.translation_inputs.values(),
        ):
            widget.setEnabled(free)
        selected = self.selected() is not None
        self.creation_button.setEnabled(free and selected)
        for button in (self.copy_button, self.idea_button, self.remove_button):
            button.setEnabled(free and selected)
        self.open_button.setEnabled(free and selected and internet)
        self.task_button.setEnabled(free and selected and internet)
        self.export_button.setEnabled(free and bool(self.items))
        self.idea_details.setVisible(bool(self.view_tabs.currentIndex() == 1 and self.selected()))
        self.notes.setEnabled(free and selected)
        self.state.setEnabled(free and selected)
        for button, action in self._menu_actions:
            action.setText(button.text())
            action.setEnabled(button.isEnabled())
        event = self._progress_event
        self.progress.setVisible(self.busy or bool(event and event.percent is not None))
        if event:
            self.progress.setRange(0, 0 if event.percent is None else 100)
            if event.percent is not None:
                self.progress.setValue(event.percent)
        message = self._message
        if self._task_error:
            message = (self._task_error.key, self._task_error.params)
        elif self._progress_event and self.busy:
            event = self._progress_event
            message = (event.message, event.params)
            self.progress.setRange(0, 0 if event.percent is None else 100)
            if event.percent is not None:
                self.progress.setValue(event.percent)
        status = self.text(message[0], **message[1])
        if not internet:
            status += "\n" + self.text("content.offline_hint")
        if self.results:
            if self.results.method in {"platform_browser", "combined"}:
                status += "\n" + self.text("content.native_filters_hint")
            status += "\n" + " · ".join(
                self.text(
                    "content.platform_count",
                    platform=PLATFORM_NAMES[platform],
                    count=sum(item.platform == platform for item in self.items),
                    target=self.results.query.limit,
                )
                for platform in self.results.query.platforms
            )
            if self.results.cached:
                status += "\n" + self.text("content.cached", time=self.results.retrieved_at)
            for platform, key in self.results.issues.items():
                status += "\n" + PLATFORM_NAMES[platform] + ": " + self.text(key)
            if self.results.filtered_count:
                status += "\n" + self.text("content.filtered", count=self.results.filtered_count)
        self.status.setText(status)
        if self.results:
            counts = Counter(tag for item in self.items for tag in set(item.hashtags))
            self.evidence.setText(
                self.text("content.evidence_hint")
                + "\n"
                + " · ".join(f"{tag} ({n})" for tag, n in counts.most_common(15))
            )

    def retranslate(self):
        self.setWindowTitle(self.text("content.explore"))
        for setter, key in self._bindings:
            setter(self.text(key))
        for index, key in enumerate(("discovery.results", "discovery.saved", "discovery.history")):
            self.view_tabs.setTabText(index, self.text(key))
        self.table.setHorizontalHeaderLabels(
            [
                self.text("content." + key)
                for key in ("platforms", "video_title", "tags", "retrieved", "match")
            ]
        )
        for combo, prefix in (
            (self.language, "target."),
            (self.period, "content.days."),
            (self.state, "content.state."),
        ):
            for i in range(combo.count()):
                combo.setItemText(i, self.text(prefix + str(combo.itemData(i))))
        self.country.setItemText(self.country.findData("ALL"), self.text("content.worldwide"))
        self._show_query_summary()
        for row in range(self.table.rowCount()):
            cell = self.table.item(row, 4)
            if cell:
                cell.setToolTip(self.text("content.match_hint"))
        for i in range(self.search_language.count()):
            code = self.search_language.itemData(i)
            key = (
                "target." + code
                if code in {"vi", "en", "zh"}
                else "content.search_language." + code
            )
            self.search_language.setItemText(i, self.text(key))
        self._selection()
        self.refresh()
