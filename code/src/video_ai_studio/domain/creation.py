"""Reviewed creative scripts and reusable channel profiles; no UI or model SDK."""

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, field, replace
from uuid import uuid4

from video_ai_studio.domain.animation import ActorAction, validate_actions
from video_ai_studio.domain.content import VideoReference, video_url
from video_ai_studio.domain.creative_templates import template_by_id
from video_ai_studio.domain.series import SeriesProfile, series_profile
from video_ai_studio.domain.workflow import AudioOptions, WorkflowError, audio_options

STYLES = ("clean", "bold", "warm", "dark", "product")


def signature(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def bounded(value, maximum, *, required=False):
    if not isinstance(value, str) or len(value) > maximum or "\x00" in value:
        raise WorkflowError("creation.invalid")
    if required and not value.strip():
        raise WorkflowError("creation.invalid")
    return value


@dataclass(frozen=True)
class ChannelProfile:
    name: str = ""
    style: str = "clean"
    color: str = "#0284c7"
    logo: str = ""
    cta: str = ""
    language: str = "vi"
    audio: AudioOptions = field(
        default_factory=lambda: AudioOptions(generate_voice=True, engine="windows")
    )
    motion: str = "still"

    def validate(self):
        if (
            not isinstance(self.language, str)
            or self.language not in {"vi", "en", "zh"}
            or not isinstance(self.audio, AudioOptions)
            or not isinstance(self.motion, str)
            or self.motion not in {"still", "pan_zoom", "slide", "float", "template"}
        ):
            raise WorkflowError("creation.invalid")
        for value, maximum in ((self.name, 80), (self.logo, 4096), (self.cta, 200)):
            bounded(value, maximum)
        if (
            not isinstance(self.style, str)
            or self.style not in STYLES
            or not isinstance(self.color, str)
            or not re.fullmatch(r"#[0-9a-fA-F]{6}", self.color)
        ):
            raise WorkflowError("creation.invalid")

    def visual_data(self):
        return {"name": self.name, "style": self.style, "color": self.color, "logo": self.logo}


@dataclass(frozen=True)
class CreativeScene:
    id: str = field(default_factory=lambda: uuid4().hex)
    title: str = ""
    narration: str = ""
    visual: str = ""
    image: str = ""
    image_prompt: str = ""
    image_seed: int = 42
    image_origin: str = ""
    image_fingerprint: str = ""
    duration: float | None = None
    actions: tuple[ActorAction, ...] = ()

    def validate(self, *, complete=False):
        validate_actions(self.actions)
        if not isinstance(self.id, str) or not re.fullmatch(r"[a-f0-9]{32}", self.id):
            raise WorkflowError("creation.invalid")
        for value, maximum in (
            (self.title, 100),
            (self.narration, 700),
            (self.visual, 300),
            (self.image, 4096),
            (self.image_prompt, 2000),
            (self.image_fingerprint, 64),
        ):
            bounded(value, maximum)
        if (
            type(self.image_seed) is not int
            or not 0 <= self.image_seed < 2**31
            or not isinstance(self.image_origin, str)
            or self.image_origin not in {"", "user", "generated"}
        ):
            raise WorkflowError("creation.invalid")
        if complete and not self.narration.strip():
            raise WorkflowError("creation.script_required")
        if self.duration is not None and (
            type(self.duration) not in {int, float}
            or not math.isfinite(self.duration)
            or not 1 <= self.duration <= 60
        ):
            raise WorkflowError("art.duration_invalid")


@dataclass(frozen=True)
class CreativeProject:
    id: str = field(default_factory=lambda: uuid4().hex)
    title: str = ""
    brief: str = ""
    facts: str = ""
    language: str = "vi"
    seconds: int = 45
    aspect: str = "9:16"
    size: int = 720
    profile: ChannelProfile = field(default_factory=ChannelProfile)
    scenes: tuple[CreativeScene, ...] = ()
    source: dict = field(default_factory=dict)
    caption: str = ""
    hashtags: str = ""
    audio: AudioOptions = field(
        default_factory=lambda: AudioOptions(generate_voice=True, engine="windows")
    )
    approved_hash: str = ""
    generated_model: str = ""
    generated_at: str = ""
    template: str = "legacy"
    mode: str = "images"
    series: SeriesProfile | None = None
    episode_number: int = 0

    def validate(self, *, complete=False):
        if self.series is not None:
            if not isinstance(self.series, SeriesProfile):
                raise WorkflowError("series.invalid")
            self.series.validate()
        if (
            type(self.episode_number) is not int
            or not 0 <= self.episode_number <= 99999
            or (self.series is not None and self.episode_number == 0)
            or (self.series is None and self.episode_number != 0)
        ):
            raise WorkflowError("series.invalid")
        if not isinstance(self.id, str) or not re.fullmatch(r"[a-f0-9]{32}", self.id):
            raise WorkflowError("creation.invalid")
        for value, maximum in (
            (self.title, 200),
            (self.brief, 2000),
            (self.facts, 6000),
            (self.caption, 2500),
            (self.hashtags, 500),
            (self.generated_model, 200),
            (self.generated_at, 80),
        ):
            bounded(value, maximum)
        if (
            not isinstance(self.language, str)
            or self.language not in {"vi", "en", "zh"}
            or not isinstance(self.aspect, str)
            or self.aspect not in {"9:16", "16:9", "1:1"}
            or type(self.size) is not int
            or self.size not in {480, 720, 1080}
            or type(self.seconds) is not int
            or not 15 <= self.seconds <= 180
            or not isinstance(self.scenes, tuple)
            or len(self.scenes) > 20
            or not isinstance(self.profile, ChannelProfile)
            or not isinstance(self.audio, AudioOptions)
            or not isinstance(self.source, dict)
            or not isinstance(self.template, str)
            or not isinstance(self.mode, str)
            or self.mode not in {"images", "animation2d", "animation3d"}
            or (self.template != "legacy" and template_by_id(self.template) is None)
        ):
            raise WorkflowError("creation.invalid")
        self.profile.validate()
        if self.mode != "images" and self.aspect != "9:16":
            raise WorkflowError("animation.portrait")
        if (
            self.mode == "images"
            and self.profile.motion == "template"
            and self.template == "legacy"
        ):
            raise WorkflowError("art.template_required")
        if complete:
            self.audio.validate()
        if self.source:
            if set(self.source) - {"platform", "title", "url", "snippet", "retrieved_at"}:
                raise WorkflowError("creation.invalid")
            if not video_url(self.source.get("url", ""), self.source.get("platform", "")):
                raise WorkflowError("creation.invalid")
            for value in self.source.values():
                bounded(value, 2000)
        for scene in self.scenes:
            if not isinstance(scene, CreativeScene):
                raise WorkflowError("creation.invalid")
            scene.validate(complete=complete)
        if len({s.id for s in self.scenes}) != len(self.scenes):
            raise WorkflowError("creation.invalid")
        if complete and (not self.scenes or not self.title.strip()):
            raise WorkflowError("creation.script_required")
        selected = template_by_id(self.template)
        if selected and selected.mode != "images" and selected.mode != self.mode:
            raise WorkflowError("animation.template_mode")
        if complete and self.mode != "images" and any(not s.actions for s in self.scenes):
            raise WorkflowError("animation.actions_required")
        if (
            complete
            and self.mode == "images"
            and self.template != "legacy"
            and any(not s.image for s in self.scenes)
        ):
            raise WorkflowError("art.images_required")
        if not isinstance(self.approved_hash, str) or (
            self.approved_hash and not re.fullmatch(r"[a-f0-9]{64}", self.approved_hash)
        ):
            raise WorkflowError("creation.invalid")

    def script_hash(self):
        data = asdict(self)
        payload = {
            k: data[k]
            for k in (
                "title",
                "brief",
                "facts",
                "language",
                "scenes",
                "source",
                "caption",
                "hashtags",
                "mode",
            )
        }
        if self.series is not None:
            payload["series_snapshot"] = {
                "series": data["series"],
                "episode_number": self.episode_number,
            }
        return signature(payload)

    @property
    def approved(self):
        return bool(self.scenes) and self.approved_hash == self.script_hash()

    def approve(self):
        self.validate()
        if (
            not self.title.strip()
            or not self.scenes
            or any(not scene.narration.strip() for scene in self.scenes)
        ):
            raise WorkflowError("creation.script_required")
        return replace(self, approved_hash=self.script_hash())


def source_reference(item: VideoReference):
    return {
        "platform": item.platform,
        "url": item.url,
        "title": item.title[:2000],
        "snippet": item.snippet[:2000],
        "retrieved_at": item.retrieved_at,
    }


def channel_profile(data):
    values = dict(data)
    if "audio" in values:
        values["audio"] = audio_options(values["audio"])
    profile = ChannelProfile(**values)
    profile.validate()
    return profile


def creative_project(data):
    try:
        if not isinstance(data, dict) or data.get("kind") != "creative-v1":
            raise ValueError("Not a creative project")
        values = dict(data["project"])
        values["profile"] = channel_profile(values.get("profile", {}))
        values["audio"] = audio_options(values.get("audio", {}))
        if values.get("series") is not None:
            values["series"] = series_profile(values["series"])
        values["scenes"] = tuple(
            CreativeScene(
                **{**scene, "actions": tuple(ActorAction(**a) for a in scene.get("actions", ()))}
            )
            for scene in values.get("scenes", ())
        )
        project = CreativeProject(**values)
        project.validate()
        return project
    except (TypeError, KeyError, ValueError, AttributeError) as error:
        raise WorkflowError("creation.invalid") from error
