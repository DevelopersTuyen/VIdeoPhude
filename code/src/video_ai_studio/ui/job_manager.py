"""Runs several jobs in the background and keeps each job's progress for display.

Every job keeps its own step states, log and percentage, so the window can show any job
while others continue. Up to MAX_ACTIVE_JOBS hold a thread; the rest wait in queue
order, which the user can change by drag and drop. Unfinished jobs are written to
cache/queue.json and offered again after the next launch.
"""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot

from video_ai_studio.domain.job_names import job_name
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
from video_ai_studio.services.progress import StepTracker
from video_ai_studio.services.timeline_export import edit_matches, prepare_timeline
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import load_job, read_options, write_json, write_manifest
from video_ai_studio.ui.worker import Worker

ACTIVE = frozenset({"queued", "running"})
RESUMABLE = frozenset({"paused", "failed", "cancelled"})


def initial_states() -> dict[str, str]:
    states = {step: "waiting" for step in STEPS}
    states.update(source="done", options="running")
    return states


def created_datetime(value: str) -> datetime | None:
    try:
        stamp = datetime.fromisoformat(value)
        return (stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)).astimezone(UTC)
    except (TypeError, ValueError, OverflowError):
        return None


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
    step_progress: StepTracker = field(default_factory=StepTracker)
    result: JobResult | None = None
    error: WorkflowError | None = None
    restored: bool = False
    stop_requested: bool = False
    remove_after: bool = False
    worker: Worker | None = None
    thread: QThread | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    resuming: bool = False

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
        self._batching = False
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(1000)
        self._save_timer.timeout.connect(self._persist)

    # ----- queries -------------------------------------------------------------------
    def entry(self, job_id: str | None) -> JobEntry | None:
        return self.entries.get(job_id) if job_id else None

    def ordered(self) -> list[JobEntry]:
        return [self.entries[job_id] for job_id in self.order if job_id in self.entries]

    def newest(self) -> list[JobEntry]:
        """Presentation order never changes the scheduler's priority order."""
        entries = list(enumerate(self.entries.values()))
        entries.sort(
            key=lambda item: (
                created_datetime(item[1].created_at) or datetime.min.replace(tzinfo=UTC),
                item[0],
            ),
            reverse=True,
        )
        return [entry for _, entry in entries]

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
    def enqueue(
        self,
        info: VideoInfo,
        options: Options,
        resume_dir: Path | None = None,
        source_seconds: float | None = None,
    ) -> str:
        """Queue a full run; resuming an existing folder keeps its checkpoints."""
        if resume_dir is not None:
            directory = Path(resume_dir)
        else:
            directory = load_settings(self.root).output_dir / uuid4().hex
            directory.mkdir(parents=True, exist_ok=False)
            # A queued manifest lets History list the job and lets a later launch resume it.
            result = JobResult(info, options, directory, directory / "source")
            if source_seconds is not None:
                result.timings["source"] = source_seconds
            write_manifest(result, "queued")
        job_id = directory.name
        existing = self.entries.get(job_id)
        if existing and existing.active:
            return job_id
        saved = load_job(directory)
        entry = JobEntry(job_id, directory, saved.task_name, info, options)
        entry.created_at = saved.created_at
        if source_seconds is not None:
            entry.step_progress.restore({"source": source_seconds}, {"source": "done"})
        entry.task = self._run_task(entry)
        self._add(entry)
        return job_id

    def enqueue_edit(self, result: JobResult, segments: list[Segment], timeline=None) -> str:
        """Queue a re-export of a finished job; it never re-runs AI stages."""
        job_id = result.output_dir.name
        existing = self.entries.get(job_id)
        if existing and existing.active:
            return job_id
        entry = JobEntry(
            job_id,
            result.output_dir,
            result.task_name or job_name(result.info, result.created_at),
            result.info,
            result.options,
        )
        entry.kind = "edit"
        write_json(
            result.output_dir / "pending-edit.json",
            {
                "version": 1,
                "base_revision": str(result.json_path),
                "base_export": str(result.export_path),
                "options": asdict(result.options),
                "segments": [asdict(item) for item in segments],
                "timeline": timeline,
                "base_video": str(result.video_path),
                "base_info": asdict(result.info),
            },
        )
        entry.created_at = result.created_at
        entry.states = {step: "done" for step in STEPS} | {
            "subtitles": "running",
            "complete": "waiting",
        }
        entry.stage = "subtitles"
        entry.message = ("progress.saving", {})
        entry.step_progress.restore(
            result.timings, {step: state for step, state in entry.states.items() if state == "done"}
        )
        entry.task = self._edit_task(result, segments)
        self._add(entry)
        return job_id

    def _edit_task(self, result, segments):
        def task(report, cancel):
            intent = json.loads(
                (result.output_dir / "pending-edit.json").read_text(encoding="utf8")
            )
            timeline = intent.get("timeline")
            current = result
            if timeline is not None:
                self.pipeline.authorize()
                current = prepare_timeline(result, timeline, report, cancel)
            return self.pipeline.save_edits(current, segments, report, cancel)

        return task

    def _run_task(self, entry: JobEntry):
        def task(report, cancel):
            return self.pipeline.run(entry.info, entry.options, report, cancel, entry.directory)

        return task

    def _add(self, entry: JobEntry) -> None:
        self.entries[entry.job_id] = entry
        if entry.job_id not in self.order:
            self.order.append(entry.job_id)
        if not self._batching:
            self._order_changed()
            self._schedule()

    def enqueue_many(self, infos, options):
        accepted, failed = [], []
        self._batching = True
        try:
            for info in infos:
                try:
                    accepted.append(self.enqueue(info, options))
                except (WorkflowError, OSError):
                    failed.append(info)
        finally:
            self._batching = False
            self._order_changed()
            self._schedule()
        return accepted, failed

    # ----- control -------------------------------------------------------------------
    def cancel(self, job_id: str) -> None:
        """Stop a job; a full run stays in the list as paused and can continue later."""
        entry = self.entry(job_id)
        if entry is None or not entry.active:
            return
        entry.stop_requested = True
        entry.step_progress.stop("cancelled")
        if entry.worker is not None:
            entry.worker.cancel.set()
        else:
            entry.status = "paused"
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
        if entry is None or entry.active or entry.status not in RESUMABLE:
            return False
        # A close/cancel may arrive just after the manifest was committed, before the success
        # signal was delivered. Recognize that narrow window without re-encoding its result.
        try:
            committed = load_job(entry.directory)
            already_saved = committed.status == "completed" and entry.kind == "run"
            if committed.status == "completed" and entry.kind == "edit":
                intent = json.loads(
                    (entry.directory / "pending-edit.json").read_text(encoding="utf8")
                )
                already_saved = edit_matches(committed, intent)
            if already_saved:
                self._on_success(job_id, committed)
                self._persist()
                self.finished.emit(job_id)
                return True
        except (OSError, ValueError, KeyError, TypeError, WorkflowError):
            pass
        if entry.kind == "edit":
            try:
                result, segments = self._pending_edit(entry.directory)
            except (OSError, ValueError, KeyError, TypeError, WorkflowError):
                return False
            entry.task = self._edit_task(result, segments)
        else:
            entry.task = self._run_task(entry)
        entry.status = "queued"
        entry.restored = False
        entry.stop_requested = False
        entry.error = None
        entry.result = None
        entry.resuming = True
        entry.log = []
        entry.message = ("queue.queued", {})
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
                entry.step_progress.stop("cancelled")
                if entry.worker is not None:
                    entry.worker.cancel.set()
                else:
                    entry.status = "paused"
        self._persist()

    # ----- persistence ---------------------------------------------------------------
    def _persist(self) -> None:
        self._save_timer.stop()
        keep = [
            entry.directory
            for entry in self.ordered()
            if entry.active or entry.status in {"paused", "failed"}
        ]
        records = {
            str(entry.directory): {
                "kind": entry.kind,
                "stage": entry.stage,
                "states": entry.states,
                "percent": entry.percent,
                "steps": entry.step_progress.snapshot(),
            }
            for entry in self.ordered()
            if entry.directory in keep
        }
        try:
            self.store.save(keep, records)
        except OSError:
            pass

    def restore(self) -> int:
        """Offer jobs left unfinished by the previous session as paused entries."""
        restored = 0
        records = self.store.load_records()
        for saved in records:
            directory = Path(saved["dir"])
            if directory.name in self.entries:
                continue
            try:
                result = load_job(directory)
            except WorkflowError:
                continue
            kind = "edit" if saved.get("kind") == "edit" else "run"
            if result.status == "completed" and kind == "run":
                continue
            segments = None
            if kind == "edit":
                try:
                    result, segments = self._pending_edit(directory)
                except (OSError, ValueError, KeyError, TypeError, WorkflowError):
                    continue
            entry = JobEntry(
                directory.name, directory, result.task_name, result.info, result.options
            )
            entry.status = "paused"
            entry.kind = kind
            entry.created_at = result.created_at
            entry.restored = True
            stage = saved.get("stage", result.stage)
            entry.stage = stage if stage in STEPS else "options"
            states = saved.get("states")
            if isinstance(states, dict):
                entry.states = {
                    step: (
                        "cancelled"
                        if states.get(step) == "running"
                        else states.get(step, "waiting")
                    )
                    for step in STEPS
                }
            else:
                entry.states = initial_states()
                for step in result.timings:
                    if step in STEPS:
                        entry.states[step] = "done"
                entry.states[entry.stage] = "cancelled"
            entry.step_progress.restore(result.timings, entry.states)
            entry.step_progress.restore_snapshot(saved.get("steps", {}))
            entry.percent = (
                entry.step_progress.steps[entry.stage].percent if saved.get("steps") else None
            )
            entry.resuming = True
            entry.message = ("queue.interrupted", {})
            entry.task = (
                self._edit_task(result, segments) if kind == "edit" else self._run_task(entry)
            )
            self.entries[entry.job_id] = entry
            self.order.append(entry.job_id)
            restored += 1
        if records:
            self._order_changed()
        return restored

    @staticmethod
    def _pending_edit(directory):
        result = load_job(directory)
        data = json.loads((directory / "pending-edit.json").read_text(encoding="utf8"))
        if (
            data.get("version") != 1
            or data["base_revision"] != str(result.json_path)
            or data["base_export"] != str(result.export_path)
        ):
            raise ValueError("Edit already committed or its base revision changed")
        segments = [Segment(**item) for item in data["segments"]]
        for index, cue in enumerate(segments, 1):
            cue.validate(index)
        return replace(result, options=read_options(data["options"])), segments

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
        if not entry.resuming:
            entry.step_progress.observe(Progress(entry.stage))
        job_id, gate, task = entry.job_id, self.gate, entry.task

        def run(report, cancel):
            with job_context(gate, job_id):
                return task(report, cancel)

        thread = QThread(self)
        thread.setProperty("job_id", job_id)
        worker = Worker(job_id, 0, run)
        worker.moveToThread(thread)
        entry.worker, entry.thread = worker, thread
        thread.started.connect(worker.run)
        worker.progress.connect(self._worker_progress)
        worker.succeeded.connect(self._worker_success)
        worker.failed.connect(self._worker_failure)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._worker_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._persist()
        self.changed.emit()
        self.progress.emit(job_id)
        thread.start()

    # ----- worker callbacks (Qt main thread) -----------------------------------------
    @Slot(str, int, object)
    def _worker_progress(self, job_id, token, event):
        self._on_progress(job_id, event)

    @Slot(str, int, object)
    def _worker_success(self, job_id, token, value):
        self._on_success(job_id, value)

    @Slot(str, int, object)
    def _worker_failure(self, job_id, token, error):
        self._on_failure(job_id, error)

    @Slot()
    def _worker_thread_finished(self):
        self._on_thread_finished(self.sender().property("job_id"))

    def _set_message(self, entry: JobEntry, key: str, params: dict) -> None:
        entry.message = (key, params)
        record_message(entry.log, entry.message)

    def _on_progress(self, job_id: str, event: Progress) -> None:
        entry = self.entry(job_id)
        if entry is None:
            return
        if entry.stop_requested:
            if event.message == "asr.cancel_pending":
                self._set_message(entry, event.message, dict(event.params))
                self.progress.emit(job_id)
            return
        entry.states[event.stage] = event.state
        entry.step_progress.observe(event)
        if event.state == "running":
            entry.stage = event.stage
        if event.message:
            self._set_message(entry, event.message, dict(event.params))
        entry.percent = entry.step_progress.steps[entry.stage].percent
        if not self._save_timer.isActive():
            self._save_timer.start()
        self.progress.emit(job_id)

    def _on_success(self, job_id: str, value: object) -> None:
        entry = self.entry(job_id)
        if entry is None:
            return
        entry.result = value
        entry.error = None
        entry.status = "completed"
        if entry.kind == "edit":
            try:
                (entry.directory / "pending-edit.json").unlink(missing_ok=True)
            except OSError:
                pass  # The committed manifest remains authoritative on the next startup.
        if isinstance(value, JobResult):
            entry.directory = value.output_dir
        if entry.kind == "edit":
            entry.states["subtitles"] = "done"
        entry.states["complete"] = "done"
        entry.step_progress.observe(Progress("complete", "done", 100))
        if isinstance(value, JobResult):
            for step, meter in entry.step_progress.steps.items():
                if meter.known and entry.states.get(step) == "done":
                    value.timings[step] = round(
                        max(value.timings.get(step, 0), meter.elapsed(entry.step_progress.clock())),
                        3,
                    )
            try:
                write_manifest(value, "completed")
            except OSError:
                pass  # Pipeline has already committed the artifact; timing enrichment is optional.
        entry.step_progress.restore(
            value.timings if isinstance(value, JobResult) else {}, entry.states
        )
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
        entry.step_progress.stop("cancelled" if cancelled else "error")
        if cancelled:
            entry.status = "paused"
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
            entry.step_progress.stop("error")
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
