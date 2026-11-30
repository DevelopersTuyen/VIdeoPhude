"""Qt adapter for cancellable background work; signals carry plain data."""

from collections.abc import Callable
from threading import Event

from PySide6.QtCore import QObject, Signal, Slot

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
            self.finished.emit()
