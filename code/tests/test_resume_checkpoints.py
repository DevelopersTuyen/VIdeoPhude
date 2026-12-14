"""Durable progress and artifacts survive restart, including a real terminated exporter."""

import json
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import av
import numpy as np
import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication
from test_narration import FakeSpeech, pcm, power, tone
from test_narration import video as video
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    ClipOptions,
    Options,
    Progress,
    VideoInfo,
)
from video_ai_studio.media.probe import media_duration
from video_ai_studio.providers.asr import WhisperTranscriber
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.providers.speech import SAMPLE_RATE, write_pcm
from video_ai_studio.services import export_checkpoint
from video_ai_studio.services.export_workspace import ExportWorkspace
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.services.progress import StepTracker
from video_ai_studio.storage.config import Settings
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.job_manager import JobManager


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_step_snapshot_freezes_downtime_and_keeps_percent():
    clock = [10.0]
    tracker = StepTracker(lambda: clock[0])
    tracker.observe(Progress("translate", percent=62))
    clock[0] += 20
    saved = tracker.snapshot()
    clock[0] += 10000
    restored = StepTracker(lambda: clock[0])
    restored.restore_snapshot(saved)
    meter = restored.steps["translate"]
    assert meter.percent == 62 and meter.elapsed(clock[0]) == 20
    assert meter.started is None and meter.remaining(clock[0]) is None
    restored.observe(Progress("translate", percent=63))
    clock[0] += 2
    assert meter.elapsed(clock[0]) == 22


def test_asr_commits_each_segment_and_resumes_only_remaining_waveform(tmp_path, video):
    calls = []

    class Model:
        def transcribe(self, audio, **kwargs):
            calls.append((audio, kwargs))
            return iter(
                [SimpleNamespace(start=0, end=1, text="First." if len(calls) == 1 else "Second.")]
            ), SimpleNamespace(duration=6 if len(calls) == 1 else 5, language="en")

    transcriber = WhisperTranscriber()
    transcriber._model = Model()
    transcriber._model_key = ("base", "cpu", "int8")
    settings = Settings(output_dir=tmp_path)
    checkpoint = tmp_path / "asr.json"
    cancel = Event()

    def stop_after_one(event):
        if event.stage == "transcribe" and checkpoint.exists():
            cancel.set()

    with pytest.raises(Cancelled):
        transcriber.transcribe_with_checkpoint(
            video, Options(), settings, stop_after_one, cancel, checkpoint
        )
    assert len(json.loads(checkpoint.read_text(encoding="utf8"))["segments"]) == 1
    segments, language = transcriber.transcribe_with_checkpoint(
        video, Options(), settings, lambda _: None, Event(), checkpoint
    )
    assert [(cue.id, cue.start, cue.end, cue.text) for cue in segments] == [
        (1, 0, 1, "First."),
        (2, 1, 2, "Second."),
    ]
    assert language == "en" and len(calls) == 2
    from faster_whisper.audio import decode_audio

    assert np.array_equal(calls[1][0], decode_audio(str(video))[16000:])
    assert calls[1][1]["vad_filter"] and calls[1][1]["language"] == "en"
    again, _ = transcriber.transcribe_with_checkpoint(
        video, Options(), settings, lambda _: None, Event(), checkpoint
    )
    assert again == segments and len(calls) == 2
    checkpoint.write_text("bad checkpoint", encoding="utf8")
    transcriber.transcribe_with_checkpoint(
        video, Options(), settings, lambda _: None, Event(), checkpoint
    )
    assert isinstance(calls[-1][0], str)


def test_edit_request_progress_and_percent_restore_with_original_revision(app, tmp_path):
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Example"),
        Options(embed_subtitles=False),
        lambda _: None,
        Event(),
    )
    segments = [replace(cue, text="Unsaved revised text") for cue in result.segments]
    edited = replace(result, options=replace(result.options, clip=ClipOptions(0, 2)))
    manager = JobManager(pipeline, tmp_path, max_active=0)
    job_id = manager.enqueue_edit(edited, segments)
    manager._on_progress(job_id, Progress("subtitles", percent=73))
    before = (result.output_dir / "job.json").read_bytes()
    manager.shutdown()
    restarted = JobManager(pipeline, tmp_path, max_active=0)
    assert restarted.restore() == 1
    entry = restarted.entry(job_id)
    assert entry.kind == "edit" and entry.status == "paused" and entry.percent == 73
    restored_result, restored_segments = restarted._pending_edit(entry.directory)
    assert restored_result.options == edited.options and restored_segments == segments
    assert restarted.resume(job_id) and entry.percent == 73 and entry.status == "queued"
    assert (result.output_dir / "job.json").read_bytes() == before
    restarted.shutdown()


def test_completed_picture_and_narration_reused_after_mixing_failure(video, tmp_path, monkeypatch):
    import video_ai_studio.services.pipeline as pipeline_module

    pipeline = Pipeline(
        tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator(), FakeSpeech()
    )
    info = pipeline.downloader.probe(str(video), Event())
    result = pipeline.run(
        info, Options(mode="transcribe", embed_subtitles=False), lambda _: None, Event()
    )
    edited = replace(
        result,
        options=replace(
            result.options,
            embed_subtitles=True,
            audio=AudioOptions(generate_voice=True, engine="windows", mute_original=True),
        ),
    )
    original = pipeline_module.export_audio

    def fail(*args, **kwargs):
        raise RuntimeError("controlled mixer failure")

    monkeypatch.setattr(pipeline_module, "export_audio", fail)
    with pytest.raises(RuntimeError):
        pipeline.save_edits(edited, edited.segments, lambda _: None, Event())
    workspace = ExportWorkspace(edited, edited.segments)
    assert workspace.valid("picture.mp4") and workspace.valid("narration.wav")
    assert load_job(result.output_dir).json_path == result.json_path
    monkeypatch.setattr(pipeline_module, "export_audio", original)
    monkeypatch.setattr(
        pipeline_module,
        "burn_subtitles",
        lambda *a, **k: pytest.fail("Saved picture must be reused"),
    )
    monkeypatch.setattr(
        pipeline_module,
        "build_narration",
        lambda *a, **k: pytest.fail("Saved voice must be reused"),
    )
    updated = pipeline.save_edits(edited, edited.segments, lambda _: None, Event())
    assert updated.export_path.is_file() and not workspace.path.exists()


def test_committed_edit_recognized_if_success_signal_was_interrupted(app, tmp_path):
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Example"),
        Options(embed_subtitles=False),
        lambda _: None,
        Event(),
    )
    manager = JobManager(pipeline, tmp_path, max_active=0)
    segments = [replace(cue, text="Committed revised text") for cue in result.segments]
    job_id = manager.enqueue_edit(result, segments)
    manager.cancel(job_id)
    updated = pipeline.save_edits(result, segments, lambda _: None, Event())
    assert manager.resume(job_id)
    entry = manager.entry(job_id)
    assert entry.status == "completed" and entry.percent == 100
    assert entry.result.json_path == updated.json_path
    assert not manager.any_threads() and not manager.store.load()


def test_export_receipt_rejects_corruption_and_changed_render_settings(tmp_path):
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Example"),
        Options(embed_subtitles=False),
        lambda _: None,
        Event(),
    )
    workspace = ExportWorkspace(result, result.segments)
    path = workspace.artifact("part-00000.mp4")
    path.write_bytes(b"completed-part")
    workspace.mark(path.name)
    assert ExportWorkspace(result, result.segments).valid(path.name)
    path.write_bytes(b"corrupted-part")  # Same length; the digest must detect the change.
    assert not ExportWorkspace(result, result.segments).valid(path.name)
    changed = replace(result, options=replace(result.options, subtitle_style="overlay"))
    assert ExportWorkspace(changed, result.segments).path != workspace.path


@pytest.mark.parametrize("style", ["burn", "overlay", "soft"])
def test_chunked_subtitle_output_has_constant_dimensions_and_timing(
    video, tmp_path, monkeypatch, style
):
    monkeypatch.setattr(export_checkpoint, "CHUNK_SECONDS", 2)
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    info = pipeline.downloader.probe(str(video), Event())
    options = Options(
        mode="transcribe", subtitle_style=style, clip=ClipOptions(aspect="1:1", size=480)
    )
    result = pipeline.run(info, options, lambda _: None, Event())
    assert abs(media_duration(result.export_path) - 6) < 0.15
    with av.open(str(result.export_path)) as media:
        assert (media.streams.video[0].width, media.streams.video[0].height) == (480, 480)
        assert len(list(media.decode(video=0))) >= 59
    assert "00:00:01,500" in result.subtitle_path.read_text(encoding="utf8")
    with av.open(str(result.export_path)) as media:
        assert len(media.streams.subtitles) == int(style == "soft")


@pytest.mark.parametrize("loop", [True, False])
def test_music_continues_across_chunks_instead_of_restarting(video, tmp_path, monkeypatch, loop):
    monkeypatch.setattr(export_checkpoint, "CHUNK_SECONDS", 2)
    music = tmp_path / "music.wav"
    write_pcm(music, np.concatenate([tone(1, hz) for hz in (220, 440, 660)]))
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    info = pipeline.downloader.probe(str(video), Event())
    options = Options(
        mode="transcribe",
        embed_subtitles=False,
        audio=AudioOptions(
            mute_original=True, music_path=str(music), music_volume=0.5, music_loop=loop
        ),
    )
    result = pipeline.run(info, options, lambda _: None, Event())
    samples = pcm(result.export_path)
    for index, hz in enumerate((220, 440, 660, 220, 440, 660)):
        window = samples[round((index + 0.25) * SAMPLE_RATE) : round((index + 0.75) * SAMPLE_RATE)]
        if not loop and index >= 3:
            assert abs(window).max() < 100
        else:
            assert (
                power(window, hz)
                > max(power(window, other) for other in (220, 440, 660) if other != hz) * 5
            )


def crash_child(root, source):
    """Stop in Python after chunk #1, leaving no child FFmpeg process at termination."""
    export_checkpoint.CHUNK_SECONDS = 2
    app = QCoreApplication([])

    class SlowPipeline(Pipeline):
        def save_edits(self, result, segments, report, cancel):
            def relay(event):
                report(event)
                if event.message == "checkpoint.export_saved" and event.params["count"] == 1:
                    (root / "ready.txt").write_text("chunk committed", encoding="utf8")
                    time.sleep(120)

            return super().save_edits(result, segments, relay, cancel)

    pipeline = SlowPipeline(
        root, YtDlpDownloader(), StubTranscriber(), StubTranslator(), FakeSpeech()
    )
    info = pipeline.downloader.probe(str(source), Event())
    manager = JobManager(pipeline, root)
    manager.enqueue(
        info,
        Options(
            mode="transcribe",
            audio=AudioOptions(generate_voice=True, engine="windows", mute_original=True),
        ),
    )
    app.exec()


def test_hard_kill_restores_percent_and_only_exports_remaining_chunks(
    app, video, tmp_path, monkeypatch
):
    root = tmp_path / "crash"
    root.mkdir()
    process = subprocess.Popen(
        [
            sys.executable,
            "-X",
            "utf8",
            str(Path(__file__).resolve()),
            "--crash-child",
            str(root),
            str(video),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    saved = None
    try:
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if process.poll() is not None:
                pytest.fail(process.stderr.read().decode("utf8", errors="replace"))
            try:
                data = json.loads((root / "cache/queue.json").read_text(encoding="utf8"))
                if (
                    (root / "ready.txt").exists()
                    and data["jobs"][0].get("stage") == "subtitles"
                    and data["jobs"][0].get("percent", 0) >= 50
                ):
                    saved = data["jobs"][0]
                    break
            except (OSError, ValueError, KeyError, IndexError):
                pass
            time.sleep(0.05)
        assert saved is not None, "Checkpointed exporter did not reach chunk #1"
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)
        process.stderr.close()
    monkeypatch.setattr(export_checkpoint, "CHUNK_SECONDS", 2)
    pipeline = Pipeline(root, YtDlpDownloader(), StubTranscriber(), StubTranslator(), FakeSpeech())
    pipeline.transcriber.prepare = lambda: pytest.fail("Completed ASR must be reused")
    pipeline.speech.synthesize = lambda *a, **k: pytest.fail("Completed narration must be reused")
    original = export_checkpoint.burn_subtitles
    rendered = []

    def track(*args, **kwargs):
        rendered.append(kwargs["clip"].start)
        return original(*args, **kwargs)

    monkeypatch.setattr(export_checkpoint, "burn_subtitles", track)
    manager = JobManager(pipeline, root, max_active=0)
    assert manager.restore() == 1
    entry = manager.ordered()[0]
    assert entry.percent == saved["percent"] and entry.status == "paused"
    assert manager.resume(entry.job_id) and entry.percent == saved["percent"]
    manager.max_active = 1
    manager._schedule()
    try:
        wait_for(app, lambda: not manager.any_threads(), timeout=40)
        assert entry.status == "completed", entry.error
        assert rendered == [2, 4]
        assert abs(media_duration(entry.result.export_path) - 6) < 0.15
    finally:
        manager.cancel_all()
        wait_for(app, lambda: not manager.any_threads())


if __name__ == "__main__":
    crash_child(Path(sys.argv[2]), Path(sys.argv[3]))
