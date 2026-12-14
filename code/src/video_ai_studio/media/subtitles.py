"""Subtitle serialization and cancellable MP4 export."""

import os
import shutil
import subprocess
import textwrap
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, SimpleQueue
from tempfile import TemporaryDirectory
from threading import Event, Thread

from video_ai_studio.domain.workflow import Segment, SubtitleAppearance, WorkflowError, check_cancel
from video_ai_studio.media.probe import media_duration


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


def mux_subtitles(
    video: Path,
    subtitles: Path,
    output: Path,
    language: str,
    cancel: Event,
    on_progress=None,
    copy_video=False,
) -> None:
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
        "copy" if copy_video else "libx264",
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
    _run_export(command, output, cancel, on_progress=on_progress, duration=media_duration(video))


def _run_export(
    command: list[str],
    output: Path,
    cancel: Event,
    cwd: Path | None = None,
    on_progress=None,
    duration: float | None = None,
) -> None:
    last_percent = -1
    samples = SimpleQueue()

    def read_progress(stream):
        try:
            for line in stream:
                if line.startswith("out_time_us="):
                    try:
                        samples.put(int(line.partition("=")[2]))
                    except ValueError:
                        pass
        finally:
            stream.close()

    def publish():
        nonlocal last_percent
        while True:
            try:
                microseconds = samples.get_nowait()
            except Empty:
                return
            if on_progress is None or not duration:
                continue
            percent = max(1, min(99, int(microseconds / 10_000 / duration)))
            if percent > last_percent:
                last_percent = percent
                on_progress(percent)

    if on_progress is not None:
        command = command[:1] + ["-progress", "pipe:1", "-nostats"] + command[1:]
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE if on_progress is not None else subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=flags,
        cwd=cwd,
    ) as process:
        reader = None
        if on_progress is not None:
            # Windows communicate() keeps stdout in its reader thread until EOF.
            # Drain progress separately, then relay callbacks on this worker thread.
            stream = process.stdout
            process.stdout = None
            reader = Thread(target=read_progress, args=(stream,), daemon=True)
            reader.start()
        try:
            while True:
                check_cancel(cancel)
                try:
                    _, errors = process.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    publish()
                    continue
        except BaseException:
            process.terminate()
            try:
                process.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
            raise
        finally:
            if reader is not None:
                reader.join(timeout=3)
        publish()
    check_cancel(cancel)
    if process.returncode or not output.exists() or output.stat().st_size == 0:
        raise WorkflowError("error.export", detail=(errors or "")[-2000:])


@dataclass(frozen=True)
class CaptionGeometry:
    width: int
    height: int
    font_size: int
    margin: int
    left: int
    top: int
    box_width: int
    box_height: int
    lines: tuple[tuple[str, ...], ...]


def caption_geometry(
    segments, width, height, style, appearance=None, minimum_band=0
) -> CaptionGeometry:
    appearance = appearance or SubtitleAppearance()
    appearance.validate()
    if style not in {"burn", "overlay"} or not segments or width < 1 or height < 1:
        raise WorkflowError("error.options")
    canvas_width = ((width + 1) // 2) * 2
    box_width = max(16, round(canvas_width * appearance.width_percent / 100))
    size = max(8, round(max(16, width * 0.029) * appearance.font_scale / 100))
    size = min(size, max(8, round(box_width / 4)))
    margin = max(8, round(size * 0.45))
    line_length = max(1, int(min(box_width * 0.91, box_width - 2 * margin) / (size * 0.62)))
    lines = [
        [part for line in item.text.splitlines() for part in textwrap.wrap(line, line_length)]
        for item in segments
    ]
    band = round(max(2, max(map(len, lines))) * size * 1.4 + 2 * margin)
    band = max(band, minimum_band, round(height * appearance.height_percent / 100))
    if style == "overlay" and band > height:
        raise WorkflowError("appearance.too_tall")
    canvas_height = ((height + (0 if style == "overlay" else band) + 1) // 2) * 2
    top = canvas_height - band
    if style == "overlay":
        top = round(top * appearance.vertical_position_percent / 100)
    return CaptionGeometry(
        canvas_width,
        canvas_height,
        size,
        margin,
        (canvas_width - box_width) // 2,
        top,
        box_width,
        band,
        tuple(tuple(row) for row in lines),
    )


def _ass_color(color):
    return color[5:7] + color[3:5] + color[1:3]


def _caption_layout(
    segments: list[Segment],
    width: int,
    height: int,
    style: str,
    appearance: SubtitleAppearance | None = None,
    minimum_band=0,
    source_boxes=None,
) -> tuple[str, int]:
    appearance = appearance or SubtitleAppearance()
    geometry = caption_geometry(
        segments or [Segment(1, 0, 0.01, "", " ")], width, height, style, appearance, minimum_band
    )
    canvas_width, canvas_height = geometry.width, geometry.height
    size, margin = geometry.font_size, geometry.margin
    left, top, box_width = (
        geometry.left,
        geometry.top,
        geometry.box_width,
    )
    # Move the bottom-aligned text with its box. Retain ASS collision handling
    # for overlapping cues instead of fixing each line with a \pos override.
    margin_v = canvas_height - top - geometry.box_height + margin
    header = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {canvas_width}\nPlayResY: {canvas_height}\n"
        "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Arial,{size},&H00{_ass_color(appearance.text_color)},&H00FFFFFF,&H00202020,&H00000000,"
        f"-1,0,0,0,100,100,0,0,1,2,0,2,{left + margin},{left + margin},{margin_v},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    def clock(value):
        hours, rest = divmod(value, 360000)
        minutes, rest = divmod(rest, 6000)
        whole, fraction = divmod(rest, 100)
        return f"{hours}:{minutes:02}:{whole:02}.{fraction:02}"

    events = []
    for index, (item, wrapped) in enumerate(
        zip(segments, geometry.lines[: len(segments)], strict=True)
    ):
        current = geometry
        adaptive = style == "overlay" and appearance.auto_cover
        if adaptive:
            from video_ai_studio.media.caption_cover import adaptive_geometry

            current = adaptive_geometry(
                item,
                width,
                height,
                appearance,
                source_boxes[index] if source_boxes is not None else None,
            )
            wrapped = current.lines[0]
        left, top, box_width = current.left, current.top, current.box_width
        # Literal punctuation must not turn user text into ASS placement/style commands.
        content = r"\N".join(
            line.replace("\\", "＼").replace("{", "｛").replace("}", "｝") for line in wrapped
        )
        start = round(item.start * 100)
        end = max(start + 1, round(item.end * 100))
        interval = f"{clock(start)},{clock(end)}"
        if appearance.background_opacity:
            # Dim the original lettering only while a cue is active.
            alpha = round(255 * (1 - appearance.background_opacity / 100))
            background = (
                r"{\an7\pos(0,0)\bord0\shad0"
                f"\\1c&H{_ass_color(appearance.background_color)}&\\1a&H{alpha:02X}&"
                r"\3a&HFF&\4a&HFF&\p1}"
                f"m {left} {top} l {left + box_width} {top} {left + box_width} {top + current.box_height} {left} {top + current.box_height}"
            )
            events.append(f"Dialogue: 0,{interval},Default,,0,0,0,,{background}\n")
        if adaptive:
            content = (
                rf"{{\an5\pos({left + box_width / 2:.2f},{top + current.box_height / 2:.2f})}}"
                + content
            )
        events.append(f"Dialogue: 1,{interval},Default,,0,0,0,,{content}\n")
    return header + "".join(events), canvas_height - height


def burn_subtitles(
    video: Path,
    segments: list[Segment],
    output: Path,
    cancel: Event,
    style: str = "burn",
    appearance: SubtitleAppearance | None = None,
    on_progress=None,
    final_size=None,
    clip=None,
    minimum_band=0,
    fps=None,
    overlay=None,
) -> None:
    """Render always-visible captions below the image or over a translucent background."""
    import av

    check_cancel(cancel)
    if style not in {"burn", "overlay"}:
        raise WorkflowError("error.options")
    if segments or not minimum_band:
        render_srt(segments)  # Same validation as editable/SRT output.
    with av.open(str(video)) as media:
        stream = media.streams.video[0]
        width, height = stream.width, stream.height
    input_args = ["-i", str(video.resolve())]
    prefix_filter = ""
    duration = media_duration(video)
    if clip is not None:
        from video_ai_studio.media.clips import clip_range, frame_filter, frame_size

        start, end = clip_range(clip, duration)
        duration = end - start
        input_args = ["-ss", f"{start:.8f}", "-i", str(video.resolve()), "-t", f"{duration:.8f}"]
        width, height = frame_size(clip) or (width // 2 * 2, height // 2 * 2)
        prefix_filter = frame_filter(clip) + ","
    adaptive = style == "overlay" and appearance is not None and appearance.auto_cover
    source_boxes = None
    if adaptive:
        from video_ai_studio.media.caption_cover import detect_cue_boxes

        source_boxes = detect_cue_boxes(
            video,
            segments,
            width,
            height,
            appearance,
            cancel,
            clip,
            (lambda percent: on_progress(max(1, round(percent / 4)))) if on_progress else None,
        )
    captions, band = _caption_layout(
        segments, width, height, style, appearance, minimum_band, source_boxes
    )
    with TemporaryDirectory(prefix=".burn-", dir=output.parent) as temporary:
        folder = Path(temporary)
        (folder / "captions.ass").write_text(captions, encoding="utf-8-sig")
        fonts = folder / "fonts"
        fonts.mkdir(exist_ok=True)
        windows_font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"
        if os.name == "nt" and windows_font.is_file():
            shutil.copyfile(windows_font, fonts / "arial.ttf")
        filters = (
            prefix_filter
            + f"pad=ceil(iw/2)*2:ceil((ih+{band})/2)*2:0:0:black,ass=filename=captions.ass:fontsdir=fonts"
        )
        if overlay is not None and overlay.enabled:
            from video_ai_studio.media.video_overlay import overlay_filter

            filters = (
                prefix_filter
                + overlay_filter(overlay, width, height, duration, folder)
                + ","
                + filters[len(prefix_filter) :]
            )
        if final_size is not None:
            final_width, final_height = final_size
            filters += (
                f",scale={final_width}:{final_height}:force_original_aspect_ratio=decrease:force_divisible_by=2"
                f",pad={final_width}:{final_height}:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
            )
        command = [
            ffmpeg_executable(),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            *input_args,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-vf",
            filters,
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
        if fps is not None:
            command[-1:-1] = ["-r", str(fps)]
        _run_export(
            command,
            output.resolve(),
            cancel,
            cwd=folder,
            on_progress=(lambda percent: on_progress(25 + round(percent * 0.74)))
            if adaptive and on_progress
            else on_progress,
            duration=duration,
        )
