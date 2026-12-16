"""Data shared by the workflow, without UI or provider dependencies."""

import math
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from threading import Event
from urllib.parse import urlsplit

STEPS = ("source", "options", "download", "transcribe", "translate", "subtitles", "complete")
TARGET_LANGUAGES = {
    "vi": "Vietnamese",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese",
}


class WorkflowError(Exception):
    def __init__(self, key: str, **params: object) -> None:
        self.key = key
        self.params = params
        super().__init__(key)


class Cancelled(Exception):
    pass


def check_cancel(cancel: Event) -> None:
    if cancel.is_set():
        raise Cancelled()


def valid_video_url(value: str) -> bool:
    try:
        parsed = urlsplit(value.strip())
        return bool(
            parsed.scheme in {"http", "https"}
            and parsed.hostname
            and parsed.port != 0
            and not parsed.username
            and not parsed.password
            and not any(char.isspace() for char in value.strip())
        )
    except ValueError:
        return False


@dataclass(frozen=True)
class VideoInfo:
    url: str
    title: str
    duration: float | None = None
    site: str = ""
    local_path: str | None = None
    has_audio: bool | None = None
    media_kind: str = "video"
    image_count: int = 0


@dataclass(frozen=True)
class SpeakerVoice:
    id: str
    name: str
    gender: str = "female"
    rate: int = 0
    pitch: int = 0
    pause_ms: int = 120

    def validate(self) -> None:
        if (
            not isinstance(self.id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.id)
            or not isinstance(self.name, str)
            or not self.name.strip()
            or len(self.name) > 80
            or self.gender not in {"male", "female"}
            or type(self.rate) is not int
            or not -50 <= self.rate <= 50
            or type(self.pitch) is not int
            or not -20 <= self.pitch <= 20
            or type(self.pause_ms) is not int
            or not 0 <= self.pause_ms <= 1000
        ):
            raise WorkflowError("error.options")


@dataclass(frozen=True)
class AudioOptions:
    mute_original: bool = False
    original_volume: float = 1.0
    generate_voice: bool = False
    engine: str = "edge"
    gender: str = "female"
    rate: int = 0
    pitch: int = 0
    pause_ms: int = 120
    allow_online: bool = False
    music_path: str = ""
    music_volume: float = 0.18
    music_loop: bool = True
    speakers: tuple[SpeakerVoice, ...] = ()
    voice_id: str = ""

    def for_speaker(self, speaker: str):
        from dataclasses import replace

        if not speaker:
            return self
        profile = next((item for item in self.speakers if item.id == speaker), None)
        if profile is None:
            raise WorkflowError("speakers.unknown")
        return replace(
            self,
            gender=profile.gender,
            rate=profile.rate,
            pitch=profile.pitch,
            pause_ms=profile.pause_ms,
            voice_id=self.voice_id if profile.gender == self.gender else "",
            speakers=(),
        )

    @property
    def changed(self) -> bool:
        return (
            self.mute_original
            or self.original_volume != 1
            or self.generate_voice
            or bool(self.music_path)
        )

    def validate(self) -> None:
        if (
            self.engine not in {"edge", "windows", "piper", "vieneu"}
            or not isinstance(self.voice_id, str)
            or len(self.voice_id) > 200
            or any(ord(char) < 32 for char in self.voice_id)
            or self.gender not in {"female", "male"}
            or type(self.mute_original) is not bool
            or type(self.generate_voice) is not bool
            or type(self.allow_online) is not bool
            or not isinstance(self.original_volume, (float, int))
            or not math.isfinite(self.original_volume)
            or not 0 <= self.original_volume <= 1
            or type(self.rate) is not int
            or not -50 <= self.rate <= 50
            or type(self.pitch) is not int
            or not -20 <= self.pitch <= 20
            or type(self.pause_ms) is not int
            or not 0 <= self.pause_ms <= 1000
            or not isinstance(self.music_path, str)
            or "\x00" in self.music_path
            or type(self.music_loop) is not bool
            or type(self.music_volume) not in {float, int}
            or not math.isfinite(self.music_volume)
            or not 0 <= self.music_volume <= 1
        ):
            raise WorkflowError("error.options")
        if self.generate_voice and self.engine == "edge" and not self.allow_online:
            raise WorkflowError("voice.consent_required")
        if not isinstance(self.speakers, tuple) or len(self.speakers) > 32:
            raise WorkflowError("error.options")
        for profile in self.speakers:
            if not isinstance(profile, SpeakerVoice):
                raise WorkflowError("error.options")
            profile.validate()
        if len({item.id for item in self.speakers}) != len(self.speakers):
            raise WorkflowError("error.options")


def audio_options(data: dict) -> AudioOptions:
    values = dict(data)
    values["speakers"] = tuple(SpeakerVoice(**item) for item in values.get("speakers", ()))
    return AudioOptions(**values)


@dataclass(frozen=True)
class ClipOptions:
    start: float = 0.0
    end: float | None = None
    aspect: str = "original"
    framing: str = "fit"
    position_x: int = 50
    position_y: int = 50
    size: int = 720

    @property
    def changed(self) -> bool:
        return self.start > 0 or self.end is not None or self.aspect != "original"

    def validate(self) -> None:
        if (
            type(self.start) not in {int, float}
            or not math.isfinite(self.start)
            or self.start < 0
            or (
                self.end is not None
                and (
                    type(self.end) not in {int, float}
                    or not math.isfinite(self.end)
                    or self.end <= self.start + 0.05
                )
            )
            or self.aspect not in {"original", "9:16", "1:1", "16:9"}
            or self.framing not in {"fit", "blur", "crop"}
            or type(self.size) is not int
            or self.size not in {480, 720, 1080}
            or any(
                type(value) is not int or not 0 <= value <= 100
                for value in (self.position_x, self.position_y)
            )
        ):
            raise WorkflowError("clip.invalid")


@dataclass(frozen=True)
class SubtitleAppearance:
    width_percent: int = 100
    height_percent: int = 0  # Auto; otherwise a minimum height relative to the source picture.
    background_color: str = "#000000"
    background_opacity: int = 75
    text_color: str = "#FFFFFF"
    font_scale: int = 100
    vertical_position_percent: int = 100  # Overlay: 0 top, 100 bottom within available space.
    auto_cover: bool = False
    cover_search_height_percent: int = 35
    cover_padding_percent: int = 1

    def validate(self) -> None:
        if type(self.auto_cover) is not bool:
            raise WorkflowError("error.options")
        for value, minimum, maximum in (
            (self.width_percent, 10, 100),
            (self.height_percent, 0, 60),
            (self.background_opacity, 0, 100),
            (self.font_scale, 50, 200),
            (self.vertical_position_percent, 0, 100),
            (self.cover_search_height_percent, 10, 100),
            (self.cover_padding_percent, 0, 10),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise WorkflowError("error.options")
        for color in (self.background_color, self.text_color):
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise WorkflowError("error.options")


@dataclass(frozen=True)
class VideoOverlay:
    enabled: bool = False
    text: str = ""
    left_percent: int = 25
    top_percent: int = 91
    width_percent: int = 50
    height_percent: int = 8
    background_color: str = "#FFFFFF"
    background_opacity: int = 100
    text_color: str = "#111111"
    font_scale: int = 100

    def validate(self):
        if type(self.enabled) is not bool or not isinstance(self.text, str) or len(self.text) > 500:
            raise WorkflowError("cover.invalid")
        if any(ord(char) < 32 and char != "\n" for char in self.text):
            raise WorkflowError("cover.invalid")
        for value, minimum, maximum in (
            (self.left_percent, 0, 99),
            (self.top_percent, 0, 99),
            (self.width_percent, 1, 100),
            (self.height_percent, 1, 100),
            (self.background_opacity, 0, 100),
            (self.font_scale, 50, 200),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise WorkflowError("cover.invalid")
        if (
            self.left_percent + self.width_percent > 100
            or self.top_percent + self.height_percent > 100
        ):
            raise WorkflowError("cover.invalid")
        for color in (self.background_color, self.text_color):
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise WorkflowError("cover.invalid")


@dataclass(frozen=True)
class Options:
    mode: str = "translate"
    target_language: str = "vi"
    embed_subtitles: bool = True
    whisper_model: str = "base"
    quality: str = "720"
    ollama_model: str = ""
    subtitle_style: str = "burn"
    audio: AudioOptions = field(default_factory=AudioOptions)
    appearance: SubtitleAppearance = field(default_factory=SubtitleAppearance)
    clip: ClipOptions = field(default_factory=ClipOptions)
    overlay: VideoOverlay = field(default_factory=VideoOverlay)

    def validate(self) -> None:
        if self.mode not in {"download", "transcribe", "translate"}:
            raise WorkflowError("error.options")
        if self.target_language not in TARGET_LANGUAGES:
            raise WorkflowError("error.options")
        if self.whisper_model not in {"tiny", "base", "small", "medium", "large-v3"}:
            raise WorkflowError("error.options")
        if self.quality not in {"best", "1080", "720", "480"}:
            raise WorkflowError("error.options")
        if self.subtitle_style not in {"burn", "overlay", "soft"}:
            raise WorkflowError("error.options")
        if not isinstance(self.audio, AudioOptions):
            raise WorkflowError("error.options")
        self.audio.validate()
        if not isinstance(self.appearance, SubtitleAppearance):
            raise WorkflowError("error.options")
        self.appearance.validate()
        if not isinstance(self.clip, ClipOptions):
            raise WorkflowError("clip.invalid")
        self.clip.validate()
        if not isinstance(self.overlay, VideoOverlay):
            raise WorkflowError("cover.invalid")
        self.overlay.validate()


@dataclass(frozen=True)
class Segment:
    id: int
    start: float
    end: float
    source_text: str
    text: str
    speaker: str = ""

    def validate(self, row: int) -> None:
        if (
            not math.isfinite(self.start)
            or not math.isfinite(self.end)
            or self.start < 0
            or self.end <= self.start
            or round(self.end * 1000) <= round(self.start * 1000)
            or not self.text.strip()
            or not isinstance(self.speaker, str)
            or (self.speaker and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.speaker))
        ):
            raise WorkflowError("error.segment", row=row)


@dataclass(frozen=True)
class Progress:
    stage: str
    state: str = "running"
    percent: int | None = None
    message: str = ""
    params: dict[str, object] = field(default_factory=dict)
    waiting: bool = False


@dataclass
class JobResult:
    info: VideoInfo
    options: Options
    output_dir: Path
    video_path: Path
    segments: list[Segment] = field(default_factory=list)
    source_language: str = ""
    subtitle_path: Path | None = None
    json_path: Path | None = None
    export_path: Path | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    stage: str = "options"
    timings: dict[str, float] = field(default_factory=dict)
    status: str = "running"
    narration_path: Path | None = None
    task_name: str = ""
