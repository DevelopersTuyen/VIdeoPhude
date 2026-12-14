"""Assign subtitle lines to named voice profiles without sending any text online."""

from dataclasses import replace
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from video_ai_studio.domain.workflow import SpeakerVoice, WorkflowError
from video_ai_studio.ui.background import BrandedDialog


class SpeakersDialog(BrandedDialog):
    def __init__(self, audio, segments, text, parent=None):
        super().__init__(parent)
        self.audio, self.segments, self.text = audio, list(segments), text
        self.saved_audio = None
        self.assignments = {}
        self._loading = True
        self.resize(820, min(700, self.screen().availableGeometry().height() - 60))
        layout = QVBoxLayout(self)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.profiles = QTableWidget(0, 5)
        self.profiles.setMaximumHeight(205)
        self.profiles.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.profiles)
        row = QHBoxLayout()
        self.add = QPushButton()
        self.remove = QPushButton()
        self.add.clicked.connect(lambda: self._add_profile())
        self.remove.clicked.connect(self._remove)
        row.addWidget(self.add)
        row.addWidget(self.remove)
        row.addStretch()
        layout.addLayout(row)
        self.lines = QTableWidget(len(segments), 3)
        self.lines.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.lines.setColumnWidth(2, 180)
        layout.addWidget(self.lines, 1)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setStyleSheet("color: #fca5a5;")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        self.apply = buttons.addButton("", QDialogButtonBox.ButtonRole.AcceptRole)
        self.cancel = buttons.addButton("", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        profiles = audio.speakers or (
            SpeakerVoice("male", text("speakers.default_male"), "male"),
            SpeakerVoice("female", text("speakers.default_female"), "female"),
        )
        for profile in profiles:
            self._add_profile(profile)
        for row, cue in enumerate(segments):
            self.lines.setRowHeight(row, 40)
            for column, value in enumerate((f"{cue.start:.3f}–{cue.end:.3f}", cue.text)):
                item = QTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.lines.setItem(row, column, item)
            selector = QComboBox()
            selector.setProperty("speakerId", cue.speaker)
            self.lines.setCellWidget(row, 2, selector)
        self.profiles.cellChanged.connect(lambda *_: self._refresh_choices())
        self._loading = False
        self.retranslate()

    def _add_profile(self, profile=None):
        if self.profiles.rowCount() >= 32:
            return
        row = self.profiles.rowCount()
        profile = profile or SpeakerVoice(uuid4().hex, self.text("speakers.new", number=row + 1))
        self.profiles.insertRow(row)
        self.profiles.setRowHeight(row, 40)
        name = QTableWidgetItem(profile.name)
        name.setData(Qt.ItemDataRole.UserRole, profile.id)
        self.profiles.setItem(row, 0, name)
        gender = QComboBox()
        for value in ("female", "male"):
            gender.addItem(self.text("voice." + value), value)
        gender.setCurrentIndex(gender.findData(profile.gender))
        self.profiles.setCellWidget(row, 1, gender)
        for column, value, minimum, maximum in (
            (2, profile.rate, -50, 50),
            (3, profile.pitch, -20, 20),
            (4, profile.pause_ms, 0, 1000),
        ):
            spin = QSpinBox()
            spin.setRange(minimum, maximum)
            spin.setValue(value)
            self.profiles.setCellWidget(row, column, spin)
        if not self._loading:
            self._refresh_choices()

    def _remove(self):
        row = self.profiles.currentRow()
        if row >= 0:
            self.profiles.removeRow(row)
            self._refresh_choices()

    def _refresh_choices(self):
        if self._loading:
            return
        names = [
            (
                self.profiles.item(row, 0).data(Qt.ItemDataRole.UserRole),
                self.profiles.item(row, 0).text(),
            )
            for row in range(self.profiles.rowCount())
            if self.profiles.item(row, 0)
        ]
        for row in range(self.lines.rowCount()):
            selector = self.lines.cellWidget(row, 2)
            identifier = (
                selector.currentData() if selector.count() else selector.property("speakerId")
            )
            selector.clear()
            selector.addItem(self.text("speakers.default"), "")
            for key, name in names:
                selector.addItem(name, key)
            selector.setCurrentIndex(max(0, selector.findData(identifier)))

    def retranslate(self):
        self.setWindowTitle(self.text("speakers.title"))
        self.hint.setText(self.text("speakers.hint"))
        self.profiles.setHorizontalHeaderLabels(
            [self.text("speakers." + key) for key in ("name", "gender", "rate", "pitch", "pause")]
        )
        self.lines.setHorizontalHeaderLabels(
            [self.text("speakers." + key) for key in ("time", "text", "speaker")]
        )
        self.add.setText(self.text("speakers.add"))
        self.remove.setText(self.text("speakers.remove"))
        self.apply.setText(self.text("voice.apply"))
        self.cancel.setText(self.text("settings.cancel"))
        for row in range(self.profiles.rowCount()):
            selector = self.profiles.cellWidget(row, 1)
            for index in range(selector.count()):
                selector.setItemText(index, self.text("voice." + selector.itemData(index)))
        self._refresh_choices()

    def _save(self):
        try:
            profiles = tuple(
                SpeakerVoice(
                    self.profiles.item(row, 0).data(Qt.ItemDataRole.UserRole),
                    self.profiles.item(row, 0).text().strip(),
                    self.profiles.cellWidget(row, 1).currentData(),
                    *(self.profiles.cellWidget(row, column).value() for column in (2, 3, 4)),
                )
                for row in range(self.profiles.rowCount())
            )
            if len({profile.name.casefold() for profile in profiles}) != len(profiles):
                raise WorkflowError("speakers.names")
            saved = replace(self.audio, speakers=profiles)
            saved.validate()
        except WorkflowError as error:
            self.error.setText(self.text(error.key))
            return
        self.saved_audio = saved
        self.assignments = {
            cue.id: self.lines.cellWidget(row, 2).currentData()
            for row, cue in enumerate(self.segments)
        }
        self.accept()
