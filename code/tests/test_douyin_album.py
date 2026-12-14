"""Album metadata, real ordered slideshow/music, cache resume and existing wizard integration."""

import io
import json
import wave
from threading import Event
from urllib.parse import quote

import av
import httpx
import numpy as np
import pytest
from PIL import Image
from test_narration import pcm, power, tone
from test_pipeline import StubTranscriber, StubTranslator
from test_workflow_ui import app as app
from test_workflow_ui import window as window

from video_ai_studio.domain.workflow import Cancelled, Options, VideoInfo, WorkflowError
from video_ai_studio.media.album import FPS
from video_ai_studio.media.probe import media_duration
from video_ai_studio.providers.douyin import DouyinGuest
from video_ai_studio.providers.douyin_album import (
    album_resources,
    asset_url,
    extract_public_album,
    parse_album_html,
)
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.services import album_download
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.jobs import load_job

IDENTITY = "7551027449367366946"
SHORT = "https://v.douyin.com/ic8wwApd-tw/"
NOTE = f"https://www.douyin.com/note/{IDENTITY}"
MUSIC = "https://sf6-cdn-tos.douyinstatic.com/obj/ies-music/original.wav"


def raw_album():
    return {
        "aweme_id": IDENTITY,
        "desc": 'Birthday album {with braces} "quotes"\nSecond line',
        "images": [
            {"uri": "first", "url_list": ["https://p3.douyinpic.com/first.png"]},
            {"uri": "second", "url_list": ["https://p3.douyinpic.com/second.png"]},
        ],
        "video": {
            "play_addr": {
                "url_list": [
                    "https://aweme.snssdk.com/aweme/v1/playwm/?video_id=" + quote(MUSIC, safe="")
                ]
            }
        },
        "music": {"duration": 2},
    }


@pytest.fixture
def served_album(monkeypatch):
    images = {}
    for name, color, size in (("first", "red", (120, 160)), ("second", "blue", (200, 100))):
        data = io.BytesIO()
        Image.new("RGB", size, color).save(data, format="PNG")
        images[name] = data.getvalue()
    audio = io.BytesIO()
    with wave.open(audio, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(24000)
        writer.writeframes(np.concatenate([tone(1.2, 440), tone(1.2, 880)]).tobytes())
    raw, calls = raw_album(), []
    state = {"raw": raw, "calls": calls, "redirect_image": False, "redirect_metadata": False}

    def respond(request):
        calls.append(str(request.url))
        path = request.url.path
        if state.get("verification"):
            return httpx.Response(200, text="<title>安全验证</title>")
        if request.url.host == "v.douyin.com":
            target = (
                "http://127.0.0.1/private"
                if state["redirect_metadata"]
                else f"https://www.iesdouyin.com/share/note/{IDENTITY}/"
            )
            return httpx.Response(302, headers={"location": target})
        if "/share/video/" in path:
            return httpx.Response(
                200, text='<script>window._ROUTER_DATA={"loaderData":{}};</script>'
            )
        if "/share/note/" in path:
            payload = {
                "loaderData": {"note_(id)/page": {"videoInfoRes": {"item_list": [state["raw"]]}}}
            }
            return httpx.Response(
                200, text="<script>window._ROUTER_DATA = " + json.dumps(payload) + ";</script>"
            )
        if path.endswith("first.png") and state["redirect_image"]:
            return httpx.Response(302, headers={"location": "http://127.0.0.1/private"})
        for name, data in images.items():
            if path.endswith(name + ".png"):
                return httpx.Response(200, content=data)
        if path.endswith(".wav"):
            return httpx.Response(
                200, content=b"not audio" if state.get("bad_music") else audio.getvalue()
            )
        return httpx.Response(404)

    client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kwargs: client(transport=httpx.MockTransport(respond), **kwargs)
    )
    return state


def downloader():
    def classify(*args):
        raise WorkflowError("douyin.photo_post")

    return YtDlpDownloader(douyin_guest=DouyinGuest(classify))


def picture(path, second):
    with av.open(str(path)) as media:
        for frame in media.decode(video=0):
            if frame.time >= second:
                return frame.to_ndarray(format="rgb24")
    raise AssertionError("Missing frame")


def test_mobile_html_json_and_encoded_script_keep_exact_identity():
    raw = raw_album()
    other = dict(raw, aweme_id="1", desc="Wrong item")
    for html in (
        "<script>window._ROUTER_DATA = " + json.dumps([other, raw]) + ";</script>",
        '<script id="RENDER_DATA" type="application/json">'
        + quote(json.dumps([other, raw]))
        + "</script>",
    ):
        assert parse_album_html(html, IDENTITY) == raw
        assert parse_album_html(html, "2") is None
    resources = album_resources(raw)
    assert resources["music_urls"][0] == MUSIC
    assert [item["key"].split("|", 1)[0] for item in resources["images"]] == ["first", "second"]
    raw["images"][0]["download_url_list"] = ["https://p3.douyinpic.com/with-watermark.png"]
    assert album_resources(raw)["images"][0]["urls"][0].endswith("first.png")


@pytest.mark.parametrize(
    "url",
    [
        "https://douyinpic.com.evil.example/image",
        "http://127.0.0.1/file",
        "https://user:secret@p3.douyinpic.com/file",
        "https://p3.douyinpic.com:8080/file",
        "file:///image",
    ],
)
def test_untrusted_album_assets_are_rejected(url):
    assert asset_url(url) is None


def test_metadata_redirect_is_guarded_before_request(served_album):
    served_album["redirect_metadata"] = True
    with pytest.raises(WorkflowError, match="douyin.invalid_url"):
        extract_public_album(SHORT, None, Event())
    assert not any("127.0.0.1" in url for url in served_album["calls"])


@pytest.mark.parametrize("case", ["missing_images", "missing_music", "wrong_id"])
def test_missing_content_never_becomes_a_fake_video(served_album, case):
    raw = served_album["raw"]
    if case == "missing_images":
        raw["images"] = []
    elif case == "missing_music":
        raw["video"] = {}
    else:
        raw["aweme_id"] = "1"
    with pytest.raises(WorkflowError, match="album.music_unavailable|album.metadata_unavailable"):
        downloader().probe(SHORT, Event())


def test_actual_mp4_keeps_all_images_in_order_and_music_continuous(served_album, tmp_path):
    instance, events = downloader(), []
    info = instance.probe(SHORT, Event())
    assert info.media_kind == "album" and info.image_count == 2 and info.has_audio is True
    assert info.duration == 2  # Approximate metadata; decoded audio is 2.4 seconds.
    output = instance.download(info, tmp_path, events.append, Event())
    assert abs(media_duration(output) - 2.4) < 1 / FPS + 0.02
    first, second = picture(output, 0.5), picture(output, 1.8)
    assert first.shape == (160, 120, 3)
    assert first[80, 60, 0] > 220 and first[80, 60, 2] < 25
    assert second[80, 60, 2] > 220 and second[80, 60, 0] < 25
    assert second[10, 60].max() < 20  # Contain instead of cropping the wide second image.
    samples = pcm(output)
    for begin, frequency in ((0.3, 440), (1.7, 880)):
        part = samples[int(begin * 24000) : int((begin + 0.25) * 24000)]
        assert power(part, frequency) > power(part, 1320 - frequency) * 10
    assert len(list((tmp_path / "album").glob("[0-9][0-9][0-9].png"))) == 2
    index = (tmp_path / "album/album.json").read_text(encoding="utf8")
    assert "https://" not in index  # No signed media URLs in durable state.
    percentages = [event.percent for event in events if event.percent is not None]
    assert percentages == sorted(percentages) and percentages[-1] == 99


def test_resume_reuses_downloaded_assets_and_committed_image_clips(
    served_album, tmp_path, monkeypatch
):
    instance = downloader()
    info = instance.probe(NOTE, Event())
    original_mark, cancel = album_download.AlbumCache.mark, Event()

    def stop_after_first(self, slot, key, path):
        original_mark(self, slot, key, path)
        if slot == "part-001":
            cancel.set()

    monkeypatch.setattr(album_download.AlbumCache, "mark", stop_after_first)
    with pytest.raises(Cancelled):
        instance.download(info, tmp_path, lambda _: None, cancel)
    calls, rendered = len(served_album["calls"]), []
    original_render = album_download.render_album_image
    monkeypatch.setattr(album_download.AlbumCache, "mark", original_mark)

    def observe(image, frames, output, *args):
        rendered.append(output.name)
        return original_render(image, frames, output, *args)

    monkeypatch.setattr(album_download, "render_album_image", observe)
    output = instance.download(info, tmp_path, lambda _: None, Event())
    assert rendered == ["part-002.mp4"] and len(served_album["calls"]) == calls
    assert output.is_file()
    (tmp_path / "album/001.png").write_bytes(b"corrupt")
    rendered.clear()
    instance.download(info, tmp_path, lambda _: None, Event())
    assert len(served_album["calls"]) == calls + 1 and rendered == []


def test_redirected_image_cannot_fetch_private_network(served_album, tmp_path):
    served_album["redirect_image"] = True
    instance = downloader()
    info = instance.probe(NOTE, Event())
    with pytest.raises(WorkflowError, match="album.asset_failed"):
        instance.download(info, tmp_path, lambda _: None, Event())
    assert not any("127.0.0.1" in url for url in served_album["calls"])
    assert not (tmp_path / "source.mp4").exists()


def test_completed_pipeline_uses_actual_duration_and_resumes_without_models(
    served_album, tmp_path, monkeypatch
):
    instance = downloader()
    info = instance.probe(SHORT, Event())
    pipeline = Pipeline(tmp_path, instance, StubTranscriber(), StubTranslator())
    options = Options(mode="download")
    result = pipeline.run(info, options, lambda _: None, Event())
    assert abs(result.info.duration - 2.4) < 1 / FPS + 0.02
    assert load_job(result.output_dir).info == result.info
    monkeypatch.setattr(
        instance, "download", lambda *args: pytest.fail("Completed album must be reused")
    )
    restored = pipeline.run(info, options, lambda _: None, Event(), resume_dir=result.output_dir)
    assert restored.output_dir == result.output_dir
    assert restored.video_path == result.video_path


def test_album_wizard_defaults_to_download_and_translates_in_place(app, window):
    info = VideoInfo(
        NOTE,
        "First line\n" + "Long caption " * 300,
        34,
        "Douyin",
        has_audio=True,
        media_kind="album",
        image_count=6,
    )
    window._on_success("probe", window._probe_token, info)
    assert window.mode_selector.currentData() == "download"
    assert "6" in window.info_label.text() and "Album" in window.info_label.text()
    assert "Long caption" not in window.info_label.text()
    control = window.info_label
    window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
    assert window.info_label is control
    assert "original music" in control.text()


def test_verification_stops_before_further_requests(served_album):
    served_album["verification"] = True
    with pytest.raises(WorkflowError, match="douyin.verification_required"):
        extract_public_album(NOTE, IDENTITY, Event())
    assert len(served_album["calls"]) == 1


def test_offline_does_not_start_album_requests(served_album):
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        extract_public_album(NOTE, IDENTITY, Event())
    assert served_album["calls"] == []


def test_invalid_audio_keeps_images_but_does_not_commit_a_silent_video(served_album, tmp_path):
    served_album["bad_music"] = True
    instance = downloader()
    info = instance.probe(NOTE, Event())
    with pytest.raises(WorkflowError, match="album.music_invalid"):
        instance.download(info, tmp_path, lambda _: None, Event())
    assert len(list((tmp_path / "album").glob("[0-9][0-9][0-9].png"))) == 2
    assert not (tmp_path / "source.mp4").exists()


def test_unowned_album_folder_is_preserved(served_album, tmp_path):
    album = tmp_path / "album"
    album.mkdir()
    original = album / "001.png"
    original.write_bytes(b"user file")
    instance = downloader()
    info = instance.probe(NOTE, Event())
    with pytest.raises(WorkflowError, match="album.cache_invalid"):
        instance.download(info, tmp_path, lambda _: None, Event())
    assert original.read_bytes() == b"user file"


def test_oversized_image_count_is_rejected():
    raw = raw_album()
    raw["images"] = raw["images"] * 51
    with pytest.raises(WorkflowError, match="album.images_unavailable"):
        album_resources(raw)
