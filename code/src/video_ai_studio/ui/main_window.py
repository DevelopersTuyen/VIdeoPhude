"""A guided URL-to-subtitles workflow with live progress and an editable result."""

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, QTimer, QUrl, Slot
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QIcon, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.branding import (
    APP_NAME,
    BACKGROUND_PATH,
    LOGO_PATH,
    SETTINGS_APPLICATION,
    application_icon,
)
from video_ai_studio.domain.workflow import (
    STEPS,
    TARGET_LANGUAGES,
    AudioOptions,
    JobResult,
    Options,
    Progress,
    Segment,
    VideoInfo,
    WorkflowError,
    valid_video_url,
)
from video_ai_studio.licensing.manager import default_manager
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.job_queue import record_message
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.services.publishing import post_video
from video_ai_studio.storage.config import Settings, load_settings, save_settings
from video_ai_studio.storage.jobs import list_jobs, load_job, write_json
from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
from video_ai_studio.ui.background import CoverBackground
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.dialogs import HistoryDialog, SettingsDialog
from video_ai_studio.ui.i18n import DEFAULT_LANGUAGE, LANGUAGES, translate
from video_ai_studio.ui.job_manager import JobEntry, JobManager
from video_ai_studio.ui.license_dialog import LicenseDialog
from video_ai_studio.ui.network_status import NetworkStatus
from video_ai_studio.ui.preview import VideoPreview
from video_ai_studio.ui.publish_dialog import PublishDialog
from video_ai_studio.ui.tasks_dialog import TasksDialog, ask_close_choice
from video_ai_studio.ui.worker import Worker


class MainWindow(QMainWindow):
    def __init__(
        self,
        settings: QSettings | None = None,
        project_root: Path | None = None,
        pipeline: Pipeline | None = None,
        license_manager=None,
        ask_on_close: bool = False,
    ) -> None:
        super().__init__()
        # The desktop app asks "minimize or quit" when jobs are running; tests close directly.
        self._ask_on_close = ask_on_close
        self._quitting = False
        self._tray: QSystemTrayIcon | None = None
        self._tray_actions: list = []
        self._tasks_dialog = None
        self.setWindowIcon(application_icon())
        self._licensing = license_manager or default_manager()
        self._license_worker = None
        self._cache_worker = None
        self._cached_whisper = None
        self._settings = (
            settings if settings is not None else QSettings("VideoPhuDe", SETTINGS_APPLICATION)
        )
        saved = self._settings.value("ui/language", DEFAULT_LANGUAGE)
        self.language = saved if isinstance(saved, str) and saved in LANGUAGES else DEFAULT_LANGUAGE
        self._pipeline = (
            pipeline
            if pipeline is not None
            else Pipeline(project_root or Path.cwd(), authorize=self._licensing.require_access)
        )
        self._pipeline.authorize = self._licensing.require_access
        # Jobs run in the background; the window shows one of them (the "viewed" job).
        self._jobs = JobManager(self._pipeline, self._pipeline.root, self)
        self._view_job: str | None = None
        self._text_bindings: list[tuple[Callable[[str], None], str]] = []
        self._tasks: dict[QThread, tuple[Worker, str, int]] = {}
        self._probe_worker: Worker | None = None
        self._job_worker: Worker | None = None
        self._models_worker: Worker | None = None
        self._history_worker: Worker | None = None
        self._model_error: WorkflowError | None = None
        self._model_count: int | None = None
        self._resume_dir: Path | None = None
        self._dirty = False
        self._audio_options = AudioOptions()
        self._populating = False
        self._probe_token = 0
        self._job_token = 0
        self._probe_pending = False
        self._busy = False
        self._closing = False
        self._info: VideoInfo | None = None
        self._result: JobResult | None = None
        self._error: WorkflowError | None = None
        try:
            self._defaults = load_settings(self._pipeline.root)
        except WorkflowError as exc:
            self._defaults = Settings(output_dir=self._pipeline.root / "output")
            self._error = exc
        self._message = ("status.idle", {})
        self._log: list[tuple[str, dict]] = []
        self._states = {step: "waiting" for step in STEPS}
        self._states["source"] = "running"
        self._current_stage = "source"
        self.resize(1240, 820)
        self.setMinimumSize(960, 700)
        self._build_ui()
        self._probe_timer = QTimer(self)
        self._probe_timer.setSingleShot(True)
        self._probe_timer.setInterval(700)
        self._probe_timer.timeout.connect(self._start_probe)
        self._draft_timer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.setInterval(500)
        self._draft_timer.timeout.connect(self._persist_draft)
        self.source_input.textChanged.connect(self._source_changed)
        self.retry_button.clicked.connect(self._retry_probe)
        self.start_button.clicked.connect(self._start_job)
        self.cancel_button.clicked.connect(self._cancel_job)
        self.save_button.clicked.connect(self._save_edits)
        self.browse_button.clicked.connect(self._choose_file)
        self.refresh_models_button.clicked.connect(self._refresh_models)
        self.settings_button.clicked.connect(self._open_settings)
        self.license_button.clicked.connect(self._open_license)
        self.history_button.clicked.connect(self._open_history)
        self.retry_job_button.clicked.connect(self._retry_job)
        self.add_row_button.clicked.connect(self._add_row)
        self.remove_row_button.clicked.connect(self._remove_rows)
        self.export_srt_button.clicked.connect(self._export_srt)
        self.audio_options_button.clicked.connect(self._open_audio_options)
        self.audio_result_button.clicked.connect(self._open_audio_options)
        self.editor.itemChanged.connect(self._editor_changed)
        self.editor.cellDoubleClicked.connect(self._seek_caption)
        self.new_button.clicked.connect(self._new_video)
        self.open_folder_button.clicked.connect(self._open_folder)
        self.open_video_button.clicked.connect(self._open_video)
        self.mode_selector.currentIndexChanged.connect(self._refresh_controls)
        self.embed_checkbox.toggled.connect(self._refresh_controls)
        self.navigation.currentRowChanged.connect(self._show_step)
        self.language_selector.currentIndexChanged.connect(self._change_language)
        self._retranslate_ui()
        self.navigation.setCurrentRow(0)
        self._refresh_controls()
        self._license_timer = QTimer(self)
        self._license_timer.setInterval(30000)
        self._license_timer.timeout.connect(self._license_tick)
        self._license_poll = QTimer(self)
        self._license_poll.setInterval(self._licensing.policy.poll_seconds * 1000)
        self._license_poll.timeout.connect(self._refresh_license)
        if self._licensing.policy.enabled:
            self._license_timer.start()
            self._license_poll.start()
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self._network_changed)
        self._network_changed()
        self._jobs.progress.connect(self._on_job_progress)
        self._jobs.finished.connect(self._on_job_finished)
        self._jobs.changed.connect(self._on_jobs_changed)
        # Jobs left unfinished last time come back paused; nothing restarts without a click.
        restored = self._jobs.restore()
        if restored:
            self._set_message("queue.restored", count=restored)
        self._on_jobs_changed()

    def _bind(self, setter: Callable[[str], None], key: str) -> None:
        self._text_bindings.append((setter, key))

    def _label(self, key: str, name: str = "") -> QLabel:
        label = QLabel()
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        if name:
            label.setObjectName(name)
        self._bind(label.setText, key)
        return label

    def _button(self, key: str) -> QPushButton:
        button = QPushButton()
        self._bind(button.setText, key)
        return button

    def text(self, key: str, **params: object) -> str:
        return translate(self.language, key).format(**params)

    def _build_ui(self) -> None:
        self._background = CoverBackground(BACKGROUND_PATH)
        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(18, 14, 18, 10)
        header = QHBoxLayout()
        self.brand_logo = QLabel()
        self.brand_logo.setPixmap(
            QPixmap(str(LOGO_PATH)).scaled(
                38,
                38,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.brand_logo.setFixedSize(38, 38)
        self.brand_logo.setAccessibleName(APP_NAME)
        header.addWidget(self.brand_logo)
        brand = QLabel(APP_NAME)
        brand.setObjectName("brand")
        header.addWidget(brand)
        # Green dot when online; red/amber dot with a short message otherwise. Click to recheck.
        self.network_status = NetworkStatus(self.text, container)
        self.network_status.recheck.connect(self._check_connection)
        header.addWidget(self.network_status, 1)
        self.tasks_button = QPushButton()
        self.tasks_button.clicked.connect(self._open_tasks)
        header.addWidget(self.tasks_button)
        self.platform_button = self._button("publish.title")
        self.platform_button.clicked.connect(self._open_publish)
        header.addWidget(self.platform_button)
        self.license_button = self._button("license.title")
        header.addWidget(self.license_button)
        self.history_button = self._button("history.title")
        self.settings_button = self._button("settings.title")
        header.addWidget(self.history_button)
        header.addWidget(self.settings_button)
        self.language_label = self._label("language.label")
        self.language_selector = QComboBox()
        self.language_selector.setMinimumWidth(145)
        for code, name in LANGUAGES.items():
            self.language_selector.addItem(name, code)
        self.language_selector.setCurrentIndex(self.language_selector.findData(self.language))
        self.language_label.setBuddy(self.language_selector)
        self._bind(self.language_selector.setAccessibleName, "language.description")
        self._bind(self.language_selector.setToolTip, "language.description")
        header.addWidget(self.language_label)
        header.addWidget(self.language_selector)
        outer.addLayout(header)
        body = QHBoxLayout()
        self.navigation = QListWidget()
        self.navigation.setFixedWidth(250)
        for _ in STEPS:
            self.navigation.addItem("")
        body.addWidget(self.navigation)
        right = QVBoxLayout()
        right.addWidget(self._label("workflow.title", "pageTitle"))
        right.addWidget(self._label("workflow.description", "muted"))
        source_row = QHBoxLayout()
        self.source_input = QLineEdit()
        self._bind(self.source_input.setPlaceholderText, "workflow.url_placeholder")
        self._bind(self.source_input.setAccessibleName, "step.source")
        self.retry_button = self._button("workflow.recognize")
        self.browse_button = self._button("workflow.file")
        source_row.addWidget(self.source_input, 1)
        source_row.addWidget(self.browse_button)
        source_row.addWidget(self.retry_button)
        right.addLayout(source_row)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setTextFormat(Qt.TextFormat.PlainText)
        right.addWidget(self.info_label)
        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.setTextFormat(Qt.TextFormat.PlainText)
        self.error_label.setWordWrap(True)
        right.addWidget(self.error_label)
        self.pages = QStackedWidget()
        self.input_page = QWidget()
        input_layout = QVBoxLayout(self.input_page)
        input_layout.addWidget(self._label("workflow.paste_hint", "card"))
        input_layout.addStretch()
        self.pages.addWidget(self.input_page)
        self._build_options()
        self._build_progress()
        self._build_result()
        right.addWidget(self.pages, 1)
        body.addLayout(right, 1)
        outer.addLayout(body, 1)
        self.setCentralWidget(container)
        # Widgets are transparent so bg.png shows through; panels use translucent fills.
        # Windows of their own (dialogs, popups, tooltips) keep solid fills: they are
        # not drawn over the main window background and must never be see-through.
        self.setStyleSheet("""
            QMainWindow { background: #0b111b; }
            QWidget { background: transparent; color: #e5edf7; }
            QDialog, QMessageBox, QMenu { background: #0b111b; }
            QToolTip { background: #172536; color: #e5edf7; border: 1px solid #2b3c52; padding: 4px; }
            QComboBox QAbstractItemView { background: #172536; selection-background-color: #193b58; }
            QLabel#brand { font-size: 17px; font-weight: 700; color: #7dd3fc; padding: 6px; }
            QLabel#pageTitle { font-size: 25px; font-weight: 600; padding-top: 8px; }
            QLabel#muted { color: #a8bbd1; }
            QLabel#card { background: rgba(20, 33, 49, 0.82); padding: 24px; border-radius: 8px; }
            QLabel#error { color: #fca5a5; background: rgba(50, 28, 37, 0.9); padding: 12px; border-radius: 5px; }
            QListWidget { background: rgba(11, 18, 32, 0.72); border: 0; border-radius: 8px; padding: 10px; }
            QListWidget::item { padding: 17px 4px; }
            QListWidget::item:selected { background: rgba(25, 59, 88, 0.92); }
            QGroupBox { background: rgba(11, 18, 32, 0.6); border: 1px solid #2b3c52; border-radius: 7px; margin-top: 14px; padding: 18px; }
            QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; }
            QLineEdit, QComboBox { background: rgba(23, 37, 54, 0.9); border: 1px solid #2b3c52; padding: 9px; }
            QPushButton { padding: 11px 17px; border-radius: 5px; background: #0284c7; }
            QPushButton:disabled { background: rgba(38, 55, 77, 0.92); color: #a8bbd1; }
            QCheckBox { padding: 7px 0; }
            QProgressBar { background: rgba(11, 18, 32, 0.75); border: 1px solid #2b3c52; min-height: 20px; text-align: center; }
            QProgressBar::chunk { background: #0284c7; }
            QPlainTextEdit, QTableWidget { background: rgba(11, 18, 32, 0.82); border: 1px solid #2b3c52; }
            QHeaderView::section { background: #1d3045; color: #dbeafe; padding: 7px; border: 0; }
            QTableCornerButton::section { background: #1d3045; border: 0; }
        """)

    def _build_options(self) -> None:
        self.options_page = QScrollArea()
        self.options_page.setWidgetResizable(True)
        options_content = QWidget()
        self.options_page.setWidget(options_content)
        layout = QVBoxLayout(options_content)
        self.options_group = QGroupBox()
        self._bind(self.options_group.setTitle, "options.title")
        form = QFormLayout(self.options_group)
        form.setSpacing(14)
        self.mode_selector = QComboBox()
        for mode in ("translate", "transcribe", "download"):
            self.mode_selector.addItem("", mode)
        self.target_selector = QComboBox()
        for code in TARGET_LANGUAGES:
            self.target_selector.addItem("", code)
        self.target_selector.setCurrentIndex(
            self.target_selector.findData(self._defaults.target_language)
        )
        self.model_selector = QComboBox()
        self.model_selector.addItems(["tiny", "base", "small", "medium", "large-v3"])
        self.model_selector.setCurrentText(self._defaults.whisper_model)
        self.ollama_selector = QComboBox()
        self.ollama_selector.setEditable(True)
        self.ollama_selector.addItem(self._defaults.ollama_model)
        self.refresh_models_button = self._button("options.refresh_models")
        ai_row = QHBoxLayout()
        ai_row.addWidget(self.ollama_selector, 1)
        ai_row.addWidget(self.refresh_models_button)
        self.ai_status_label = QLabel()
        self.ai_status_label.setWordWrap(True)
        self.ai_status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.quality_selector = QComboBox()
        for value in ("720", "1080", "480", "best"):
            self.quality_selector.addItem("", value)
        self.embed_checkbox = QCheckBox()
        self.embed_checkbox.setChecked(True)
        self._bind(self.embed_checkbox.setText, "options.embed")
        self.subtitle_style_selector = QComboBox()
        for value in ("burn", "overlay", "soft"):
            self.subtitle_style_selector.addItem("", value)
        form.addRow(self._label("options.mode"), self.mode_selector)
        form.addRow(self._label("options.target"), self.target_selector)
        form.addRow(self._label("options.model"), self.model_selector)
        form.addRow(self._label("options.translation_model"), ai_row)
        form.addRow(self.ai_status_label)
        form.addRow(self._label("options.quality"), self.quality_selector)
        form.addRow(self.embed_checkbox)
        form.addRow(self._label("options.subtitle_style"), self.subtitle_style_selector)
        form.addRow(self._label("options.subtitle_style_hint", "muted"))
        self.audio_options_button = self._button("voice.title")
        self.audio_summary_options = QLabel()
        self.audio_summary_options.setWordWrap(True)
        form.addRow(self.audio_options_button)
        form.addRow(self.audio_summary_options)
        self.options_hint = self._label("options.hint", "muted")
        form.addRow(self.options_hint)
        layout.addWidget(self.options_group)
        self.start_button = self._button("workflow.start")
        layout.addWidget(self.start_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        self.pages.addWidget(self.options_page)

    def _build_progress(self) -> None:
        self.progress_page = QWidget()
        layout = QVBoxLayout(self.progress_page)
        self.progress_label = QLabel()
        self.progress_label.setWordWrap(True)
        self.progress_label.setTextFormat(Qt.TextFormat.PlainText)
        self.progress_bar = QProgressBar()
        self.progress_log = QPlainTextEdit()
        self.progress_log.setReadOnly(True)
        self.cancel_button = self._button("workflow.cancel")
        self.retry_job_button = self._button("workflow.retry_job")
        layout.addWidget(self.progress_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.progress_log, 1)
        actions = QHBoxLayout()
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.retry_job_button)
        # Leave this job running in the background and start another video.
        self.add_another_button = self._button("queue.add_another")
        self.add_another_button.clicked.connect(self._new_video)
        actions.addWidget(self.add_another_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.pages.addWidget(self.progress_page)

    def _build_result(self) -> None:
        self.result_page = QWidget()
        layout = QVBoxLayout(self.result_page)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        self.result_label.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.result_label)
        self.editor_hint = self._label("editor.hint", "muted")
        layout.addWidget(self.editor_hint)
        self.editor = QTableWidget(0, 4)
        self.editor.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.editor.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.editor.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.editor.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.preview = VideoPreview()
        self.result_splitter = QSplitter(Qt.Orientation.Vertical)
        self.result_splitter.addWidget(self.preview)
        self.result_splitter.addWidget(self.editor)
        self.result_splitter.setSizes([280, 260])
        self.result_splitter.setChildrenCollapsible(False)
        layout.addWidget(self.result_splitter, 1)
        row_actions = QHBoxLayout()
        self.add_row_button = self._button("editor.add")
        self.remove_row_button = self._button("editor.remove")
        self.export_srt_button = self._button("editor.export_srt")
        for button in (self.add_row_button, self.remove_row_button, self.export_srt_button):
            row_actions.addWidget(button)
        self.audio_result_button = self._button("voice.title")
        row_actions.addWidget(self.audio_result_button)
        row_actions.addStretch()
        layout.addLayout(row_actions)
        export_options = QHBoxLayout()
        self.export_style_selector = QComboBox()
        for value in ("burn", "overlay", "soft", "none"):
            self.export_style_selector.addItem("", value)
        self.export_style_label = self._label("options.subtitle_style")
        export_options.addWidget(self.export_style_label)
        export_options.addWidget(self.export_style_selector, 1)
        layout.addLayout(export_options)
        self.audio_summary_result = QLabel()
        self.audio_summary_result.setWordWrap(True)
        layout.addWidget(self.audio_summary_result)
        buttons = QHBoxLayout()
        self.save_button = self._button("editor.save")
        self.open_folder_button = self._button("result.folder")
        self.open_video_button = self._button("result.video")
        self.publish_button = self._button("publish.post")
        self.publish_button.clicked.connect(self._open_publish)
        self.new_button = self._button("result.new")
        for button in (
            self.save_button,
            self.open_folder_button,
            self.open_video_button,
            self.publish_button,
            self.new_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.pages.addWidget(self.result_page)

    def _retranslate_ui(self) -> None:
        self.setWindowTitle(APP_NAME)
        for setter, key in self._text_bindings:
            setter(self.text(key))
        for index in range(self.mode_selector.count()):
            self.mode_selector.setItemText(
                index, self.text(f"mode.{self.mode_selector.itemData(index)}")
            )
        for index in range(self.target_selector.count()):
            self.target_selector.setItemText(
                index, self.text(f"target.{self.target_selector.itemData(index)}")
            )
        for index in range(self.quality_selector.count()):
            self.quality_selector.setItemText(
                index, self.text(f"quality.{self.quality_selector.itemData(index)}")
            )
        for selector in (self.subtitle_style_selector, self.export_style_selector):
            for index in range(selector.count()):
                selector.setItemText(index, self.text(f"subtitle_style.{selector.itemData(index)}"))
        self.editor.setHorizontalHeaderLabels(
            [self.text(f"editor.{key}") for key in ("start", "end", "source", "text")]
        )
        self._refresh_steps()
        self._show_message()
        self._show_error()
        self._refresh_info()
        self._refresh_result_label()
        self.preview.retranslate(self.language)
        self._refresh_ai_status()
        self._refresh_audio_summary()
        self.progress_log.setPlainText(
            "\n".join(self.text(key, **params) for key, params in self._log)
        )
        self._refresh_controls()

    def _refresh_steps(self) -> None:
        colors = {
            "done": "#6ee7b7",
            "running": "#7dd3fc",
            "error": "#fca5a5",
            "cancelled": "#fcd34d",
        }
        for index, step in enumerate(STEPS):
            state = self._states[step]
            item = self.navigation.item(index)
            key = (
                "step.import"
                if step == "download" and self._info and self._info.local_path
                else f"step.{step}"
            )
            item.setText(f"{index + 1:02d}  {self.text(key)}")
            icons = {
                "done": QStyle.StandardPixmap.SP_DialogApplyButton,
                "running": QStyle.StandardPixmap.SP_ArrowRight,
                "error": QStyle.StandardPixmap.SP_MessageBoxCritical,
                "cancelled": QStyle.StandardPixmap.SP_DialogCancelButton,
                "skipped": QStyle.StandardPixmap.SP_MediaSkipForward,
            }
            item.setIcon(self.style().standardIcon(icons[state]) if state in icons else QIcon())
            item.setForeground(QBrush(QColor(colors.get(state, "#91a6be"))))
            item.setToolTip(self.text(f"state.{state}"))
            enabled = state != "waiting" or step == "source"
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                if enabled
                else Qt.ItemFlag.NoItemFlags
            )

    def _select_step(self, step: str) -> None:
        self.navigation.setCurrentRow(STEPS.index(step))
        self._show_step(STEPS.index(step))

    @Slot(int)
    def _show_step(self, index: int) -> None:
        if index < 0:
            return
        step = STEPS[index]
        page = (
            self.progress_page
            if self._busy
            else self.input_page
            if step == "source"
            else self.options_page
            if step == "options"
            else self.result_page
            if step == "complete" and self._result
            else self.progress_page
        )
        self.pages.setCurrentWidget(page)

    def _set_message(self, key: str, **params: object) -> None:
        self._message = (key, params)
        self._show_message()
        if not self._busy:
            return
        # Shared rules with background jobs: retries stay on the status line and
        # repeated progress keys rewrite one log line.
        action = record_message(self._log, self._message)
        if action == "replace":
            self._render_log()
        elif action == "append":
            self.progress_log.appendPlainText(self.text(key, **params))

    def _render_log(self) -> None:
        self.progress_log.setPlainText("\n".join(self.text(k, **p) for k, p in self._log))
        self.progress_log.moveCursor(QTextCursor.MoveOperation.End)

    def _show_message(self) -> None:
        key, params = self._message
        self.progress_label.setText(self.text(key, **params))
        self.statusBar().showMessage(self.text(key, **params))

    def _show_error(self) -> None:
        self.error_label.setVisible(self._error is not None)
        self.error_label.setText(
            self.text(self._error.key, **self._error.params) if self._error else ""
        )

    def _refresh_info(self) -> None:
        if not self._info:
            self.info_label.clear()
            return
        duration = self._info.duration
        timing = f"{int(duration) // 60:02d}:{int(duration) % 60:02d}" if duration else "—"
        self.info_label.setText(f"{self._info.title}  •  {self._info.site}  •  {timing}")

    def _refresh_result_label(self) -> None:
        if self._result:
            key = "result.complete" if self._result.segments else "result.downloaded"
            self.result_label.setText(
                self.text(
                    key, count=len(self._result.segments), folder=str(self._result.output_dir)
                )
            )

    @Slot()
    def _refresh_controls(self) -> None:
        free = not self._busy and not self._closing
        licensed = self._licensing.status().allowed
        internet = network_policy().internet_allowed
        self.network_status.refresh()
        cached_source = bool(
            self._resume_dir and self._result and self._result.video_path.is_file()
        )
        source_allowed = internet or bool(self._info and self._info.local_path) or cached_source
        mode = self.mode_selector.currentData()
        voice_allowed = (
            internet
            or not self._audio_options.generate_voice
            or self._audio_options.engine != "edge"
            or mode == "download"
        )
        asr_allowed = (
            internet
            or mode == "download"
            or bool(
                self._cached_whisper is not None
                and self.model_selector.currentText() in self._cached_whisper
            )
        )
        # Background jobs need the license and settings they started with: lock both meanwhile.
        background = self._jobs.any_active()
        self._refresh_tasks_button()
        self.license_button.setEnabled(free and not background and self._license_worker is None)
        self.source_input.setEnabled(free and internet)
        self.source_input.setToolTip("" if internet else self.text("network.url_blocked"))
        self.retry_button.setEnabled(
            free
            and self._valid_source(self.source_input.text())
            and self._probe_worker is None
            and (internet or not valid_video_url(self.source_input.text()))
        )
        ready = self._info is not None and self._info.url == self.source_input.text().strip()
        self.start_button.setEnabled(
            free
            and licensed
            and ready
            and self._probe_worker is None
            and self._models_worker is None
            and source_allowed
            and voice_allowed
            and asr_allowed
        )
        self.browse_button.setEnabled(free)
        self.settings_button.setEnabled(
            free and licensed and not background and self._models_worker is None
        )
        self.history_button.setEnabled(not self._closing and self._history_worker is None)
        self.options_group.setEnabled(free)
        mode = self.mode_selector.currentData()
        self.options_hint.setText(
            self.text("options.download_hint" if mode == "download" else "options.hint")
        )
        self.target_selector.setEnabled(free and mode == "translate")
        self.model_selector.setEnabled(
            free and mode != "download" and (internet or bool(self._cached_whisper))
        )
        for index in range(self.model_selector.count()):
            enabled = internet or (
                self._cached_whisper is not None
                and self.model_selector.itemText(index) in self._cached_whisper
            )
            self.model_selector.model().item(index).setEnabled(enabled)
        self.embed_checkbox.setEnabled(free and mode != "download")
        self.audio_options_button.setEnabled(free and licensed and mode != "download")
        self.audio_result_button.setEnabled(
            free and licensed and bool(self._result and self._result.segments)
        )
        self.subtitle_style_selector.setEnabled(
            free and mode != "download" and self.embed_checkbox.isChecked()
        )
        self.quality_selector.setEnabled(free and not (self._info and self._info.local_path))
        self.ollama_selector.setEnabled(
            free and mode == "translate" and self._models_worker is None
        )
        self.refresh_models_button.setEnabled(free and self._models_worker is None)
        viewed = self._jobs.entry(self._view_job)
        self.cancel_button.setEnabled(
            self._busy and viewed is not None and viewed.active and not viewed.stop_requested
        )
        self.editor.setEnabled(free)
        self.export_style_selector.setEnabled(free)
        self.save_button.setEnabled(
            free
            and licensed
            and bool(self._result and self._result.segments)
            and (
                internet
                or not self._audio_options.generate_voice
                or self._audio_options.engine != "edge"
            )
        )
        self.open_folder_button.setEnabled(free and self._result is not None)
        self.open_video_button.setEnabled(free and self._result is not None)
        # Posting reads the finished MP4, so wait until no job is rewriting it.
        self.platform_button.setEnabled(free)
        self.publish_button.setEnabled(free and post_video(self._result) is not None)
        # "New video" also works while the viewed job keeps running in the background.
        self.new_button.setEnabled(not self._closing)
        self.retry_job_button.setEnabled(
            free and (self._resumable_view() or self._pipeline.last_job_dir is not None)
        )
        self.retry_job_button.setVisible(not self._busy and self._states.get("complete") != "done")
        self.add_another_button.setVisible(self._busy)
        self.add_another_button.setEnabled(not self._closing)
        for button in (self.add_row_button, self.remove_row_button, self.export_srt_button):
            button.setEnabled(free and bool(self._result and self._result.segments))

    @Slot(str)
    def _source_changed(self, value: str) -> None:
        self._persist_draft()
        self.preview.player.pause()
        self._probe_timer.stop()
        self._probe_token += 1
        self._resume_dir = None
        if self._probe_worker:
            self._probe_worker.cancel.set()
        self._probe_pending = False
        self._info = None
        self._error = None
        self._states = {step: "waiting" for step in STEPS}
        self._states["source"] = "running"
        self._refresh_info()
        self._refresh_steps()
        self._select_step("source")
        if self._valid_source(value):
            if valid_video_url(value) and not network_policy().internet_allowed:
                try:
                    network_policy().require_internet()
                except WorkflowError as error:
                    self._error = error
                self._show_error()
                self._refresh_controls()
                return
            self._set_message("status.detect_pending")
            self._probe_timer.start()
        else:
            self._set_message("status.idle")
            if value.strip():
                self._error = WorkflowError("error.url")
        self._show_error()
        self._refresh_controls()

    @Slot()
    def _retry_probe(self) -> None:
        self._source_changed(self.source_input.text())
        self._probe_timer.stop()
        self._start_probe()

    @Slot()
    def _start_probe(self) -> None:
        url = self.source_input.text().strip()
        if self._closing or self._busy or not self._valid_source(url):
            return
        if valid_video_url(url):
            try:
                network_policy().require_internet()
            except WorkflowError as error:
                self._error = error
                self._show_error()
                return
        if self._probe_worker:
            self._probe_pending = True
            return
        self._error = None
        self._show_error()
        self._set_message("status.detecting")
        token = self._probe_token
        self._probe_worker = self._launch(
            "probe", token, lambda report, cancel: self._pipeline.downloader.probe(url, cancel)
        )
        self._refresh_controls()

    def _launch(self, kind: str, token: int, task: Callable) -> Worker:
        thread = QThread(self)
        worker = Worker(kind, token, task)
        worker.moveToThread(thread)
        self._tasks[thread] = (worker, kind, token)
        thread.started.connect(worker.run)
        worker.progress.connect(self._on_progress)
        worker.succeeded.connect(self._on_success)
        worker.failed.connect(self._on_failure)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._thread_finished)
        thread.finished.connect(thread.deleteLater)
        thread.start()
        return worker

    @Slot()
    def _start_job(self) -> None:
        if self._busy or self._info is None or self._probe_worker:
            return
        options = Options(
            self.mode_selector.currentData(),
            self.target_selector.currentData(),
            self.embed_checkbox.isChecked(),
            self.model_selector.currentText(),
            self.quality_selector.currentData(),
            self.ollama_selector.currentText().strip(),
            self.subtitle_style_selector.currentData(),
            self._audio_options
            if self.mode_selector.currentData() != "download"
            else AudioOptions(),
        )
        try:
            self._defaults = save_settings(
                self._pipeline.root,
                {
                    "whisper_model": options.whisper_model,
                    "target_language": options.target_language,
                    "ollama_model": options.ollama_model or self._defaults.ollama_model,
                },
            )
        except WorkflowError as exc:
            self._error = exc
            self._show_error()
            return
        self._persist_draft()
        self.preview.player.pause()
        resume_dir = self._resume_dir
        self._resume_dir = None
        try:
            # Queued in the background: the user may add more videos right away.
            job_id = self._jobs.enqueue(self._info, options, resume_dir)
        except (WorkflowError, OSError) as exc:
            self._error = (
                exc
                if isinstance(exc, WorkflowError)
                else WorkflowError("error.job", detail=str(exc))
            )
            self._show_error()
            return
        self._result = None
        self._error = None
        self._show_error()
        self._show_job(job_id)

    @Slot(str, int, object)
    def _on_progress(self, kind: str, token: int, event: Progress) -> None:
        # Pipeline jobs report through the JobManager; only legacy job kinds land here.
        if kind not in {"job", "edit"} or token != self._job_token:
            return
        if self._job_worker and self._job_worker.cancel.is_set():
            return
        self._states[event.stage] = event.state
        self._refresh_steps()
        if event.state == "running":
            self._current_stage = event.stage
            self._select_step(event.stage)
        if event.message:
            self._set_message(event.message, **event.params)
        if event.percent is None:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(event.percent)

    @Slot(str, int, object)
    def _on_success(self, kind: str, token: int, value: object) -> None:
        if kind == "network_cache":
            self._cached_whisper = value
            self._refresh_controls()
            return
        if kind == "license":
            self._license_tick()
            return
        if kind == "models":
            self._model_error = None
            current = self.ollama_selector.currentText()
            self.ollama_selector.clear()
            self.ollama_selector.addItems(value)
            preferred = (
                current
                if current in value
                else next(
                    (
                        name
                        for name in (
                            self._defaults.ollama_model,
                            "qwen3.5:4b",
                            "qwen2.5:3b",
                            "qwen2.5:1.5b",
                        )
                        if name in value
                    ),
                    value[0] if value else self._defaults.ollama_model,
                )
            )
            self.ollama_selector.setCurrentText(preferred)
            self._model_count = len(value)
            self._refresh_ai_status()
            return
        if kind == "history":
            if not self._closing:
                dialog = HistoryDialog(value, self.text, self)
                if dialog.exec() and dialog.directory:
                    self._open_job(dialog.directory)
            return
        if kind == "probe":
            if token != self._probe_token or self._closing:
                return
            self._info = value
            self._states.update(source="done", options="running")
            self._refresh_info()
            self._refresh_steps()
            self._select_step("options")
            self._set_message("status.recognized")
            if self.mode_selector.currentData() == "translate":
                self._refresh_models()
            return
        if token != self._job_token:
            return
        self._result = value
        if self._closing:
            return
        self._draft_timer.stop()
        self._dirty = False
        self._draft_path(value).unlink(missing_ok=True)
        if kind == "edit":
            self._states["subtitles"] = "done"
        self._states["complete"] = "done"
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self._populate_editor()
        self._set_message(
            "status.saved"
            if kind == "edit"
            else "status.download_completed"
            if value.options.mode == "download"
            else "status.completed"
        )
        self._refresh_steps()

    @Slot(str, int, object)
    def _on_failure(self, kind: str, token: int, error: WorkflowError) -> None:
        if kind == "network_cache":
            self._cached_whisper = set()
            self._refresh_controls()
            return
        if kind == "license":
            self._license_tick()
            return
        if kind == "models":
            self._model_error = error
            self._refresh_ai_status()
            return
        if kind == "history":
            self._error = error
            self._show_error()
            return
        if (kind == "probe" and token != self._probe_token) or (
            kind != "probe" and token != self._job_token
        ):
            return
        self._error = error
        if kind == "probe":
            self._states["source"] = "error"
            self._set_message("status.detect_failed")
        else:
            self._states[self._current_stage] = (
                "cancelled" if error.key == "status.cancelled" else "error"
            )
            self._set_message(
                "status.cancelled" if error.key == "status.cancelled" else "status.failed"
            )
            self.progress_bar.setRange(0, 100)
        self._show_error()
        self._refresh_steps()

    @Slot()
    def _thread_finished(self) -> None:
        record = self._tasks.pop(self.sender(), None)
        if record is None:
            return
        worker, kind, token = record
        if kind == "network_cache":
            self._cache_worker = None
        if kind == "license":
            self._license_worker = None
        if kind == "models" and self._models_worker is worker:
            self._models_worker = None
        if kind == "history" and self._history_worker is worker:
            self._history_worker = None
        if kind == "probe" and self._probe_worker is worker:
            self._probe_worker = None
            if self._probe_pending and not self._closing:
                self._probe_pending = False
                self._probe_timer.start(0)
        elif kind != "probe" and self._job_worker is worker:
            self._job_worker = None
            self._busy = False
            if self._states["complete"] == "done":
                self._select_step("complete")
        self._refresh_controls()
        if self._closing and not self._tasks:
            self.close()

    def _populate_editor(self) -> None:
        result = self._result
        self._audio_options = result.options.audio
        self._refresh_audio_summary()
        self._populating = True
        self.editor.blockSignals(True)
        self.editor.setRowCount(len(result.segments))
        self.editor.setVisible(bool(result.segments))
        self.editor_hint.setVisible(bool(result.segments))
        self.save_button.setVisible(bool(result.segments))
        self.export_style_selector.setVisible(bool(result.segments))
        self.export_style_label.setVisible(bool(result.segments))
        self.export_style_selector.setCurrentIndex(
            self.export_style_selector.findData(
                result.options.subtitle_style if result.options.embed_subtitles else "none"
            )
        )
        for row, segment in enumerate(result.segments):
            for column, text in enumerate(
                (f"{segment.start:.3f}", f"{segment.end:.3f}", segment.source_text, segment.text)
            ):
                item = QTableWidgetItem(text)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, segment.id)
                if column == 2:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.editor.setItem(row, column, item)
        self.editor.blockSignals(False)
        self._populating = False
        self._dirty = False
        exported_audio = result.options.audio.changed and result.export_path is not None
        self.preview.set_source(
            result.export_path if exported_audio else result.video_path,
            result.segments,
            exported_audio=exported_audio,
            burned_subtitles=exported_audio
            and result.options.embed_subtitles
            and result.options.subtitle_style in {"burn", "overlay"},
        )
        self._refresh_result_label()

    @Slot()
    def _save_edits(self) -> None:
        if self._busy or not self._result or not self._result.segments:
            return
        self.preview.player.pause()
        try:
            segments = self._editor_segments()
        except WorkflowError as exc:
            self._error = exc
            self._show_error()
            return
        result = replace(
            self._result,
            options=replace(
                self._result.options,
                embed_subtitles=self.export_style_selector.currentData() != "none",
                subtitle_style=self.export_style_selector.currentData()
                if self.export_style_selector.currentData() != "none"
                else self._result.options.subtitle_style,
                audio=self._audio_options,
            ),
        )
        self._error = None
        self._show_error()
        # Re-exports share the export/narration slots with other background jobs.
        self._show_job(self._jobs.enqueue_edit(result, segments))

    def _refresh_audio_summary(self) -> None:
        options = self._audio_options
        original = (
            self.text("voice.muted")
            if options.mute_original or options.original_volume == 0
            else f"{round(options.original_volume * 100)}%"
        )
        narration = self.text("voice.off")
        if options.generate_voice:
            narration = self.text(
                "voice.summary_voice",
                gender=self.text(f"voice.{options.gender}"),
                engine=self.text(f"voice.engine.{options.engine}"),
            )
        summary = self.text("voice.summary", original=original, narration=narration)
        self.audio_summary_options.setText(summary)
        # The summary shows the chosen settings; say so when the video on screen lacks narration
        # (not exported yet, or the last narrated export stopped and the old revision was kept).
        result = self._result
        missing = (
            result is not None
            and options.generate_voice
            and not (result.narration_path and Path(result.narration_path).is_file())
        )
        self.audio_summary_result.setText(
            summary + "\n" + self.text("voice.not_in_video") if missing else summary
        )
        self.audio_summary_result.setStyleSheet("color: #fbbf24;" if missing else "")

    def _license_tick(self):
        status = self._licensing.status()
        if not status.allowed:
            # No valid license: stop every background job (they stay resumable).
            self._jobs.cancel_all()
            self._error = WorkflowError("license." + status.kind)
            self._show_error()
        self._refresh_controls()

    def _network_changed(self, *_):
        if self._closing:
            return
        if not network_policy().connected:
            self._licensing.mark_offline()
        elif (
            self._licensing.policy.enabled
            and self._licensing.has_credentials
            and not self._licensing.status().online
        ):
            self._refresh_license()
        if not network_policy().internet_allowed and self._cache_worker is None:
            from video_ai_studio.providers.model_manager import manage_whisper

            def cached(report, cancel):
                result = set()
                for name in ("tiny", "base", "small", "medium", "large-v3"):
                    if cancel.is_set():
                        break
                    if manage_whisper(name, False, report, cancel)["ready"]:
                        result.add(name)
                return result

            self._cache_worker = self._launch("network_cache", 0, cached)
        self._refresh_controls()

    def _check_connection(self):
        monitor = connectivity_monitor()
        if monitor:
            monitor.check()
        if network_policy().connected:
            self._refresh_license()
        self._network_changed()

    def _refresh_license(self):
        if not self._closing and not self._license_worker and self._licensing.policy.enabled:
            self._license_worker = self._launch(
                "license", 0, lambda report, cancel: self._licensing.refresh(cancel)
            )

    def _open_license(self):
        if self._busy or self._license_worker:
            return
        dialog = LicenseDialog(self._licensing, self.text, self)
        dialog.exec()
        if (
            self._licensing.status().allowed
            and self._error
            and self._error.key.startswith("license.")
        ):
            self._error = None
            self._show_error()
        self._license_tick()

    @Slot()
    def _open_audio_options(self) -> None:
        if self._busy:
            return
        self.preview.player.pause()
        language = self.target_selector.currentData()
        sample = ""
        if self._result and self.pages.currentWidget() is self.result_page:
            language = (
                self._result.options.target_language
                if self._result.options.mode == "translate"
                else self._result.source_language
            )
            row = max(0, self.editor.currentRow())
            item = self.editor.item(row, 3)
            sample = item.text()[:500] if item else ""
        dialog = AudioOptionsDialog(
            self._pipeline.root,
            self._audio_options,
            language,
            sample,
            self.text,
            self._pipeline.speech,
            self,
        )
        if dialog.exec() and dialog.saved:
            self._audio_options = dialog.saved
            self._refresh_audio_summary()

    @Slot()
    def _cancel_job(self) -> None:
        if self._jobs.is_active(self._view_job):
            self._jobs.cancel(self._view_job)
            self._set_message("status.cancelling")
            self._refresh_controls()

    @Slot()
    def _new_video(self) -> None:
        if self._closing:
            return
        self._persist_draft()
        self.preview.shutdown()
        # Detach from the viewed job; if it is still running it continues in the background.
        self._view_job = None
        self._busy = False
        self._result = None
        self._error = None
        self._log = []
        self.progress_log.clear()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.editor.setRowCount(0)
        if self.source_input.text():
            self.source_input.clear()
        else:
            self._source_changed("")
        self.source_input.setFocus()
        self._refresh_controls()

    @Slot()
    def _open_folder(self) -> None:
        if self._result:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._result.output_dir)))

    @Slot()
    def _open_video(self) -> None:
        if self._result:
            path = self._result.export_path or self._result.video_path
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    @Slot()
    def _open_publish(self) -> None:
        """Semi-automatic posting: the user uploads and presses Post on the platform."""
        if self._busy:
            return
        PublishDialog(self._result, self.text, self).exec()

    @Slot(int)
    def _change_language(self, index: int) -> None:
        language = self.language_selector.itemData(index)
        if language not in LANGUAGES:
            return
        self.language = language
        self._retranslate_ui()
        if self._tasks_dialog is not None:
            self._tasks_dialog.retranslate()
        if self._tray is not None:
            for action, key in self._tray_actions:
                action.setText(self.text(key))
        self._settings.setValue("ui/language", language)
        self._settings.sync()
        if self._settings.status() != QSettings.Status.NoError:
            self.statusBar().showMessage(self.text("status.language_save_error"))

    @staticmethod
    def _valid_source(value: str) -> bool:
        if valid_video_url(value):
            return True
        value = value.strip()
        if not value or "://" in value:
            return False
        return Path(value).suffix.lower() in {
            ".mp4",
            ".mkv",
            ".mov",
            ".avi",
            ".webm",
            ".m4v",
            ".wmv",
            ".ts",
            ".mpeg",
            ".mpg",
        }

    @Slot()
    def _choose_file(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            self.text("workflow.file"),
            "",
            "Video (*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.wmv *.ts *.mpeg *.mpg);;All files (*)",
        )
        if filename:
            self.source_input.setText(filename)

    @Slot()
    def _refresh_models(self) -> None:
        discover = getattr(self._pipeline.translator, "models", None)
        if self._busy or self._models_worker or self._closing or discover is None:
            return
        try:
            settings = load_settings(self._pipeline.root)
        except WorkflowError as exc:
            self._model_error = exc
            self._refresh_ai_status()
            return
        self._models_worker = self._launch(
            "models", 0, lambda report, cancel: discover(settings, cancel)
        )
        self._refresh_controls()

    def _refresh_ai_status(self) -> None:
        if self._model_error:
            self.ai_status_label.setText(
                self.text(self._model_error.key, **self._model_error.params)
            )
        elif self._model_count is not None:
            self.ai_status_label.setText(self.text("options.models_ready", count=self._model_count))
        else:
            self.ai_status_label.setText(self.text("options.models_hint"))

    @Slot()
    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._pipeline.root, self._defaults, self.text, self)
        if dialog.exec() and dialog.saved:
            self._defaults = dialog.saved
            self.model_selector.setCurrentText(dialog.saved.whisper_model)
            self.ollama_selector.setCurrentText(dialog.saved.ollama_model)
            self._refresh_models()

    @Slot()
    def _open_history(self) -> None:
        # Available while jobs run: opening one shows its live progress.
        if self._closing or self._history_worker:
            return
        try:
            output = load_settings(self._pipeline.root).output_dir
        except WorkflowError as exc:
            self._error = exc
            self._show_error()
            return
        self._persist_draft()
        self._history_worker = self._launch("history", 0, lambda report, cancel: list_jobs(output))
        self._refresh_controls()

    def _open_job(self, directory: Path) -> None:
        self._persist_draft()
        directory = Path(directory)
        if self._jobs.is_active(directory.name):
            # Running or queued in the background: follow its live progress.
            self._show_job(directory.name)
            return
        try:
            result = load_job(directory)
        except WorkflowError as exc:
            self._error = exc
            self._show_error()
            return
        self._error = None
        self._show_error()
        self._view_job = directory.name
        self._busy = False
        self._info = result.info
        self.source_input.blockSignals(True)
        self.source_input.setText(result.info.url)
        self.source_input.blockSignals(False)
        self._probe_timer.stop()
        self._probe_token += 1
        self._probe_pending = False
        if self._probe_worker:
            self._probe_worker.cancel.set()
        self.mode_selector.setCurrentIndex(self.mode_selector.findData(result.options.mode))
        self.target_selector.setCurrentIndex(
            self.target_selector.findData(result.options.target_language)
        )
        self.model_selector.setCurrentText(result.options.whisper_model)
        self.quality_selector.setCurrentIndex(
            self.quality_selector.findData(result.options.quality)
        )
        self.ollama_selector.setCurrentText(
            result.options.ollama_model or self._defaults.ollama_model
        )
        self.embed_checkbox.setChecked(result.options.embed_subtitles)
        self.subtitle_style_selector.setCurrentIndex(
            self.subtitle_style_selector.findData(result.options.subtitle_style)
        )
        self._states = {step: "waiting" for step in STEPS}
        self._states.update(source="done", options="done")
        self._refresh_info()
        self._pipeline.last_job_dir = directory
        if result.status == "completed":
            self._result = result
            self._states = {step: "done" for step in STEPS}
            if result.options.mode == "download":
                self._states.update(transcribe="skipped", translate="skipped", subtitles="skipped")
            elif result.options.mode == "transcribe":
                self._states["translate"] = "skipped"
            self._populate_editor()
            self._restore_draft()
            self._set_message(
                "status.completed" if result.segments else "status.download_completed"
            )
            self._refresh_steps()
            self._select_step("complete")
        else:
            self._result = None
            stage = result.stage if result.stage in STEPS else "options"
            self._states[stage] = "error"
            self._current_stage = stage
            self._refresh_steps()
            self._select_step(stage)
            self._set_message("status.can_resume")
        self._refresh_controls()

    @Slot()
    def _retry_job(self) -> None:
        if self._busy:
            return
        if self._resumable_view():
            # Paused, failed or interrupted job: continue from its checkpoints.
            if self._jobs.resume(self._view_job):
                self._show_job(self._view_job)
            return
        if self._pipeline.last_job_dir is None:
            return
        self._resume_dir = self._pipeline.last_job_dir
        self._start_job()

    def _resumable_view(self) -> bool:
        entry = self._jobs.entry(self._view_job)
        return bool(
            entry and entry.kind == "run" and entry.status in {"paused", "failed", "cancelled"}
        )

    def _editor_segments(self) -> list[Segment]:
        if not self.editor.rowCount():
            raise WorkflowError("error.empty_editor")
        segments = []
        for row in range(self.editor.rowCount()):
            try:
                item = Segment(
                    int(self.editor.item(row, 0).data(Qt.ItemDataRole.UserRole)),
                    float(self.editor.item(row, 0).text().replace(",", ".")),
                    float(self.editor.item(row, 1).text().replace(",", ".")),
                    self.editor.item(row, 2).text(),
                    self.editor.item(row, 3).text(),
                )
                item.validate(row + 1)
                segments.append(item)
            except (ValueError, TypeError, AttributeError, WorkflowError):
                self.editor.setCurrentCell(row, 0)
                raise WorkflowError("error.segment", row=row + 1)
        return segments

    @Slot()
    def _editor_changed(self) -> None:
        if self._populating or not self._result or self._busy:
            return
        self._dirty = True
        self._draft_timer.start()
        try:
            self.preview.set_segments(self._editor_segments())
        except WorkflowError:
            pass

    def _draft_path(self, result: JobResult) -> Path:
        return self._pipeline.root / "cache" / "drafts" / f"{result.output_dir.name}.json"

    @Slot()
    def _persist_draft(self) -> None:
        if not self._result or not self._dirty:
            return
        self._draft_timer.stop()
        path = self._draft_path(self._result)
        rows = []
        for row in range(self.editor.rowCount()):
            rows.append(
                {
                    "id": self.editor.item(row, 0).data(Qt.ItemDataRole.UserRole),
                    "values": [self.editor.item(row, column).text() for column in range(4)],
                }
            )
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_json(
                path,
                {
                    "job_dir": str(self._result.output_dir.resolve()),
                    "revision": str(self._result.json_path),
                    "rows": rows,
                },
            )
        except OSError as exc:
            self._error = WorkflowError("error.draft", detail=str(exc))
            self._show_error()

    def _restore_draft(self) -> None:
        path = self._draft_path(self._result)
        if not path.is_file():
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["job_dir"] != str(self._result.output_dir.resolve()) or data["revision"] != str(
                self._result.json_path
            ):
                return
            if not isinstance(data["rows"], list) or any(
                len(row["values"]) != 4
                or not all(isinstance(value, str) for value in row["values"])
                for row in data["rows"]
            ):
                return
            self.editor.blockSignals(True)
            self.editor.setRowCount(len(data["rows"]))
            for row, item in enumerate(data["rows"]):
                for column, value in enumerate(item["values"]):
                    cell = QTableWidgetItem(value)
                    if column == 0:
                        cell.setData(Qt.ItemDataRole.UserRole, item["id"])
                    if column == 2:
                        cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.editor.setItem(row, column, cell)
            self._dirty = True
        except (OSError, ValueError, TypeError, KeyError):
            return
        finally:
            self.editor.blockSignals(False)

    @Slot()
    def _add_row(self) -> None:
        if not self._result or self._busy:
            return
        row = (
            self.editor.currentRow() + 1
            if self.editor.currentRow() >= 0
            else self.editor.rowCount()
        )
        identifiers = [
            self.editor.item(index, 0).data(Qt.ItemDataRole.UserRole)
            for index in range(self.editor.rowCount())
        ]
        identifier = max(identifiers, default=0) + 1
        try:
            start = float(self.editor.item(row - 1, 1).text().replace(",", ".")) if row else 0
        except (ValueError, AttributeError):
            start = 0
        self.editor.blockSignals(True)
        self.editor.insertRow(row)
        for column, value in enumerate((f"{start:.3f}", f"{start + 2:.3f}", "", "")):
            cell = QTableWidgetItem(value)
            if column == 0:
                cell.setData(Qt.ItemDataRole.UserRole, identifier)
            if column == 2:
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.editor.setItem(row, column, cell)
        self.editor.blockSignals(False)
        self.editor.setCurrentCell(row, 3)
        self._editor_changed()

    @Slot()
    def _remove_rows(self) -> None:
        for row in sorted({index.row() for index in self.editor.selectedIndexes()}, reverse=True):
            self.editor.removeRow(row)
        self._editor_changed()

    @Slot(int, int)
    def _seek_caption(self, row: int, column: int) -> None:
        if column not in {0, 1}:
            return
        try:
            self.preview.seek_to(float(self.editor.item(row, 0).text().replace(",", ".")))
        except (ValueError, AttributeError):
            pass

    @Slot()
    def _export_srt(self) -> None:
        from video_ai_studio.media.subtitles import render_srt

        try:
            content = render_srt(self._editor_segments())
        except WorkflowError as exc:
            self._error = exc
            self._show_error()
            return
        filename, _ = QFileDialog.getSaveFileName(
            self, self.text("editor.export_srt"), "subtitles.srt", "SubRip (*.srt)"
        )
        if filename:
            try:
                Path(filename).write_text(content, encoding="utf-8")
            except OSError as exc:
                self._error = WorkflowError("error.draft", detail=str(exc))
                self._show_error()

    # ----- background jobs ------------------------------------------------------------
    def _show_job(self, job_id: str) -> None:
        """Make `job_id` the job on screen and draw its stored progress."""
        entry = self._jobs.entry(job_id)
        if entry is None:
            return
        self._view_job = job_id
        self._busy = entry.active
        self._log = []
        self.progress_log.clear()
        if entry.info is not None:
            self._info = entry.info
            self.source_input.blockSignals(True)
            self.source_input.setText(entry.info.url)
            self.source_input.blockSignals(False)
            self._refresh_info()
        if entry.status == "completed" and isinstance(entry.result, JobResult):
            self._finish_view(entry)
            self._restore_draft()
        else:
            self._render_job(entry)
            if entry.error is not None and not entry.active:
                self._error = entry.error
                self._show_error()
        self._refresh_controls()

    def _render_job(self, entry: JobEntry) -> None:
        self._states = dict(entry.states)
        self._current_stage = entry.stage
        self._refresh_steps()
        if entry.active:
            self._select_step(entry.stage)
        if entry.status == "queued":
            self._message = ("queue.waiting", {"position": self._jobs.position(entry.job_id)})
        else:
            self._message = entry.message
        self._show_message()
        # Append only what is new; rebuild when a progress line was rewritten in place.
        if self._log == entry.log[: len(self._log)]:
            for key, params in entry.log[len(self._log) :]:
                self.progress_log.appendPlainText(self.text(key, **params))
            self._log = list(entry.log)
        else:
            self._log = list(entry.log)
            self._render_log()
        if entry.active and entry.percent is None:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(entry.percent or 0)

    def _finish_view(self, entry: JobEntry) -> None:
        """Show a finished job's result, as the single-job window used to."""
        self._result = entry.result
        self._states = dict(entry.states)
        self._log = list(entry.log)
        self._render_log()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self._populate_editor()
        self._message = entry.message
        self._show_message()
        self._refresh_steps()
        self._select_step("complete")

    @Slot(str)
    def _on_job_progress(self, job_id: str) -> None:
        if job_id == self._view_job and not self._closing:
            entry = self._jobs.entry(job_id)
            if entry is not None and entry.active:
                self._render_job(entry)

    @Slot(str)
    def _on_job_finished(self, job_id: str) -> None:
        entry = self._jobs.entry(job_id)
        if job_id == self._view_job and entry is not None and not self._closing:
            self._busy = False
            if entry.status == "completed":
                # The export now contains the edits: the unsaved draft is obsolete.
                self._draft_timer.stop()
                self._dirty = False
                if isinstance(entry.result, JobResult):
                    self._draft_path(entry.result).unlink(missing_ok=True)
                self._finish_view(entry)
            else:
                self._render_job(entry)
                self._error = entry.error
                self._show_error()
            self._refresh_controls()
        if entry is not None and not self._closing:
            # The viewed job already shows its result; still tell a user who is away
            # (window in the tray or minimized) about every finished job.
            self._notify_finished(entry, status_bar=job_id != self._view_job)
        if self._closing and not self._tasks and not self._jobs.any_threads():
            self.close()

    def _notify_finished(self, entry: JobEntry, status_bar: bool = True) -> None:
        key = {
            "completed": "queue.notify_done",
            "paused": "queue.notify_paused",
            "cancelled": "queue.notify_paused",
        }.get(entry.status, "queue.notify_failed")
        message = self.text(key, title=entry.title)
        if status_bar:
            self.statusBar().showMessage(message, 8000)
        if self._tray is not None and (self.isHidden() or self.isMinimized()):
            self._tray.showMessage(APP_NAME, message, application_icon(), 8000)

    def _refresh_tasks_button(self) -> None:
        count = self._jobs.active_count()
        paused = sum(entry.status == "paused" for entry in self._jobs.entries.values())
        label = self.text("queue.button", count=count) if count else self.text("queue.title")
        if paused and not count:
            label = self.text("queue.button_paused", count=paused)
        self.tasks_button.setText(label)
        if self._tray is not None:
            self._tray.setToolTip(f"{APP_NAME} • {label}")

    @Slot()
    def _on_jobs_changed(self) -> None:
        entry = self._jobs.entry(self._view_job)
        if entry is not None and entry.status == "queued" and not self._closing:
            self._render_job(entry)
        self._refresh_controls()

    @Slot()
    def _open_tasks(self) -> None:
        if self._tasks_dialog is None:
            self._tasks_dialog = TasksDialog(self._jobs, self.text, self)
            self._tasks_dialog.view_requested.connect(self._view_from_tasks)
        self._tasks_dialog.refresh()
        self._tasks_dialog.show()
        self._tasks_dialog.raise_()
        self._tasks_dialog.activateWindow()

    @Slot(str)
    def _view_from_tasks(self, job_id: str) -> None:
        entry = self._jobs.entry(job_id)
        if entry is None:
            return
        self._persist_draft()
        if entry.active or entry.status == "completed":
            self._show_job(job_id)
        else:
            self._open_job(entry.directory)
        self.showNormal()
        self.raise_()

    def _ensure_tray(self) -> bool:
        if self._tray is not None:
            return True
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return False
        self._tray = QSystemTrayIcon(application_icon(), self)
        menu = QMenu(self)
        self._tray_actions = [
            (menu.addAction(self.text("tray.open"), self._restore_from_tray), "tray.open"),
            (menu.addAction(self.text("queue.title"), self._open_tasks), "queue.title"),
        ]
        menu.addSeparator()
        self._tray_actions.append(
            (menu.addAction(self.text("tray.quit"), self._quit_from_tray), "tray.quit")
        )
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(
            lambda reason: (
                self._restore_from_tray()
                if reason == QSystemTrayIcon.ActivationReason.Trigger
                else None
            )
        )
        self._on_jobs_changed()
        self._tray.show()
        return True

    def _minimize_to_tray(self) -> None:
        if self._ensure_tray():
            # Closing another window (e.g. Tasks) must not quit while jobs run in the tray.
            QApplication.setQuitOnLastWindowClosed(False)
            self.hide()
            self._tray.showMessage(APP_NAME, self.text("tray.running"), application_icon(), 6000)
        else:
            self.showMinimized()

    @Slot()
    def _restore_from_tray(self) -> None:
        QApplication.setQuitOnLastWindowClosed(True)
        self.showNormal()
        self.raise_()
        self.activateWindow()

    @Slot()
    def _quit_from_tray(self) -> None:
        self._restore_from_tray()
        self.close()

    def paintEvent(self, event) -> None:
        # Paint bg.png on the window itself so it also sits behind the status bar.
        self._background.paint(self)
        super().paintEvent(event)

    def closeEvent(self, event) -> None:
        if not self._closing and self._ask_on_close and self._jobs.any_active():
            choice = ask_close_choice(
                self,
                self.text,
                self._jobs.active_count(),
                QSystemTrayIcon.isSystemTrayAvailable(),
            )
            if choice == "minimize":
                event.ignore()
                self._minimize_to_tray()
                return
            if choice != "quit":
                event.ignore()
                return
        self._license_timer.stop()
        self._license_poll.stop()
        self._persist_draft()
        self.preview.shutdown()
        if self._jobs.any_active() or self._jobs.any_threads():
            # Quit: stop jobs but keep unfinished runs listed for the next launch.
            self._jobs.shutdown()
        if self._tasks or self._jobs.any_threads():
            self._closing = True
            self._probe_timer.stop()
            for worker, _, _ in self._tasks.values():
                worker.cancel.set()
            self._set_message("status.cancelling")
            self._refresh_controls()
            event.ignore()
            return
        if self._tasks_dialog is not None:
            self._tasks_dialog.close()
        if self._tray is not None:
            self._tray.hide()
        event.accept()
        if self._quitting is False and self._tray is not None:
            # Hidden-to-tray sessions have no other window keeping the app alive.
            self._quitting = True
            app = QApplication.instance()
            if app is not None:
                app.quit()
