"""Workflow behavior without downloading models or contacting external services."""

import json
from dataclasses import replace
from threading import Event

import pytest

from video_ai_studio.domain.workflow import (
    Cancelled,
    Options,
    Segment,
    VideoInfo,
    WorkflowError,
    check_cancel,
    valid_video_url,
)
from video_ai_studio.media.subtitles import render_srt, timestamp
from video_ai_studio.providers.translation import parse_translations
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.config import load_settings


class StubDownloader:
    def __init__(self):
        self.downloads = 0

    def probe(self, url, cancel):
        check_cancel(cancel)
        return VideoInfo(url, "Test video", 3, "Test")

    def download(self, info, directory, report, cancel, quality="720"):
        check_cancel(cancel)
        self.downloads += 1
        path = directory / "source.mp4"
        path.write_bytes(b"synthetic test input, not playable media")
        return path


class StubTranscriber:
    def __init__(self):
        self.calls = 0

    def prepare(self):
        pass

    def transcribe(self, video, options, settings, report, cancel):
        self.calls += 1
        check_cancel(cancel)
        return [
            Segment(1, 0, 1.5, "Hello", "Hello"),
            Segment(2, 1.6, 3, "Goodbye", "Goodbye"),
        ], "en"


class StubTranslator:
    def prepare(self, settings, cancel):
        check_cancel(cancel)

    def translate(self, segments, target, settings, report, cancel):
        check_cancel(cancel)
        return [replace(segments[0], text="Xin chào"), replace(segments[1], text="Tạm biệt")]


@pytest.fixture
def pipeline(tmp_path):
    return Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())


def test_translate_then_edit_without_retranscribing(pipeline):
    events = []
    info = VideoInfo("https://example.com/video.mp4", "Video")
    result = pipeline.run(info, Options(embed_subtitles=False), events.append, Event())
    assert result.subtitle_path.read_text(encoding="utf-8").startswith("1\n00:00:00,000")
    assert "Xin chào" in result.subtitle_path.read_text(encoding="utf-8")
    assert [event.stage for event in events if event.state == "done"] == [
        "options",
        "download",
        "transcribe",
        "translate",
        "subtitles",
    ]
    edited = [replace(item, text="Đã sửa") for item in result.segments]
    updated = pipeline.save_edits(result, edited, events.append, Event())
    assert "Đã sửa" in updated.subtitle_path.read_text(encoding="utf-8")
    assert pipeline.transcriber.calls == pipeline.downloader.downloads == 1
    assert (
        json.loads((result.output_dir / "job.json").read_text(encoding="utf-8"))["status"]
        == "completed"
    )
    assert result.video_path.read_bytes() == b"synthetic test input, not playable media"


def test_download_only_skips_models_and_subtitles(pipeline):
    def forbidden(*args):
        pytest.fail("Download-only must not prepare an AI model")

    pipeline.transcriber.prepare = forbidden
    pipeline.translator.prepare = forbidden
    events = []
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Video"),
        Options(mode="download"),
        events.append,
        Event(),
    )
    assert result.video_path.exists() and result.subtitle_path is None
    assert not result.segments
    assert [event.stage for event in events if event.state == "skipped"] == [
        "transcribe",
        "translate",
        "subtitles",
    ]


def test_original_subtitles_do_not_call_translator(pipeline):
    pipeline.translator.prepare = lambda *args: pytest.fail("Translation is not selected")
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Video"),
        Options(mode="transcribe", embed_subtitles=False),
        lambda event: None,
        Event(),
    )
    assert [item.text for item in result.segments] == ["Hello", "Goodbye"]


def test_preflight_failure_does_not_download(pipeline):
    def missing_model(*args):
        raise WorkflowError("error.ollama_model", model="missing")

    pipeline.translator.prepare = missing_model
    with pytest.raises(WorkflowError, match="error.ollama_model"):
        pipeline.run(
            VideoInfo("https://example.com/v", "Video"),
            Options(embed_subtitles=False),
            lambda event: None,
            Event(),
        )
    assert pipeline.downloader.downloads == 0
    assert not (pipeline.root / "output").exists()


def test_cancellation_never_reports_complete(pipeline):
    cancel = Event()
    events = []

    def report(event):
        events.append(event)
        if event.stage == "download" and event.state == "done":
            cancel.set()

    with pytest.raises(Cancelled):
        pipeline.run(
            VideoInfo("https://example.com/v", "Video"),
            Options(embed_subtitles=False),
            report,
            cancel,
        )
    manifests = list((pipeline.root / "output").glob("*/job.json"))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"] == "cancelled"
    assert not any(event.stage == "subtitles" and event.state == "done" for event in events)


def test_invalid_edit_keeps_previous_files(pipeline):
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Video"),
        Options(embed_subtitles=False),
        lambda event: None,
        Event(),
    )
    before = result.subtitle_path.read_bytes()
    with pytest.raises(WorkflowError, match="error.segment"):
        pipeline.save_edits(
            result,
            [replace(result.segments[0], end=0), result.segments[1]],
            lambda event: None,
            Event(),
        )
    assert result.subtitle_path.read_bytes() == before


@pytest.mark.parametrize(
    "content",
    [
        "{}",
        '{"translations":[]}',
        '{"translations":[{"id":1,"text":""}]}',
        '{"translations":[{"id":1,"text":"a"},{"id":1,"text":"b"}]}',
    ],
)
def test_translation_rejects_missing_empty_or_duplicate_segments(content):
    with pytest.raises(WorkflowError, match="error.translation_format"):
        parse_translations(content, [Segment(1, 0, 1, "source", "source")])


def test_srt_rounding_unicode_and_blank_lines():
    assert timestamp(59.9996) == "00:01:00,000"
    value = render_srt([Segment(1, 0, 1, "", "Xin chào\n\nThế giới")])
    assert "Xin chào\nThế giới" in value
    with pytest.raises(WorkflowError):
        render_srt([Segment(1, float("nan"), 1, "", "text")])


def test_settings_reject_remote_endpoint_and_preserve_unicode_path(tmp_path):
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps({"output_dir": "Kết quả", "ollama_url": "https://remote.example"}),
        encoding="utf-8",
    )
    with pytest.raises(WorkflowError, match="error.config"):
        load_settings(tmp_path)
    config.write_text(json.dumps({"output_dir": "Kết quả"}), encoding="utf-8")
    assert load_settings(tmp_path).output_dir == (tmp_path / "Kết quả").resolve()


@pytest.mark.parametrize(
    "url",
    [
        "file:///video.mp4",
        "javascript:alert(1)",
        "https://",
        "https://user:password@example.com/video",
        "https://example.com:99999/video",
        "https://example.com/video path",
    ],
)
def test_invalid_video_urls(url):
    assert not valid_video_url(url)
