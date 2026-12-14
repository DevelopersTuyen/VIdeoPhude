"""Waiting in native inference is visible; completed cues survive device changes."""

import json
import sys
import weakref
from dataclasses import replace
from threading import Event, Thread
from threading import enumerate as threads
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication
from test_narration import video as video

from video_ai_studio.domain.workflow import Cancelled, Options, Progress, VideoInfo
from video_ai_studio.providers import asr
from video_ai_studio.services.checkpoints import digest, file_identity
from video_ai_studio.services.job_queue import record_message
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.services.progress import StepTracker
from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.job_manager import JobEntry, JobManager


@pytest.mark.parametrize("phase", ["load", "prepare", "segment"])
def test_blocked_native_calls_emit_wait_status_without_fake_percent(monkeypatch, tmp_path, phase):
    entered, release, heartbeat = Event(), Event(), Event()
    events, errors = [], []

    def block():
        entered.set()
        assert release.wait(5)

    class Model:
        model = SimpleNamespace(device="cpu", compute_type="int8_float32")

        def __init__(self, *args, **kwargs):
            if phase == "load":
                block()

        def transcribe(self, *args, **kwargs):
            if phase == "prepare":
                block()

            def stream():
                if phase == "segment":
                    block()
                yield SimpleNamespace(start=0, end=1, text="A sentence.")

            return stream(), SimpleNamespace(language="en", duration=1)

    def report(event):
        events.append(event)
        if event.message.endswith("_wait"):
            heartbeat.set()

    monkeypatch.setattr(asr._AsrActivity, "INTERVAL", 0.02)
    monkeypatch.setattr(asr, "cached_model_path", lambda _: tmp_path)
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Model))

    def run():
        try:
            asr.WhisperTranscriber().transcribe(
                tmp_path / "unused", Options(), Settings(tmp_path), report, Event()
            )
        except BaseException as error:
            errors.append(error)

    thread = Thread(target=run)
    thread.start()
    try:
        assert entered.wait(5) and heartbeat.wait(5)
        assert thread.is_alive()
        event = next(item for item in events if item.message.endswith("_wait"))
        assert event.percent is None
        expected = {"load": "loading", "prepare": "audio", "segment": "segment"}[phase]
        assert event.message == f"asr.{expected}_wait"
        assert event.params["device"] == "cpu"
        if phase != "load":
            assert event.params["compute"] == "int8_float32"
        for language in ("vi", "en"):
            assert "base" in translate(language, event.message).format(**event.params)
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive() and not errors
    assert not any(item.name == "whisper-status" for item in threads())


def test_cancellation_after_native_yield_does_not_commit_an_extra_cue(monkeypatch, tmp_path, video):
    cancel = Event()

    class Model:
        def transcribe(self, *args, **kwargs):
            def stream():
                cancel.set()
                yield SimpleNamespace(start=0, end=1, text="Do not commit after cancellation.")

            return stream(), SimpleNamespace(language="en", duration=6)

    transcriber = asr.WhisperTranscriber()
    transcriber._model, transcriber._model_key = Model(), ("base", "cpu", "int8")
    checkpoint = tmp_path / "asr.json"
    with pytest.raises(Cancelled):
        transcriber.transcribe_with_checkpoint(
            video, Options(), Settings(tmp_path), lambda _: None, cancel, checkpoint
        )
    assert not checkpoint.exists()


@pytest.mark.parametrize("legacy", [False, True])
def test_resume_cpu_checkpoint_on_cuda_keeps_saved_cues(monkeypatch, tmp_path, video, legacy):
    settings = Settings(tmp_path)
    checkpoint = tmp_path / "asr.json"
    cue = {"id": 1, "start": 0, "end": 1, "text": "Saved.", "source_text": "Saved."}
    identity = {"source": file_identity(video), "model": "base", "language": "auto"}
    if legacy:
        signature = {"version": 1, **identity, "device": "cpu", "compute": "int8"}
    else:
        signature = {"version": 2, **identity}
    checkpoint.write_text(
        json.dumps(
            {
                "version": signature["version"],
                "fingerprint": digest(signature),
                "segments": [cue],
                "language": "en",
                "duration": 6,
                "done": False,
            }
        ),
        encoding="utf8",
    )
    inputs, events = [], []

    class Model:
        def transcribe(self, audio, **kwargs):
            inputs.append(audio)
            return iter([SimpleNamespace(start=0, end=1, text="Remaining.")]), SimpleNamespace(
                language="en", duration=5
            )

    transcriber = asr.WhisperTranscriber()
    transcriber._model, transcriber._model_key = Model(), ("base", "cuda", "float16")
    cues, _ = transcriber.transcribe_with_checkpoint(
        video,
        Options(),
        replace(settings, device="cuda", compute_type="float16"),
        events.append,
        Event(),
        checkpoint,
    )
    assert [(item.id, item.start, item.end, item.text) for item in cues] == [
        (1, 0, 1, "Saved."),
        (2, 1, 2, "Remaining."),
    ]
    from faster_whisper.audio import decode_audio

    assert len(inputs[0]) == len(decode_audio(str(video))) - 16000
    assert any(item.message == "checkpoint.asr_resume" for item in events)
    assert json.loads(checkpoint.read_text(encoding="utf8"))["version"] == 2


def test_switching_model_releases_previous_allocation_before_loading(monkeypatch, tmp_path):
    class Previous:
        pass

    previous = Previous()
    ref = weakref.ref(previous)
    transcriber = asr.WhisperTranscriber()
    transcriber._model, transcriber._model_key = previous, ("small", "cpu", "int8")
    del previous

    class Model:
        def __init__(self, *args, **kwargs):
            assert ref() is None

        def transcribe(self, *args, **kwargs):
            return iter([SimpleNamespace(start=0, end=1, text="Hello.")]), SimpleNamespace(
                language="en", duration=1
            )

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Model))
    monkeypatch.setattr(asr, "cached_model_path", lambda _: tmp_path)
    transcriber.transcribe(
        tmp_path / "unused", Options(), Settings(tmp_path), lambda _: None, Event()
    )


def test_asr_eta_includes_wait_before_burst_and_expires_without_new_progress():
    clock = [0.0]
    tracker = StepTracker(lambda: clock[0])
    tracker.observe(Progress("transcribe"))
    clock[0] = 110
    tracker.observe(Progress("transcribe", percent=47))
    clock[0] = 114
    tracker.observe(Progress("transcribe", percent=49))
    meter = tracker.steps["transcribe"]
    assert meter.remaining(clock[0]) == 119
    clock[0] = 129
    tracker.observe(Progress("transcribe", message="asr.segment_wait"))
    assert meter.percent == 49 and meter.remaining(clock[0]) is None
    clock[0] = 170
    tracker.observe(Progress("transcribe", percent=60))
    assert meter.remaining(clock[0]) == 114


def test_restored_asr_percent_is_not_new_work_for_eta():
    clock = [0.0]
    tracker = StepTracker(lambda: clock[0])
    tracker.observe(Progress("transcribe", percent=49, message="checkpoint.asr_resume"))
    clock[0] = 1
    tracker.observe(Progress("transcribe", percent=50))
    assert tracker.steps["transcribe"].remaining(clock[0]) is None


def test_stop_message_does_not_restart_cancelled_job_clock(tmp_path):
    app = QApplication.instance() or QApplication([])
    manager = JobManager(Pipeline(tmp_path), tmp_path, max_active=0)
    entry = JobEntry(
        "test", tmp_path / "job", "Synthetic", VideoInfo("local", "Synthetic"), Options()
    )
    manager.entries["test"] = entry
    entry.step_progress.observe(Progress("transcribe", percent=49))
    entry.step_progress.stop("cancelled")
    entry.stop_requested = True
    before = entry.step_progress.snapshot()
    manager._on_progress("test", Progress("transcribe", message="asr.cancel_pending"))
    assert entry.message[0] == "asr.cancel_pending"
    assert entry.step_progress.snapshot() == before
    log = []
    record_message(log, ("asr.segment_wait", {"seconds": 15}))
    record_message(log, ("asr.segment_wait", {"seconds": 30}))
    assert len(log) == 1 and log[0][1]["seconds"] == 30
    manager.shutdown()
    manager.deleteLater()
    app.processEvents()
