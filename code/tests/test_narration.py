"""Real audio timing/mixing and explicit network consent, without online requests."""

import asyncio
import hashlib
import json
import os
import subprocess
from dataclasses import replace
from threading import Event, Thread

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import av
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    Options,
    Progress,
    Segment,
    VideoInfo,
    WorkflowError,
)
from video_ai_studio.media.audio import build_narration, export_audio
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.providers.speech import SAMPLE_RATE, SpeechSynthesizer, read_pcm, write_pcm
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
from video_ai_studio.ui.i18n import translate


def tone(seconds=1.0, frequency=900):
    times = np.arange(round(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    return (5000 * np.sin(times * frequency * 2 * np.pi)).astype(np.int16)


class FakeSpeech:
    def __init__(self):
        self.calls = []
        self.fail = ""

    def voice(self, language, options, cancel):
        check = options.gender
        return f"fake-{language}-{check}"

    def synthesize(self, text, language, options, output, cancel, report=None):
        self.calls.append(text)
        if text == self.fail:
            raise WorkflowError("voice.error", detail="controlled synthesis failure")
        write_pcm(output, tone(2.8))
        return self.voice(language, options, cancel)


@pytest.fixture
def video(tmp_path):
    target = tmp_path / "Nguồn thử.mp4"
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
            "color=c=blue:s=320x180:r=10:d=6",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=24000:duration=6",
            "-t",
            "6",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(target),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    return target


def pcm(path):
    with av.open(str(path)) as media:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        arrays = []
        for frame in media.decode(audio=0):
            arrays += [f.to_ndarray().ravel() for f in resampler.resample(frame)]
        arrays += [f.to_ndarray().ravel() for f in resampler.resample(None)]
        return np.concatenate(arrays).astype(np.float64)


def power(samples, frequency):
    spectrum = abs(np.fft.rfft(samples))
    freqs = np.fft.rfftfreq(len(samples), 1 / SAMPLE_RATE)
    return spectrum[abs(freqs - frequency) < 3].max()


def test_mute_volume_replace_and_background_mix_are_real_audio(video, tmp_path):
    original_hash = hashlib.sha256(video.read_bytes()).hexdigest()
    muted = tmp_path / "muted.mp4"
    export_audio(video, None, muted, AudioOptions(mute_original=True), Event())
    with av.open(str(muted)) as media:
        assert not media.streams.audio
        assert media.streams.video
    quieter = tmp_path / "quieter.mp4"
    export_audio(video, None, quieter, AudioOptions(original_volume=0.25), Event())
    source, low = pcm(video), pcm(quieter)
    section = slice(SAMPLE_RATE, SAMPLE_RATE * 2)
    ratio = np.sqrt((low[section] ** 2).mean() / (source[section] ** 2).mean())
    assert 0.20 < ratio < 0.30
    narration = tmp_path / "narration.wav"
    samples = np.zeros(SAMPLE_RATE * 6, dtype=np.int16)
    samples[SAMPLE_RATE * 2 : SAMPLE_RATE * 4] = tone(2, 900)
    write_pcm(narration, samples)
    replaced = tmp_path / "replaced.mp4"
    export_audio(video, narration, replaced, AudioOptions(mute_original=True), Event())
    spoken = pcm(replaced)
    assert np.sqrt((spoken[section] ** 2).mean()) < 20
    spoken_slice = spoken[SAMPLE_RATE * 2 : SAMPLE_RATE * 3]
    assert power(spoken_slice, 900) > 30 * max(1, power(spoken_slice, 440))
    mixed = tmp_path / "mixed.mp4"
    export_audio(video, narration, mixed, AudioOptions(original_volume=0.15), Event())
    mixed_samples = pcm(mixed)[SAMPLE_RATE * 2 : SAMPLE_RATE * 3]
    assert power(mixed_samples, 440) > 1000
    assert power(mixed_samples, 900) > power(mixed_samples, 440) * 3
    assert hashlib.sha256(video.read_bytes()).hexdigest() == original_hash


def test_narration_resumes_cache_fits_timing_and_invalidates_voice_settings(video, tmp_path):
    speech = FakeSpeech()
    segments = [Segment(1, 0.5, 1.5, "First", "First"), Segment(2, 2.5, 4, "Second", "Second")]
    options = AudioOptions(generate_voice=True, engine="windows")
    output, cache = tmp_path / "speech.wav", tmp_path / "cache"
    speech.fail = "Second"
    with pytest.raises(WorkflowError):
        build_narration(
            video, segments, "en", options, speech, output, cache, lambda e: None, Event()
        )
    speech.fail = ""
    build_narration(video, segments, "en", options, speech, output, cache, lambda e: None, Event())
    assert speech.calls == ["First", "Second", "Second"]
    result = read_pcm(output)
    assert abs(len(result) / SAMPLE_RATE - 6) < 0.1
    assert abs(result[: SAMPLE_RATE // 2]).max() == 0
    assert abs(result[SAMPLE_RATE : SAMPLE_RATE * 2]).max() > 100
    alignment = json.loads((tmp_path / "voice-alignment.json").read_text())
    assert alignment["groups"][0]["tempo"] > 1
    assert alignment["groups"][0]["start"] + alignment["groups"][0]["speech_seconds"] <= 2.5
    build_narration(video, segments, "en", options, speech, output, cache, lambda e: None, Event())
    assert len(speech.calls) == 3
    build_narration(
        video,
        segments,
        "en",
        replace(options, gender="male"),
        speech,
        output,
        cache,
        lambda e: None,
        Event(),
    )
    assert len(speech.calls) == 5


def test_edge_group_failure_reports_progress_and_keeps_completed_cache(video, tmp_path):
    class Unavailable(FakeSpeech):
        def synthesize(self, text, language, options, output, cancel, report=None):
            if text == self.fail:
                self.calls.append(text)
                raise WorkflowError(
                    "voice.edge_unavailable", voice="same-voice", code=1006, attempts=16
                )
            return super().synthesize(text, language, options, output, cancel, report)

    speech = Unavailable()
    segments = [Segment(1, 0, 2, "First", "First"), Segment(2, 3, 5, "Second", "Second")]
    options = AudioOptions(generate_voice=True, allow_online=True)
    cache, output = tmp_path / "cache", tmp_path / "speech.wav"
    speech.fail = "Second"
    with pytest.raises(WorkflowError, match="voice.edge_unavailable_group") as error:
        build_narration(
            video, segments, "vi", options, speech, output, cache, lambda e: None, Event()
        )
    assert error.value.params["count"] == 2 and error.value.params["completed"] == 1
    assert len(list(cache.glob("*.wav"))) == 1
    for language in ("vi", "en"):
        message = translate(language, error.value.key).format(**error.value.params)
        assert "2/2" in message and "1006" in message
    speech.fail = ""
    build_narration(video, segments, "vi", options, speech, output, cache, lambda e: None, Event())
    assert speech.calls == ["First", "Second", "Second"]


def test_pipeline_exports_audio_without_embedding_and_round_trips_settings(video, tmp_path):
    speech = FakeSpeech()
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), StubTranscriber(), StubTranslator(), speech)
    info = pipeline.downloader.probe(str(video), Event())
    previous = pipeline.run(info, Options(embed_subtitles=False), lambda e: None, Event())
    original_manifest = (previous.output_dir / "job.json").read_bytes()
    result = replace(
        previous,
        options=replace(
            previous.options,
            audio=AudioOptions(generate_voice=True, engine="windows", mute_original=True),
        ),
    )
    updated = pipeline.save_edits(result, result.segments, lambda e: None, Event())
    assert updated.export_path.is_file() and updated.narration_path.is_file()
    restored = load_job(updated.output_dir)
    assert restored.options.audio == result.options.audio
    assert restored.narration_path == updated.narration_path
    assert restored.segments == previous.segments
    assert previous.export_path is None
    manifest_before = (updated.output_dir / "job.json").read_bytes()
    speech.fail = "failure"
    with pytest.raises(WorkflowError):
        pipeline.save_edits(
            updated, [replace(s, text="failure") for s in updated.segments], lambda e: None, Event()
        )
    assert (updated.output_dir / "job.json").read_bytes() == manifest_before
    assert updated.export_path.is_file()
    assert original_manifest != manifest_before
    assert pipeline.transcriber.calls == 1


def test_online_consent_is_required_even_for_preview_and_no_offline_fallback(tmp_path, monkeypatch):
    speech = SpeechSynthesizer()

    async def forbidden(*args):
        raise AssertionError("Network must not be called")

    monkeypatch.setattr(speech, "_edge", forbidden)
    with pytest.raises(WorkflowError, match="voice.consent_required"):
        speech.synthesize("Private text", "vi", AudioOptions(), tmp_path / "test.wav", Event())
    speech._installed = [
        {"name": "English", "language": "en", "gender": "female", "locale": "en-US"}
    ]
    with pytest.raises(WorkflowError, match="voice.not_installed"):
        speech.voice("vi", AudioOptions(engine="windows"), Event())
    for invalid in (
        AudioOptions(rate=51),
        AudioOptions(original_volume=float("nan")),
        AudioOptions(engine="unknown"),
    ):
        with pytest.raises(WorkflowError):
            invalid.validate()


def test_missing_offline_voice_fails_before_download_or_asr(tmp_path):
    class Missing(FakeSpeech):
        def voice(self, language, options, cancel):
            raise WorkflowError("voice.not_installed", language=language, gender=options.gender)

    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator(), Missing())
    with pytest.raises(WorkflowError, match="voice.not_installed"):
        pipeline.run(
            VideoInfo("https://example.com/video", "Video"),
            Options(audio=AudioOptions(generate_voice=True, engine="windows")),
            lambda e: None,
            Event(),
        )
    assert pipeline.downloader.downloads == pipeline.transcriber.calls == 0
    assert pipeline.last_job_dir is None


def test_pending_edge_request_is_cancelled_and_retries_are_bounded(tmp_path, monkeypatch):
    import edge_tts

    monkeypatch.setattr(SpeechSynthesizer, "EDGE_RETRY_DELAYS", (0, 0))
    monkeypatch.setattr(SpeechSynthesizer, "EDGE_INTERVAL", 0)
    monkeypatch.setattr(SpeechSynthesizer, "_edge_next_request", 0)
    calls, stopped = [], Event()

    class Hanging:
        def __init__(self, *args, **kwargs):
            pass

        async def save(self, audio, metadata):
            calls.append(1)
            try:
                await asyncio.sleep(10)
            finally:
                stopped.set()

    monkeypatch.setattr(edge_tts, "Communicate", Hanging)
    cancel = Event()
    timer = Thread(target=lambda: (cancel.wait(0.2), cancel.set()), daemon=True)
    timer.start()
    with pytest.raises(Cancelled):
        asyncio.run(
            SpeechSynthesizer()._edge("Sample", "voice", AudioOptions(), tmp_path / "x.mp3", cancel)
        )
    timer.join(1)
    assert stopped.is_set() and len(calls) == 1

    class Failing(Hanging):
        async def save(self, audio, metadata):
            calls.append(1)
            raise ConnectionError("controlled")

    monkeypatch.setattr(edge_tts, "Communicate", Failing)
    calls.clear()
    with pytest.raises(ConnectionError):
        asyncio.run(
            SpeechSynthesizer()._edge(
                "Sample", "voice", AudioOptions(), tmp_path / "x.mp3", Event()
            )
        )
    assert len(calls) == 3


def test_voice_preview_shows_retry_progress_without_blocking_close(tmp_path):
    app = QApplication.instance() or QApplication([])

    class Retrying(FakeSpeech):
        def synthesize(self, text, language, options, output, cancel, report=None):
            report(
                Progress(
                    "subtitles",
                    message="voice.retry",
                    params={"voice": "test-voice", "seconds": 3, "attempt": 2, "total": 16},
                )
            )
            cancel.wait(5)
            if cancel.is_set():
                raise Cancelled()
            write_pcm(output, tone())

    def text(key, **params):
        return translate("vi", key).format(**params)

    dialog = AudioOptionsDialog(
        tmp_path,
        AudioOptions(generate_voice=True, allow_online=True),
        "en",
        "Self-authored test.",
        text,
        Retrying(),
    )
    dialog.show()
    dialog._listen()
    expected = text("voice.retry", voice="test-voice", seconds=3, attempt=2, total=16)
    wait_for(app, lambda: dialog.status.text() == expected)
    assert dialog._thread is not None
    dialog.reject()
    wait_for(app, lambda: dialog._thread is None)
    assert not dialog.isVisible()
    dialog.deleteLater()
    app.processEvents()


def test_voice_dialog_requires_consent_and_stops_background_work_on_close(tmp_path):
    app = QApplication.instance() or QApplication([])
    started = Event()

    class Waiting(FakeSpeech):
        def synthesize(self, text, language, options, output, cancel, report=None):
            started.set()
            cancel.wait(5)
            if cancel.is_set():
                raise Cancelled()

    def text(key, **params):
        return translate("vi", key).format(**params)

    dialog = AudioOptionsDialog(tmp_path, AudioOptions(), "vi", "Sample", text, Waiting())
    dialog.audio.setMuted(True)
    dialog.show()
    assert not started.is_set()
    dialog.generate.setChecked(True)
    assert dialog.mute.isChecked()
    dialog._listen()
    assert dialog._thread is None
    assert dialog.status.text() == text("voice.consent_required")
    dialog.consent.setChecked(True)
    dialog._listen()
    wait_for(app, started.is_set)
    dialog.reject()
    wait_for(app, lambda: dialog._thread is None)
    assert not dialog.isVisible()
    dialog.deleteLater()


@pytest.mark.parametrize("language", ["vi", "en"])
def test_voice_dialog_saves_rate_pitch_pause_and_offline_selection(tmp_path, language):
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = AudioOptionsDialog(tmp_path, AudioOptions(), "en", "Sample", text, FakeSpeech())
    dialog.generate.setChecked(True)
    dialog.engine.setCurrentIndex(dialog.engine.findData("windows"))
    dialog.gender.setCurrentIndex(dialog.gender.findData("male"))
    dialog.rate.setValue(-10)
    dialog.pitch.setValue(-5)
    dialog.pause.setValue(250)
    dialog._save()
    assert dialog.saved == AudioOptions(
        mute_original=True,
        generate_voice=True,
        engine="windows",
        gender="male",
        rate=-10,
        pitch=-5,
        pause_ms=250,
    )
    dialog.deleteLater()
    app.processEvents()
