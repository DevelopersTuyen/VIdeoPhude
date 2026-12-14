"""Select a completed video directly, with an optional local file picker."""

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.storage.completed_videos import completed_videos
from video_ai_studio.storage.config import load_settings
from video_ai_studio.ui.content_task import ContentTaskDialog


class VideoLibraryDialog(ContentTaskDialog):
    def __init__(self, root, text, parent=None):
        super().__init__(parent)
        self.root, self.text = root, text
        self.video = None
        self._selection_ready = False
        self.idle.connect(self.finish_selection)
        self._rows, self._shown = [], []
        self.resize(900, 520)
        self.setMinimumSize(650, 400)
        layout = QVBoxLayout(self)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.textChanged.connect(self.filter_rows)
        row.addWidget(self.search, 1)
        self.reload = QPushButton()
        self.reload.clicked.connect(self.load)
        row.addWidget(self.reload)
        layout.addLayout(row)
        self.table = QTableWidget(0, 3)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 155)
        self.table.setColumnWidth(2, 190)
        self.table.itemSelectionChanged.connect(self.refresh)
        self.table.cellDoubleClicked.connect(lambda *_: self.select_video())
        layout.addWidget(self.table, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.browse = QPushButton()
        self.browse.clicked.connect(self.choose_file)
        row.addWidget(self.browse)
        row.addStretch()
        self.select = QPushButton()
        self.select.clicked.connect(self.select_video)
        row.addWidget(self.select)
        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.reject)
        row.addWidget(self.close_button)
        layout.addLayout(row)
        for button in (self.reload, self.browse, self.select, self.close_button):
            button.setAutoDefault(False)
        self.retranslate()
        self._load_timer = QTimer(self)
        self._load_timer.setSingleShot(True)
        self._load_timer.timeout.connect(self.load)
        self._load_timer.start(0)

    def load(self):
        self.run_task(
            lambda report, cancel: completed_videos(load_settings(self.root).output_dir, cancel),
            self.loaded,
        )

    def loaded(self, rows):
        self._rows = rows
        self.filter_rows()

    def filter_rows(self, *_):
        if not hasattr(self, "table"):
            return
        query = self.search.text().strip().casefold()
        selected = self.selected()
        self._shown = [
            row
            for row in self._rows
            if query in (row["title"] + " " + row["video"].name).casefold()
        ]
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._shown))
        current = 0
        for index, row in enumerate(self._shown):
            for column, value in enumerate((row["title"], row["date"], row["video"].name)):
                item = QTableWidgetItem(value)
                item.setToolTip(str(row["video"]))
                self.table.setItem(index, column, item)
            if row["video"] == selected:
                current = index
        if self._shown:
            self.table.setCurrentCell(current, 0)
        self.table.blockSignals(False)
        self.refresh()

    def selected(self):
        index = self.table.currentRow()
        return self._shown[index]["video"] if 0 <= index < len(self._shown) else None

    def select_video(self):
        path = self.selected()
        if self.busy or path is None:
            return

        def check(report, cancel):
            check_cancel(cancel)
            try:
                available = path.is_file() and path.stat().st_size > 0
            except OSError:
                available = False
            if not available:
                raise WorkflowError("video_library.missing")
            return path

        self.run_task(check, self.use_video)

    def use_video(self, video):
        self.video = video
        # ContentTaskDialog is still unwinding the worker; wait for idle before accept.
        self._selection_ready = True

    def finish_selection(self):
        if self._selection_ready and not self._pending_close:
            self.accept()

    def choose_file(self):
        if self.busy:
            return
        self._load_timer.stop()
        path, _ = QFileDialog.getOpenFileName(
            self, self.text("social.choose_video"), "", "Video (*.mp4 *.mov *.mkv *.webm)"
        )
        if path:
            self.video = Path(path)
            self.accept()
        elif not self._rows:
            self._load_timer.start(0)

    def refresh(self, *_):
        if not hasattr(self, "close_button"):
            return
        free = not self.busy and not self._pending_close
        self.table.setEnabled(free)
        self.search.setEnabled(free)
        self.reload.setEnabled(free)
        self.browse.setEnabled(free)
        self.select.setEnabled(free and self.selected() is not None)
        if self._task_error:
            message = self.text(self._task_error.key, **self._task_error.params)
        elif self.busy:
            message = self.text("video_library.loading")
        elif not self._shown:
            message = self.text("video_library.empty")
        else:
            message = (
                self.text("video_library.count", count=len(self._shown))
                + "\n"
                + str(self.selected() or "")
            )
        self.status.setText(message)

    def retranslate(self):
        self.setWindowTitle(self.text("video_library.title"))
        self.hint.setText(self.text("video_library.hint"))
        self.search.setPlaceholderText(self.text("video_library.search"))
        self.reload.setText(self.text("video_library.reload"))
        self.browse.setText(self.text("video_library.browse"))
        self.select.setText(self.text("video_library.select"))
        self.close_button.setText(self.text("publish.close"))
        self.table.setHorizontalHeaderLabels(
            [
                self.text(key)
                for key in ("history.video", "video_library.date", "video_library.file")
            ]
        )
        self.refresh()

    def reject(self):
        self._load_timer.stop()
        super().reject()
