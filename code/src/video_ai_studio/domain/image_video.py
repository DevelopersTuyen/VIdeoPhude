"""Image scenes, fixed layers and narration choices; no UI/provider dependencies."""

import math
from dataclasses import asdict, dataclass, field, replace

from video_ai_studio.domain.workflow import AudioOptions, WorkflowError, audio_options


@dataclass(frozen=True)
class ImageRect:
    x: int = 5
    y: int = 5
    width: int = 90
    height: int = 25

    def validate(self):
        if any(type(v) is not int for v in asdict(self).values()) or not (
            0 <= self.x <= 95
            and 0 <= self.y <= 95
            and 5 <= self.width <= 100 - self.x
            and 5 <= self.height <= 100 - self.y
        ):
            raise WorkflowError("image_video.rect_invalid")


@dataclass(frozen=True)
class ImageScene:
    image: str
    original: str = ""
    text: str = ""
    rect: ImageRect | None = None
    duration: float | None = None


@dataclass(frozen=True)
class ImageVideoProject:
    title: str = ""
    background: str = ""
    base: str = ""
    base_rect: ImageRect = field(default_factory=ImageRect)
    scene_rect: ImageRect = field(default_factory=lambda: ImageRect(5, 32, 90, 63))
    scenes: tuple[ImageScene, ...] = ()
    aspect: str = "9:16"
    size: int = 720
    language: str = "vi"
    translate: bool = False
    model: str = ""
    gap: float = 0.25
    intro: float = 0.0
    base_fit: str = "contain"
    text_scope: str = "all"
    audio: AudioOptions = field(default_factory=lambda: AudioOptions(generate_voice=True))

    def validate(self, *, export=False):
        if not isinstance(self.audio, AudioOptions) or any(
            not isinstance(scene, ImageScene) for scene in self.scenes
        ):
            raise WorkflowError("image_video.invalid")
        self.base_rect.validate()
        self.scene_rect.validate()
        if (
            self.aspect not in {"9:16", "16:9", "1:1"}
            or type(self.size) is not int
            or self.size not in {480, 720, 1080}
            or self.language not in {"vi", "en", "zh", "ja", "ko"}
            or type(self.translate) is not bool
            or not isinstance(self.title, str)
            or len(self.title) > 200
            or not isinstance(self.model, str)
            or len(self.model) > 200
            or type(self.gap) not in {int, float}
            or not math.isfinite(self.gap)
            or not 0 <= self.gap <= 5
            or type(self.intro) not in {int, float}
            or not math.isfinite(self.intro)
            or not 0 <= self.intro <= 10
            or self.base_fit not in {"contain", "cover"}
            or self.text_scope not in {"all", "body"}
            or not isinstance(self.scenes, tuple)
            or len(self.scenes) > 100
        ):
            raise WorkflowError("image_video.invalid")
        for path in (self.background, self.base, *(scene.image for scene in self.scenes)):
            if not isinstance(path, str) or "\x00" in path or len(path) > 4096:
                raise WorkflowError("image_video.invalid")
        for scene in self.scenes:
            if scene.duration is not None and (
                type(scene.duration) not in {int, float}
                or not math.isfinite(scene.duration)
                or not 1 <= scene.duration <= 60
            ):
                raise WorkflowError("image_video.invalid")
            if scene.rect is not None:
                if not isinstance(scene.rect, ImageRect):
                    raise WorkflowError("image_video.rect_invalid")
                scene.rect.validate()
            if (
                not isinstance(scene, ImageScene)
                or not scene.image
                or any(
                    not isinstance(s, str) or len(s) > 12000 for s in (scene.original, scene.text)
                )
            ):
                raise WorkflowError("image_video.invalid")
        if export:
            if not self.scenes or any(not scene.text.strip() for scene in self.scenes):
                raise WorkflowError("image_video.text_required")
            self.audio.validate()


def image_project(data):
    if not isinstance(data, dict) or data.get("version") != 1:
        raise WorkflowError("image_video.invalid")
    values = dict(data["project"])
    values["base_rect"] = ImageRect(**values.get("base_rect", {}))
    values["scene_rect"] = ImageRect(
        **values.get("scene_rect", {"x": 5, "y": 32, "width": 90, "height": 63})
    )
    values["scenes"] = tuple(
        ImageScene(
            **(
                dict(item)
                | {"rect": ImageRect(**item["rect"]) if item.get("rect") is not None else None}
            )
        )
        for item in values.get("scenes", ())
    )
    values["audio"] = audio_options(values.get("audio", {}))
    project = ImageVideoProject(**values)
    project.validate()
    return project


def comment_layout(project):
    """Full-frame hero with centred cards whose heights follow their source proportions."""
    return replace(
        project,
        aspect="9:16",
        base_rect=ImageRect(0, 0, 100, 100),
        scene_rect=ImageRect(8, 10, 84, 80),
        base_fit="cover",
        intro=0.5,
        text_scope="body",
        scenes=tuple(replace(scene, rect=None) for scene in project.scenes),
    )


def render_project_data(project):
    """Keep pre-upgrade checkpoint keys when new fields leave rendering unchanged."""
    data = asdict(project)
    for key, default in (("intro", 0), ("base_fit", "contain"), ("text_scope", "all")):
        if data[key] == default:
            data.pop(key)
    for scene in data["scenes"]:
        if scene.get("duration") is None:
            scene.pop("duration", None)
        if scene["rect"] is None:
            scene.pop("rect")
    return data
