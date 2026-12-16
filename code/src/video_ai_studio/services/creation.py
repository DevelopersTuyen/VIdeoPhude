"""Local script generation, approved scene rendering and reviewed posting bundles."""

import json
import re
import secrets
import shutil
import textwrap
from dataclasses import asdict, replace
from pathlib import Path
from time import time_ns
from uuid import uuid4

from video_ai_studio.domain.animation import (
    ACTOR_ACTIONS,
    ActorAction,
    ground_actions,
    validate_actions,
)
from video_ai_studio.domain.content import utc_now
from video_ai_studio.domain.creation import CreativeScene, signature
from video_ai_studio.domain.creative_templates import template_by_id
from video_ai_studio.domain.image_video import ImageRect, ImageScene, ImageVideoProject
from video_ai_studio.domain.timed_script import parse_timed_script
from video_ai_studio.domain.workflow import Progress, Segment, WorkflowError, check_cancel
from video_ai_studio.media.audio import export_audio, validate_music
from video_ai_studio.media.creative_templates import TEMPLATE_LAYOUT_VERSION, TemplateSceneRenderer
from video_ai_studio.media.image_video import TIMELINE_VERSION
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.story_cards import render_card
from video_ai_studio.media.subtitles import burn_subtitles, render_srt
from video_ai_studio.providers.actor_animation import ASSETS, ActorAnimationRenderer
from video_ai_studio.providers.blender_animation import BlenderRuntime, BlenderSceneRenderer
from video_ai_studio.providers.content_ai import LocalContentAI
from video_ai_studio.providers.local_images import LocalImageEngine
from video_ai_studio.providers.lumreels import LumReelsRenderer, LumReelsRuntime
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.content import object_schema
from video_ai_studio.services.image_video import ImageVideoService
from video_ai_studio.services.job_queue import stage_slot
from video_ai_studio.services.publishing import (
    PLATFORMS,
    PostDraft,
    draft_path,
    normalize_hashtags,
    save_draft,
)
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.jobs import load_job, write_json, write_manifest
from video_ai_studio.storage.series import SeriesStore


def timed_captions(segments):
    """Phrase estimates inside the true scene audio window, not word-level alignment."""
    cues = []
    for scene in segments:
        chunks = textwrap.wrap(scene.text, width=55, break_long_words=True, break_on_hyphens=False)
        if not chunks:
            continue
        total = sum(len(text) for text in chunks)
        start = scene.start
        if (scene.end - scene.start) / len(chunks) < 0.08:
            chunks, total = [scene.text], len(scene.text)
        for index, text in enumerate(chunks):
            end = (
                scene.end
                if index == len(chunks) - 1
                else start + (scene.end - scene.start) * len(text) / total
            )
            cues.append(Segment(len(cues) + 1, start, end, text, text))
            start = end
    return cues


def actor_actions_schema():
    # A keyed object makes duplicate actions for one actor impossible in the schema.
    return object_schema(
        {
            actor: {"anyOf": [{"type": "string", "enum": list(actions)}, {"type": "null"}]}
            for actor, actions in ACTOR_ACTIONS.items()
        }
    )


def read_actor_actions(data):
    if "actors" in data:
        poses = data["actors"]
        if not isinstance(poses, dict) or set(poses) != set(ACTOR_ACTIONS):
            raise WorkflowError("animation.invalid")
        result = tuple(
            ActorAction(actor, action) for actor, action in poses.items() if action is not None
        )
    else:
        # Read earlier provider snapshots without weakening domain validation.
        result = tuple(ActorAction(**a) for a in data.get("actions", ()))
    validate_actions(result)
    return result


def series_actions(project, visual, actions):
    if project.series is not None:
        characters = {c.name.casefold(): c.actor for c in project.series.characters}
        pattern = "|".join(
            re.escape(c.name)
            for c in sorted(project.series.characters, key=lambda c: len(c.name), reverse=True)
        )
        visual = re.sub(
            rf"(?<!\w)(?:{pattern})(?!\w)",
            lambda m: characters[m[0].casefold()],
            visual,
            flags=re.IGNORECASE,
        )
    return ground_actions(visual, actions)


class CreationService:
    def __init__(
        self, root, speech, authorize, *, ai=None, image_service=None, image_generator=None
    ):
        self.root, self.speech, self.authorize = Path(root), speech, authorize
        self.store = CreationStore(root)
        self.ai = ai
        self.image_generator = image_generator or LocalImageEngine(root)
        self.images = image_service or ImageVideoService(root, speech, authorize)

    def apply_series(self, project, profile, *, new=False):
        self.authorize()
        profile.validate()
        project.validate()
        store = SeriesStore(self.root)
        number = (
            project.episode_number
            if not new and project.series is not None and project.series.id == profile.id
            else store.reserve_episode(
                profile,
                minimum=project.episode_number + 1
                if new and project.series is not None and project.series.id == profile.id
                else 1,
            )
        )
        result = replace(
            project,
            series=profile,
            episode_number=number,
            mode=profile.mode,
            template=profile.template,
            aspect="9:16",
            seconds=profile.seconds,
            size=480 if profile.mode == "animation3d" else project.size,
            language=profile.language,
            approved_hash="",
            profile=replace(project.profile, motion="still", language=profile.language),
        )
        if new:
            result = replace(
                result,
                id=uuid4().hex,
                title=f"{profile.name} · {'Episode' if profile.language == 'en' else 'Tập'} {number}",
                brief="",
                facts="",
                scenes=(),
                source={},
                caption="",
                hashtags="",
                generated_model="",
                generated_at="",
            )
        elif not result.title.strip():
            result = replace(
                result,
                title=f"{profile.name} · {'Episode' if profile.language == 'en' else 'Tập'} {number}",
            )
        self.store.save(result)
        return result

    def generate(self, project, report, cancel):
        self.authorize()
        project.validate()
        if not project.brief.strip():
            raise WorkflowError("creation.brief_required")
        names = tuple(project.series.names.values()) if project.series else ()
        supplied = parse_timed_script(project.brief, names) if project.mode != "images" else ()
        if supplied:
            dimension = "3D" if project.mode == "animation3d" else "2D"
            check_cancel(cancel)
            result = replace(
                project,
                title=project.title
                or (
                    dimension + " Cartoon" if project.language == "en" else "Hoạt hình " + dimension
                ),
                scenes=tuple(
                    CreativeScene(
                        title=s.title,
                        narration=s.narration,
                        visual=s.visual,
                        duration=s.duration,
                        actions=series_actions(project, s.visual, ()),
                    )
                    for s in supplied
                ),
                seconds=round(sum(s.duration for s in supplied)),
                approved_hash="",
                generated_model="timed-script + action-library",
                generated_at=utc_now(),
                caption=project.caption or project.title or supplied[0].narration,
                hashtags=project.hashtags
                or (
                    f"#{dimension}Animation #Storytelling"
                    if project.language == "en"
                    else f"#HoatHinh{dimension} #KeChuyen"
                ),
            )
            result.validate()
            return result
        ai = self.ai or LocalContentAI(load_settings(self.root))
        report(Progress("content", message="creation.generating"))
        ai.prepare(cancel)
        string = {"type": "string"}
        schema = object_schema(
            {
                "title": string,
                "caption": string,
                "hashtags": {"type": "array", "items": string, "maxItems": 10},
                "scenes": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": 8,
                    "items": object_schema(
                        {
                            "title": string,
                            "narration": string,
                            "visual": string,
                            **(
                                {"actors": actor_actions_schema()}
                                if project.mode != "images"
                                else {"image_prompt": string}
                            ),
                            "duration": {
                                "anyOf": [
                                    {"type": "number", "minimum": 1, "maximum": 60},
                                    {"type": "null"},
                                ]
                            },
                        }
                    ),
                },
            }
        )
        data = ai.ask(
            "Write an original short-video script in the requested language, 2 to 8 scenes. "
            "If input contains a supplied script, preserve every spoken line VERBATIM and in order. "
            "Do not invent new dialogue. Narration contains spoken words without speaker labels. "
            "Preserve explicit timings using duration in seconds; otherwise duration is null. "
            "Narration is spoken text (max 500 characters per scene). Keep title <= 100 characters. "
            "Aim for the requested duration, but actual duration will follow synthesized speech. "
            "Only use supplied verified facts for product price/specifications/benefits and factual claims. "
            "Never invent statistics, testimonials, medical treatment or sources. Source metadata is "
            "only a title/snippet, not a watched video or scientific evidence. Do not copy its wording. "
            "If essential facts are missing, write a cautious introduction or questions, not assertions. "
            "Use the supplied CTA if relevant. Hashtags are suggestions, never verified trends. "
            + (
                "image_prompt must describe the visible scene in ENGLISH (30-70 words), for a local text-to-image model. "
                "visual is short on-screen text (max 160 characters), not image-generation instructions. "
                "Describe concrete subjects, environment and composition. Keep recurring characters visually consistent. "
                "No text, letters, logos, statistics or watermarks inside generated images. Do not invent a real product's appearance. "
                if project.mode == "images"
                else ""
            )
            + "Return only the requested JSON; no image paths, URLs or tool instructions."
            + (
                " Follow the immutable series_bible: preserve each character's name, species, appearance, "
                "personality and speech style. Match names to actor IDs. Use catchphrases/laughter only when "
                "appropriate, without forcing them into every line. This is one episode; do not rewrite the bible. "
                "Renderers support only the prebuilt three actors and listed actions. Do not invent costumes, props "
                "or movements outside those supported. Do not claim expressive voices or lip sync are available. "
                if project.series is not None
                else ""
            )
            + (
                f" This is a {'3D' if project.mode == 'animation3d' else '2D'} ACTOR ANIMATION, not an image slideshow. The fixed cast is "
                "red-black duck, black pig and golden dog in the selected template_setting. "
                "For this mode visual MUST preserve the physical actor actions for this scene "
                "(up to 300 characters), not a headline. Never replace an action with a metaphor. "
                "Available actions: duck point/faint/complain/run_loop/idle; "
                "pig sneak/eat/gloat/breathe_fire/idle; dog sleep/wake/approach/reveal_sauce/bbq/idle. "
                "Return actions for each scene: one action per actor at most. Only select movements "
                "Use the actors object: one pose string or null for duck, pig and dog. "
                "explicitly happening in that scene, not later scenes. Actors not moving can be idle. "
                "complain=asking where food is; gloat=smug after eating; reveal_sauce=show chili bottle. "
                "Do not introduce other characters or unsupported props/actions."
                if project.mode != "images"
                else ""
            ),
            {
                "brief": project.brief,
                "verified_facts": project.facts,
                **(
                    {
                        "series_bible": asdict(project.series),
                        "episode_number": project.episode_number,
                    }
                    if project.series is not None
                    else {}
                ),
                "language": project.language,
                "target_seconds": project.seconds,
                "cta": project.profile.cta,
                "source_metadata_only": project.source,
                "template_setting": (
                    template_by_id(project.template).stage
                    if template_by_id(project.template) and project.mode != "images"
                    else "garden"
                    if project.mode != "images"
                    else ""
                ),
                "image_style": template_by_id(project.template).art
                if template_by_id(project.template)
                else "cinematic photograph",
            },
            schema,
            cancel,
        )
        check_cancel(cancel)
        try:
            if (
                not isinstance(data, dict)
                or not isinstance(data["scenes"], list)
                or not 2 <= len(data["scenes"]) <= 8
            ):
                raise ValueError("Missing scenes")
            scenes = tuple(
                CreativeScene(
                    title=s["title"],
                    narration=s["narration"],
                    visual=s["visual"],
                    image_prompt=s.get("image_prompt", ""),
                    duration=s.get("duration"),
                    actions=series_actions(project, s["visual"], read_actor_actions(s))
                    if project.mode != "images"
                    else (),
                )
                for s in data["scenes"]
            )
            images = [s.image for s in project.scenes if s.image and s.image_origin != "generated"]
            if images:
                scenes = tuple(
                    replace(scene, image=images[i % len(images)], image_origin="user")
                    for i, scene in enumerate(scenes)
                )
            if (
                not isinstance(data["hashtags"], list)
                or len(data["hashtags"]) > 10
                or any(
                    not isinstance(tag, str) or len(tag) > 50 or re.search(r"https?://", tag)
                    for tag in data["hashtags"]
                )
            ):
                raise ValueError("Invalid hashtags")
            result = replace(
                project,
                title=project.title
                if project.series is not None and project.title
                else data["title"],
                caption=data["caption"],
                scenes=scenes,
                hashtags=" ".join(normalize_hashtags(" ".join(data["hashtags"]))),
                approved_hash="",
                generated_model=getattr(getattr(ai, "settings", None), "ollama_model", ""),
                generated_at=utc_now(),
            )
            result.validate()
            if not result.title.strip() or any(not s.narration.strip() for s in scenes):
                raise ValueError("Empty script")
            return result
        except (KeyError, TypeError, ValueError, WorkflowError) as error:
            raise WorkflowError("content.invalid_ai") from error

    def storyboard(self, project, report, cancel):
        self.authorize()
        if project.mode != "images":
            (
                BlenderRuntime(self.root)
                if project.mode == "animation3d"
                else LumReelsRuntime(self.root)
            ).prepare(cancel)
            generated = self.generate(project, report, cancel)
            self.store.save(generated)
            return self.direct_animation(generated, report, cancel)
        if project.template == "legacy":
            project = replace(
                project, template="cinematic", profile=replace(project.profile, motion="template")
            )
        # The user's own photos are spread over every scene, so nothing has to be drawn.
        if not any(s.image and s.image_origin != "generated" for s in project.scenes):
            self.image_generator.prepare(cancel)
        generated = self.generate(project, report, cancel)
        self.store.save(generated)
        return self.generate_images(generated, report, cancel)

    def generate_images(self, project, report, cancel, *, indices=None, force=False):
        self.authorize()
        project.validate()
        if project.mode != "images":
            return self.direct_animation(project, report, cancel, indices=indices, force=force)
        selected = list(range(len(project.scenes))) if indices is None else list(indices)
        if (
            not selected
            or len(set(selected)) != len(selected)
            or any(type(i) is not int or not 0 <= i < len(project.scenes) for i in selected)
        ):
            raise WorkflowError("creation.script_required")
        # Existing product photos stay authoritative. They are never replaced by an invented product.
        selected = [
            i
            for i in selected
            if force or not project.scenes[i].image or project.scenes[i].image_origin == "generated"
        ]
        if not selected:
            return project
        self.image_generator.prepare(cancel)
        scenes = list(project.scenes)
        missing = [i for i in selected if not scenes[i].image_prompt.strip()]
        if missing:
            ai = self.ai or LocalContentAI(load_settings(self.root))
            ai.prepare(cancel)
            schema = object_schema(
                {
                    "scenes": {
                        "type": "array",
                        "items": object_schema(
                            {
                                "id": {"type": "string", "enum": [scenes[i].id for i in missing]},
                                "image_prompt": {"type": "string"},
                            }
                        ),
                    }
                }
            )
            data = ai.ask(
                "Write one ENGLISH image prompt per supplied scene ID (30-70 words). Concrete subject, environment, composition, consistent characters. No text, logos or invented factual details. Return each ID exactly once.",
                {
                    "characters_and_facts": project.facts,
                    "story_context": project.brief,
                    "scenes": [
                        {
                            "id": scenes[i].id,
                            "title": scenes[i].title,
                            "narration": scenes[i].narration,
                            "visual": scenes[i].visual,
                        }
                        for i in missing
                    ],
                },
                schema,
                cancel,
            )
            try:
                values = data["scenes"]
                if (
                    not isinstance(values, list)
                    or len(values) != len(missing)
                    or {v["id"] for v in values} != {scenes[i].id for i in missing}
                ):
                    raise ValueError()
                prompts = {v["id"]: v["image_prompt"] for v in values}
                for i in missing:
                    scenes[i] = replace(scenes[i], image_prompt=prompts[scenes[i].id])
                    scenes[i].validate()
                    if not scenes[i].image_prompt.strip():
                        raise ValueError()
            except (ValueError, TypeError, KeyError, WorkflowError) as error:
                raise WorkflowError("content.invalid_ai") from error
        folder = self.store.project_dir(project) / "generated-images"
        folder.mkdir(parents=True, exist_ok=True)
        art = template_by_id(project.template)
        width, height = {"9:16": (384, 640), "16:9": (640, 384), "1:1": (512, 512)}[project.aspect]
        current = replace(project, scenes=tuple(scenes), approved_hash="")
        self.store.save(current)
        for number, i in enumerate(selected):
            check_cancel(cancel)
            self.authorize()
            scene = scenes[i]
            seed = secrets.randbelow(2**31) if force else scene.image_seed
            prompt = (
                scene.image_prompt
                + ". "
                + (art.art if art else "cinematic photograph")
                + ", no text, no watermark"
            )
            key = signature(
                {
                    "engine": self.image_generator.fingerprint,
                    "prompt": prompt,
                    "seed": seed,
                    "width": width,
                    "height": height,
                }
            )
            image = folder / (key[:24] + ".png")
            try:
                state = json.loads(image.with_suffix(".json").read_text(encoding="utf8"))
                ready = state["key"] == key and state["sha"] == file_digest(image)
            except (OSError, ValueError, KeyError, TypeError):
                ready = False
            report(
                Progress(
                    "content",
                    percent=round(number * 100 / len(selected)),
                    message="art.scene",
                    params={"count": number + 1, "total": len(selected)},
                )
            )
            if not ready:
                temporary = folder / ("." + uuid4().hex + ".png")
                try:
                    self.image_generator.generate(
                        prompt,
                        temporary,
                        width,
                        height,
                        seed,
                        lambda e: report(
                            replace(
                                e,
                                percent=round(
                                    (number + (e.percent or 0) / 100) * 100 / len(selected)
                                ),
                                message="art.scene",
                                params={"count": number + 1, "total": len(selected)},
                            )
                        ),
                        cancel,
                    )
                    check_cancel(cancel)
                    # A failed replacement cannot destroy a prior scene image.
                    from PIL import Image

                    with Image.open(temporary) as decoded:
                        decoded.verify()
                    temporary.replace(image)
                    write_json(image.with_suffix(".json"), {"key": key, "sha": file_digest(image)})
                finally:
                    temporary.unlink(missing_ok=True)
            scenes[i] = replace(
                scene,
                image=str(image.resolve()),
                image_seed=seed,
                image_origin="generated",
                image_fingerprint=key,
            )
            current = replace(current, scenes=tuple(scenes), approved_hash="")
            self.store.save(current)
            report(
                Progress(
                    "content",
                    percent=round((number + 1) * 100 / len(selected)),
                    message="art.scene_ready",
                    params={"count": number + 1, "total": len(selected)},
                )
            )
        return current

    def direct_animation(self, project, report, cancel, *, indices=None, force=False):
        self.authorize()
        project.validate()
        if project.mode == "images":
            raise WorkflowError("animation.invalid")
        selected = list(range(len(project.scenes))) if indices is None else list(indices)
        if (
            not selected
            or len(set(selected)) != len(selected)
            or any(type(i) is not int or not 0 <= i < len(project.scenes) for i in selected)
        ):
            raise WorkflowError("creation.script_required")
        selected = [i for i in selected if force or not project.scenes[i].actions]
        if not selected:
            return project
        ai = self.ai or LocalContentAI(load_settings(self.root))
        ai.prepare(cancel)
        scenes = list(project.scenes)
        # Save each completed direction so cancellation does not discard previous scenes.
        for number, i in enumerate(selected):
            check_cancel(cancel)
            self.authorize()
            if scenes[i].actions and not force:
                continue
            report(
                Progress(
                    "content",
                    percent=round(number * 100 / len(selected)),
                    message="animation.directing",
                    params={"count": i + 1, "total": len(scenes)},
                )
            )
            schema = object_schema({"actors": actor_actions_schema()})
            data = ai.ask(
                f"Direct ONE scene of a {'3D' if project.mode == 'animation3d' else '2D'} cartoon using only the provided action enums. "
                "duck=Vịt Đỏ Đen (red-black duck), pig=Heo Đen (black pig), dog=Chó Vàng (golden dog). "
                "Each actor appears exactly once at most. Choose the movement explicitly described in this scene, "
                "Return an actors object with one pose string or null for each of duck, pig and dog. "
                "not movements that occur later. Use idle when the actor only speaks/reacts. "
                "complain means asking where one's food is; gloat means being smug after eating; "
                "reveal_sauce means showing a chili bottle; bbq means grilling on the pig's fire. "
                "Characters retain their template appearance. Return action data only, never code or URLs.",
                {
                    "story": project.brief,
                    "facts": project.facts,
                    "scene_index": i + 1,
                    **(
                        {
                            "series_bible": asdict(project.series),
                            "episode_number": project.episode_number,
                        }
                        if project.series is not None
                        else {}
                    ),
                    "title": scenes[i].title,
                    "action_text": scenes[i].visual,
                    "dialogue": scenes[i].narration,
                },
                schema,
                cancel,
            )
            try:
                actions = read_actor_actions(data)
                if not actions:
                    raise ValueError()
                actions = series_actions(project, scenes[i].visual, actions)
            except (KeyError, TypeError, ValueError, WorkflowError) as error:
                raise WorkflowError("content.invalid_ai") from error
            check_cancel(cancel)
            scenes[i] = replace(scenes[i], actions=actions)
            project = replace(project, scenes=tuple(scenes), approved_hash="")
            self.store.save(project)
        report(Progress("content", percent=100, message="animation.directed"))
        return project

    def identity(self, project):
        project.validate()
        paths = {s.image for s in project.scenes if s.image} if project.mode == "images" else set()
        if project.profile.logo:
            paths.add(project.profile.logo)
        try:
            images = {path: file_digest(Path(path)) for path in sorted(paths)}
            music = file_digest(Path(project.audio.music_path)) if project.audio.music_path else ""
        except OSError as error:
            raise WorkflowError("creation.asset_missing") from error
        return signature(
            {
                "project": {
                    k: v
                    for k, v in asdict(project).items()
                    if k != "approved_hash"
                    and (project.series is not None or k not in {"series", "episode_number"})
                },
                "images": images,
                "music": music,
                "renderer": 3,
                "timeline": TIMELINE_VERSION,
                **(
                    {"motion": LumReelsRenderer(self.root, project.profile.motion).cache_key}
                    if project.mode == "images"
                    and project.profile.motion not in {"still", "template"}
                    else {}
                ),
                **(
                    {"template_renderer": TemplateSceneRenderer(project.template).cache_key}
                    if project.mode == "images" and project.profile.motion == "template"
                    else {}
                ),
                **(
                    {
                        "actors": (
                            BlenderSceneRenderer(self.root, project)
                            if project.mode == "animation3d"
                            else ActorAnimationRenderer(self.root, project)
                        ).cache_key
                    }
                    if project.mode != "images"
                    else {}
                ),
            }
        )

    def render(self, project, report, cancel, *, preview_only=False):
        self.authorize()
        project.validate(complete=True)
        if not project.approved and not preview_only:
            raise WorkflowError("creation.approval_required")
        renderer = None
        if project.mode == "animation3d":
            BlenderRuntime(self.root).prepare(cancel)
            renderer = BlenderSceneRenderer(self.root, project)
        elif project.mode == "animation2d":
            LumReelsRuntime(self.root).prepare(cancel)
            renderer = ActorAnimationRenderer(self.root, project)
        elif project.profile.motion == "template":
            renderer = TemplateSceneRenderer(project.template)
        elif project.profile.motion != "still":
            LumReelsRuntime(self.root).prepare(cancel)
            renderer = LumReelsRenderer(self.root, project.profile.motion)
        self.store.save(project)
        identity = self.identity(project)
        directory = load_settings(self.root).output_dir / ("creative-" + project.id)
        try:
            return self.load_preview(project)
        except (OSError, ValueError, TypeError, KeyError, WorkflowError):
            pass
        if project.audio.music_path:
            validate_music(project.audio.music_path, cancel)
        cards = self.store.project_dir(project) / "cards"
        cards.mkdir(parents=True, exist_ok=True)
        scenes = []
        for index, scene in enumerate(project.scenes):
            check_cancel(cancel)
            if project.mode != "images":
                scenes.append(
                    ImageScene(
                        str(ASSETS / "animal-cast-2d.png"),
                        scene.narration,
                        scene.narration,
                        duration=scene.duration,
                    )
                )
                continue
            report(
                Progress(
                    "content",
                    percent=round(index * 10 / len(project.scenes)),
                    message="creation.cards",
                    params={"count": index + 1, "total": len(project.scenes)},
                )
            )
            key = signature(
                {
                    "title": scene.title,
                    "visual": scene.visual,
                    "image": file_digest(Path(scene.image)) if scene.image else "",
                    "profile": project.profile.visual_data(),
                    "logo": file_digest(Path(project.profile.logo)) if project.profile.logo else "",
                    "aspect": project.aspect,
                    "size": project.size,
                    "version": 1,
                    "template": project.template,
                    "card_layout": TEMPLATE_LAYOUT_VERSION if project.template != "legacy" else 1,
                    "definition": asdict(template_by_id(project.template))
                    if template_by_id(project.template)
                    else None,
                }
            )
            image = cards / (key[:24] + ".png")
            try:
                meta = json.loads(image.with_suffix(".json").read_text(encoding="utf8"))
                valid_card = meta["key"] == key and meta["sha"] == file_digest(image)
            except (OSError, ValueError, KeyError, TypeError):
                valid_card = False
            if not valid_card:
                temporary = cards / (key[:24] + ".tmp.png")
                try:
                    render_card(project, scene, temporary, scene.image or None)
                    check_cancel(cancel)
                    temporary.replace(image)
                    write_json(image.with_suffix(".json"), {"key": key, "sha": file_digest(image)})
                finally:
                    temporary.unlink(missing_ok=True)
            scenes.append(
                ImageScene(str(image), scene.narration, scene.narration, duration=scene.duration)
            )
        image_project = ImageVideoProject(
            title=project.title,
            scenes=tuple(scenes),
            scene_rect=ImageRect(0, 0, 100, 100),
            aspect=project.aspect,
            size=project.size,
            language=project.language,
            gap=0,
            audio=replace(project.audio, music_path="", mute_original=False, original_volume=1),
        )
        # One project owns this directory; intermediate completion must not enter History.
        base_key = signature(
            {
                "project": asdict(image_project),
                "timeline": TIMELINE_VERSION,
                "cards": [file_digest(Path(scene.image)) for scene in image_project.scenes],
                **({"renderer": renderer.cache_key} if renderer else {}),
            }
        )
        result = None
        try:
            base_state = json.loads(
                (directory / "creative-base-state.json").read_text(encoding="utf8")
            )
            base = load_job(directory, manifest_name="creative-base.json")
            if (
                base_state["identity"] == base_key
                and base_state["sha"] == file_digest(base.video_path)
                and base_state["segments_sha"] == file_digest(base.json_path)
            ):
                # Keep every approved revision immutable, including when only post/music changes.
                previous = base.video_path.parent
                revision = directory / "revisions" / f"{time_ns()}-{uuid4().hex[:8]}"
                revision.mkdir(parents=True)
                for path in [
                    base.video_path,
                    base.json_path,
                    *previous.glob("asset-*.png"),
                    *(
                        previous / name
                        for name in (
                            "project.json",
                            "schedule.json",
                            "captioned.mp4",
                            "caption-state.json",
                        )
                    ),
                ]:
                    check_cancel(cancel)
                    if path.is_file():
                        shutil.copyfile(path, revision / path.name)
                video = revision / base.video_path.name
                result = replace(
                    base,
                    video_path=video,
                    export_path=video,
                    json_path=revision / base.json_path.name,
                    subtitle_path=revision / "subtitles.srt",
                    info=replace(base.info, url=str(video), local_path=str(video)),
                )
        except (OSError, ValueError, KeyError, TypeError, WorkflowError):
            pass
        if result is None:
            result = self.images.export(
                image_project,
                directory,
                lambda event: report(
                    replace(event, percent=10 + round((event.percent or 0) * 0.7))
                ),
                cancel,
                commit=False,
                scene_cache=self.store.project_dir(project) / "rendered-scenes",
                **({"renderer": renderer} if renderer else {}),
            )
            base_segments = result.video_path.parent / "base-segments.json"
            write_json(base_segments, [asdict(cue) for cue in result.segments])
            result = replace(result, json_path=base_segments)
            write_manifest(result, "rendered", manifest_name="creative-base.json")
            write_json(
                directory / "creative-base-state.json",
                {
                    "identity": base_key,
                    "sha": file_digest(result.video_path),
                    "segments_sha": file_digest(base_segments),
                },
            )
        cues = timed_captions(result.segments)
        revision = result.video_path.parent
        rendered = revision / "captioned.mp4"
        with stage_slot("export", cancel, report, "content"):
            return self._finish_render(
                project,
                result,
                cues,
                revision,
                rendered,
                identity,
                directory,
                scenes[0].image,
                report,
                cancel,
            )

    def _finish_render(
        self, project, result, cues, revision, rendered, identity, directory, cover, report, cancel
    ):
        caption_key = signature(
            {
                "video": file_digest(result.video_path),
                "cues": [asdict(cue) for cue in cues],
                "version": 2,
            }
        )
        try:
            caption_state = json.loads((revision / "caption-state.json").read_text(encoding="utf8"))
            caption_ready = caption_state["identity"] == caption_key and caption_state[
                "sha"
            ] == file_digest(rendered)
        except (OSError, ValueError, TypeError, KeyError):
            caption_ready = False
        if not caption_ready:
            self._burn(
                result,
                cues,
                rendered,
                report,
                cancel,
                **({"fps": 30} if project.mode != "images" else {}),
            )
            write_json(
                revision / "caption-state.json",
                {"identity": caption_key, "sha": file_digest(rendered)},
            )
        if project.audio.music_path:
            mixed = revision / "video-with-music.mp4"
            export_audio(
                rendered,
                None,
                mixed,
                replace(
                    project.audio, generate_voice=False, mute_original=False, original_volume=1
                ),
                cancel,
                lambda n: report(
                    Progress("content", percent=92 + round(n * 0.05), message="creation.music")
                ),
            )
            rendered = mixed
        check_cancel(cancel)
        if abs(media_duration(rendered) - result.info.duration) > 0.2:
            raise WorkflowError("image_video.timing_failed")
        if self.identity(project) != identity:
            raise WorkflowError("image_video.input_changed")
        write_json(revision / "creation.json", {"kind": "creative-v1", "project": asdict(project)})
        if project.mode != "images":
            import av

            with av.open(str(rendered)) as media:
                next(media.decode(video=0)).to_image().save(revision / "cover.png")
        else:
            shutil.copyfile(cover, revision / "cover.png")
        write_json(revision / "segments.json", [asdict(cue) for cue in cues])
        (revision / "subtitles.srt").write_text(render_srt(cues), encoding="utf8")
        (revision / "transcript.txt").write_text(
            "\n".join(s.narration for s in project.scenes), encoding="utf8"
        )
        (revision / "post.txt").write_text(
            project.title + "\n\n" + project.caption + "\n\n" + project.hashtags, encoding="utf8"
        )
        result = replace(
            result,
            export_path=rendered,
            segments=cues,
            json_path=revision / "segments.json",
            options=replace(
                result.options,
                embed_subtitles=True,
                subtitle_style="overlay",
                audio=replace(
                    project.audio, generate_voice=False, mute_original=False, original_volume=1
                ),
            ),
        )
        self.authorize()
        write_manifest(result, "preview", manifest_name="preview.json")
        write_json(
            directory / "creative-preview-state.json",
            {"identity": identity, "sha": file_digest(rendered)},
        )
        report(Progress("content", percent=100, message="creation.preview_ready"))
        return result

    @staticmethod
    def _burn(result, cues, rendered, report, cancel, *, fps=None):
        burn_subtitles(
            result.video_path,
            cues,
            rendered,
            cancel,
            style="overlay",
            fps=fps,
            on_progress=lambda n: report(
                Progress("content", percent=80 + round(n * 0.12), message="creation.rendering")
            ),
        )

    def load_preview(self, project):
        try:
            directory = load_settings(self.root).output_dir / ("creative-" + project.id)
            result = load_job(directory, manifest_name="preview.json")
            state = json.loads(
                (directory / "creative-preview-state.json").read_text(encoding="utf8")
            )
            if (
                state["identity"] != self.identity(project)
                or file_digest(result.export_path) != state["sha"]
                or not result.segments
                or result.subtitle_path is None
                or not result.subtitle_path.is_file()
                or not all(
                    (result.export_path.parent / name).is_file()
                    for name in ("creation.json", "post.txt", "transcript.txt", "cover.png")
                )
            ):
                raise WorkflowError("creation.preview_stale")
            return result
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise WorkflowError("creation.preview_stale") from error

    def restore_preview(self, project):
        try:
            return self.load_preview(project)
        except (OSError, ValueError, KeyError, TypeError, WorkflowError):
            return None

    def finalize(self, project, report, cancel):
        self.authorize()
        project.validate(complete=True)
        if not project.approved:
            raise WorkflowError("creation.approval_required")
        check_cancel(cancel)
        result = self.load_preview(project)
        for platform in PLATFORMS:
            if not draft_path(result.output_dir, platform).exists():
                save_draft(
                    result.output_dir,
                    PostDraft(
                        platform,
                        project.caption or project.title,
                        normalize_hashtags(project.hashtags),
                    ),
                )
        write_json(
            result.export_path.parent / "final-approval.json",
            {
                "script_hash": project.approved_hash,
                "render_identity": self.identity(project),
                "video_sha": file_digest(result.export_path),
                "approved_at": utc_now(),
            },
        )
        self.authorize()
        check_cancel(cancel)
        write_manifest(result, "completed")
        return result
