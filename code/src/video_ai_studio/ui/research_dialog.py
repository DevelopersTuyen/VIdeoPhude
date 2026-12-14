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
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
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
        self._translated_for = None
        self._message = ("content.research_hint", {})
        self.setMinimumWidth(720)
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
        self.platforms = {}
        platform_row = QHBoxLayout()
        for code in RESEARCH_PLATFORMS:
            box = QCheckBox(PLATFORM_NAMES[code])
            box.setChecked(code in {"tiktok", "youtube"})
            self.platforms[code] = box
            platform_row.addWidget(box)
            box.toggled.connect(self.refresh)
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
        for key, widget in (
            ("content.query", self.query_input),
            ("content.platforms", platform_row),
        ):
            form.addRow(text(key), widget)
            self._bindings.append((form.labelForField(widget).setText, key))
        layout.addLayout(form)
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
        filters = QHBoxLayout()
        for key, widget in (
            ("content.country", self.country),
            ("content.search_language", self.search_language),
            ("content.result_language", self.language),
            ("content.period", self.period),
            ("content.limit", self.limit),
        ):
            column = QVBoxLayout()
            column.addWidget(self._label(key))
            column.addWidget(widget)
            filters.addLayout(column)
        layout.addLayout(filters)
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
        layout.addWidget(self.translation_box)
        self.translation_box.hide()
        self.query_input.textChanged.connect(self._invalidate_translations)
        self.search_language.currentIndexChanged.connect(self._invalidate_translations)
        consent_row = QHBoxLayout()
        self.consent = QCheckBox(text("content.search_consent"))
        self._bindings.append((self.consent.setText, "content.search_consent"))
        consent_row.addWidget(self.consent)
        layout.addLayout(consent_row)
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
        layout.addWidget(settings_box)
        # Credentials are read on explicit Search/Save, not while constructing widgets.
        actions = QGridLayout()
        self.search_button = self._button("content.search", self._search)
        self.expand_button = self._button("content.expand", self._expand)
        self.explain_button = self._button("content.explain", self._explain)
        self.native_button = self._button("content.native_search", self._native_search)
        self._bindings.append((self.native_button.setToolTip, "content.native_search_hint"))
        self.trends_button = self._button("content.verify_trends", self._trends)
        self.stop_button = self._button("workflow.cancel", self.stop_task)
        for index, button in enumerate(
            (
                self.search_button,
                self.expand_button,
                self.explain_button,
                self.native_button,
                self.trends_button,
                self.stop_button,
            )
        ):
            actions.addWidget(button, index // 3, index % 3)
        layout.addLayout(actions)
        history_row = QHBoxLayout()
        self.history = QComboBox()
        self.history.setMinimumWidth(180)
        history_row.addWidget(self.history, 1)
        self.history_button = self._button("content.history", self._show_history)
        self.library_button = self._button("content.library", self._show_library)
        history_row.addWidget(self.history_button)
        history_row.addWidget(self.library_button)
        layout.addLayout(history_row)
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
        split.setMinimumHeight(300)
        layout.addWidget(split)
        self.evidence = self._label("content.evidence_hint")
        layout.addWidget(self.evidence)
        self.notes = QLineEdit()
        self.notes.setMaxLength(5000)
        self.state = QComboBox()
        for code in ("todo", "doing", "done"):
            self.state.addItem(text("content.state." + code), code)
        idea_form = QFormLayout()
        for key, widget in (("content.notes", self.notes), ("content.state", self.state)):
            idea_form.addRow(text(key), widget)
            self._bindings.append((idea_form.labelForField(widget).setText, key))
        layout.addLayout(idea_form)
        row = QGridLayout()
        self.open_button = self._button("content.open_video", self._open)
        self.copy_button = self._button("content.copy_link", self._copy)
        self.task_button = self._button("content.create_task", self._new_task)
        self.idea_button = self._button("content.save_idea", self._save_idea)
        self.remove_button = self._button("content.remove_idea", self._remove_idea)
        self.export_button = self._button("content.export", self._export)
        self.tags_button = self._button("content.use_tags", self._use_tags)
        primary = QHBoxLayout()
        for button in (self.open_button, self.copy_button, self.task_button, self.tags_button):
            primary.addWidget(button)
        outer.addLayout(primary)
        for index, button in enumerate((self.idea_button, self.remove_button, self.export_button)):
            row.addWidget(button, index // 3, index % 3)
        layout.addLayout(row)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        outer.addWidget(self.status)
        self.progress = QProgressBar()
        outer.addWidget(self.progress)
        outer.addWidget(self._button("publish.close", self.reject))
        self.consent.toggled.connect(self.refresh)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self.refresh)
        self._reload_history()
        self.retranslate()

    def _button(self, key, action):
        button = QPushButton(self.text(key))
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

        def task(report, cancel):
            prepared = self._prepare_query(query, report, cancel)
            key = entered_key or self.store.key()
            provider: ResearchProvider = self.search_factory(key)
            results = provider.search(prepared, report, cancel)
            self.store.save_search(results)
            return results

        self.run_task(task, self._searched)

    def _searched(self, results):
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
        self.history.clear()
        for result in self._history:
            self.history.addItem(result.query.text + " · " + result.retrieved_at[:16])

    def _show_history(self):
        index = self.history.currentIndex()
        if not self.busy and 0 <= index < len(self._history):
            self.results = self._history[index]
            self.items = list(self.results.items)
            query = self.results.query
            self.query_input.setText(query.text)
            for code, box in self.platforms.items():
                box.setChecked(code in query.platforms)
            for widget, value in (
                (self.country, query.country),
                (self.language, query.language),
                (self.period, query.days),
            ):
                widget.setCurrentIndex(widget.findData(value))
            self.limit.setValue(query.limit)
            mode = (
                "all"
                if len(query.search_languages) > 1
                else (query.search_languages[0] if query.search_languages else "original")
            )
            self.search_language.setCurrentIndex(self.search_language.findData(mode))
            self._set_translations(query.translations)
            self._message = ("content.cached", {"time": self.results.retrieved_at})
            self._task_error = self._progress_event = None
            self._show_items()
            self.refresh()

    def _show_library(self):
        if self.busy:
            return
        self.results = None
        self._task_error = self._progress_event = None
        self.items = []
        for row in self.store.library().values():
            fields = {k: v for k, v in row.items() if k in VideoReference.__dataclass_fields__}
            fields["hashtags"] = tuple(fields.get("hashtags", ()))
            self.items.append(VideoReference(**fields))
        self._message = ("content.library_count", {"count": len(self.items)})
        self._show_items()
        self.refresh()

    def _show_items(self):
        self._show_query_summary()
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
        if self.items:
            self.table.selectRow(0)
        else:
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
            self.query_summary.setText(self.text("content.library_count", count=len(self.items)))

    def _selection(self):
        item = self.selected()
        if item:
            saved = self.store.library().get(item.identity, {})
            self.notes.setText(saved.get("notes", ""))
            self.state.setCurrentIndex(max(0, self.state.findData(saved.get("state", "todo"))))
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
            any_login = any_login or selected_platform
            row.setVisible(selected_platform)
            state = self.login_states[code]
            label.setText(PLATFORM_NAMES[code] + ": " + self.text("content.login_state." + state))
            check.setEnabled(free and internet)
            login.setEnabled(free and internet)
        self.login_box.setVisible(any_login)
        self.search_button.setEnabled(free and internet and self.consent.isChecked())
        self.native_button.setEnabled(free and internet and self.consent.isChecked())
        self.trends_button.setEnabled(free and internet)
        self.tags_button.setEnabled(free and bool(self.selected() and self.selected().hashtags))
        self.expand_button.setEnabled(free and bool(self._selected_languages()))
        self.explain_button.setEnabled(free and bool(self.results and self.results.items))
        self.stop_button.setEnabled(self.busy)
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
        for button in (self.copy_button, self.idea_button, self.remove_button):
            button.setEnabled(free and selected)
        self.open_button.setEnabled(free and selected and internet)
        self.task_button.setEnabled(free and selected and internet)
        self.export_button.setEnabled(free and bool(self.items))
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
