"""Entry point for the owner's lightweight Qt application."""

import argparse
import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from key_manager.client import AdminError, Connection
from key_manager.ui import MainWindow

STYLE = """
QWidget { background: transparent; color: #e2e8f0; font-family: 'Segoe UI'; font-size: 13px; }
QDialog, QMessageBox, QMenu, QComboBox QAbstractItemView { background: #0b1220; }
QCalendarWidget QWidget { background: #0b1220; }
QPushButton { background: rgba(30, 41, 59, 230); border: 1px solid #334155; border-radius: 6px; padding: 9px 14px; }
QPushButton:hover { background: #075985; border-color: #0ea5e9; }
QPushButton:disabled { color: #64748b; background: #111c2d; border-color: #1e293b; }
QLineEdit, QComboBox, QPlainTextEdit, QDateEdit { background: #111c2d; border: 1px solid #334155; border-radius: 5px; padding: 8px; selection-background-color: #0369a1; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QDateEdit:focus { border-color: #22d3ee; }
QTableWidget { background: rgba(15, 25, 41, 185); alternate-background-color: rgba(20, 32, 51, 200); border: 1px solid #263449; gridline-color: #263449; selection-background-color: #075985; }
QHeaderView::section { background: #1e293b; color: #cbd5e1; padding: 10px 8px; border: 0px; border-right: 1px solid #334155; font-weight: 600; }
QTableWidget::item { padding: 5px; }
QProgressBar { border: 0px; background: #1e293b; } QProgressBar::chunk { background: #06b6d4; }
QToolTip { background: #1e293b; color: #f8fafc; border: 1px solid #475569; }
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--smoke-report", type=Path)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    if args.smoke_test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    if os.name == "nt":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "VideoPhuDe.VideoOT.KeyManager"
        )
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Video.O.T Key Manager")
    app.setOrganizationName("VideoPhuDe")
    if args.smoke_test and os.name == "nt":
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/segoeui.ttf"))
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    from key_manager.settings import read_settings

    error = None
    try:
        connection, language = read_settings()
    except AdminError as exc:
        connection, language, error = Connection(), "vi", exc.code
    window = MainWindow(connection, language, auto_load=not args.smoke_test)
    app.setWindowIcon(window.windowIcon())
    if error:
        window.error.setText(window.text("error." + error))
    window.show()
    report = {"ok": True}
    if args.smoke_test:

        def check():
            try:
                from key_manager.editor import RecordDialog
                from key_manager.settings import app_root

                settings_file = app_root() / ".private/settings.bin"
                saved_settings = settings_file.read_bytes() if settings_file.exists() else None
                assert window.windowTitle() == window.text("title")
                assert window.table.columnCount() == 9 and not window.windowIcon().isNull()
                assert not window._background.source.isNull()
                assert window._thread is None
                # Diagnostics must not rewrite the owner's encrypted connection.
                window.language_box.blockSignals(True)
                editor = RecordDialog(window.text, parent=window)
                window._editor = editor
                editor.generated("VOT-" + "A" * 64)
                editor.shared_trial.setChecked(True)
                editor.fields["end"].setDate(editor.fields["start"].date().addDays(6))
                assert editor.save.isEnabled() and not editor.lifetime.isEnabled()
                assert (
                    editor.values()["shared_trial"]
                    and editor.values()["plan"] == "Dùng thử chung · 7 ngày"
                )
                key_field = editor.fields["key"]
                window.language_box.setCurrentIndex(1)
                window.language = "en"
                window._retranslate()
                assert "Key Manager" in window.windowTitle()
                assert editor.shared_trial.text() == window.text("shared_trial")
                window.language_box.setCurrentIndex(0)
                window.language = "vi"
                window._retranslate()
                window.language_box.blockSignals(False)
                assert editor.fields["key"] is key_field
                app.processEvents()
                if args.screenshot:
                    args.screenshot.parent.mkdir(parents=True, exist_ok=True)
                    assert window.grab().save(str(args.screenshot))
                    editor.show()
                    app.processEvents()
                    assert editor.grab().save(
                        str(args.screenshot.with_name(args.screenshot.stem + "-trial.png"))
                    )
                editor.reject()
                window._editor = None
                assert (
                    settings_file.read_bytes() if settings_file.exists() else None
                ) == saved_settings
                report.update(
                    columns=9,
                    languages=["vi", "en"],
                    network_requests=0,
                    owner_license_required=False,
                    background_artwork=True,
                    shared_trial_controls=True,
                    private_settings_unchanged=True,
                )
            except Exception as exc:
                report.update(ok=False, error=type(exc).__name__)
            finally:
                if args.smoke_report:
                    args.smoke_report.parent.mkdir(parents=True, exist_ok=True)
                    args.smoke_report.write_text(json.dumps(report, indent=2), encoding="utf8")
                window.close()

        QTimer.singleShot(0, check)
    code = app.exec()
    return code if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
