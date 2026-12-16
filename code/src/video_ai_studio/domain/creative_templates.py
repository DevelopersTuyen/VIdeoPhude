"""Application-owned layouts and art direction for automatic creative videos."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CreativeTemplate:
    id: str
    layout: str
    style: str
    color: str
    art: str
    camera: str
    category: str = "story"
    mode: str = "images"
    stage: str = "garden"


TEMPLATE_CATEGORIES = ("sales", "story", "education", "review", "lifestyle", "illustration", "news")


TEMPLATES = (
    CreativeTemplate(
        "cinematic",
        "full",
        "dark",
        "#38bdf8",
        "cinematic realistic photograph, natural lighting, professional composition",
        "zoom",
    ),
    CreativeTemplate(
        "product_hero",
        "hero",
        "product",
        "#0284c7",
        "clean commercial still life photograph, soft studio lighting, minimal background",
        "pan",
        "sales",
    ),
    CreativeTemplate(
        "storybook",
        "paper",
        "warm",
        "#d97706",
        "beautiful storybook illustration, warm colors, detailed hand painted watercolor",
        "zoom",
        "illustration",
    ),
    CreativeTemplate(
        "explainer",
        "split",
        "clean",
        "#059669",
        "clear editorial illustration, precise subject, simple composition, educational visual",
        "pan",
        "education",
    ),
    CreativeTemplate(
        "editorial",
        "headline",
        "dark",
        "#e11d48",
        "documentary photograph, editorial composition, realistic natural scene",
        "zoom",
        "news",
    ),
    CreativeTemplate(
        "product_spotlight",
        "spotlight",
        "dark",
        "#f59e0b",
        "premium product photography, dramatic studio spotlight, refined dark background",
        "pulse",
        "sales",
    ),
    CreativeTemplate(
        "product_catalog",
        "catalog",
        "product",
        "#2563eb",
        "clean product catalog photography, precise product details, neutral studio background",
        "rise",
        "sales",
    ),
    CreativeTemplate(
        "product_offer",
        "offer",
        "bold",
        "#dc2626",
        "vibrant commercial product photography, strong subject, uncluttered bright background",
        "pan",
        "sales",
    ),
    CreativeTemplate(
        "beauty_soft",
        "soft",
        "warm",
        "#be647b",
        "soft beauty editorial photograph, pastel backdrop, diffused daylight, elegant composition",
        "zoom",
        "sales",
    ),
    CreativeTemplate(
        "retail_bold",
        "bold",
        "bold",
        "#7c3aed",
        "bold colorful commercial photograph, clear central subject, modern retail campaign style",
        "rise",
        "sales",
    ),
    CreativeTemplate(
        "quote_portrait",
        "quote",
        "dark",
        "#a78bfa",
        "expressive portrait photograph, quiet cinematic lighting, thoughtful mood",
        "pulse",
        "story",
    ),
    CreativeTemplate(
        "travel_postcard",
        "postcard",
        "warm",
        "#0f766e",
        "travel postcard photograph, natural landscape, warm daylight, authentic detail",
        "pan",
        "story",
    ),
    CreativeTemplate(
        "documentary",
        "letterbox",
        "dark",
        "#eab308",
        "documentary photograph, candid moment, natural light, realistic environment",
        "pan",
        "story",
    ),
    CreativeTemplate(
        "checklist",
        "checklist",
        "clean",
        "#08916c",
        "clear practical illustration, well organized scene, everyday objects, simple composition",
        "still",
        "education",
    ),
    CreativeTemplate(
        "tutorial_steps",
        "steps",
        "clean",
        "#ea580c",
        "instructional photograph, close view of the process, clearly visible tools and actions",
        "rise",
        "education",
    ),
    CreativeTemplate(
        "lecture_board",
        "board",
        "dark",
        "#34d399",
        "simple educational diagram illustration without labels, clearly recognizable subject, clean composition",
        "still",
        "education",
    ),
    CreativeTemplate(
        "tech_review",
        "device",
        "dark",
        "#22d3ee",
        "technology review photograph, detailed device, precise lighting, realistic materials",
        "pan",
        "review",
    ),
    CreativeTemplate(
        "app_showcase",
        "screen",
        "clean",
        "#6366f1",
        "minimal abstract technology illustration, clean geometric shapes, no invented interface text",
        "rise",
        "review",
    ),
    CreativeTemplate(
        "podcast_cover",
        "podcast",
        "dark",
        "#fb7185",
        "podcast editorial portrait photograph, intimate studio lighting, relaxed conversational atmosphere",
        "pulse",
        "review",
    ),
    CreativeTemplate(
        "food_menu",
        "menu",
        "warm",
        "#b45309",
        "delicious food editorial photograph, appetizing natural ingredients, warm side light",
        "zoom",
        "lifestyle",
    ),
    CreativeTemplate(
        "fitness_energy",
        "energy",
        "bold",
        "#65a30d",
        "dynamic fitness photograph, strong composition, authentic training environment, energetic lighting",
        "rise",
        "lifestyle",
    ),
    CreativeTemplate(
        "comic_panel",
        "comic",
        "bold",
        "#e11d48",
        "expressive comic book illustration, bold ink outlines, flat vibrant colors, dynamic composition, no speech bubbles or lettering",
        "pulse",
        "illustration",
    ),
    CreativeTemplate(
        "paper_cut",
        "cutout",
        "warm",
        "#c2410c",
        "layered paper cut illustration, tactile paper texture, soft shadows, warm playful colors",
        "zoom",
        "illustration",
    ),
    CreativeTemplate(
        "social_news",
        "newsrail",
        "dark",
        "#2563eb",
        "editorial news photograph, clear central subject, documentary realism, no logos or banners",
        "pan",
        "news",
    ),
)


ANIMATION_TEMPLATES = (
    CreativeTemplate(
        "cartoon2d_garden",
        "actors",
        "warm",
        "#16a34a",
        "",
        "still",
        "animation2d",
        "animation2d",
        "garden",
    ),
    CreativeTemplate(
        "cartoon2d_classroom",
        "actors",
        "clean",
        "#0284c7",
        "",
        "still",
        "animation2d",
        "animation2d",
        "classroom",
    ),
    CreativeTemplate(
        "cartoon2d_space",
        "actors",
        "dark",
        "#7c3aed",
        "",
        "still",
        "animation2d",
        "animation2d",
        "space",
    ),
    CreativeTemplate(
        "cartoon3d_garden",
        "actors",
        "warm",
        "#16a34a",
        "",
        "still",
        "animation3d",
        "animation3d",
        "garden",
    ),
    CreativeTemplate(
        "cartoon3d_studio",
        "actors",
        "clean",
        "#0ea5e9",
        "",
        "still",
        "animation3d",
        "animation3d",
        "studio",
    ),
    CreativeTemplate(
        "cartoon3d_moon",
        "actors",
        "dark",
        "#7c3aed",
        "",
        "still",
        "animation3d",
        "animation3d",
        "moon",
    ),
)
ALL_TEMPLATES = (*ANIMATION_TEMPLATES, *TEMPLATES)
GALLERY_CATEGORIES = ("animation2d", "animation3d", *TEMPLATE_CATEGORIES)


def template_by_id(identifier):
    return next((template for template in ALL_TEMPLATES if template.id == identifier), None)
