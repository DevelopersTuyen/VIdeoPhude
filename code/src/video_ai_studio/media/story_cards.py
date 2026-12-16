"""Local branded scene cards; supplied photos stay local, no generative image service."""

from PIL import Image, ImageDraw, ImageFont, ImageOps

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.media.image_video import load_image
from video_ai_studio.media.video_overlay import overlay_font

PALETTES = {
    "clean": ("#eff6ff", "#0f172a"),
    "bold": ("#fff7d6", "#111827"),
    "warm": ("#fff1e6", "#532e23"),
    "dark": ("#0b1220", "#f1f5f9"),
    "product": ("#f8fafc", "#0f172a"),
}


def text_lines(value, font, width):
    lines, current = [], ""
    for word in value.split():
        proposed = (current + " " + word).strip()
        if font.getlength(proposed) <= width:
            current = proposed
            continue
        if current:
            lines.append(current)
        current = ""
        for char in word:
            if font.getlength(current + char) > width and current:
                lines.append(current)
                current = ""
            current += char
    if current:
        lines.append(current)
    return lines


def draw_text(draw, value, box, *, color, large, small=16):
    if not value.strip():
        return
    x, y, width, height = box
    path = overlay_font(value)[1]
    for size in range(large, small - 1, -2):
        try:
            font = ImageFont.truetype(str(path), size)
        except OSError:
            font = ImageFont.load_default(size=size)
        lines = text_lines(value, font, width)
        step = round(size * 1.4)
        if len(lines) * step <= height:
            for index, line in enumerate(lines):
                draw.text((x, y + index * step), line, fill=color, font=font)
            return
    raise WorkflowError("creation.text_fit")


def render_card(project, scene, destination, image_path=None):
    if project.template != "legacy":
        from video_ai_studio.media.creative_templates import render_template

        return render_template(project, scene, destination, image_path)
    # Render at delivery resolution; do not enlarge an arbitrary personal photo in memory.
    width, height = (
        (project.size, round(project.size * 16 / 9))
        if project.aspect == "9:16"
        else (round(project.size * 16 / 9), project.size)
        if project.aspect == "16:9"
        else (project.size, project.size)
    )
    background, foreground = PALETTES[project.profile.style]
    width += width % 2
    height += height % 2
    canvas = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(canvas)
    margin = max(20, round(width * 0.06))
    draw.rectangle((0, 0, width, max(8, height // 100)), fill=project.profile.color)
    draw_text(
        draw,
        project.profile.name,
        (margin, height * 0.04, width * 0.65, height * 0.07),
        color=project.profile.color,
        large=max(20, width // 30),
    )
    if project.profile.logo:
        with load_image(project.profile.logo, maximum=200) as logo:
            logo = ImageOps.contain(logo, (margin * 2, margin * 2))
            canvas.paste(logo, (width - logo.width - margin, round(height * 0.04)), logo)
            logo.close()
    draw_text(
        draw,
        scene.title or project.title,
        (margin, height * 0.14, width - margin * 2, height * 0.17),
        color=foreground,
        large=max(30, width // 12),
    )
    if image_path:
        with load_image(image_path, maximum=max(width, height)) as photo:
            photo = ImageOps.contain(photo, (width - margin * 2, round(height * 0.34)))
            canvas.paste(photo, ((width - photo.width) // 2, round(height * 0.34)), photo)
            photo.close()
        top, available = height * 0.69, height * 0.12
    else:
        top, available = height * 0.37, height * 0.38
    draw_text(
        draw,
        scene.visual,
        (margin, top, width - margin * 2, available),
        color=foreground,
        large=max(24, width // 22),
    )
    # Bottom 18% stays clear for spoken captions, added from the real audio schedule.
    canvas.save(destination)
    canvas.close()
