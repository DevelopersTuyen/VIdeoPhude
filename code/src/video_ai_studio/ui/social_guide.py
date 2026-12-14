"""Offline instructions for browser publishing through the customer's OpenClaw."""

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
)

from video_ai_studio.branding import APP_NAME
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.background import BrandedDialog

GUIDE_LINKS = {
    "https://docs.openclaw.ai/install",
    "https://docs.openclaw.ai/start/getting-started",
    "https://docs.openclaw.ai/cli/agent",
    "https://docs.openclaw.ai/tools/browser-login",
}


class SocialGuideDialog(BrandedDialog):
    def __init__(self, root, text, parent=None, *, open_url=None):
        super().__init__(parent)
        self.root, self.text = Path(root), text
        self._open_url = open_url or QDesktopServices.openUrl
        self._status_key = ""
        self.resize(860, 720)
        self.setMinimumSize(650, 480)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.pages = []
        for _ in range(2):
            browser = QTextBrowser()
            browser.document().setDefaultStyleSheet(
                "body {font-family: 'Segoe UI'; font-size: 10pt;} "
                "h2 {color: #56e5ff;} h3 {color: #d9e8fa;} "
                "a {color: #38bdf8;} code {color: #e2e8f0;}"
            )
            browser.setOpenLinks(False)
            browser.setOpenExternalLinks(False)
            browser.anchorClicked.connect(self._open_link)
            self.tabs.addTab(browser, "")
            self.pages.append(browser)
        layout.addWidget(self.tabs)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.reject)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)
        self.retranslate()

    def _open_link(self, url):
        try:
            network_policy().require_connection()
            if url.toString() not in GUIDE_LINKS:
                raise WorkflowError("social.endpoint_error")
            if self._open_url(QUrl(url)) is False:
                raise WorkflowError("social.browser_error")
            self._status_key = "publish.platform_opened"
        except WorkflowError as error:
            self._status_key = error.key
        self.status.setText(self.text(self._status_key))

    def retranslate(self):
        self.setWindowTitle(APP_NAME + " · " + self.text("social.guide.title"))
        for index, section in enumerate(("customer", "openclaw")):
            self.tabs.setTabText(index, self.text("social.guide.tab." + section))
            browser = self.pages[index]
            position = browser.verticalScrollBar().value()
            browser.setHtml(self.text("social.guide.body." + section))
            browser.verticalScrollBar().setValue(position)
        self.close_button.setText(self.text("publish.close"))
        self.status.setText(self.text(self._status_key) if self._status_key else "")
