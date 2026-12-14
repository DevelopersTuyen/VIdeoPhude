"""Real rendered pixels/audio, persistence, and offline UI for appearance/music."""

import hashlib
from dataclasses import replace
from pathlib import Path
from threading import Event

import av
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QColorDialog, QFileDialog
from test_narration import FakeSpeech, pcm, power, tone
from test_narration import video as video
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Options,
    Segment,
    SubtitleAppearance,
    VideoInfo,
    WorkflowError,
)
from video_ai_studio.media.audio import export_audio, media_duration, validate_music
from video_ai_studio.media.subtitles import burn_subtitles
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.providers.speech import SAMPLE_RATE, write_pcm
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.subtitle_appearance import SubtitleAppearanceDialog


def text(key, **params):
    return translate("vi", key).format(**params)


@pytest.fixture
def music(tmp_path):
    path = tmp_path / "Nhạc [nền] 'mẫu'.wav"
    write_pcm(path, tone(0.5, 1200))
    return path


def frame_at(path, index=5):
    with av.open(str(path)) as media:
        for number, frame in enumerate(media.decode(video=0)):
            if number == index:
                return frame.to_ndarray(format="rgb24")
    raise AssertionError("Missing video frame")


def test_custom_background_pixels_width_height_color_opacity_and_text(video, tmp_path):
    before = hashlib.sha256(video.read_bytes()).hexdigest()
    cue = [Segment(1, 0, 1, "Mẫu", "Mẫu")]
    appearance = SubtitleAppearance(
        width_percent=50,
        height_percent=50,
        background_color="#FF0000",
        text_color="#00FF00",
        background_opacity=100,
    )
    path = tmp_path / "custom.mp4"
    burn_subtitles(video, cue, path, Event(), "overlay", appearance)
    image = frame_at(path)
    assert image.shape == (180, 320, 3)
    assert image[100, 100, 0] > 210 and image[100, 100, 2] < 30
    assert image[100, 30, 2] > 210 and image[100, 30, 0] < 30
    assert ((image[:, :, 1] > 150) & (image[:, :, 0] < 90) & (image[:, :, 2] < 90)).sum() > 20
    assert frame_at(path, 15)[100, 100, 2] > 210  # Background only during an active cue.
    for opacity in (0, 50):
        output = tmp_path / f"opacity-{opacity}.mp4"
        burn_subtitles(
            video, cue, output, Event(), "overlay", replace(appearance, background_opacity=opacity)
        )
        pixel = frame_at(output)[100, 100]
        if opacity == 0:
            assert pixel[2] > 210 and pixel[0] < 30
        else:
            assert 90 < pixel[0] < 165 and 90 < pixel[2] < 165
    shorter = tmp_path / "shorter.mp4"
    burn_subtitles(video, cue, shorter, Event(), "overlay", replace(appearance, height_percent=10))
    assert frame_at(shorter)[100, 100, 2] > 210
    below = tmp_path / "below.mp4"
    burn_subtitles(video, cue, below, Event(), "burn", appearance)
    assert frame_at(below).shape[0] == 270
    assert hashlib.sha256(video.read_bytes()).hexdigest() == before


def test_music_mixes_with_original_and_narration_and_preserves_inputs(video, music, tmp_path):
    original_hash, music_hash = (
        hashlib.sha256(video.read_bytes()).hexdigest(),
        hashlib.sha256(music.read_bytes()).hexdigest(),
    )
    narration = tmp_path / "narration.wav"
    write_pcm(narration, tone(6, 900))
    output = tmp_path / "mixed.mp4"
    export_audio(
        video, narration, output, AudioOptions(music_path=str(music), music_volume=0.3), Event()
    )
    samples = pcm(output)
    for frequency in (440, 900, 1200):
        assert power(samples, frequency) > 1_000_000
    assert power(samples[-SAMPLE_RATE:], 1200) > 100_000
    assert abs(media_duration(output) - 6) < 0.15
    assert hashlib.sha256(video.read_bytes()).hexdigest() == original_hash
    assert hashlib.sha256(music.read_bytes()).hexdigest() == music_hash


def test_music_only_and_short_music_without_loop_have_correct_duration(video, music, tmp_path):
    for loop in (True, False):
        output = tmp_path / f"music-only-{loop}.mp4"
        export_audio(
            video,
            None,
            output,
            AudioOptions(
                mute_original=True, music_path=str(music), music_volume=0.4, music_loop=loop
            ),
            Event(),
        )
        samples = pcm(output)
        assert power(samples[: SAMPLE_RATE // 3], 1200) > 100_000
        assert power(samples, 440) < power(samples, 1200) * 0.01
        if loop:
            assert power(samples[-SAMPLE_RATE:], 1200) > 100_000
        else:
            assert abs(samples[SAMPLE_RATE * 2 :]).max() < 30
        assert abs(media_duration(output) - 6) < 0.15


def test_long_music_is_trimmed_to_the_picture(video, tmp_path):
    music = tmp_path / "long-music.wav"
    write_pcm(music, tone(8, 1200))
    output = tmp_path / "trimmed.mp4"
    export_audio(
        video,
        None,
        output,
        AudioOptions(mute_original=True, music_path=str(music), music_loop=False),
        Event(),
    )
    assert abs(media_duration(output) - 6) < 0.15
    assert power(pcm(output)[-SAMPLE_RATE:], 1200) > 100_000


def test_pipeline_persists_appearance_music_and_soft_tracks_and_rolls_back(video, music, tmp_path):
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    info = pipeline.downloader.probe(str(video), Event())
    audio = AudioOptions(music_path=str(music), music_volume=0.2)
    appearance = SubtitleAppearance(width_percent=70, height_percent=45, background_color="#224466")
    result = pipeline.run(
        info,
        Options(mode="transcribe", subtitle_style="soft", audio=audio, appearance=appearance),
        lambda e: None,
        Event(),
    )
    loaded = load_job(result.output_dir)
    assert loaded.options.audio == audio and loaded.options.appearance == appearance
    with av.open(str(result.export_path)) as media:
        assert len(media.streams.audio) == len(media.streams.subtitles) == 1
    before = (result.output_dir / "job.json").read_bytes()
    old_hash = hashlib.sha256(result.export_path.read_bytes()).hexdigest()
    missing = replace(
        result,
        options=replace(
            result.options, audio=replace(audio, music_path=str(tmp_path / "gone.wav"))
        ),
    )
    with pytest.raises(WorkflowError, match="music.missing"):
        pipeline.save_edits(missing, result.segments, lambda e: None, Event())
    assert (result.output_dir / "job.json").read_bytes() == before
    updated = pipeline.save_edits(
        replace(result, options=replace(result.options, subtitle_style="overlay")),
        result.segments,
        lambda e: None,
        Event(),
    )
    assert updated.export_path != result.export_path
    assert load_job(updated.output_dir).options.appearance == appearance
    assert hashlib.sha256(result.export_path.read_bytes()).hexdigest() == old_hash
    assert pipeline.transcriber.calls == 1


def test_missing_or_invalid_music_is_rejected_before_ai_or_download(tmp_path):
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    with pytest.raises(WorkflowError, match="music.missing"):
        pipeline.run(
            VideoInfo("https://example.com/video", "Video"),
            Options(audio=AudioOptions(music_path=str(tmp_path / "missing.wav"))),
            lambda e: None,
            Event(),
        )
    assert pipeline.downloader.downloads == pipeline.transcriber.calls == 0
    corrupt = tmp_path / "corrupt.wav"
    corrupt.write_bytes(b"not music")
    with pytest.raises(WorkflowError, match="music.invalid"):
        validate_music(str(corrupt), Event())
    with pytest.raises(WorkflowError, match="music.local_only"):
        validate_music("https://example.com/music.mp3", Event())


@pytest.mark.parametrize(
    "options",
    [
        SubtitleAppearance(width_percent=9),
        SubtitleAppearance(background_color="red"),
        SubtitleAppearance(text_color="#FF0000,ass=bad"),
        SubtitleAppearance(background_opacity=101),
        AudioOptions(music_volume=float("nan")),
        AudioOptions(music_loop=1),
    ],
)
def test_invalid_customization_is_rejected(options):
    with pytest.raises(WorkflowError):
        options.validate()


def test_appearance_ui_decodes_local_frame_and_retranslates_without_losing_values(
    video, monkeypatch
):
    app = QApplication.instance() or QApplication([])
    language = ["vi"]

    def text(key, **params):
        return translate(language[0], key).format(**params)

    dialog = SubtitleAppearanceDialog(SubtitleAppearance(), "overlay", "Phụ đề thử", text, video)
    dialog.show()
    try:
        wait_for(app, lambda: dialog._thread is None)
        assert not dialog.preview.image.isNull()
        dialog.width_control.setValue(60)
        dialog.height_control.setValue(50)
        dialog.opacity.setValue(35)
        monkeypatch.setattr(QColorDialog, "getColor", lambda *a: QColor("#8833cc"))
        dialog._pick_color("background_color")
        original = dialog.width_control
        language[0] = "en"
        dialog.retranslate()
        assert dialog.width_control is original and original.value() == 60
        assert dialog.windowTitle() == translate("en", "appearance.title")
        dialog._save()
        assert dialog.saved == SubtitleAppearance(
            width_percent=60, height_percent=50, background_opacity=35, background_color="#8833cc"
        )
    finally:
        dialog.reject()
        wait_for(app, lambda: dialog._thread is None)
        dialog.deleteLater()
        app.processEvents()


def test_music_ui_is_available_offline_and_keeps_voice_settings(tmp_path, music, monkeypatch):
    app = QApplication.instance() or QApplication([])
    network_policy().set_mode("offline")
    dialog = AudioOptionsDialog(tmp_path, AudioOptions(), "vi", "Sample", text, FakeSpeech())
    dialog.show()
    try:
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(music), ""))
        dialog._browse_music()
        dialog.music_volume.setValue(33)
        dialog.music_loop.setChecked(False)
        assert dialog.music_listen.isEnabled() and dialog.apply.isEnabled()
        dialog._listen_music()
        wait_for(app, lambda: dialog._thread is None)
        assert Path(dialog.player.source().toLocalFile()) == music
        assert abs(dialog.audio.volume() - 0.33) < 0.01
        dialog._save()
        assert dialog.saved == AudioOptions(
            music_path=str(music), music_volume=0.33, music_loop=False
        )
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.processEvents()


def test_main_window_restores_music_and_caption_options_from_draft(tmp_path):
    app = QApplication.instance() or QApplication([])
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    result = pipeline.run(
        VideoInfo("https://example.com/video", "Video"),
        Options(embed_subtitles=False),
        lambda e: None,
        Event(),
    )
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings, pipeline=pipeline)
    try:
        window._open_job(result.output_dir)
        window._subtitle_appearance = SubtitleAppearance(
            width_percent=75, background_color="#335577"
        )
        window._audio_options = AudioOptions(
            music_path=str(tmp_path / "background.wav"), music_volume=0.25
        )
        window.export_style_selector.setCurrentIndex(
            window.export_style_selector.findData("overlay")
        )
        window._editor_changed()
        window._persist_draft()
        window._audio_options, window._subtitle_appearance = AudioOptions(), SubtitleAppearance()
        window._restore_draft()
        assert window._subtitle_appearance.width_percent == 75
        assert (
            window._audio_options.music_volume == 0.25
            and window._audio_options.music_path.endswith("background.wav")
        )
        assert window.export_style_selector.currentData() == "overlay"
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.processEvents()
