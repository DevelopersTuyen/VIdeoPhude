"""Narration groups are synthesized ahead of assembly, two Edge groups at a time."""

import json
import os
import time
from threading import Event, Lock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication
from test_narration import tone, video  # noqa: F401 - fixture reused from the narration tests
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    Progress,
    Segment,
    WorkflowError,
)
from video_ai_studio.media import audio
from video_ai_studio.media.audio import build_narration
from video_ai_studio.providers.speech import write_pcm
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.main_window import MainWindow


class SlowSpeech:
    """Thread-safe fake that records how many synthesize calls overlap."""

    def __init__(self, delay=0.12, fail="", block=None):
        self.delay, self.fail, self.block = delay, fail, block
        self.lock = Lock()
        self.active = self.peak = 0
        self.calls = []

    def voice(self, language, options, cancel):
        return f"fake-{options.engine}"

    def synthesize(self, text, language, options, output, cancel, report=None):
        with self.lock:
            self.calls.append(text)
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            if report:
                report(Progress("subtitles", message="voice.retry", params={"text": text}))
            end = time.monotonic() + self.delay
            while time.monotonic() < end:
                if cancel.is_set():
                    raise Cancelled()
                time.sleep(0.005)
            if self.block is not None and text == "Câu 4":
                self.block.wait(5)
                if cancel.is_set():
                    raise Cancelled()
            if text == self.fail:
                raise WorkflowError("voice.edge_unavailable", voice="fake", code=1006, attempts=30)
            write_pcm(output, tone(0.3))
        finally:
            with self.lock:
                self.active -= 1


def segments():
    return [
        Segment(i, (i - 1) * 0.9, (i - 1) * 0.9 + 0.8, f"Câu {i}", f"Câu {i}") for i in range(1, 7)
    ]


def narrate(source, tmp_path, speech, options, events, cancel=None):
    build_narration(
        source,
        segments(),
        "vi",
        options,
        speech,
        tmp_path / "narration.wav",
        tmp_path / "cache",
        events.append,
        cancel or Event(),
    )


EDGE = AudioOptions(generate_voice=True, allow_online=True, engine="edge")


def test_edge_groups_overlap_two_at_a_time_and_keep_timeline_order(video, tmp_path):  # noqa: F811
    speech, events = SlowSpeech(), []
    narrate(video, tmp_path, speech, EDGE, events)
    assert speech.peak == audio.EDGE_WORKERS == 2
    assert sorted(speech.calls) == [f"Câu {i}" for i in range(1, 7)]
    alignment = json.loads((tmp_path / "voice-alignment.json").read_text(encoding="utf-8"))
    assert [item["id"] for item in alignment["groups"]] == [1, 2, 3, 4, 5, 6]
    progress = [e.params["count"] for e in events if e.message == "voice.progress"]
    assert progress == sorted(progress) and progress[0] == 0 and progress[-1] == 6
    # Retry notices from worker threads are re-emitted on the calling thread.
    assert sum(e.message == "voice.retry" for e in events) == 6
    # Everything cached: a second export makes no synthesis calls at all.
    speech.calls.clear()
    narrate(video, tmp_path, speech, EDGE, [])
    assert speech.calls == []


def test_offline_windows_voice_stays_sequential(video, tmp_path):  # noqa: F811
    speech = SlowSpeech(delay=0.05)
    narrate(video, tmp_path, speech, AudioOptions(generate_voice=True, engine="windows"), [])
    assert speech.peak == 1 and len(speech.calls) == 6


def test_failed_group_stops_others_and_keeps_finished_cache(video, tmp_path):  # noqa: F811
    speech = SlowSpeech(fail="Câu 3")
    with pytest.raises(WorkflowError) as error:
        narrate(video, tmp_path, speech, EDGE, [])
    params = error.value.params
    assert error.value.key == "voice.edge_unavailable_group"
    assert (params["count"], params["total"], params["attempts"]) == (3, 6, 30)
    cached = list((tmp_path / "cache").glob("*.wav"))
    assert params["completed"] == len(cached) and len(cached) < 6
    assert not list((tmp_path / "cache").glob(".*"))  # no half-written temporary files
    assert len(speech.calls) <= 5  # queued groups were not started after the failure
    for language in ("vi", "en"):
        message = translate(language, error.value.key).format(**params)
        assert "3/6" in message and f"{params['completed']}/6" in message
    # Retrying reuses the cache and only synthesizes what is missing.
    speech.fail, done_before = "", len(cached)
    speech.calls.clear()
    narrate(video, tmp_path, speech, EDGE, [])
    assert len(speech.calls) == 6 - done_before


def test_user_cancel_stops_parallel_synthesis(video, tmp_path):  # noqa: F811
    block, cancel = Event(), Event()
    speech = SlowSpeech(delay=0.02, block=block)
    events = []

    def report(event):
        events.append(event)
        if event.message == "voice.progress" and event.params["count"] >= 2:
            cancel.set()

    with pytest.raises(Cancelled):
        build_narration(
            video,
            segments(),
            "vi",
            EDGE,
            speech,
            tmp_path / "narration.wav",
            tmp_path / "cache",
            report,
            cancel,
        )
    block.set()
    assert not list((tmp_path / "cache").glob(".*"))


def test_log_hides_retries_and_collapses_narration_progress(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    window = MainWindow(settings, pipeline=pipeline)
    try:
        window._busy = True
        window._set_message("progress.export")
        for count in range(1, 4):
            window._set_message("voice.retry", voice="v", attempt=2, total=30, seconds=1)
            window._set_message("voice.progress", count=count, total=110)
        window._set_message("voice.mixing")
        lines = window.progress_log.toPlainText().splitlines()
        assert lines == [
            window.text("progress.export"),
            window.text("voice.progress", count=3, total=110),
            window.text("voice.mixing"),
        ]
        window._set_message("voice.retry", voice="v", attempt=5, total=30, seconds=1)
        assert window._message[0] == "voice.retry"  # still shown on the status line
        assert len(window.progress_log.toPlainText().splitlines()) == 3
        window._busy = False
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
