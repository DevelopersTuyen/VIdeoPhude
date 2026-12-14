"""Check actual decoded pixels, not merely the existence of a subtitle track."""

import hashlib
import json
import subprocess
from dataclasses import replace
from threading import Event

import av
import pytest
from test_pipeline import StubTranscriber, StubTranslator

from video_ai_studio.domain.workflow import JobResult, Options, VideoInfo, WorkflowError
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import load_job, write_manifest


@pytest.mark.integration
@pytest.mark.parametrize("style", ["burn", "overlay"])
def test_burned_export_renders_vietnamese_pixels_and_preserves_source(tmp_path, monkeypatch, style):
    # Quotes, Unicode and brackets must not become filtergraph syntax.
    directory = tmp_path / "Video có dấu [bản 'thử']"
    directory.mkdir()
    video = directory / "nguồn.mp4"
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
            "color=c=blue:s=320x180:r=10:d=3",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono",
            "-t",
            "3",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-shortest",
            str(video),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    source_hash = hashlib.sha256(video.read_bytes()).hexdigest()
    pipeline = Pipeline(directory, YtDlpDownloader(), StubTranscriber(), StubTranslator())
    info = pipeline.downloader.probe(str(video), Event())
    result = pipeline.run(info, Options(subtitle_style=style), lambda event: None, Event())

    def frames(path):
        with av.open(str(path)) as media:
            assert len(media.streams.video) == len(media.streams.audio) == 1
            assert not media.streams.subtitles  # Text must be in the image itself.
            return [frame.to_ndarray(format="rgb24") for frame in media.decode(video=0)]

    decoded = frames(result.export_path)
    assert decoded[5].shape[0] > 180 if style == "burn" else decoded[5].shape[0] == 180
    assert decoded[5].shape[1] == 320
    band_with_text = decoded[5][185:] if style == "burn" else decoded[5][-50:]
    band_without_text = decoded[15][185:] if style == "burn" else decoded[15][-50:]
    assert (band_with_text.min(axis=2) > 200).sum() > 50
    if style == "burn":
        assert band_without_text.max() < 20
    else:
        assert band_without_text[:, :, 2].mean() > 200
        assert band_with_text[:, :, 2].mean() < 200
    assert "Xin chào" in result.subtitle_path.read_text(encoding="utf8")
    old_export = result.export_path
    old_export_hash = hashlib.sha256(old_export.read_bytes()).hexdigest()
    updated = pipeline.save_edits(
        result,
        [replace(item, text="Tiếng Việt đã sửa") for item in result.segments],
        lambda event: None,
        Event(),
    )
    changed_frame = frames(updated.export_path)[5]
    changed = changed_frame[185:] if style == "burn" else changed_frame[-50:]
    assert (changed != band_with_text).sum() > 100
    assert hashlib.sha256(video.read_bytes()).hexdigest() == source_hash
    assert hashlib.sha256(old_export.read_bytes()).hexdigest() == old_export_hash
    assert load_job(updated.output_dir).options.subtitle_style == style
    manifest_before = (updated.output_dir / "job.json").read_bytes()

    def failed(*args, **kwargs):
        raise WorkflowError("error.export", detail="controlled burn failure")

    monkeypatch.setattr("video_ai_studio.services.pipeline.burn_subtitles", failed)
    with pytest.raises(WorkflowError):
        pipeline.save_edits(updated, updated.segments, lambda event: None, Event())
    assert (updated.output_dir / "job.json").read_bytes() == manifest_before
    assert updated.export_path.is_file()


def test_old_manifests_keep_soft_style_but_new_jobs_default_to_burn(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"media")
    result = JobResult(VideoInfo("https://example.com/v", "Video"), Options(), tmp_path, source)
    write_manifest(result, "completed")
    manifest = tmp_path / "job.json"
    data = json.loads(manifest.read_text(encoding="utf8"))
    del data["options"]["subtitle_style"]
    manifest.write_text(json.dumps(data), encoding="utf8")
    assert load_job(tmp_path).options.subtitle_style == "soft"
    assert Options().subtitle_style == "burn"
