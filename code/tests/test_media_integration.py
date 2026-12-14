"""Real local HTTP download and FFmpeg export; speech/translation providers are controlled."""

import hashlib
import subprocess
from dataclasses import replace
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from urllib.parse import quote

import pytest
from test_pipeline import StubTranscriber, StubTranslator

from video_ai_studio.domain.workflow import Options, WorkflowError
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services.pipeline import Pipeline

pytestmark = pytest.mark.integration


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def test_real_download_mux_and_reexport_preserve_source(tmp_path, monkeypatch):
    av = pytest.importorskip("av")
    video = tmp_path / "Video thử.mp4"
    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:s=160x120:r=10:d=3",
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
    ]
    subprocess.run(command, check=True, capture_output=True, timeout=30)
    source_hash = hashlib.sha256(video.read_bytes()).hexdigest()
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(tmp_path)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        downloader = YtDlpDownloader()
        url = f"http://127.0.0.1:{server.server_port}/{quote(video.name)}"
        info = downloader.probe(url, Event())
        project = tmp_path / "project"
        project.mkdir()
        pipeline = Pipeline(project, downloader, StubTranscriber(), StubTranslator())
        events = []
        result = pipeline.run(info, Options(subtitle_style="soft"), events.append, Event())
        assert result.video_path.read_bytes() == video.read_bytes()
        assert result.export_path.is_file()
        with av.open(str(result.export_path)) as container:
            assert len(container.streams.video) == 1
            assert len(container.streams.audio) == 1
            assert len(container.streams.subtitles) == 1
            assert container.streams.subtitles[0].codec_context.name == "mov_text"
            assert container.streams.subtitles[0].metadata["language"] == "vie"
        original_export = result.export_path
        updated = pipeline.save_edits(
            result,
            [replace(item, text="Đã chỉnh sửa") for item in result.segments],
            events.append,
            Event(),
        )
        assert updated.export_path != original_export
        assert updated.export_path.is_file() and original_export.is_file()
        assert "Đã chỉnh sửa" in updated.subtitle_path.read_text(encoding="utf-8")
        assert hashlib.sha256(video.read_bytes()).hexdigest() == source_hash
        previous_srt = updated.subtitle_path.read_bytes()
        previous_json = updated.json_path.read_bytes()

        def failed_export(*args, **kwargs):
            raise WorkflowError("error.export", detail="controlled export failure")

        monkeypatch.setattr("video_ai_studio.services.pipeline.mux_subtitles", failed_export)
        with pytest.raises(WorkflowError, match="error.export"):
            pipeline.save_edits(
                updated,
                [replace(item, text="Do not commit") for item in updated.segments],
                events.append,
                Event(),
            )
        assert updated.subtitle_path.read_bytes() == previous_srt
        assert updated.json_path.read_bytes() == previous_json
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_dash_video_and_audio_are_downloaded_and_merged(tmp_path):
    import av

    manifest = tmp_path / "video.mpd"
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
            "color=c=blue:s=160x120:r=10:d=2",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono",
            "-t",
            "2",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-f",
            "dash",
            str(manifest),
        ],
        check=True,
        capture_output=True,
        timeout=30,
        cwd=tmp_path,
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(tmp_path)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        downloader = YtDlpDownloader()
        info = downloader.probe(f"http://127.0.0.1:{server.server_port}/video.mpd", Event())
        target = tmp_path / "download"
        target.mkdir()
        video = downloader.download(info, target, lambda event: None, Event(), "720")
        with av.open(str(video)) as media:
            assert len(media.streams.video) == len(media.streams.audio) == 1
            assert media.streams.video[0].height == 120
        assert video.stat().st_size > 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
