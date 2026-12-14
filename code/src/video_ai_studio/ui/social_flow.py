"""Per-destination publishing milestones; no provider calls or work timers."""

from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QGroupBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from video_ai_studio.domain.social_flow import (
    FLOW_STEPS,
    active_flow,
    displayed_flow,
    error_flow,
    flow_elapsed,
)
from video_ai_studio.services.progress import format_duration


class SocialFlowPanel(QGroupBox):
    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.text = text
        layout = QVBoxLayout(self)
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setWordWrap(True)
        layout.addWidget(self.heading)
        self.table = QTableWidget(len(FLOW_STEPS), 3)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.verticalHeader().setDefaultSectionSize(24)
        self.table.setFixedHeight(228)
        layout.addWidget(self.table)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.TextFormat.PlainText)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

    def render(self, post, now, *, total=0, blocker=None):
        t = self.text
        self.setTitle(t("social.flow.title"))
        self.table.setHorizontalHeaderLabels(
            [t("social.flow.step"), t("social.state"), t("social.flow.elapsed")]
        )
        self.heading.setText(
            t("social.platform." + post.platform)
            + " · "
            + post.account_name
            + (
                " · " + t("social.flow.destination_index", index=post.batch_index, total=total)
                if post.batch_id and total
                else ""
            )
            if post
            else t("social.flow.select")
        )
        steps = deepcopy(post.flow_steps) if post else {}
        failed = (
            error_flow(post.error)
            if post and post.state in {"failed", "paused", "uncertain"}
            else None
        )
        if failed and not displayed_flow(steps):
            row = steps.setdefault(
                failed, {"state": "pending", "started": 0, "elapsed": 0, "warnings": 0}
            )
            row.update(state="error" if post.state == "failed" else post.state, started=0)
        for index, key in enumerate(FLOW_STEPS):
            row = steps.get(key, {"state": "pending", "elapsed": 0, "warnings": 0})
            state = row["state"]
            label_key = (
                f"social.flow.{post.platform}.{key}"
                if post and key in {"account", "upload", "content"}
                else "social.flow." + key
            )
            state_label = t("social.flow.state." + state)
            if row.get("warnings"):
                state_label += " · " + t("social.flow.warnings", count=row["warnings"])
            elapsed = flow_elapsed(row, now)
            values = (
                f"{index + 1:02d}  " + t(label_key),
                state_label,
                format_duration(elapsed) if elapsed else "—",
            )
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(
                    t("social.flow.confirmed_hint") if state == "confirmed" else state_label
                )
                item.setForeground(
                    QColor(
                        "#ff8795"
                        if state in {"error", "uncertain"} or row.get("warnings")
                        else "#51efac"
                        if state in {"done", "confirmed"}
                        else "#4bdbff"
                        if key == active_flow(steps)
                        else "#aabbd0"
                    )
                )
                self.table.setItem(index, col, item)
        self.hint.setText(
            t(
                "social.flow.waiting_for"
                if blocker.state in {"queued", "uploading", "committing", "processing"}
                else "social.flow.blocked",
                name=blocker.account_name,
            )
            if blocker
            else t("social.flow.legacy")
            if post and not steps
            else t("social.flow.hint")
        )
