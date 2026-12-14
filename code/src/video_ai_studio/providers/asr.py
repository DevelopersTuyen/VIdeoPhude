"""Lazy faster-whisper inference. No model is loaded during application startup."""

import importlib.util
import json
from dataclasses import asdict
from pathlib import Path
from threading import Event, Lock, Thread
from time import monotonic

from video_ai_studio.domain.workflow import Options, Progress, Segment, WorkflowError, check_cancel
from video_ai_studio.providers.acceleration import device_error, validate_requested_device
from video_ai_studio.providers.contracts import Report
from video_ai_studio.services.checkpoints import digest, file_identity
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.config import Settings
from video_ai_studio.storage.jobs import write_json


class _AsrActivity:
    """Report native calls which have not returned, without inventing progress.

    The caller still owns inference and its resource slot until the SDK returns.
    Stopping this monitor never stops/unloads a native model in another thread.
    """

    INTERVAL = 15.0

    def __init__(self, report, cancel, model, settings):
        self._report, self.cancel = report, cancel
        self._lock, self._stop = Lock(), Event()
        self._phase, self._since = "asr.loading_wait", monotonic()
        self._params = {"model": model, "device": settings.device, "compute": settings.compute_type}
        self._thread = Thread(target=self._watch, name="whisper-status", daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self._thread.join()

    def phase(self, key, **params):
        with self._lock:
            self._phase, self._since = key, monotonic()
            self._params.update(params)

    def report(self, event):
        # Worker callbacks may collect/persist events: serialize them with heartbeats.
        with self._lock:
            self._since = monotonic()
            self._report(event)

    def _watch(self):
        while not self._stop.wait(self.INTERVAL):
            with self._lock:
                elapsed = monotonic() - self._since
                if elapsed < self.INTERVAL:
                    continue
                self._report(
                    Progress(
                        "transcribe",
                        message="asr.cancel_pending" if self.cancel.is_set() else self._phase,
                        params={**self._params, "seconds": max(1, round(elapsed))},
                    )
                )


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
        self.runtime_info = None

    def prepare(self) -> None:
        if importlib.util.find_spec("faster_whisper") is None:
            raise WorkflowError("error.dependencies")

    def prepare_device(self, settings, cancel):
        self.prepare()
        validate_requested_device(settings, cancel)

    def transcribe(
        self, video: Path, options: Options, settings: Settings, report: Report, cancel: Event
    ) -> tuple[list[Segment], str]:
        return self._run(video, options, settings, report, cancel)

    def transcribe_with_checkpoint(self, video, options, settings, report, cancel, checkpoint):
        return self._run(video, options, settings, report, cancel, checkpoint)

    def _run(self, video, options, settings, report, cancel, checkpoint=None):
        with _AsrActivity(report, cancel, options.whisper_model, settings) as activity:
            return self._transcribe(video, options, settings, activity, cancel, checkpoint)

    def _transcribe(self, video, options, settings, activity, cancel, checkpoint=None):
        from faster_whisper import WhisperModel

        report = activity.report
        check_cancel(cancel)
        identity = (
            {
                "source": file_identity(video),
                "model": options.whisper_model,
                "language": settings.source_language,
            }
            if checkpoint is not None
            else {}
        )
        signature = digest({"version": 2, **identity}) if checkpoint is not None else ""
        result, offset, language = [], 0.0, ""
        total_duration = None
        if checkpoint is not None:
            try:
                data = json.loads(checkpoint.read_text(encoding="utf8"))
                compatible = data["version"] == 2 and data["fingerprint"] == signature
                if data["version"] == 1:
                    # Legacy checkpoints included hardware, although saved cue timestamps
                    # are usable on either device with the same source/model/language.
                    compatible = any(
                        data["fingerprint"]
                        == digest({"version": 1, **identity, "device": device, "compute": compute})
                        for device in ("cpu", "cuda", "auto")
                        for compute in ("int8", "int8_float16", "float16", "float32", "auto")
                    )
                if not compatible:
                    raise ValueError("Different transcription input")
                result = [Segment(**item) for item in data["segments"]]
                for index, cue in enumerate(result, 1):
                    cue.validate(index)
                    if cue.id != index:
                        raise ValueError("Invalid transcript sequence")
                offset = max((cue.end for cue in result), default=0.0)
                language = data["language"]
                if not isinstance(language, str) or not language:
                    raise ValueError("Missing transcription language")
                total_duration = data.get("duration")
                if data.get("done") is True:
                    if not result:
                        raise WorkflowError("error.no_speech")
                    report(
                        Progress(
                            "transcribe",
                            percent=99,
                            message="checkpoint.asr_resume",
                            params={"seconds": round(offset, 1), "count": len(result)},
                        )
                    )
                    return result, language
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                result, offset, language, total_duration = [], 0.0, "", None

        def save(done=False):
            if checkpoint is not None:
                write_json(
                    checkpoint,
                    {
                        "version": 2,
                        "fingerprint": signature,
                        "language": language,
                        "duration": total_duration,
                        "done": done,
                        "segments": [asdict(cue) for cue in result],
                    },
                )

        if result:
            report(
                Progress(
                    "transcribe",
                    percent=min(99, int(offset * 100 / total_duration)) if total_duration else None,
                    message="checkpoint.asr_resume",
                    params={"seconds": round(offset, 1), "count": len(result)},
                )
            )
        report(Progress("transcribe", message="progress.model"))
        key = (options.whisper_model, settings.device, settings.compute_type)
        if self._model_key != key:
            validate_requested_device(settings, cancel)
            # Release the previous model before allocating its replacement. Otherwise
            # changing a CUDA model can temporarily require memory for both models.
            self._model, self._model_key, self.runtime_info = None, None, None
            check_cancel(cancel)
            try:
                folder = cached_model_path(options.whisper_model)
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
                folder = cached_model_path(options.whisper_model)
            try:
                self._model = WhisperModel(
                    str(folder),
                    device=settings.device,
                    compute_type=settings.compute_type,
                    local_files_only=True,
                )
            except (RuntimeError, OSError, ValueError) as error:
                raise device_error(error, settings.device, settings.compute_type) from error
            self._model_key = key
        model = self._model
        backend = getattr(model, "model", None)
        if isinstance(getattr(backend, "device", None), str):
            self.runtime_info = {
                "model": options.whisper_model,
                "device": backend.device,
                "compute": str(backend.compute_type),
                "requested": settings.device,
            }
            report(Progress("transcribe", message="asr.runtime", params=dict(self.runtime_info)))
            activity.phase("asr.audio_wait", **self.runtime_info)
            if backend.device == "cpu" and options.whisper_model in {"medium", "large-v3"}:
                report(
                    Progress("transcribe", message="asr.cpu_heavy", params=dict(self.runtime_info))
                )
        check_cancel(cancel)
        activity.phase("asr.audio_wait")
        report(Progress("transcribe", message="asr.preparing_audio"))
        audio = str(video)
        if offset:
            from faster_whisper.audio import decode_audio

            audio = decode_audio(str(video), sampling_rate=16000)[round(offset * 16000) :]
            check_cancel(cancel)
            if not len(audio):
                save(True)
                return result, language
        try:
            stream, info = model.transcribe(
                audio,
                language=(language or None)
                if settings.source_language == "auto"
                else settings.source_language,
                vad_filter=True,
            )
        except (RuntimeError, OSError) as error:
            if self.runtime_info and self.runtime_info["device"] == "cuda":
                raise device_error(error, "cuda", self.runtime_info["compute"]) from error
            raise
        check_cancel(cancel)
        language = info.language
        total_duration = offset + info.duration
        activity.phase("asr.segment_wait", count=len(result), position=round(offset, 1))
        report(Progress("transcribe", message="progress.transcribe"))
        iterator = iter(stream)
        while True:
            check_cancel(cancel)
            try:
                item = next(iterator)
            except StopIteration:
                break
            except (RuntimeError, OSError) as error:
                if self.runtime_info and self.runtime_info["device"] == "cuda":
                    raise device_error(error, "cuda", self.runtime_info["compute"]) from error
                raise
            check_cancel(cancel)
            text = item.text.strip()
            if not text or item.end <= item.start:
                continue
            segment = Segment(len(result) + 1, offset + item.start, offset + item.end, text, text)
            segment.validate(len(result) + 1)
            result.append(segment)
            save()
            percent = min(99, int(segment.end * 100 / total_duration)) if total_duration else None
            activity.phase("asr.segment_wait", count=len(result), position=round(segment.end, 1))
            report(
                Progress(
                    "transcribe",
                    percent=percent,
                    message="asr.recognized",
                    params={
                        "count": len(result),
                        "position": round(segment.end, 1),
                        "duration": round(total_duration, 1) if total_duration else "—",
                    },
                )
            )
        check_cancel(cancel)
        save(True)
        if not result:
            raise WorkflowError("error.no_speech")
        return result, language
