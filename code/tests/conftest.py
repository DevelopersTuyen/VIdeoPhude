"""Tests explicitly control connectivity instead of depending on the developer's Internet."""

import gc
import os

import pytest

from video_ai_studio.services import connectivity


@pytest.fixture(scope="session", autouse=True)
def qt_application():
    # Own one application before the first GUI test, rather than recreating
    # QApplication across modules and leaving native Qt state until interpreter exit.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QEvent, QThread, QTimer
    from PySide6.QtWidgets import QApplication
    from shiboken6 import isValid

    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app
    app.processEvents()
    for widget in app.topLevelWidgets():
        if not isValid(widget):
            continue
        assert not any(t.isRunning() for t in widget.findChildren(QThread)), (
            "Qt worker outlived its test"
        )
        for timer in widget.findChildren(QTimer):
            timer.stop()
        widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    gc.collect()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


@pytest.fixture(autouse=True)
def controlled_connectivity(monkeypatch):
    monkeypatch.setattr(connectivity, "_policy", connectivity.NetworkPolicy("online"))
