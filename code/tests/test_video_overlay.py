"""Editable cover/text: real pixels, album images, revisions, resume and Qt UI."""

import json
from dataclasses import asdict, replace
from threading import Event, get_ident

import av
import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from test_caption_music import frame_at
from test_douyin_album import NOTE, downloader
from test_douyin_album import served_album as served_album
from test_narration import video as video
from test_pipeline import StubTranscriber, StubTranslator
from test_workflow_ui import app as app
from test_workflow_ui import wait_for
from test_workflow_ui import window as window

from video_ai_studio.domain.workflow import (
    Cancelled,
    ClipOptions,
    JobResult,
    Options,
    Segment,
    VideoInfo,
    VideoOverlay,
    WorkflowError,
)
from video_ai_studio.media.clips import render_clip
from video_ai_studio.media.video_overlay import overlay_geometry, overlay_image
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services import export_checkpoint
from video_ai_studio.services.checkpoints import digest, file_digest, file_identity
from video_ai_studio.services.export_checkpoint import CHUNK_SECONDS
from video_ai_studio.services.export_workspace import ExportWorkspace
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import load_job, read_options
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.video_overlay import VideoOverlayDialog


def cover(**changes):
    return replace(
        VideoOverlay(
            enabled=True,
            text="Brand",
            left_percent=10,
            top_percent=20,
            width_percent=80,
            height_percent=50,
        ),
        **changes,
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"enabled": 1},
        {"left_percent": -1},
        {"width_percent": 101},
        {"top_percent": 95, "height_percent": 10},
        {"text": "x" * 501},
        {"background_color": "white"},
        {"font_scale": True},
    ],
)
def test_invalid_overlay_is_rejected(changes):
    with pytest.raises(WorkflowError, match="cover.invalid"):
        replace(VideoOverlay(), **changes).validate()


def test_overlay_options_roundtrip_and_old_default():
    options = replace(Options(), overlay=cover(text="Nội dung mới"))
    assert read_options(json.loads(json.dumps(asdict(options)))) == options
    old = asdict(options)
    old.pop("overlay")
    assert read_options(old).overlay == VideoOverlay()
    with pytest.raises(WorkflowError, match="cover.text_too_large"):
        overlay_geometry(cover(text="x " * 150, height_percent=5), 320, 180)


def test_whitespace_does_not_add_invisible_overflow():
    assert overlay_geometry(cover(text="Brand" + " " * 100), 320, 180).lines == ("Brand",)
    assert overlay_geometry(cover(text=" \n "), 320, 180).lines == ()


def test_non_latin_text_is_wrapped_using_measured_font_width():
    from PIL import ImageFont

    from video_ai_studio.media.video_overlay import overlay_font

    overlay = cover(text="天津生日布置" * 6)
    geometry = overlay_geometry(overlay, 320, 180)
    try:
        font = ImageFont.truetype(str(overlay_font(overlay.text)[1]), geometry.font_size)
    except OSError:
        font = ImageFont.load_default(size=geometry.font_size)
    assert all(
        font.getlength(line) <= geometry.width - 2 * geometry.margin for line in geometry.lines
    )


def test_real_video_and_image_cover_are_white_with_editable_dark_text(video, tmp_path):
    source_hash = file_digest(video)
    overlay = cover(text="Nội dung mới")
    output = tmp_path / "Khung trắng.mp4"
    render_clip(video, ClipOptions(), output, Event(), overlay=overlay)
    for index in (5, 35, 55):
        image = frame_at(output, index)
        assert image[45, 40].min() > 235
        assert image[10, 10, 2] > 220 and image[10, 10, 0] < 20
        region = image[50:120, 70:260]
        assert (region.max(axis=2) < 60).sum() > 20
    painted = np.asarray(overlay_image(Image.new("RGB", (320, 180), "blue"), overlay))
    assert painted[45, 40].min() == 255
    assert (painted[50:120, 70:260].max(axis=2) < 60).sum() > 20
    assert file_digest(video) == source_hash


def test_empty_text_and_ass_characters_do_not_draw_outside_cover(video, tmp_path):
    blank = tmp_path / "blank.mp4"
    render_clip(video, ClipOptions(), blank, Event(), overlay=cover(text=""))
    assert frame_at(blank)[45:120, 40:270].min() > 230
    punctuation = tmp_path / "punctuation.mp4"
    render_clip(
        video, ClipOptions(), punctuation, Event(), overlay=cover(text=r"{\pos(0,0)} literal")
    )
    image = frame_at(punctuation)
    assert image[:30, :, 0].max() < 20  # User text cannot become ASS commands.


@pytest.mark.parametrize("style", ["burn", "overlay", "soft"])
def test_cover_is_independent_of_subtitle_style(video, tmp_path, style):
    result = JobResult(
        VideoInfo("local", "Test"),
        Options(
            mode="transcribe", subtitle_style=style, overlay=cover(top_percent=5, height_percent=35)
        ),
        tmp_path / "job",
        video,
        source_language="en",
    )
    result.output_dir.mkdir()
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    updated = pipeline.save_edits(
        result, [Segment(1, 0, 1, "Hello", "Caption")], lambda _: None, Event()
    )
    assert frame_at(updated.export_path)[15, 40].min() > 235
    with av.open(str(updated.export_path)) as media:
        assert len(media.streams.subtitles) == int(style == "soft")


def test_album_exports_edited_images_and_keeps_originals_and_previous_revision(
    served_album, tmp_path
):
    instance = downloader()
    info = instance.probe(NOTE, Event())
    pipeline = Pipeline(tmp_path, instance, StubTranscriber(), StubTranslator())
    result = pipeline.run(info, Options(mode="download"), lambda _: None, Event())
    original = file_digest(result.video_path)
    photo = file_digest(result.output_dir / "album/001.png")
    overlay = cover(
        left_percent=5, width_percent=90, top_percent=75, height_percent=20, text="Brand"
    )
    edited = replace(result, options=replace(result.options, overlay=overlay))
    updated = pipeline.save_edits(edited, [], lambda _: None, Event())
    target = updated.export_path.parent / "album-images/001.png"
    assert target.is_file() and (target.parent / "002.png").is_file()
    assert np.asarray(Image.open(target))[125, 10].min() == 255
    assert frame_at(updated.export_path)[125, 10].min() > 235
    assert file_digest(result.video_path) == original
    assert file_digest(result.output_dir / "album/001.png") == photo
    assert load_job(result.output_dir).options.overlay == overlay
    old_movie, old_image = file_digest(updated.export_path), file_digest(target)
    again = pipeline.save_edits(
        replace(updated, options=replace(updated.options, overlay=replace(overlay, text="New"))),
        [],
        lambda _: None,
        Event(),
    )
    assert again.export_path != updated.export_path
    assert file_digest(updated.export_path) == old_movie and file_digest(target) == old_image
    assert file_digest(again.export_path.parent / "album-images/001.png") != old_image
    clean = pipeline.save_edits(
        replace(again, options=replace(again.options, overlay=VideoOverlay())),
        [],
        lambda _: None,
        Event(),
    )
    assert clean.export_path is None and file_digest(clean.video_path) == original


def test_chunked_cover_resumes_completed_parts(video, tmp_path, monkeypatch):
    monkeypatch.setattr(export_checkpoint, "CHUNK_SECONDS", 2)
    result = JobResult(
        VideoInfo("local", "Test"),
        Options(mode="download", overlay=cover()),
        tmp_path / "job",
        video,
    )
    result.output_dir.mkdir()
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    cancel = Event()

    def stop(event):
        if event.message == "checkpoint.export_saved" and event.params["count"] == 1:
            cancel.set()

    with pytest.raises(Cancelled):
        pipeline.save_edits(result, [], stop, cancel)
    original, starts = export_checkpoint.render_clip, []

    def observed(video, clip, *args, **kwargs):
        starts.append(clip.start)
        return original(video, clip, *args, **kwargs)

    monkeypatch.setattr(export_checkpoint, "render_clip", observed)
    updated = pipeline.save_edits(result, [], lambda _: None, Event())
    assert starts and all(start >= 2 for start in starts)
    for index in (5, 25, 45):
        assert frame_at(updated.export_path, index)[45, 40].min() > 235


def test_disabled_overlay_keeps_pre_upgrade_export_chunks(video, tmp_path):
    result = JobResult(VideoInfo("local", "Test"), Options(), tmp_path / "job", video)
    options = asdict(result.options)
    options.pop("overlay")
    for key in (
        "auto_cover",
        "cover_search_height_percent",
        "cover_padding_percent",
        "vertical_position_percent",
    ):
        options["appearance"].pop(key)
    key = digest(
        {
            "version": 2,
            "chunk_seconds": CHUNK_SECONDS,
            "source": file_identity(video),
            "options": options,
            "segments": [],
            "language": result.source_language,
        }
    )
    folder = result.output_dir / ".export-work" / key[:16]
    folder.mkdir(parents=True)
    part = folder / "part-00000.mp4"
    part.write_bytes(b"verified old part")
    (folder / "checkpoint.json").write_text(
        json.dumps(
            {
                "version": 1,
                "fingerprint": key,
                "files": {part.name: {"bytes": part.stat().st_size, "sha256": file_digest(part)}},
            }
        ),
        encoding="utf8",
    )
    assert ExportWorkspace(result, []).valid(part.name)
    changed = replace(result, options=replace(result.options, overlay=cover()))
    assert not ExportWorkspace(changed, []).valid(part.name)


def test_dialog_preview_drag_text_language_and_worker(app, video, monkeypatch):
    language, threads = ["vi"], []
    original = av.open

    def observed(*args, **kwargs):
        threads.append(get_ident())
        return original(*args, **kwargs)

    monkeypatch.setattr(av, "open", observed)
    dialog = VideoOverlayDialog(
        cover(left_percent=15, top_percent=40, width_percent=60, height_percent=30),
        lambda key, **params: translate(language[0], key).format(**params),
        video,
    )
    dialog.show()
    try:
        wait_for(app, lambda: dialog._worker is None)
        assert threads and all(thread != get_ident() for thread in threads)
        scale, origin = dialog.preview.mapping()
        width, height = dialog.preview.dimensions()
        start = origin + QPointF(width * 0.45 * scale, height * 0.55 * scale)
        end = start + QPointF(width * 0.1 * scale, -height * 0.1 * scale)
        QTest.mousePress(dialog.preview, Qt.MouseButton.LeftButton, pos=start.toPoint())
        QTest.mouseMove(dialog.preview, end.toPoint())
        QTest.mouseRelease(dialog.preview, Qt.MouseButton.LeftButton, pos=end.toPoint())
        assert abs(dialog._spins["left_percent"].value() - 25) <= 1
        assert abs(dialog._spins["top_percent"].value() - 30) <= 1
        dialog.content.setPlainText("Tuyên")
        language[0] = "en"
        dialog.retranslate()
        assert dialog.content.toPlainText() == "Tuyên" and dialog.windowTitle() == "Cover & text"
        dialog._save()
        assert dialog.saved.text == "Tuyên" and dialog.saved.enabled
    finally:
        dialog.reject()
        wait_for(app, lambda: dialog._worker is None)
        dialog.deleteLater()
        app.processEvents()


def test_wizard_cover_exports_album_and_draft_restores_content(
    app, window, served_album, monkeypatch
):
    window._pipeline.downloader = downloader()
    window.source_input.setText(NOTE)
    wait_for(app, lambda: window._info is not None and window._probe_worker is None)

    def apply():
        dialog = window._overlay_dialog
        dialog.enabled.setChecked(True)
        dialog._spins["top_percent"].setValue(75)
        dialog._spins["height_percent"].setValue(20)
        dialog._spins["left_percent"].setValue(5)
        dialog._spins["width_percent"].setValue(90)
        dialog.content.setPlainText("Brand")
        dialog._save()

    QTimer.singleShot(0, apply)
    window.cover_options_button.click()
    window.start_button.click()
    wait_for(app, lambda: window._result is not None and not window._busy, timeout=15)
    result = window._result
    assert result.export_path is not None and window.cover_result_button.isEnabled()
    opened = []
    monkeypatch.setattr(
        QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()) or True
    )
    window.album_images_button.click()
    assert opened[-1].endswith("album-images")
    window._overlay_options = replace(window._overlay_options, text="New")
    window._editor_changed()
    window._persist_draft()
    window._overlay_options = VideoOverlay()
    window._restore_draft()
    assert window._overlay_options.text == "New"
