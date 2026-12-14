"""RedNote share-query fidelity and provider routing, without real share credentials."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest
from test_narration import video as video
from yt_dlp import YoutubeDL
from yt_dlp.extractor.xiaohongshu import XiaoHongShuIE

from video_ai_studio.domain.workflow import Cancelled, VideoInfo, WorkflowError
from video_ai_studio.providers.downloader import YtDlpDownloader, normalize_video_url
from video_ai_studio.services.connectivity import network_policy

NOTE_ID = "6b065cbc000000002a024fb4"
QUERY = "app_platform=ios&xsec_token=demo+abc%2B%3D=&xsec_source=app_share&share_id=fake&xsec_token=repeat"
SHARE_URL = f"https://www.rednote.com/discovery/item/{NOTE_ID}?{QUERY}#keep-fragment"
CANONICAL = SHARE_URL.replace("www.rednote.com", "www.xiaohongshu.com", 1)


@pytest.mark.parametrize(
    "host", ["rednote.com", "www.rednote.com", "ww.rednote.com", "WWW.REDNOTE.COM:443"]
)
def test_known_rednote_hosts_preserve_query_and_fragment_exactly(host):
    url = SHARE_URL.replace("www.rednote.com", host, 1)
    assert normalize_video_url(url) == CANONICAL
    assert XiaoHongShuIE.suitable(normalize_video_url(url))


@pytest.mark.parametrize("path", [f"/explore/{NOTE_ID}", f"/discovery/item/{NOTE_ID}/"])
def test_explore_and_mobile_paths_use_xiaohongshu_extractor(path):
    url = f"http://rednote.com:80{path}?{QUERY}"
    canonical = f"https://www.xiaohongshu.com{path}?{QUERY}"
    assert normalize_video_url(url) == canonical
    assert normalize_video_url(canonical) == canonical


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.rednote.com.evil.example/discovery/item/{NOTE_ID}?{QUERY}",
        f"https://user@www.rednote.com/discovery/item/{NOTE_ID}?{QUERY}",
        f"https://www.rednote.com:8443/discovery/item/{NOTE_ID}?{QUERY}",
        "https://www.rednote.com/login?redirectPath=example",
        "https://www.rednote.com/discovery/item/not-a-video-id",
        f"https://example.com/video?next={SHARE_URL}",
    ],
)
def test_unrecognized_authorities_or_pages_are_not_retargeted(url):
    assert normalize_video_url(url) == url


def test_probe_and_download_share_original_identity_and_do_not_read_douyin_cookies(
    tmp_path, monkeypatch
):
    calls = []

    def extract(self, url, download):
        calls.append((url, download))
        assert not list(self.cookiejar)
        if not download:
            return {"id": NOTE_ID, "title": "RedNote test", "extractor_key": "XiaoHongShu"}
        output = tmp_path / "source.mp4"
        output.write_bytes(b"controlled-download-artifact")
        return {"id": NOTE_ID, "ext": "mp4", "filepath": str(output)}

    monkeypatch.setattr(YoutubeDL, "extract_info", extract)
    downloader = YtDlpDownloader(tmp_path / "missing-douyin-cookies.txt")
    info = downloader.probe(SHARE_URL, Event())
    assert info.url == SHARE_URL and info.site == "XiaoHongShu"
    output = downloader.download(info, tmp_path, lambda event: None, Event())
    assert output.read_bytes() == b"controlled-download-artifact"
    assert calls == [(CANONICAL, False), (CANONICAL, True)]
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        downloader.probe(SHARE_URL, Event())
    network_policy().set_mode("online")
    cancelled = Event()
    cancelled.set()
    with pytest.raises(Cancelled):
        downloader.probe(SHARE_URL, cancelled)
    assert len(calls) == 2


@pytest.mark.parametrize(
    "site,quality,expected",
    [
        ("XiaoHongShu", "720", "portrait"),
        ("XiaoHongShu", "480", "portrait"),
        ("XiaoHongShu", "best", "direct"),
        ("Generic", "720", "direct"),
    ],
)
def test_portrait_selection_prefers_requested_stream_without_changing_best_or_other_sites(
    tmp_path, monkeypatch, site, quality, expected
):
    selected_options = []

    def extract(self, url, download):
        selected_options.append(self.params["format"])
        output = tmp_path / "source.mp4"
        output.write_bytes(b"controlled-download-artifact")
        return {"id": NOTE_ID, "ext": "mp4", "filepath": str(output)}

    monkeypatch.setattr(YoutubeDL, "extract_info", extract)
    monkeypatch.setattr(
        YoutubeDL, "urlopen", lambda *args: pytest.fail("No network in format test")
    )
    YtDlpDownloader().download(
        VideoInfo(SHARE_URL, "Test", site=site),
        tmp_path,
        lambda event: None,
        Event(),
        quality,
    )
    data = {
        "id": NOTE_ID,
        "title": "Format fixture",
        "formats": [
            {
                "format_id": "portrait",
                "width": 720,
                "height": 1280,
                "quality": 0,
                "url": "https://example.invalid/portrait.mp4",
                "ext": "mp4",
                "vcodec": "h264",
                "acodec": "aac",
            },
            {
                "format_id": "direct",
                "quality": 1,
                "url": "https://example.invalid/original.mp4",
                "ext": "mp4",
                "vcodec": "h264",
                "acodec": "aac",
            },
        ],
    }
    with YoutubeDL(
        {"quiet": True, "check_formats": False, "format": selected_options[0]}
    ) as downloader:
        result = downloader.process_ie_result(data, download=False)
    assert result["format_id"] == expected


def test_changed_portrait_representation_restarts_old_partial_instead_of_mixing_bytes(
    video, tmp_path, monkeypatch
):
    body = video.read_bytes()
    ranges = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            value = self.headers.get("Range")
            ranges.append(value)
            start = int(value.split("=", 1)[1].split("-", 1)[0]) if value else 0
            self.send_response(206 if value else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(len(body) - start))
            if value:
                self.send_header("Content-Range", f"bytes {start}-{len(body) - 1}/{len(body)}")
            self.end_headers()
            self.wfile.write(body[start:])

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def extract(self, url, download):
        return self.process_ie_result(
            {
                "id": NOTE_ID,
                "title": "Synthetic portrait",
                "formats": [
                    {
                        "format_id": "web",
                        "url": f"http://127.0.0.1:{server.server_port}/video.mp4",
                        "ext": "mp4",
                        "vcodec": "h264",
                        "acodec": "aac",
                        "width": 720,
                        "height": 1280,
                        "filesize": len(body),
                    }
                ],
            },
            download=download,
        )

    monkeypatch.setattr(YoutubeDL, "extract_info", extract)
    output = tmp_path / "download"
    output.mkdir()
    (output / "source.mp4.part").write_bytes(b"old-original-bytes" * 100)
    try:
        path = YtDlpDownloader().download(
            VideoInfo(SHARE_URL, "Synthetic", site="XiaoHongShu"),
            output,
            lambda event: None,
            Event(),
            "720",
        )
        assert ranges == [None]
        assert path.read_bytes() == body
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
