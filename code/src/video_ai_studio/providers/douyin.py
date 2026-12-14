"""Adapt public, exact-ID guest metadata to the existing yt-dlp downloader."""

import copy
import hashlib
import math
import re
from collections import OrderedDict
from http.cookiejar import Cookie
from threading import RLock
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.providers.douyin_album import extract_public_album
from video_ai_studio.providers.guest_browser import extract_guest_video
from video_ai_studio.services.connectivity import network_policy

DOUYIN_HOSTS = {
    "douyin.com",
    "www.douyin.com",
    "v.douyin.com",
    "iesdouyin.com",
    "www.iesdouyin.com",
}


def is_douyin(url):
    return (urlsplit(url).hostname or "").lower() in DOUYIN_HOSTS


def selected_id(url):
    parsed = urlsplit(url)
    if (
        not is_douyin(url)
        or parsed.scheme not in {"http", "https"}
        or parsed.username
        or parsed.password
    ):
        raise WorkflowError("douyin.invalid_url")
    values = parse_qs(parsed.query, keep_blank_values=True).get("modal_id")
    if values is not None:
        if len(values) != 1 or not re.fullmatch(r"[0-9]{1,25}", values[0]):
            raise WorkflowError("douyin.invalid_url")
        return values[0]
    if match := re.fullmatch(r"/(?:share/)?(?:video|note)/([0-9]{1,25})/?", parsed.path):
        return match[1]
    if parsed.hostname == "v.douyin.com" and re.fullmatch(r"/[A-Za-z0-9_-]+/?", parsed.path):
        return None
    raise WorkflowError("douyin.invalid_url")


def media_url(value):
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower()
    return (
        parsed.scheme == "https"
        and not parsed.username
        and not parsed.password
        and any(
            host == suffix or host.endswith("." + suffix)
            for suffix in (
                "douyinvod.com",
                "bytecdn.cn",
                "ixigua.com",
                "snssdk.com",
                "amemv.com",
                "zjcdn.com",
            )
        )
        and "audio_mp4" not in parsed.query
    )


def _number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) and number > 0 else None
    except (ValueError, TypeError):
        return None


def video_formats(video):
    formats, seen = [], set()

    def visit(value, trail="video", width=None, height=None, bitrate=None, size=None, hevc=False):
        if isinstance(value, dict):
            if "dash" in str(value.get("format", "")).lower():
                return  # Separate DASH audio/video needs a distinct, explicitly paired adapter.
            width = _number(value.get("width")) or width
            height = _number(value.get("height")) or height
            bitrate = _number(value.get("bit_rate", value.get("bitRate"))) or bitrate
            size = _number(value.get("data_size", value.get("dataSize"))) or size
            hevc = bool(value.get("isH265", hevc)) or "h265" in trail.lower()
            urls = value.get("url_list", value.get("urlList", []))
            if value.get("src"):
                urls = [value["src"]]
            if (
                isinstance(urls, list)
                and "dash" not in trail.lower()
                and "audio" not in trail.lower()
            ):
                for url in urls:
                    if not media_url(url) or url in seen:
                        continue
                    seen.add(url)
                    formats.append(
                        {
                            "format_id": "guest-" + hashlib.sha256(url.encode()).hexdigest()[:12],
                            "url": url,
                            "ext": "mp4",
                            "width": int(width) if width else None,
                            "height": int(height) if height else None,
                            "filesize": int(size) if size else None,
                            "vcodec": "hevc" if hevc else "h264",
                            "tbr": bitrate / 1000 if bitrate else None,
                        }
                    )
            for key, child in value.items():
                visit(child, trail + "." + key, width, height, bitrate, size, hevc)
        elif isinstance(value, list):
            for child in value:
                visit(child, trail, width, height, bitrate, size, hevc)

    visit(video)
    if not formats:
        raise WorkflowError("douyin.guest_unavailable")
    return formats[:128]


def seed_guest_cookies(downloader, cookies):
    for item in cookies:
        domain = str(item.get("domain", "")).lower()
        if not media_url("https://" + domain.lstrip(".") + "/"):
            continue
        expires = _number(item.get("expires"))
        downloader.cookiejar.set_cookie(
            Cookie(
                0,
                item["name"],
                item["value"],
                None,
                False,
                domain,
                domain.startswith("."),
                domain.startswith("."),
                item.get("path", "/"),
                True,
                bool(item.get("secure")),
                int(expires) if expires else None,
                not bool(expires),
                None,
                None,
                {"HttpOnly": None} if item.get("httpOnly") else {},
            )
        )


class DouyinGuest:
    def __init__(self, extractor=extract_guest_video, *, album_extractor=None):
        self.extractor = extractor
        self.album_extractor = album_extractor or extract_public_album
        self._cache = OrderedDict()
        self._lock = RLock()

    def extract(self, url, cancel, refresh=False):
        check_cancel(cancel)
        network_policy().require_internet()
        wanted = selected_id(url)
        key = wanted or url
        with self._lock:
            cached = self._cache.get(key)
            if cached and not refresh and monotonic() - cached[0] < 120:
                self._cache.move_to_end(key)
                return copy.deepcopy(cached[1])
        if re.fullmatch(r"/(?:share/)?note/[0-9]{1,25}/?", urlsplit(url).path):
            raw = self.album_extractor(url, wanted, cancel)
        else:
            try:
                raw = self.extractor(url, wanted, cancel)
            except WorkflowError as error:
                if error.key != "douyin.photo_post":
                    raise
                raw = self.album_extractor(url, wanted, cancel)
        check_cancel(cancel)
        identity = str(raw.get("id", ""))
        if not re.fullmatch(r"[0-9]{1,25}", identity) or (wanted and wanted != identity):
            raise WorkflowError("douyin.guest_unavailable")
        video = raw.get("video", {})
        duration = _number(video.get("duration"))
        result = {
            "id": identity,
            "title": str(raw.get("title") or identity),
            "duration": duration / 1000 if duration else None,
            "extractor_key": "Douyin",
            "webpage_url": url,
            "http_headers": {
                "User-Agent": raw.get("user_agent", ""),
                "Referer": "https://www.douyin.com/",
            },
            "_guest_cookies": raw.get("cookies", []),
        }
        if raw.get("album") is not None:
            result["_album"] = raw["album"]
            result["duration"] = _number(raw["album"].get("duration"))
        else:
            result["formats"] = video_formats(video)
        with self._lock:
            self._cache[key] = (monotonic(), copy.deepcopy(result))
            while len(self._cache) > 24:
                self._cache.popitem(last=False)
        return result
