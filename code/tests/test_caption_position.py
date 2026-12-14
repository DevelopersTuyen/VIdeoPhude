"""Caption movement: rendered text/background, mouse coordinates and durable edits."""

import json
from dataclasses import asdict, replace
from threading import Event

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QSettings, Qt, QTimer
from PySide6.QtGui import QImage, QMouseEvent
from PySide6.QtWidgets import QApplication
from test_caption_music import frame_at
from test_narration import video as video
from test_pipeline import StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    ClipOptions,
    JobResult,
    Options,
    Segment,
    SubtitleAppearance,
    VideoInfo,
    WorkflowError,
)
from video_ai_studio.media.clips import frame_size
from video_ai_studio.media.subtitles import burn_subtitles, caption_geometry
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services.checkpoints import digest, file_digest, file_identity
from video_ai_studio.services.export_checkpoint import CHUNK_SECONDS
from video_ai_studio.services.export_workspace import ExportWorkspace
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import load_job, read_options
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.subtitle_appearance import SubtitleAppearanceDialog


@pytest.mark.parametrize("value", [-1, 101, True, 12.5, "50"])
def test_invalid_position_is_rejected(value):
    with pytest.raises(WorkflowError, match="error.options"):
        SubtitleAppearance(vertical_position_percent=value).validate()


def test_old_options_default_to_bottom_and_new_position_roundtrips():
    old = asdict(Options())
    old["appearance"].pop("vertical_position_percent")
    assert read_options(old).appearance.vertical_position_percent == 100
    current = replace(Options(), appearance=SubtitleAppearance(vertical_position_percent=23))
    assert read_options(json.loads(json.dumps(asdict(current)))) == current


@pytest.mark.parametrize("schema", ["legacy", "preview"])
def test_completed_export_chunks_survive_upgrade_at_default_position(video, tmp_path, schema):
    cues = [Segment(1, 0, 1, "Caption", "Caption")]
    result = JobResult(
        VideoInfo("local", "Synthetic"),
        Options(subtitle_style="overlay"),
        tmp_path / "job",
        video,
        source_language="en",
    )
    old_options = asdict(result.options)
    if schema == "legacy":
        old_options["appearance"].pop("vertical_position_percent")
    signature = {
        "version": 2,
        "chunk_seconds": CHUNK_SECONDS,
        "source": file_identity(video),
        "options": old_options,
        "segments": [asdict(item) for item in cues],
        "language": "en",
    }
    old_key = digest(signature)
    directory = result.output_dir / ".export-work" / old_key[:16]
    directory.mkdir(parents=True)
    part = directory / "part-00000.mp4"
    part.write_bytes(b"previously verified export artifact")
    (directory / "checkpoint.json").write_text(
        json.dumps(
            {
                "version": 1,
                "fingerprint": old_key,
                "files": {part.name: {"bytes": part.stat().st_size, "sha256": file_digest(part)}},
            }
        ),
        encoding="utf8",
    )
    restored = ExportWorkspace(result, cues)
    assert restored.key == old_key and restored.valid(part.name)
    moved = replace(
        result,
        options=replace(
            result.options, appearance=SubtitleAppearance(vertical_position_percent=50)
        ),
    )
    assert not ExportWorkspace(moved, cues).valid(part.name)


@pytest.mark.parametrize("position", [0, 50, 100])
def test_real_export_moves_background_and_text_together(video, tmp_path, position):
    cues = [Segment(1, 0, 1, "Caption", "Caption")]
    appearance = SubtitleAppearance(
        width_percent=60,
        background_color="#FF0000",
        text_color="#00FF00",
        background_opacity=100,
        vertical_position_percent=position,
    )
    target = tmp_path / f"position-{position}.mp4"
    burn_subtitles(video, cues, target, Event(), "overlay", appearance)
    image = frame_at(target)
    geometry = caption_geometry(cues, 320, 180, "overlay", appearance)
    assert image.shape == (180, 320, 3)
    pixel = image[geometry.top + 5, geometry.left + 5]
    assert pixel[0] > 190 and pixel[1] < 60 and pixel[2] < 60
    green = (image[:, :, 1] > 160) & (image[:, :, 0] < 80) & (image[:, :, 2] < 80)
    ys = np.where(green)[0]
    assert (
        len(ys) > 20 and ys.min() >= geometry.top and ys.max() < geometry.top + geometry.box_height
    )
    for y in (geometry.top - 5, geometry.top + geometry.box_height + 5):
        if 0 <= y < 180:
            pixel = image[y, 160]
            assert pixel[2] > 190 and pixel[0] < 60
    assert frame_at(target, 15)[geometry.top + 5, geometry.left + 5, 2] > 190


def test_transparent_captions_move_without_leaving_a_background_at_old_location(video, tmp_path):
    cues = [Segment(1, 0, 1, "Caption", "Caption")]
    appearance = SubtitleAppearance(
        vertical_position_percent=0, background_opacity=0, text_color="#00FF00"
    )
    target = tmp_path / "transparent.mp4"
    burn_subtitles(video, cues, target, Event(), "overlay", appearance)
    image = frame_at(target)
    green = (image[:, :, 1] > 160) & (image[:, :, 0] < 80) & (image[:, :, 2] < 80)
    ys = np.where(green)[0]
    assert len(ys) > 20 and ys.max() < 90
    assert image[150, 160, 2] > 190 and image[5, 5, 2] > 190


def test_portrait_framing_and_fixed_chunk_band_keep_caption_inside_output(video, tmp_path):
    cues = [Segment(1, 0, 1, "Portrait", "Portrait")]
    clip = ClipOptions(end=1, aspect="9:16", framing="crop", size=480)
    appearance = SubtitleAppearance(
        vertical_position_percent=25, background_opacity=100, background_color="#FF0000"
    )
    target = tmp_path / "portrait.mp4"
    burn_subtitles(video, cues, target, Event(), "overlay", appearance, clip=clip, minimum_band=90)
    width, height = frame_size(clip)
    image = frame_at(target)
    geometry = caption_geometry(cues, width, height, "overlay", appearance, minimum_band=90)
    assert image.shape[:2] == (height, width)
    assert 0 <= geometry.top <= height - geometry.box_height
    assert image[geometry.top + 5, geometry.left + 5, 0] > 190
    below = caption_geometry(cues, width, height, "burn", appearance)
    assert below.top >= height and below.height > height


def send_mouse(widget, kind, point, button, buttons):
    event = QMouseEvent(
        kind,
        QPointF(point),
        QPointF(widget.mapToGlobal(point.toPoint())),
        button,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(widget, event)


@pytest.mark.parametrize("preview_kind", ["landscape", "portrait", "crop", "fit"])
def test_drag_slider_presets_and_language_keep_position_with_letterboxing(preview_kind):
    app = QApplication.instance() or QApplication([])
    language = ["vi"]
    dialog = SubtitleAppearanceDialog(
        SubtitleAppearance(),
        "overlay",
        "Caption",
        lambda key, **p: translate(language[0], key).format(**p),
        clip=ClipOptions(aspect="9:16", framing=preview_kind, size=480)
        if preview_kind in {"crop", "fit"}
        else None,
    )
    if preview_kind == "portrait":
        dialog.preview.image = QImage(180, 320, QImage.Format.Format_RGB32)
        dialog.preview.image.fill(Qt.GlobalColor.blue)
    elif preview_kind in {"crop", "fit"}:
        dialog.preview.image = QImage(320, 180, QImage.Format.Format_RGB32)
        dialog.preview.image.fill(Qt.GlobalColor.blue)
        assert dialog.preview.frame_dimensions() == (480, 854)
    dialog.show()
    try:
        app.processEvents()
        preview = dialog.preview
        geometry, scale, origin = preview._placement()
        grab = origin + QPointF(geometry.width / 2, geometry.top + geometry.box_height / 2) * scale
        drop = (
            origin
            + QPointF(
                geometry.width / 2,
                (geometry.height - geometry.box_height) * 0.25 + geometry.box_height / 2,
            )
            * scale
        )
        send_mouse(
            preview,
            QMouseEvent.Type.MouseButtonPress,
            grab,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
        )
        send_mouse(
            preview,
            QMouseEvent.Type.MouseMove,
            drop,
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
        )
        send_mouse(
            preview,
            QMouseEvent.Type.MouseButtonRelease,
            drop,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
        )
        assert dialog.position.value() == 25 and dialog.position_slider.value() == 25
        assert preview.appearance.vertical_position_percent == 25
        position, slider = dialog.position, dialog.position_slider
        language[0] = "en"
        dialog.retranslate()
        assert (
            dialog.position is position
            and dialog.position_slider is slider
            and position.value() == 25
        )
        assert "Vertical position" == slider.accessibleName()
        dialog.position_presets[0].click()
        assert position.value() == 0
        dialog.position_presets[1].click()
        assert position.value() == 50
        dialog.position_presets[2].click()
        assert position.value() == 100
        slider.setValue(33)
        geometry, scale, origin = preview._placement()
        grab = origin + QPointF(geometry.width / 2, geometry.top + geometry.box_height / 2) * scale
        outside = origin + QPointF(geometry.width / 2, -geometry.box_height) * scale
        send_mouse(
            preview,
            QMouseEvent.Type.MouseButtonPress,
            grab,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
        )
        send_mouse(
            preview,
            QMouseEvent.Type.MouseMove,
            outside,
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
        )
        assert position.value() == 0
        outside = origin + QPointF(geometry.width / 2, geometry.height * 2) * scale
        send_mouse(
            preview,
            QMouseEvent.Type.MouseButtonRelease,
            outside,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
        )
        assert position.value() == 100
        slider.setValue(33)
        dialog._save()
        assert dialog.saved.vertical_position_percent == 33 and dialog.saved_style == "overlay"
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.processEvents()


def test_local_frame_worker_reads_selected_clip_start_with_portrait_canvas(video):
    app = QApplication.instance() or QApplication([])
    dialog = SubtitleAppearanceDialog(
        SubtitleAppearance(),
        "overlay",
        "Caption",
        lambda key, **p: translate("vi", key).format(**p),
        video,
        clip=ClipOptions(start=3, aspect="9:16", framing="crop", size=480),
    )
    dialog.show()
    try:
        wait_for(app, lambda: dialog._thread is None)
        assert not dialog.preview.image.isNull()
        assert dialog.preview.frame_dimensions() == (480, 854)
        assert not dialog.error.text()
    finally:
        dialog.reject()
        wait_for(app, lambda: dialog._thread is None)
        dialog.deleteLater()
        app.processEvents()


def test_below_picture_requires_explicit_overlay_choice_and_cancel_discards_changes():
    app = QApplication.instance() or QApplication([])
    dialog = SubtitleAppearanceDialog(
        SubtitleAppearance(), "burn", "Caption", lambda key, **p: translate("vi", key).format(**p)
    )
    dialog.show()
    try:
        app.processEvents()
        assert not dialog.position.isEnabled()
        dialog.style_selector.setCurrentIndex(dialog.style_selector.findData("overlay"))
        assert dialog.position.isEnabled()
        dialog.position.setValue(20)
        dialog.reject()
        assert dialog.saved is None and dialog.saved_style is None
    finally:
        dialog.deleteLater()
        app.processEvents()


def test_editor_applies_mode_position_draft_and_reexport_without_repeating_asr(
    video, tmp_path, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    info = pipeline.downloader.probe(str(video), Event())
    result = pipeline.run(
        info, Options(mode="transcribe", embed_subtitles=False), lambda _: None, Event()
    )
    window = MainWindow(
        QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat),
        project_root=tmp_path,
        pipeline=pipeline,
    )
    original = SubtitleAppearanceDialog

    def dialog_factory(*args, **kwargs):
        dialog = original(*args, **kwargs)

        def apply():
            dialog.style_selector.setCurrentIndex(dialog.style_selector.findData("overlay"))
            dialog.position.setValue(30)
            dialog._save()

        QTimer.singleShot(0, apply)
        return dialog

    monkeypatch.setattr("video_ai_studio.ui.main_window.SubtitleAppearanceDialog", dialog_factory)
    try:
        window._open_job(result.output_dir)
        window.export_style_selector.setCurrentIndex(window.export_style_selector.findData("burn"))
        window._open_subtitle_appearance()
        assert window.export_style_selector.currentData() == "overlay"
        assert window._subtitle_appearance.vertical_position_percent == 30
        window._persist_draft()
        window._subtitle_appearance = SubtitleAppearance()
        window._restore_draft()
        assert window._subtitle_appearance.vertical_position_percent == 30
        updated = pipeline.save_edits(
            replace(
                result,
                options=replace(
                    result.options,
                    embed_subtitles=True,
                    subtitle_style="overlay",
                    appearance=window._subtitle_appearance,
                ),
            ),
            result.segments,
            lambda _: None,
            Event(),
        )
        assert load_job(updated.output_dir).options.appearance.vertical_position_percent == 30
        assert pipeline.transcriber.calls == 1 and updated.export_path.is_file()
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.processEvents()
