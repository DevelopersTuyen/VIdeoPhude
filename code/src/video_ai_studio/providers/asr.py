"""Lazy faster-whisper inference. No model is loaded during application startup."""

import importlib.util
from pathlib import Path
from threading import Event

from video_ai_studio.domain.workflow import Options, Progress, Segment, WorkflowError, check_cancel
from video_ai_studio.providers.contracts import Report
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.config import Settings


def cached_model_path(name):
    from faster_whisper.utils import download_model

    folder = Path(download_model(name, local_files_only=True))
    if not all(
        (folder / item).is_file() for item in ("model.bin", "config.json", "tokenizer.json")
    ):
        raise ValueError("Incomplete local Whisper model")
    return folder


class WhisperTranscriber:
    def __init__(self) -> None:
        self._model = None
        self._model_key = None

    def prepare(self) -> None:
        if importlib.util.find_spec("faster_whisper") is None:
            raise WorkflowError("error.dependencies")

    def transcribe(
        self, video: Path, options: Options, settings: Settings, report: Report, cancel: Event
    ) -> tuple[list[Segment], str]:
        from faster_whisper import WhisperModel

        check_cancel(cancel)
        report(Progress("transcribe", message="progress.model"))
        key = (options.whisper_model, settings.device, settings.compute_type)
        if self._model_key != key:

            def load():
                return WhisperModel(
                    str(cached_model_path(options.whisper_model)),
                    device=settings.device,
                    compute_type=settings.compute_type,
                    local_files_only=True,
                )

            try:
                self._model = load()
            except (OSError, ValueError) as exc:
                if not network_policy().internet_allowed:
                    raise WorkflowError(
                        "network.model_missing", model=options.whisper_model
                    ) from exc
                from video_ai_studio.providers.model_manager import manage_whisper

                manage_whisper(
                    options.whisper_model,
                    True,
                    lambda event: report(
                        Progress("transcribe", message=event["key"], params=event.get("params", {}))
                    ),
                    cancel,
                )
                check_cancel(cancel)
                self._model = load()
            self._model_key = key
        model = self._model
        check_cancel(cancel)
        report(Progress("transcribe", message="progress.transcribe"))
        stream, info = model.transcribe(
            str(video),
            language=None if settings.source_language == "auto" else settings.source_language,
            vad_filter=True,
        )
        result = []
        for item in stream:
            check_cancel(cancel)
            text = item.text.strip()
            if not text or item.end <= item.start:
                continue
            segment = Segment(len(result) + 1, item.start, item.end, text, text)
            segment.validate(len(result) + 1)
            result.append(segment)
            percent = min(99, int(item.end * 100 / info.duration)) if info.duration else None
            report(Progress("transcribe", percent=percent, message="progress.transcribe"))
        check_cancel(cancel)
        if not result:
            raise WorkflowError("error.no_speech")
        return result, info.language
