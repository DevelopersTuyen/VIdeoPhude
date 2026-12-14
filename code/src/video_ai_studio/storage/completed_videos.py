"""Read usable completed job videos without loading models or subtitle documents."""

import json
from datetime import UTC, datetime
from pathlib import Path

from video_ai_studio.domain.job_names import job_name
from video_ai_studio.domain.workflow import VideoInfo, check_cancel


def completed_videos(output_dir, cancel):
    root = Path(output_dir).resolve()
    rows = []
    for manifest in root.glob("*/job.json"):
        check_cancel(cancel)
        try:
            directory = manifest.parent.resolve()
            if not directory.is_relative_to(root) or manifest.stat().st_size > 2_000_000:
                continue
            data = json.loads(manifest.read_text(encoding="utf8"))
            if data.get("schema_version") != 1 or data.get("status") != "completed":
                continue
            artifacts = data["artifacts"]
            # A missing declared export must not silently select its unsubtitled source.
            reference = artifacts.get("export") or artifacts.get("video")
            if not isinstance(reference, str) or not reference:
                continue
            video = Path(reference)
            video = (directory / video).resolve() if not video.is_absolute() else video.resolve()
            if (
                not video.is_relative_to(directory)
                or not video.is_file()
                or video.stat().st_size == 0
            ):
                continue
            stamp = data.get("updated_at") or data.get("created_at") or ""
            try:
                parsed = datetime.fromisoformat(stamp)
                parsed = parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
                timestamp = parsed.timestamp()
                date = parsed.astimezone().strftime("%d/%m/%Y %H:%M:%S")
            except (ValueError, TypeError, OSError, OverflowError):
                timestamp, date = 0, ""
            title = data.get("task_name")
            if not isinstance(title, str) or not title.strip():
                try:
                    title = job_name(VideoInfo(**data["source"]), data.get("created_at", stamp))
                except (KeyError, ValueError, TypeError, AttributeError):
                    title = directory.name
            rows.append({"title": title, "date": date, "timestamp": timestamp, "video": video})
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    check_cancel(cancel)
    return sorted(rows, key=lambda row: row["timestamp"], reverse=True)
