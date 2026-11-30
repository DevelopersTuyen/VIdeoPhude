"""Task list: live status of background jobs, drag and drop priority, close choice."""

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from video_ai_studio.branding import APP_NAME
from video_ai_studio.ui.job_manager import JobEntry, JobManager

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


class TasksDialog(QDialog):
    view_requested = Signal(str)

    def __init__(self, manager: JobManager, text: Callable[..., str], parent=None):
        super().__init__(parent)
        self.manager, self.text = manager, text
        self.setWindowTitle(APP_NAME + " • " + text("queue.title"))
        self.setMinimumSize(640, 420)
        self.setModal(False)
        layout = QVBoxLayout(self)
        hint = QLabel(text("queue.hint"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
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
        manager.changed.connect(self.refresh)
        manager.progress.connect(self._update_one)
        self._labels = [
            (hint, "queue.hint"),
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
        self.refresh()

    def retranslate(self) -> None:
        """Language changed: update texts in place, keeping selection and order."""
        self.setWindowTitle(APP_NAME + " • " + self.text("queue.title"))
        for widget, key in self._labels:
            widget.setText(self.text(key))
        self.refresh()

    # ----- drawing -------------------------------------------------------------------
    def _describe(self, index: int, entry: JobEntry) -> str:
        status = self.text(f"queue.status.{entry.status}")
        parts = [status]
        if entry.status == "queued":
            parts.append(self.text("queue.position", position=self.manager.position(entry.job_id)))
        elif entry.status in {"running", "paused", "failed"}:
            parts.append(self.text(f"step.{entry.stage}"))
            stage_running = entry.states.get(entry.stage) == "running"
            if entry.status == "running" and stage_running and entry.percent is not None:
                parts.append(f"{entry.percent}%")
        if entry.kind == "edit":
            parts.append(self.text("queue.kind_edit"))
        if entry.restored and entry.status == "paused":
            parts.append(self.text("queue.from_last_session"))
        return f"{index}. {entry.title}\n" + " • ".join(parts)

    def _style(self, item: QListWidgetItem, entry: JobEntry) -> None:
        item.setForeground(QBrush(QColor(STATUS_COLORS.get(entry.status, "#e5edf7"))))

    def refresh(self) -> None:
        selected = self.selected()
        self.list.blockSignals(True)
        self.list.clear()
        for index, entry in enumerate(self.manager.ordered(), 1):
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
    def selected(self) -> str | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item and item.isSelected() else None

    def _refresh_buttons(self) -> None:
        entry = self.manager.entry(self.selected())
        self.view_button.setEnabled(entry is not None)
        self.pause_button.setEnabled(bool(entry and entry.active and not entry.stop_requested))
        self.resume_button.setEnabled(
            bool(
                entry and entry.kind == "run" and entry.status in {"paused", "failed", "cancelled"}
            )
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
        order = [
            self.list.item(row).data(Qt.ItemDataRole.UserRole) for row in range(self.list.count())
        ]
        if order != self.manager.order:
            self.manager.reorder(order)
