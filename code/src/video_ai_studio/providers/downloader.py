"""yt-dlp metadata and single-video downloads."""

from pathlib import Path
from threading import Event
from time import monotonic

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
from video_ai_studio.services.connectivity import network_policy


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
    def probe(self, url: str, cancel: Event) -> VideoInfo:
        if not valid_video_url(url):
            return probe_local_video(url, cancel)
        network_policy().require_internet()
        check_cancel(cancel)
        try:
            from yt_dlp import YoutubeDL

            with network_policy().operation(cancel), YoutubeDL(ydl_options()) as downloader:
                guard_requests(downloader, cancel)
                data = downloader.extract_info(url, download=False)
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
        options = ydl_options() | {
            "format": f"bv*{limit}+ba/b{limit}/b",
            "outtmpl": str(directory / "source.%(ext)s"),
            "progress_hooks": [hook],
            "overwrites": False,
            "merge_output_format": "mkv",
        }
        try:
            options["ffmpeg_location"] = ffmpeg_executable()
        except WorkflowError:
            options["format"] = f"b{limit}/b"
        try:
            check_cancel(cancel)
            with network_policy().operation(cancel), YoutubeDL(options) as downloader:
                guard_requests(downloader, cancel)
                data = downloader.extract_info(info.url, download=True)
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
            raise WorkflowError("error.download", detail=str(exc)) from exc
