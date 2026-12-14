"""Inspect and copy local video without shell commands or lossy conversion."""

from pathlib import Path
from threading import Event

from video_ai_studio.domain.workflow import Progress, VideoInfo, WorkflowError, check_cancel
from video_ai_studio.providers.contracts import Report


def media_duration(path: Path) -> float:
    import av

    with av.open(str(path)) as media:
        if media.duration:
            return media.duration / av.time_base
        stream = media.streams.video[0]
        if stream.duration and stream.time_base:
            return float(stream.duration * stream.time_base)
    raise WorkflowError("voice.duration")


def probe_local_video(source: str, cancel: Event) -> VideoInfo:
    check_cancel(cancel)
    path = Path(source).expanduser().resolve()
    try:
        import av

        if not path.is_file():
            raise WorkflowError("error.file_missing")
        with av.open(str(path)) as container:
            if not container.streams.video:
                raise WorkflowError("error.no_video")
            duration = float(container.duration / av.time_base) if container.duration else None
            has_audio = bool(container.streams.audio)
        check_cancel(cancel)
        return VideoInfo(source, path.name, duration, "", str(path), has_audio)
    except ImportError as exc:
        raise WorkflowError("error.dependencies") from exc
    except WorkflowError:
        raise
    except Exception as exc:
        check_cancel(cancel)
        raise WorkflowError("error.local_video", detail=str(exc)) from exc


def copy_video(info: VideoInfo, directory: Path, report: Report, cancel: Event) -> Path:
    source = Path(info.local_path)
    destination = directory / f"source{source.suffix.lower()}"
    total = source.stat().st_size
    copied = 0
    with source.open("rb") as reader, destination.open("xb") as writer:
        while data := reader.read(1024 * 1024):
            check_cancel(cancel)
            writer.write(data)
            copied += len(data)
            report(
                Progress(
                    "download",
                    percent=min(99, copied * 100 // max(total, 1)),
                    message="progress.copy",
                )
            )
    check_cancel(cancel)
    if not total:
        raise WorkflowError("error.empty_download")
    return destination
