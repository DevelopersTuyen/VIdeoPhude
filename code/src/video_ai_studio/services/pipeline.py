"""Automatic processing with checkpoints, timings, and revision-safe subtitle edits."""

from contextlib import nullcontext
from dataclasses import asdict, replace
from pathlib import Path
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
from video_ai_studio.media.audio import build_narration, export_audio, validate_music
from video_ai_studio.media.clips import clip_segments, frame_size, render_clip
from video_ai_studio.media.probe import media_duration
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
from video_ai_studio.services.content import transcript_text
from video_ai_studio.services.export_checkpoint import long_export, render_checkpointed
from video_ai_studio.services.export_workspace import ExportWorkspace
from video_ai_studio.services.job_queue import stage_slot
from video_ai_studio.services.progress import StepTracker
from video_ai_studio.services.translation import (
    cached_translations,
    fingerprint,
    translate_with_checkpoint,
)
from video_ai_studio.services.translation_speech import TranslationSpeech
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
        self.speech = speech if speech is not None else SpeechSynthesizer(root)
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
        options_started = perf_counter()
        self.authorize()
        options.validate()
        if options.audio.music_path and options.mode != "download":
            validate_music(options.audio.music_path, cancel)
        settings = load_settings(self.root)
        if options.ollama_model:
            settings = replace(settings, ollama_model=options.ollama_model)
        check_cancel(cancel)
        self.last_job_dir = None
        if options.audio.generate_voice and options.mode == "translate":
            # Detect a missing offline voice before download, ASR or translation work.
            self.speech.voice(options.target_language, options.audio, cancel)
        previous = load_job(resume_dir) if resume_dir else None
        if previous:
            previous_info = previous.info
            if previous_info.media_kind == info.media_kind == "album":
                # The public page duration is approximate; completed albums store decoded duration.
                previous_info = replace(previous_info, duration=info.duration)
            if previous_info != info or previous.options != options:
                previous = None
        if (
            options.audio.generate_voice
            and options.audio.engine == "edge"
            and options.mode != "download"
            and previous is None
        ):
            network_policy().require_internet()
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
                prepare_device = getattr(self.transcriber, "prepare_device", None)
                if prepare_device is not None:
                    prepare_device(settings, cancel)
                else:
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
        result.timings["options"] = round(perf_counter() - options_started, 3)
        self.last_job_dir = directory

        def execute(stage, message, operation, *, reserve=True):
            self.authorize()
            result.stage = stage
            write_manifest(result, "running")
            report(Progress(stage, message=message))
            # In the background queue, wait for this stage's shared resource first.
            with stage_slot(stage, cancel, report) if reserve else nullcontext():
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
            if result.info.media_kind == "album":
                result.info = replace(result.info, duration=media_duration(result.video_path))
            write_manifest(result, "running")
            if options.mode == "download":
                for stage in ("transcribe", "translate", "subtitles"):
                    report(Progress(stage, "skipped"))
                result.stage = "complete"
                if options.clip.changed or options.overlay.enabled:
                    result = self.save_edits(result, [], report, cancel)
                write_manifest(result, "completed")
                return result
            if transcript is not None:
                result.segments = transcript
                report(Progress("transcribe", "done", 100, "progress.reuse_transcript"))
            else:
                result.segments, result.source_language = execute(
                    "transcribe",
                    "progress.transcribe",
                    lambda: (
                        self.transcriber.transcribe_with_checkpoint(
                            result.video_path,
                            options,
                            settings,
                            report,
                            cancel,
                            directory / "transcript-progress.json",
                        )
                        if hasattr(self.transcriber, "transcribe_with_checkpoint")
                        else self.transcriber.transcribe(
                            result.video_path, options, settings, report, cancel
                        )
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
                        lambda: self._translate(result, settings, report, cancel),
                        reserve=False,
                    )
            else:
                report(Progress("translate", "skipped"))
            check_cancel(cancel)
            result.stage = "subtitles"
            write_manifest(result, "running")
            report(Progress("subtitles", message="progress.subtitles"))
            result = self.save_edits(result, result.segments, report, cancel)
            write_manifest(result, "completed")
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

    def _translate(self, result, settings, report, cancel):
        options = result.options
        path = result.output_dir / "translation-progress.json"

        def translate(progress, on_batch=None):
            # Waiting for the speech cache must not keep Ollama reserved for this job.
            with stage_slot("translate", cancel, progress):
                return translate_with_checkpoint(
                    result.segments,
                    options.target_language,
                    settings,
                    self.translator,
                    path,
                    progress,
                    cancel,
                    on_batch=on_batch,
                )

        if options.audio.generate_voice:
            export_segments = (
                clip_segments(result.segments, options.clip, media_duration(result.video_path))
                if options.clip.changed
                else result.segments
            )
            with TranslationSpeech(
                export_segments,
                options.target_language,
                options.audio,
                self.speech,
                self.root / "cache" / "speech",
                report,
                cancel,
            ) as voices:
                segments = translate(voices.relay, voices.add)
                write_json(
                    result.output_dir / "translated.json", [asdict(item) for item in segments]
                )
                voices.finish()
        else:
            segments = translate(report)
            write_json(result.output_dir / "translated.json", [asdict(item) for item in segments])
        return segments

    def save_edits(
        self, result: JobResult, segments: list[Segment], report: Report, cancel: Event
    ) -> JobResult:
        emit = report
        tracker = StepTracker()

        def report(event):
            tracker.observe(event)
            if event.percent is not None:
                event = replace(event, percent=tracker.steps[event.stage].percent)
            emit(event)

        report(Progress("subtitles", message="progress.saving"))
        self.authorize()
        check_cancel(cancel)
        result.options.validate()
        if result.options.mode == "download":
            updated = self._save_download_clip(result, report, cancel)
            updated.timings["subtitles"] = round(
                tracker.steps["subtitles"].elapsed(tracker.clock()), 3
            )
            write_manifest(updated, "completed")
            return updated
        if result.options.audio.music_path:
            validate_music(result.options.audio.music_path, cancel)
        if len({item.id for item in segments}) != len(segments):
            raise WorkflowError("error.options")
        export_segments = (
            clip_segments(segments, result.options.clip, media_duration(result.video_path))
            if result.options.clip.changed
            else segments
        )
        srt = render_srt(export_segments)
        revisions = result.output_dir / "revisions"
        revisions.mkdir(exist_ok=True)
        revision = revisions / f"{time_ns()}-{uuid4().hex[:8]}"
        updated = replace(
            result,
            segments=list(segments),
            subtitle_path=revision / "subtitles.srt",
            json_path=revision / "segments.json",
            export_path=None,
            narration_path=None,
            stage="complete",
            timings=dict(result.timings),
        )
        with ExportWorkspace(result, segments) as workspace:
            staging = workspace.path
            staged_srt = staging / "subtitles.srt"
            staged_srt.write_text(srt, encoding="utf-8")
            write_json(staging / "segments.json", [asdict(item) for item in segments])
            (staging / "transcript.txt").write_text(
                transcript_text(export_segments), encoding="utf8"
            )
            report(Progress("subtitles", percent=5))
            if long_export(result):
                render_checkpointed(
                    result,
                    segments,
                    workspace,
                    self.speech,
                    self.root / "cache" / "speech",
                    report,
                    cancel,
                )
                updated.export_path = revision / "subtitled.mp4"
                if result.options.audio.generate_voice:
                    updated.narration_path = revision / "narration.wav"
            else:
                self._render_short(
                    result, export_segments, updated, revision, workspace, report, cancel
                )
            self._export_album_images(result, workspace, cancel, report)
            check_cancel(cancel)
            # Rename inside the same job tree; the manifest is committed only after all files exist.
            self.authorize()
            workspace.commit(revision)
        updated.timings["subtitles"] = round(tracker.steps["subtitles"].elapsed(tracker.clock()), 3)
        write_manifest(updated, "completed")
        workspace.cleanup()
        report(Progress("subtitles", "done", 100, "progress.subtitles"))
        return updated

    def _render_short(self, result, export_segments, updated, revision, workspace, report, cancel):
        staging = workspace.path
        staged_srt = staging / "subtitles.srt"
        if workspace.valid("subtitled.mp4"):
            updated.export_path = revision / "subtitled.mp4"
            if result.options.audio.generate_voice and workspace.valid("narration.wav"):
                updated.narration_path = revision / "narration.wav"
            report(Progress("subtitles", percent=99, message="checkpoint.export_ready"))
            return
        count = sum(
            (
                result.options.audio.generate_voice,
                result.options.embed_subtitles,
                result.options.audio.changed,
                result.options.clip.changed or result.options.overlay.enabled,
            )
        )
        completed = 0

        def phase_report(event):
            if event.percent is None:
                report(event)
                return
            value = event.percent / 100
            percent = 5 + int(94 * (completed + value) / max(1, count))
            report(replace(event, percent=min(99, percent)))

        def phase_percent(percent):
            phase_report(Progress("subtitles", percent=percent))

        language = (
            result.options.target_language
            if result.options.mode == "translate"
            else result.source_language
        )
        source = result.video_path
        if result.options.clip.changed or result.options.overlay.enabled:
            source = staging / "clipped.mp4"
            report(Progress("subtitles", message="clip.rendering"))
            with stage_slot("export", cancel, phase_report, "subtitles"):
                if not workspace.valid("clipped.mp4"):
                    render_clip(
                        result.video_path,
                        result.options.clip,
                        source,
                        cancel,
                        phase_percent,
                        **(
                            {"overlay": result.options.overlay}
                            if result.options.overlay.enabled
                            else {}
                        ),
                    )
                    workspace.mark("clipped.mp4")
            completed += 1
            phase_percent(0)
            if not result.options.embed_subtitles and not result.options.audio.changed:
                source.rename(staging / "subtitled.mp4")
                workspace.mark("subtitled.mp4")
                source = staging / "subtitled.mp4"
                updated.export_path = revision / "subtitled.mp4"
        narration = None
        if result.options.audio.generate_voice:
            narration = staging / "narration.wav"
            with stage_slot("narration", cancel, phase_report, "subtitles"):
                if not workspace.valid("narration.wav"):
                    build_narration(
                        source,
                        export_segments,
                        language,
                        result.options.audio,
                        self.speech,
                        narration,
                        self.root / "cache" / "speech",
                        phase_report,
                        cancel,
                    )
                    workspace.mark("narration.wav")
                    workspace.mark("voice-alignment.json")
                else:
                    report(Progress("subtitles", message="checkpoint.voice_ready"))
            updated.narration_path = revision / "narration.wav"
            completed += 1
            phase_percent(0)
        picture = source
        # FFmpeg burn/mux/mix saturates the CPU: one job exports at a time.
        with stage_slot("export", cancel, phase_report, "subtitles"):
            if result.options.embed_subtitles:
                report(Progress("subtitles", message="progress.export"))
                picture = staging / (
                    "picture.mp4" if result.options.audio.changed else "subtitled.mp4"
                )
                if workspace.valid(picture.name):
                    report(Progress("subtitles", message="checkpoint.picture_ready"))
                elif result.options.subtitle_style in {"burn", "overlay"}:
                    burn_subtitles(
                        source,
                        export_segments,
                        picture,
                        cancel,
                        result.options.subtitle_style,
                        result.options.appearance,
                        on_progress=phase_percent,
                        **(
                            {"final_size": frame_size(result.options.clip)}
                            if result.options.clip.aspect != "original"
                            else {}
                        ),
                    )
                else:
                    mux_subtitles(
                        source,
                        staged_srt,
                        picture,
                        language,
                        cancel,
                        on_progress=phase_percent,
                    )
                workspace.mark(picture.name)
                updated.export_path = revision / "subtitled.mp4"
                completed += 1
                phase_percent(0)
            if result.options.audio.changed:
                report(Progress("subtitles", message="voice.mixing"))
                export_audio(
                    picture,
                    narration,
                    staging / "subtitled.mp4",
                    result.options.audio,
                    cancel,
                    on_progress=phase_percent,
                )
                workspace.mark("subtitled.mp4")
                updated.export_path = revision / "subtitled.mp4"
                completed += 1
                phase_percent(0)

    def _save_download_clip(self, result, report, cancel):
        updated = replace(result, export_path=None, stage="complete", timings=dict(result.timings))
        if result.options.clip.changed or result.options.overlay.enabled:
            revisions = result.output_dir / "revisions"
            revisions.mkdir(exist_ok=True)
            revision = revisions / f"{time_ns()}-{uuid4().hex[:8]}"
            with ExportWorkspace(result, []) as workspace:
                if long_export(result):
                    render_checkpointed(
                        result,
                        [],
                        workspace,
                        self.speech,
                        self.root / "cache" / "speech",
                        report,
                        cancel,
                    )
                elif not workspace.valid("subtitled.mp4"):
                    with stage_slot("export", cancel, report, "subtitles"):
                        render_clip(
                            result.video_path,
                            result.options.clip,
                            workspace.artifact("subtitled.mp4"),
                            cancel,
                            lambda value: report(
                                Progress(
                                    "subtitles", percent=min(99, value), message="clip.rendering"
                                )
                            ),
                            **(
                                {"overlay": result.options.overlay}
                                if result.options.overlay.enabled
                                else {}
                            ),
                        )
                    workspace.mark("subtitled.mp4")
                self._export_album_images(result, workspace, cancel, report)
                check_cancel(cancel)
                self.authorize()
                workspace.commit(revision)
            updated.export_path = revision / "subtitled.mp4"
        write_manifest(updated, "completed")
        if result.options.clip.changed or result.options.overlay.enabled:
            workspace.cleanup()
        report(Progress("subtitles", "done", 100, "clip.rendering"))
        return updated

    @staticmethod
    def _export_album_images(result, workspace, cancel, report):
        if result.info.media_kind == "album" and result.options.overlay.enabled:
            from video_ai_studio.services.album_overlay import export_album_images

            export_album_images(result, workspace, cancel, report)
