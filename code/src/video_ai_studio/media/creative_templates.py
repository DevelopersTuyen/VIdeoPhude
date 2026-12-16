"""Distinct photo layouts and FFmpeg motion; no model or network dependencies."""

from dataclasses import asdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from video_ai_studio.domain.creative_templates import template_by_id
from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.media.image_video import load_image
from video_ai_studio.media.story_cards import draw_text
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable

TEMPLATE_LAYOUT_VERSION = 3


def render_template(project, scene, destination, image_path):
    template = template_by_id(project.template)
    if template is None or template.mode != "images":
        raise WorkflowError("animation.template_mode")
    short, long = project.size, round(project.size * 16 / 9 / 2) * 2
    width, height = {"9:16": (short, long), "16:9": (long, short), "1:1": (short, short)}[
        project.aspect
    ]
    if template.layout not in {"full", "hero", "paper", "split", "headline"}:
        from video_ai_studio.media.catalog_layouts import render_catalog_layout

        return render_catalog_layout(
            project, scene, destination, image_path, template, (width, height)
        )
    margin = round(min(width, height) * 0.06)
    color = project.profile.color
    canvas = Image.new(
        "RGB", (width, height), "#faf5ed" if template.layout == "paper" else "#f8fafc"
    )
    dark = template.layout in {"full", "headline"}
    text_color = "white" if dark else "#172033"
    draw = ImageDraw.Draw(canvas)
    boxes = {
        "full": (0, 0, width, height),
        "hero": (
            margin,
            round(height * 0.25),
            width - margin * 2,
            round(height * (0.38 if width > height else 0.48)),
        ),
        "paper": (
            margin,
            round(height * 0.2),
            width - margin * 2,
            round(height * (0.38 if width > height else 0.48)),
        ),
        "split": (
            round(width * 0.43),
            round(height * 0.12),
            round(width * 0.53),
            round(height * 0.67),
        ),
        "headline": (0, 0, width, round(height * (0.48 if width > height else 0.62))),
    }
    x, y, pw, ph = boxes[template.layout]
    if image_path:
        with load_image(image_path, maximum=max(width, height) * 2) as photo:
            scaled = (
                ImageOps.contain(photo, (pw, ph))
                if template.layout == "hero"
                else ImageOps.fit(photo, (pw, ph))
            )
            canvas.paste(
                scaled, (x + (pw - scaled.width) // 2, y + (ph - scaled.height) // 2), scaled
            )
            scaled.close()
    if template.layout == "full":
        shade = Image.new("RGBA", canvas.size)
        pixels = ImageDraw.Draw(shade)
        for row in range(height):
            # Space for title at top and readable subtitles at bottom.
            alpha = round(165 * max(0, 1 - row / (height * 0.52)))
            alpha = max(alpha, round(125 * max(0, (row / height - 0.60) / 0.40)))
            pixels.line((0, row, width, row), fill=(0, 0, 0, alpha))
        canvas.paste(shade, (0, 0), shade)
        shade.close()
        title_box = (margin, height * 0.12, width - 2 * margin, height * 0.22)
        visual_box = (margin, height * 0.66, width - 2 * margin, height * 0.12)
    elif template.layout == "split":
        title_box = (margin, height * 0.19, width * 0.32, height * 0.32)
        visual_box = (margin, height * 0.55, width * 0.32, height * 0.23)
        draw.rectangle((margin, height * 0.12, margin * 2.8, height * 0.135), fill=color)
    elif template.layout == "headline":
        top = 0.48 if width > height else 0.62
        draw.rectangle((0, height * top, width, height), fill="#101827")
        draw.rectangle((0, height * (top - 0.02), width, height * (top + 0.01)), fill=color)
        title_box = (margin, height * (top + 0.03), width - 2 * margin, height * 0.13)
        visual_box = (
            margin,
            height * (top + 0.17),
            width - 2 * margin,
            height * (0.13 if width > height else 0.07),
        )
    else:
        title_box = (margin, height * 0.09, width - 2 * margin, height * 0.14)
        visual_box = (
            margin,
            height * (0.67 if width > height else 0.73),
            width - 2 * margin,
            height * (0.13 if width > height else 0.10),
        )
        if template.layout == "paper":
            draw.rectangle((x - 3, y - 3, x + pw + 3, y + ph + 3), outline=color, width=3)
        else:
            draw.rounded_rectangle(
                (margin, height * 0.04, margin + width * 0.20, height * 0.055), radius=4, fill=color
            )
    draw_text(
        draw, scene.title or project.title, title_box, color=text_color, large=max(26, width // 12)
    )
    draw_text(draw, scene.visual, visual_box, color=text_color, large=max(20, width // 23))
    if project.profile.name:
        draw_text(
            draw,
            project.profile.name,
            (margin, height * 0.025, width * 0.70, max(26, height * 0.05)),
            color=text_color,
            large=max(18, width // 32),
            small=8,
        )
    if project.profile.logo:
        with load_image(project.profile.logo, maximum=200) as logo:
            sized = ImageOps.contain(logo, (margin * 2, margin * 2))
            canvas.paste(sized, (width - margin - sized.width, round(height * 0.03)), sized)
            sized.close()
    canvas.save(destination)
    canvas.close()


class TemplateSceneRenderer:
    def __init__(self, template):
        self.template = template_by_id(template)
        self.cache_key = {
            "renderer": "builtin-template",
            "template": asdict(self.template),
            "version": TEMPLATE_LAYOUT_VERSION,
        }

    def render(self, image, audio, frames, output, cancel, report=None, *, scene_index=0):
        check_cancel(cancel)
        with Image.open(image) as png:
            width, height = png.size
        seconds = frames / 30
        # Motion is evaluated per frame with exact output dimensions and frame count.
        mode = self.template.camera
        zoom = {
            "zoom": f"1.02+0.025*on/{frames}",
            "pulse": f"1.025+0.018*sin(on*3.14159265/{frames})",
            "pan": "1.055",
            "rise": "1.055",
            "still": "1",
        }[mode]
        position = f"(iw-iw/zoom)*on/{frames}" if mode == "pan" else "iw/2-iw/zoom/2"
        vertical = f"(ih-ih/zoom)*(1-on/{frames})" if mode == "rise" else "ih/2-ih/zoom/2"
        video_filter = (
            f"scale={width * 2}:{height * 2},zoompan=z='{zoom}':x='{position}':"
            f"y='{vertical}':d={frames}:s={width}x{height}:fps=30,"
            f"fade=t=in:d={min(0.2, seconds / 4):.3f}"
        )
        command = [
            ffmpeg_executable(),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(Path(image).resolve()),
        ]
        if audio:
            command += ["-i", str(Path(audio).resolve())]
        else:
            command += ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"]
        command += [
            "-vf",
            video_filter,
            "-frames:v",
            str(frames),
            "-t",
            f"{seconds:.6f}",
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
            "-af",
            "apad",
            "-movflags",
            "+faststart",
            str(output),
        ]
        _run_export(command, output, cancel, on_progress=report, duration=seconds)
