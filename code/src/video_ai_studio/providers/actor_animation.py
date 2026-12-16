"""Render trusted SVG actor rigs; AI supplies validated action data, never code."""

import html
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import av

from video_ai_studio.domain.creation import signature
from video_ai_studio.domain.creative_templates import template_by_id
from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.media.actor_stages import actor_scenery
from video_ai_studio.media.probe import media_duration
from video_ai_studio.providers.lumreels import COMMIT, LumReelsRuntime, private_env, run_owned

ASSETS = Path(__file__).resolve().parents[1] / "assets"


class ActorAnimationRenderer:
    def __init__(self, root, project, *, runtime=None):
        project.validate(complete=True)
        if project.mode != "animation2d":
            raise WorkflowError("animation.invalid")
        self.project = project
        selected = template_by_id(project.template)
        self.stage = selected.stage if selected and selected.mode == "animation2d" else "garden"
        self.scenery = actor_scenery(self.stage)
        self.runtime = Path(runtime) if runtime else LumReelsRuntime(root).directory
        self.template = (ASSETS / "animal-stage-2d.html").read_text(encoding="utf8")
        self.cache_key = {
            "renderer": "actor-rig-2d",
            "commit": COMMIT,
            "version": 1,
            "template": signature(self.template),
            "scenery": signature(self.scenery),
            "stage": self.stage,
            "direction": signature(
                {
                    **({"names": project.series.names} if project.series else {}),
                    "title": project.title,
                    "language": project.language,
                    "scenes": [
                        {"title": s.title, "actions": [vars(a) for a in s.actions]}
                        for s in project.scenes
                    ],
                }
            ),
        }

    def scene_html(self, scene_index, seconds, width, height):
        if type(scene_index) is not int or not 0 <= scene_index < len(self.project.scenes):
            raise WorkflowError("animation.invalid")
        scene = self.project.scenes[scene_index]
        eaten_before = any(
            a.actor == "pig" and a.action == "eat"
            for s in self.project.scenes[:scene_index]
            for a in s.actions
        )
        plan = {
            "initial_food": 0 if eaten_before else 4,
            "scenes": [
                {
                    "start": 0,
                    "end": seconds,
                    "title": scene.title[:40],
                    "actions": [vars(a) for a in scene.actions],
                }
            ],
        }
        # Replacements are simultaneous: user text cannot introduce another placeholder.
        import re

        values = {
            "__SCENERY__": self.scenery,
            "__WIDTH__": str(width),
            "__HEIGHT__": str(height),
            "__SECONDS__": str(seconds),
            "__TITLE__": html.escape(self.project.title[:36]),
            "__CAST__": "Duck · Pig · Dog" if self.project.language == "en" else "Vịt · Heo · Chó",
            "__FOOTER__": "2D cartoon" if self.project.language == "en" else "Hoạt hình 2D",
            "__DUCK__": "RED-BLACK DUCK" if self.project.language == "en" else "VỊT ĐỎ ĐEN",
            "__PIG__": "BLACK PIG" if self.project.language == "en" else "HEO ĐEN",
            "__DOG__": "GOLDEN DOG" if self.project.language == "en" else "CHÓ VÀNG",
            "__PLAN__": json.dumps(plan, ensure_ascii=True)
            .replace("<", "\\u003c")
            .replace(">", "\\u003e"),
        }
        if self.project.series is not None:
            names = self.project.series.names
            for actor in ("duck", "pig", "dog"):
                label = names[actor]
                values["__" + actor.upper() + "__"] = html.escape(
                    label if len(label) <= 18 else label[:17] + "…"
                )
            values["__CAST__"] = html.escape(" · ".join(names.values())[:60])
        return re.sub("|".join(map(re.escape, values)), lambda m: values[m[0]], self.template)

    def render(self, image, audio, frames, output, cancel, report=None, *, scene_index=0):
        if type(frames) is not int or frames <= 0 or not audio:
            raise WorkflowError("animation.invalid")
        check_cancel(cancel)
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        width = self.project.size
        height = round(width * 16 / 9 / 2) * 2
        seconds = frames / 30
        with TemporaryDirectory(prefix=".actors-", dir=output.parent) as temporary:
            scene = Path(temporary).resolve()
            (scene / "index.html").write_text(
                self.scene_html(scene_index, seconds, width, height), encoding="utf8"
            )
            voice = scene / "voice.wav"
            shutil.copyfile(audio, voice)
            rendered = scene / "out.mp4"
            run_owned(
                [
                    self.runtime / "node/node.exe",
                    self.runtime / "app/engine/render.mjs",
                    scene,
                    "-o",
                    rendered,
                    "--audio",
                    voice,
                    "--quality",
                    "draft",
                ],
                scene,
                private_env(self.runtime, scene=scene),
                cancel,
                report,
            )
            check_cancel(cancel)
            if not rendered.is_file() or abs(media_duration(rendered) - seconds) > 0.15:
                raise WorkflowError("motion.invalid_output")
            with av.open(str(rendered)) as media:
                if (
                    not media.streams.video
                    or not media.streams.audio
                    or (media.streams.video[0].width, media.streams.video[0].height)
                    != (width, height)
                ):
                    raise WorkflowError("motion.invalid_output")
            rendered.replace(output)
        if report:
            report(100)
