"""Background job queue core: shared resource slots, queue persistence, log rules.

Several jobs may run at once, but each processing stage uses a limited resource:
two downloads can overlap, while speech recognition, Ollama translation, Edge narration
and FFmpeg export run one job at a time. A waiting stage is granted in queue order, so
dragging a video up the list also moves it ahead for the next free resource.
No Qt here: the UI layer owns threads and signals.
"""

import json
import threading
from collections import Counter
from collections.abc import Callable
from contextlib import contextmanager, nullcontext
from pathlib import Path
from threading import Condition, Event

from video_ai_studio.domain.workflow import Cancelled, Progress
from video_ai_studio.storage.jobs import write_json

# Concurrent users per resource. Measured costs: Whisper and FFmpeg saturate the CPU,
# Ollama serves one model, and Edge drops more requests when narrations overlap.
RESOURCE_LIMITS = {"download": 2, "transcribe": 1, "translate": 1, "narration": 1, "export": 1}
# Jobs that may hold a worker thread at once (each mostly waits on a different resource).
MAX_ACTIVE_JOBS = 3

# Progress messages: retries only update the status line; repeated progress keys
# rewrite one log line instead of adding hundreds.
STATUS_ONLY = frozenset({"voice.retry"})
COLLAPSED = frozenset(
    {
        "voice.progress",
        "voice.aligning",
        "voice.prefetch_progress",
        "asr.recognized",
        "asr.loading_wait",
        "asr.audio_wait",
        "asr.segment_wait",
        "asr.cancel_pending",
    }
)


def record_message(log: list, message: tuple) -> str:
    """Apply the log rules in place; returns "skip", "replace" or "append"."""
    key = message[0]
    if key in STATUS_ONLY or (log and log[-1] == message):
        return "skip"
    if key in COLLAPSED and log and log[-1][0] == key:
        log[-1] = message
        return "replace"
    log.append(message)
    return "append"


class ResourceGate:
    """Counting slots per resource; the waiting job earliest in queue order goes first."""

    def __init__(self, limits: dict[str, int] | None = None):
        self.limits = dict(RESOURCE_LIMITS if limits is None else limits)
        self._condition = Condition()
        self._used: Counter = Counter()
        self._waiting: dict[str, set[str]] = {name: set() for name in self.limits}
        self._order: dict[str, int] = {}

    def set_order(self, job_ids: list[str]) -> None:
        with self._condition:
            self._order = {job_id: index for index, job_id in enumerate(job_ids)}
            self._condition.notify_all()

    def in_use(self, resource: str) -> int:
        with self._condition:
            return self._used[resource]

    def _first(self, resource: str) -> str:
        return min(self._waiting[resource], key=lambda job: (self._order.get(job, 1 << 30), job))

    @contextmanager
    def slot(self, resource: str, job_id: str, cancel: Event, on_wait: Callable | None = None):
        limit = self.limits.get(resource)
        if limit is None:
            yield
            return
        announced = False
        with self._condition:
            self._waiting[resource].add(job_id)
        try:
            while True:
                with self._condition:
                    if cancel.is_set():
                        raise Cancelled()
                    if self._used[resource] < limit and self._first(resource) == job_id:
                        self._waiting[resource].discard(job_id)
                        self._used[resource] += 1
                        break
                if not announced and on_wait is not None:
                    announced = True
                    on_wait()  # outside the lock: it may emit UI signals
                with self._condition:
                    self._condition.wait(0.1)
        finally:
            with self._condition:
                self._waiting[resource].discard(job_id)
                self._condition.notify_all()
        try:
            yield
        finally:
            with self._condition:
                self._used[resource] -= 1
                self._condition.notify_all()


_local = threading.local()


@contextmanager
def job_context(gate: ResourceGate, job_id: str):
    """Bind the current worker thread to a gate so pipeline stages wait for their slot."""
    previous = getattr(_local, "context", None)
    _local.context = (gate, job_id)
    try:
        yield
    finally:
        _local.context = previous


@contextmanager
def stage_slot(resource: str, cancel: Event, report=None, stage: str | None = None):
    """Hold `resource` while a stage runs; a no-op outside the background queue."""
    context = getattr(_local, "context", None)
    if context is None:
        yield
        return
    gate, job_id = context
    waited = False

    def waiting():
        nonlocal waited
        waited = True
        if report is not None:
            report(Progress(stage or resource, message=f"queue.waiting_{resource}", waiting=True))

    with gate.slot(resource, job_id, cancel, waiting):
        if report is not None and waited:
            report(Progress(stage or resource, message="queue.resource_ready"))
        yield


def inherited_job_context():
    """Capture the caller's queue identity for entry on a child worker thread."""
    context = getattr(_local, "context", None)
    return job_context(*context) if context is not None else nullcontext()


class QueueStore:
    """Unfinished jobs and their order, kept so a later launch can continue them."""

    VERSION = 1

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> list[Path]:
        return [Path(item["dir"]) for item in self.load_records()]

    def load_records(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("version") != self.VERSION or not isinstance(data.get("jobs"), list):
                return []
            return [
                item
                for item in data["jobs"]
                if isinstance(item, dict) and isinstance(item.get("dir"), str)
            ]
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            return []

    def save(self, directories: list[Path], records: dict | None = None) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_json(
            self.path,
            {
                "version": self.VERSION,
                "jobs": [
                    {"dir": str(path), **(records or {}).get(str(path), {})} for path in directories
                ],
            },
        )
