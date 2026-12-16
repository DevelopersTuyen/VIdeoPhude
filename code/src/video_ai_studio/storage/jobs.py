"""Atomic job metadata writes; no API credentials are persisted."""

import json
import os
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from time import sleep
from uuid import uuid4

from video_ai_studio.domain.job_names import job_name
from video_ai_studio.domain.workflow import (
    ClipOptions,
    JobResult,
    Options,
    Segment,
    SubtitleAppearance,
    VideoInfo,
    VideoOverlay,
    WorkflowError,
    audio_options,
)


def write_json(path: Path, data: object) -> None:
    # Do not repeat a long hash filename: Windows can exceed MAX_PATH before opening it.
    temporary = path.with_name(f".write-{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(6):
            try:
                temporary.replace(path)
                break
            except PermissionError as error:
                # A Windows reader/virus scanner can briefly hold the destination
                # without FILE_SHARE_DELETE. Retry only the atomic rename, never
                # the processing operation or a Telegram upload.
                if (
                    os.name != "nt"
                    or getattr(error, "winerror", None) not in {5, 32, 33}
                    or attempt == 5
                ):
                    raise
                sleep(0.02 * (attempt + 1))
    finally:
        temporary.unlink(missing_ok=True)


def write_manifest(
    result: JobResult,
    status: str,
    error: str = "",
    error_details: dict | None = None,
    *,
    manifest_name: str = "job.json",
) -> None:
    result.status = status
    if not result.task_name:
        result.task_name = job_name(result.info, result.created_at)
    write_json(
        result.output_dir / manifest_name,
        {
            "schema_version": 1,
            "job_id": result.output_dir.name,
            "updated_at": datetime.now(UTC).isoformat(),
            "created_at": result.created_at,
            "task_name": result.task_name,
            "status": status,
            "stage": result.stage,
            "timings": result.timings,
            "source": asdict(result.info),
            "options": asdict(result.options),
            "source_language": result.source_language,
            "artifacts": {
                "video": str(result.video_path),
                "subtitles": str(result.subtitle_path) if result.subtitle_path else None,
                "segments": str(result.json_path) if result.json_path else None,
                "export": str(result.export_path) if result.export_path else None,
                "narration": str(result.narration_path) if result.narration_path else None,
            },
            "error": error,
            "error_details": error_details,
        },
    )


def read_segments(path: Path) -> list[Segment]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Missing subtitle segments")
    segments = [Segment(**item) for item in data]
    for row, item in enumerate(segments, 1):
        item.validate(row)
    if len({item.id for item in segments}) != len(segments):
        raise ValueError("Duplicate subtitle identifiers")
    return segments


def read_options(data: dict) -> Options:
    values = {"subtitle_style": "soft"} | data
    values["audio"] = audio_options(values.get("audio", {}))
    values["appearance"] = SubtitleAppearance(**values.get("appearance", {}))
    values["clip"] = ClipOptions(**values.get("clip", {}))
    values["overlay"] = VideoOverlay(**values.get("overlay", {}))
    options = Options(**values)
    options.validate()
    return options


def load_job(directory: Path, *, manifest_name: str = "job.json") -> JobResult:
    directory = directory.resolve()
    try:
        data = json.loads((directory / manifest_name).read_text(encoding="utf-8"))
        if data["schema_version"] != 1:
            raise ValueError("Unsupported job format")

        def artifact(key: str) -> Path | None:
            value = data["artifacts"].get(key)
            if not value:
                return None
            path = Path(value)
            path = (directory / path).resolve() if not path.is_absolute() else path.resolve()
            if not path.is_relative_to(directory):
                raise ValueError("Artifact is outside its job directory")
            return path

        video = artifact("video")
        if video is None:
            raise ValueError("Missing video reference")
        # Older manifests describe switchable tracks; preserve their export behavior.
        options = read_options(data["options"])
        json_path = artifact("segments")
        result = JobResult(
            VideoInfo(**data["source"]),
            options,
            directory,
            video,
            segments=read_segments(json_path) if json_path and json_path.is_file() else [],
            source_language=data.get("source_language", ""),
            subtitle_path=artifact("subtitles"),
            json_path=json_path,
            export_path=artifact("export"),
            created_at=data.get("created_at", data.get("updated_at", "")),
            stage=data.get("stage", "complete"),
            timings=data.get("timings", {}),
            status=data["status"],
            narration_path=artifact("narration"),
            task_name=data.get("task_name", ""),
        )
        if not result.task_name:
            result.task_name = job_name(result.info, result.created_at)
        if result.status == "completed" and not video.is_file():
            raise ValueError("Downloaded video has been moved or deleted")
        return result
    except (OSError, ValueError, KeyError, TypeError, WorkflowError) as exc:
        raise WorkflowError("error.job", detail=str(exc)) from exc


def list_jobs(output_dir: Path) -> list[dict]:
    jobs = []
    for path in output_dir.glob("*/job.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            jobs.append(
                {
                    "directory": path.parent,
                    "title": data.get("task_name")
                    or job_name(
                        VideoInfo(**data["source"]),
                        data.get("created_at", data.get("updated_at", "")),
                    ),
                    "status": data["status"],
                    "updated_at": data.get("updated_at", ""),
                }
            )
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(jobs, key=lambda item: item["updated_at"], reverse=True)
