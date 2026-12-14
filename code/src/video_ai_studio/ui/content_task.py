"""Cancellable dialog tasks; closing waits for the QThread to finish."""

from contextlib import nullcontext
from uuid import uuid4

from PySide6.QtCore import QThread, Signal

from video_ai_studio.domain.workflow import Progress, WorkflowError
from video_ai_studio.ui.background import BrandedDialog
from video_ai_studio.ui.worker import Worker


class ContentTaskDialog(BrandedDialog):
    idle = Signal()

    def __init__(self, parent=None, *, gate=None, authorize=None):
        super().__init__(parent)
        self.gate = gate
        self.authorize = authorize or (lambda: None)
        self._thread = self._worker = None
        self._pending_close = False
        self._task_error = None
        self._progress_event = None
        self._on_ready = None

    @property
    def busy(self):
        return self._thread is not None

    def run_task(self, task, ready, *, ai=False):
        if self.busy or self._pending_close:
            return
        self._task_error = None
        self._progress_event = None
        self._on_ready = ready
        job_id = "content-" + uuid4().hex

        def wrapped(report, cancel):
            self.authorize()
            if ai and self.gate:
                with self.gate.slot(
                    "translate",
                    job_id,
                    cancel,
                    lambda: report(Progress("content", message="content.waiting")),
                ):
                    return task(report, cancel)
            return task(report, cancel)

        thread = QThread(self)
        worker = Worker("content", 0, wrapped)
        self._thread, self._worker = thread, worker
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self._task_progress)
        worker.succeeded.connect(self._task_ready)
        worker.failed.connect(self._task_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._task_finished)
        thread.finished.connect(thread.deleteLater)
        self.refresh()
        thread.start()

    def ai_slot(self, report, cancel):
        return (
            self.gate.slot(
                "translate",
                "content-" + uuid4().hex,
                cancel,
                lambda: report(Progress("content", message="content.waiting")),
            )
            if self.gate
            else nullcontext()
        )

    def _task_ready(self, kind, token, value):
        if not self._pending_close and not self._worker.cancel.is_set():
            try:
                self._on_ready(value)
            except Exception as exc:
                self._task_error = (
                    exc
                    if isinstance(exc, WorkflowError)
                    else WorkflowError("error.unexpected", detail=str(exc))
                )

    def _task_progress(self, kind, token, event):
        self._progress_event = event
        self.refresh()

    def _task_failed(self, kind, token, error):
        self._task_error = error
        self.refresh()

    def _task_finished(self):
        self._thread = self._worker = None
        self.refresh()
        self.idle.emit()
        if self._pending_close:
            super().reject()

    def stop_task(self):
        if self._worker:
            self._worker.cancel.set()

    def reject(self):
        if self.busy:
            self._pending_close = True
            self.stop_task()
            self.refresh()
        else:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)

    def refresh(self):
        pass
