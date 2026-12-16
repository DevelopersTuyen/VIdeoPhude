"""Application-owned card layouts for the expanded template library."""

from PIL import Image, ImageChops, ImageDraw, ImageOps

from video_ai_studio.media.image_video import load_image
from video_ai_studio.media.story_cards import draw_text

CATALOG_LAYOUTS = {
    "spotlight": ((0.10, 0.23, 0.80, 0.43), (0.07, 0.07, 0.86, 0.14), (0.10, 0.69, 0.80, 0.13)),
    "catalog": ((0.07, 0.10, 0.86, 0.48), (0.10, 0.61, 0.80, 0.10), (0.10, 0.73, 0.80, 0.11)),
    "offer": ((0, 0.10, 1, 0.50), (0.07, 0.62, 0.86, 0.11), (0.07, 0.75, 0.86, 0.10)),
    "soft": ((0.15, 0.19, 0.70, 0.45), (0.08, 0.05, 0.84, 0.12), (0.10, 0.68, 0.80, 0.15)),
    "bold": ((0.10, 0.29, 0.80, 0.36), (0.08, 0.08, 0.84, 0.17), (0.10, 0.69, 0.80, 0.14)),
    "quote": ((0.08, 0.07, 0.84, 0.40), (0.10, 0.54, 0.80, 0.14), (0.10, 0.71, 0.80, 0.13)),
    "postcard": ((0.09, 0.12, 0.82, 0.44), (0.09, 0.62, 0.82, 0.11), (0.10, 0.75, 0.80, 0.10)),
    "letterbox": ((0, 0.24, 1, 0.40), (0.08, 0.07, 0.84, 0.12), (0.08, 0.68, 0.84, 0.15)),
    "checklist": ((0.56, 0.14, 0.38, 0.56), (0.07, 0.10, 0.42, 0.18), (0.11, 0.37, 0.36, 0.37)),
    "steps": ((0.08, 0.10, 0.84, 0.36), (0.19, 0.52, 0.73, 0.12), (0.19, 0.68, 0.73, 0.14)),
    "board": ((0.55, 0.31, 0.37, 0.40), (0.10, 0.11, 0.78, 0.15), (0.10, 0.41, 0.38, 0.36)),
    "device": ((0.13, 0.20, 0.74, 0.43), (0.08, 0.06, 0.84, 0.12), (0.08, 0.69, 0.84, 0.14)),
    "screen": ((0.10, 0.25, 0.80, 0.39), (0.08, 0.05, 0.84, 0.12), (0.08, 0.69, 0.84, 0.14)),
    "podcast": ((0.23, 0.20, 0.54, 0.36), (0.07, 0.05, 0.86, 0.12), (0.10, 0.68, 0.80, 0.15)),
    "menu": ((0.07, 0.08, 0.86, 0.43), (0.10, 0.56, 0.80, 0.13), (0.10, 0.72, 0.80, 0.12)),
    "energy": ((0.28, 0.10, 0.72, 0.45), (0.07, 0.59, 0.86, 0.12), (0.07, 0.74, 0.86, 0.11)),
    "comic": ((0.08, 0.12, 0.84, 0.43), (0.08, 0.59, 0.84, 0.12), (0.08, 0.74, 0.84, 0.11)),
    "cutout": ((0.15, 0.20, 0.70, 0.40), (0.08, 0.07, 0.84, 0.12), (0.10, 0.69, 0.80, 0.15)),
    "newsrail": ((0.10, 0.07, 0.82, 0.45), (0.10, 0.58, 0.82, 0.13), (0.10, 0.73, 0.82, 0.12)),
}


def render_catalog_layout(project, scene, destination, image_path, template, size):
    width, height = size
    layout, accent = template.layout, project.profile.color
    dark = layout in {
        "spotlight",
        "quote",
        "letterbox",
        "board",
        "device",
        "podcast",
        "energy",
        "newsrail",
    }
    background = {
        "soft": "#fff0f3",
        "postcard": "#eee8db",
        "menu": "#fff4df",
        "cutout": "#fff0db",
        "comic": "#fff3b0",
        "board": "#123a32",
    }.get(layout, "#111827" if dark else "#f8fafc")
    foreground = "#f8fafc" if dark else "#172033"
    canvas = Image.new("RGB", size, background)
    draw = ImageDraw.Draw(canvas)
    photo, title, body = CATALOG_LAYOUTS[layout]
    # Landscape captions occupy a larger fraction of the short frame.
    content_height = height * (0.9 if width > height else 1)

    def xy(box):
        return tuple(
            round(v * (width if i % 2 == 0 else content_height)) for i, v in enumerate(box)
        )

    def rectangle(box, fill=None, *, outline=None, thickness=2, radius=0):
        x, y, w, h = xy(box)
        draw.rounded_rectangle(
            (x, y, x + w, y + h),
            radius=round(radius * min(width, height)),
            fill=fill,
            outline=outline,
            width=max(1, round(thickness * width / 480)),
        )

    def line(points, fill, thickness=3):
        draw.line(
            [(round(x * width), round(y * content_height)) for x, y in points],
            fill=fill,
            width=max(1, round(thickness * width / 480)),
        )

    def polygon(points, fill):
        draw.polygon([(round(x * width), round(y * content_height)) for x, y in points], fill=fill)

    radius, ellipse = 0.025, False
    if layout == "spotlight":
        for r, shade in ((0.48, "#1d2735"), (0.40, "#2c3440"), (0.31, "#38404a")):
            x, y, w, h = xy((0.5 - r, 0.45 - r * 0.58, r * 2, r * 1.16))
            draw.ellipse((x, y, x + w, y + h), fill=shade)
        ellipse = True
        rectangle((0.32, 0.86, 0.36, 0.008), accent)
    elif layout == "catalog":
        rectangle((0.04, 0.07, 0.92, 0.78), "white", outline="#dbe4ee", radius=0.025)
        rectangle((0.07, 0.58, 0.86, 0.008), accent)
        for i in range(3):
            rectangle((0.075 + 0.04 * i, 0.052, 0.024, 0.006), accent)
    elif layout == "offer":
        rectangle((0, 0, 1, 0.065), accent)
        rectangle((0, 0.59, 1, 0.29), accent)
        polygon(((0.74, 0), (1, 0), (1, 0.25)), accent)
        foreground = "white"
        line(((0.04, 0.035), (0.54, 0.035)), accent, 7)
    elif layout == "soft":
        ellipse = True
        for box in ((0.07, 0.17, 0.42, 0.28), (0.58, 0.40, 0.34, 0.23)):
            x, y, w, h = xy(box)
            draw.ellipse((x, y, x + w, y + h), fill="#f1d3dc", outline=accent, width=2)
        line(((0.36, 0.86), (0.64, 0.86)), accent, 2)
    elif layout == "bold":
        rectangle((0.04, 0.05, 0.92, 0.22), accent)
        rectangle((0.07, 0.27, 0.86, 0.40), "#172033")
        # Title and body use different colors below.
        for i in range(3):
            rectangle((0.78 + i * 0.04, 0.87, 0.025, 0.006), accent)
    elif layout == "quote":
        rectangle((0.04, 0.49, 0.016, 0.34), accent)
        draw_text(draw, "“", xy((0.08, 0.48, 0.18, 0.10)), color=accent, large=max(28, width // 7))
    elif layout == "postcard":
        rectangle((0.06, 0.09, 0.90, 0.50), "#c6beb1")
        rectangle((0.05, 0.08, 0.90, 0.50), "white")
        x, y, w, h = xy((0.75, 0.63, 0.15, 0.09))
        draw.ellipse((x, y, x + w, y + h), outline=accent, width=2)
        line(((0.72, 0.66), (0.92, 0.67)), accent, 2)
        # Keep the stamp away from the actual title text.
        title = (0.09, 0.62, 0.59, 0.12)
    elif layout == "letterbox":
        rectangle((0, 0.20, 1, 0.025), accent)
        rectangle((0, 0.65, 1, 0.008), accent)
        for i in range(10):
            rectangle((0.04 + 0.096 * i, 0.88, 0.035, 0.012), "#334155")
        radius = 0
    elif layout == "checklist":
        rectangle((0.53, 0.10, 0.44, 0.64), "#e3f3ec", radius=0.04)
        rectangle((0.06, 0.32, 0.42, 0.012), accent)
        for y in (0.39, 0.52, 0.65):
            rectangle((0.065, y, 0.023, 0.014), accent, radius=0.003)
    elif layout == "steps":
        line(((0.115, 0.56), (0.115, 0.82)), accent, 4)
        x, y, w, h = xy((0.065, 0.50, 0.10, 0.08))
        draw.ellipse((x, y, x + w, y + h), fill=accent)
        number = next((i + 1 for i, s in enumerate(project.scenes) if s.id == scene.id), 1)
        draw_text(
            draw,
            str(number),
            (x + w * 0.28, y + h * 0.12, w * 0.6, h * 0.8),
            color="white",
            large=max(18, width // 20),
        )
    elif layout == "board":
        rectangle((0.04, 0.06, 0.92, 0.80), outline="#b99b6e", thickness=5)
        rectangle((0.08, 0.80, 0.84, 0.008), accent)
        rectangle((0.70, 0.79, 0.14, 0.015), "#faf5e6")
        radius = 0.005
    elif layout == "device":
        rectangle((0.09, 0.17, 0.82, 0.49), "#071016", outline=accent, thickness=2, radius=0.045)
        line(((0.06, 0.70), (0.06, 0.82), (0.17, 0.82)), accent, 3)
        line(((0.83, 0.11), (0.94, 0.11), (0.94, 0.23)), accent, 3)
    elif layout == "screen":
        rectangle((0.07, 0.19, 0.86, 0.48), "#e0e7ff", outline=accent, radius=0.018)
        for i, shade in enumerate(("#ef4444", "#eab308", "#22c55e")):
            x, y, w, h = xy((0.105 + i * 0.045, 0.213, 0.018, 0.012))
            draw.ellipse((x, y, x + w, y + h), fill=shade)
        radius = 0.005
    elif layout == "podcast":
        ellipse = True
        for i in range(23):
            h = 0.012 + ((i * 7) % 11) * 0.004
            rectangle((0.10 + i * 0.035, 0.615 - h / 2, 0.012, h), accent, radius=0.005)
    elif layout == "menu":
        rectangle((0.035, 0.05, 0.93, 0.81), outline=accent, thickness=2)
        for x in (0.055, 0.83):
            line(((x, 0.53), (x + 0.10, 0.53)), accent, 2)
        radius = 0.01
    elif layout == "energy":
        polygon(((0, 0), (0.57, 0), (0.22, 0.56), (0, 0.56)), accent)
        for i in range(3):
            line(((0.04 + 0.07 * i, 0.86), (0.12 + 0.07 * i, 0.82)), accent, 6)
        radius = 0
    elif layout == "comic":
        for x in range(0, width, max(12, width // 30)):
            for y in range(0, round(height * 0.86), max(12, width // 30)):
                draw.ellipse((x, y, x + 2, y + 2), fill="#e9d99b")
        rectangle((0.055, 0.095, 0.89, 0.485), "#172033")
        rectangle((0.06, 0.58, 0.88, 0.14), "white", outline="#172033", thickness=3)
        rectangle((0.06, 0.73, 0.88, 0.13), accent)
        radius = 0
    elif layout == "cutout":
        rectangle((0.08, 0.15, 0.82, 0.48), "#e7b88e", radius=0.07)
        rectangle((0.11, 0.17, 0.82, 0.47), "#f8d9b5", radius=0.07)
        rectangle((0.13, 0.18, 0.76, 0.46), "white", radius=0.06)
        radius = 0.05
        line(((0.12, 0.85), (0.88, 0.85)), accent, 3)
    elif layout == "newsrail":
        rectangle((0.03, 0.07, 0.026, 0.78), accent)
        rectangle((0.10, 0.54, 0.82, 0.012), accent)
        for i in range(3):
            rectangle((0.12 + i * 0.07, 0.875, 0.04, 0.008), accent)

    px, py, pw, ph = xy(photo)
    if ellipse:
        draw.ellipse((px, py, px + pw, py + ph), fill="#dbe4ee")
    else:
        rectangle(photo, "#dbe4ee", radius=radius)
    if image_path:
        with load_image(image_path, maximum=max(size) * 2) as source:
            # Product images stay intact in these layouts; other photos fill their frame.
            contain = layout in {"spotlight", "catalog", "device", "screen"}
            fitted = (
                ImageOps.contain(source, (pw, ph)) if contain else ImageOps.fit(source, (pw, ph))
            )
            layer = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
            layer.paste(fitted, ((pw - fitted.width) // 2, (ph - fitted.height) // 2))
            mask = Image.new("L", (pw, ph))
            painter = ImageDraw.Draw(mask)
            if ellipse:
                painter.ellipse((0, 0, pw - 1, ph - 1), fill=255)
            else:
                painter.rounded_rectangle(
                    (0, 0, pw - 1, ph - 1), radius=round(radius * min(size)), fill=255
                )
            combined = ImageChops.multiply(mask, layer.getchannel("A"))
            canvas.paste(layer, (px, py), combined)
            fitted.close()
            layer.close()
            mask.close()
            combined.close()
    draw_text(
        draw,
        scene.title or project.title,
        xy(title),
        color="white" if layout == "bold" else foreground,
        large=max(26, width // 12),
    )
    draw_text(
        draw,
        scene.visual,
        xy(body),
        color="white" if layout == "comic" else foreground,
        large=max(20, width // 24),
    )
    if project.profile.name:
        draw_text(
            draw,
            project.profile.name,
            (width * 0.07, height * 0.015, width * 0.70, max(26, height * 0.05)),
            color=foreground,
            large=max(18, width // 36),
            small=8,
        )
    if project.profile.logo:
        with load_image(project.profile.logo, maximum=200) as logo:
            mark = ImageOps.contain(logo, (max(20, width // 10), max(20, height // 14)))
            canvas.paste(
                mark, (width - mark.width - round(width * 0.05), round(height * 0.02)), mark
            )
            mark.close()
    canvas.save(destination)
    canvas.close()
