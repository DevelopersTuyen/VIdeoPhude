"""Timeline edits, real joined media, persisted drafts and resumable export."""

import json
import subprocess
from dataclasses import replace
from threading import Event

import av
import pytest
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication
from test_caption_music import frame_at
from test_pipeline import StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.timeline import Timeline, remap_cues, validate_parts
from video_ai_studio.domain.workflow import (
    Cancelled,
    ClipOptions,
    JobResult,
    Options,
    Segment,
    SubtitleAppearance,
    VideoInfo,
    WorkflowError,
)
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.services.timeline_export import edit_matches, prepare_timeline
from video_ai_studio.storage.jobs import load_job, write_manifest
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.job_manager import JobManager
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.video_editor import VideoEditorDialog


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def text(key, **params):
    return translate("vi", key).format(**params)


@pytest.fixture
def result(tmp_path):
    directory = tmp_path / "Tác vụ thử"
    directory.mkdir()
    video = directory / "source.mp4"
    subprocess.run(
        [
            ffmpeg_executable(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=red:s=320x180:r=25:d=2",
            "-f",
            "lavfi",
            "-i",
            "color=blue:s=320x180:r=25:d=2",
            "-f",
            "lavfi",
            "-i",
            "color=green:s=320x180:r=25:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=6",
            "-filter_complex",
            "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
            "-map",
            "[v]",
            "-map",
            "3:a",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(video),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    current = JobResult(
        VideoInfo(str(video), "Synthetic", 6),
        Options(mode="transcribe", subtitle_style="overlay"),
        directory,
        video,
        [
            Segment(1, 0.2, 1.8, "Red", "Red"),
            Segment(2, 2.2, 3.8, "Blue", "Blue"),
            Segment(3, 4.2, 5.8, "Green", "Green"),
        ],
        source_language="en",
        stage="complete",
    )
    write_manifest(current, "completed")
    return current


@pytest.mark.parametrize(
    "parts", [[], [(1, 1)], [(0, float("nan"))], [(-1, 2)], [(True, 2)], [(0, 7)]]
)
def test_invalid_parts(parts):
    with pytest.raises(WorkflowError):
        validate_parts(parts, 6)


def test_split_reorder_remove_trim_preserve_speakers_and_unique_cues():
    cue = Segment(7, 0.5, 3.5, "Original", "Translated", "speaker-1")
    state = Timeline(((0, 4),), (cue,))
    split = state.split(2)
    assert split.parts == ((0, 2), (2, 4)) and split.cues == (cue,)
    swapped = split.rearrange([1, 0])
    assert swapped.parts == ((2, 4), (0, 2))
    assert [(s.start, s.end) for s in swapped.cues] == [(0, 1.5), (2.5, 4)]
    assert len({s.id for s in swapped.cues}) == 2
    assert all(s.speaker == "speaker-1" for s in swapped.cues)
    removed = swapped.rearrange([1])
    assert [(s.start, s.end) for s in removed.cues] == [(0.5, 2)]
    trimmed = removed.trim(0, 1, 1.8)
    assert trimmed.parts == ((1, 1.8),)
    assert trimmed.cues[0].start == 0 and trimmed.cues[0].end == pytest.approx(0.8)
    with pytest.raises(WorkflowError):
        trimmed.split(0)
    with pytest.raises(WorkflowError):
        trimmed.trim(0, 0, 2)


def test_real_assembly_reorders_pixels_audio_and_keeps_source(result):
    before = file_digest(result.video_path)
    updated = prepare_timeline(result, [(4, 6), (0, 1)], lambda _: None, Event())
    assert media_duration(updated.video_path) == pytest.approx(3, abs=0.09)
    first, second = frame_at(updated.video_path, 5), frame_at(updated.video_path, 60)
    assert first[50, 50, 1] > 90 and first[50, 50, 0] < 30
    assert second[50, 50, 0] > 200 and second[50, 50, 1] < 30
    with av.open(str(updated.video_path)) as media:
        assert len(media.streams.audio) == 1
        assert sum(
            frame.samples / frame.sample_rate for frame in media.decode(audio=0)
        ) == pytest.approx(3, abs=0.1)
    assert file_digest(result.video_path) == before
    assert load_job(result.output_dir).video_path == result.video_path
    assert (
        prepare_timeline(result, [(4, 6), (0, 1)], lambda _: None, Event()).video_path
        == updated.video_path
    )


def test_cancel_then_resume_reuses_rendered_cut_without_changing_manifest(result, monkeypatch):
    import video_ai_studio.services.timeline_export as service

    original, cancel, calls = service.render_clip, Event(), []
    before = (result.output_dir / "job.json").read_bytes()

    def render(*args, **kwargs):
        calls.append((args[1].start, args[1].end))
        original(*args, **kwargs)
        if len(calls) == 1:
            cancel.set()

    monkeypatch.setattr(service, "render_clip", render)
    with pytest.raises(Cancelled):
        prepare_timeline(result, [(4, 6), (0, 1)], lambda _: None, cancel)
    assert (result.output_dir / "job.json").read_bytes() == before
    cancel.clear()
    updated = prepare_timeline(result, [(4, 6), (0, 1)], lambda _: None, cancel)
    assert calls == [(4, 6), (0, 1)] and updated.video_path.is_file()


def test_many_short_cuts_do_not_accumulate_aac_padding(result):
    parts = [(index * 0.2, (index + 1) * 0.2) for index in range(10)]
    updated = prepare_timeline(result, parts, lambda _: None, Event())
    assert media_duration(updated.video_path) == pytest.approx(2, abs=0.06)
    with av.open(str(updated.video_path)) as media:
        assert sum(
            frame.samples / frame.sample_rate for frame in media.decode(audio=0)
        ) == pytest.approx(2, abs=0.05)


def test_silent_source_and_whole_video_fast_path(result):
    silent = result.output_dir / "silent.mp4"
    subprocess.run(
        [
            ffmpeg_executable(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(result.video_path),
            "-an",
            "-c:v",
            "copy",
            str(silent),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    base = replace(result, video_path=silent)
    assert prepare_timeline(base, [(0, 6)], lambda _: None, Event()).video_path == silent
    updated = prepare_timeline(base, [(4, 5), (0, 1)], lambda _: None, Event())
    assert media_duration(updated.video_path) == pytest.approx(2, abs=0.06)
    with av.open(str(updated.video_path)) as media:
        assert not media.streams.audio


def test_export_queue_restart_uses_timeline_and_does_not_repeat_ai(app, result, tmp_path):
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    cues = list(remap_cues(result.segments, [(4, 6), (0, 1)]))
    manager = JobManager(pipeline, tmp_path, max_active=0)
    identifier = manager.enqueue_edit(result, cues, timeline=[(4, 6), (0, 1)])
    intent = json.loads((result.output_dir / "pending-edit.json").read_text(encoding="utf8"))
    manager.shutdown()
    restored = JobManager(pipeline, tmp_path)
    try:
        assert restored.restore() == 1
        assert restored.resume(identifier)
        wait_for(app, lambda: not restored.any_threads(), timeout=30)
        entry = restored.entry(identifier)
        assert entry.status == "completed", entry.error
        current = load_job(result.output_dir)
        assert current.info.duration == 3 and current.video_path != result.video_path
        assert current.export_path.is_file() and current.segments == cues
        assert edit_matches(current, intent)
        assert pipeline.transcriber.calls == 0
        assert "Green" in current.subtitle_path.read_text(encoding="utf8")
        assert media_duration(current.export_path) == pytest.approx(3, abs=0.15)
    finally:
        restored.shutdown()
        wait_for(app, lambda: not restored.any_threads())


def test_editor_split_text_position_undo_language_and_cancel(app, result):
    language = ["vi"]
    dialog = VideoEditorDialog(
        result,
        result.segments,
        SubtitleAppearance(),
        ClipOptions(),
        "overlay",
        lambda key, **p: translate(language[0], key).format(**p),
    )
    dialog.show()
    try:
        app.processEvents()
        dialog.seek_to(2)
        dialog.split.click()
        assert dialog.state.parts == ((0, 2), (2, 6))
        dialog.parts.setCurrentRow(0)
        dialog.right.click()
        assert dialog.state.parts == ((2, 6), (0, 2))
        assert dialog.state.cues[0].text == "Blue"
        dialog.table.item(0, 2).setText("Đã sửa phụ đề")
        dialog.caption_position.setValue(22)
        assert dialog.canvas.appearance.vertical_position_percent == 22
        dialog.undo.click()
        assert dialog.state.cues[0].text == "Blue"
        dialog.redo.click()
        assert dialog.state.cues[0].text == "Đã sửa phụ đề"
        table, player = dialog.table, dialog.player
        language[0] = "en"
        dialog.retranslate()
        assert dialog.table is table and dialog.player is player
        assert dialog.split.text() == "Split at playhead"
        dialog.reject()
        assert dialog.saved is None and result.segments[0].text == "Red"
        assert dialog.player.source().isEmpty()
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.processEvents()


def test_unknown_duration_keeps_current_unsaved_cues_and_invalid_input_is_blocked(app, result):
    base = replace(result, info=replace(result.info, duration=None))
    cues = [replace(result.segments[0], text="Unsaved text"), *result.segments[1:]]
    dialog = VideoEditorDialog(base, cues, SubtitleAppearance(), ClipOptions(), "overlay", text)
    dialog.show()
    try:
        wait_for(app, lambda: not dialog._unknown_duration)
        assert dialog.state.cues[0].text == "Unsaved text"
        assert dialog.state.duration == pytest.approx(6, abs=0.03)
        dialog.table.item(0, 0).setText("NaN")
        dialog._seek_cue(0, 0)
        dialog._save(True)
        assert dialog.saved is None and dialog.error.text()
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.processEvents()


def test_qt_playback_seeks_after_load_and_plays_the_clip_after_source_end(app, result):
    dialog = VideoEditorDialog(
        result, [], SubtitleAppearance(), ClipOptions(), "overlay", text, parts=[(5.5, 6), (0, 0.5)]
    )
    frames = []
    dialog.sink.videoFrameChanged.connect(
        lambda frame: frames.append(frame.startTime() / 1_000_000) if frame.isValid() else None
    )
    dialog.audio.setMuted(True)
    dialog.show()
    try:
        dialog._play()
        wait_for(app, lambda: dialog._position >= 0.999, timeout=10)
        assert any(5.5 <= timestamp < 6 for timestamp in frames)
        assert any(0.1 < timestamp < 0.5 for timestamp in frames)
        assert dialog.canvas.image.pixelColor(50, 50).red() > 200
        assert not dialog.player.errorString()
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.processEvents()


@pytest.mark.parametrize("download_only", [False, True])
def test_ui_apply_draft_reopen_export_and_old_revision_stays(
    app, result, tmp_path, monkeypatch, download_only
):
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    original = pipeline.save_edits(result, result.segments, lambda _: None, Event())
    old_export = file_digest(original.export_path)
    if download_only:
        original = replace(
            original,
            options=replace(original.options, mode="download", embed_subtitles=False),
            segments=[],
            json_path=None,
        )
        write_manifest(original, "completed")
    window = MainWindow(
        QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat),
        project_root=tmp_path,
        pipeline=pipeline,
    )

    def factory(*args, **kwargs):
        dialog = VideoEditorDialog(*args, **kwargs)

        def apply():
            if download_only:
                dialog.seek_to(2.2)
                dialog._add_cue()
            dialog.seek_to(2)
            dialog.split.click()
            dialog.parts.setCurrentRow(0)
            dialog.remove.click()
            dialog.table.item(0, 2).setText("Edited blue")
            dialog._save(False)

        QTimer.singleShot(0, apply)
        return dialog

    monkeypatch.setattr("video_ai_studio.ui.main_window.VideoEditorDialog", factory)
    try:
        window._open_job(original.output_dir)
        window._open_video_editor()
        assert window._timeline_parts == ((2, 6),)
        assert window.editor.item(0, 3).text() == "Edited blue"
        assert window.preview.isHidden()
        assert not window.clip_result_button.isEnabled()
        saved = json.loads(window._draft_path(original).read_text(encoding="utf8"))
        assert saved["timeline_parts"] == [[2, 6]]
        window._populate_editor()
        window._restore_draft()
        assert window._timeline_parts == ((2, 6),)
        window._save_edits()
        wait_for(app, lambda: not window._busy, timeout=30)
        assert window._result.export_path != original.export_path
        assert file_digest(original.export_path) == old_export
        assert window._result.segments[0].text == "Edited blue"
        assert window._timeline_parts is None and not window.preview.isHidden()
        assert pipeline.transcriber.calls == 0
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks and not window._jobs.any_threads())
        window.deleteLater()
        app.processEvents()
