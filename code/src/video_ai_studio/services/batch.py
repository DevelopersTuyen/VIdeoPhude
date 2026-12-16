"""Prepare a batch without downloading videos or starting AI work."""

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from video_ai_studio.domain.workflow import (
    Progress,
    VideoInfo,
    WorkflowError,
    check_cancel,
    valid_video_url,
)
from video_ai_studio.providers.douyin import is_douyin

VIDEO_EXTENSIONS = frozenset({".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".flv"})
MAX_BATCH = 200
PARALLEL_CHECKS = 4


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
    # Douyin reads pages through one shared guest browser, so those links take turns.
    browser = Lock()

    def check(source):
        check_cancel(cancel)
        item = BatchItem(source)
        try:
            if "://" in source and not valid_video_url(source):
                raise WorkflowError("error.url")
            with browser if is_douyin(source) else nullcontext():
                check_cancel(cancel)
                item.info = downloader.probe(source, cancel)
            if not isinstance(item.info, VideoInfo):
                raise WorkflowError("batch.source_failed")
        except WorkflowError as error:
            check_cancel(cancel)
            item.error = error
        except Exception:
            check_cancel(cancel)
            item.error = WorkflowError("batch.source_failed")
        return item

    with ThreadPoolExecutor(PARALLEL_CHECKS, thread_name_prefix="batch-check") as pool:
        futures = [pool.submit(check, source) for source in sources]
        try:
            for count, future in enumerate(as_completed(futures), 1):
                future.result()
                report(
                    Progress(
                        "source",
                        percent=round(count * 100 / len(sources)),
                        message="batch.checking",
                        params={"count": count, "total": len(sources)},
                    )
                )
        except BaseException:
            for future in futures:
                future.cancel()
            raise
    return [future.result() for future in futures]
