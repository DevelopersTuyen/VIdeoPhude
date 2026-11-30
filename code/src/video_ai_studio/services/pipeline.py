"""Automatic processing with checkpoints, timings, and revision-safe subtitle edits."""

from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter, time_ns
from uuid import uuid4

from video_ai_studio.domain.workflow import (
    JobResult,
    Options,
    Progress,
    Segment,
    VideoInfo,
    WorkflowError,
    check_cancel,
)
from video_ai_studio.licensing.manager import default_manager
from video_ai_studio.media.audio import build_narration, export_audio
from video_ai_studio.media.subtitles import (
    burn_subtitles,
    ffmpeg_executable,
    mux_subtitles,
    render_srt,
)
from video_ai_studio.providers.asr import WhisperTranscriber
from video_ai_studio.providers.contracts import Downloader, Report, Transcriber, Translator
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.providers.speech import SpeechSynthesizer
from video_ai_studio.providers.translation import OllamaTranslator
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.job_queue import stage_slot
from video_ai_studio.services.translation import (
    cached_translations,
    fingerprint,
    translate_with_checkpoint,
)
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import load_job, read_segments, write_json, write_manifest


class Pipeline:
    def __init__(
        self,
        root: Path,
        downloader: Downloader | None = None,
        transcriber: Transcriber | None = None,
        translator: Translator | None = None,
        speech: SpeechSynthesizer | None = None,
        authorize=None,
    ) -> None:
        self.root = root
        self.downloader = downloader if downloader is not None else YtDlpDownloader()
        self.transcriber = transcriber if transcriber is not None else WhisperTranscriber()
        self.translator = translator if translator is not None else OllamaTranslator()
        self.speech = speech if speech is not None else SpeechSynthesizer()
        self.authorize = authorize or default_manager().require_access
        self.last_job_dir: Path | None = None

    def run(
        self,
        info: VideoInfo,
        options: Options,
        report: Report,
        cancel: Event,
        resume_dir: Path | None = None,
    ) -> JobResult:
        self.authorize()
        options.validate()
        settings = load_settings(self.root)
        if options.ollama_model:
            settings = replace(settings, ollama_model=options.ollama_model)
        if (
            options.audio.generate_voice
            and options.audio.engine == "edge"
            and options.mode != "download"
        ):
            network_policy().require_internet()
        check_cancel(cancel)
        self.last_job_dir = None
        if options.audio.generate_voice and options.mode == "translate":
            # Detect a missing offline voice before download, ASR or translation work.
            self.speech.voice(options.target_language, options.audio, cancel)
        previous = load_job(resume_dir) if resume_dir else None
        if previous and (previous.info != info or previous.options != options):
            previous = None
        cached_source = (
            previous and previous.video_path.is_file() and previous.video_path.stat().st_size
        )
        if not info.local_path and not cached_source:
            network_policy().require_internet()
        report(Progress("options", message="progress.checking"))
        if info.local_path and info.has_audio is False and options.mode != "download":
            raise WorkflowError("error.no_audio")
        transcript = None
        translated = None
        if previous:
            try:
                transcript = read_segments(previous.output_dir / "transcript.json")
            except (OSError, ValueError, TypeError, WorkflowError):
                pass
            try:
                translated = read_segments(previous.output_dir / "translated.json")
            except (OSError, ValueError, TypeError, WorkflowError):
                pass
        if options.mode != "download":
            if transcript is None:
                self.transcriber.prepare()
            if options.embed_subtitles or options.audio.changed:
                ffmpeg_executable()
        if previous and transcript and translated is None and options.mode == "translate":
            cached = cached_translations(
                previous.output_dir / "translation-progress.json",
                fingerprint(transcript, options.target_language, settings),
                transcript,
            )
            if len(cached) == len(transcript):
                translated = [replace(item, text=cached[item.id]) for item in transcript]
        if options.mode == "translate" and translated is None:
            self.translator.prepare(settings, cancel)
        check_cancel(cancel)
        report(Progress("options", "done", 100, "progress.checking"))
        directory = previous.output_dir if previous else settings.output_dir / uuid4().hex
        directory.mkdir(parents=True, exist_ok=previous is not None)
        result = previous or JobResult(info, options, directory, directory / "source")
        self.last_job_dir = directory

        def execute(stage, message, operation):
            self.authorize()
            result.stage = stage
            write_manifest(result, "running")
            report(Progress(stage, message=message))
            # In the background queue, wait for this stage's shared resource first.
            with stage_slot(stage, cancel, report):
                start = perf_counter()
                value = operation()
            self.authorize()
            check_cancel(cancel)
            result.timings[stage] = round(perf_counter() - start, 3)
            report(Progress(stage, "done", 100, message))
            return value

        try:
            if previous and result.video_path.is_file() and result.video_path.stat().st_size:
                report(Progress("download", "done", 100, "progress.reuse_download"))
            else:
                result.video_path = execute(
                    "download",
                    "progress.copy" if info.local_path else "progress.download",
                    lambda: self.downloader.download(
                        info, directory, report, cancel, options.quality
                    ),
                )
            check_cancel(cancel)
            write_manifest(result, "running")
            if options.mode == "download":
                for stage in ("transcribe", "translate", "subtitles"):
                    report(Progress(stage, "skipped"))
                result.stage = "complete"
                write_manifest(result, "completed")
                return result
            if transcript is not None:
                result.segments = transcript
                report(Progress("transcribe", "done", 100, "progress.reuse_transcript"))
            else:
                result.segments, result.source_language = execute(
                    "transcribe",
                    "progress.transcribe",
                    lambda: self.transcriber.transcribe(
                        result.video_path, options, settings, report, cancel
                    ),
                )
                if not result.segments:
                    raise WorkflowError("error.no_speech")
                write_json(
                    directory / "transcript.json", [asdict(item) for item in result.segments]
                )
            if options.mode == "translate":
                if translated is not None:
                    result.segments = translated
                    report(Progress("translate", "done", 100, "progress.reuse_translation"))
                else:
                    result.segments = execute(
                        "translate",
                        "progress.translate",
                        lambda: translate_with_checkpoint(
                            result.segments,
                            options.target_language,
                            settings,
                            self.translator,
                            directory / "translation-progress.json",
                            report,
                            cancel,
                        ),
                    )
                    write_json(
                        directory / "translated.json", [asdict(item) for item in result.segments]
                    )
            else:
                report(Progress("translate", "skipped"))
            check_cancel(cancel)
            result.stage = "subtitles"
            write_manifest(result, "running")
            report(Progress("subtitles", message="progress.subtitles"))
            start = perf_counter()
            result = self.save_edits(result, result.segments, report, cancel)
            result.timings["subtitles"] = round(perf_counter() - start, 3)
            write_manifest(result, "completed")
            report(Progress("subtitles", "done", 100, "progress.subtitles"))
            return result
        except Exception as exc:
            try:
                write_manifest(
                    result,
                    "cancelled" if cancel.is_set() else "failed",
                    type(exc).__name__,
                    error_details={"key": exc.key, "params": exc.params}
                    if isinstance(exc, WorkflowError)
                    else None,
                )
            except OSError:
                pass
            raise

    def save_edits(
        self, result: JobResult, segments: list[Segment], report: Report, cancel: Event
    ) -> JobResult:
        self.authorize()
        check_cancel(cancel)
        result.options.validate()
        if result.options.audio.generate_voice and result.options.audio.engine == "edge":
            network_policy().require_internet()
        if len({item.id for item in segments}) != len(segments):
            raise WorkflowError("error.options")
        srt = render_srt(segments)
        revisions = result.output_dir / "revisions"
        revisions.mkdir(exist_ok=True)
        revision = revisions / str(time_ns())
        updated = replace(
            result,
            segments=list(segments),
            subtitle_path=revision / "subtitles.srt",
            json_path=revision / "segments.json",
            export_path=None,
            narration_path=None,
            stage="complete",
        )
        with TemporaryDirectory(prefix=".edit-", dir=result.output_dir) as temporary:
            staging = Path(temporary)
            staged_srt = staging / "subtitles.srt"
            staged_srt.write_text(srt, encoding="utf-8")
            write_json(staging / "segments.json", [asdict(item) for item in segments])
            language = (
                result.options.target_language
                if result.options.mode == "translate"
                else result.source_language
            )
            narration = None
            if result.options.audio.generate_voice:
                narration = staging / "narration.wav"
                with stage_slot("narration", cancel, report, "subtitles"):
                    build_narration(
                        result.video_path,
                        segments,
                        language,
                        result.options.audio,
                        self.speech,
                        narration,
                        self.root / "cache" / "speech",
                        report,
                        cancel,
                    )
                updated.narration_path = revision / "narration.wav"
            picture = result.video_path
            # FFmpeg burn/mux/mix saturates the CPU: one job exports at a time.
            with stage_slot("export", cancel, report, "subtitles"):
                if result.options.embed_subtitles:
                    report(Progress("subtitles", message="progress.export"))
                    picture = staging / (
                        "picture.mp4" if result.options.audio.changed else "subtitled.mp4"
                    )
                    if result.options.subtitle_style in {"burn", "overlay"}:
                        burn_subtitles(
                            result.video_path,
                            segments,
                            picture,
                            cancel,
                            result.options.subtitle_style,
                        )
                    else:
                        mux_subtitles(result.video_path, staged_srt, picture, language, cancel)
                    updated.export_path = revision / "subtitled.mp4"
                if result.options.audio.changed:
                    report(Progress("subtitles", message="voice.mixing"))
                    export_audio(
                        picture,
                        narration,
                        staging / "subtitled.mp4",
                        result.options.audio,
                        cancel,
                    )
                    if picture.parent == staging:
                        picture.unlink()
                    updated.export_path = revision / "subtitled.mp4"
            check_cancel(cancel)
            # Rename inside the same job tree; the manifest is committed only after all files exist.
            self.authorize()
            staging.rename(revision)
        write_manifest(updated, "completed")
        return updated
