"""Assemble editor cuts locally, keeping the downloaded source and old revisions."""

from dataclasses import replace

from video_ai_studio.domain.timeline import validate_parts
from video_ai_studio.domain.workflow import Progress, VideoInfo, WorkflowError, check_cancel
from video_ai_studio.media.clips import render_clip
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable
from video_ai_studio.services.checkpoints import digest, file_digest, file_identity
from video_ai_studio.services.job_queue import stage_slot
from video_ai_studio.storage.jobs import write_json


def timeline_target(result, parts):
    parts = validate_parts(parts)
    if (
        len(parts) == 1
        and parts[0][0] == 0
        and result.info.duration is not None
        and abs(parts[0][1] - result.info.duration) < 0.001
    ):
        return result.video_path
    key = digest({"version": 1, "source": file_identity(result.video_path), "parts": parts})
    return result.output_dir / "edits" / key[:16] / "source.mp4"


def assembled_result(result, parts):
    parts = validate_parts(parts)
    return replace(
        result,
        video_path=timeline_target(result, parts),
        info=replace(result.info, duration=sum(end - start for start, end in parts)),
        options=replace(result.options, clip=replace(result.options.clip, start=0, end=None)),
    )


def edit_matches(committed, intent):
    """Recognize a commit made just before the application was closed."""
    from video_ai_studio.domain.workflow import Segment
    from video_ai_studio.storage.jobs import read_options

    base = replace(committed, options=read_options(intent["options"]))
    if intent.get("timeline") is not None:
        from pathlib import Path

        base = replace(
            base, video_path=Path(intent["base_video"]), info=VideoInfo(**intent["base_info"])
        )
        base = assembled_result(base, intent["timeline"])
    return (
        intent.get("version") == 1
        and intent["base_revision"] != str(committed.json_path)
        and base.options == committed.options
        and base.video_path == committed.video_path
        and [Segment(**cue) for cue in intent["segments"]] == committed.segments
    )


def prepare_timeline(result, parts, report, cancel):
    """Rendered parts are checkpoints; a cancelled assembly never replaces the source."""
    check_cancel(cancel)
    parts = validate_parts(parts, media_duration(result.video_path))
    updated = assembled_result(result, parts)
    target = updated.video_path
    if target == result.video_path:
        return updated
    directory = target.parent
    directory.mkdir(parents=True, exist_ok=True)
    import json

    def valid(path):
        try:
            receipt = json.loads(path.with_suffix(".proof.json").read_text(encoding="utf8"))
            return path.is_file() and receipt == file_identity(path) | {"sha256": file_digest(path)}
        except (OSError, ValueError, TypeError):
            return False

    def mark(path):
        write_json(
            path.with_suffix(".proof.json"), file_identity(path) | {"sha256": file_digest(path)}
        )

    if valid(target):
        return updated
    with stage_slot("export", cancel, report, "subtitles"):
        for index, (start, end) in enumerate(parts):
            check_cancel(cancel)
            part = directory / f"part-{index:03d}.mp4"
            if not valid(part):
                render_clip(
                    result.video_path,
                    replace(result.options.clip, start=start, end=end, aspect="original"),
                    part,
                    cancel,
                    lambda value, index=index: report(
                        Progress(
                            "subtitles",
                            percent=min(19, int(18 * (index + value / 100) / len(parts))),
                            message="edit_video.assembling",
                        )
                    ),
                )
                mark(part)
        listing = directory / "parts.txt"
        listing.write_text(
            "\n".join(
                f"file 'part-{index:03d}.mp4'\nduration {end - start:.6f}"
                for index, (start, end) in enumerate(parts)
            ),
            encoding="ascii",
        )
        temporary = directory / "assembling.mp4"
        _run_export(
            [
                ffmpeg_executable(),
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "concat",
                "-safe",
                "1",
                "-i",
                str(listing),
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-af",
                "aresample=async=1:first_pts=0",
                "-t",
                f"{sum(end - start for start, end in parts):.6f}",
                "-movflags",
                "+faststart",
                str(temporary),
            ],
            temporary,
            cancel,
            duration=sum(end - start for start, end in parts),
        )
        check_cancel(cancel)
        if not temporary.is_file() or media_duration(temporary) <= 0:
            raise WorkflowError("edit_video.assembly_failed")
        temporary.replace(target)
        mark(target)
        write_json(directory / "recipe.json", {"source": str(result.video_path), "parts": parts})
    return updated
