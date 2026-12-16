"""Bounded local image loading, still-frame composition and timed MP4 encoding."""

import warnings
from pathlib import Path

from PIL import Image, ImageOps

from video_ai_studio.domain.workflow import ClipOptions, WorkflowError, check_cancel
from video_ai_studio.media.clips import frame_size
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable

FPS = 30
TIMELINE_VERSION = 2


def load_image(path, *, maximum=None):
    try:
        path = Path(path)
        if not path.is_file() or path.stat().st_size > 50 * 1024 * 1024:
            raise ValueError("Missing image or image over 50 MB")
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as source:
                if source.width * source.height > 40_000_000:
                    raise ValueError("Image over 40 megapixels")
                image = ImageOps.exif_transpose(source).convert("RGBA")
        if maximum:
            image.thumbnail((maximum, maximum), Image.Resampling.LANCZOS)
        return image
    except (
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as error:
        raise WorkflowError("image_video.image_failed", name=path.name) from error


def canvas_size(project):
    return frame_size(ClipOptions(aspect=project.aspect, size=project.size))


def pixel_rect(rect, width, height):
    return (
        round(rect.x * width / 100),
        round(rect.y * height / 100),
        max(1, round(rect.width * width / 100)),
        max(1, round(rect.height * height / 100)),
    )


def compose_frame(project, images, scene=None, *, scene_rect=None):
    width, height = canvas_size(project)
    canvas = Image.new("RGBA", (width, height), "#08121f")
    if project.background:
        canvas.alpha_composite(
            ImageOps.fit(images[project.background], canvas.size, Image.Resampling.LANCZOS)
        )
    for path, rect, fit in (
        (project.base, project.base_rect, project.base_fit),
        (scene, scene_rect or project.scene_rect, "contain"),
    ):
        if not path:
            continue
        x, y, w, h = pixel_rect(rect, width, height)
        layer = (
            ImageOps.fit(images[path], (w, h), Image.Resampling.LANCZOS)
            if fit == "cover"
            else ImageOps.contain(images[path], (w, h), Image.Resampling.LANCZOS)
        )
        canvas.alpha_composite(layer, (x + (w - layer.width) // 2, y + (h - layer.height) // 2))
    return canvas.convert("RGB")


def render_still(image, audio, frames, output, cancel, report=None):
    check_cancel(cancel)
    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-loop",
        "1",
        "-framerate",
        str(FPS),
        "-i",
        str(image),
    ]
    if audio is None:
        command += ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"]
    else:
        command += ["-i", str(audio)]
    command += [
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-t",
        f"{frames / FPS:.6f}",
        "-vf",
        "setsar=1",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-af",
        "apad",
        "-ar",
        "24000",
        "-ac",
        "1",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(output),
    ]
    _run_export(command, output, cancel, on_progress=report, duration=frames / FPS)


def join_stills(directory, entries, output, cancel, report=None):
    listing = directory / "parts.txt"
    listing.write_text(
        "\n".join(f"file '{name}'\nduration {frames / FPS:.6f}" for name, frames in entries),
        encoding="ascii",
    )
    duration = sum(frames for _, frames in entries) / FPS
    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        # Keep the video origin at zero. Otherwise concat offsets it by AAC's
        # negative priming timestamp and CFR caption export duplicates a frame.
        "-copyts",
        "-f",
        "concat",
        "-safe",
        "1",
        "-i",
        str(listing),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-af",
        "aresample=async=1:first_pts=0",
        "-t",
        f"{duration:.6f}",
        "-movflags",
        "+faststart",
        str(output),
    ]
    _run_export(command, output, cancel, on_progress=report, duration=duration)
