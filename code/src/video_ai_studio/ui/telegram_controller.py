"""Qt bridge: Telegram I/O stays in workers; queue operations stay on the UI thread."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot

from video_ai_studio.domain.workflow import JobResult, Options, WorkflowError, check_cancel
from video_ai_studio.providers.telegram import TelegramAPI
from video_ai_studio.services.publishing import post_video
from video_ai_studio.services.telegram import TelegramEngine
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import load_job, read_options, write_json, write_manifest
from video_ai_studio.storage.telegram import TelegramStore
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.worker import Worker


class TelegramController(QObject):
    changed = Signal()
    submit_requested = Signal(object)
    control_requested = Signal(str, str)

    def __init__(
        self,
        manager,
        licensing,
        root,
        parent=None,
        *,
        store=None,
        api_factory=TelegramAPI,
        social=None,
    ):
        super().__init__(parent)
        self.manager, self.licensing, self.root = manager, licensing, Path(root)
        self.store = store or TelegramStore(root)
        self.api_factory = api_factory
        self.social = social
        self.engine = None
        self.worker = self.thread_handle = None
        self.probes = {}
        self.pending = []
        self.status = ("telegram.stopped", {})
        if self.store.load_error:
            self.status = (self.store.load_error.key, self.store.load_error.params)
        self.pair_code = self.username = ""
        self._last_snapshots = {}
        self._paused_requests = set()
        self._shutting_down = False
        self.submit_requested.connect(self._submit)
        self.control_requested.connect(self._control)
        self.timer = QTimer(self)
        self.timer.setInterval(1500)
        self.timer.timeout.connect(self.sync_jobs)
        self.timer.start()
        manager.finished.connect(lambda _: self.sync_jobs())

    @property
    def running(self):
        return self.thread_handle is not None

    @property
    def busy(self):
        return self.running or bool(self.probes)

    def bot_text(self, key, **params):
        return translate(self.store.settings.language, key).format(**params)

    def defaults(self):
        settings = load_settings(self.root)
        return Options(
            target_language=settings.target_language,
            whisper_model=settings.whisper_model,
            ollama_model=settings.ollama_model,
            subtitle_style="overlay",
        )

    def configure(self, settings):
        if self.busy:
            raise WorkflowError("telegram.stop_before_edit")
        # Token rotation is verified against getMe before an owner is reused.
        self.store.save_settings(settings)
        self.changed.emit()

    def start(self):
        if self.busy or self._shutting_down:
            return
        try:
            self.licensing.require_access()
            settings = replace(self.store.settings, enabled=True)
            settings.validate()
            self.store.save_settings(settings)
            api = self.api_factory(settings.token)
            publishing = None
            if self.social is not None:
                from video_ai_studio.services.telegram_publishing import TelegramPublishing

                publishing = TelegramPublishing(self.store, api, self.social.engine, self.bot_text)
            self.engine = TelegramEngine(
                self.store,
                api,
                self.bot_text,
                self.defaults,
                self.submit_requested.emit,
                self.control_requested.emit,
                gate=self.manager.gate,
                authorize=self.licensing.require_access,
                publishing=publishing,
            )
            thread = QThread(self)
            worker = Worker("telegram", 0, self.engine.run)
            self.thread_handle, self.worker = thread, worker
            worker.moveToThread(thread)
            thread.started.connect(worker.run)
            worker.progress.connect(self._progress)
            worker.failed.connect(self._failed)
            worker.finished.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            thread.finished.connect(self._finished)
            thread.finished.connect(thread.deleteLater)
            self.status = ("telegram.connecting", {})
            self._last_snapshots.clear()
            thread.start()
        except WorkflowError as error:
            self.status = (error.key, error.params)
        self.changed.emit()

    def stop(self, *, disable=False):
        if self.worker:
            self.worker.cancel.set()
        for worker, _ in self.probes.values():
            worker.cancel.set()
        self.pending.clear()
        if disable:
            try:
                self.store.save_settings(replace(self.store.settings, enabled=False))
            except WorkflowError as error:
                self.status = (error.key, error.params)
        self.changed.emit()

    def shutdown(self):
        self._shutting_down = True
        self.timer.stop()
        self.stop()

    @Slot(str, int, object)
    def _progress(self, kind, token, event):
        self.status = (event.message, event.params)
        if event.message == "telegram.pair_ready":
            self.pair_code = event.params["code"]
            self.username = event.params["username"]
        elif event.message == "telegram.connected":
            self.pair_code = ""
            self.username = self.store.settings.username
        self.changed.emit()

    @Slot(str, int, object)
    def _failed(self, kind, token, error):
        self.status = (error.key, error.params)
        self.changed.emit()

    @Slot()
    def _finished(self):
        self.thread_handle = self.worker = None
        self.pair_code = ""
        if self.status[0] in {"telegram.connecting", "telegram.connected", "telegram.pair_ready"}:
            self.status = ("telegram.stopped", {})
        self.changed.emit()

    @Slot(object)
    def _submit(self, row):
        if not self.running or self._shutting_down:
            return
        identifier = row["id"]
        if identifier in self.pending:
            return
        self.pending.append(identifier)
        self._next_probe()

    def _next_probe(self):
        if self.probes or not self.pending or not self.running or self._shutting_down:
            return
        identifier = self.pending.pop(0)
        request = self.store.requests.get(identifier)
        if request is None or not self.engine._owned(request):
            return
        existing = self.manager.entry(request.job_id)
        if existing:
            if existing.status in {"paused", "failed", "cancelled"}:
                self.manager.resume(request.job_id)
            self.sync_jobs()
            self._next_probe()
            return

        def prepare(report, cancel):
            self.licensing.require_access()
            options = read_options(request.to_dict()["options"])
            options.validate()
            directory = (
                Path(request.directory)
                if request.directory
                else load_settings(self.root).output_dir / request.job_id
            )
            directory = directory.resolve()
            if directory.name != request.job_id:
                raise WorkflowError("telegram.storage_error")
            directory.mkdir(parents=True, exist_ok=True)
            self.store.update(identifier, directory=str(directory))
            origin = directory / "telegram-origin.json"
            if origin.exists():
                import json

                identity = json.loads(origin.read_text(encoding="utf8"))
                if identity != {
                    "request": identifier,
                    "bot": request.bot_id,
                    "owner": request.owner_id,
                }:
                    raise WorkflowError("telegram.storage_error")
            else:
                write_json(
                    origin,
                    {"request": identifier, "bot": request.bot_id, "owner": request.owner_id},
                )
            if (directory / "job.json").is_file():
                previous = load_job(directory)
                if previous.options != options or previous.info.url != request.url:
                    raise WorkflowError("telegram.storage_error")
                return previous
            info = self.manager.pipeline.downloader.probe(request.url, cancel)
            check_cancel(cancel)
            result = JobResult(info, options, directory, directory / "source")
            write_manifest(result, "queued")
            return result

        thread = QThread(self)
        worker = Worker("telegram_probe/" + identifier, 0, prepare)
        self.probes[identifier] = worker, thread
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.succeeded.connect(self._probe_success)
        worker.failed.connect(self._probe_failure)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._probe_thread_finished)
        thread.finished.connect(thread.deleteLater)
        thread.start()

    def _prepared(self, identifier, result):
        if self._shutting_down or not self.running or self.worker.cancel.is_set():
            self.store.update(identifier, phase="paused", dirty=True)
            return
        request = self.store.requests.get(identifier)
        if request is None or identifier in self._paused_requests:
            return
        if result.status == "completed":
            self.engine.notify(
                identifier,
                phase="completed",
                directory=str(result.output_dir),
                artifact=str(post_video(result) or ""),
                percent=100,
                error="",
                title=result.task_name[:200],
                post_segments=str(result.json_path or ""),
            )
        else:
            try:
                self.licensing.require_access()
                self.manager.enqueue(result.info, result.options, resume_dir=result.output_dir)
                self.sync_jobs()
            except (WorkflowError, OSError) as error:
                self._probe_failed(identifier, error)

    def _probe_failed(self, identifier, error):
        if self.engine:
            key = error.key if isinstance(error, WorkflowError) else "telegram.probe_error"
            params = error.params if isinstance(error, WorkflowError) else {}
            phase = "paused" if key == "status.cancelled" else "failed"
            self.engine.notify(identifier, phase=phase, error=self.bot_text(key, **params))

    def _probe_finished(self, identifier):
        self.probes.pop(identifier, None)
        self._next_probe()
        self.changed.emit()

    @Slot(str, int, object)
    def _probe_success(self, kind, token, result):
        identifier = kind.partition("/")[2]
        if result is None:
            if self.engine:
                self.engine.notify(identifier, phase="paused")
        else:
            self._prepared(identifier, result)

    @Slot(str, int, object)
    def _probe_failure(self, kind, token, error):
        self._probe_failed(kind.partition("/")[2], error)

    @Slot()
    def _probe_thread_finished(self):
        thread = self.sender()
        identifier = next(
            (i for i, (_, candidate) in self.probes.items() if candidate is thread), None
        )
        if identifier is not None:
            self._probe_finished(identifier)

    @Slot(str, str)
    def _control(self, identifier, action):
        if not self.running or self._shutting_down:
            return
        request = self.store.requests.get(identifier)
        if request is None or not self.engine._owned(request):
            return
        entry = self.manager.entry(request.job_id)
        if action == "pause":
            self._paused_requests.add(identifier)
            if identifier in self.probes:
                self.probes[identifier][0].cancel.set()
            self.pending = [i for i in self.pending if i != identifier]
            self.engine.notify(identifier, phase="paused")
            if entry:
                self.manager.cancel(entry.job_id)
        elif action == "resume":
            self._paused_requests.discard(identifier)
            self.licensing.require_access()
            if entry:
                self.manager.resume(entry.job_id)
                self.sync_jobs()
            else:
                self.engine.notify(identifier, phase="starting", error="")
                self._submit(request.to_dict())
        elif action == "restore":
            if entry:
                self.sync_jobs()
            elif request.directory:
                # Inspect a committed result on a worker. An unfinished run is
                # offered as paused and only resumes on the owner's button.
                self._restore_result(identifier)
            else:
                self.engine.notify(identifier, phase="paused")

    def _restore_result(self, identifier):
        request = self.store.requests[identifier]
        thread = QThread(self)

        def inspect(report, cancel):
            import json

            check_cancel(cancel)
            directory = Path(request.directory).resolve()
            origin = json.loads((directory / "telegram-origin.json").read_text(encoding="utf8"))
            if directory.name != request.job_id or origin != {
                "request": identifier,
                "bot": request.bot_id,
                "owner": request.owner_id,
            }:
                raise WorkflowError("telegram.storage_error")
            result = load_job(directory)
            return result if result.status == "completed" else None

        worker = Worker("telegram_restore/" + identifier, 0, inspect)
        self.probes[identifier] = worker, thread
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.succeeded.connect(self._probe_success)
        worker.failed.connect(self._probe_failure)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._probe_thread_finished)
        thread.finished.connect(thread.deleteLater)
        thread.start()

    @Slot()
    def sync_jobs(self):
        if not self.running or not self.engine:
            return
        for identifier, request in list(self.store.requests.items()):
            if not self.engine._owned(request):
                continue
            entry = self.manager.entry(request.job_id)
            if entry is None:
                if (
                    request.phase in {"running", "queued"}
                    and identifier in self._last_snapshots
                    and self._last_snapshots[identifier] != {"gone": True}
                ):
                    self._last_snapshots[identifier] = {"gone": True}
                    self.engine.notify(identifier, phase="paused")
                continue
            snapshot = {
                "title": entry.title[:200],
                "phase": entry.status,
                "stage": entry.stage,
                "percent": entry.percent,
                "directory": str(entry.directory),
                "error": "",
            }
            if entry.error:
                snapshot["error"] = self.bot_text(entry.error.key, **entry.error.params)
            if entry.result is not None and entry.status == "completed":
                snapshot["artifact"] = str(post_video(entry.result) or "")
                snapshot["post_segments"] = str(entry.result.json_path or "")
            if snapshot != self._last_snapshots.get(identifier):
                self._last_snapshots[identifier] = snapshot
                self.engine.notify(identifier, **snapshot)
