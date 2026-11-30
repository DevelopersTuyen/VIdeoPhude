"""Compact Internet indicator: a coloured dot, plus a short message only when something is wrong.

Green with no text when online. Amber while checking or while online features wait for
license validation. Red with a request to check the connection when offline. Clicking the
indicator asks the connectivity monitor to check again (replaces the old "Check" button).
"""

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.connectivity import connectivity_monitor

COLORS = {"online": "#22c55e", "checking": "#f59e0b", "license": "#f59e0b", "offline": "#ef4444"}
SHORT = {"license": "network.short_license", "offline": "network.short_offline"}
DETAIL = {
    "online": "network.online",
    "checking": "network.checking",
    "license": "network.license_check",
    "offline": "network.offline",
}


def network_state(require_license: bool = True) -> str:
    policy = network_policy()
    if policy.connected:
        return "online" if not require_license or policy.internet_allowed else "license"
    return "checking" if policy.mode == "unknown" else "offline"


class NetworkStatus(QWidget):
    recheck = Signal()

    def __init__(
        self,
        text: Callable[..., str],
        parent=None,
        require_license: bool = True,
        hide_when_online: bool = False,
    ):
        super().__init__(parent)
        self.text = text
        self.require_license = require_license
        self.hide_when_online = hide_when_online
        self.state = ""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 0, 0)
        layout.setSpacing(8)
        self.dot = QLabel()
        self.dot.setObjectName("networkDot")
        self.dot.setFixedSize(12, 12)
        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        # Left-aligned so the lone green dot sits right after the brand, not mid-header.
        layout.addWidget(self.dot, 0, left)
        self.message = QLabel()
        self.message.setObjectName("networkMessage")
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setWordWrap(True)
        layout.addWidget(self.message, 1, Qt.AlignmentFlag.AlignVCenter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh()

    def refresh(self) -> str:
        state = network_state(self.require_license)
        self.state = state
        color = COLORS[state]
        self.dot.setStyleSheet(f"background: {color}; border-radius: 6px;")
        short = SHORT.get(state)
        self.message.setText(self.text(short) if short else "")
        self.message.setStyleSheet(f"color: {color};")
        self.message.setVisible(bool(short))
        detail = self.text(DETAIL[state])
        if state != "online":
            detail += "\n" + self.text("network.click_recheck")
        self.setToolTip(detail)
        self.dot.setAccessibleName(detail)
        if self.hide_when_online:
            # Only toggle when asked: showing a parentless widget would open a window.
            self.setHidden(state == "online")
        return state

    def mousePressEvent(self, event) -> None:
        monitor = connectivity_monitor()
        if monitor:
            monitor.check()
        self.recheck.emit()
        super().mousePressEvent(event)
