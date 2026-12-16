"""Resumable, reviewed highlight selection and independent export jobs."""

import json
from contextlib import nullcontext
from dataclasses import asdict, replace
from pathlib import Path
from time import time_ns
from uuid import uuid4

from video_ai_studio.domain.shorts import (
    ShortCandidate,
    ShortsProject,
    choose_automatically,
    deduplicate,
)
from video_ai_studio.domain.workflow import (
    ClipOptions,
    JobResult,
    Options,
    Progress,
    VideoInfo,
    WorkflowError,
    check_cancel,
    valid_video_url,
)
from video_ai_studio.media.clips import clip_segments, render_clip
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import burn_subtitles, render_srt
from video_ai_studio.providers.asr import WhisperTranscriber
from video_ai_studio.providers.content_ai import LocalContentAI
from video_ai_studio.services.checkpoints import digest, file_digest, file_identity
from video_ai_studio.services.content import object_schema, posting_segments
from video_ai_studio.services.job_queue import stage_slot
from video_ai_studio.services.publishing import (
    PLATFORMS,
    PostDraft,
    draft_path,
    normalize_hashtags,
    save_draft,
)
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import list_jobs, load_job, write_json, write_manifest
from video_ai_studio.storage.shorts import ShortsStore

# Small local models stop after the best passage unless told to walk through every topic.
AUTO_INSTRUCTION = (
    "Split the transcript into its separate topics, then return one clip for EVERY topic that is "
    "worth watching on its own: a story, a lesson, a how-to, a surprising fact. A talk usually has "
    "several; go through it from the first cue to the last and do not stop after the best one. "
    "You decide how many clips there are (zero if none is good). Skip greetings, pauses and small "
    "talk. Use only supplied cue IDs for first/last. Each clip starts at the cue that opens its "
    "topic and ends at the cue that completes it, within minimum/maximum seconds. Do not overlap clips. "
)
# Longer suggestions are checked once for several topics that were merged into one clip.
LONG_CLIP = 60
MANUAL_INSTRUCTION = (
    "Choose self-contained highlights from the transcript. Use only supplied cue IDs for first/last. "
    "Keep their full time range within minimum/maximum seconds. Return up to count clips; zero if none fit. "
)


def clip_data(clip):
    """What changes the exported file; how the clip was chosen must not render it again."""
    data = asdict(clip)
    del data["kept"]
    return data


def automatic_frame(path):
    """Fill a phone screen without cropping anyone out, at a size the source can justify."""
    import av

    with av.open(str(path)) as media:
        stream = media.streams.video[0]
        width, height = stream.width, stream.height
    portrait = height > 0 and width / height <= 0.6
    return ClipOptions(
        aspect="9:16",
        framing="fit" if portrait else "blur",
        size=1080 if min(width, height) >= 1080 else 720,
    )


class ShortsService:
    def __init__(self, root, authorize=None, *, ai=None, transcriber=None, downloader=None):
        self.root = Path(root)
        self.authorize = authorize or (lambda: None)
        self.store = ShortsStore(root)
        self.ai, self.transcriber, self.downloader = ai, transcriber, downloader
        self.skipped_parts = 0

    def _download(self, url, report, cancel):
        """Keep one copy per link so reopening it never downloads twice."""
        if self.downloader is None:
            raise WorkflowError("shorts.source_missing")
        folder = self.store.directory / "sources" / digest(url)[:24]
        try:
            state = json.loads((folder / "download.json").read_text(encoding="utf8"))
            video = folder / state["file"]
            if file_identity(video) == state["identity"]:
                return video, state["title"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        report(Progress("content", message="shorts.downloading"))
        with stage_slot("download", cancel, report, "content"):
            info = self.downloader.probe(url, cancel)
            folder.mkdir(parents=True, exist_ok=True)
            video = Path(
                self.downloader.download(
                    info,
                    folder,
                    lambda event: report(replace(event, message="shorts.downloading", params={})),
                    cancel,
                    "1080",
                )
            )
        check_cancel(cancel)
        write_json(
            folder / "download.json",
            {"file": video.name, "identity": file_identity(video), "title": info.title},
        )
        return video, info.title

    def source(self, path, report, cancel):
        self.authorize()
        check_cancel(cancel)
        title = ""
        if valid_video_url(str(path)):
            path, title = self._download(str(path), report, cancel)
        path = Path(path).resolve()
        try:
            identity = file_identity(path)
            duration = media_duration(path)
            frame = automatic_frame(path)
        except (OSError, ValueError, IndexError) as error:
            raise WorkflowError("shorts.source_missing") from error
        project = ShortsProject(
            source=str(path),
            title=(title or path.stem)[:200],
            duration=duration,
            source_identity=identity,
            frame=frame,
            captions=True,
        )
        project.validate()
        # Reuse the exact exported timeline, never the untrimmed source timestamps.
        for row in list_jobs(load_settings(self.root).output_dir):
            check_cancel(cancel)
            try:
                result = load_job(Path(row["directory"]))
                video = result.export_path or result.video_path
                if video.resolve() == path and result.segments:
                    cues = tuple(posting_segments(result))
                    candidate = replace(
                        project,
                        title=result.info.title[:200],
                        cues=cues,
                        language=result.options.target_language,
                        # This file may already carry its subtitles in the picture.
                        captions=not (
                            result.export_path
                            and result.options.embed_subtitles
                            and result.options.subtitle_style != "soft"
                        ),
                    )
                    candidate.validate()
                    project = candidate
                    break
            except (WorkflowError, OSError, ValueError, KeyError):
                continue
        self.store.save(project)
        return project

    @staticmethod
    def check_source(project):
        try:
            if file_identity(Path(project.source)) != project.source_identity:
                raise WorkflowError("shorts.source_changed")
        except OSError as error:
            raise WorkflowError("shorts.source_missing") from error

    def transcribe(self, project, model, report, cancel):
        self.authorize()
        project.validate()
        self.check_source(project)
        if project.cues:
            return project
        settings = load_settings(self.root)
        transcriber = self.transcriber or WhisperTranscriber()
        folder = self.store.project_dir(project)
        folder.mkdir(parents=True, exist_ok=True)
        options = Options(mode="transcribe", whisper_model=model)
        with stage_slot("transcribe", cancel, report, "transcribe"):
            if hasattr(transcriber, "transcribe_with_checkpoint"):
                cues, language = transcriber.transcribe_with_checkpoint(
                    Path(project.source),
                    options,
                    settings,
                    report,
                    cancel,
                    folder / "transcript.json",
                )
            else:
                cues, language = transcriber.transcribe(
                    Path(project.source), options, settings, report, cancel
                )
        result = replace(project, cues=tuple(cues), language=language)
        result.validate()
        self.check_source(project)
        self.store.save(result)
        return result

    def suggest(self, project, report, cancel):
        self.authorize()
        project.validate()
        self.check_source(project)
        if not project.cues:
            raise WorkflowError("shorts.need_transcript")
        ai = self.ai or LocalContentAI(load_settings(self.root))
        ai.prepare(cancel)
        schema = object_schema(
            {
                "clips": {
                    "type": "array",
                    "maxItems": 10,
                    "items": object_schema(
                        {
                            "first": {"type": "integer"},
                            "last": {"type": "integer"},
                            **{
                                k: {"type": "string"}
                                for k in ("title", "caption", "hashtags", "reason")
                            },
                            "score": {"type": "integer", "minimum": 0, "maximum": 100},
                        }
                    ),
                }
            }
        )
        _, maximum, count = project.limits
        # Bounded chunks with a temporal overlap preserve context near chunk boundaries.
        chunks, chunk, length = [], [], 0
        for cue in project.cues:
            if chunk and (length + len(cue.text) > 5000 or len(chunk) >= 45):
                chunks.append(chunk)
                edge = chunk[-1].end - maximum
                chunk = [c for c in chunk[-12:] if c.start >= edge]
                length = sum(len(c.text) for c in chunk)
            chunk.append(cue)
            length += len(cue.text)
        if chunk:
            chunks.append(chunk)
        clips = []
        self.skipped_parts = 0
        cache = self.store.project_dir(project) / "suggestions"
        cache.mkdir(parents=True, exist_ok=True)
        for index, cues in enumerate(chunks):
            check_cancel(cancel)
            report(
                Progress(
                    "content",
                    percent=round(index * 100 / len(chunks)),
                    message="shorts.analysing",
                    params={"count": index + 1, "total": len(chunks)},
                )
            )
            values = self._part(ai, schema, cues, project, cache, cancel, maximum)
            if values is None:
                self.skipped_parts += 1
                continue
            for clip in values:
                parts = None
                if project.auto and clip.end - clip.start > LONG_CLIP:
                    inside = [c for c in cues if c.start >= clip.start and c.end <= clip.end]
                    parts = self._part(ai, schema, inside, project, cache, cancel, LONG_CLIP)
                # One long story stays whole; only a real split replaces it.
                clips.extend(parts if parts and len(parts) > 1 else [clip])
        self.check_source(project)
        check_cancel(cancel)
        if self.skipped_parts == len(chunks):
            raise WorkflowError("content.invalid_ai")
        # The user's own cuts stay exactly as they are; suggestions are added around them.
        own = tuple(c for c in project.clips if c.kept or c.score is None)
        if not clips:
            raise WorkflowError("shorts.no_suggestions")
        found = deduplicate(clips, count, own)
        if project.auto:
            found = choose_automatically(found)
        result = replace(project, clips=found[:100])
        self.store.save(result)
        report(Progress("content", percent=100, message="shorts.review"))
        return result

    def auto(self, project, model, report, cancel, *, ai_slot=nullcontext, saved=lambda p: None):
        """From a source to finished clips in one run; `saved` receives each finished step."""
        project = self.transcribe(project, model, report, cancel)
        saved(project)
        with ai_slot():
            project = self.suggest(project, report, cancel)
        saved(project)
        return project, self.export(project, report, cancel)

    def _part(self, ai, schema, cues, project, cache, cancel, maximum):
        """Suggestions for one stretch of the transcript, from the cache when it was asked before."""
        minimum, _, count = project.limits
        item_schema = schema["properties"]["clips"]["items"]["properties"]
        for field in ("first", "last"):
            item_schema[field]["enum"] = [cue.id for cue in cues]
        data = {
            "cues": [
                {"id": c.id, "start": c.start, "end": c.end, "text": c.text[:5000]} for c in cues
            ],
            "minimum_seconds": minimum,
            "maximum_seconds": maximum,
            "language": project.language,
            "count": min(10, count),
        }
        if project.auto:
            data["automatic"] = True
        key = digest(
            {
                "data": data,
                "model": getattr(getattr(ai, "settings", None), "ollama_model", ""),
                "version": 2,
            }
        )
        path = cache / (key[:24] + ".json")
        try:
            response = json.loads(path.read_text(encoding="utf8"))
            return self._candidates(response, cues, project)
        except (OSError, ValueError, WorkflowError, TypeError, KeyError):
            return self._ask_part(ai, data, schema, cues, project, path, cancel)

    def _ask_part(self, ai, data, schema, cues, project, path, cancel):
        """One retry, then keep the usable clips of a bad answer; None skips only this part."""
        usable = []
        for _ in range(2):
            response = None
            try:
                response = ai.ask(
                    (AUTO_INSTRUCTION if project.auto else MANUAL_INSTRUCTION)
                    + "Keep the original meaning; no invented facts. Score is editorial usefulness (0-100), NOT a viral probability. "
                    "Titles/captions/hashtags/reasons must follow the requested language. Never claim trending status.",
                    data,
                    schema,
                    cancel,
                )
                values = self._candidates(response, cues, project)
                write_json(path, response)
                return values
            except WorkflowError as error:
                if error.key != "content.invalid_ai":
                    raise
                check_cancel(cancel)
                if response is not None:
                    usable = self._candidates(response, cues, project, strict=False) or usable
        return usable or None

    @staticmethod
    def _candidates(data, cues, project, *, strict=True):
        if not strict:
            try:
                items = list(data["clips"])[:10]
            except (KeyError, TypeError):
                return []
            clips = []
            for item in items:
                try:
                    clips += ShortsService._candidates({"clips": [item]}, cues, project)
                except WorkflowError:
                    continue
            return clips
        minimum, maximum, _ = project.limits
        try:
            if (
                not isinstance(data, dict)
                or not isinstance(data["clips"], list)
                or len(data["clips"]) > 10
            ):
                raise ValueError()
            lookup = {c.id: c for c in cues}
            clips = []
            for item in data["clips"]:
                if type(item["first"]) is not int or type(item["last"]) is not int:
                    raise ValueError()
                first, last = lookup[item["first"]], lookup[item["last"]]
                clip = ShortCandidate(
                    start=first.start,
                    end=last.end,
                    **{k: item[k] for k in ("title", "caption", "hashtags", "score", "reason")},
                )
                clip.validate(project.duration)
                if not minimum <= clip.end - clip.start <= maximum + 0.01:
                    continue
                clips.append(replace(clip, hashtags=" ".join(normalize_hashtags(clip.hashtags))))
            return clips
        except (KeyError, ValueError, TypeError, WorkflowError) as error:
            raise WorkflowError("content.invalid_ai") from error

    def preview(self, project, clip, report, cancel):
        self.authorize()
        project.validate()
        clip.validate(project.duration)
        self.check_source(project)
        key = digest(
            {
                "source": project.source_identity,
                "clip": clip_data(clip),
                "frame": asdict(project.frame),
                "captions": project.captions,
                "cues": [asdict(c) for c in project.cues],
            }
        )
        folder = self.store.project_dir(project) / "previews" / key[:16]
        folder.mkdir(parents=True, exist_ok=True)
        raw, rendered = folder / "source.mp4", folder / "preview.mp4"
        options = replace(project.frame, start=clip.start, end=clip.end, size=480)
        # Preview is intentionally separate from completed jobs and publishing drafts.
        with stage_slot("export", cancel, report, "content"):
            render_clip(
                Path(project.source),
                options,
                raw,
                cancel,
                lambda n: report(
                    Progress("content", percent=round(n * 0.8), message="shorts.previewing")
                ),
            )
            cues = clip_segments(project.cues, options, project.duration)
            if project.captions and cues:
                burn_subtitles(raw, cues, rendered, cancel, style="overlay")
            else:
                rendered = raw
        check_cancel(cancel)
        self.check_source(project)
        if abs(media_duration(rendered) - (clip.end - clip.start)) > 0.3:
            raise WorkflowError("image_video.timing_failed")
        return rendered

    def export(self, project, report, cancel):
        self.authorize()
        project.validate(ready=True)
        self.check_source(project)
        self.store.save(project)
        output = load_settings(self.root).output_dir
        selected = [c for c in project.clips if c.selected]
        results = []
        for index, clip in enumerate(selected):
            check_cancel(cancel)
            self.authorize()
            self.check_source(project)
            key = digest(
                {
                    "source": project.source_identity,
                    "clip": clip_data(clip),
                    "frame": asdict(project.frame),
                    "captions": project.captions,
                    "cues": [asdict(c) for c in project.cues],
                    "version": 1,
                }
            )
            state_path = self.store.project_dir(project) / (clip.id + ".json")
            try:
                state = json.loads(state_path.read_text(encoding="utf8"))
                folder = Path(state["directory"]).resolve()
                if not folder.is_relative_to(output.resolve()) or state["key"] != key:
                    raise ValueError()
                result = load_job(folder)
                if state["sha"] != file_digest(result.export_path):
                    raise ValueError()
            except (OSError, ValueError, KeyError, TypeError, WorkflowError):
                folder = (
                    output / f"short-{project.id[:12]}-{clip.id[:8]}-{time_ns()}-{uuid4().hex[:4]}"
                )
                folder.mkdir(parents=True)
                options = replace(project.frame, start=clip.start, end=clip.end)
                raw = folder / "source.mp4"
                with stage_slot("export", cancel, report, "content"):
                    render_clip(
                        Path(project.source),
                        options,
                        raw,
                        cancel,
                        lambda n: report(
                            Progress(
                                "content",
                                percent=round((index + n / 110) * 100 / len(selected)),
                                message="shorts.exporting",
                                params={"count": index + 1, "total": len(selected)},
                            )
                        ),
                    )
                    cues = [
                        replace(c, id=i + 1, speaker="")
                        for i, c in enumerate(
                            clip_segments(project.cues, options, project.duration)
                        )
                    ]
                    rendered = raw
                    if project.captions and cues:
                        rendered = folder / "subtitled.mp4"
                        burn_subtitles(raw, cues, rendered, cancel, style="overlay")
                duration = media_duration(rendered)
                if abs(duration - (clip.end - clip.start)) > 0.3:
                    raise WorkflowError("image_video.timing_failed")
                self.check_source(project)
                check_cancel(cancel)
                self.authorize()
                write_json(folder / "segments.json", [asdict(c) for c in cues])
                if cues:
                    (folder / "subtitles.srt").write_text(render_srt(cues), encoding="utf8")
                (folder / "transcript.txt").write_text(
                    "\n".join(c.text for c in cues), encoding="utf8"
                )
                (folder / "post.txt").write_text(
                    clip.title + "\n\n" + clip.caption + "\n\n" + clip.hashtags, encoding="utf8"
                )
                write_json(
                    folder / "short.json",
                    {
                        "source": project.source,
                        "range": [clip.start, clip.end],
                        "clip": clip_data(clip),
                    },
                )
                result = JobResult(
                    VideoInfo(
                        str(raw),
                        clip.title or project.title,
                        duration,
                        site="Shorts",
                        local_path=str(raw),
                    ),
                    Options(
                        mode="transcribe",
                        target_language=project.language
                        if project.language in {"vi", "en", "zh", "ja", "ko"}
                        else "vi",
                        embed_subtitles=project.captions,
                        subtitle_style="overlay",
                    ),
                    folder,
                    raw,
                    segments=cues,
                    source_language=project.language,
                    subtitle_path=folder / "subtitles.srt" if cues else None,
                    json_path=folder / "segments.json" if cues else None,
                    export_path=rendered,
                    stage="complete",
                )
                write_manifest(result, "completed")
                write_json(
                    state_path, {"key": key, "directory": str(folder), "sha": file_digest(rendered)}
                )
            for platform in PLATFORMS:
                if not draft_path(result.output_dir, platform).exists():
                    save_draft(
                        result.output_dir,
                        PostDraft(
                            platform, clip.caption or clip.title, normalize_hashtags(clip.hashtags)
                        ),
                    )
            results.append(result)
            report(
                Progress(
                    "content",
                    percent=round((index + 1) * 100 / len(selected)),
                    message="shorts.exported",
                    params={"count": index + 1, "total": len(selected)},
                )
            )
        return results
