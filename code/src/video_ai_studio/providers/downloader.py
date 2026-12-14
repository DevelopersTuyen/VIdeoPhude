"""yt-dlp metadata and single-video downloads."""

import re
from http.cookiejar import Cookie
from pathlib import Path
from threading import Event
from time import monotonic, time
from urllib.parse import parse_qs, urlsplit

from video_ai_studio.domain.workflow import (
    Progress,
    VideoInfo,
    WorkflowError,
    check_cancel,
    valid_video_url,
)
from video_ai_studio.media.probe import copy_video, probe_local_video
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.providers.contracts import Report
from video_ai_studio.providers.douyin import DouyinGuest, is_douyin, seed_guest_cookies
from video_ai_studio.services.connectivity import network_policy


def is_douyin_url(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host == "douyin.com" or host.endswith(".douyin.com")


def normalize_video_url(url: str) -> str:
    """Normalize recognized hosts without decoding or rebuilding share-query bytes."""
    parsed = urlsplit(url)
    rednote_hosts = {"rednote.com", "www.rednote.com", "ww.rednote.com"}
    default_port = "443" if parsed.scheme == "https" else "80"
    if (
        parsed.scheme in {"http", "https"}
        and parsed.netloc.lower()
        in rednote_hosts | {f"{host}:{default_port}" for host in rednote_hosts}
        and re.fullmatch(r"/(?:explore|discovery/item)/[0-9a-f]{24}/?", parsed.path)
    ):
        # xsec_token may contain +, %, = or repeated query fields. Keep the query
        # verbatim; parse_qs/urlencode or dropping tracking fields can invalidate it.
        return parsed._replace(scheme="https", netloc="www.xiaohongshu.com").geturl()
    if parsed.hostname not in {"douyin.com", "www.douyin.com"}:
        return url
    selected = parse_qs(parsed.query, keep_blank_values=True).get("modal_id")
    if selected is None:
        return url
    if len(selected) != 1 or not re.fullmatch(r"[0-9]{1,25}", selected[0]):
        raise WorkflowError("douyin.invalid_url")
    return f"https://www.douyin.com/video/{selected[0]}"


def load_douyin_cookies(downloader, filename: Path, cancel: Event) -> None:
    """Read selected Netscape cookies into memory, without browser access or writes."""
    check_cancel(cancel)
    try:
        if str(filename).startswith(("\\\\", "//")) or "://" in str(filename):
            raise ValueError()
        with filename.open("rb") as stream:
            raw = stream.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError()
        lines = raw.decode("utf-8-sig").splitlines()
        if not lines or lines[0] not in {"# Netscape HTTP Cookie File", "# HTTP Cookie File"}:
            raise ValueError()
        cookies = []
        for line in lines[1:]:
            check_cancel(cancel)
            http_only = line.startswith("#HttpOnly_")
            if http_only:
                line = line[len("#HttpOnly_") :]
            elif line.startswith("#") or not line.strip():
                continue
            fields = line.split("\t")
            if len(fields) != 7:
                raise ValueError()
            domain, subdomains, path, secure, expiry, name, value = fields
            domain = domain.lower()
            host = domain.removeprefix(".")
            if host != "douyin.com" and not host.endswith(".douyin.com"):
                continue
            if (
                not re.fullmatch(r"\.?[a-z0-9.-]+", domain)
                or subdomains not in {"TRUE", "FALSE"}
                or (subdomains == "TRUE") != domain.startswith(".")
                or secure not in {"TRUE", "FALSE"}
                or not path.startswith("/")
                or not re.fullmatch(r"[0-9]{0,12}", expiry)
                or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
                or any(
                    ord(char) < 33 or ord(char) > 126 or char in '",;\\'
                    for char in (
                        value[1:-1] if value.startswith('"') and value.endswith('"') else value
                    )
                )
                or any(ord(char) < 32 or ord(char) == 127 for char in name + value + path)
            ):
                raise ValueError()
            expires = int(expiry or 0) or None
            if expires is not None and expires <= time():
                continue
            cookies.append(
                Cookie(
                    0,
                    name,
                    value,
                    None,
                    False,
                    domain,
                    subdomains == "TRUE",
                    domain.startswith("."),
                    path,
                    True,
                    secure == "TRUE",
                    expires,
                    expires is None,
                    None,
                    None,
                    {"HttpOnly": None} if http_only else {},
                )
            )
    except (OSError, UnicodeError, ValueError):
        raise WorkflowError("douyin.invalid_cookies") from None
    if not cookies:
        raise WorkflowError("douyin.empty_cookies")
    check_cancel(cancel)
    for cookie in cookies:
        downloader.cookiejar.set_cookie(cookie)


def site_error(url: str, error: Exception) -> WorkflowError | None:
    message = str(error).lower()
    if is_douyin_url(url) and "fresh cookies" in message:
        return WorkflowError("douyin.cookies_required")
    return None


def guard_requests(downloader, cancel):
    original = downloader.urlopen

    def open_request(request):
        check_cancel(cancel)
        network_policy().require_internet()
        return original(request)

    downloader.urlopen = open_request


class QuietLogger:
    def debug(self, message: str) -> None:
        pass

    def warning(self, message: str) -> None:
        pass

    def error(self, message: str) -> None:
        pass


def ydl_options() -> dict:
    options = {
        "quiet": True,
        "no_warnings": True,
        "logger": QuietLogger(),
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 2,
        "extractor_retries": 1,
    }
    try:
        from deno import find_deno_bin

        options["js_runtimes"] = {"deno": {"path": find_deno_bin()}}
    except (ImportError, RuntimeError, FileNotFoundError):
        pass
    return options


class YtDlpDownloader:
    def __init__(self, douyin_cookie_file: Path | None = None, *, douyin_guest=None):
        # Legacy explicit cookie-file callers remain compatible; the app uses guest mode.
        self.douyin_cookie_file = douyin_cookie_file
        self.douyin_guest = douyin_guest if douyin_guest is not None else DouyinGuest()

    def _prepare(self, downloader, url: str, cancel: Event) -> None:
        guard_requests(downloader, cancel)
        if self.douyin_cookie_file is not None and is_douyin_url(url):
            load_douyin_cookies(downloader, self.douyin_cookie_file, cancel)

    def probe(self, url: str, cancel: Event) -> VideoInfo:
        if not valid_video_url(url):
            return probe_local_video(url, cancel)
        network_policy().require_internet()
        check_cancel(cancel)
        try:
            from yt_dlp import YoutubeDL

            if is_douyin(url) and self.douyin_cookie_file is None:
                data = self.douyin_guest.extract(url, cancel)
                album = data.get("_album")
                return VideoInfo(
                    url,
                    data["title"],
                    data.get("duration"),
                    "Douyin",
                    has_audio=True if album else None,
                    media_kind="album" if album else "video",
                    image_count=len(album["images"]) if album else 0,
                )
            source = normalize_video_url(url)
            with network_policy().operation(cancel), YoutubeDL(ydl_options()) as downloader:
                self._prepare(downloader, source, cancel)
                data = downloader.extract_info(source, download=False)
            check_cancel(cancel)
            if not data or data.get("_type") in {"playlist", "multi_video"} or data.get("is_live"):
                raise WorkflowError("error.single_video")
            return VideoInfo(
                url=url,
                title=str(data.get("title") or data.get("id") or "Video"),
                duration=data.get("duration"),
                site=str(data.get("extractor_key") or ""),
                has_audio=data.get("acodec") != "none" if data.get("acodec") else None,
            )
        except ImportError as exc:
            raise WorkflowError("error.dependencies") from exc
        except WorkflowError:
            raise
        except Exception as exc:
            check_cancel(cancel)
            if error := site_error(url, exc):
                raise error from None
            raise WorkflowError("error.probe", detail=str(exc)) from exc

    def download(
        self, info: VideoInfo, directory: Path, report: Report, cancel: Event, quality: str = "720"
    ) -> Path:
        if info.local_path:
            return copy_video(info, directory, report, cancel)
        network_policy().require_internet()
        from yt_dlp import YoutubeDL

        last_update = 0.0

        def hook(data: dict) -> None:
            nonlocal last_update
            check_cancel(cancel)
            network_policy().require_internet()
            now = monotonic()
            if now - last_update < 0.15 and data.get("status") != "finished":
                return
            last_update = now
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            downloaded = data.get("downloaded_bytes", 0)
            percent = min(99, int(downloaded * 100 / total)) if total else None
            report(Progress("download", percent=percent, message="progress.download"))

        limit = "" if quality == "best" else f"[height<={quality}]"
        # RedNote serves portrait streams (720 x 1280) alongside an original with
        # no dimensions. Prefer a measured short-side match before that original.
        portrait = (
            f"/b[width<={quality}]/b[width>0]"
            if info.site in {"XiaoHongShu", "Douyin"} and quality != "best"
            else ""
        )
        options = ydl_options() | {
            "format": f"bv*{limit}+ba/b{limit}{portrait}/b",
            "outtmpl": str(directory / "source.%(ext)s"),
            "progress_hooks": [hook],
            "overwrites": False,
            "merge_output_format": "mkv",
        }
        if info.site == "Douyin" and quality != "best":
            options["format"] = (
                f"b[height<={quality}][vcodec=h264]/b[width<={quality}][vcodec=h264]/"
                f"b[height<={quality}]/b[width<={quality}]/b[vcodec=h264]/b"
            )
        if portrait:
            # A partial file from an older version may belong to the original
            # representation rather than this portrait stream. Never concatenate them.
            options["continuedl"] = False
        try:
            options["ffmpeg_location"] = ffmpeg_executable()
        except WorkflowError:
            options["format"] = f"b{limit}{portrait}/b"
        try:
            check_cancel(cancel)
            source = normalize_video_url(info.url)
            with network_policy().operation(cancel), YoutubeDL(options) as downloader:
                self._prepare(downloader, source, cancel)
                if is_douyin(info.url) and self.douyin_cookie_file is None:
                    report(Progress("download", message="douyin.guest_loading"))
                    from yt_dlp.utils import DownloadError

                    for attempt in range(2):
                        metadata = self.douyin_guest.extract(
                            info.url, cancel, refresh=bool(attempt)
                        )
                        if metadata.get("_album") is not None:
                            from video_ai_studio.services.album_download import download_album

                            try:
                                return download_album(metadata, directory, quality, report, cancel)
                            except WorkflowError as error:
                                if error.key == "album.asset_failed" and not attempt:
                                    continue
                                raise
                        seed_guest_cookies(downloader, metadata.pop("_guest_cookies", []))
                        try:
                            data = downloader.process_ie_result(metadata, download=True)
                            break
                        except DownloadError:
                            check_cancel(cancel)
                            network_policy().require_internet()
                            if attempt:
                                raise WorkflowError("douyin.guest_unavailable") from None
                else:
                    data = downloader.extract_info(source, download=True)
                check_cancel(cancel)
                candidates = [data.get("filepath"), downloader.prepare_filename(data)]
                candidates.extend(
                    item.get("filepath") for item in data.get("requested_downloads", [])
                )
                candidates.extend(
                    str(path)
                    for path in directory.glob("source.*")
                    if path.suffix not in {".part", ".ytdl"}
                )
                filename = next(
                    (
                        Path(path)
                        for path in candidates
                        if path
                        and Path(path).is_file()
                        and Path(path).suffix not in {".part", ".ytdl"}
                    ),
                    directory / "missing",
                )
            if not filename.is_file() or filename.stat().st_size == 0:
                raise WorkflowError("error.empty_download")
            return filename
        except WorkflowError:
            raise
        except Exception as exc:
            check_cancel(cancel)
            if error := site_error(info.url, exc):
                raise error from None
            raise WorkflowError("error.download", detail=str(exc)) from exc
