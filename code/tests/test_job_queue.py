"""Background job queue: resource slots, priority, pause/resume, restart recovery, UI."""

import json
import os
import time
from threading import Event, Thread

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtWidgets import QApplication
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

import video_ai_studio.ui.main_window as main_window_module
from video_ai_studio.domain.workflow import STEPS, Cancelled, Options, VideoInfo, check_cancel
from video_ai_studio.services.job_queue import (
    QueueStore,
    ResourceGate,
    job_context,
    record_message,
    stage_slot,
)
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import list_jobs, load_job
from video_ai_studio.ui.i18n import TRANSLATIONS, translate
from video_ai_studio.ui.job_manager import JobManager
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.tasks_dialog import TasksDialog

OPTIONS = Options(embed_subtitles=False)


@pytest.mark.parametrize("max_active", [0, 1])
def test_shutdown_cancels_queued_and_running_reexports_without_changing_saved_revision(
    app, tmp_path, monkeypatch, max_active
):
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    result = pipeline.run(
        VideoInfo("https://example.com/source", "Fake"), OPTIONS, lambda e: None, Event()
    )
    before = (result.output_dir / "job.json").read_bytes()
    started, received_cancel = Event(), Event()

    def exporting(result, segments, report, cancel):
        started.set()
        if cancel.wait(5):
            received_cancel.set()
        check_cancel(cancel)
        pytest.fail("Re-export was not cancelled by shutdown")

    monkeypatch.setattr(pipeline, "save_edits", exporting)
    manager = JobManager(pipeline, tmp_path, max_active=max_active)
    job_id = manager.enqueue_edit(result, result.segments)
    try:
        if max_active:
            wait_for(app, started.is_set)
        manager.shutdown()
        wait_for(app, lambda: not manager.any_threads())
        assert manager.entry(job_id).status == "paused"
        assert received_cancel.is_set() == bool(max_active)
        assert (result.output_dir / "job.json").read_bytes() == before
        assert manager.store.load() == [result.output_dir]
        assert (result.output_dir / "pending-edit.json").is_file()
    finally:
        manager.cancel_all()
        wait_for(app, lambda: not manager.any_threads())


def test_resume_from_failure_signal_waits_for_old_thread_and_reuses_checkpoint(app, tmp_path):
    transcriber = GatedTranscriber()
    pipeline = Pipeline(tmp_path, StubDownloader(), transcriber, StubTranslator())
    manager = JobManager(pipeline, tmp_path, max_active=1)
    job_id = manager.enqueue(VideoInfo("https://example.com/source", "Fake"), OPTIONS)
    resumed = []

    def resume_during_cleanup():
        entry = manager.entry(job_id)
        if entry.status == "paused" and not resumed:
            assert entry.thread is not None
            transcriber.release.set()
            resumed.append(manager.resume(job_id))

    manager.changed.connect(resume_during_cleanup)
    try:
        wait_for(app, lambda: bool(transcriber.started))
        manager.cancel(job_id)
        wait_for(
            app, lambda: not manager.any_threads() and manager.entry(job_id).status == "completed"
        )
        assert resumed == [True]
        assert len(transcriber.started) == 2
        assert pipeline.downloader.downloads == 1
        assert manager.entry(job_id).error is None
    finally:
        manager.changed.disconnect(resume_during_cleanup)
        transcriber.release.set()
        manager.cancel_all()
        wait_for(app, lambda: not manager.any_threads())


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def text(key, **params):
    return translate("vi", key).format(**params)


class GatedTranscriber(StubTranscriber):
    """Blocks inside transcription until released, recording overlap between jobs."""

    def __init__(self):
        super().__init__()
        self.release = Event()
        self.started = []
        self.active = self.peak = 0

    def transcribe(self, video, options, settings, report, cancel):
        self.started.append(video.parent.name)
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            while not self.release.wait(0.01):
                check_cancel(cancel)
            return super().transcribe(video, options, settings, report, cancel)
        finally:
            self.active -= 1


def make_pipeline(tmp_path, transcriber=None):
    return Pipeline(tmp_path, StubDownloader(), transcriber or StubTranscriber(), StubTranslator())


def info(name):
    return VideoInfo(f"https://example.com/{name}.mp4", f"Video {name}", 3, "Test")


# ----- core (no Qt) -------------------------------------------------------------------
def test_gate_limits_resource_and_grants_in_queue_order():
    gate = ResourceGate({"translate": 1})
    gate.set_order(["a", "c", "b"])
    got, waited, hold = [], [], Event()

    def worker(job):
        with gate.slot("translate", job, Event(), lambda: waited.append(job)):
            got.append(job)
            if job == "a":
                hold.wait(2)

    first = Thread(target=worker, args=("a",))
    first.start()
    while gate.in_use("translate") == 0:
        time.sleep(0.005)
    others = [Thread(target=worker, args=(job,)) for job in ("b", "c")]
    for thread in others:
        thread.start()
    time.sleep(0.15)
    assert got == ["a"] and sorted(waited) == ["b", "c"]
    hold.set()
    for thread in (first, *others):
        thread.join(3)
    # "c" is ahead of "b" in queue order, so it gets the slot first.
    assert got == ["a", "c", "b"] and gate.in_use("translate") == 0


def test_gate_wait_is_cancellable_and_frees_nothing_it_never_held():
    gate = ResourceGate({"export": 1})
    cancel = Event()
    with gate.slot("export", "a", Event()):
        timer = Thread(target=lambda: (time.sleep(0.05), cancel.set()))
        timer.start()
        with pytest.raises(Cancelled):
            with gate.slot("export", "b", cancel):
                pass
        timer.join()
        assert gate.in_use("export") == 1
    assert gate.in_use("export") == 0


def test_stage_slot_only_waits_inside_a_job_context():
    gate = ResourceGate({"download": 1})
    events = []
    with stage_slot("download", Event(), events.append):
        pass  # no context: no gate involved
    with job_context(gate, "a"):
        with stage_slot("download", Event(), events.append, "download"):
            assert gate.in_use("download") == 1
    assert gate.in_use("download") == 0 and events == []


def test_log_rules_and_queue_store(tmp_path):
    log = []
    assert record_message(log, ("voice.retry", {})) == "skip"
    assert record_message(log, ("progress.export", {})) == "append"
    assert record_message(log, ("progress.export", {})) == "skip"
    assert record_message(log, ("voice.progress", {"count": 1})) == "append"
    assert record_message(log, ("voice.progress", {"count": 2})) == "replace"
    assert log == [("progress.export", {}), ("voice.progress", {"count": 2})]
    store = QueueStore(tmp_path / "cache" / "queue.json")
    assert store.load() == []
    store.save([tmp_path / "Thư mục a", tmp_path / "b"])
    assert store.load() == [tmp_path / "Thư mục a", tmp_path / "b"]
    store.path.write_text("{broken", encoding="utf-8")
    assert store.load() == []


def test_queue_text_exists_in_both_languages():
    prefixes = ("queue.", "tray.", "close.")
    vi = {key for key in TRANSLATIONS["vi"] if key.startswith(prefixes)}
    en = {key for key in TRANSLATIONS["en"] if key.startswith(prefixes)}
    assert vi == en and len(vi) > 40
    for resource in ("download", "transcribe", "translate", "narration", "export"):
        assert f"queue.waiting_{resource}" in vi


# ----- JobManager -----------------------------------------------------------------------
def test_two_jobs_overlap_but_share_one_transcription_slot(app, tmp_path):
    transcriber = GatedTranscriber()
    manager = JobManager(make_pipeline(tmp_path, transcriber), tmp_path)
    first = manager.enqueue(info("a"), OPTIONS)
    second = manager.enqueue(info("b"), OPTIONS)
    assert (tmp_path / "output" / first / "job.json").is_file()  # listed in History at once
    # Downloads overlap, so whichever finishes first may take the free transcription slot
    # (queue order only ranks jobs that are waiting at the same time). The other must wait.
    wait_for(app, lambda: len(transcriber.started) == 1)
    holder = transcriber.started[0]
    waiting = second if holder == first else first
    wait_for(app, lambda: manager.entry(waiting).message[0] == "queue.waiting_transcribe")
    assert manager.entry(waiting).states["download"] == "done"  # downloads ran in parallel
    assert transcriber.active == 1
    assert manager.active_count() == 2
    statuses = {job["directory"].name: job["status"] for job in list_jobs(tmp_path / "output")}
    assert statuses == {first: "running", second: "running"}
    transcriber.release.set()
    wait_for(app, lambda: not manager.any_threads() and not manager.any_active())
    assert transcriber.peak == 1
    assert {manager.entry(job).status for job in (first, second)} == {"completed"}
    assert all(load_job(tmp_path / "output" / job).status == "completed" for job in (first, second))
    assert json.loads((tmp_path / "cache" / "queue.json").read_text(encoding="utf-8"))["jobs"] == []


def test_dragged_order_decides_which_queued_job_starts_next(app, tmp_path):
    transcriber = GatedTranscriber()
    manager = JobManager(make_pipeline(tmp_path, transcriber), tmp_path, max_active=1)
    a = manager.enqueue(info("a"), OPTIONS)
    b = manager.enqueue(info("b"), OPTIONS)
    c = manager.enqueue(info("c"), OPTIONS)
    wait_for(app, lambda: transcriber.started == [a])
    assert manager.position(b) == 1 and manager.position(c) == 2
    dialog = TasksDialog(manager, text)
    try:
        dialog.sort_selector.setCurrentIndex(dialog.sort_selector.findData("priority"))
        # Simulate the drop: move "c" above "b" in the list widget.
        item = dialog.list.takeItem(2)
        dialog.list.insertItem(1, item)
        dialog._apply_order()
        assert manager.order == [a, c, b]
        assert manager.position(c) == 1
        transcriber.release.set()
        wait_for(app, lambda: not manager.any_active() and not manager.any_threads())
        assert transcriber.started == [a, c, b]
        assert dialog.list.count() == 3
        assert all(
            text("queue.status.completed") in dialog.list.item(row).text() for row in range(3)
        )
    finally:
        dialog.deleteLater()


def test_pause_resume_continues_from_checkpoint(app, tmp_path):
    transcriber = GatedTranscriber()
    pipeline = make_pipeline(tmp_path, transcriber)
    manager = JobManager(pipeline, tmp_path)
    job = manager.enqueue(info("a"), OPTIONS)
    wait_for(app, lambda: transcriber.started == [job])
    manager.cancel(job)
    wait_for(app, lambda: not manager.any_threads())
    entry = manager.entry(job)
    assert entry.status == "paused" and entry.states["transcribe"] == "cancelled"
    assert manager.resume(job)
    transcriber.release.set()
    wait_for(app, lambda: not manager.any_threads() and manager.entry(job).status == "completed")
    assert pipeline.downloader.downloads == 1  # the download checkpoint was reused


def test_quit_keeps_unfinished_jobs_for_the_next_launch(app, tmp_path):
    transcriber = GatedTranscriber()
    manager = JobManager(make_pipeline(tmp_path, transcriber), tmp_path, max_active=1)
    running = manager.enqueue(info("a"), OPTIONS)
    waiting = manager.enqueue(info("b"), OPTIONS)
    wait_for(app, lambda: transcriber.started == [running])
    manager.shutdown()
    wait_for(app, lambda: not manager.any_threads())
    saved = json.loads((tmp_path / "cache" / "queue.json").read_text(encoding="utf-8"))
    assert [os.path.basename(item["dir"]) for item in saved["jobs"]] == [running, waiting]
    # Next launch: both come back paused, in the same order, and nothing starts by itself.
    later = JobManager(make_pipeline(tmp_path, StubTranscriber()), tmp_path)
    assert later.restore() == 2
    assert later.order == [running, waiting] and later.restored_count() == 2
    assert not later.any_threads()
    later.resume_all()
    wait_for(app, lambda: not later.any_threads() and not later.any_active())
    assert all(later.entry(job).status == "completed" for job in (running, waiting))


# ----- main window -------------------------------------------------------------------
@pytest.fixture
def window(app, tmp_path):
    transcriber = GatedTranscriber()
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    widget = MainWindow(settings, pipeline=make_pipeline(tmp_path, transcriber))
    widget.transcriber = transcriber
    yield widget
    transcriber.release.set()
    widget.close()
    wait_for(app, lambda: not widget._tasks and not widget._jobs.any_threads())
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def start_video(app, window, name):
    window.source_input.setText(f"https://example.com/{name}.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    return window._view_job


def test_add_another_video_while_the_first_keeps_running(app, window):
    first = start_video(app, window, "first")
    wait_for(app, lambda: window.transcriber.started == [first])
    assert window._busy and not window.add_another_button.isHidden()
    assert window.history_button.isEnabled() and window.settings_button.isEnabled()
    assert window.new_task_button.isEnabled()
    window.new_task_button.click()
    assert not window._busy and window.pages.currentWidget() is window.input_page
    assert window._jobs.entry(first).active and not window._jobs.entry(first).stop_requested
    second = start_video(app, window, "second")
    assert second != first and window._jobs.active_count() == 2
    assert window.tasks_button.text() == text("queue.button", count=2)
    wait_for(app, lambda: window.progress_label.text() == text("queue.waiting_transcribe"))
    # History/Tasks: opening the first job shows its live progress page.
    window._open_job(window._jobs.entry(first).directory)
    assert window._view_job == first and window._busy
    assert window.navigation.currentRow() == STEPS.index("transcribe")
    window.transcriber.release.set()
    wait_for(
        app,
        lambda: (
            not window._jobs.any_active() and not window._jobs.any_threads() and not window._busy
        ),
    )
    assert window.pages.currentWidget() is window.result_page
    assert window._result.output_dir.name == first and window.editor.rowCount() == 2
    assert window._jobs.entry(second).status == "completed"
    assert window.tasks_button.text() == text("queue.title")


def test_close_asks_minimize_or_quit_and_quit_keeps_jobs(app, tmp_path, monkeypatch):
    transcriber = GatedTranscriber()
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings, pipeline=make_pipeline(tmp_path, transcriber), ask_on_close=True)
    answers, asked = ["cancel", "minimize", "quit"], []

    def choose(parent, text_fn, count, tray):
        asked.append(count)
        return answers.pop(0)

    monkeypatch.setattr(main_window_module, "ask_close_choice", choose)
    try:
        window.show()
        job = start_video(app, window, "long")
        wait_for(app, lambda: transcriber.started == [job])
        window.close()  # cancel: nothing changes
        assert window.isVisible() and window._jobs.is_active(job)
        window.close()  # minimize: keeps running out of sight
        app.processEvents()
        assert window._jobs.is_active(job) and (window.isHidden() or window.isMinimized())
        window.showNormal()
        window.close()  # quit: stop, remember, then close once the thread ends
        wait_for(app, lambda: not window._jobs.any_threads())
        wait_for(app, lambda: not window.isVisible())
        assert asked == [1, 1, 1]
        saved = json.loads((tmp_path / "cache" / "queue.json").read_text(encoding="utf-8"))
        assert [os.path.basename(item["dir"]) for item in saved["jobs"]] == [job]
    finally:
        QApplication.setQuitOnLastWindowClosed(True)
        transcriber.release.set()
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
    # Reopening offers the job again and Resume finishes it from its checkpoint.
    reopened = MainWindow(settings, pipeline=make_pipeline(tmp_path))
    try:
        assert reopened.tasks_button.text() == text("queue.button_paused", count=1)
        assert reopened.statusBar().currentMessage() == text("queue.restored", count=1)
        reopened._open_job(reopened._jobs.entry(job).directory)
        assert reopened.retry_job_button.isEnabled()
        reopened.retry_job_button.click()
        wait_for(app, lambda: reopened._jobs.entry(job).status == "completed")
        wait_for(app, lambda: not reopened._busy)
        assert reopened._result is not None and reopened._result.output_dir.name == job
    finally:
        reopened.close()
        wait_for(app, lambda: not reopened._jobs.any_threads())
        reopened.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_tasks_dialog_lists_jobs_and_retranslates_in_place(app, window):
    first = start_video(app, window, "first")
    wait_for(app, lambda: window.transcriber.started == [first])
    window._open_tasks()
    dialog = window._tasks_dialog
    assert dialog.isVisible() and dialog.list.count() == 1
    task_name = window._jobs.entry(first).title
    assert task_name.startswith("Video • ") and "00:03 • Test video" in task_name
    assert dialog.list.item(0).text().startswith(f"1. {task_name}\n")
    assert text("step.transcribe") in dialog.list.item(0).text()
    assert text("queue.status.running") in dialog.list.item(0).text()
    dialog.list.setCurrentRow(0)
    assert dialog.pause_button.isEnabled() and not dialog.resume_button.isEnabled()
    pause_button = dialog.pause_button
    window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
    assert dialog.pause_button is pause_button
    assert pause_button.text() == translate("en", "queue.pause")
    assert translate("en", "queue.status.running") in dialog.list.item(0).text()
    assert dialog.list.item(0).text().startswith(f"1. {task_name}\n")
    dialog.pause_button.click()
    wait_for(app, lambda: window._jobs.entry(first).status == "paused")
    wait_for(app, lambda: not window._jobs.any_threads())
    dialog.list.setCurrentRow(0)
    assert dialog.resume_button.isEnabled()
    assert dialog.list.item(0).data(Qt.ItemDataRole.UserRole) == first
    dialog.close()


def test_tray_notifies_every_finished_job_while_the_window_is_away(app, window):
    """Found on real Windows: the viewed job finished silently while hidden in the tray."""

    class FakeTray:
        def __init__(self):
            self.messages = []

        def showMessage(self, title, message, icon, timeout):  # noqa: N802 - Qt API name
            self.messages.append(message)

        def setToolTip(self, text):  # noqa: N802 - Qt API name
            pass

        def hide(self):
            pass

    window._tray = FakeTray()
    viewed = start_video(app, window, "viewed")
    wait_for(app, lambda: window.transcriber.started == [viewed])
    window.hide()
    window.transcriber.release.set()
    wait_for(app, lambda: not window._jobs.any_threads())
    title = window._jobs.entry(viewed).title
    assert window._tray.messages == [text("queue.notify_done", title=title)]
    window._tray = None
