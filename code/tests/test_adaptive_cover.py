"""Adaptive covers: actual OCR/FFmpeg artifacts, persisted options and Qt workers."""

import hashlib
import json
import os
from dataclasses import asdict, replace
from pathlib import Path
from threading import Event, get_ident

import av
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtWidgets import QApplication
from test_pipeline import StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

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
from video_ai_studio.media.caption_cover import (
    SourceTextDetector,
    adaptive_geometry,
    detect_cue_boxes,
    framed_image,
)
from video_ai_studio.media.clips import frame_size
from video_ai_studio.media.subtitles import burn_subtitles
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services import export_checkpoint
from video_ai_studio.services.checkpoints import digest, file_digest, file_identity
from video_ai_studio.services.export_checkpoint import CHUNK_SECONDS
from video_ai_studio.services.export_workspace import ExportWorkspace
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import read_options
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.subtitle_appearance import SubtitleAppearanceDialog


@pytest.fixture
def caption_video(tmp_path):
    path = tmp_path / "Nguồn chữ gốc.mp4"
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"
    try:
        font = ImageFont.truetype(str(font_path), 28)
    except OSError:
        font = ImageFont.load_default(size=28)
    with av.open(str(path), "w") as media:
        stream = media.add_stream("libx264", rate=10)
        stream.width, stream.height, stream.pix_fmt = 640, 360, "yuv420p"
        for index in range(40):
            image = Image.new("RGB", (640, 360), "#20529a")
            draw = ImageDraw.Draw(image)
            draw.text((20, 10), "LOGO", font=font, fill="white")
            draw.text(
                (320, 305),
                "ORIGINAL VERY LONG CAPTION" if index < 20 else "OK",
                anchor="mm",
                font=font,
                fill="white",
                stroke_width=1,
            )
            for packet in stream.encode(av.VideoFrame.from_image(image)):
                media.mux(packet)
        for packet in stream.encode():
            media.mux(packet)
    return path


def frame(path, seconds):
    with av.open(str(path)) as media:
        for item in media.decode(video=0):
            if item.time >= seconds:
                return item.to_ndarray(format="rgb24")
    raise AssertionError("Missing output frame")


def cues():
    return [Segment(1, 0, 2, "Original", "Yes."), Segment(2, 2, 3.5, "OK", "OK.")]


@pytest.mark.parametrize(
    "field,value",
    [
        ("auto_cover", 1),
        ("cover_search_height_percent", 0),
        ("cover_search_height_percent", True),
        ("cover_padding_percent", -1),
        ("cover_padding_percent", 11),
    ],
)
def test_invalid_cover_options_rejected(field, value):
    with pytest.raises(WorkflowError, match="error.options"):
        SubtitleAppearance(**{field: value}).validate()


def test_options_roundtrip_and_legacy_defaults():
    options = replace(
        Options(), appearance=SubtitleAppearance(auto_cover=True, cover_padding_percent=3)
    )
    assert read_options(json.loads(json.dumps(asdict(options)))) == options
    old = asdict(Options())
    for key in ("auto_cover", "cover_padding_percent", "cover_search_height_percent"):
        old["appearance"].pop(key)
    assert read_options(old).appearance == SubtitleAppearance()


def test_actual_detector_and_render_follow_source_width_without_covering_logo(
    caption_video, tmp_path
):
    options = SubtitleAppearance(auto_cover=True, background_opacity=100)
    before = hashlib.sha256(caption_video.read_bytes()).hexdigest()
    boxes = detect_cue_boxes(caption_video, cues(), 640, 360, options, Event())
    assert all(box is not None for box in boxes)
    assert boxes[0][2] - boxes[0][0] > 400
    assert boxes[1][2] - boxes[1][0] < 100  # No leakage from the preceding cue.
    assert all(280 < box[1] < box[3] < 340 for box in boxes)
    output, progress = tmp_path / "Kết quả.mp4", []
    burn_subtitles(
        caption_video, cues(), output, Event(), "overlay", options, on_progress=progress.append
    )
    first, second, gap = (frame(output, time) for time in (1, 2.5, 3.8))
    assert first.shape == (360, 640, 3)
    assert first[300, 150].max() < 20  # Old lettering hidden even though translation is short.
    assert second[300, 150, 2] > 100  # Cover shrinks for the second cue.
    assert gap[300, 320, 2] > 100  # No cover outside subtitle timing.
    assert np.mean(np.abs(first[:65].astype(float) - frame(caption_video, 1)[:65])) < 3
    assert progress == sorted(progress) and progress[0] <= 25 and progress[-1] > 90
    assert hashlib.sha256(caption_video.read_bytes()).hexdigest() == before


@pytest.mark.parametrize("framing", ["fit", "crop"])
def test_detection_uses_trimmed_output_coordinates(caption_video, tmp_path, framing):
    clip = ClipOptions(start=2, end=3.5, aspect="9:16", framing=framing, size=480)
    width, height = frame_size(clip)
    appearance = SubtitleAppearance(
        auto_cover=True, background_opacity=100, cover_search_height_percent=100
    )
    # The trim must use the short second cue, never the long first one.
    segment = [Segment(1, 0, 1.5, "OK", "OK.")]
    boxes = detect_cue_boxes(caption_video, segment, width, height, appearance, Event(), clip)
    with av.open(str(caption_video)) as media:
        image = list(media.decode(video=0))[25].to_image()
    expected = SourceTextDetector().detect(
        framed_image(image, width, height, clip), appearance, Event()
    )
    assert max(abs(a - b) for a, b in zip(boxes[0], expected)) < 6
    output = tmp_path / f"{framing}.mp4"
    burn_subtitles(caption_video, segment, output, Event(), "overlay", appearance, clip=clip)
    assert frame(output, 0.5).shape[:2] == (height, width)


def test_empty_frame_fallback_fits_translation_and_cancel_is_immediate():
    appearance = SubtitleAppearance(auto_cover=True)
    assert (
        SourceTextDetector().detect(Image.new("RGB", (640, 360), "blue"), appearance, Event())
        is None
    )
    short = adaptive_geometry(Segment(1, 0, 1, "", "OK"), 640, 360, appearance)
    long = adaptive_geometry(
        Segment(1, 0, 1, "", "A longer translated subtitle"), 640, 360, appearance
    )
    assert short.box_width < long.box_width < 640
    tall = adaptive_geometry(
        Segment(1, 0, 1, "", "First line\nSecond line\nThird line"), 640, 360, appearance
    )
    assert tall.box_height > short.box_height
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        detect_cue_boxes(Path("missing.mp4"), cues(), 640, 360, appearance, cancel)


@pytest.mark.parametrize("position", [0, 50, 100])
def test_cover_contains_source_bounds_even_at_frame_edges(position):
    appearance = SubtitleAppearance(auto_cover=True, vertical_position_percent=position)
    for source in ((0, 0, 120, 35), (400, 320, 640, 360), (30, 150, 610, 180)):
        geometry = adaptive_geometry(Segment(1, 0, 1, "", "Short"), 640, 360, appearance, source)
        assert (
            0 <= geometry.left <= source[0] < source[2] <= geometry.left + geometry.box_width <= 640
        )
        assert (
            0 <= geometry.top <= source[1] < source[3] <= geometry.top + geometry.box_height <= 360
        )


def test_preview_detection_runs_off_gui_thread_and_saves_options(caption_video, monkeypatch):
    app = QApplication.instance() or QApplication([])
    language, calls = ["vi"], []
    original = SourceTextDetector.detect

    def observed(self, *args):
        calls.append(get_ident())
        return original(self, *args)

    monkeypatch.setattr(SourceTextDetector, "detect", observed)
    dialog = SubtitleAppearanceDialog(
        SubtitleAppearance(auto_cover=True),
        "overlay",
        "Yes.",
        lambda key, **params: translate(language[0], key).format(**params),
        caption_video,
        preview_time=1,
    )
    dialog.show()
    try:
        wait_for(app, lambda: dialog._thread is None, timeout=15)
        assert calls and all(thread != get_ident() for thread in calls)
        assert dialog.preview.source_box[2] - dialog.preview.source_box[0] > 400
        assert not dialog.height_control.isEnabled() and dialog.detect_button.isEnabled()
        assert dialog.preview._placement()[0].box_width > 400
        language[0] = "en"
        dialog.retranslate()
        assert dialog.detect_button.text() == translate("en", "appearance.detect_frame")
        assert dialog.error.text() == translate("en", "appearance.detected")
        dialog.cover_padding.setValue(3)
        dialog._save()
        assert dialog.saved.auto_cover and dialog.saved.cover_padding_percent == 3
    finally:
        dialog.reject()
        wait_for(app, lambda: dialog._thread is None)
        dialog.deleteLater()
        app.processEvents()


def test_pre_upgrade_completed_chunks_are_preserved(caption_video, tmp_path):
    result = JobResult(VideoInfo("local", "Test"), Options(), tmp_path / "job", caption_video)
    options = asdict(result.options)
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
            "source": file_identity(caption_video),
            "options": options,
            "segments": [asdict(cue) for cue in cues()],
            "language": result.source_language,
        }
    )
    folder = result.output_dir / ".export-work" / key[:16]
    folder.mkdir(parents=True)
    part = folder / "part-00000.mp4"
    part.write_bytes(b"existing verified part")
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
    assert ExportWorkspace(result, cues()).valid(part.name)
    changed = replace(
        result, options=replace(result.options, appearance=SubtitleAppearance(auto_cover=True))
    )
    assert not ExportWorkspace(changed, cues()).valid(part.name)


def test_chunked_export_resumes_without_rescanning_completed_parts(
    caption_video, tmp_path, monkeypatch
):
    monkeypatch.setattr(export_checkpoint, "CHUNK_SECONDS", 1)
    folder = tmp_path / "job"
    folder.mkdir()
    result = JobResult(
        VideoInfo("local", "Test"),
        Options(
            mode="transcribe",
            subtitle_style="overlay",
            appearance=SubtitleAppearance(auto_cover=True, background_opacity=100),
        ),
        folder,
        caption_video,
        segments=cues(),
        source_language="en",
    )
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    cancel = Event()

    def stop(event):
        if event.message == "checkpoint.export_saved" and event.params["count"] == 1:
            cancel.set()

    with pytest.raises(Cancelled):
        pipeline.save_edits(result, cues(), stop, cancel)
    assert ExportWorkspace(result, cues()).valid("part-00000.mp4")
    original, starts = export_checkpoint.burn_subtitles, []

    def observed(*args, **kwargs):
        starts.append(kwargs["clip"].start)
        return original(*args, **kwargs)

    monkeypatch.setattr(export_checkpoint, "burn_subtitles", observed)
    updated = pipeline.save_edits(result, cues(), lambda _: None, Event())
    assert starts and all(start >= 1 for start in starts)
    assert frame(updated.export_path, 0.5)[300, 150].max() < 20
    assert frame(updated.export_path, 2.5)[300, 150, 2] > 100
    assert updated.options.appearance.auto_cover
