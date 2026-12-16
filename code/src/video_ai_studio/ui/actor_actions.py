"""Edit bounded actor actions without exposing generated code or raw JSON."""

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from video_ai_studio.domain.animation import ACTOR_ACTIONS, ActorAction


def action_summary(actions, text, names=None):
    names = names or {}
    return " · ".join(
        names.get(a.actor, text("animation.actor." + a.actor))
        + ": "
        + text("animation.action." + a.action)
        for a in actions
    ) or text("animation.no_actions")


class ActorActionsDialog(QDialog):
    def __init__(self, actions, text, parent=None, *, names=None):
        super().__init__(parent)
        self.text, self.saved = text, None
        self.names = names or {}
        self.rows = {}
        self.resize(540, 260)
        layout = QVBoxLayout(self)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        form = QFormLayout()
        old = {a.actor: a.action for a in actions}
        for actor, allowed in ACTOR_ACTIONS.items():
            enabled = QCheckBox()
            enabled.setChecked(actor in old)
            combo = QComboBox()
            for action in allowed:
                combo.addItem("", action)
            combo.setCurrentIndex(combo.findData(old.get(actor, "idle")))
            combo.setEnabled(enabled.isChecked())
            enabled.toggled.connect(combo.setEnabled)
            form.addRow(enabled, combo)
            self.rows[actor] = (enabled, combo)
        layout.addLayout(form)
        row = QHBoxLayout()
        self.save_button, self.close_button = QPushButton(), QPushButton()
        self.save_button.clicked.connect(self._save)
        self.close_button.clicked.connect(self.reject)
        row.addWidget(self.save_button)
        row.addWidget(self.close_button)
        layout.addLayout(row)
        self.retranslate()

    def _save(self):
        actions = tuple(
            ActorAction(actor, combo.currentData())
            for actor, (enabled, combo) in self.rows.items()
            if enabled.isChecked()
        )
        # At least one explicit pose is required; all three remain visible in the scene.
        self.saved = actions or (ActorAction("duck", "idle"),)
        self.accept()

    def retranslate(self):
        self.setWindowTitle(self.text("animation.edit_actions"))
        self.hint.setText(self.text("animation.actions_hint"))
        self.save_button.setText(self.text("animation.save_actions"))
        self.close_button.setText(self.text("publish.close"))
        for actor, (enabled, combo) in self.rows.items():
            enabled.setText(self.names.get(actor, self.text("animation.actor." + actor)))
            for i in range(combo.count()):
                combo.setItemText(i, self.text("animation.action." + combo.itemData(i)))
