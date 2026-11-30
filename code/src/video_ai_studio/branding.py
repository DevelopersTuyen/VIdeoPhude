"""Shared display identity and packaged artwork."""

import os
from pathlib import Path

from PySide6.QtGui import QIcon

APP_NAME = "Video.O.T"
APP_ID = "VideoPhuDe.Video.O.T"
# Retain the preferences saved by earlier versions.
SETTINGS_APPLICATION = "Video AI Studio"
LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.png"
BACKGROUND_PATH = Path(__file__).resolve().parent / "assets" / "bg.png"


def application_icon() -> QIcon:
    return QIcon(str(LOGO_PATH))


def configure_windows_identity() -> None:
    if os.name == "nt":
        import ctypes

        setter = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        setter.argtypes = [ctypes.c_wchar_p]
        setter.restype = ctypes.c_long
        setter(APP_ID)
