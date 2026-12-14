"""Prepare captions, post manually, or open the connected-account publishing queue."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.branding import APP_NAME
from video_ai_studio.domain.workflow import JobResult
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.content import (
    ContentAssistant,
    posting_segments,
    read_proposal,
    transcript_text,
)
from video_ai_studio.services.publishing import (
    PLATFORM_HOME_URLS,
    PLATFORM_URLS,
    PLATFORMS,
    PostDraft,
    normalize_hashtags,
    post_video,
    save_draft,
    suggest_draft,
)
from video_ai_studio.storage.config import load_settings
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.content_task import ContentTaskDialog
from video_ai_studio.ui.network_status import NetworkStatus
from video_ai_studio.ui.theme import literal_ampersands


class PublishDialog(ContentTaskDialog):
    def __init__(
        self,
        result: JobResult | None,
        text: Callable[..., str],
        parent=None,
        open_url: Callable[[QUrl], object] | None = None,
        *,
        root: Path | None = None,
        gate=None,
        authorize=None,
        discover=None,
        publisher=None,
    ) -> None:
        super().__init__(parent, gate=gate, authorize=authorize)
        self.root = root
        self.discover = discover
        self.publisher = publisher
        self._social_dialog = None
        self._proposal = None
        self._generation_context = None
        self._labels = []
        self._result = result
        self._text = text
        self._open_url = open_url or QDesktopServices.openUrl
        self._video = post_video(result)
        self.setWindowTitle(APP_NAME + " • " + text("publish.dialog_title"))
        self.setMinimumWidth(640)

        self._drafts: dict[str, PostDraft] = {}
        self._current = ""

        # Three jobs, three tabs: compose a manual post, ask AI for content ideas, or hand the
        # video to the automatic OpenClaw posting queue. Status and Close stay below the tabs.
        outer = QVBoxLayout(self)
        top = QHBoxLayout()
        hint = QLabel(text("publish.hint"))
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        self._labels.append((hint.setText, "publish.hint"))
        top.addWidget(hint, 1)
        # Opening the upload page needs a connection; copying and the folder work offline.
        self.network_status = NetworkStatus(
            text, self, require_license=False, hide_when_online=True
        )
        top.addWidget(self.network_status)
        outer.addLayout(top)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        outer.addWidget(self.tabs, 1)

        def role(button, variant):
            button.setProperty("variant", variant)
            button.setProperty("compact", True)
            return button

        # --- Tab 1: compose and post manually ------------------------------------------
        manual = QWidget()
        layout = QVBoxLayout(manual)
        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.platform_selector = QComboBox()
        for platform in PLATFORMS:
            self.platform_selector.addItem(text(f"publish.platform.{platform}"), platform)
        platform_row = QWidget()
        platform_layout = QHBoxLayout(platform_row)
        platform_layout.setContentsMargins(0, 0, 0, 0)
        platform_layout.addWidget(self.platform_selector, 1)
        self.open_platform_button = role(QPushButton(text("publish.open_platform")), "secondary")
        self.open_platform_button.clicked.connect(self._open_platform)
        self._labels.append((self.open_platform_button.setText, "publish.open_platform"))
        platform_layout.addWidget(self.open_platform_button)
        form.addRow(text("publish.platform"), platform_row)
        self._labels.append((form.labelForField(platform_row).setText, "publish.platform"))
        self.platform_note = QLabel()
        self.platform_note.setObjectName("muted")
        self.platform_note.setWordWrap(True)
        form.addRow("", self.platform_note)
        self.video_label = QLabel(str(self._video) if self._video else text("publish.no_video"))
        self.video_label.setWordWrap(True)
        self.video_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow(text("publish.video"), self.video_label)
        self._labels.append((form.labelForField(self.video_label).setText, "publish.video"))
        self.caption_input = QPlainTextEdit()
        self.caption_input.setMinimumHeight(140)
        form.addRow(text("publish.caption"), self.caption_input)
        self._labels.append((form.labelForField(self.caption_input).setText, "publish.caption"))
        self.hashtag_input = QLineEdit()
        self.hashtag_input.setPlaceholderText(text("publish.hashtags_placeholder"))
        form.addRow(text("publish.hashtags"), self.hashtag_input)
        self._labels.append((form.labelForField(self.hashtag_input).setText, "publish.hashtags"))
        self.count_label = QLabel()
        self.count_label.setObjectName("muted")
        form.addRow("", self.count_label)
        layout.addLayout(form, 1)
        self.copy_button = role(QPushButton(text("publish.copy")), "secondary")
        self.folder_button = role(QPushButton(text("publish.open_folder")), "secondary")
        self.open_button = role(QPushButton(text("publish.open_page")), "primary")
        self.open_button.setDefault(True)
        self.save_button = role(QPushButton(text("content.save_post")), "secondary")
        manual_actions = QHBoxLayout()
        manual_actions.addWidget(self.open_button)
        manual_actions.addWidget(self.copy_button)
        manual_actions.addWidget(self.folder_button)
        manual_actions.addStretch()
        manual_actions.addWidget(self.save_button)
        layout.addLayout(manual_actions)
        for button, key in (
            (self.copy_button, "publish.copy"),
            (self.folder_button, "publish.open_folder"),
            (self.open_button, "publish.open_page"),
            (self.save_button, "content.save_post"),
        ):
            self._labels.append((button.setText, key))
        self.save_button.clicked.connect(self._save_post)
        self.tabs.addTab(manual, "")

        # --- Tab 2: AI content ideas ----------------------------------------------------
        ideas = QWidget()
        ideas_layout = QVBoxLayout(ideas)
        self.ai_hint = QLabel(text("content.local_hint"))
        self.ai_hint.setObjectName("muted")
        self.ai_hint.setWordWrap(True)
        self._labels.append((self.ai_hint.setText, "content.local_hint"))
        ideas_layout.addWidget(self.ai_hint)
        ai_form = QFormLayout()
        ai_form.setVerticalSpacing(10)
        self.output_language = QComboBox()
        for code in ("vi", "en", "zh"):
            self.output_language.addItem(text("target." + code), code)
        if result:
            self.output_language.setCurrentIndex(
                max(0, self.output_language.findData(result.options.target_language))
            )
        self.audience_input = QLineEdit()
        self.audience_input.setMaxLength(300)
        self.variants = QComboBox()
        self.variants.currentIndexChanged.connect(self._preview_variant)
        self.ai_preview = QPlainTextEdit()
        self.ai_preview.setReadOnly(True)
        self.ai_preview.setMinimumHeight(140)
        for key, widget in (
            ("content.language", self.output_language),
            ("content.audience", self.audience_input),
        ):
            ai_form.addRow(text(key), widget)
            self._labels.append((ai_form.labelForField(widget).setText, key))
        ideas_layout.addLayout(ai_form)
        self.generate_button = role(QPushButton(text("content.generate")), "primary")
        self.stop_button = role(QPushButton(text("workflow.cancel")), "secondary")
        self.research_button = role(QPushButton(text("content.find_related")), "secondary")
        ask_row = QHBoxLayout()
        ask_row.addWidget(self.generate_button)
        ask_row.addWidget(self.stop_button)
        ask_row.addStretch()
        ask_row.addWidget(self.research_button)
        ideas_layout.addLayout(ask_row)
        self.ai_progress = QProgressBar()
        self.ai_progress.setRange(0, 100)
        ideas_layout.addWidget(self.ai_progress)
        variant_form = QFormLayout()
        variant_form.addRow(text("content.variants"), self.variants)
        self._labels.append((variant_form.labelForField(self.variants).setText, "content.variants"))
        ideas_layout.addLayout(variant_form)
        ideas_layout.addWidget(self.ai_preview, 1)
        self.apply_button = role(QPushButton(text("content.apply")), "primary")
        self.transcript_button = role(QPushButton(text("content.transcript")), "secondary")
        use_row = QHBoxLayout()
        use_row.addWidget(self.apply_button)
        use_row.addStretch()
        use_row.addWidget(self.transcript_button)
        ideas_layout.addLayout(use_row)
        for button, key, action in (
            (self.generate_button, "content.generate", self._generate),
            (self.apply_button, "content.apply", self._apply_variant),
            (self.research_button, "content.find_related", self._find_related),
            (self.stop_button, "workflow.cancel", self.stop_task),
            (self.transcript_button, "content.transcript", self._save_transcript),
        ):
            self._labels.append((button.setText, key))
            button.clicked.connect(action)
        self.tabs.addTab(ideas, "")

        # --- Tab 3: automatic posting through OpenClaw --------------------------------
        automatic = QWidget()
        automatic_layout = QVBoxLayout(automatic)
        auto_hint = QLabel(text("publish.auto_hint"))
        auto_hint.setWordWrap(True)
        self._labels.append((auto_hint.setText, "publish.auto_hint"))
        automatic_layout.addWidget(auto_hint)
        self.automatic_button = role(QPushButton(text("social.title")), "primary")
        self.automatic_button.setEnabled(publisher is not None)
        self.automatic_button.clicked.connect(self._open_automatic)
        self._labels.append((self.automatic_button.setText, "social.title"))
        automatic_layout.addWidget(self.automatic_button, alignment=Qt.AlignmentFlag.AlignLeft)
        automatic_layout.addStretch()
        self.tabs.addTab(automatic, "")
        self._tab_keys = ("publish.tab.manual", "publish.tab.ai", "publish.tab.auto")
        for index, key in enumerate(self._tab_keys):
            self.tabs.setTabText(index, text(key))
            self._labels.append((lambda value, i=index: self.tabs.setTabText(i, value), key))

        # --- Below the tabs: shared status and Close ------------------------------------
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        outer.addWidget(self.status_label)
        buttons = QHBoxLayout()
        close_button = role(QPushButton(text("publish.close")), "ghost")
        self._labels.append((close_button.setText, "publish.close"))
        buttons.addStretch()
        buttons.addWidget(close_button)
        outer.addLayout(buttons)

        self.platform_selector.currentIndexChanged.connect(self._load_platform)
        self.caption_input.textChanged.connect(self._refresh_count)
        self.hashtag_input.textChanged.connect(self._refresh_count)
        self.copy_button.clicked.connect(self._copy)
        self.folder_button.clicked.connect(self._open_folder)
        self.open_button.clicked.connect(self._open_page)
        close_button.clicked.connect(self.reject)

        ready = self._video is not None
        for widget in (self.copy_button, self.folder_button):
            widget.setEnabled(ready)
        self._load_platform()
        self.network_status.recheck.connect(self._refresh_network)
        monitor = connectivity_monitor()
        if monitor:
            monitor.changed.connect(self._refresh_network)
        self._refresh_network()
        self.resize(820, 680)
        self._load_saved_proposal()
        self.output_language.currentIndexChanged.connect(self._load_saved_proposal)
        self.audience_input.editingFinished.connect(self._load_saved_proposal)
        literal_ampersands(self)

    def _refresh_network(self, *_) -> None:
        online = self.network_status.refresh() == "online"
        self.open_platform_button.setEnabled(online)
        self.open_platform_button.setToolTip("" if online else self._text("network.short_offline"))
        self.open_button.setEnabled(self._video is not None and online)
        self.open_button.setToolTip("" if online else self._text("network.short_offline"))
        self.refresh()

    def platform(self) -> str:
        return self.platform_selector.currentData()

    def draft(self) -> PostDraft:
        return PostDraft(
            self.platform(),
            self.caption_input.toPlainText().strip(),
            normalize_hashtags(self.hashtag_input.text()),
        )

    def _load_platform(self) -> None:
        # Keep unsaved edits per platform while the dialog is open.
        if self._current:
            self._drafts[self._current] = replace(self.draft(), platform=self._current)
        platform = self.platform()
        self._current = platform
        self.platform_note.setText(self._text(f"publish.note.{platform}"))
        if self._result is not None:
            draft = self._drafts.get(platform) or suggest_draft(self._result, platform)
            self.caption_input.setPlainText(draft.caption)
            self.hashtag_input.setText(" ".join(draft.hashtags))
        self.status_label.clear()
        self._refresh_count()
        if hasattr(self, "output_language"):
            self._load_saved_proposal()

    def _context(self):
        return (
            self.platform(),
            self.output_language.currentData(),
            self.audience_input.text().strip(),
        )

    def _load_saved_proposal(self):
        self._proposal = read_proposal(self._result, *self._context()) if self._result else None
        self._show_proposal()

    def _show_proposal(self):
        self.variants.blockSignals(True)
        self.variants.clear()
        if self._proposal:
            for i, variant in enumerate(self._proposal["variants"]):
                self.variants.addItem(f"{i + 1}. {variant['title']}")
        self.variants.blockSignals(False)
        self._preview_variant()
        self.refresh()

    def _preview_variant(self, *_):
        if not self._proposal or self.variants.currentIndex() < 0:
            self.ai_preview.clear()
            return
        item = self._proposal["variants"][self.variants.currentIndex()]
        self.ai_preview.setPlainText(
            self._proposal["summary"]
            + "\n\n"
            + item["title"]
            + "\n"
            + item["caption"]
            + "\n\n"
            + self._text("content.hook")
            + ": "
            + item["hook"]
            + "\n"
            + self._text("content.cta")
            + ": "
            + item["cta"]
            + "\n"
            + " ".join(item["hashtags"])
        )

    def _generate(self):
        if not self.root or not self._result or self.busy:
            return
        try:
            settings = load_settings(self.root)
        except Exception as exc:
            self._task_error = exc
            self.refresh()
            return
        context = self._context()
        self._generation_context = context
        self.run_task(
            lambda report, cancel: ContentAssistant(settings).propose(
                self._result, *context, report, cancel
            ),
            self._generated,
            ai=True,
        )

    def _generated(self, data):
        if self._context() == self._generation_context:
            self._proposal = data
            self._show_proposal()

    def _apply_variant(self):
        if self._proposal and self.variants.currentIndex() >= 0:
            item = self._proposal["variants"][self.variants.currentIndex()]
            self.caption_input.setPlainText(
                item["title"] + "\n\n" + item["caption"] + "\n" + item["cta"]
            )
            self.hashtag_input.setText(" ".join(item["hashtags"]))
            self.tabs.setCurrentIndex(0)  # show the post that now uses the idea

    def _find_related(self):
        if self.discover:
            topic = (
                " ".join(self._proposal["topics"][:3])
                if self._proposal
                else (
                    self._result.info.title
                    if self._result
                    else self.caption_input.toPlainText()[:150]
                )
            )
            self.discover(topic)

    def _save_post(self):
        if self._result:
            try:
                path = save_draft(self._result.output_dir, self.draft())
                self.status_label.setText(self._text("content.saved", path=str(path)))
            except OSError as exc:
                self.status_label.setText(self._text("publish.save_error", error=str(exc)))

    def _save_transcript(self):
        if not self._result or not self._result.segments or self.busy:
            return
        result = self._result

        def task(report, cancel):
            folder = result.output_dir / "publish"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / "subtitles-transcript.txt"
            path.write_text(transcript_text(posting_segments(result)), encoding="utf8")
            return path

        self.run_task(
            task,
            lambda path: self.status_label.setText(self._text("content.saved", path=str(path))),
        )

    def refresh(self):
        if not hasattr(self, "generate_button"):
            return
        free = not self.busy and not self._pending_close
        self.generate_button.setEnabled(
            free and bool(self.root and self._result and self._result.segments)
        )
        self.apply_button.setEnabled(free and self._proposal is not None)
        self.research_button.setEnabled(
            free and self.discover is not None and network_policy().internet_allowed
        )
        self.save_button.setEnabled(free and self._result is not None)
        self.stop_button.setEnabled(self.busy)
        self.transcript_button.setEnabled(free and bool(self._result and self._result.segments))
        for widget in (
            self.platform_selector,
            self.output_language,
            self.audience_input,
            self.variants,
        ):
            widget.setEnabled(free)
        self.ai_progress.setVisible(self.busy)
        if self._task_error:
            self.status_label.setText(self._text(self._task_error.key, **self._task_error.params))
        elif self._progress_event:
            event = self._progress_event
            self.status_label.setText(self._text(event.message, **event.params))
            self.ai_progress.setRange(0, 0 if event.percent is None else 100)
            if event.percent is not None:
                self.ai_progress.setValue(event.percent)

    def retranslate(self):
        if self._social_dialog is not None:
            self._social_dialog.retranslate()
        self.setWindowTitle(APP_NAME + " • " + self._text("publish.dialog_title"))
        for setter, key in self._labels:
            setter(self._text(key))
        for i in range(self.platform_selector.count()):
            self.platform_selector.setItemText(
                i, self._text("publish.platform." + self.platform_selector.itemData(i))
            )
        for i in range(self.output_language.count()):
            self.output_language.setItemText(
                i, self._text("target." + self.output_language.itemData(i))
            )
        self.platform_note.setText(self._text("publish.note." + self.platform()))
        self.hashtag_input.setPlaceholderText(self._text("publish.hashtags_placeholder"))
        self.network_status.refresh()
        self._preview_variant()
        self._refresh_count()
        self.refresh()
        literal_ampersands(self)

    def _refresh_count(self) -> None:
        self.count_label.setText(self._text("publish.count", count=len(self.draft().text())))

    def _open_automatic(self):
        if self.publisher is None or self.busy:
            return
        from video_ai_studio.ui.social_dialog import SocialDialog

        dialog = SocialDialog(
            self.publisher, self._text, self, video=self._video, draft=self.draft()
        )
        self._social_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._social_dialog = None
            dialog.deleteLater()

    def reject(self):
        if self._social_dialog is not None:
            self._social_dialog.reject()
        super().reject()

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.draft().text())
        self.status_label.setText(self._text("publish.copied"))

    def _open_folder(self) -> None:
        if self._video is not None:
            self._open_url(QUrl.fromLocalFile(str(self._video.parent)))

    def _open_page(self) -> None:
        if self._video is None or self._result is None:
            return
        if not network_policy().connected:
            self._refresh_network()
            self.status_label.setText(self._text("network.short_offline"))
            return
        draft = self.draft()
        QGuiApplication.clipboard().setText(draft.text())
        try:
            saved: Path | None = save_draft(self._result.output_dir, draft)
        except OSError as exc:
            saved = None
            self.status_label.setText(self._text("publish.save_error", error=str(exc)))
        self._open_folder()
        self._open_url(QUrl(PLATFORM_URLS[draft.platform]))
        if saved is not None:
            self.status_label.setText(self._text("publish.opened", file=str(saved)))

    def _open_platform(self) -> None:
        if not network_policy().connected:
            self._refresh_network()
            self.status_label.setText(self._text("network.short_offline"))
            return
        self._open_url(QUrl(PLATFORM_HOME_URLS[self.platform()]))
        self.status_label.setText(self._text("publish.platform_opened"))
