"""Runs several jobs in the background and keeps each job's progress for display.

Every job keeps its own step states, log and percentage, so the window can show any job
while others continue. Up to MAX_ACTIVE_JOBS hold a thread; the rest wait in queue
order, which the user can change by drag and drop. Unfinished jobs are written to
cache/queue.json and offered again after the next launch.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QObject, QThread, Signal, Slot

from video_ai_studio.domain.workflow import (
    STEPS,
    JobResult,
    Options,
    Progress,
    Segment,
    VideoInfo,
    WorkflowError,
)
from video_ai_studio.services.job_queue import (
    MAX_ACTIVE_JOBS,
    QueueStore,
    ResourceGate,
    job_context,
    record_message,
)
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import load_job, write_manifest
from video_ai_studio.ui.worker import Worker

ACTIVE = frozenset({"queued", "running"})
RESUMABLE = frozenset({"paused", "failed", "cancelled"})


def initial_states() -> dict[str, str]:
    states = {step: "waiting" for step in STEPS}
    states.update(source="done", options="running")
    return states


@dataclass
class JobEntry:
    job_id: str
    directory: Path
    title: str
    info: VideoInfo | None = None
    options: Options | None = None
    kind: str = "run"  # run: full pipeline; edit: re-export of a finished job
    status: str = "queued"
    task: Callable | None = None
    states: dict = field(default_factory=initial_states)
    stage: str = "options"
    log: list = field(default_factory=list)
    message: tuple = ("queue.queued", {})
    percent: int | None = None
    result: JobResult | None = None
    error: WorkflowError | None = None
    restored: bool = False
    stop_requested: bool = False
    remove_after: bool = False
    worker: Worker | None = None
    thread: QThread | None = None

    @property
    def active(self) -> bool:
        return self.status in ACTIVE


class JobManager(QObject):
    progress = Signal(str)  # a job's progress/state changed
    finished = Signal(str)  # a job's thread has fully stopped
    changed = Signal()  # list, order or statuses changed

    def __init__(self, pipeline, root: Path, parent=None, max_active: int = MAX_ACTIVE_JOBS):
        super().__init__(parent)
        self.pipeline = pipeline
        self.root = Path(root)
        self.max_active = max_active
        self.gate = ResourceGate()
        self.store = QueueStore(self.root / "cache" / "queue.json")
        self.entries: dict[str, JobEntry] = {}
        self.order: list[str] = []
        self._accepting = True

    # ----- queries -------------------------------------------------------------------
    def entry(self, job_id: str | None) -> JobEntry | None:
        return self.entries.get(job_id) if job_id else None

    def ordered(self) -> list[JobEntry]:
        return [self.entries[job_id] for job_id in self.order if job_id in self.entries]

    def is_active(self, job_id: str | None) -> bool:
        entry = self.entry(job_id)
        return bool(entry and entry.active)

    def active_count(self) -> int:
        return sum(entry.active for entry in self.entries.values())

    def any_active(self) -> bool:
        return self.active_count() > 0

    def any_threads(self) -> bool:
        return any(entry.thread is not None for entry in self.entries.values())

    def position(self, job_id: str) -> int:
        queued = [entry.job_id for entry in self.ordered() if entry.status == "queued"]
        return queued.index(job_id) + 1 if job_id in queued else 0

    def restored_count(self) -> int:
        return sum(entry.restored and entry.status == "paused" for entry in self.entries.values())

    # ----- adding jobs ---------------------------------------------------------------
    def enqueue(self, info: VideoInfo, options: Options, resume_dir: Path | None = None) -> str:
        """Queue a full run; resuming an existing folder keeps its checkpoints."""
        if resume_dir is not None:
            directory = Path(resume_dir)
        else:
            directory = load_settings(self.root).output_dir / uuid4().hex
            directory.mkdir(parents=True, exist_ok=False)
            # A queued manifest lets History list the job and lets a later launch resume it.
            write_manifest(JobResult(info, options, directory, directory / "source"), "queued")
        job_id = directory.name
        existing = self.entries.get(job_id)
        if existing and existing.active:
            return job_id
        entry = JobEntry(job_id, directory, info.title, info, options)
        entry.task = self._run_task(entry)
        self._add(entry)
        return job_id

    def enqueue_edit(self, result: JobResult, segments: list[Segment]) -> str:
        """Queue a re-export of a finished job; it never re-runs AI stages."""
        job_id = result.output_dir.name
        existing = self.entries.get(job_id)
        if existing and existing.active:
            return job_id
        entry = JobEntry(job_id, result.output_dir, result.info.title, result.info, result.options)
        entry.kind = "edit"
        entry.states = {step: "done" for step in STEPS} | {
            "subtitles": "running",
            "complete": "waiting",
        }
        entry.stage = "subtitles"
        entry.message = ("progress.saving", {})
        entry.task = lambda report, cancel: self.pipeline.save_edits(
            result, segments, report, cancel
        )
        self._add(entry)
        return job_id

    def _run_task(self, entry: JobEntry):
        def task(report, cancel):
            return self.pipeline.run(entry.info, entry.options, report, cancel, entry.directory)

        return task

    def _add(self, entry: JobEntry) -> None:
        self.entries[entry.job_id] = entry
        if entry.job_id not in self.order:
            self.order.append(entry.job_id)
        self._order_changed()
        self._schedule()

    # ----- control -------------------------------------------------------------------
    def cancel(self, job_id: str) -> None:
        """Stop a job; a full run stays in the list as paused and can continue later."""
        entry = self.entry(job_id)
        if entry is None or not entry.active:
            return
        entry.stop_requested = True
        if entry.worker is not None:
            entry.worker.cancel.set()
        else:
            entry.status = "paused" if entry.kind == "run" else "cancelled"
            entry.message = ("queue.paused", {})
            self._persist()
            self.progress.emit(job_id)
            self.changed.emit()
            self.finished.emit(job_id)

    def cancel_all(self) -> None:
        for job_id in list(self.order):
            self.cancel(job_id)

    def resume(self, job_id: str) -> bool:
        entry = self.entry(job_id)
        if entry is None or entry.active or entry.kind != "run" or entry.status not in RESUMABLE:
            return False
        entry.status = "queued"
        entry.restored = False
        entry.stop_requested = False
        entry.error = None
        entry.result = None
        entry.states = initial_states()
        entry.stage = "options"
        entry.percent = None
        entry.log = []
        entry.message = ("queue.queued", {})
        entry.task = self._run_task(entry)
        self._order_changed()
        self._schedule()
        return True

    def resume_all(self) -> None:
        for entry in self.ordered():
            if entry.status == "paused":
                self.resume(entry.job_id)

    def remove(self, job_id: str) -> None:
        """Take a job off the list; its folder stays and remains in History."""
        entry = self.entry(job_id)
        if entry is None:
            return
        if entry.thread is not None:
            entry.remove_after = True
            self.cancel(job_id)
            return
        self.entries.pop(job_id, None)
        if job_id in self.order:
            self.order.remove(job_id)
        self._order_changed()

    def clear_finished(self) -> None:
        for entry in list(self.entries.values()):
            if entry.status in {"completed", "cancelled"} and entry.thread is None:
                self.remove(entry.job_id)

    def reorder(self, job_ids: list[str]) -> None:
        known = [job_id for job_id in job_ids if job_id in self.entries]
        rest = [job_id for job_id in self.order if job_id not in known]
        self.order = known + rest
        self._order_changed()
        self._schedule()

    def move(self, job_id: str, index: int) -> None:
        if job_id not in self.order:
            return
        order = [item for item in self.order if item != job_id]
        order.insert(max(0, min(index, len(order))), job_id)
        self.reorder(order)

    def shutdown(self) -> None:
        """Quit requested: stop everything but keep unfinished runs for the next launch."""
        self._accepting = False
        for entry in self.entries.values():
            if entry.active:
                entry.stop_requested = True
                if entry.worker is not None:
                    entry.worker.cancel.set()
                else:
                    entry.status = "paused" if entry.kind == "run" else "cancelled"
        self._persist()

    # ----- persistence ---------------------------------------------------------------
    def _persist(self) -> None:
        keep = [
            entry.directory
            for entry in self.ordered()
            if entry.kind == "run" and (entry.active or entry.status == "paused")
        ]
        try:
            self.store.save(keep)
        except OSError:
            pass

    def restore(self) -> int:
        """Offer jobs left unfinished by the previous session as paused entries."""
        restored = 0
        for directory in self.store.load():
            if directory.name in self.entries:
                continue
            try:
                result = load_job(directory)
            except WorkflowError:
                continue
            if result.status == "completed":
                continue
            entry = JobEntry(
                directory.name, directory, result.info.title, result.info, result.options
            )
            entry.status = "paused"
            entry.restored = True
            entry.stage = result.stage if result.stage in STEPS else "options"
            entry.message = ("queue.interrupted", {})
            entry.task = self._run_task(entry)
            self.entries[entry.job_id] = entry
            self.order.append(entry.job_id)
            restored += 1
        if restored:
            self._order_changed()
        return restored

    # ----- scheduling ----------------------------------------------------------------
    def _order_changed(self) -> None:
        self.gate.set_order(self.order)
        self._persist()
        self.changed.emit()

    def _schedule(self) -> None:
        if not self._accepting:
            return
        running = sum(entry.thread is not None for entry in self.entries.values())
        for entry in self.ordered():
            if running >= self.max_active:
                break
            if entry.status == "queued" and entry.thread is None:
                self._start(entry)
                running += 1

    def _start(self, entry: JobEntry) -> None:
        entry.status = "running"
        job_id, gate, task = entry.job_id, self.gate, entry.task

        def run(report, cancel):
            with job_context(gate, job_id):
                return task(report, cancel)

        thread = QThread(self)
        worker = Worker(entry.kind, 0, run)
        worker.moveToThread(thread)
        entry.worker, entry.thread = worker, thread
        thread.started.connect(worker.run)
        worker.progress.connect(
            lambda kind, token, event, job_id=job_id: self._on_progress(job_id, event)
        )
        worker.succeeded.connect(
            lambda kind, token, value, job_id=job_id: self._on_success(job_id, value)
        )
        worker.failed.connect(
            lambda kind, token, error, job_id=job_id: self._on_failure(job_id, error)
        )
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(lambda job_id=job_id: self._on_thread_finished(job_id))
        thread.finished.connect(thread.deleteLater)
        self._persist()
        self.changed.emit()
        self.progress.emit(job_id)
        thread.start()

    # ----- worker callbacks (Qt main thread) -----------------------------------------
    def _set_message(self, entry: JobEntry, key: str, params: dict) -> None:
        entry.message = (key, params)
        record_message(entry.log, entry.message)

    def _on_progress(self, job_id: str, event: Progress) -> None:
        entry = self.entry(job_id)
        if entry is None or entry.stop_requested:
            return
        entry.states[event.stage] = event.state
        if event.state == "running":
            entry.stage = event.stage
        if event.message:
            self._set_message(entry, event.message, dict(event.params))
        entry.percent = event.percent
        self.progress.emit(job_id)

    def _on_success(self, job_id: str, value: object) -> None:
        entry = self.entry(job_id)
        if entry is None:
            return
        entry.result = value
        entry.error = None
        entry.status = "completed"
        if isinstance(value, JobResult):
            entry.directory = value.output_dir
        if entry.kind == "edit":
            entry.states["subtitles"] = "done"
        entry.states["complete"] = "done"
        entry.percent = 100
        if isinstance(value, JobResult) and value.options.mode == "download":
            key = "status.download_completed"
        else:
            key = "status.saved" if entry.kind == "edit" else "status.completed"
        self._set_message(entry, key, {})
        # Status changed: update counters/lists now, not only when the thread has stopped.
        self.changed.emit()

    def _on_failure(self, job_id: str, error: WorkflowError) -> None:
        entry = self.entry(job_id)
        if entry is None:
            return
        cancelled = error.key == "status.cancelled"
        entry.error = error
        entry.states[entry.stage] = "cancelled" if cancelled else "error"
        if cancelled:
            entry.status = "paused" if entry.kind == "run" else "cancelled"
            self._set_message(entry, "status.cancelled", {})
        else:
            entry.status = "failed"
            self._set_message(entry, "status.failed", {})
        self.changed.emit()

    @Slot()
    def _on_thread_finished(self, job_id: str) -> None:
        entry = self.entry(job_id)
        if entry is None:
            return
        entry.worker = entry.thread = None
        # A failure signal may already have caused Resume to queue this job again.
        # Keep that request until the old thread is cleared, then schedule it below.
        if entry.status == "running":  # thread ended without a result signal
            entry.status = "failed"
        entry.stop_requested = False
        if entry.remove_after:
            self.entries.pop(job_id, None)
            if job_id in self.order:
                self.order.remove(job_id)
            self.gate.set_order(self.order)
        self._persist()
        self.progress.emit(job_id)
        self.finished.emit(job_id)
        self.changed.emit()
        self._schedule()
