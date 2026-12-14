"""One editable rectangle/text layer, shared by video export and derived album images."""

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from video_ai_studio.domain.workflow import WorkflowError


@dataclass(frozen=True)
class OverlayGeometry:
    left: int
    top: int
    width: int
    height: int
    font_size: int
    margin: int
    lines: tuple[str, ...]


def overlay_geometry(overlay, width, height):
    overlay.validate()
    left, top = round(width * overlay.left_percent / 100), round(height * overlay.top_percent / 100)
    box_width = min(width - left, max(1, round(width * overlay.width_percent / 100)))
    box_height = min(height - top, max(1, round(height * overlay.height_percent / 100)))
    size = max(8, round(max(12, width * 0.029) * overlay.font_scale / 100))
    margin = max(2, round(size * 0.3))
    from PIL import ImageFont

    try:
        font = ImageFont.truetype(str(overlay_font(overlay.text)[1]), size)
    except OSError:
        font = ImageFont.load_default(size=size)
    available, wrapped = max(1, box_width - 2 * margin), []
    for paragraph in overlay.text.splitlines():
        line = ""
        for word in re.findall(r"\S+\s*", paragraph):
            if line and font.getlength(line + word.rstrip()) > available:
                wrapped.append(line.rstrip())
                line = ""
            for char in word:
                if not line and char.isspace():
                    continue
                if font.getlength(line + char) > available:
                    if line.strip():
                        wrapped.append(line.rstrip())
                    line = ""
                    if char.isspace():
                        continue
                line += char
        if line.strip() or not paragraph.strip():
            wrapped.append(line.rstrip())
    lines = tuple(wrapped) if overlay.text.strip() else ()
    if lines and (
        len(lines) * size * 1.4 + 2 * margin > box_height
        or box_width <= 2 * margin
        or any(font.getlength(line) > available for line in lines)
    ):
        raise WorkflowError("cover.text_too_large")
    return OverlayGeometry(left, top, box_width, box_height, size, margin, lines)


def overlay_font(text):
    folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    if any(ord(char) >= 0x2E80 for char in text) and (folder / "msyh.ttc").is_file():
        return "Microsoft YaHei", folder / "msyh.ttc"
    return "Arial", folder / "arial.ttf"


def overlay_image(image, overlay):
    from PIL import Image, ImageDraw, ImageFont

    if not overlay.enabled:
        return image.convert("RGB")
    geometry = overlay_geometry(overlay, image.width, image.height)
    canvas = image.convert("RGBA")
    layer = Image.new("RGBA", canvas.size)
    draw = ImageDraw.Draw(layer)
    color = overlay.background_color
    rgb = tuple(int(color[index : index + 2], 16) for index in (1, 3, 5))
    draw.rectangle(
        (
            geometry.left,
            geometry.top,
            geometry.left + geometry.width - 1,
            geometry.top + geometry.height - 1,
        ),
        fill=(*rgb, round(255 * overlay.background_opacity / 100)),
    )
    _, font_path = overlay_font(overlay.text)
    try:
        font = ImageFont.truetype(str(font_path), geometry.font_size)
    except OSError:
        font = ImageFont.load_default(size=geometry.font_size)
    if geometry.lines:
        content = "\n".join(geometry.lines)
        spacing = round(geometry.font_size * 0.4)
        bounds = draw.multiline_textbbox((0, 0), content, font=font, spacing=spacing)
        x = geometry.left + (geometry.width - bounds[2] + bounds[0]) / 2 - bounds[0]
        y = geometry.top + (geometry.height - bounds[3] + bounds[1]) / 2 - bounds[1]
        draw.multiline_text(
            (x, y), content, font=font, fill=overlay.text_color, align="center", spacing=spacing
        )
    return Image.alpha_composite(canvas, layer).convert("RGB")


def overlay_filter(overlay, width, height, duration, folder):
    if overlay is None or not overlay.enabled:
        return ""
    geometry = overlay_geometry(overlay, width, height)
    font_name, font_path = overlay_font(overlay.text)
    fonts = folder / "fonts"
    fonts.mkdir(exist_ok=True)
    if font_path.is_file():
        shutil.copyfile(font_path, fonts / font_path.name)

    def color(value):
        return value[5:7] + value[3:5] + value[1:3]

    centiseconds = max(1, round(duration * 100))
    hours, rest = divmod(centiseconds, 360000)
    minutes, rest = divmod(rest, 6000)
    seconds, fraction = divmod(rest, 100)
    end = f"{hours}:{minutes:02d}:{seconds:02d}.{fraction:02d}"
    header = (
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\nWrapStyle: 2\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
        f"Style: Default,{font_name},{geometry.font_size},&H00{color(overlay.text_color)},&HFF000000,1,0,0,5,0,0,0\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    x, y, w, h = geometry.left, geometry.top, geometry.width, geometry.height
    alpha = round(255 * (1 - overlay.background_opacity / 100))
    background = (
        r"{\an7\pos(0,0)\bord0\shad0"
        + f"\\1c&H{color(overlay.background_color)}&\\1a&H{alpha:02X}&"
        + r"\p1}"
        + f"m {x} {y} l {x + w} {y} {x + w} {y + h} {x} {y + h}"
    )
    events = f"Dialogue: 0,0:00:00.00,{end},Default,,0,0,0,,{background}\n"
    if geometry.lines:
        content = r"\N".join(
            line.replace("\\", "＼").replace("{", "｛").replace("}", "｝")
            for line in geometry.lines
        )
        position = rf"{{\an5\pos({x + w / 2:.2f},{y + h / 2:.2f})}}"
        events += f"Dialogue: 1,0:00:00.00,{end},Default,,0,0,0,,{position}{content}\n"
    (folder / "overlay.ass").write_text(header + events, encoding="utf-8-sig")
    return "ass=filename=overlay.ass:fontsdir=fonts"
