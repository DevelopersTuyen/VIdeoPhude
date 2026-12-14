"""Rows for planned translation models: info, cache check and explicit download.

The rows only start actions through the AI Settings panel, which owns the single
background worker, progress bar and Stop button. Models stay unselectable for translation.
"""

from collections.abc import Callable

from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QToolButton,
    QVBoxLayout,
)

from video_ai_studio.providers.translation_catalog import (
    CATALOG,
    CatalogModel,
    cache_folder,
    catalog_model,
    check_catalog_model,
    download_catalog_model,
    gigabytes,
)

STATE_COLORS = {None: "#fbbf24", False: "#fbbf24", True: "#6ee7b7"}


def confirm_download(parent, title: str, body: str) -> bool:
    answer = QMessageBox.question(
        parent,
        title,
        body,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return answer == QMessageBox.StandardButton.Yes


class CatalogModelsBox(QGroupBox):
    def __init__(self, text: Callable[..., str], start: Callable[[str], None], parent=None):
        super().__init__(text("ai.upcoming_title"), parent)
        self.setObjectName("upcomingTranslationModels")
        self.text = text
        self._start = start
        self.actions: dict[str, QPushButton] = {}
        self.states: dict[str, bool | None] = {}
        self.status_labels: dict[str, QLabel] = {}
        self.info_buttons: dict[str, QToolButton] = {}
        self.info_box: QMessageBox | None = None
        layout = QVBoxLayout(self)
        note = QLabel(text("ai.upcoming_note"))
        self.note = note
        note.setWordWrap(True)
        layout.addWidget(note)
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        for row, item in enumerate(CATALOG):
            grid.addWidget(QLabel(item.name), row, 0)
            status = QLabel()
            status.setWordWrap(True)
            self.status_labels[item.key] = status
            grid.addWidget(status, row, 1)
            info = QToolButton()
            info.setText("i")
            info.setToolTip(text(f"ai.catalog.{item.key}"))
            info.setAccessibleName(text("ai.catalog_info_title", model=item.name))
            info.clicked.connect(lambda checked=False, key=item.key: self.show_info(key))
            self.info_buttons[item.key] = info
            grid.addWidget(info, row, 2)
            for column, (kind, label) in enumerate(
                (("catalog_check", "ai.catalog_check"), ("catalog_pull", "ai.catalog_pull")),
                start=3,
            ):
                button = QPushButton(text(label))
                action = f"{kind}:{item.key}"
                button.setToolTip(
                    text("ai.catalog_size", size=gigabytes(item.size))
                    if kind == "catalog_pull"
                    else ""
                )
                button.clicked.connect(lambda checked=False, action=action: self.request(action))
                self.actions[action] = button
                grid.addWidget(button, row, column)
            self.set_state(item.key, None)
        layout.addLayout(grid)

    def retranslate(self):
        self.setTitle(self.text("ai.upcoming_title"))
        self.note.setText(self.text("ai.upcoming_note"))
        for key, ready in self.states.items():
            self.set_state(key, ready)
            item = catalog_model(key)
            self.info_buttons[key].setToolTip(self.text(f"ai.catalog.{key}"))
            self.info_buttons[key].setAccessibleName(
                self.text("ai.catalog_info_title", model=item.name)
            )
        for action, button in self.actions.items():
            kind, key = action.split(":", 1)
            button.setText(
                self.text("ai.catalog_pull" if kind == "catalog_pull" else "ai.catalog_check")
            )
            if kind == "catalog_pull":
                button.setToolTip(
                    self.text("ai.catalog_size", size=gigabytes(catalog_model(key).size))
                )

    def set_state(self, key: str, ready: bool | None) -> None:
        self.states[key] = ready
        name = {None: "ai.upcoming_status", True: "ai.catalog_state_ready"}.get(
            ready, "ai.catalog_state_missing"
        )
        label = self.status_labels[key]
        label.setText(self.text(name))
        label.setStyleSheet(f"color: {STATE_COLORS[ready]};")

    def _license(self, item: CatalogModel) -> str:
        allowed = "ai.catalog_commercial_ok" if item.commercial else "ai.catalog_commercial_no"
        return f"{item.license} — {self.text(allowed)}"

    def info_text(self, key: str) -> str:
        item = catalog_model(key)
        return self.text(
            "ai.catalog_info",
            about=self.text(f"ai.catalog.{key}"),
            runtime=item.runtime,
            license=self._license(item),
            repo=item.repo,
            revision=item.revision[:12],
            upstream=item.upstream,
            size=gigabytes(item.size),
            folder=str(cache_folder()),
        )

    def show_info(self, key: str) -> QMessageBox:
        item = catalog_model(key)
        if self.info_box is not None:
            self.info_box.close()
        self.info_box = QMessageBox(
            QMessageBox.Icon.Information,
            self.text("ai.catalog_info_title", model=item.name),
            self.info_text(key),
            QMessageBox.StandardButton.Ok,
            self,
        )
        self.info_box.open()
        return self.info_box

    def request(self, action: str) -> None:
        kind, _, key = action.partition(":")
        item = catalog_model(key)
        if kind == "catalog_pull" and not confirm_download(
            self,
            self.text("ai.catalog_confirm_title", model=item.name),
            self.text(
                "ai.catalog_confirm",
                size=gigabytes(item.size),
                repo=item.repo,
                license=self._license(item),
            ),
        ):
            return
        self._start(action)

    @staticmethod
    def task(action: str) -> Callable:
        kind, _, key = action.partition(":")
        if kind == "catalog_pull":
            return lambda report, cancel: download_catalog_model(key, report, cancel)
        return lambda report, cancel: check_catalog_model(key)

    def finished(self, action: str, result: dict) -> str:
        """Update the row and return the status message key for the panel."""
        key = action.partition(":")[2]
        self.set_state(key, bool(result["ready"]))
        return "ai.catalog_ready" if result["ready"] else "ai.catalog_missing"
