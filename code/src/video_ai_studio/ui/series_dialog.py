"""Edit a local reusable series bible; no model or network calls."""

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.creative_templates import ANIMATION_TEMPLATES
from video_ai_studio.domain.series import SeriesCharacter, SeriesProfile
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.ui.background import BrandedDialog


class SeriesDialog(BrandedDialog):
    def __init__(self, profile, store, text, parent=None):
        super().__init__(parent)
        self.profile, self.store, self.text = profile or SeriesProfile(), store, text
        self.saved = None
        self._error = None
        self.bindings, self.fields = [], {}
        self.resize(760, 690)
        layout = QVBoxLayout(self)
        self.hint = self.label("series.editor_hint")
        layout.addWidget(self.hint)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        body = QWidget()
        form = QFormLayout(body)
        self.name = QLineEdit(self.profile.name)
        self.name.setMaxLength(100)
        self.style = QPlainTextEdit(self.profile.style)
        self.style.setMaximumHeight(100)
        self.rules = QPlainTextEdit(self.profile.rules)
        self.rules.setMaximumHeight(140)
        self.seconds = QSpinBox()
        self.seconds.setRange(15, 180)
        self.seconds.setValue(self.profile.seconds)
        self.seconds.setSuffix(" s")
        self.template = QComboBox()
        for template in ANIMATION_TEMPLATES:
            self.template.addItem("", template.id)
        self.template.setCurrentIndex(self.template.findData(self.profile.template))
        self.language = QComboBox()
        for code in ("vi", "en", "zh"):
            self.language.addItem("", code)
        self.language.setCurrentIndex(self.language.findData(self.profile.language))
        for key, field in (
            ("name", self.name),
            ("style", self.style),
            ("rules", self.rules),
            ("seconds", self.seconds),
            ("template", self.template),
            ("language", self.language),
        ):
            form.addRow(self.label("series." + key), field)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        self.tabs.addTab(scroll, "")
        for character in self.profile.characters:
            body = QWidget()
            form = QFormLayout(body)
            entries = {}
            for key, maximum in (
                ("name", 80),
                ("appearance", 400),
                ("personality", 400),
                ("voice_style", 240),
                ("laugh", 80),
                ("catchphrase", 200),
            ):
                entry = QLineEdit(getattr(character, key))
                entry.setMaxLength(maximum)
                entries[key] = entry
                form.addRow(self.label("series.character." + key), entry)
            self.fields[character.actor] = entries
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(body)
            self.tabs.addTab(scroll, "")
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.save, self.close = QPushButton(), QPushButton()
        self.save.clicked.connect(self._save)
        self.close.clicked.connect(self.reject)
        row.addWidget(self.save)
        row.addWidget(self.close)
        layout.addLayout(row)
        self.retranslate()
        for fields in self.fields.values():
            fields["name"].textChanged.connect(self._tab_names)

    def label(self, key):
        label = QLabel()
        label.setWordWrap(True)
        self.bindings.append((label, key))
        return label

    def _save(self):
        template = next(t for t in ANIMATION_TEMPLATES if t.id == self.template.currentData())
        profile = replace(
            self.profile,
            name=self.name.text().strip(),
            style=self.style.toPlainText(),
            rules=self.rules.toPlainText(),
            seconds=self.seconds.value(),
            mode=template.mode,
            template=template.id,
            language=self.language.currentData(),
            characters=tuple(
                SeriesCharacter(
                    actor=actor, **{key: field.text().strip() for key, field in fields.items()}
                )
                for actor, fields in self.fields.items()
            ),
        )
        try:
            self.store.save(profile)
            self.saved = profile
            self.accept()
        except (OSError, ValueError, WorkflowError) as error:
            self._error = (
                error if isinstance(error, WorkflowError) else WorkflowError("series.save_failed")
            )
            self.status.setText(self.text(self._error.key, **self._error.params))

    def _tab_names(self, *_):
        for i, (actor, fields) in enumerate(self.fields.items(), 1):
            self.tabs.setTabText(i, fields["name"].text() or self.text("animation.actor." + actor))

    def retranslate(self):
        self.setWindowTitle(self.text("series.editor"))
        for label, key in self.bindings:
            label.setText(self.text(key))
        self.tabs.setTabText(0, self.text("series.overview"))
        self._tab_names()
        for i in range(self.template.count()):
            self.template.setItemText(i, self.text("template." + self.template.itemData(i)))
        for i in range(self.language.count()):
            self.language.setItemText(i, self.text("target." + self.language.itemData(i)))
        self.save.setText(self.text("series.save"))
        self.close.setText(self.text("publish.close"))
        if self._error:
            self.status.setText(self.text(self._error.key, **self._error.params))
