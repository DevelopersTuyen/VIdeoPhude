"""Batch admission, per-character PCM, and real trimmed/reframed output artifacts."""

import hashlib
import json
import os
import subprocess
from dataclasses import asdict, replace
from pathlib import Path
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import av
import pytest
from PySide6.QtCore import QEvent, QSettings, Qt, QThread
from PySide6.QtWidgets import QApplication
from test_narration import pcm, power, tone
from test_narration import video as video
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    ClipOptions,
    Options,
    Segment,
    SpeakerVoice,
    VideoInfo,
    WorkflowError,
    audio_options,
)
from video_ai_studio.media.audio import build_narration
from video_ai_studio.media.clips import clip_range, clip_segments, render_clip
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.providers.speech import SAMPLE_RATE, read_pcm, write_pcm
from video_ai_studio.services.batch import batch_sources, prepare_batch
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.batch_dialog import BatchDialog
from video_ai_studio.ui.clip_dialog import ClipDialog
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.job_manager import JobManager
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.speakers_dialog import SpeakersDialog


def text(key, **params):
    return translate("vi", key).format(**params)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_batch_folder_dedup_limit_and_cancel(tmp_path):
    (tmp_path / "first.mp4").write_bytes(b"fixture")
    (tmp_path / "second.MKV").write_bytes(b"fixture")
    (tmp_path / "unrelated.txt").write_bytes(b"not video")
    sources = batch_sources(
        f'{tmp_path}\n"{tmp_path / "first.mp4"}"\nhttps://example.com/v\nhttps://example.com/v',
        Event(),
    )
    assert len(sources) == 3 and sources[-1] == "https://example.com/v"
    with pytest.raises(WorkflowError, match="batch.limit"):
        batch_sources("\n".join(f"https://example.com/{n}" for n in range(201)), Event())
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        batch_sources(str(tmp_path), cancel)


class CheckedDownloader(StubDownloader):
    def __init__(self):
        super().__init__()
        self.threads = []

    def probe(self, source, cancel):
        self.threads.append(QThread.currentThread())
        if source.endswith("bad"):
            raise WorkflowError("batch.source_failed")
        return VideoInfo(source, Path(source).name)


def test_batch_checks_each_source_without_download_and_enqueues_one_snapshot(app, tmp_path):
    downloader = CheckedDownloader()
    pipeline = Pipeline(tmp_path, downloader, StubTranscriber(), StubTranslator())
    dialog = BatchDialog(Options(embed_subtitles=False), pipeline, text)
    manager = JobManager(pipeline, tmp_path, max_active=0)
    received = []
    dialog.submitted.connect(lambda infos, options: received.append((infos, options)))
    try:
        dialog.sources.setPlainText(
            "https://example.com/a\nhttps://example.com/bad\nhttps://example.com/b\nhttps://example.com/a"
        )
        dialog.prepare.click()
        wait_for(app, lambda: dialog._thread is None)
        assert dialog.table.rowCount() == 3 and dialog.submit.isEnabled()
        assert downloader.downloads == 0
        assert all(thread is not app.thread() for thread in downloader.threads)
        dialog.submit.click()
        infos, options = received[0]
        assert len(infos) == 2
        ids, failed = manager.enqueue_many(infos, options)
        assert len(ids) == 2 and not failed
        assert all(manager.entry(identifier).options == options for identifier in ids)
        assert all(
            load_job(manager.entry(identifier).directory).options == options for identifier in ids
        )
        assert not manager.any_threads()
        dialog.quality.setCurrentIndex(dialog.quality.findData("1080"))
        # Options do not change what a link is: no second check, and they apply to the run.
        checks = len(downloader.threads)
        dialog.submit.click()
        assert len(received) == 2 and received[1][1].quality == "1080"
        assert len(downloader.threads) == checks
        # A changed list does need one; the same button checks it and then runs.
        dialog.sources.setPlainText("https://example.com/new")
        dialog.submit.click()
        wait_for(app, lambda: dialog._thread is None)
        assert len(received) == 3 and received[2][0][0].url == "https://example.com/new"
    finally:
        dialog.reject()
        wait_for(app, lambda: dialog._thread is None)
        dialog.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_offline_batch_accepts_local_files_without_requesting_remote_video(video):
    network_policy().set_mode("offline")
    events = []
    items = prepare_batch(
        str(video) + "\nhttps://example.com/v", YtDlpDownloader(), events.append, Event()
    )
    assert items[0].info.local_path == str(video.resolve())
    assert items[1].info is None and items[1].error.key.startswith("network.")
    assert events[-1].percent == 100


class CharacterSpeech:
    def __init__(self):
        self.calls = []

    def voice(self, language, options, cancel):
        return "fixture-" + options.gender

    def synthesize(self, content, language, options, output, cancel, report=None):
        self.calls.append((content, options.gender, options.pitch))
        write_pcm(output, tone(0.35, 600 if options.gender == "male" else 900))
        return self.voice(language, options, cancel)


def profiles():
    return (SpeakerVoice("man", "Nam", "male"), SpeakerVoice("woman", "Nữ", "female"))


def test_distinct_voices_pcm_cache_and_profile_roundtrip(video, tmp_path):
    speech = CharacterSpeech()
    options = AudioOptions(generate_voice=True, engine="windows", speakers=profiles())
    cues = [
        Segment(1, 0.5, 1, "", "Male line.", "man"),
        Segment(2, 2, 2.5, "", "Female line.", "woman"),
    ]
    output = tmp_path / "voice.wav"
    build_narration(
        video,
        cues,
        "en",
        options,
        speech,
        output,
        tmp_path / "speech-cache",
        lambda _: None,
        Event(),
    )
    samples = read_pcm(output)
    first = samples[int(0.5 * SAMPLE_RATE) : int(0.8 * SAMPLE_RATE)]
    second = samples[2 * SAMPLE_RATE : int(2.3 * SAMPLE_RATE)]
    assert power(first, 600) > power(first, 900) * 10
    assert power(second, 900) > power(second, 600) * 10
    assert len(speech.calls) == 2
    changed = replace(options, speakers=(profiles()[0], replace(profiles()[1], pitch=3)))
    build_narration(
        video,
        cues,
        "en",
        changed,
        speech,
        output,
        tmp_path / "speech-cache",
        lambda _: None,
        Event(),
    )
    assert len(speech.calls) == 3 and speech.calls[-1][1:] == ("female", 3)
    assert audio_options(json.loads(json.dumps(asdict(changed)))) == changed
    alignment = json.loads((tmp_path / "voice-alignment.json").read_text(encoding="utf8"))
    assert [item["speaker"] for item in alignment["groups"]] == ["man", "woman"]
    with pytest.raises(WorkflowError, match="speakers.overlap"):
        build_narration(
            video,
            [cues[0], replace(cues[1], start=0.7)],
            "en",
            options,
            speech,
            output,
            tmp_path / "speech-cache",
            lambda _: None,
            Event(),
        )


@pytest.mark.parametrize("aspect", ["9:16", "1:1", "16:9"])
def test_clip_real_duration_dimensions_audio_and_source_preserved(video, tmp_path, aspect):
    before = hashlib.sha256(video.read_bytes()).hexdigest()
    clip = ClipOptions(start=1, end=3, aspect=aspect, size=480)
    output = tmp_path / "trimmed.mp4"
    events = []
    render_clip(video, clip, output, Event(), events.append)
    with av.open(str(output)) as media:
        width, height = media.streams.video[0].width, media.streams.video[0].height
        assert media.streams.audio and next(media.decode(video=0))
    assert abs(media_duration(output) - 2) < 0.12
    assert (
        width < height
        if aspect == "9:16"
        else width == height
        if aspect == "1:1"
        else width > height
    )
    assert hashlib.sha256(video.read_bytes()).hexdigest() == before
    assert events and max(events) <= 99
    shifted = clip_segments(
        [Segment(1, 0.5, 1.5, "", "A", "man"), Segment(2, 2, 4, "", "B", "woman")], clip, 6
    )
    assert [(cue.start, cue.end, cue.speaker) for cue in shifted] == [
        (0, 0.5, "man"),
        (1, 2, "woman"),
    ]


def test_combined_clip_speakers_subtitles_audio_and_revision_rollback(video, tmp_path, monkeypatch):
    pipeline = Pipeline(
        tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator(), CharacterSpeech()
    )
    info = pipeline.downloader.probe(str(video), Event())
    result = pipeline.run(
        info, Options(mode="transcribe", embed_subtitles=False), lambda _: None, Event()
    )
    cues = [Segment(1, 0.5, 1.5, "A", "Male.", "man"), Segment(2, 2, 4, "B", "Female.", "woman")]
    edited = replace(
        result,
        options=replace(
            result.options,
            clip=ClipOptions(1, 3, "1:1", size=480),
            embed_subtitles=True,
            subtitle_style="soft",
            audio=AudioOptions(
                generate_voice=True, engine="windows", mute_original=True, speakers=profiles()
            ),
        ),
    )
    updated = pipeline.save_edits(edited, cues, lambda _: None, Event())
    assert abs(media_duration(updated.export_path) - 2) < 0.12
    assert "00:00:00,000 --> 00:00:00,500" in updated.subtitle_path.read_text(encoding="utf8")
    assert "00:00:01,000 --> 00:00:02,000" in updated.subtitle_path.read_text(encoding="utf8")
    loaded = load_job(updated.output_dir)
    assert loaded.segments == cues and loaded.options == edited.options
    with av.open(str(updated.export_path)) as media:
        assert media.streams.video[0].width == media.streams.video[0].height == 480
        assert len(media.streams.subtitles) == 1
    assert power(pcm(updated.export_path)[: int(0.3 * SAMPLE_RATE)], 600) > 100
    before = updated.export_path.read_bytes()
    import video_ai_studio.services.pipeline as pipeline_module

    monkeypatch.setattr(
        pipeline_module,
        "render_clip",
        lambda *args: (_ for _ in ()).throw(WorkflowError("clip.invalid")),
    )
    with pytest.raises(WorkflowError):
        pipeline.save_edits(updated, cues, lambda _: None, Event())
    assert load_job(updated.output_dir).export_path == updated.export_path
    assert updated.export_path.read_bytes() == before


def test_download_only_clip_runs_without_asr_and_can_restore_original(video, tmp_path):
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    pipeline.transcriber.prepare = lambda: pytest.fail("Download-only must not load a model")
    info = pipeline.downloader.probe(str(video), Event())
    result = pipeline.run(
        info,
        Options(mode="download", clip=ClipOptions(2, 4, "1:1", size=480)),
        lambda _: None,
        Event(),
    )
    assert not result.segments and result.subtitle_path is None
    assert abs(media_duration(result.export_path) - 2) < 0.12
    assert abs(media_duration(result.video_path) - 6) < 0.12
    assert result.timings["subtitles"] > 0
    restored = pipeline.save_edits(
        replace(result, options=replace(result.options, clip=ClipOptions())),
        [],
        lambda _: None,
        Event(),
    )
    assert restored.export_path is None and restored.video_path.is_file()


@pytest.mark.parametrize("style", ["burn", "overlay", "none"])
def test_final_aspect_includes_the_subtitle_band(video, tmp_path, style):
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    info = pipeline.downloader.probe(str(video), Event())
    options = Options(
        mode="transcribe",
        embed_subtitles=style != "none",
        subtitle_style="burn" if style == "none" else style,
        clip=ClipOptions(0, 2, "9:16", size=480),
    )
    result = pipeline.run(info, options, lambda _: None, Event())
    with av.open(str(result.export_path)) as media:
        assert (media.streams.video[0].width, media.streams.video[0].height) == (480, 854)
        frames = list(media.decode(video=0))
        assert frames
        pixels = frames[len(frames) // 4].to_ndarray(format="rgb24")
        if style != "none":
            assert (
                (pixels[:, :, 0] > 180) & (pixels[:, :, 1] > 180) & (pixels[:, :, 2] > 180)
            ).sum() > 10


def test_crop_position_changes_the_retained_picture(tmp_path):
    source = tmp_path / "split-colors.mp4"
    subprocess.run(
        [
            ffmpeg_executable(),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=red:s=160x180:r=5:d=2[l];color=c=blue:s=160x180:r=5:d=2[r];[l][r]hstack=inputs=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(source),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    colors = []
    for position in (0, 100):
        output = tmp_path / f"crop-{position}.mp4"
        render_clip(
            source,
            ClipOptions(aspect="1:1", framing="crop", position_x=position, size=480),
            output,
            Event(),
        )
        with av.open(str(output)) as media:
            colors.append(next(media.decode(video=0)).to_ndarray(format="rgb24")[240, 240])
    assert int(colors[0][0]) > int(colors[0][2]) + 100
    assert int(colors[1][2]) > int(colors[1][0]) + 100


def test_batch_closes_after_cancel_and_offline_online_voice_is_blocked(app, tmp_path):
    from time import sleep

    class Slow(CheckedDownloader):
        def probe(self, source, cancel):
            while not cancel.wait(0.01):
                sleep(0.001)
            raise Cancelled()

    dialog = BatchDialog(
        Options(), Pipeline(tmp_path, Slow(), StubTranscriber(), StubTranslator()), text
    )
    dialog.sources.setPlainText("https://example.com/a")
    dialog.prepare.click()
    dialog.reject()
    wait_for(app, lambda: dialog._thread is None)
    assert not dialog.items and dialog._pending_close
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    pipeline = Pipeline(tmp_path, CheckedDownloader(), StubTranscriber(), StubTranslator())
    options = Options(audio=AudioOptions(generate_voice=True, allow_online=True))
    dialog = BatchDialog(options, pipeline, text)
    submitted = []
    dialog.submitted.connect(lambda *_: submitted.append(True))
    dialog.sources.setPlainText("https://example.com/a")
    dialog.prepare.click()
    wait_for(app, lambda: dialog._thread is None)
    network_policy().set_mode("offline")
    dialog._refresh()
    assert not dialog.submit.isEnabled()
    dialog._submit()
    assert not submitted
    dialog.reject()
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_main_download_clip_reexport_uses_new_export_and_original_timeline(app, tmp_path, video):
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    info = pipeline.downloader.probe(str(video), Event())
    result = pipeline.run(info, Options(mode="download"), lambda _: None, Event())
    window = MainWindow(
        QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat), pipeline=pipeline
    )
    try:
        window._result = result
        window._populate_editor()
        window._select_step("complete")
        window._refresh_controls()
        assert window.save_button.isEnabled() and not window.save_button.isHidden()
        window._clip_options = ClipOptions(1, 3, "1:1", size=480)
        window._editor_changed()
        window.save_button.click()
        wait_for(app, lambda: not window._busy and not window._jobs.any_threads(), timeout=20)
        assert (
            window._result.export_path
            and abs(media_duration(window._result.export_path) - 2) < 0.12
        )
        assert window.preview._source == window._result.export_path
        assert window._result.options.clip.start == 1
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_profile_assignment_and_clip_dialog_retranslate_and_draft(app, tmp_path, video):
    language = ["vi"]

    def tr(key, **params):
        return translate(language[0], key).format(**params)

    cues = [Segment(1, 0.5, 1, "A", "First"), Segment(2, 2, 3, "B", "Second")]
    dialog = SpeakersDialog(AudioOptions(), cues, tr)
    selectors = [dialog.lines.cellWidget(row, 2) for row in range(2)]
    selectors[0].setCurrentIndex(selectors[0].findData("male"))
    selectors[1].setCurrentIndex(selectors[1].findData("female"))
    language[0] = "en"
    dialog.retranslate()
    assert dialog.lines.cellWidget(0, 2) is selectors[0] and selectors[0].currentData() == "male"
    dialog._save()
    assert dialog.assignments == {1: "male", 2: "female"} and dialog.saved_audio.speakers
    clip_dialog = ClipDialog(ClipOptions(), tr, video=video, duration=6)
    wait_for(app, lambda: clip_dialog._thread is None)
    assert not clip_dialog.preview.image.isNull()
    clip_dialog.start.setValue(1)
    clip_dialog.to_end.setChecked(False)
    clip_dialog.end.setValue(3)
    clip_dialog.aspect.setCurrentIndex(clip_dialog.aspect.findData("9:16"))
    clip_dialog._save()
    assert clip_dialog.saved == ClipOptions(1, 3, "9:16")
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Video"),
        Options(embed_subtitles=False),
        lambda _: None,
        Event(),
    )
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings, pipeline=pipeline)
    try:
        window._result = result
        window._populate_editor()
        window._audio_options = dialog.saved_audio
        window._clip_options = clip_dialog.saved
        window.editor.item(0, 0).setData(Qt.ItemDataRole.UserRole + 1, "male")
        window._refresh_speaker_cells()
        window._dirty = True
        window._persist_draft()
        window._populate_editor()
        window._restore_draft()
        assert window._editor_segments()[0].speaker == "male"
        assert window._clip_options == clip_dialog.saved
        assert window._audio_options == dialog.saved_audio
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        dialog.deleteLater()
        clip_dialog.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.mark.parametrize(
    "options",
    [ClipOptions(-1), ClipOptions(2, 1), ClipOptions(aspect="bad"), ClipOptions(size=721)],
)
def test_invalid_clip_never_starts_export(options):
    with pytest.raises(WorkflowError):
        clip_range(options, 6)
