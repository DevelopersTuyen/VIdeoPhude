"""Douyin URL selection, read-only cookie scope and guarded worker integration."""

from threading import Event

import pytest
from PySide6.QtCore import QSettings, QThread
from PySide6.QtWidgets import QApplication
from test_workflow_ui import wait_for
from yt_dlp import YoutubeDL
from yt_dlp.cookies import YoutubeDLCookieJar
from yt_dlp.extractor.tiktok import DouyinIE

from video_ai_studio.domain.workflow import Cancelled, VideoInfo, WorkflowError
from video_ai_studio.providers import downloader as module
from video_ai_studio.providers.downloader import (
    YtDlpDownloader,
    load_douyin_cookies,
    normalize_video_url,
)
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.main_window import MainWindow

VIDEO_ID = "7694206162778017058"
MODAL_URL = f"https://www.douyin.com/jingxuan?modal_id={VIDEO_ID}"
VIDEO_URL = f"https://www.douyin.com/video/{VIDEO_ID}"


def cookie_file(tmp_path, body=None):
    path = tmp_path / "phiên truy cập.cookies.txt"
    path.write_text(
        "# Netscape HTTP Cookie File\n"
        + (body if body is not None else ".douyin.com\tTRUE\t/\tTRUE\t0\tsession\tdummy-value\n"),
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize(
    "url",
    [
        MODAL_URL,
        f"https://douyin.com/?modal_id={VIDEO_ID}",
        f"https://www.douyin.com/user/sample?foo=1&modal_id={VIDEO_ID}",
    ],
)
def test_selected_video_url_uses_installed_douyin_extractor(url):
    assert normalize_video_url(url) == VIDEO_URL
    assert DouyinIE.suitable(normalize_video_url(url))


@pytest.mark.parametrize(
    "url",
    [
        VIDEO_URL,
        "https://www.youtube.com/watch?v=abc&modal_id=123",
        "https://douyin.com.evil.example/jingxuan?modal_id=123",
        "https://v.douyin.com/abc/",
    ],
)
def test_other_urls_are_preserved(url):
    assert normalize_video_url(url) == url


@pytest.mark.parametrize("query", ["", "abc", "１２３", "123&modal_id=456"])
def test_invalid_or_ambiguous_video_selection_is_rejected(query):
    with pytest.raises(WorkflowError, match="douyin.invalid_url"):
        normalize_video_url(f"https://www.douyin.com/jingxuan?modal_id={query}")


def test_cookie_jar_is_douyin_only_preserves_session_and_never_writes_source(tmp_path):
    path = cookie_file(
        tmp_path,
        ".douyin.com\tTRUE\t/\tTRUE\t0\tsession\tdummy-value\n"
        "#HttpOnly_www.douyin.com\tFALSE\t/\tTRUE\t0\thttp_only\tdummy-http\n"
        ".douyin.com\tTRUE\t/\tTRUE\t1\texpired\tdummy-old\n"
        ".example.com\tTRUE\t/\tTRUE\t0\tother\tdummy-unrelated\n"
        ".douyin.com.evil.example\tTRUE\t/\tTRUE\t0\tspoof\tdummy-spoof\n",
    )
    before = path.read_bytes()
    with YoutubeDL(module.ydl_options()) as downloader:
        load_douyin_cookies(downloader, path, Event())
        assert {c.name for c in downloader.cookiejar} == {"session", "http_only"}
        assert downloader.cookiejar.filename is None
        assert downloader.params.get("cookiefile") is None
        assert "session=dummy-value" in downloader.cookiejar.get_cookie_header(VIDEO_URL)
        for url in ("https://example.com", "https://douyin.com.evil.example", "http://douyin.com"):
            assert downloader.cookiejar.get_cookie_header(url) is None
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "body",
    [
        "private-cookie-value",
        '{"cookie":"private-cookie-value"}',
        ".douyin.com\tBAD\t/\tTRUE\t0\tname\tprivate-cookie-value\n",
        ".douyin.com\tTRUE\t/\tTRUE\tno-date\tname\tprivate-cookie-value\n",
        ".douyin.com\tTRUE\t/\tTRUE\t0\tbad=name\tprivate-cookie-value\n",
        ".douyin.com\tTRUE\t/\tTRUE\t0\tname\tprivate-cookie-value; injected\n",
    ],
)
def test_bad_cookie_file_does_not_expose_contents(tmp_path, capsys, body):
    class Downloader:
        cookiejar = YoutubeDLCookieJar()

    with pytest.raises(WorkflowError, match="douyin.invalid_cookies") as error:
        load_douyin_cookies(Downloader(), cookie_file(tmp_path, body), Event())
    assert not error.value.params
    captured = capsys.readouterr()
    assert "private-cookie-value" not in captured.out + captured.err + str(error.value)


def test_no_live_douyin_cookies_and_missing_file_are_actionable(tmp_path):
    class Downloader:
        cookiejar = YoutubeDLCookieJar()

    with pytest.raises(WorkflowError, match="douyin.empty_cookies"):
        load_douyin_cookies(
            Downloader(), cookie_file(tmp_path, ".example.com\tTRUE\t/\tTRUE\t0\ta\tb\n"), Event()
        )
    with pytest.raises(WorkflowError, match="douyin.invalid_cookies"):
        load_douyin_cookies(Downloader(), tmp_path / "missing.txt", Event())


def test_cookie_file_size_limit_and_cancellation(tmp_path):
    class Downloader:
        cookiejar = YoutubeDLCookieJar()

    path = cookie_file(tmp_path, "x" * (2 * 1024 * 1024))
    with pytest.raises(WorkflowError, match="douyin.invalid_cookies"):
        load_douyin_cookies(Downloader(), path, Event())
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        load_douyin_cookies(Downloader(), path, cancel)
    assert not list(Downloader.cookiejar)


def test_probe_and_download_normalize_and_load_cookie_without_changing_source_identity(
    tmp_path, monkeypatch
):
    path = cookie_file(tmp_path)
    calls = []

    def extract(self, url, download):
        calls.append((url, download, {c.name for c in self.cookiejar}))
        if download:
            artifact = tmp_path / "source.mp4"
            artifact.write_bytes(b"controlled-download-artifact")
            return {"id": VIDEO_ID, "ext": "mp4", "filepath": str(artifact)}
        return {"id": VIDEO_ID, "title": "Video mẫu", "duration": 10, "extractor_key": "Douyin"}

    monkeypatch.setattr(YoutubeDL, "extract_info", extract)
    downloader = YtDlpDownloader(path)
    info = downloader.probe(MODAL_URL, Event())
    assert info.url == MODAL_URL and info.site == "Douyin"
    assert downloader.download(info, tmp_path, lambda p: None, Event()).read_bytes()
    assert calls == [(VIDEO_URL, False, {"session"}), (VIDEO_URL, True, {"session"})]
    downloader.douyin_cookie_file = tmp_path / "missing.txt"
    assert downloader.probe("https://example.com/video", Event()).title == "Video mẫu"
    assert calls[-1][2] == set()


def test_cookie_requirement_both_stages_and_existing_network_and_cancel_guards(
    tmp_path, monkeypatch
):
    def fail(*args, **kwargs):
        raise RuntimeError("[Douyin] Fresh cookies (not necessarily logged in) are needed")

    monkeypatch.setattr(YoutubeDL, "extract_info", fail)
    monkeypatch.setattr(module.DouyinGuest, "extract", fail)
    downloader = YtDlpDownloader()
    for task in (
        lambda cancel: downloader.probe(MODAL_URL, cancel),
        lambda cancel: downloader.download(VideoInfo(MODAL_URL, "Video"), tmp_path, print, cancel),
    ):
        with pytest.raises(WorkflowError, match="douyin.cookies_required"):
            task(Event())
        network_policy().set_mode("offline")
        with pytest.raises(WorkflowError, match="network.offline"):
            task(Event())
        network_policy().set_mode("online")
        cancel = Event()
        cancel.set()
        with pytest.raises(Cancelled):
            task(cancel)


def test_guest_probe_runs_in_worker_without_cookie_controls(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    threads = []

    def extract(self, url, cancel, refresh=False):
        threads.append(QThread.currentThread())
        return {"id": VIDEO_ID, "title": "Video", "duration": 10}

    monkeypatch.setattr(module.DouyinGuest, "extract", extract)
    window = MainWindow(
        QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat),
        pipeline=Pipeline(tmp_path),
    )
    try:
        window.mode_selector.setCurrentIndex(window.mode_selector.findData("download"))
        window.source_input.setText(MODAL_URL)
        window._probe_timer.stop()
        window._start_probe()
        wait_for(app, lambda: window._probe_worker is None)
        assert window._info.url == MODAL_URL and window.start_button.isEnabled()
        assert threads and all(thread != app.thread() for thread in threads)
        assert not hasattr(window, "douyin_button")
        source_input = window.source_input
        window.language = "en"
        window._retranslate_ui()
        assert window.source_input is source_input
        assert not hasattr(window, "douyin_choose_action")
        assert window._pipeline.downloader.douyin_cookie_file is None
        assert "Edge" in translate("en", "douyin.browser_missing")
        assert "Edge" in translate("vi", "douyin.browser_missing")
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.processEvents()
