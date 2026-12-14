"""Customer editor with calendar dates, calculated duration and checked key generation."""

import re
import unicodedata

from PySide6.QtCore import QDate, QLocale, Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)


def is_shared_trial(record):
    if record.get("shared_trial") is True:
        return True
    plan = unicodedata.normalize("NFD", str(record.get("plan", ""))).lower()
    plan = (
        "".join(char for char in plan if not unicodedata.combining(char)).replace("đ", "d").strip()
    )
    return bool(
        re.fullmatch(r"(dung thu chung|shared trial)(?:\s*·\s*[1-9][0-9]*\s+(ngay|days?))?", plan)
    )


class DateInput(QDateEdit):
    def __init__(self, text, value="", language="vi"):
        super().__init__()
        self.setDisplayFormat("dd/MM/yyyy")
        self.setLocale(QLocale("vi_VN" if language == "vi" else "en_US"))
        self.setCalendarPopup(True)
        self.setMinimumDate(QDate(1969, 12, 31))
        self.setMaximumDate(QDate(2200, 12, 31))
        self.setSpecialValueText(text("choose_date"))
        date = QDate()
        for pattern in ("yyyy-MM-dd", "dd/MM/yyyy"):
            date = QDate.fromString(value, pattern)
            if date.isValid():
                break
        self.source_invalid = bool(value) and (
            not date.isValid() or date < QDate(1970, 1, 1) or date > self.maximumDate()
        )
        self.setDate(date if date.isValid() and not self.source_invalid else self.minimumDate())
        self.dateChanged.connect(self._changed)

    def _changed(self):
        self.source_invalid = False

    def value(self):
        return "" if self.date() == self.minimumDate() else self.date().toString("yyyy-MM-dd")

    def mousePressEvent(self, event):
        empty = not self.value()
        super().mousePressEvent(event)
        if empty:
            QTimer.singleShot(0, self._current_month)

    def keyPressEvent(self, event):
        empty = not self.value()
        super().keyPressEvent(event)
        if empty:
            QTimer.singleShot(0, self._current_month)

    def _current_month(self):
        if self.calendarWidget().isVisible() and not self.value():
            today = QDate.currentDate()
            self.calendarWidget().setCurrentPage(today.year(), today.month())


class RecordDialog(QDialog):
    def __init__(self, text, record=None, parent=None):
        super().__init__(parent)
        self.text, self.record, self._busy = text, record, False
        self.allow_generate = not record or not record.get("key", "").strip()
        self.setWindowTitle(text("edit_title" if record else "new_title"))
        self.setMinimumWidth(700)
        layout, form = QVBoxLayout(self), QFormLayout()
        self.fields, self.labels, self.hints = {}, {}, {}
        source = record or {"start": QDate.currentDate().toString("yyyy-MM-dd")}
        for name in ("customer", "key", "start", "end", "plan", "status", "notes"):
            if name in {"start", "end"}:
                editor = DateInput(
                    text, str(source.get(name, "")), getattr(parent, "language", "vi")
                )
            elif name == "status":
                editor = QComboBox()
                for label, value in (
                    ("active", "Hoạt động"),
                    ("blocked", "Khóa"),
                    ("revoked", "Thu hồi"),
                ):
                    editor.addItem(text(label), value)
                current = source.get(name, "Hoạt động")
                index = editor.findData(current)
                if index < 0:
                    editor.addItem(current or text("choose_status"), current)
                    index = editor.count() - 1
                editor.setCurrentIndex(index)
            elif name == "notes":
                editor = QPlainTextEdit(str(source.get(name, "")))
                editor.setMaximumHeight(95)
            else:
                editor = QLineEdit(str(source.get(name, "")))
                if name != "customer":
                    editor.setMaxLength(100)
                if name in {"key", "plan"}:
                    editor.setReadOnly(True)
                    editor.setCursorPosition(0)
            self.fields[name] = editor
            self.labels[name] = QLabel(text(name))
            if name == "key":
                row = QHBoxLayout()
                row.addWidget(editor, 1)
                self.generate = QPushButton(text("generate_key"))
                self.generate.setToolTip(text("key_hint"))
                row.addWidget(self.generate)
                form.addRow(self.labels[name], row)
            else:
                form.addRow(self.labels[name], editor)
        self.lifetime = QCheckBox(text("lifetime"))
        plan = unicodedata.normalize("NFD", str(source.get("plan", ""))).lower()
        plan = (
            "".join(char for char in plan if not unicodedata.combining(char))
            .replace("đ", "d")
            .strip()
        )
        self.lifetime.setChecked(
            not source.get("end") and plan in {"vinh vien", "tron doi", "lifetime", "perpetual"}
        )
        form.insertRow(4, self.lifetime)
        self.shared_trial = QCheckBox(text("shared_trial"))
        self.shared_trial.setChecked(is_shared_trial(source))
        self.shared_trial.setToolTip(text("shared_trial_hint"))
        self.shared_trial.setEnabled(self.allow_generate)
        form.insertRow(0, self.shared_trial)
        layout.addLayout(form)
        self.trial_hint = QLabel(text("shared_trial_hint"))
        self.trial_hint.setWordWrap(True)
        layout.addWidget(self.trial_hint)
        for key in ("date_hint", "key_hint"):
            hint = QLabel(text(key))
            hint.setWordWrap(True)
            layout.addWidget(hint)
            self.hints[key] = hint
        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.setWordWrap(True)
        self.feedback.setStyleSheet("color: #fb7185")
        layout.addWidget(self.feedback)
        buttons = QDialogButtonBox()
        self.save = buttons.addButton(text("save"), QDialogButtonBox.ButtonRole.ActionRole)
        self.close_button = buttons.addButton(
            text("cancel"), QDialogButtonBox.ButtonRole.RejectRole
        )
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._date_error_shown = False
        for name in ("customer", "key"):
            self.fields[name].textChanged.connect(self._update)
        for name in ("start", "end"):
            self.fields[name].dateChanged.connect(self._update)
        self.lifetime.toggled.connect(self._update)
        self.shared_trial.toggled.connect(self._trial_changed)
        self.fields["status"].currentIndexChanged.connect(self._update)
        self._trial_changed()

    def _trial_changed(self):
        if self.shared_trial.isChecked():
            self.lifetime.setChecked(False)
        self._update()

    def _update(self):
        start, end = self.fields["start"], self.fields["end"]
        lifetime = self.lifetime.isChecked() and not self.shared_trial.isChecked()
        valid_start = bool(start.value()) and not start.source_invalid
        valid_end = bool(end.value()) and not end.source_invalid and start.date() <= end.date()
        dates_valid = valid_start and (lifetime or valid_end)
        if lifetime:
            duration = self.text("plan_lifetime")
        elif dates_valid:
            duration = self.text("duration_days", days=start.date().daysTo(end.date()) + 1)
        else:
            duration = self.text("duration_pending")
        if self.shared_trial.isChecked():
            duration = self.text("shared_trial_plan", duration=duration)
        self.fields["plan"].setText(duration)
        invalid = start.source_invalid or (
            not lifetime
            and (
                end.source_invalid or (bool(start.value()) and bool(end.value()) and not valid_end)
            )
        )
        if invalid:
            self.feedback.setStyleSheet("color: #fb7185")
            self.feedback.setText(self.text("error.dates"))
            self._date_error_shown = True
        elif not self.fields["status"].currentData():
            self.feedback.setStyleSheet("color: #fb7185")
            self.feedback.setText(self.text("error.invalid_status"))
            self._date_error_shown = True
        elif self._date_error_shown:
            self.feedback.clear()
            self._date_error_shown = False
        self.fields["end"].setEnabled(not self._busy and not lifetime)
        self.trial_hint.setVisible(self.shared_trial.isChecked())
        self.generate.setEnabled(not self._busy and self.allow_generate)
        self.shared_trial.setEnabled(not self._busy and self.allow_generate)
        self.lifetime.setEnabled(not self._busy and not self.shared_trial.isChecked())
        key_valid = bool(re.fullmatch(r"[A-Z0-9-]{20,100}", self.fields["key"].text()))
        self.save.setEnabled(
            not self._busy
            and dates_valid
            and key_valid
            and bool(self.fields["status"].currentData())
        )

    def values(self):
        start, end = self.fields["start"], self.fields["end"]
        lifetime = self.lifetime.isChecked() and not self.shared_trial.isChecked()
        return {
            "customer": self.fields["customer"].text(),
            "start": start.value(),
            "end": "" if lifetime else end.value(),
            "plan": ("Dùng thử chung · " if self.shared_trial.isChecked() else "")
            + ("Vĩnh viễn" if lifetime else f"{start.date().daysTo(end.date()) + 1} ngày"),
            "status": self.fields["status"].currentData(),
            "notes": self.fields["notes"].toPlainText(),
            "shared_trial": self.shared_trial.isChecked(),
        }

    def generated(self, key, checked=True):
        self.fields["key"].setText(key)
        self.fields["key"].setCursorPosition(0)
        self.feedback.setStyleSheet("color: #34d399" if checked else "color: #7dd3fc")
        self.feedback.setText(self.text("key_generated" if checked else "key_checking"))

    def retranslate(self, language="vi"):
        self.setWindowTitle(self.text("edit_title" if self.record else "new_title"))
        for key, label in self.labels.items():
            label.setText(self.text(key))
        for key, hint in self.hints.items():
            hint.setText(self.text(key))
        self.shared_trial.setText(self.text("shared_trial"))
        self.shared_trial.setToolTip(self.text("shared_trial_hint"))
        self.trial_hint.setText(self.text("shared_trial_hint"))
        self.lifetime.setText(self.text("lifetime"))
        self.generate.setText(self.text("generate_key"))
        self.generate.setToolTip(self.text("key_hint"))
        self.save.setText(self.text("save"))
        self.close_button.setText(self.text("cancel"))
        for name in ("start", "end"):
            self.fields[name].setLocale(QLocale("vi_VN" if language == "vi" else "en_US"))
            self.fields[name].setSpecialValueText(self.text("choose_date"))
        for index, key in enumerate(("active", "blocked", "revoked")):
            self.fields["status"].setItemText(index, self.text(key))
        self._update()

    def set_busy(self, busy):
        self._busy = busy
        self.close_button.setEnabled(not busy)
        self.lifetime.setEnabled(not busy)
        for widget in self.fields.values():
            widget.setEnabled(not busy)
        self._update()

    def reject(self):
        if not self._busy:
            super().reject()

    def closeEvent(self, event):
        if self._busy:
            event.ignore()
        else:
            super().closeEvent(event)
