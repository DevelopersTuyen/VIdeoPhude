"""Guest identity, media selection, scoped state, cancellation and downloader integration."""

import copy
import json
import subprocess
from contextlib import contextmanager
from pathlib import Path
from threading import Event

import pytest
from yt_dlp import YoutubeDL
from yt_dlp.cookies import YoutubeDLCookieJar
from yt_dlp.utils import DownloadError

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import guest_browser
from video_ai_studio.providers.douyin import (
    DouyinGuest,
    media_url,
    seed_guest_cookies,
    selected_id,
    video_formats,
)
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.i18n import translate

ID = "7713582311401576831"
URL = "https://www.douyin.com/video/" + ID
MEDIA = "https://v3-web.douyinvod.com/video.mp4?signature=synthetic"


def metadata():
    return {
        "id": ID,
        "title": "Sample",
        "user_agent": "controlled-agent",
        "cookies": [],
        "video": {
            "duration": 12000,
            "width": 1920,
            "height": 1080,
            "playAddr": [{"src": MEDIA}],
            "bitRateList": [
                {
                    "width": 1280,
                    "height": 720,
                    "dataSize": 1234,
                    "isH265": 0,
                    "playAddr": [{"src": "https://v5-dy.zjcdn.com/720.mp4"}],
                },
                {"format": "dash", "playAddr": [{"src": "https://v5-dy.zjcdn.com/dash.mp4"}]},
            ],
        },
    }


@pytest.mark.parametrize(
    "url",
    [
        URL,
        "https://www.douyin.com/jingxuan?modal_id=" + ID,
        "https://www.iesdouyin.com/share/video/" + ID + "/",
    ],
)
def test_supported_links_keep_exact_selected_id(url):
    assert selected_id(url) == ID
    assert selected_id("https://v.douyin.com/abcXYZ/") is None


@pytest.mark.parametrize(
    "url",
    [
        "https://douyin.com.evil.example/video/" + ID,
        "https://name:password@www.douyin.com/video/" + ID,
        "https://www.douyin.com/jingxuan?modal_id=1&modal_id=2",
        "https://www.douyin.com/user/example",
        "https://www.douyin.com/jingxuan?modal_id=abc",
    ],
)
def test_unrelated_ambiguous_or_non_video_links_rejected(url):
    with pytest.raises(WorkflowError, match="douyin.invalid_url"):
        selected_id(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.douyin.com/note/7551027449367366946",
        "https://www.iesdouyin.com/share/note/7551027449367366946/",
    ],
)
def test_photo_post_selects_album_extractor_without_launching_browser(url):
    calls = []

    def album(source, wanted, cancel):
        calls.append(wanted)
        return {"id": wanted, "title": "Album", "album": {"images": [], "duration": 12}}

    guest = DouyinGuest(
        lambda *_: pytest.fail("Photo URL must not launch a video extractor"), album_extractor=album
    )
    data = guest.extract(url, Event())
    assert calls == ["7551027449367366946"] and "_album" in data and "formats" not in data
    for language in ("vi", "en"):
        assert translate(language, "album.source") != "album.source"


@pytest.mark.parametrize(
    "key", ["douyin.photo_post", "douyin.verification_required", "untrusted.error"]
)
def test_helper_preserves_actionable_errors_and_filters_unknown_keys(monkeypatch, key):
    @contextmanager
    def session(*args):
        yield 12345

    class Process:
        returncode = 0

        def communicate(self, timeout):
            return json.dumps({"ok": False, "error": key}).encode(), b""

        def poll(self):
            return self.returncode

    monkeypatch.setattr(guest_browser, "browser_session", session)
    monkeypatch.setattr(guest_browser, "deno_executable", lambda: Path("deno.exe"))
    monkeypatch.setattr(guest_browser.subprocess, "Popen", lambda *a, **kw: Process())
    expected = key if key != "untrusted.error" else "douyin.guest_unavailable"
    with pytest.raises(WorkflowError, match=expected):
        guest_browser.extract_guest_video("https://v.douyin.com/ic8wwApd-tw/", None, Event())


def test_javascript_recognizes_redirected_album_before_inspecting_document():
    helper = Path(guest_browser.__file__).with_name("douyin_guest.js").read_text(encoding="utf8")
    inspect = helper[
        helper.index("function inspect(id) {") : helper.index("function selectedId(raw) {")
    ]
    script = (
        "const SEARCH = () => null;\n"
        + inspect
        + """
const urls = [
  'https://www.douyin.com/note/7551027449367366946',
  'https://www.iesdouyin.com/share/note/7551027449367366946/',
  'https://www.douyin.com/video/7551027449367366946',
  'https://douyin.com.evil.example/note/7551027449367366946'
];
globalThis.window = {};
globalThis.document = {title: '', querySelectorAll: () => []};
console.log(JSON.stringify(urls.map(url => {
  globalThis.location = new URL(url);
  return JSON.parse(inspect('')).photoPost === true;
})));
"""
    )
    result = subprocess.run(
        [str(guest_browser.deno_executable()), "eval", "--no-config", "--no-lock", script],
        capture_output=True,
        text=True,
        encoding="utf8",
        timeout=10,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    assert json.loads(result.stdout) == [True, True, False, False]


def test_web_and_app_media_shapes_exclude_images_dash_and_unrelated_hosts():
    video = metadata()["video"]
    video["cover"] = {"url_list": ["https://p3.douyinpic.com/cover.jpg"]}
    video["bad"] = {"url_list": ["https://douyinvod.com.evil.example/secret"]}
    video["snake"] = {
        "width": 640,
        "height": 360,
        "url_list": [MEDIA, "https://v3-web.douyinvod.com/360.mp4"],
    }
    formats = video_formats(video)
    assert len(formats) == 3
    assert {(f["width"], f["height"]) for f in formats} == {(1920, 1080), (1280, 720), (640, 360)}
    assert next(f for f in formats if f["height"] == 720)["filesize"] == 1234
    assert not media_url("http://v3-web.douyinvod.com/unsafe")


def test_guest_cache_is_ephemeral_copied_and_identity_checked(monkeypatch):
    calls = []
    raw = metadata()

    def extract(url, wanted, cancel):
        calls.append(wanted)
        return copy.deepcopy(raw)

    guest = DouyinGuest(extract)
    first = guest.extract(URL, Event())
    first["formats"].clear()
    assert guest.extract(URL, Event())["formats"] and calls == [ID]
    guest.extract(URL, Event(), refresh=True)
    assert calls == [ID, ID]
    raw["id"] = "123"
    with pytest.raises(WorkflowError, match="douyin.guest_unavailable") as error:
        guest.extract(URL, Event(), refresh=True)
    assert "signature" not in str(error.value)


def test_guest_cookie_scope_does_not_leak_to_other_domains_or_http():
    class Downloader:
        cookiejar = YoutubeDLCookieJar()

    seed_guest_cookies(
        Downloader(),
        [
            {
                "name": "guest",
                "value": "synthetic",
                "domain": ".douyinvod.com",
                "path": "/",
                "secure": True,
            },
            {"name": "foreign", "value": "synthetic", "domain": ".example.com"},
        ],
    )
    assert "guest=synthetic" in Downloader.cookiejar.get_cookie_header(MEDIA)
    for url in (
        "http://v3-web.douyinvod.com/",
        "https://example.com/",
        "https://douyinvod.com.evil.example/",
    ):
        assert Downloader.cookiejar.get_cookie_header(url) is None


def test_probe_download_share_metadata_and_refresh_failed_signed_link(tmp_path, monkeypatch):
    calls = []
    guest = DouyinGuest(lambda *args: metadata())
    original = guest.extract

    def extract(*args, **kwargs):
        calls.append(kwargs.get("refresh", False))
        return original(*args, **kwargs)

    guest.extract = extract
    count = []

    def process(self, data, download):
        count.append(data)
        assert data["id"] == ID and data["webpage_url"] == URL
        assert "_guest_cookies" not in data
        if len(count) == 1:
            raise DownloadError("expired synthetic signature")
        path = tmp_path / "source.mp4"
        path.write_bytes(b"controlled-artifact")
        return {"id": ID, "ext": "mp4", "filepath": str(path)}

    monkeypatch.setattr(YoutubeDL, "process_ie_result", process)
    downloader = YtDlpDownloader(douyin_guest=guest)
    info = downloader.probe(URL, Event())
    assert info.url == URL and info.site == "Douyin" and info.duration == 12
    assert downloader.download(info, tmp_path, lambda _: None, Event()).is_file()
    assert calls == [False, False, True]
    assert not list(tmp_path.glob("*.json"))  # No signed URL or browser cookie is persisted here.


def test_offline_guest_does_not_launch_browser(monkeypatch):
    monkeypatch.setattr(
        guest_browser, "browser_executables", lambda: pytest.fail("offline browser launch")
    )
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        guest_browser.extract_guest_video(URL, ID, Event())


def test_cancellation_stops_only_owned_processes_and_removes_temporary_profile(monkeypatch):
    cancel = Event()
    processes, profiles, cleanup = [], [], []
    monkeypatch.setattr(guest_browser, "browser_executables", lambda: [Path("owned-browser.exe")])
    monkeypatch.setattr(guest_browser, "deno_executable", lambda: Path("owned-deno.exe"))

    class Process:
        def __init__(self, args, **kwargs):
            self.args, self.pid, self.returncode = args, 1000 + len(processes), None
            processes.append(self)
            if args[0] == "owned-browser.exe":
                profile = Path(
                    next(a.split("=", 1)[1] for a in args if a.startswith("--user-data-dir="))
                )
                profile.mkdir()
                (profile / "DevToolsActivePort").write_text("12345\n/devtools/browser/controlled")
                profiles.append(profile)
            else:
                assert "--allow-net=127.0.0.1:12345" in args
                assert not any(
                    a.startswith("--allow-read") or a.startswith("--allow-env") for a in args
                )

        def poll(self):
            return self.returncode

        def communicate(self, timeout):
            cancel.set()
            raise subprocess.TimeoutExpired(self.args, timeout)

        def kill(self):
            self.returncode = -1

        def wait(self, timeout):
            return self.returncode

    def stop(process, tree=False):
        cleanup.append((process.pid, tree))
        process.kill()

    monkeypatch.setattr(guest_browser.subprocess, "Popen", Process)
    monkeypatch.setattr(guest_browser, "_stop", stop)
    with pytest.raises(Cancelled):
        guest_browser.extract_guest_video(URL, ID, cancel)
    assert cleanup == [(1001, False), (1000, True)]
    assert all(not profile.exists() for profile in profiles)
