"""Qt adapter for cancellable background work; signals carry plain data."""

from collections.abc import Callable
from threading import Event

from PySide6.QtCore import QCoreApplication, QObject, QThread, Signal, Slot

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers.contracts import Report


class Worker(QObject):
    progress = Signal(str, int, object)
    succeeded = Signal(str, int, object)
    failed = Signal(str, int, object)
    finished = Signal()

    def __init__(self, kind: str, token: int, task: Callable[[Report, Event], object]) -> None:
        super().__init__()
        self.kind = kind
        self.token = token
        self.task = task
        self.cancel = Event()

    @Slot()
    def run(self) -> None:
        try:
            result = self.task(
                lambda event: self.progress.emit(self.kind, self.token, event), self.cancel
            )
            if self.cancel.is_set():
                raise Cancelled()
            self.succeeded.emit(self.kind, self.token, result)
        except Cancelled:
            self.failed.emit(self.kind, self.token, WorkflowError("status.cancelled"))
        except Exception as exc:
            error = (
                WorkflowError("status.cancelled")
                if self.cancel.is_set()
                else exc
                if isinstance(exc, WorkflowError)
                else WorkflowError("error.unexpected", detail=str(exc))
            )
            self.failed.emit(self.kind, self.token, error)
        finally:
            # PySide 6.12 can wait for the GIL while deleting a Python QObject in
            # the worker thread, holding Qt's connection mutex. A GUI control
            # being polished can hold the GIL and wait for that same Qt mutex.
            # Return affinity before finished so deleteLater runs on the GUI
            # thread. No model/network work is moved; the task has already ended.
            app = QCoreApplication.instance()
            if app is not None and self.thread() == QThread.currentThread():
                self.moveToThread(app.thread())
            self.finished.emit()
