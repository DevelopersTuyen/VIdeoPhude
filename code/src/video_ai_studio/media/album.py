"""Frame-exact still clips and a single continuous original music track."""

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable

FPS = 30


def album_size(image, quality):
    if quality not in {"best", "1080", "720", "480"}:
        raise WorkflowError("error.options")
    short = min(min(image.size), 1080 if quality == "best" else int(quality))
    factor = min(short / min(image.size), 2160 / max(image.size))
    return tuple(max(2, round(value * factor / 2) * 2) for value in image.size)


def render_album_image(image, frames, output, cancel, progress=None):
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
        "-an",
        "-frames:v",
        str(frames),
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
        str(output),
    ]
    _run_export(command, output, cancel, on_progress=progress, duration=frames / FPS)


def join_album(folder, names, audio, frames, output, cancel, progress=None):
    listing = folder / "parts.txt"
    # Names are generated internally; never place a remote URL or user title in a concat file.
    listing.write_text("\n".join(f"file '{name}'" for name in names), encoding="ascii")
    command = [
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
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-af",
        "apad",
        "-t",
        f"{frames / FPS:.8f}",
        "-movflags",
        "+faststart",
        str(output),
    ]
    _run_export(command, output, cancel, on_progress=progress, duration=frames / FPS)
