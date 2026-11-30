"""Machine-local encrypted configuration; this app needs no customer license."""

import sys
from dataclasses import asdict
from pathlib import Path

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.licensing.storage import LicenseStore

from key_manager.client import AdminError, Connection


def app_root():
    return (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[1]
    )


def store():
    return LicenseStore("video-o-t-owner-manager", app_root() / ".private" / "settings.bin")


def read_settings():
    try:
        data = store().read()
        raw = data.get("connection", {})
        return Connection(**raw), data.get("language", "vi")
    except (WorkflowError, TypeError, ValueError):
        raise AdminError("storage") from None


def save_settings(connection, language):
    try:
        store().write({"connection": asdict(connection), "language": language})
    except (WorkflowError, OSError):
        raise AdminError("storage") from None
