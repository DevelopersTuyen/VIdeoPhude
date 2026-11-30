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
        self.fields = {}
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
            if name == "key":
                row = QHBoxLayout()
                row.addWidget(editor, 1)
                self.generate = QPushButton(text("generate_key"))
                self.generate.setToolTip(text("key_hint"))
                row.addWidget(self.generate)
                form.addRow(text(name), row)
            else:
                form.addRow(text(name), editor)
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
        layout.addLayout(form)
        for key in ("date_hint", "key_hint"):
            hint = QLabel(text(key))
            hint.setWordWrap(True)
            layout.addWidget(hint)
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
        self.fields["status"].currentIndexChanged.connect(self._update)
        self._update()

    def _update(self):
        start, end = self.fields["start"], self.fields["end"]
        valid_start = bool(start.value()) and not start.source_invalid
        valid_end = bool(end.value()) and not end.source_invalid and start.date() <= end.date()
        dates_valid = valid_start and (self.lifetime.isChecked() or valid_end)
        if self.lifetime.isChecked():
            duration = self.text("plan_lifetime")
        elif dates_valid:
            duration = self.text("duration_days", days=start.date().daysTo(end.date()) + 1)
        else:
            duration = self.text("duration_pending")
        self.fields["plan"].setText(duration)
        invalid = start.source_invalid or (
            not self.lifetime.isChecked()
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
        self.fields["end"].setEnabled(not self._busy and not self.lifetime.isChecked())
        self.generate.setEnabled(not self._busy and self.allow_generate)
        key_valid = bool(re.fullmatch(r"[A-Z0-9-]{20,100}", self.fields["key"].text()))
        self.save.setEnabled(
            not self._busy
            and dates_valid
            and key_valid
            and bool(self.fields["status"].currentData())
        )

    def values(self):
        start, end = self.fields["start"], self.fields["end"]
        lifetime = self.lifetime.isChecked()
        return {
            "customer": self.fields["customer"].text(),
            "start": start.value(),
            "end": "" if lifetime else end.value(),
            "plan": "Vĩnh viễn" if lifetime else f"{start.date().daysTo(end.date()) + 1} ngày",
            "status": self.fields["status"].currentData(),
            "notes": self.fields["notes"].toPlainText(),
        }

    def generated(self, key, checked=True):
        self.fields["key"].setText(key)
        self.fields["key"].setCursorPosition(0)
        self.feedback.setStyleSheet("color: #34d399" if checked else "color: #7dd3fc")
        self.feedback.setText(self.text("key_generated" if checked else "key_checking"))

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
