"""Semi-automatic posting: prepare caption/hashtags, then open the folder and upload page.

The user uploads the video and presses Post/Schedule on the platform themselves.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from video_ai_studio.branding import APP_NAME
from video_ai_studio.domain.workflow import JobResult
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.publishing import (
    PLATFORM_URLS,
    PLATFORMS,
    PostDraft,
    normalize_hashtags,
    post_video,
    save_draft,
    suggest_draft,
)
from video_ai_studio.ui.connectivity import connectivity_monitor
from video_ai_studio.ui.network_status import NetworkStatus


class PublishDialog(QDialog):
    def __init__(
        self,
        result: JobResult | None,
        text: Callable[..., str],
        parent=None,
        open_url: Callable[[QUrl], object] | None = None,
    ) -> None:
        super().__init__(parent)
        self._result = result
        self._text = text
        self._open_url = open_url or QDesktopServices.openUrl
        self._video = post_video(result)
        self.setWindowTitle(APP_NAME + " • " + text("publish.dialog_title"))
        self.setMinimumWidth(640)

        self._drafts: dict[str, PostDraft] = {}
        self._current = ""

        layout = QVBoxLayout(self)
        # Opening the upload page needs a connection; copying and the folder work offline.
        self.network_status = NetworkStatus(
            text, self, require_license=False, hide_when_online=True
        )
        layout.addWidget(self.network_status)
        hint = QLabel(text("publish.hint"))
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        layout.addWidget(hint)

        form = QFormLayout()
        self.platform_selector = QComboBox()
        for platform in PLATFORMS:
            self.platform_selector.addItem(text(f"publish.platform.{platform}"), platform)
        form.addRow(text("publish.platform"), self.platform_selector)
        self.platform_note = QLabel()
        self.platform_note.setWordWrap(True)
        form.addRow("", self.platform_note)
        self.video_label = QLabel(str(self._video) if self._video else text("publish.no_video"))
        self.video_label.setWordWrap(True)
        self.video_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow(text("publish.video"), self.video_label)
        self.caption_input = QPlainTextEdit()
        self.caption_input.setMinimumHeight(120)
        form.addRow(text("publish.caption"), self.caption_input)
        self.hashtag_input = QLineEdit()
        self.hashtag_input.setPlaceholderText(text("publish.hashtags_placeholder"))
        form.addRow(text("publish.hashtags"), self.hashtag_input)
        self.count_label = QLabel()
        self.count_label.setObjectName("muted")
        form.addRow("", self.count_label)
        layout.addLayout(form)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status_label)

        buttons = QHBoxLayout()
        self.copy_button = QPushButton(text("publish.copy"))
        self.folder_button = QPushButton(text("publish.open_folder"))
        self.open_button = QPushButton(text("publish.open_page"))
        self.open_button.setDefault(True)
        close_button = QPushButton(text("publish.close"))
        for button in (self.copy_button, self.folder_button, self.open_button):
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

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

    def _refresh_network(self, *_) -> None:
        online = self.network_status.refresh() == "online"
        self.open_button.setEnabled(self._video is not None and online)
        self.open_button.setToolTip("" if online else self._text("network.short_offline"))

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

    def _refresh_count(self) -> None:
        self.count_label.setText(self._text("publish.count", count=len(self.draft().text())))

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
