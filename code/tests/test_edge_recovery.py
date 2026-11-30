"""Controlled service disconnects; no Internet requests or customer text."""

import asyncio
import json
from pathlib import Path
from threading import Event

import edge_tts
import pytest
from edge_tts.exceptions import ConnectionClosedBeforeAudio, IncompleteAudio, NoAudioReceived

from video_ai_studio.domain.workflow import AudioOptions, Cancelled, WorkflowError
from video_ai_studio.providers.speech import SpeechSynthesizer


@pytest.fixture
def fast_edge(monkeypatch):
    monkeypatch.setattr(SpeechSynthesizer, "EDGE_INTERVAL", 0)
    monkeypatch.setattr(SpeechSynthesizer, "_edge_next_request", 0)

    async def wait(self, seconds, cancel):
        if cancel.is_set():
            raise Cancelled()

    monkeypatch.setattr(SpeechSynthesizer, "_edge_wait", wait)


@pytest.mark.parametrize("failure", [ConnectionClosedBeforeAudio, IncompleteAudio])
def test_edge_recovers_with_a_fresh_file_and_same_voice(tmp_path, monkeypatch, fast_edge, failure):
    calls, events = [], []

    class Controlled:
        def __init__(self, text, voice, **kwargs):
            calls.append((voice, kwargs))

        async def save(self, audio, metadata):
            assert not Path(audio).exists() and not Path(metadata).exists()
            Path(audio).write_bytes(b"partial" if len(calls) == 1 else b"complete")
            if len(calls) == 1:
                Path(metadata).write_text("partial", encoding="utf8")
                raise failure("controlled", close_code=1006)
            Path(metadata).write_text(
                json.dumps({"type": "SentenceBoundary", "offset": 0, "duration": 10_000_000}),
                encoding="utf8",
            )

    monkeypatch.setattr(edge_tts, "Communicate", Controlled)
    output = tmp_path / "speech.mp3"
    ends = asyncio.run(
        SpeechSynthesizer()._edge(
            "Synthetic sample.", "same-voice", AudioOptions(), output, Event(), events.append
        )
    )
    assert output.read_bytes() == b"complete" and ends == [1.0]
    assert len(calls) == 2 and all(voice == "same-voice" for voice, _ in calls)
    assert calls[0][1]["max_retries"] == calls[1][1]["max_retries"] == 0
    assert calls[1][1]["boundary"] == (
        "WordBoundary" if failure is ConnectionClosedBeforeAudio else "SentenceBoundary"
    )
    assert events[0].message == "voice.retry"
    assert events[0].params["seconds"] == SpeechSynthesizer.EDGE_RETRY_DELAYS[0] == 1


def test_normal_empty_audio_is_not_retried(tmp_path, monkeypatch, fast_edge):
    calls = []

    class Empty:
        def __init__(self, *args, **kwargs):
            calls.append(1)

        async def save(self, *args):
            raise NoAudioReceived("completed without audio")

    monkeypatch.setattr(edge_tts, "Communicate", Empty)
    with pytest.raises(WorkflowError, match="voice.edge_no_audio"):
        asyncio.run(
            SpeechSynthesizer()._edge(
                "Sample", "voice", AudioOptions(), tmp_path / "a.mp3", Event()
            )
        )
    assert calls == [1]


def test_persistent_disconnect_is_bounded_and_reports_backoff(tmp_path, monkeypatch, fast_edge):
    calls, events = [], []

    class Closed:
        def __init__(self, *args, **kwargs):
            calls.append(1)

        async def save(self, *args):
            raise ConnectionClosedBeforeAudio("controlled", close_code=1006)

    monkeypatch.setattr(edge_tts, "Communicate", Closed)
    with pytest.raises(WorkflowError, match="voice.edge_unavailable") as error:
        asyncio.run(
            SpeechSynthesizer()._edge(
                "Sample", "voice", AudioOptions(), tmp_path / "a.mp3", Event(), events.append
            )
        )
    attempts = len(SpeechSynthesizer.EDGE_RETRY_DELAYS) + 1
    assert attempts == 30 and len(calls) == attempts
    assert error.value.params == {"voice": "voice", "code": 1006, "attempts": attempts}
    assert [event.params["seconds"] for event in events] == list(
        SpeechSynthesizer.EDGE_RETRY_DELAYS
    )
    assert [event.params["attempt"] for event in events] == list(range(2, attempts + 1))
    assert {event.params["total"] for event in events} == {attempts}
    # Failures are independent of waiting, so retry quickly: under 1.5 minutes of waits.
    assert sum(SpeechSynthesizer.EDGE_RETRY_DELAYS) <= 90
    assert max(SpeechSynthesizer.EDGE_RETRY_DELAYS) == 5
    assert SpeechSynthesizer.EDGE_INTERVAL <= 0.5
    for language in ("vi", "en"):
        from video_ai_studio.ui.i18n import translate

        message = translate(language, "voice.edge_unavailable").format(**error.value.params)
        assert "30" in message
        retry = translate(language, "voice.retry").format(**events[-1].params)
        assert "30/30" in retry


def test_requests_are_paced_across_synthesizer_instances(monkeypatch):
    monkeypatch.setattr("video_ai_studio.providers.speech.monotonic", lambda: 100.0)
    monkeypatch.setattr(SpeechSynthesizer, "_edge_next_request", 0)
    gap = SpeechSynthesizer.EDGE_INTERVAL
    assert SpeechSynthesizer()._edge_slot() == 0
    assert SpeechSynthesizer()._edge_slot() == gap
    assert SpeechSynthesizer()._edge_slot() == 2 * gap


def test_word_metadata_retains_sentence_pause_boundaries(tmp_path):
    metadata = tmp_path / "words.jsonl"
    words = [
        ("Xin", 0, 1_000_000),
        ("chào", 1_000_000, 2_000_000),
        ("Tạm", 4_000_000, 1_000_000),
        ("biệt", 6_000_000, 2_000_000),
    ]
    metadata.write_text(
        "\n".join(
            json.dumps(
                {"type": "WordBoundary", "text": word, "offset": offset, "duration": duration}
            )
            for word, offset, duration in words
        ),
        encoding="utf8",
    )
    assert SpeechSynthesizer._edge_boundaries(metadata, "Xin chào. Tạm biệt!") == [0.3, 0.8]
    metadata.write_text(
        "\n".join(
            json.dumps(
                {"type": "WordBoundary", "text": word, "offset": offset, "duration": 1_000_000}
            )
            for word, offset in (("你好", 0), ("再见", 5_000_000))
        ),
        encoding="utf8",
    )
    assert SpeechSynthesizer._edge_boundaries(metadata, "你好。再见！") == [0.1, 0.6]


def test_cancellation_during_backoff_does_not_start_another_request(tmp_path, monkeypatch):
    calls = []
    cancel = Event()
    monkeypatch.setattr(SpeechSynthesizer, "_edge_next_request", 0)

    class Closed:
        def __init__(self, *args, **kwargs):
            calls.append(1)

        async def save(self, *args):
            raise ConnectionClosedBeforeAudio("controlled", close_code=1006)

    monkeypatch.setattr(edge_tts, "Communicate", Closed)
    with pytest.raises(Cancelled):
        asyncio.run(
            SpeechSynthesizer()._edge(
                "Sample",
                "voice",
                AudioOptions(),
                tmp_path / "a.mp3",
                cancel,
                lambda event: cancel.set(),
            )
        )
    assert calls == [1]
