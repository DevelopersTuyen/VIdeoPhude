"""Regression coverage for real decoding, checkpoints and durable edits."""

import json
import wave
from dataclasses import replace
from threading import Event

import pytest
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator

from video_ai_studio.domain.workflow import Options, VideoInfo, WorkflowError
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.config import load_settings, save_settings
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.i18n import TRANSLATIONS


@pytest.fixture
def pipeline(tmp_path):
    return Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())


def test_real_faster_whisper_audio_decoder_is_compatible(tmp_path):
    from faster_whisper.audio import decode_audio

    path = tmp_path / "âm thanh thử.wav"
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(b"\x00\x00" * 16000)
    samples = decode_audio(str(path), sampling_rate=16000)
    assert len(samples) == 16000
    assert not samples.any()


def test_retry_reuses_video_and_transcript_after_translation_failure(pipeline):
    info = VideoInfo("https://example.com/v", "Video")
    options = Options(embed_subtitles=False)
    original = pipeline.translator.translate

    def fail(*args):
        raise WorkflowError("error.translation", detail="controlled failure")

    pipeline.translator.translate = fail
    with pytest.raises(WorkflowError):
        pipeline.run(info, options, lambda event: None, Event())
    directory = pipeline.last_job_dir
    assert load_job(directory).stage == "translate"
    pipeline.translator.translate = original
    pipeline.transcriber.prepare = lambda: pytest.fail(
        "Cached transcript should skip model preparation"
    )
    result = pipeline.run(info, options, lambda event: None, Event(), directory)
    assert result.output_dir == directory
    assert result.status == "completed"
    assert pipeline.transcriber.calls == pipeline.downloader.downloads == 1


def test_retry_reuses_translation_when_only_export_failed(pipeline, monkeypatch):
    info = VideoInfo("https://example.com/v", "Video")
    options = Options(embed_subtitles=False)
    original_save = pipeline.save_edits

    def fail(*args):
        raise WorkflowError("error.export", detail="controlled failure")

    monkeypatch.setattr(pipeline, "save_edits", fail)
    with pytest.raises(WorkflowError):
        pipeline.run(info, options, lambda event: None, Event())
    directory = pipeline.last_job_dir
    monkeypatch.setattr(pipeline, "save_edits", original_save)
    monkeypatch.setattr(
        pipeline.translator, "prepare", lambda *args: pytest.fail("Translation already saved")
    )
    monkeypatch.setattr(
        pipeline.translator, "translate", lambda *args: pytest.fail("Translation already saved")
    )
    result = pipeline.run(info, options, lambda event: None, Event(), directory)
    assert result.status == "completed"
    assert "Xin chào" in result.subtitle_path.read_text(encoding="utf-8")


def test_failed_manifest_commit_keeps_prior_revision(pipeline, monkeypatch):
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Video"),
        Options(embed_subtitles=False),
        lambda event: None,
        Event(),
    )
    old_manifest = (result.output_dir / "job.json").read_bytes()
    old_srt = result.subtitle_path.read_bytes()

    def cannot_commit(*args):
        raise OSError("controlled disk failure")

    monkeypatch.setattr("video_ai_studio.services.pipeline.write_manifest", cannot_commit)
    with pytest.raises(OSError):
        pipeline.save_edits(
            result,
            [replace(item, text="new text") for item in result.segments],
            lambda event: None,
            Event(),
        )
    assert (result.output_dir / "job.json").read_bytes() == old_manifest
    assert result.subtitle_path.read_bytes() == old_srt
    assert load_job(result.output_dir).segments == result.segments


def test_job_rejects_an_artifact_outside_its_folder(pipeline):
    result = pipeline.run(
        VideoInfo("https://example.com/v", "Video"),
        Options(embed_subtitles=False),
        lambda event: None,
        Event(),
    )
    path = result.output_dir / "job.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["artifacts"]["segments"] = "../outside.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(WorkflowError, match="error.job"):
        load_job(result.output_dir)


def test_settings_save_preserves_unrelated_values_and_rejects_bad_updates(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"future_setting": 42}), encoding="utf-8")
    save_settings(tmp_path, {"ollama_model": "qwen2.5:3b", "output_dir": "Kết quả"})
    assert json.loads(path.read_text(encoding="utf-8"))["future_setting"] == 42
    previous = path.read_bytes()
    with pytest.raises(WorkflowError):
        save_settings(tmp_path, {"ollama_url": "https://remote.example"})
    assert path.read_bytes() == previous
    assert load_settings(tmp_path).ollama_model == "qwen2.5:3b"


def test_localization_keys_and_format_fields_match():
    from string import Formatter

    assert TRANSLATIONS["vi"].keys() == TRANSLATIONS["en"].keys()
    for key in TRANSLATIONS["vi"]:

        def fields(language):
            return {
                field for _, field, _, _ in Formatter().parse(TRANSLATIONS[language][key]) if field
            }

        assert fields("vi") == fields("en"), key
