"""OCR/review and resumable local still-image narration; images follow actual PCM length."""

import json
import math
import shutil
import wave
from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter, time_ns
from uuid import uuid4

from video_ai_studio.domain.image_video import ImageVideoProject, render_project_data
from video_ai_studio.domain.workflow import (
    JobResult,
    Options,
    Progress,
    Segment,
    VideoInfo,
    WorkflowError,
    check_cancel,
)
from video_ai_studio.media.image_video import (
    FPS,
    TIMELINE_VERSION,
    canvas_size,
    compose_frame,
    join_stills,
    load_image,
    render_still,
)
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable, render_srt
from video_ai_studio.providers.contracts import ImageReader, SceneRenderer
from video_ai_studio.providers.image_reader import OllamaImageReader
from video_ai_studio.providers.speech import SAMPLE_RATE, read_pcm
from video_ai_studio.providers.translation import OllamaTranslator
from video_ai_studio.services.checkpoints import digest, file_digest
from video_ai_studio.services.job_queue import stage_slot
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import write_json, write_manifest


class ImageVideoService:
    def __init__(
        self, root, speech, authorize, *, reader: ImageReader | None = None, translator=None
    ):
        self.root, self.speech, self.authorize = Path(root), speech, authorize
        self.reader, self.translator = reader, translator

    def prepare_text(self, project, indices, report, cancel, *, ocr=True, force=False):
        self.authorize()
        project.validate()
        if (
            not indices
            or len(set(indices)) != len(indices)
            or any(type(i) is not int or not 0 <= i < len(project.scenes) for i in indices)
        ):
            raise WorkflowError("image_video.invalid")
        settings = replace(load_settings(self.root), ollama_model=project.model)
        reader = self.reader or OllamaImageReader(settings)
        translator = self.translator or OllamaTranslator()
        scenes, selected, reader_ready = list(project.scenes), [], False
        cache = self.root / "cache" / "image-ocr"
        cache.mkdir(parents=True, exist_ok=True)
        for done, index in enumerate(indices):
            check_cancel(cancel)
            scene = scenes[index]
            original = scene.original
            if ocr:
                load_image(scene.image, maximum=2560)
                signature = {
                    "version": 1,
                    "image": file_digest(Path(scene.image)),
                    "model": project.model,
                }
                if project.text_scope != "all":
                    signature["scope"] = project.text_scope
                    signature["body_version"] = 2
                path = cache / (digest(signature) + ".json")
                cached = None
                if not force:
                    try:
                        cached = json.loads(path.read_text(encoding="utf8"))["text"]
                    except (OSError, ValueError, TypeError, KeyError):
                        pass
                if not isinstance(cached, str) or len(cached) > 12000:
                    if not reader_ready:
                        reader.prepare(cancel)
                        reader_ready = True
                    original = (
                        reader.read(Path(scene.image), cancel, scope=project.text_scope)
                        if project.text_scope != "all"
                        else reader.read(Path(scene.image), cancel)
                    )
                    write_json(path, {"text": original})
                else:
                    original = cached
            scenes[index] = replace(scene, original=original, text=original)
            if original.strip():
                selected.append(Segment(index + 1, 0, 1, original, original))
            report(
                Progress(
                    "content",
                    percent=int(
                        (done + 1) * (65 if project.translate else 100) / max(1, len(indices))
                    ),
                    message="image_video.ocr_progress",
                    params={"count": done + 1, "total": len(indices)},
                )
            )
        if project.translate and selected:
            translator.prepare(settings, cancel)
            report(Progress("content", percent=65, message="image_video.translating"))
            translated = translator.translate(
                selected,
                project.language,
                settings,
                lambda event: report(replace(event, percent=65)),
                cancel,
            )
            if {cue.id for cue in translated} != {cue.id for cue in selected}:
                raise WorkflowError("error.translation_format")
            for cue in translated:
                scenes[cue.id - 1] = replace(scenes[cue.id - 1], text=cue.text)
        check_cancel(cancel)
        return replace(project, scenes=tuple(scenes))

    def export(
        self,
        project: ImageVideoProject,
        directory: Path,
        report,
        cancel,
        *,
        commit=True,
        scene_cache: Path | None = None,
        renderer: SceneRenderer | None = None,
    ):
        started = perf_counter()
        self.authorize()
        project.validate(export=True)
        check_cancel(cancel)
        directory = Path(directory).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        marker = directory / "image-session.json"
        if not marker.exists() and any(directory.iterdir()):
            raise WorkflowError("image_video.output_invalid")
        if marker.exists():
            try:
                if json.loads(marker.read_text(encoding="utf8")).get("kind") != "image-video-v1":
                    raise ValueError("Not an image video workspace")
            except (OSError, ValueError, TypeError, AttributeError) as error:
                raise WorkflowError("image_video.output_invalid") from error
        write_json(marker, {"kind": "image-video-v1"})
        paths = list(
            dict.fromkeys(
                path
                for path in (project.background, project.base, *(s.image for s in project.scenes))
                if path
            )
        )
        try:
            hashes = {path: file_digest(Path(path)) for path in paths}
        except OSError as error:
            raise WorkflowError(
                "image_video.image_failed", name=Path(error.filename or "").name
            ) from error
        key = digest(
            {
                "version": 1,
                "project": render_project_data(project),
                "timeline": TIMELINE_VERSION,
                "images": hashes,
                **({"renderer": renderer.cache_key} if renderer else {}),
            }
        )
        workspace = directory / ".image-work" / key[:16]
        workspace.mkdir(parents=True, exist_ok=True)
        images, replacements = {}, {}
        for index, path in enumerate(paths):
            check_cancel(cancel)
            image = load_image(path)
            name = f"asset-{index:03d}.png"
            image.save(workspace / name)
            image.close()
            replacements[path] = name
            if file_digest(Path(path)) != hashes[path]:
                raise WorkflowError("image_video.input_changed")
        # Keep only fixed layers and the current scene in RAM, even for a 100-image project.
        maximum = max(canvas_size(project)) * 2
        for path in {project.background, project.base} - {""}:
            images[path] = load_image(workspace / replacements[path], maximum=maximum)

        def valid(path):
            try:
                proof = json.loads(path.with_suffix(".proof.json").read_text(encoding="utf8"))
                return path.is_file() and proof == {
                    "bytes": path.stat().st_size,
                    "sha256": file_digest(path),
                }
            except (OSError, ValueError, TypeError):
                return False

        def mark(path):
            write_json(
                path.with_suffix(".proof.json"),
                {"bytes": path.stat().st_size, "sha256": file_digest(path)},
            )

        def status(percent, key="image_video.exporting", **params):
            report(Progress("content", percent=min(99, percent), message=key, params=params))

        project.audio.validate()
        voice = self.speech.voice(project.language, project.audio, cancel)
        speech_cache = self.root / "cache" / "image-speech"
        speech_cache.mkdir(parents=True, exist_ok=True)
        durations, speech_files = [], []
        for index, scene in enumerate(project.scenes):
            check_cancel(cancel)
            speech_key = digest(
                {
                    "version": 1,
                    "text": scene.text,
                    "language": project.language,
                    "voice": voice,
                    "audio": asdict(project.audio),
                }
            )
            speech = speech_cache / f"{speech_key}.wav"
            status(
                int(index * 55 / len(project.scenes)),
                "image_video.voice_progress",
                count=index + 1,
                total=len(project.scenes),
            )
            try:
                samples = read_pcm(speech)
            except (OSError, ValueError, EOFError, wave.Error):
                samples = []
            if not len(samples):
                temporary = speech_cache / f".{speech_key}-{uuid4().hex}.wav"
                try:
                    with stage_slot("narration", cancel, report, "content"):
                        self.speech.synthesize(
                            scene.text,
                            project.language,
                            project.audio,
                            temporary,
                            cancel,
                            report=lambda event: report(
                                replace(event, percent=int(index * 55 / len(project.scenes)))
                            ),
                        )
                    check_cancel(cancel)
                    samples = read_pcm(temporary)
                    if not len(samples):
                        raise WorkflowError("voice.empty")
                    temporary.replace(speech)
                finally:
                    temporary.unlink(missing_ok=True)
            duration = len(samples) / SAMPLE_RATE
            if scene.duration is not None:
                target = scene.duration
                if duration > target * 2:
                    raise WorkflowError(
                        "art.dialogue_long", seconds=target, actual=round(duration, 1)
                    )
                fitted = speech_cache / (
                    digest({"source": file_digest(speech), "duration": target, "version": 1})[:24]
                    + ".wav"
                )
                try:
                    fit_ready = abs(len(read_pcm(fitted)) / SAMPLE_RATE - target) < 0.002
                except (OSError, ValueError, EOFError, wave.Error):
                    fit_ready = False
                if not fit_ready:
                    temporary = fitted.with_name("." + uuid4().hex + ".wav")
                    try:
                        filters = (
                            f"atempo={duration / target:.8f}," if duration > target else ""
                        ) + f"apad,atrim=duration={target:.6f}"
                        _run_export(
                            [
                                ffmpeg_executable(),
                                "-nostdin",
                                "-hide_banner",
                                "-loglevel",
                                "error",
                                "-y",
                                "-i",
                                str(speech.resolve()),
                                "-af",
                                filters,
                                "-ar",
                                str(SAMPLE_RATE),
                                "-ac",
                                "1",
                                "-c:a",
                                "pcm_s16le",
                                str(temporary.resolve()),
                            ],
                            temporary,
                            cancel,
                        )
                        check_cancel(cancel)
                        temporary.replace(fitted)
                    finally:
                        temporary.unlink(missing_ok=True)
                speech, duration = fitted, target
            if duration > 1200:
                raise WorkflowError("image_video.speech_long")
            durations.append(duration)
            speech_files.append(speech)

        entries, schedule, cues = [], [], []
        offset, gap_frames = round(project.intro * FPS), round(project.gap * FPS)
        with stage_slot("export", cancel, report, "content"):
            if offset:
                intro = workspace / "intro.mp4"
                if not valid(intro):
                    still = workspace / "frame.png"
                    compose_frame(project, images).save(still)
                    render_still(still, None, offset, intro, cancel)
                    mark(intro)
                entries.append((intro.name, offset))
            for index, (scene, duration, speech) in enumerate(
                zip(project.scenes, durations, speech_files, strict=True)
            ):
                check_cancel(cancel)
                frames = max(1, math.ceil(duration * FPS))
                name = f"scene-{index:03d}.mp4"
                output = workspace / name
                cached_scene = None
                if scene_cache is not None:
                    scene_cache.mkdir(parents=True, exist_ok=True)
                    scene_key = digest(
                        {
                            "version": 1,
                            "image": hashes[scene.image],
                            "background": hashes.get(project.background, ""),
                            "base": hashes.get(project.base, ""),
                            "base_rect": asdict(project.base_rect),
                            "fit": project.base_fit,
                            "scene_rect": asdict(scene.rect or project.scene_rect),
                            "aspect": project.aspect,
                            "size": project.size,
                            "speech": file_digest(speech),
                            "frames": frames,
                            **({"scene_index": index} if renderer else {}),
                            **({"renderer": renderer.cache_key} if renderer else {}),
                        }
                    )
                    cached_scene = scene_cache / (scene_key[:24] + ".mp4")
                    try:
                        data = json.loads(
                            cached_scene.with_suffix(".json").read_text(encoding="utf8")
                        )
                        if (
                            not valid(output)
                            and file_digest(cached_scene) == data["sha"]
                            and abs(media_duration(cached_scene) - frames / FPS) < 0.1
                        ):
                            shutil.copyfile(cached_scene, output)
                            mark(output)
                    except (OSError, ValueError, KeyError, TypeError, WorkflowError):
                        pass
                if not valid(output):
                    if scene.image not in images:
                        images[scene.image] = load_image(
                            workspace / replacements[scene.image], maximum=maximum
                        )
                    still = workspace / "frame.png"
                    compose_frame(project, images, scene.image, scene_rect=scene.rect).save(still)
                    (renderer.render if renderer else render_still)(
                        still,
                        speech,
                        frames,
                        output,
                        cancel,
                        lambda value: status(
                            55 + int(35 * (index + value / 100) / len(project.scenes))
                        ),
                        **({"scene_index": index} if renderer else {}),
                    )
                    mark(output)
                    if cached_scene is not None:
                        temporary = cached_scene.with_name("." + uuid4().hex + ".mp4")
                        try:
                            shutil.copyfile(output, temporary)
                            check_cancel(cancel)
                            temporary.replace(cached_scene)
                            write_json(
                                cached_scene.with_suffix(".json"),
                                {"sha": file_digest(cached_scene)},
                            )
                        finally:
                            temporary.unlink(missing_ok=True)
                    if scene.image not in {project.background, project.base}:
                        images.pop(scene.image).close()
                start, end = offset / FPS, (offset + frames) / FPS
                schedule.append(
                    {
                        "image": replacements[scene.image],
                        "text": scene.text,
                        "start": start,
                        "speech_end": start + duration,
                        "end": end,
                    }
                )
                cues.append(
                    Segment(
                        index + 1, start, start + duration, scene.original or scene.text, scene.text
                    )
                )
                entries.append((name, frames))
                offset += frames
                if index + 1 < len(project.scenes) and gap_frames:
                    gap = workspace / "gap.mp4"
                    if not valid(gap):
                        still = workspace / "frame.png"
                        compose_frame(project, images).save(still)
                        render_still(still, None, gap_frames, gap, cancel)
                        mark(gap)
                    entries.append((gap.name, gap_frames))
                    offset += gap_frames
            target = workspace / "video.mp4"
            status(90, "image_video.joining")
            if not valid(target):
                join_stills(
                    workspace,
                    entries,
                    target,
                    cancel,
                    lambda value: status(90 + int(value * 0.09), "image_video.joining"),
                )
                mark(target)
        check_cancel(cancel)
        duration = media_duration(target)
        if abs(duration - offset / FPS) > 0.1:
            raise WorkflowError("image_video.timing_failed")
        snapshot = replace(
            project,
            background=replacements.get(project.background, ""),
            base=replacements.get(project.base, ""),
            scenes=tuple(
                replace(scene, image=replacements[scene.image]) for scene in project.scenes
            ),
        )
        write_json(workspace / "project.json", {"version": 1, "project": asdict(snapshot)})
        write_json(workspace / "schedule.json", schedule)
        write_json(workspace / "segments.json", [asdict(cue) for cue in cues])
        (workspace / "subtitles.srt").write_text(render_srt(cues), encoding="utf8")
        self.authorize()
        check_cancel(cancel)
        revisions = directory / "revisions"
        revisions.mkdir(exist_ok=True)
        revision = revisions / f"{time_ns()}-{uuid4().hex[:8]}"
        workspace.replace(revision)
        video = revision / "video.mp4"
        result = JobResult(
            VideoInfo(
                str(video),
                project.title.strip() or "Image video",
                duration,
                "Images",
                str(video),
                True,
            ),
            Options(mode="transcribe", embed_subtitles=False, target_language=project.language),
            directory,
            video,
            segments=cues,
            source_language=project.language,
            subtitle_path=revision / "subtitles.srt",
            json_path=revision / "segments.json",
            export_path=video,
            stage="complete",
            timings={"subtitles": round(perf_counter() - started, 3)},
        )
        if commit:
            write_manifest(result, "completed")
        report(Progress("content", "done", 100, "image_video.done"))
        return result
