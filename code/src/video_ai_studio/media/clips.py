"""Accurate trim and framing of an export copy, preserving the original timeline."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from video_ai_studio.domain.workflow import ClipOptions, WorkflowError, check_cancel
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable


def clip_range(options: ClipOptions, duration: float) -> tuple[float, float]:
    options.validate()
    end = duration if options.end is None else min(duration, options.end)
    if options.start >= end - 0.05:
        raise WorkflowError("clip.outside")
    return options.start, end


def clip_segments(segments, options: ClipOptions, duration: float):
    start, end = clip_range(options, duration)
    return [
        replace(cue, start=max(cue.start, start) - start, end=min(cue.end, end) - start)
        for cue in segments
        if min(cue.end, end) - max(cue.start, start) >= 0.001
    ]


def frame_size(options: ClipOptions) -> tuple[int, int] | None:
    if options.aspect == "original":
        return None
    short, long = options.size, round(options.size * 16 / 9 / 2) * 2
    return {"9:16": (short, long), "1:1": (short, short), "16:9": (long, short)}[options.aspect]


def frame_filter(options: ClipOptions) -> str:
    size = frame_size(options)
    if size is None:
        return "scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1"
    width, height = size
    if options.framing == "crop":
        return (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height}:(iw-ow)*{options.position_x}/100:(ih-oh)*{options.position_y}/100,setsar=1"
        )
    if options.framing == "blur":
        # Same geometry as "fit"; the empty area shows a blurred copy instead of black bars.
        return (
            "split[bg][fg];"
            f"[bg]scale={width // 8 * 2}:{height // 8 * 2}:force_original_aspect_ratio=increase,"
            f"crop={width // 8 * 2}:{height // 8 * 2},gblur=sigma=8,scale={width}:{height},"
            "eq=brightness=-0.08[back];"
            f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2[front];"
            "[back][front]overlay=(W-w)/2:(H-h)/2,setsar=1"
        )
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
    )


def render_clip(video, options, output, cancel, on_progress=None, fps=None, overlay=None):
    check_cancel(cancel)
    start, end = clip_range(options, media_duration(video))
    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        f"{start:.6f}",
        "-i",
        str(Path(video).resolve()),
        "-t",
        f"{end - start:.6f}",
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-vf",
        frame_filter(options),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(Path(output).resolve()),
    ]
    if fps is not None:
        command[-1:-1] = ["-r", str(fps)]
    if overlay is not None and overlay.enabled:
        import av

        from video_ai_studio.media.video_overlay import overlay_filter

        with av.open(str(video)) as media:
            stream = media.streams.video[0]
            width, height = frame_size(options) or (stream.width // 2 * 2, stream.height // 2 * 2)
        with TemporaryDirectory(prefix=".cover-", dir=output.parent) as temporary:
            folder = Path(temporary)
            index = command.index("-vf") + 1
            command[index] += "," + overlay_filter(overlay, width, height, end - start, folder)
            _run_export(
                command, output, cancel, cwd=folder, on_progress=on_progress, duration=end - start
            )
    else:
        _run_export(command, output, cancel, on_progress=on_progress, duration=end - start)
