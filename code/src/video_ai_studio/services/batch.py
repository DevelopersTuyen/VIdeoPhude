"""Prepare a batch without downloading videos or starting AI work."""

import os
from dataclasses import dataclass
from pathlib import Path

from video_ai_studio.domain.workflow import (
    Progress,
    VideoInfo,
    WorkflowError,
    check_cancel,
    valid_video_url,
)

VIDEO_EXTENSIONS = frozenset({".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".flv"})
MAX_BATCH = 200


@dataclass
class BatchItem:
    source: str
    info: VideoInfo | None = None
    error: WorkflowError | None = None


def batch_sources(text, cancel):
    result, seen = [], set()
    for line in text.splitlines():
        check_cancel(cancel)
        value = line.strip().strip('"')
        if not value:
            continue
        path = Path(value).expanduser() if "://" not in value else None
        values = [value]
        if path is not None and path.is_dir():
            values = [
                str(item.resolve())
                for item in sorted(path.iterdir())
                if item.is_file() and item.suffix.lower() in VIDEO_EXTENSIONS
            ]
        for value in values:
            check_cancel(cancel)
            key = (
                value
                if "://" in value
                else os.path.normcase(str(Path(value).expanduser().resolve()))
            )
            if key not in seen:
                seen.add(key)
                result.append(value)
                if len(result) > MAX_BATCH:
                    raise WorkflowError("batch.limit", count=MAX_BATCH)
    if not result:
        raise WorkflowError("batch.empty")
    return result


def prepare_batch(text, downloader, report, cancel):
    sources = batch_sources(text, cancel)
    items = []
    for index, source in enumerate(sources):
        check_cancel(cancel)
        item = BatchItem(source)
        try:
            if "://" in source and not valid_video_url(source):
                raise WorkflowError("error.url")
            item.info = downloader.probe(source, cancel)
            if not isinstance(item.info, VideoInfo):
                raise WorkflowError("batch.source_failed")
        except WorkflowError as error:
            check_cancel(cancel)
            item.error = error
        except Exception:
            check_cancel(cancel)
            item.error = WorkflowError("batch.source_failed")
        items.append(item)
        report(
            Progress(
                "source",
                percent=round((index + 1) * 100 / len(sources)),
                message="batch.checking",
                params={"count": index + 1, "total": len(sources)},
            )
        )
    return items
