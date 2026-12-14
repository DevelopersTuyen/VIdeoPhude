"""Make a bounded MP4 delivery copy; never modify the completed video."""

import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from video_ai_studio.domain.telegram import TELEGRAM_UPLOAD_LIMIT
from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable
from video_ai_studio.storage.jobs import write_json


def prepare_telegram_video(
    source, directory, cancel, *, compress=True, limit=TELEGRAM_UPLOAD_LIMIT, progress=None
):
    import av

    check_cancel(cancel)
    source, directory = Path(source).resolve(), Path(directory).resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise WorkflowError("telegram.result_missing")
    with av.open(str(source)) as media:
        if not media.streams.video:
            raise WorkflowError("error.no_video")
        compatible = (
            source.suffix.lower() == ".mp4"
            and media.streams.video[0].codec_context.name == "h264"
            and all(s.codec_context.name == "aac" for s in media.streams.audio)
        )
    if source.stat().st_size <= limit and (compatible or not compress):
        return source
    if not compress:
        raise WorkflowError("telegram.file_large")
    duration = media_duration(source)
    if not math.isfinite(duration) or duration <= 0:
        raise WorkflowError("voice.duration")
    budget = int(limit * 0.91 * 8 / duration)
    if budget < 48_000:
        raise WorkflowError("telegram.video_too_long")
    audio_rate = 64_000 if budget >= 192_000 else 32_000 if budget >= 96_000 else 24_000
    video_rate = max(24_000, budget - audio_rate)
    edge = 720 if video_rate >= 500_000 else 640 if video_rate >= 250_000 else 480
    directory.mkdir(parents=True, exist_ok=True)
    identity = hashlib.sha256(
        json.dumps(
            [
                str(source),
                source.stat().st_size,
                source.stat().st_mtime_ns,
                limit,
                1,
            ]
        ).encode()
    ).hexdigest()
    target, marker = directory / "telegram.mp4", directory / "telegram.json"
    if target.is_file() and marker.is_file():
        try:
            if (
                json.loads(marker.read_text())["fingerprint"] == identity
                and 0 < target.stat().st_size <= limit
                and abs(media_duration(target) - duration) < max(1, duration * 0.002)
            ):
                return target
        except (OSError, ValueError, KeyError, WorkflowError):
            pass
    with TemporaryDirectory(prefix="encode-", dir=directory) as temporary:
        working = Path(temporary).resolve()
        assert working.is_relative_to(directory)
        base = [
            ffmpeg_executable(),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-vf",
            f"scale=w='min({edge},iw)':h='min({edge},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-threads",
            str(max(1, min(4, (os.cpu_count() or 2) // 2))),
            "-passlogfile",
            str(working / "pass"),
        ]
        for attempt in range(2):
            rate = int(video_rate * (0.78**attempt))
            first, result = working / "first.mp4", working / "delivery.mp4"
            _run_export(
                base + ["-b:v", str(rate), "-pass", "1", "-an", str(first)],
                first,
                cancel,
                duration=duration,
                on_progress=(lambda p: progress(round(p * 0.45))) if progress else None,
            )
            _run_export(
                base
                + [
                    "-b:v",
                    str(rate),
                    "-pass",
                    "2",
                    "-map",
                    "0:a:0?",
                    "-c:a",
                    "aac",
                    "-b:a",
                    str(audio_rate),
                    "-ac",
                    "2",
                    "-movflags",
                    "+faststart",
                    str(result),
                ],
                result,
                cancel,
                duration=duration,
                on_progress=(lambda p: progress(45 + round(p * 0.54))) if progress else None,
            )
            check_cancel(cancel)
            if result.stat().st_size <= limit and abs(media_duration(result) - duration) < max(
                1, duration * 0.002
            ):
                result.replace(target)
                write_json(
                    marker,
                    {
                        "fingerprint": identity,
                        "bytes": target.stat().st_size,
                        "duration": duration,
                        "source_preserved": True,
                    },
                )
                return target
    raise WorkflowError("telegram.file_large")
