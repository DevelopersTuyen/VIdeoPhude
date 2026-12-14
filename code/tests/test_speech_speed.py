"""Avoid redundant synthesis/processes without changing timing or voice options."""

import shutil
import subprocess
import wave
from dataclasses import replace
from threading import Event

import numpy as np
import pytest
from test_narration import tone
from test_parallel_narration import SlowSpeech

from video_ai_studio.domain.workflow import AudioOptions, Cancelled, Segment
from video_ai_studio.media.audio import prefetch_narration
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.providers import speech as provider
from video_ai_studio.providers.speech import SAMPLE_RATE, SpeechSynthesizer, read_pcm, write_pcm


@pytest.fixture
def raw_audio(tmp_path):
    wav = tmp_path / "Giọng thử.wav"
    with wave.open(str(wav), "wb") as writer:
        writer.setnchannels(2)
        writer.setsampwidth(2)
        writer.setframerate(22050)
        samples = (5000 * np.sin(np.arange(22050) * 440 * 2 * np.pi / 22050)).astype("<i2")
        writer.writeframes(np.column_stack((samples, samples)).tobytes())
    mp3 = tmp_path / "Giọng thử.mp3"
    subprocess.run(
        [ffmpeg_executable(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), str(mp3)],
        check=True,
        capture_output=True,
        timeout=30,
    )
    return wav, mp3


def test_repeated_groups_share_one_synthesis_but_keep_group_progress(tmp_path):
    speech, events = SlowSpeech(delay=0.01), []
    segments = [
        Segment(i + 1, i, i + 0.8, "Repeated sample.", "Repeated sample.") for i in range(8)
    ]
    options = AudioOptions(generate_voice=True, engine="edge", allow_online=True)
    prefetch_narration(segments, "en", options, speech, tmp_path, events.append, Event())
    assert speech.calls == ["Repeated sample."]
    assert events[-1].params == {"count": 8, "total": 8}
    assert events[-1].percent == 100
    # An invalid cache is regenerated once rather than eight times.
    next(tmp_path.glob("*.wav")).write_bytes(b"corrupt PCM")
    prefetch_narration(segments, "en", options, speech, tmp_path, events.append, Event())
    assert len(speech.calls) == 2
    # Changing voice options must not borrow the old recording.
    prefetch_narration(
        segments, "en", replace(options, rate=10), speech, tmp_path, events.append, Event()
    )
    assert len(speech.calls) == 3


@pytest.mark.parametrize("extension", ["wav", "mp3"])
def test_decoder_handles_mono_resampling_and_cancellation(raw_audio, extension):
    source = raw_audio[extension == "mp3"]
    samples = provider._decode_pcm(source, Event())
    assert samples.dtype == np.int16 and samples.ndim == 1
    assert abs(len(samples) - SAMPLE_RATE) <= SAMPLE_RATE * 0.03
    assert np.max(np.abs(samples)) > 1000
    stop = Event()
    stop.set()
    with pytest.raises(Cancelled):
        provider._decode_pcm(source, stop)


def windows_voice(monkeypatch, source):
    speech = SpeechSynthesizer()
    speech._installed = [{"name": "test", "language": "en", "locale": "en-US", "gender": "female"}]

    def synthesize(data, cancel):
        shutil.copyfile(source, data["output"])
        return ""

    monkeypatch.setattr(provider, "_windows", synthesize)
    return speech


@pytest.mark.parametrize("engine", ["windows", "edge"])
def test_unchanged_speech_skips_ffmpeg_but_keeps_pauses(raw_audio, tmp_path, monkeypatch, engine):
    speech = windows_voice(monkeypatch, raw_audio[0])

    async def edge(text, voice, options, output, cancel, report):
        shutil.copyfile(raw_audio[1], output)
        return [0.45, 0.95]

    monkeypatch.setattr(speech, "_edge", edge)

    def forbidden(*args, **kwargs):
        pytest.fail("Default rate/pitch must not start a separate FFmpeg process")

    monkeypatch.setattr(provider, "_run_export", forbidden)
    output = tmp_path / "processed.wav"
    speech.synthesize(
        "One. Two.",
        "en",
        AudioOptions(
            generate_voice=True, engine=engine, allow_online=engine == "edge", pause_ms=120
        ),
        output,
        Event(),
    )
    samples = read_pcm(output)
    if engine == "windows":
        assert abs(len(samples) - (SAMPLE_RATE * 2 + 2880)) < 100
        assert not samples[SAMPLE_RATE : SAMPLE_RATE + 2880].any()
    else:
        assert abs(len(samples) - (SAMPLE_RATE + 2880)) < 100
        assert not samples[10800:13680].any()


@pytest.mark.parametrize("rate,pitch", [(10, 0), (0, 5)])
def test_adjusted_rate_or_pitch_keeps_existing_ffmpeg_processing(
    tmp_path, monkeypatch, rate, pitch
):
    source = tmp_path / "source.wav"
    write_pcm(source, tone(1))
    speech, calls = windows_voice(monkeypatch, source), []
    original = provider._run_export

    def export(command, *args, **kwargs):
        calls.append(command)
        return original(command, *args, **kwargs)

    monkeypatch.setattr(provider, "_run_export", export)
    output = tmp_path / "output.wav"
    speech.synthesize(
        "Sample.",
        "en",
        AudioOptions(generate_voice=True, engine="windows", rate=rate, pitch=pitch),
        output,
        Event(),
    )
    samples = read_pcm(output)
    assert len(calls) == 1 and "-af" in calls[0]
    assert len(samples) > 1000 and np.max(np.abs(samples)) > 1000
    assert abs(len(samples) / SAMPLE_RATE - 1 / (1 + rate / 100)) < 0.05
