"""Data shared by the workflow, without UI or provider dependencies."""

import math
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

    @property
    def changed(self) -> bool:
        return self.mute_original or self.original_volume != 1 or self.generate_voice

    def validate(self) -> None:
        if (
            self.engine not in {"edge", "windows"}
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
        ):
            raise WorkflowError("error.options")
        if self.generate_voice and self.engine == "edge" and not self.allow_online:
            raise WorkflowError("voice.consent_required")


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


@dataclass(frozen=True)
class Segment:
    id: int
    start: float
    end: float
    source_text: str
    text: str

    def validate(self, row: int) -> None:
        if (
            not math.isfinite(self.start)
            or not math.isfinite(self.end)
            or self.start < 0
            or self.end <= self.start
            or round(self.end * 1000) <= round(self.start * 1000)
            or not self.text.strip()
        ):
            raise WorkflowError("error.segment", row=row)


@dataclass(frozen=True)
class Progress:
    stage: str
    state: str = "running"
    percent: int | None = None
    message: str = ""
    params: dict[str, object] = field(default_factory=dict)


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
