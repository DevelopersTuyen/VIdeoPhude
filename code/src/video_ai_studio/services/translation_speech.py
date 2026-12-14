"""Bounded speech caching while subsequent translation batches are being produced."""

from dataclasses import replace
from queue import Empty, Full, Queue, SimpleQueue
from threading import Event, Thread

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.media.audio import _groups, prefetch_narration
from video_ai_studio.services.job_queue import inherited_job_context, stage_slot


class _Cancellation:
    def __init__(self, parent, local):
        self.parent, self.local = parent, local

    def is_set(self):
        return self.parent.is_set() or self.local.is_set()


class TranslationSpeech:
    """One coordinator, at most two queued batches, existing bounded TTS workers.

    Only the calling pipeline thread reports progress. Speech failures are raised at
    finish, allowing translation to commit first. Cancellation joins every child.
    """

    def __init__(self, segments, language, options, speech, cache, report, cancel):
        self.language, self.options, self.speech, self.cache = language, options, speech, cache
        self.report, self.cancel = report, cancel
        self._abort = Event()
        self._stop = _Cancellation(cancel, self._abort)
        self._pending = Queue(maxsize=2)
        self._events = SimpleQueue()
        self._error = None
        self._texts = {}
        self._cursor = 0
        self._translation_percent = 0
        self._voice_count = 0
        self._groups = _groups(segments)
        anchors = {cue.id for cue in self._groups}
        self._members = []
        for cue in sorted(segments, key=lambda item: (item.start, item.end)):
            if cue.id in anchors:
                self._members.append([])
            self._members[-1].append(cue.id)
        self._context = inherited_job_context()
        self._thread = Thread(target=self._run, name="translation-speech")

    def __enter__(self):
        self.report(Progress("translate", message="voice.prefetch_started"))
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._abort.set()
        while self._thread.is_alive():
            self._thread.join(0.05)

    def drain(self):
        while True:
            try:
                event = self._events.get_nowait()
            except Empty:
                return
            if event.message == "voice.prefetch_progress":
                self._voice_count = max(self._voice_count, event.params["count"])
                event = replace(event, percent=self._percent())
            self.report(event)

    def _percent(self):
        voice_percent = self._voice_count * 100 // len(self._groups) if self._groups else 100
        return min(99, (self._translation_percent + voice_percent) // 2)

    def relay(self, event):
        self.drain()
        if event.percent is not None:
            self._translation_percent = max(self._translation_percent, event.percent)
        # Count both workloads; 100 is reserved for successful completion of both.
        self.report(replace(event, percent=self._percent() if event.percent is not None else None))

    def _put(self, batch):
        while self._thread.is_alive():
            check_cancel(self.cancel)
            self.drain()
            if self._error is not None:
                return
            try:
                self._pending.put(batch, timeout=0.05)
                return
            except Full:
                continue

    def add(self, segments):
        self.drain()
        self._texts.update((cue.id, cue.text) for cue in segments)
        batch = []
        while self._cursor < len(self._groups):
            members = self._members[self._cursor]
            if not all(identifier in self._texts for identifier in members):
                break
            batch.append(
                replace(self._groups[self._cursor], text=" ".join(self._texts[i] for i in members))
            )
            self._cursor += 1
            if len(batch) == 8:
                self._put(batch)
                batch = []
        if batch:
            self._put(batch)

    def finish(self):
        self._translation_percent = 100
        self._put(None)
        if self._thread.is_alive():
            self.report(
                Progress("translate", percent=self._percent(), message="voice.prefetch_waiting")
            )
        while self._thread.is_alive():
            check_cancel(self.cancel)
            self.drain()
            self._thread.join(0.05)
        self.drain()
        check_cancel(self.cancel)
        if self._error is not None:
            raise self._error

    def _run(self):
        completed = 0
        try:
            with self._context:
                while not self._stop.is_set():
                    try:
                        batch = self._pending.get(timeout=0.1)
                    except Empty:
                        continue
                    if batch is None:
                        return

                    def progress(event):
                        if event.message == "voice.progress":
                            event = replace(
                                event,
                                message="voice.prefetch_progress",
                                params={
                                    "count": completed + event.params["count"],
                                    "total": len(self._groups),
                                },
                            )
                        self._events.put(
                            replace(event, stage="translate", percent=None, waiting=False)
                        )

                    with stage_slot("narration", self._stop, progress, "translate"):
                        prefetch_narration(
                            batch,
                            self.language,
                            self.options,
                            self.speech,
                            self.cache,
                            progress,
                            self._stop,
                        )
                    completed += len(batch)
                    self._events.put(
                        Progress(
                            "translate",
                            message="voice.prefetch_progress",
                            params={"count": completed, "total": len(self._groups)},
                        )
                    )
        except Exception as error:  # noqa: BLE001 - propagated on the pipeline thread
            if isinstance(error, WorkflowError) and error.key.endswith("_group"):
                error = WorkflowError(
                    error.key,
                    **(
                        error.params
                        | {
                            "count": completed + error.params["count"],
                            "completed": completed + error.params["completed"],
                            "total": len(self._groups),
                        }
                    ),
                )
            self._error = error
