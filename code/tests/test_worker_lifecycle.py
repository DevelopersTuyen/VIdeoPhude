"""Do not delete Python QObjects on a finishing Qt worker while GUI controls polish."""

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QThread
from PySide6.QtWidgets import QApplication, QComboBox, QVBoxLayout, QWidget

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.ui.worker import Worker


@pytest.mark.parametrize("failure", [False, True])
def test_worker_returns_to_ui_thread_before_finished_thread_cleanup(failure):
    app = QApplication.instance() or QApplication([])
    thread = QThread()
    executed, finished, errors = [], [], []

    def task(report, cancel):
        executed.append(QThread.currentThread() == app.thread())
        if failure:
            raise WorkflowError("content.search_failed")
        return "done"

    worker = Worker("lifecycle", 0, task)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.failed.connect(lambda kind, token, error: errors.append(error.key))
    worker.finished.connect(thread.quit)
    thread.finished.connect(lambda: finished.append(worker.thread() == app.thread()))
    thread.start()
    # Exercise the same control polishing that blocked in QMenu/QMetaObject::connect.
    window = QWidget()
    layout = QVBoxLayout(window)
    for _ in range(8):
        box = QComboBox()
        box.addItems(["Vietnamese", "English", "Chinese"])
        layout.addWidget(box)
    window.show()
    deadline = time.monotonic() + 5
    while not finished and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert finished == [True]
    assert executed == [False]
    assert errors == (["content.search_failed"] if failure else [])
    worker.deleteLater()
    thread.deleteLater()
    window.close()
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
