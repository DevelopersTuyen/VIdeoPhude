"""Product-owned widget appearance, independent of the Windows theme and palette."""

import re

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QAbstractButton, QApplication, QGroupBox, QTabWidget, QWidget

STYLE = """
    QWidget { color: #e5edf7; selection-background-color: #0369a1; selection-color: #ffffff; }
    QMainWindow, QDialog, QMessageBox, QMenu { background: #0b111b; }
    QWidget[artworkSurface="true"], QStatusBar { background: transparent; }
    QStatusBar::item { border: 0; }
    QToolTip { background: #172536; color: #e5edf7; border: 1px solid #2b3c52; padding: 4px; }
    QComboBox QAbstractItemView { background: #172536; color: #e5edf7; selection-background-color: #193b58; selection-color: #ffffff; }
    QLabel#brand { font-size: 17px; font-weight: 700; color: #7dd3fc; padding: 6px; }
    QLabel#pageTitle { font-size: 25px; font-weight: 600; padding-top: 8px; }
    QLabel#muted { color: #a8bbd1; }
    QLabel#card { background: rgba(20, 33, 49, 0.82); padding: 24px; border-radius: 8px; }
    QLabel#error { color: #fca5a5; background: rgba(50, 28, 37, 0.9); padding: 12px; border-radius: 5px; }
    QListWidget { background: rgba(11, 18, 32, 0.72); border: 0; border-radius: 8px; padding: 10px; }
    QListWidget::item { padding: 9px 4px; }
    QListWidget::item:selected { background: rgba(25, 59, 88, 0.92); color: #ffffff; }
    QGroupBox { background: rgba(11, 18, 32, 0.6); border: 1px solid #2b3c52; border-radius: 7px; margin-top: 14px; padding: 18px; }
    QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: #e5edf7; }
    QLineEdit, QComboBox, QAbstractSpinBox { background: #172536; color: #e5edf7; border: 1px solid #2b3c52; padding: 9px; }
    QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus { border: 1px solid #38bdf8; }
    QLineEdit:disabled, QComboBox:disabled, QAbstractSpinBox:disabled { background: #172536; color: #94a3b8; }
    QPushButton { color: #ffffff; padding: 11px 17px; border: 0; border-radius: 5px; background: #0284c7; }
    QPushButton:hover { background: #0369a1; }
    QPushButton:pressed { background: #075985; }
    QPushButton:focus { border: 1px solid #7dd3fc; }
    QPushButton:disabled { background: #26374d; color: #a8bbd1; }
    QCheckBox, QRadioButton { color: #e5edf7; padding: 7px 0; }
    QCheckBox:disabled, QRadioButton:disabled { color: #94a3b8; }
    QProgressBar { color: #e5edf7; background: #0b121f; border: 1px solid #2b3c52; min-height: 20px; text-align: center; }
    QProgressBar::chunk { background: #0284c7; }
    QPlainTextEdit, QTextEdit, QTableWidget { color: #e5edf7; background: #0b1220; alternate-background-color: #152131; border: 1px solid #2b3c52; }
    QHeaderView::section { background: #1d3045; color: #dbeafe; padding: 7px; border: 0; }
    QTableCornerButton::section { background: #1d3045; border: 0; }
    QTabWidget::pane { background: #0b111b; border: 1px solid #2b3c52; }
    QTabWidget[artworkSurface="true"]::pane { background: transparent; }
    QTabBar::tab { background: #172536; color: #a8bbd1; padding: 9px 15px; border: 1px solid #2b3c52; }
    QTabBar::tab:selected { background: #193b58; color: #e5edf7; border-bottom: 2px solid #38bdf8; }
    QTabBar::tab:hover { background: #193b58; color: #e5edf7; }
    QScrollArea, QScrollArea > QWidget > QWidget { background: #0b111b; }
    QScrollBar:vertical { background: #111c2d; width: 12px; margin: 0; }
    QScrollBar:horizontal { background: #111c2d; height: 12px; margin: 0; }
    QScrollBar::handle:vertical { background: #41556d; min-height: 28px; border-radius: 5px; }
    QScrollBar::handle:horizontal { background: #41556d; min-width: 28px; border-radius: 5px; }
    QScrollBar::handle:hover { background: #526b88; }
    QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
    QScrollBar::add-page, QScrollBar::sub-page { background: #111c2d; }
    QMenu::item:selected { background: #193b58; color: #ffffff; }
    QMenu::item:disabled { color: #94a3b8; }
    /* Button roles: one filled primary action per area, outlined secondary actions,
       quiet ghost actions for settings, and a compact size for dense toolbars. */
    QPushButton[variant="primary"] { font-weight: 600; }
    QPushButton[variant="secondary"] { background: rgba(23, 37, 54, 0.88); color: #dbeafe; border: 1px solid #36506d; }
    QPushButton[variant="secondary"]:hover { background: #193b58; border: 1px solid #38bdf8; }
    QPushButton[variant="secondary"]:pressed { background: #10304a; }
    QPushButton[variant="ghost"] { background: transparent; color: #b6c6d8; border: 1px solid transparent; }
    QPushButton[variant="ghost"]:hover { background: rgba(25, 59, 88, 0.65); color: #ffffff; }
    QPushButton[variant="secondary"]:disabled, QPushButton[variant="ghost"]:disabled { background: transparent; color: #64748b; border: 1px solid #26374d; }
    QPushButton[compact="true"] { padding: 7px 13px; }
    QLabel#groupCaption { color: #7f93ab; font-size: 10px; font-weight: 600; letter-spacing: 1px; padding: 0 2px; }
    QFrame#groupSeparator { background: #2b3c52; min-width: 1px; max-width: 1px; margin: 6px 4px; }
    QFrame#panel { background: rgba(11, 18, 32, 0.74); border: 1px solid #2b3c52; border-radius: 8px; }
    QFrame#actionBar { background: rgba(8, 14, 26, 0.86); border: 1px solid #2b3c52; border-radius: 8px; }
    QGroupBox[compact="true"] { padding: 10px 12px 10px 12px; margin-top: 12px; }
    QLabel#sectionHint { color: #a8bbd1; font-size: 11px; }
"""


def dark_palette() -> QPalette:
    palette = QPalette()
    colors = {
        "Window": "#0b111b",
        "WindowText": "#e5edf7",
        "Base": "#172536",
        "AlternateBase": "#152131",
        "Text": "#e5edf7",
        "Button": "#0284c7",
        "ButtonText": "#ffffff",
        "BrightText": "#ffffff",
        "Highlight": "#0369a1",
        "HighlightedText": "#ffffff",
        "Link": "#38bdf8",
        "LinkVisited": "#c4b5fd",
        "ToolTipBase": "#172536",
        "ToolTipText": "#e5edf7",
        "PlaceholderText": "#94a3b8",
        "Accent": "#38bdf8",
        "Light": "#41556d",
        "Midlight": "#334155",
        "Mid": "#2b3c52",
        "Dark": "#08101c",
        "Shadow": "#030712",
    }
    for group in (
        QPalette.ColorGroup.Active,
        QPalette.ColorGroup.Inactive,
        QPalette.ColorGroup.Disabled,
    ):
        for role, color in colors.items():
            palette.setColor(group, getattr(QPalette.ColorRole, role), QColor(color))
    for role in ("WindowText", "Text", "ButtonText", "PlaceholderText"):
        palette.setColor(
            QPalette.ColorGroup.Disabled, getattr(QPalette.ColorRole, role), QColor("#94a3b8")
        )
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, QColor("#26374d"))
    return palette


class _ThemeGuard(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.restore)

    def eventFilter(self, watched, event):
        if watched is self.app and event.type() == QEvent.Type.ApplicationPaletteChange:
            # Process after Qt finishes delivering the system palette change.
            self.timer.start(0)
        return False

    def restore(self):
        palette = dark_palette()
        current = self.app.palette()
        for group in (
            QPalette.ColorGroup.Active,
            QPalette.ColorGroup.Inactive,
            QPalette.ColorGroup.Disabled,
        ):
            for role in QPalette.ColorRole:
                if role in (QPalette.ColorRole.NoRole, QPalette.ColorRole.NColorRoles):
                    continue
                if current.color(group, role) != palette.color(group, role):
                    self.app.setPalette(palette)
                    return


def apply_theme(app: QApplication) -> None:
    if app.property("videootFixedTheme"):
        return
    # Set before opening any file/color dialog so those use the same Qt theme.
    app.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyle("Fusion")
    app.setPalette(dark_palette())
    app.setStyleSheet(STYLE)
    guard = _ThemeGuard(app)
    app.installEventFilter(guard)
    # The QObject is parented to app; retain the Python wrapper for its eventFilter.
    app._videoot_theme_guard = guard
    app.setProperty("videootFixedTheme", True)


_LONE_AMPERSAND = re.compile(r"(?<!&)&(?!&)")


def literal_ampersands(root: QWidget) -> None:
    """Show "&" literally in button, group and tab titles under `root`.

    Qt reads a single "&" as a keyboard mnemonic and draws "_" instead
    ("Kiểm tra _cài thành phần GPU"). Doubling it is idempotent, so call this again
    after every retranslation.
    """

    def fix(value: str) -> str:
        return _LONE_AMPERSAND.sub("&&", value)

    for widget in (root, *root.findChildren(QWidget)):
        if isinstance(widget, QAbstractButton):
            if fix(widget.text()) != widget.text():
                widget.setText(fix(widget.text()))
        elif isinstance(widget, QGroupBox):
            if fix(widget.title()) != widget.title():
                widget.setTitle(fix(widget.title()))
        elif isinstance(widget, QTabWidget):
            for index in range(widget.count()):
                if fix(widget.tabText(index)) != widget.tabText(index):
                    widget.setTabText(index, fix(widget.tabText(index)))
