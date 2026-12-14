"""Translation overlaps speech; durable caches and the shared resource gate remain valid."""

import json
import time
from dataclasses import replace
from threading import Event, Thread, get_ident

import av
import pytest
from test_narration import tone
from test_narration import video as video
from test_pipeline import StubTranscriber

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    ClipOptions,
    JobResult,
    Options,
    Segment,
    VideoInfo,
    WorkflowError,
    check_cancel,
)
from video_ai_studio.media.audio import build_narration
from video_ai_studio.media.clips import clip_segments
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.providers.speech import write_pcm
from video_ai_studio.services.job_queue import ResourceGate, job_context
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.services.translation_speech import TranslationSpeech
from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.i18n import translate


def cues(count=17):
    return [
        Segment(i + 1, i * 0.3, i * 0.3 + 0.25, f"source {i}", f"source {i}") for i in range(count)
    ]


class Speech:
    def __init__(self, started=None, release=None, fail=False):
        self.calls, self.started, self.release, self.fail = [], started, release, fail

    def voice(self, language, options, cancel):
        return "self-written-sample"

    def synthesize(self, text, language, options, output, cancel, report=None):
        self.calls.append((text, get_ident()))
        if self.started:
            self.started.set()
        if self.release:
            while not self.release.wait(0.01):
                check_cancel(cancel)
        if self.fail:
            raise WorkflowError("voice.error", detail="controlled failure")
        write_pcm(output, tone(0.1))


class Translator:
    def __init__(self, started=None, release=None, fail=False):
        self.calls, self.started, self.release, self.fail = [], started, release, fail

    def prepare(self, settings, cancel):
        check_cancel(cancel)

    def translate(self, segments, target, settings, report, cancel):
        self.calls.append([cue.id for cue in segments])
        if len(self.calls) == 2:
            if self.started:
                assert self.started.wait(5), (
                    "Speech must start before translation batch 2 completes"
                )
            if self.release:
                self.release.set()
            if self.fail:
                raise WorkflowError("ollama.unreachable")
        return [replace(cue, text=f"translated {cue.id}") for cue in segments]


def job(tmp_path, segments, audio=None, clip=None):
    return JobResult(
        VideoInfo("local", "Sample"),
        Options(
            embed_subtitles=False,
            audio=audio or AudioOptions(generate_voice=True, engine="windows"),
            clip=clip or ClipOptions(),
        ),
        tmp_path,
        tmp_path / "source.mp4",
        segments=segments,
    )


@pytest.mark.parametrize("engine", ["windows", "edge"])
def test_pipeline_overlaps_translation_and_voice_and_exports_cached_audio(video, tmp_path, engine):
    started, release = Event(), Event()
    speech, translator = Speech(started, release), Translator(started, release)
    transcriber = StubTranscriber()
    transcriber.transcribe = lambda *_: (cues(), "en")
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), transcriber, translator, speech)
    owner, events = get_ident(), []

    def report(event):
        assert get_ident() == owner
        events.append(event)

    info = pipeline.downloader.probe(str(video), Event())
    result = pipeline.run(
        info,
        Options(
            embed_subtitles=False,
            audio=AudioOptions(generate_voice=True, engine=engine, allow_online=engine == "edge"),
        ),
        report,
        Event(),
    )
    assert len(translator.calls) == 3 and len(speech.calls) == 17
    assert all(thread != owner for _, thread in speech.calls)
    assert len({text for text, _ in speech.calls}) == 17  # export reused all prefetched groups
    percentages = [
        event.percent
        for event in events
        if event.stage == "translate" and event.percent is not None
    ]
    assert percentages == sorted(percentages) and percentages[-1] == 100
    assert all(value < 100 for value in percentages[:-1])
    with av.open(str(result.export_path)) as media:
        assert media.streams.audio and sum(frame.samples for frame in media.decode(audio=0)) > 0
    assert [e.stage for e in events if e.state == "done"] == [
        "options",
        "download",
        "transcribe",
        "translate",
        "subtitles",
    ]
    assert events.index(
        next(e for e in events if e.message == "voice.prefetch_started")
    ) < events.index(next(e for e in events if e.stage == "translate" and e.state == "done"))
    for language in ("vi", "en"):
        for event in events:
            if event.message.startswith("voice.prefetch_"):
                assert translate(language, event.message).format(**event.params) != event.message


def test_overlap_crossing_batch_boundary_is_cached_once_and_clip_uses_same_keys(video, tmp_path):
    segments = cues()
    segments[7] = replace(segments[7], end=segments[8].end + 0.02)
    options = AudioOptions(generate_voice=True, engine="windows")
    clip = ClipOptions(start=0.65, end=4.4)
    result = job(tmp_path, segments, options, clip)
    result.video_path = video
    speech = Speech()
    pipeline = Pipeline(tmp_path, translator=Translator(), speech=speech)
    translated = pipeline._translate(result, Settings(output_dir=tmp_path), lambda _: None, Event())
    calls = list(speech.calls)
    assert sum(text == "translated 8 translated 9" for text, _ in calls) == 1
    assert all(
        text not in {"translated 1", "translated 2", "translated 16", "translated 17"}
        for text, _ in calls
    )
    build_narration(
        video,
        clip_segments(translated, clip, 6),
        "vi",
        options,
        speech,
        tmp_path / "narration.wav",
        tmp_path / "cache/speech",
        lambda _: None,
        Event(),
        duration_override=3.75,
    )
    assert speech.calls == calls


def test_voice_failure_keeps_complete_translation_and_resume_uses_it(video, tmp_path):
    segments = cues()
    translator, speech = Translator(), Speech(fail=True)
    transcriber = StubTranscriber()
    transcriber.transcribe = lambda *_: (segments, "en")
    pipeline = Pipeline(tmp_path, YtDlpDownloader(), transcriber, translator, speech)
    info = pipeline.downloader.probe(str(video), Event())
    options = Options(
        embed_subtitles=False, audio=AudioOptions(generate_voice=True, engine="windows")
    )
    with pytest.raises(WorkflowError, match="voice.error"):
        pipeline.run(info, options, lambda _: None, Event())
    directory = pipeline.last_job_dir
    assert len(translator.calls) == 3
    assert len(json.loads((directory / "translated.json").read_text(encoding="utf8"))) == 17
    assert not list((tmp_path / "cache/speech").glob(".*"))
    speech.fail = False

    def forbidden(*_):
        pytest.fail("Resume must reuse completed ASR and translation")

    transcriber.transcribe = transcriber.prepare = translator.prepare = translator.translate = (
        forbidden
    )
    resumed = pipeline.run(info, options, lambda _: None, Event(), resume_dir=directory)
    assert resumed.export_path.is_file() and len(resumed.segments) == 17


def test_translation_error_stops_voice_workers_and_retains_committed_cache(tmp_path):
    started, release = Event(), Event()
    speech = Speech(started)
    translator = Translator(started, release, fail=True)
    pipeline = Pipeline(tmp_path, translator=translator, speech=speech)
    with pytest.raises(WorkflowError, match="ollama.unreachable"):
        pipeline._translate(
            job(tmp_path, cues()), Settings(output_dir=tmp_path), lambda _: None, Event()
        )
    saved = json.loads((tmp_path / "translation-progress.json").read_text(encoding="utf8"))
    assert len(saved["translations"]) == 8
    assert not (tmp_path / "translated.json").exists()
    assert not list((tmp_path / "cache/speech").glob(".*"))
    before = len(speech.calls)
    time.sleep(0.05)
    assert len(speech.calls) == before
    # Retry only translates missing rows, reusing the original completed group.
    translator.fail, translator.started = False, None
    pipeline._translate(
        job(tmp_path, cues()), Settings(output_dir=tmp_path), lambda _: None, Event()
    )
    assert translator.calls[-2:] == [list(range(9, 17)), [17]]


def test_cancellation_with_a_full_voice_queue_joins_children(tmp_path):
    started, cancel, finished = Event(), Event(), Event()
    speech = Speech(started, Event())
    errors = []

    def process():
        try:
            with TranslationSpeech(
                cues(80),
                "vi",
                AudioOptions(generate_voice=True, engine="windows"),
                speech,
                tmp_path / "cache",
                lambda _: None,
                cancel,
            ) as voices:
                voices.add(cues(80))
                voices.finish()
        except Exception as exc:  # noqa: BLE001 - checked below
            errors.append(exc)
        finally:
            finished.set()

    worker = Thread(target=process)
    worker.start()
    assert started.wait(5)
    cancel.set()
    assert finished.wait(5)
    worker.join()
    assert len(errors) == 1 and isinstance(errors[0], Cancelled)
    assert not list((tmp_path / "cache").glob(".*"))


def test_prefetch_inherits_narration_resource_and_reports_on_owner_thread(tmp_path):
    gate, cancel, events, speech = ResourceGate(), Event(), [], Speech()
    with job_context(gate, "current"):
        with TranslationSpeech(
            cues(2),
            "vi",
            AudioOptions(generate_voice=True, engine="windows"),
            speech,
            tmp_path / "cache",
            events.append,
            cancel,
        ) as voices:
            with gate.slot("narration", "other", cancel):
                voices.add(cues(2))
                deadline = time.monotonic() + 5
                while not any(event.message == "queue.waiting_narration" for event in events):
                    voices.drain()
                    assert time.monotonic() < deadline
                    time.sleep(0.01)
                assert speech.calls == []
            voices.finish()
    assert len(speech.calls) == 2 and gate.in_use("narration") == 0
    assert all(not event.waiting for event in events)


def test_translation_slot_is_free_while_the_remaining_voice_finishes(tmp_path):
    gate, started, release, waiting = ResourceGate(), Event(), Event(), Event()
    speech = Speech(started, release)
    pipeline = Pipeline(tmp_path, translator=Translator(started), speech=speech)
    errors = []

    def run():
        try:
            with job_context(gate, "current"):
                pipeline._translate(
                    job(tmp_path, cues(9)),
                    Settings(output_dir=tmp_path),
                    lambda event: (
                        waiting.set() if event.message == "voice.prefetch_waiting" else None
                    ),
                    Event(),
                )
        except Exception as exc:  # noqa: BLE001 - propagated to the test thread
            errors.append(exc)

    worker = Thread(target=run)
    worker.start()
    try:
        assert waiting.wait(5)
        assert gate.in_use("translate") == 0 and gate.in_use("narration") == 1
    finally:
        release.set()
        worker.join(5)
    assert not worker.is_alive() and not errors and len(speech.calls) == 9
