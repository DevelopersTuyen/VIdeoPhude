"""One background upload at a time; scheduling survives dialog closure."""

from time import monotonic

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from video_ai_studio.providers.openclaw import OpenClawPublisher, OpenClawRuntime
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.social import SocialEngine
from video_ai_studio.storage.social import SocialStore
from video_ai_studio.ui.worker import Worker


class SocialController(QObject):
    changed = Signal()
    progressed = Signal()

    def __init__(self, root, authorize, parent=None, *, store=None, publisher=None):
        super().__init__(parent)
        self.store = store or SocialStore(root)
        self.runtime = OpenClawRuntime(root, self.store)
        self.engine = SocialEngine(
            self.store,
            publisher or OpenClawPublisher(self.runtime),
            authorize,
            changed=self.changed.emit,
        )
        self._thread = self._worker = None
        self.active_id = None
        self.progress_event = None
        self.started_at = self.stage_started_at = None
        self._closed = False
        if publisher is None and self.store.load_error is None:
            for post in list(self.store.posts.values()):
                row = self.store.accounts.get(post.account, {})
                if row.get("credentials", {}).get("backend") != "openclaw" and post.state in {
                    "queued",
                    "processing",
                    "uploading",
                }:
                    self.store.update(post.id, state="paused", error="openclaw.legacy_removed")
        self.timer = QTimer(self)
        self.timer.setInterval(2000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    @property
    def busy(self):
        return self._thread is not None

    def pending(self):
        with self.store.lock:
            return any(
                p.state in {"queued", "uploading", "committing", "processing"}
                for p in self.store.posts.values()
            )

    def tick(self):
        if self.busy:
            self.progressed.emit()
            return
        if self._closed or not network_policy().internet_allowed:
            return
        identifier = self.engine.due()
        if identifier:
            self.start(identifier)

    def start(self, identifier, *, verify=False):
        if self.busy or self._closed:
            return
        self._launch(
            lambda report, cancel: self.engine.run(identifier, report, cancel, verify=verify),
            identifier,
        )

    def _launch(self, task, identifier=None):
        thread = QThread(self)
        worker = Worker("social", 0, task)
        self._thread, self._worker, self.active_id = thread, worker, identifier
        self.progress_event = None
        self.started_at = self.stage_started_at = monotonic()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self._progress)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._finished)
        thread.finished.connect(thread.deleteLater)
        self.changed.emit()
        thread.start()

    def _finished(self):
        self._thread = self._worker = self.active_id = None
        self.progress_event = None
        self.started_at = self.stage_started_at = None
        self.changed.emit()
        if self._closed:
            self.shutdown()

    def _progress(self, kind, token, event):
        if self.progress_event is None or self.progress_event.message != event.message:
            self.stage_started_at = monotonic()
        self.progress_event = event
        self.progressed.emit()

    def pause(self):
        if self._worker:
            self._worker.cancel.set()

    def shutdown(self):
        self._closed = True
        self.timer.stop()
        self.pause()
        if not self.busy and self.runtime.port is not None:
            self._launch(lambda report, cancel: self.runtime.close())
