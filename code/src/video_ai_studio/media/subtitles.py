"""Subtitle serialization and cancellable MP4 export."""

import os
import shutil
import subprocess
import textwrap
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from video_ai_studio.domain.workflow import Segment, WorkflowError, check_cancel


def timestamp(seconds: float) -> str:
    milliseconds = round(seconds * 1000)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, fraction = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{fraction:03d}"


def render_srt(segments: list[Segment]) -> str:
    if not segments:
        raise WorkflowError("error.no_speech")
    blocks = []
    for index, item in enumerate(sorted(segments, key=lambda item: item.start), 1):
        item.validate(index)
        # A blank line separates cues in SRT, so keep text within a cue nonempty.
        text = "\n".join(line.strip() for line in item.text.splitlines() if line.strip())
        blocks.append(f"{index}\n{timestamp(item.start)} --> {timestamp(item.end)}\n{text}\n")
    return "\n".join(blocks)


def ffmpeg_executable() -> str:
    executable = shutil.which("ffmpeg")
    if executable:
        return executable
    try:
        from imageio_ffmpeg import get_ffmpeg_exe

        return get_ffmpeg_exe()
    except (ImportError, RuntimeError) as exc:
        raise WorkflowError("error.ffmpeg") from exc


def mux_subtitles(video: Path, subtitles: Path, output: Path, language: str, cancel: Event) -> None:
    check_cancel(cancel)
    language_tag = {"vi": "vie", "en": "eng", "ja": "jpn", "ko": "kor", "zh": "zho"}.get(
        language, "und"
    )
    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video),
        "-i",
        str(subtitles),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-map",
        "1:0",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-c:s",
        "mov_text",
        "-metadata:s:s:0",
        f"language={language_tag}",
        "-disposition:s:0",
        "default",
        "-movflags",
        "+faststart",
        str(output),
    ]
    _run_export(command, output, cancel)


def _run_export(command: list[str], output: Path, cancel: Event, cwd: Path | None = None) -> None:
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with subprocess.Popen(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=flags,
        cwd=cwd,
    ) as process:
        try:
            while True:
                check_cancel(cancel)
                try:
                    _, errors = process.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    continue
        except BaseException:
            process.terminate()
            try:
                process.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
            raise
    check_cancel(cancel)
    if process.returncode or not output.exists() or output.stat().st_size == 0:
        raise WorkflowError("error.export", detail=(errors or "")[-2000:])


def _caption_layout(
    segments: list[Segment], width: int, height: int, style: str
) -> tuple[str, int]:
    size = max(16, round(width * 0.029))
    margin = max(8, round(size * 0.45))
    line_length = max(10, int(width * 0.91 / (size * 0.62)))
    lines = [
        [part for line in item.text.splitlines() for part in textwrap.wrap(line, line_length)]
        for item in segments
    ]
    band = round(max(2, max(map(len, lines))) * size * 1.4 + 2 * margin)
    canvas_height = ((height + (0 if style == "overlay" else band) + 1) // 2) * 2
    canvas_width = ((width + 1) // 2) * 2
    header = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {canvas_width}\nPlayResY: {canvas_height}\n"
        "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Arial,{size},&H00FFFFFF,&H00FFFFFF,&H00202020,&H00000000,"
        f"-1,0,0,0,100,100,0,0,1,2,0,2,{margin},{margin},{margin},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    def clock(value):
        hours, rest = divmod(value, 360000)
        minutes, rest = divmod(rest, 6000)
        whole, fraction = divmod(rest, 100)
        return f"{hours}:{minutes:02}:{whole:02}.{fraction:02}"

    events = []
    for item, wrapped in zip(segments, lines, strict=True):
        # Literal punctuation must not turn user text into ASS placement/style commands.
        content = r"\N".join(
            line.replace("\\", "＼").replace("{", "｛").replace("}", "｝") for line in wrapped
        )
        start = round(item.start * 100)
        end = max(start + 1, round(item.end * 100))
        interval = f"{clock(start)},{clock(end)}"
        if style == "overlay":
            # Dim the original lettering only while a cue is active.
            top = max(0, canvas_height - band)
            background = (
                r"{\an7\pos(0,0)\bord0\shad0\1c&H000000&\1a&H40&\3a&HFF&\4a&HFF&\p1}"
                f"m 0 {top} l {canvas_width} {top} {canvas_width} {canvas_height} 0 {canvas_height}"
            )
            events.append(f"Dialogue: 0,{interval},Default,,0,0,0,,{background}\n")
        events.append(f"Dialogue: 1,{interval},Default,,0,0,0,,{content}\n")
    return header + "".join(events), canvas_height - height


def burn_subtitles(
    video: Path, segments: list[Segment], output: Path, cancel: Event, style: str = "burn"
) -> None:
    """Render always-visible captions below the image or over a translucent background."""
    import av

    check_cancel(cancel)
    if style not in {"burn", "overlay"}:
        raise WorkflowError("error.options")
    render_srt(segments)  # Same validation as editable/SRT output.
    with av.open(str(video)) as media:
        stream = media.streams.video[0]
        width, height = stream.width, stream.height
    captions, band = _caption_layout(segments, width, height, style)
    with TemporaryDirectory(prefix=".burn-", dir=output.parent) as temporary:
        folder = Path(temporary)
        (folder / "captions.ass").write_text(captions, encoding="utf-8-sig")
        fonts = folder / "fonts"
        fonts.mkdir()
        windows_font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"
        if os.name == "nt" and windows_font.is_file():
            shutil.copyfile(windows_font, fonts / "arial.ttf")
        command = [
            ffmpeg_executable(),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(video.resolve()),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-vf",
            f"pad=ceil(iw/2)*2:ceil((ih+{band})/2)*2:0:0:black,ass=filename=captions.ass:fontsdir=fonts",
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
            str(output.resolve()),
        ]
        _run_export(command, output.resolve(), cancel, cwd=folder)
