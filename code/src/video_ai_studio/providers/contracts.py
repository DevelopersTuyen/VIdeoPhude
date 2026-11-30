"""Minimal interfaces used by the URL processing use case."""

from collections.abc import Callable
from pathlib import Path
from threading import Event
from typing import Protocol

from video_ai_studio.domain.workflow import Options, Progress, Segment, VideoInfo
from video_ai_studio.storage.config import Settings

Report = Callable[[Progress], None]


class Downloader(Protocol):
    def probe(self, url: str, cancel: Event) -> VideoInfo: ...
    def download(
        self, info: VideoInfo, directory: Path, report: Report, cancel: Event, quality: str = "720"
    ) -> Path: ...


class Transcriber(Protocol):
    def prepare(self) -> None: ...
    def transcribe(
        self, video: Path, options: Options, settings: Settings, report: Report, cancel: Event
    ) -> tuple[list[Segment], str]: ...


class Translator(Protocol):
    def prepare(self, settings: Settings, cancel: Event) -> None: ...
    def translate(
        self,
        segments: list[Segment],
        target: str,
        settings: Settings,
        report: Report,
        cancel: Event,
    ) -> list[Segment]: ...
