"""Shared display identity and packaged artwork."""

import os
import sys
import tomllib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from PySide6.QtGui import QIcon

APP_NAME = "Video.O.T"
APP_ID = "VideoPhuDe.Video.O.T"
# Retain the preferences saved by earlier versions.
SETTINGS_APPLICATION = "Video AI Studio"
LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.png"
BACKGROUND_PATH = Path(__file__).resolve().parent / "assets" / "bg.png"
SUPPORT_QR_PATH = Path(__file__).resolve().parent / "assets" / "support-qr.png"


def application_version() -> str:
    # Editable installs can retain old metadata after pyproject.toml changes.
    if not getattr(sys, "frozen", False):
        project = Path(__file__).resolve().parents[2] / "pyproject.toml"
        if project.is_file():
            return tomllib.loads(project.read_text(encoding="utf8"))["project"]["version"]
    try:
        return version("video-ai-studio")
    except PackageNotFoundError:
        return "—"


def support_qr_path() -> Path:
    # Local development accepts the owner's original image without a product build.
    if not getattr(sys, "frozen", False):
        original = Path(__file__).resolve().parents[3] / "qr.png"
        if original.is_file():
            return original
    return SUPPORT_QR_PATH


def application_icon() -> QIcon:
    return QIcon(str(LOGO_PATH))


def configure_windows_identity() -> None:
    if os.name == "nt":
        import ctypes

        setter = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        setter.argtypes = [ctypes.c_wchar_p]
        setter.restype = ctypes.c_long
        setter(APP_ID)
