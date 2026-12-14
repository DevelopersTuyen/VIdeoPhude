"""Offline checks of authoring binaries/UI, invoked only by the packaging smoke flag."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event


def _runtime_checks(folder):
    import wave

    import av
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    from video_ai_studio.domain.image_video import ImageRect, ImageVideoProject
    from video_ai_studio.domain.workflow import (
        ClipOptions,
        Segment,
        SubtitleAppearance,
        VideoOverlay,
    )
    from video_ai_studio.media.album import join_album, render_album_image
    from video_ai_studio.media.caption_cover import SourceTextDetector
    from video_ai_studio.media.clips import render_clip
    from video_ai_studio.media.image_video import compose_frame
    from video_ai_studio.media.subtitles import burn_subtitles
    from video_ai_studio.providers.douyin_album import album_resources

    cancel = Event()
    image = Image.new("RGB", (640, 360), "#20529a")
    draw = ImageDraw.Draw(image)
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"
    font = (
        ImageFont.truetype(str(font_path), 26)
        if font_path.is_file()
        else ImageFont.load_default(size=26)
    )
    draw.text((110, 292), "ORIGINAL CAPTION", font=font, fill="white")
    appearance = SubtitleAppearance(auto_cover=True, background_opacity=100)
    box = SourceTextDetector().detect(image, appearance, cancel)
    assert box is not None and box[1] > 270 and box[2] - box[0] > 180
    picture = folder / "authoring-frame.png"
    image.save(picture)
    part = folder / "authoring-part.mp4"
    render_album_image(picture, 30, part, cancel)
    music = folder / "authoring-music.wav"
    with wave.open(str(music), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(24000)
        times = np.arange(48000) / 24000
        output.writeframes((4000 * np.sin(times * 440 * np.pi * 2)).astype("<i2").tobytes())
    joined = folder / "authoring-album.mp4"
    join_album(folder, [part.name, part.name], music, 60, joined, cancel)
    with av.open(str(joined)) as media:
        assert len(media.streams.audio) == 1
        assert len(list(media.decode(video=0))) == 60
    adaptive = folder / "authoring-adaptive.mp4"
    burn_subtitles(
        joined, [Segment(1, 0, 1, "Original", "Yes")], adaptive, cancel, "overlay", appearance
    )
    overlay = VideoOverlay(
        enabled=True,
        text="Video.O.T",
        left_percent=10,
        top_percent=5,
        width_percent=80,
        height_percent=30,
    )
    covered = folder / "authoring-covered.mp4"
    render_clip(joined, ClipOptions(), covered, cancel, overlay=overlay)
    with av.open(str(covered)) as media:
        assert len(media.streams.audio) == 1
        frame = next(media.decode(video=0)).to_ndarray(format="rgb24")
        assert frame[25, 75].min() > 235
    project = ImageVideoProject(
        base=str(picture), base_rect=ImageRect(0, 0, 100, 100), base_fit="cover", size=480
    )
    composite = compose_frame(project, {str(picture): image.convert("RGBA")})
    assert composite.size == (480, 854)
    raw = {
        "images": [
            {
                "uri": "example",
                "url_list": ["https://p3.douyinpic.com/display.png"],
                "download_url_list": ["https://p3.douyinpic.com/download-water.png"],
            }
        ],
        "video": {"play_addr": {"url_list": ["https://sf6-cdn-tos.douyinstatic.com/music.mp3"]}},
        "music": {"duration": 2},
    }
    assert album_resources(raw)["images"][0]["urls"][0].endswith("display.png")
    return {
        "bundled_ocr_detector": True,
        "adaptive_cover_ocr_render": True,
        "douyin_album_local_join": True,
        "douyin_album_original_preference": True,
        "video_overlay_pixels": True,
        "image_video_composition": True,
        "authoring_preview": (image.width, image.height, image.tobytes()),
    }


def check_authoring_features(folder, window, text):
    from PySide6.QtGui import QImage

    from video_ai_studio.domain.timeline import Timeline
    from video_ai_studio.domain.workflow import (
        ClipOptions,
        JobResult,
        Options,
        SubtitleAppearance,
        VideoInfo,
        VideoOverlay,
    )
    from video_ai_studio.ui.video_editor import VideoEditorDialog
    from video_ai_studio.ui.video_overlay import VideoOverlayDialog

    # Models, PIL composition, and FFmpeg stay off the GUI thread even in diagnostics.
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(_runtime_checks, folder).result(timeout=90)
    width, height, pixels = result.pop("authoring_preview")
    dialog = VideoOverlayDialog(
        VideoOverlay(enabled=True, text="Video.O.T", top_percent=60, height_percent=30),
        text,
        parent=window,
    )
    dialog.preview.image = QImage(
        pixels, width, height, width * 3, QImage.Format.Format_RGB888
    ).copy()
    dialog.content.setPlainText("Editable text")
    control = dialog.content
    from video_ai_studio.ui.i18n import translate

    for locale in ("vi", "en"):
        dialog.text = lambda key, locale=locale, **params: translate(locale, key).format(**params)
        dialog.retranslate()
        assert dialog.content is control and control.toPlainText() == "Editable text"
        assert dialog.apply.isEnabled()
    dialog._save()
    assert dialog.saved.text == "Editable text"
    dialog.deleteLater()
    job = JobResult(
        VideoInfo("local", "Diagnostic", 2),
        Options(mode="download"),
        folder,
        folder / "authoring-album.mp4",
    )
    editor = VideoEditorDialog(job, [], SubtitleAppearance(), ClipOptions(), "none", text, window)
    try:
        split = Timeline(((0.0, 2.0),)).split(1.0)
        assert len(split.parts) == 2 and split.rearrange([1, 0]).duration == 2
    finally:
        editor.reject()
        editor.deleteLater()
    assert hasattr(window, "image_video_button") and hasattr(window, "cover_result_button")
    result.update(
        video_overlay_ui=True,
        video_editor_ui=True,
        video_editor_timeline=True,
        authoring_offline_inputs=True,
    )
    return result
