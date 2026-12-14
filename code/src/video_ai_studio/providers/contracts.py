"""Minimal interfaces used by the URL processing use case."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from threading import Event
from typing import Protocol

from video_ai_studio.domain.content import ResearchQuery, ResearchResults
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


class ContentModel(Protocol):
    def prepare(self, cancel: Event) -> None: ...
    def ask(self, instruction: str, data: dict, schema: dict, cancel: Event) -> dict: ...


class ResearchProvider(Protocol):
    def search(self, query: ResearchQuery, report: Report, cancel: Event) -> ResearchResults: ...


class PlatformSessionProvider(Protocol):
    def check(self, platform: str, report: Report, cancel: Event) -> str: ...
    def login(self, platform: str, report: Report, cancel: Event) -> str: ...
    def session(self, cancel: Event, *, headless: bool = True) -> AbstractContextManager[int]: ...


class TelegramClient(Protocol):
    def call(
        self, method: str, params: dict | None = None, *, cancel: Event, video: Path | None = None
    ) -> dict | list | bool | None: ...


class ImageReader(Protocol):
    def prepare(self, cancel: Event) -> None: ...
    def read(self, image: Path, cancel: Event, *, scope: str = "all") -> str: ...


class SocialPublisher(Protocol):
    def publish(
        self,
        post,
        media: Path,
        session: dict,
        save: Callable,
        committing: Callable,
        report: Report,
        cancel: Event,
    ) -> str: ...
    def status(self, post, cancel: Event) -> tuple[bool, str]: ...
    def reconcile(self, post, session: dict, cancel: Event) -> str: ...
