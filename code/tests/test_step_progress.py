"""Measured clocks, honest estimates, Qt job switching and real FFmpeg progress."""

from threading import Event, Thread

import av
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from test_narration import FakeSpeech
from test_narration import video as video
from test_pipeline import StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    STEPS,
    AudioOptions,
    Cancelled,
    Options,
    Progress,
    VideoInfo,
)
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services.job_queue import ResourceGate, job_context, stage_slot
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.services.progress import StepTracker, format_duration
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.job_manager import JobEntry, JobManager
from video_ai_studio.ui.main_window import MainWindow


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_unknown_work_never_advances_on_a_timer_and_clocks_freeze_on_failure():
    clock = Clock()
    tracker = StepTracker(clock)
    tracker.observe(Progress("transcribe", message="progress.model"))
    clock.now = 600
    meter = tracker.steps["transcribe"]
    assert meter.percent == 1 and meter.elapsed(clock()) == 600
    assert meter.remaining(clock()) is None
    tracker.stop("error")
    clock.now = 3600
    assert meter.elapsed(clock()) == 600 and meter.state == "error"


def test_eta_uses_measured_advancement_and_excludes_resource_wait():
    clock = Clock()
    tracker = StepTracker(clock)
    tracker.observe(Progress("translate"))
    clock.now = 10
    tracker.observe(Progress("translate", percent=10))
    clock.now = 20
    tracker.observe(Progress("translate", percent=50))
    meter = tracker.steps["translate"]
    assert meter.remaining(clock()) == 13
    tracker.observe(Progress("translate", waiting=True))
    clock.now = 120
    assert meter.elapsed(clock()) == 20 and meter.remaining(clock()) is None
    tracker.observe(Progress("translate"))
    clock.now = 125
    assert meter.elapsed(clock()) == 25
    assert meter.percent == 50 and meter.remaining(clock()) == 19


def test_percent_is_monotonic_and_100_requires_success_not_just_last_segment():
    clock = Clock()
    tracker = StepTracker(clock)
    for percent in (0, 15, 90, None, 5, 100):
        before = tracker.steps["subtitles"].percent
        tracker.observe(Progress("subtitles", percent=percent))
        assert before <= tracker.steps["subtitles"].percent <= 99
    clock.now = 12
    tracker.observe(Progress("subtitles", "done", 100))
    clock.now = 999
    assert tracker.steps["subtitles"].percent == 100
    assert tracker.steps["subtitles"].elapsed(clock()) == 12
    tracker.observe(Progress("translate", "skipped"))
    assert tracker.steps["translate"].percent == 0


def test_saved_durations_restore_without_inventing_missing_times():
    tracker = StepTracker(Clock())
    tracker.restore(
        {"download": 75.5, "transcribe": float("nan")},
        {"source": "done", "download": "done", "transcribe": "done"},
    )
    assert tracker.steps["download"].seconds == 75.5
    assert tracker.steps["download"].percent == 100
    assert not tracker.steps["source"].known and not tracker.steps["transcribe"].known
    assert format_duration(75.5) == "01:15" and format_duration(3661) == "01:01:01"


def test_reexport_starts_a_fresh_clock_but_keeps_completed_stage_times(tmp_path):
    from test_pipeline import StubDownloader

    app = QApplication.instance() or QApplication([])
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    result = pipeline.run(
        VideoInfo("https://example.com/video", "Synthetic"),
        Options(embed_subtitles=False),
        lambda event: None,
        Event(),
    )
    result.timings.update(download=12.0, subtitles=90.0)
    manager = JobManager(pipeline, tmp_path, max_active=0)
    job_id = manager.enqueue_edit(result, result.segments)
    tracker = manager.entry(job_id).step_progress
    assert tracker.steps["download"].seconds == 12
    assert tracker.steps["subtitles"].seconds == 0 and tracker.steps["subtitles"].percent == 0
    manager.shutdown()
    manager.deleteLater()
    app.processEvents()


def test_resource_gate_announces_resume_so_wait_time_does_not_run_the_clock():
    clock = Clock()
    tracker = StepTracker(clock)
    tracker.observe(Progress("download"))
    gate = ResourceGate({"download": 1})
    waiting, acquired, release = Event(), Event(), Event()
    events = []

    def report(event):
        events.append(event)
        tracker.observe(event)
        if event.waiting:
            waiting.set()

    def run():
        with job_context(gate, "second"):
            with stage_slot("download", Event(), report):
                acquired.set()
                assert release.wait(5)
                tracker.observe(Progress("download", "done", 100))

    with gate.slot("download", "first", Event()):
        thread = Thread(target=run)
        thread.start()
        assert waiting.wait(5)
        clock.now = 1000
        assert tracker.steps["download"].elapsed(clock()) == 0
    try:
        assert acquired.wait(5)
        clock.now = 1005
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive()
    assert [event.waiting for event in events] == [True, False]
    assert tracker.steps["download"].seconds == 5


@pytest.mark.parametrize("cancel_early", [False, True])
def test_real_ffmpeg_reports_media_progress_and_remains_cancellable(video, tmp_path, cancel_early):
    cancel, values = Event(), []
    output = tmp_path / "progress output.mp4"

    def update(percent):
        values.append(percent)
        if cancel_early:
            cancel.set()

    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-readrate",
        "4",
        "-i",
        str(video),
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-c:a",
        "aac",
        str(output),
    ]
    if cancel_early:
        with pytest.raises(Cancelled):
            _run_export(command, output, cancel, on_progress=update, duration=media_duration(video))
    else:
        _run_export(command, output, cancel, on_progress=update, duration=media_duration(video))
        with av.open(str(output)) as media:
            assert next(media.decode(video=0)).width == 320
        assert len(values) >= 2 and values == sorted(values)
    assert values and all(1 <= value < 100 for value in values)


def test_narration_render_mix_share_one_monotonic_step_and_commit_before_100(video, tmp_path):
    pipeline = Pipeline(
        tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator(), FakeSpeech()
    )
    info = pipeline.downloader.probe(str(video), Event())
    events = []

    def report(event):
        if event.stage == "subtitles" and event.state == "done":
            saved = load_job(pipeline.last_job_dir)
            assert saved.export_path.is_file() and saved.status == "completed"
        events.append(event)

    result = pipeline.run(
        info,
        Options(
            mode="transcribe",
            audio=AudioOptions(
                generate_voice=True,
                engine="windows",
                mute_original=True,
            ),
        ),
        report,
        Event(),
    )
    values = [
        event.percent
        for event in events
        if event.stage == "subtitles" and event.percent is not None
    ]
    assert values == sorted(values) and values[-1] == 100
    assert all(value < 100 for value in values[:-1])
    assert len(values) >= 5
    assert result.timings["subtitles"] > 0 and result.timings["options"] >= 0
    assert load_job(result.output_dir).timings["subtitles"] == result.timings["subtitles"]
    with av.open(str(result.export_path)) as media:
        assert len(media.streams.audio) == 1


def test_sidebar_timer_job_switching_language_and_pause_keep_independent_metrics(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(
        QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat), project_root=tmp_path
    )
    clocks = [Clock(), Clock()]
    try:
        for index, stage in enumerate(("transcribe", "translate")):
            job_id = str(index)
            entry = JobEntry(
                job_id,
                tmp_path / job_id,
                f"Synthetic {index}",
                VideoInfo("https://example.com/video", "Synthetic"),
                Options(),
                status="running",
                step_progress=StepTracker(clocks[index]),
            )
            entry.states = dict.fromkeys(STEPS, "waiting") | {"source": "done", "options": "done"}
            window._jobs.entries[job_id] = entry
            window._jobs.order.append(job_id)
            window._jobs._on_progress(job_id, Progress(stage, percent=10))
            clocks[index].now = 10 * (index + 1)
            window._jobs._on_progress(job_id, Progress(stage, percent=30 * (index + 1)))
        window._show_job("0")
        assert "30%" in window.navigation.item(3).text()
        assert "00:10" in window.navigation.item(3).text()
        clocks[0].now = 11
        wait_for(app, lambda: "00:11" in window.navigation.item(3).text())
        navigation = window.navigation
        window._show_job("1")
        assert "60%" in navigation.item(4).text() and "00:20" in navigation.item(4).text()
        window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
        assert window.navigation is navigation and "Elapsed 00:20" in navigation.item(4).text()
        assert window.progress_bar.value() == 60
        window._show_job("0")
        window._jobs.cancel("0")
        clocks[0].now = 999
        window._refresh_steps()
        assert "00:11" in navigation.item(3).text() and "remaining" not in navigation.item(3).text()
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.processEvents()
