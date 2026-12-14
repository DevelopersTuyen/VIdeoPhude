"""Public mobile share metadata and bounded, exact-ID album resource selection."""

import json
import re
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy

MOBILE_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
)
PAGE_HOSTS = {
    "douyin.com",
    "www.douyin.com",
    "v.douyin.com",
    "m.douyin.com",
    "iesdouyin.com",
    "www.iesdouyin.com",
}
ASSET_HOSTS = (
    "douyinpic.com",
    "douyinstatic.com",
    "byteimg.com",
    "douyinvod.com",
    "bytecdn.cn",
    "ixigua.com",
    "snssdk.com",
    "amemv.com",
    "zjcdn.com",
)
MAX_IMAGES = 100


def safe_page(url):
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https"
            and parsed.hostname in PAGE_HOSTS
            and parsed.port in {None, 443}
            and not parsed.username
            and not parsed.password
        )
    except ValueError:
        return False


def asset_url(url):
    if not isinstance(url, str) or len(url) > 16000:
        return None
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower()
        if (
            parsed.scheme not in {"https", "http"}
            or parsed.username
            or parsed.password
            or parsed.port not in {None, 443}
            or not any(host == suffix or host.endswith("." + suffix) for suffix in ASSET_HOSTS)
        ):
            return None
        return parsed._replace(scheme="https").geturl()
    except ValueError:
        return None


def _urls(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _urls(item)
    elif isinstance(value, dict):
        # Display/original variants precede Douyin's explicitly watermarked download variants.
        for key in ("url_list", "urlList", "download_url_list", "url", "src", "uri"):
            if key in value:
                yield from _urls(value[key])


def _candidates(values):
    result = []
    for value in values:
        if (safe := asset_url(value)) and safe not in result:
            result.append(safe)
    return result[:8]


def album_resources(raw):
    images = raw.get("images") or (raw.get("image_post_info") or {}).get("images") or []
    if not isinstance(images, list) or not 1 <= len(images) <= MAX_IMAGES:
        raise WorkflowError("album.images_unavailable")
    pictures = []
    for image in images:
        if not isinstance(image, dict):
            raise WorkflowError("album.images_unavailable")
        urls = _candidates(_urls(image))
        if not urls:
            raise WorkflowError("album.images_unavailable")
        # A stable URI/path is safe to keep in cache fingerprints; signed queries are not.
        uri = image.get("uri") or urlsplit(urls[0]).path.split("~", 1)[0]
        pictures.append({"key": str(uri) + "|" + urlsplit(urls[0]).path, "urls": urls})
    video = raw.get("video") or {}
    music = raw.get("music") or {}
    play = video.get("play_addr") or video.get("playAddr") or {}
    audio = []
    # Mobile albums place the post's audio in video.play_addr, sometimes wrapped in video_id.
    for value in _urls(play):
        try:
            wrapped = parse_qs(urlsplit(value).query).get("video_id", [])
        except ValueError:
            wrapped = []
        audio.extend(wrapped)
        audio.append(value)
    audio.extend(_urls(music.get("play_url") or music.get("playUrl") or {}))
    audio = _candidates(audio)
    if not audio:
        raise WorkflowError("album.music_unavailable")
    return {
        "images": pictures,
        "music_urls": audio,
        "music_key": urlsplit(audio[0]).path,
        "duration": music.get("duration"),
    }


def _find_item(value, identity):
    pending, count = [(value, 0)], 0
    while pending:
        item, depth = pending.pop()
        count += 1
        if count > 150000 or depth > 40:
            continue
        if isinstance(item, dict):
            if str(item.get("aweme_id") or item.get("awemeId") or "") == identity:
                if item.get("images") or item.get("image_post_info"):
                    return item
            pending.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            pending.extend((child, depth + 1) for child in reversed(item))
    return None


def parse_album_html(html, identity):
    inputs = []
    decoder = json.JSONDecoder()
    for match in re.finditer(r"(?:window\.)?_ROUTER_DATA\s*=\s*", html):
        try:
            inputs.append(decoder.raw_decode(html[match.end() :])[0])
        except ValueError:
            continue
    for script in re.findall(r"<script\b[^>]*>(.*?)</script\s*>", html, re.S | re.I):
        try:
            inputs.append(json.loads(unquote(script.strip())))
        except ValueError:
            continue
    return _find_item(inputs, identity)


def _page(client, url, cancel, *, stop_at_item=False):
    for _ in range(6):
        check_cancel(cancel)
        network_policy().require_internet()
        if not safe_page(url):
            raise WorkflowError("douyin.invalid_url")
        with client.stream("GET", url) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers.get("location", ""))
                if not safe_page(url):
                    raise WorkflowError("douyin.invalid_url")
                if stop_at_item and re.fullmatch(
                    r"/(?:share/)?(?:note|video)/[0-9]{1,25}/?", urlsplit(url).path
                ):
                    return url, ""
                continue
            response.raise_for_status()
            content = bytearray()
            for chunk in response.iter_bytes(65536):
                check_cancel(cancel)
                network_policy().require_internet()
                content.extend(chunk)
                if len(content) > 6 * 1024 * 1024:
                    raise WorkflowError("album.metadata_unavailable")
        return url, content.decode("utf8", errors="replace")
    raise WorkflowError("album.metadata_unavailable")


def extract_public_album(url, identity, cancel):
    import httpx

    check_cancel(cancel)
    network_policy().require_internet()
    try:
        with (
            network_policy().operation(cancel),
            httpx.Client(
                headers={"User-Agent": MOBILE_AGENT},
                follow_redirects=False,
                timeout=httpx.Timeout(20, read=5),
            ) as client,
        ):
            if identity is None:
                resolved, html = _page(client, url, cancel, stop_at_item=True)
                _check_verification(resolved, html)
                match = re.fullmatch(
                    r"/(?:share/)?(?:note|video)/([0-9]{1,25})/?", urlsplit(resolved).path
                )
                if match is None:
                    raise WorkflowError("album.metadata_unavailable")
                identity = match[1]
            # A fresh public share session can return only the page shell on its first visit.
            # Visit the normal mobile share entry once; keep only this client's guest cookies.
            resolved, html = _page(
                client, f"https://www.iesdouyin.com/share/video/{identity}/", cancel
            )
            _check_verification(resolved, html)
            for host in ("www.iesdouyin.com", "www.douyin.com"):
                resolved, html = _page(client, f"https://{host}/share/note/{identity}/", cancel)
                _check_verification(resolved, html)
                raw = parse_album_html(html, identity)
                if raw:
                    return {
                        "id": identity,
                        "title": raw.get("desc") or identity,
                        "album": album_resources(raw),
                        "user_agent": MOBILE_AGENT,
                        "cookies": [],
                    }
    except httpx.HTTPError as error:
        check_cancel(cancel)
        network_policy().require_internet()
        raise WorkflowError("album.metadata_unavailable") from error
    raise WorkflowError("album.metadata_unavailable")


def _check_verification(url, html):
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if re.search(r"captcha|verifycenter", urlsplit(url).path, re.I) or (
        title and re.search("验证码|安全验证", title[1])
    ):
        raise WorkflowError("douyin.verification_required")
