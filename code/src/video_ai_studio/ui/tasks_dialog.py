"""Task list: live status of background jobs, drag and drop priority, close choice."""

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from video_ai_studio.branding import APP_NAME
from video_ai_studio.domain.flow import Material
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.services.publishing import post_video
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.flow_menu import FlowButton
from video_ai_studio.ui.job_manager import JobEntry, JobManager, created_datetime
from video_ai_studio.ui.progress_text import step_details

STATUS_COLORS = {
    "running": "#7dd3fc",
    "queued": "#e5edf7",
    "paused": "#fbbf24",
    "completed": "#6ee7b7",
    "failed": "#fca5a5",
    "cancelled": "#a8bbd1",
}


def ask_close_choice(parent, text: Callable[..., str], count: int, tray: bool) -> str:
    """Ask what closing the window should do while jobs run: minimize, quit or cancel."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(APP_NAME)
    box.setText(text("close.title", count=count))
    box.setInformativeText(text("close.body_tray" if tray else "close.body_minimize"))
    minimize = box.addButton(
        text("close.minimize_tray" if tray else "close.minimize"),
        QMessageBox.ButtonRole.AcceptRole,
    )
    quit_button = box.addButton(text("close.quit"), QMessageBox.ButtonRole.DestructiveRole)
    box.addButton(text("close.cancel"), QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(minimize)
    box.exec()
    clicked = box.clickedButton()
    return "minimize" if clicked is minimize else "quit" if clicked is quit_button else "cancel"


class TasksDialog(BrandedDialog):
    view_requested = Signal(str)

    def __init__(
        self,
        manager: JobManager,
        text: Callable[..., str],
        parent=None,
        *,
        flow=None,
        run_flow=None,
    ):
        super().__init__(parent)
        self.manager, self.text = manager, text
        self.setWindowTitle(APP_NAME + " • " + text("queue.title"))
        self.setMinimumSize(640, 420)
        self.setModal(False)
        layout = QVBoxLayout(self)
        hint = QLabel(text("queue.hint"))
        self.hint = hint
        hint.setWordWrap(True)
        layout.addWidget(hint)
        sort_row = QHBoxLayout()
        self.sort_label = QLabel(text("queue.sort"))
        self.sort_selector = QComboBox()
        for mode in ("recent", "priority"):
            self.sort_selector.addItem(text(f"queue.sort_{mode}"), mode)
        self.sort_selector.setAccessibleName(text("queue.sort"))
        sort_row.addWidget(self.sort_label)
        sort_row.addWidget(self.sort_selector)
        sort_row.addStretch()
        layout.addLayout(sort_row)
        self.list = QListWidget()
        self.list.setObjectName("tasksList")
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setWordWrap(True)
        self.list.setSpacing(3)
        layout.addWidget(self.list, 1)
        self.empty = QLabel(text("queue.empty"))
        layout.addWidget(self.empty)
        row = QHBoxLayout()
        self.view_button = QPushButton(text("queue.view"))
        self.pause_button = QPushButton(text("queue.pause"))
        self.resume_button = QPushButton(text("queue.resume"))
        self.top_button = QPushButton(text("queue.move_top"))
        self.remove_button = QPushButton(text("queue.remove"))
        for button in (
            self.view_button,
            self.pause_button,
            self.resume_button,
            self.top_button,
            self.remove_button,
        ):
            row.addWidget(button)
        row.addStretch()
        layout.addLayout(row)
        bottom = QHBoxLayout()
        self.resume_all_button = QPushButton(text("queue.resume_all"))
        self.clear_button = QPushButton(text("queue.clear_finished"))
        close = QPushButton(text("queue.close"))
        bottom.addWidget(self.resume_all_button)
        bottom.addWidget(self.clear_button)
        # Finished videos can go on together, for example the whole batch to the posting queue.
        self.next_button = None
        if flow is not None:
            self.next_button = FlowButton(text, flow, self._next_groups, run_flow)
            self.next_button.setText(text("flow.continue"))
            bottom.addWidget(self.next_button)
        bottom.addStretch()
        bottom.addWidget(close)
        layout.addLayout(bottom)

        self.view_button.clicked.connect(self._view)
        self.pause_button.clicked.connect(lambda: self._act(self.manager.cancel))
        self.resume_button.clicked.connect(lambda: self._act(self.manager.resume))
        self.top_button.clicked.connect(lambda: self._act(lambda job: self.manager.move(job, 0)))
        self.remove_button.clicked.connect(lambda: self._act(self.manager.remove))
        self.resume_all_button.clicked.connect(self.manager.resume_all)
        self.clear_button.clicked.connect(self.manager.clear_finished)
        close.clicked.connect(self.close)
        self.list.itemSelectionChanged.connect(self._refresh_buttons)
        self.list.itemDoubleClicked.connect(lambda item: self._view())
        # Apply the new order after Qt finishes the drop, then redraw from the manager.
        self.list.model().rowsMoved.connect(lambda *args: QTimer.singleShot(0, self._apply_order))
        self.sort_selector.currentIndexChanged.connect(self.refresh)
        manager.changed.connect(self.refresh)
        manager.progress.connect(self._update_one)
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._tick_clocks)
        self._clock_timer.start()
        self._labels = [
            (hint, "queue.hint"),
            (self.sort_label, "queue.sort"),
            (self.empty, "queue.empty"),
            (self.view_button, "queue.view"),
            (self.pause_button, "queue.pause"),
            (self.resume_button, "queue.resume"),
            (self.top_button, "queue.move_top"),
            (self.remove_button, "queue.remove"),
            (self.resume_all_button, "queue.resume_all"),
            (self.clear_button, "queue.clear_finished"),
            (close, "queue.close"),
        ]
        if self.next_button is not None:
            self._labels.append((self.next_button, "flow.continue"))
        self.refresh()

    def retranslate(self) -> None:
        """Language changed: update texts in place, keeping selection and order."""
        self.setWindowTitle(APP_NAME + " • " + self.text("queue.title"))
        for widget, key in self._labels:
            widget.setText(self.text(key))
        self.sort_selector.setAccessibleName(self.text("queue.sort"))
        for index in range(self.sort_selector.count()):
            mode = self.sort_selector.itemData(index)
            self.sort_selector.setItemText(index, self.text(f"queue.sort_{mode}"))
        self.refresh()

    # ----- drawing -------------------------------------------------------------------
    def _tick_clocks(self) -> None:
        if self.isVisible():
            for entry in self.manager.ordered():
                if entry.status == "running":
                    self._update_one(entry.job_id)

    def _describe(self, index: int, entry: JobEntry) -> str:
        status = self.text(f"queue.status.{entry.status}")
        parts = [status]
        if entry.status == "queued":
            parts.append(self.text("queue.position", position=self.manager.position(entry.job_id)))
        elif entry.status in {"running", "paused", "failed"}:
            parts.append(self.text(f"step.{entry.stage}"))
            if entry.percent is not None:
                parts.append(f"{entry.percent}%")
        if entry.kind == "edit":
            parts.append(self.text("queue.kind_edit"))
        if entry.restored and entry.status == "paused":
            parts.append(self.text("queue.from_last_session"))
        details = step_details(
            entry.step_progress.steps[entry.stage],
            entry.states.get(entry.stage, "waiting"),
            entry.step_progress.clock(),
            self.text,
        ).replace("\n", " • ")
        stamp = created_datetime(entry.created_at)
        created = stamp.astimezone().strftime("%d/%m/%Y %H:%M:%S") if stamp else "—"
        return (
            f"{index}. {entry.title}\n"
            + " • ".join(parts)
            + "\n"
            + details
            + "\n"
            + self.text("queue.created", created=created)
        )

    def _style(self, item: QListWidgetItem, entry: JobEntry) -> None:
        item.setForeground(QBrush(QColor(STATUS_COLORS.get(entry.status, "#e5edf7"))))

    def refresh(self) -> None:
        recent = self.sort_selector.currentData() == "recent"
        self.hint.setText(self.text("queue.hint_recent" if recent else "queue.hint"))
        self.list.setDragDropMode(
            QAbstractItemView.DragDropMode.NoDragDrop
            if recent
            else QAbstractItemView.DragDropMode.InternalMove
        )
        selected = self.selected()
        self.list.blockSignals(True)
        self.list.clear()
        entries = self.manager.newest() if recent else self.manager.ordered()
        for index, entry in enumerate(entries, 1):
            item = QListWidgetItem(self._describe(index, entry))
            item.setData(Qt.ItemDataRole.UserRole, entry.job_id)
            self._style(item, entry)
            self.list.addItem(item)
            if entry.job_id == selected:
                item.setSelected(True)
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.empty.setVisible(self.list.count() == 0)
        self.resume_all_button.setEnabled(
            any(entry.status == "paused" for entry in self.manager.entries.values())
        )
        if self.next_button is not None:
            self.next_button.setEnabled(
                any(entry.status == "completed" for entry in self.manager.entries.values())
            )
        self.clear_button.setEnabled(
            any(
                entry.status in {"completed", "cancelled"}
                for entry in self.manager.entries.values()
            )
        )
        self._refresh_buttons()

    def _update_one(self, job_id: str) -> None:
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == job_id:
                entry = self.manager.entry(job_id)
                if entry is not None:
                    item.setText(self._describe(row + 1, entry))
                    self._style(item, entry)
                break
        self._refresh_buttons()

    # ----- actions -------------------------------------------------------------------
    def _next_groups(self):
        def material(entry):
            try:
                video = post_video(entry.result or load_job(entry.directory))
            except (WorkflowError, OSError):
                return None
            return Material("video", str(video), entry.title) if video else None

        # Same order as they were added, so posts go out in that order too.
        ready = [
            (entry.job_id, value)
            for entry in self.manager.ordered()
            if entry.status == "completed" and (value := material(entry))
        ]
        groups = [(self.text("flow.all", count=len(ready)), [m for _, m in ready], ())]
        chosen = next((m for job_id, m in ready if job_id == self.selected()), None)
        if chosen is not None and len(ready) > 1:
            groups.insert(0, (self.text("flow.only", title=chosen.title), [chosen], ()))
        return groups

    def selected(self) -> str | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item and item.isSelected() else None

    def _refresh_buttons(self) -> None:
        entry = self.manager.entry(self.selected())
        self.view_button.setEnabled(entry is not None)
        self.pause_button.setEnabled(bool(entry and entry.active and not entry.stop_requested))
        self.resume_button.setEnabled(
            bool(entry and entry.status in {"paused", "failed", "cancelled"})
        )
        self.top_button.setEnabled(bool(entry and self.manager.order.index(entry.job_id) > 0))
        self.remove_button.setEnabled(entry is not None)

    def _act(self, action) -> None:
        job_id = self.selected()
        if job_id:
            action(job_id)
            self.refresh()

    def _view(self) -> None:
        job_id = self.selected()
        if job_id:
            self.view_requested.emit(job_id)

    def _apply_order(self) -> None:
        if self.sort_selector.currentData() != "priority":
            self.refresh()
            return
        order = [
            self.list.item(row).data(Qt.ItemDataRole.UserRole) for row in range(self.list.count())
        ]
        if order != self.manager.order:
            self.manager.reorder(order)
