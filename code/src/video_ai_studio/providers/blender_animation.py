"""Isolated pinned Blender runtime and trusted, data-driven 3D scene rendering."""

import json
import os
import shutil
import stat
from dataclasses import asdict
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from threading import Event, Lock
from zipfile import ZipFile

import av

from video_ai_studio.domain.creation import signature
from video_ai_studio.domain.creative_templates import template_by_id
from video_ai_studio.domain.workflow import Cancelled, Progress, WorkflowError, check_cancel
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable
from video_ai_studio.providers.lumreels import _rename_runtime, run_owned
from video_ai_studio.providers.piper_speech import download_asset, supported_platform
from video_ai_studio.providers.voice_library import VoiceAsset
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.jobs import write_json

VERSION = "4.5.3"
ARCHIVE_ROOT = "blender-4.5.3-windows-x64"
ARCHIVE = VoiceAsset(
    ARCHIVE_ROOT + ".zip",
    "https://download.blender.org/release/Blender4.5/" + ARCHIVE_ROOT + ".zip",
    "6b657c8bdd3a7b65b07b9e1ae17eb4be7dd4aa23121da7f3d3354fc2551330a7",
    400100678,
)
WORKER = Path(__file__).resolve().parents[1] / "assets/blender-scene-worker.py"
_install_lock = Lock()


def private_env(runtime):
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "LOCALAPPDATA",
        }
    }
    env["PATH"] = os.pathsep.join(
        (str(runtime), str(Path(os.environ.get("WINDIR", "C:/Windows")) / "System32"))
    )
    for name, subfolder in (
        ("BLENDER_USER_CONFIG", "config"),
        ("BLENDER_USER_SCRIPTS", "scripts"),
        ("BLENDER_USER_DATAFILES", "datafiles"),
    ):
        env[name] = str(Path(runtime) / "private" / subfolder)
    return env


def extract(archive, folder, cancel):
    folder = Path(folder).resolve()
    with ZipFile(archive) as bundle:
        entries, names = bundle.infolist(), set()
        if len(entries) > 40000 or sum(e.file_size for e in entries) > 4 * 1024**3:
            raise WorkflowError("blender.integrity")
        for entry in entries:
            check_cancel(cancel)
            path = PurePosixPath(entry.filename)
            if (
                path.is_absolute()
                or not path.parts
                or path.parts[0] != ARCHIVE_ROOT
                or any(c in entry.orig_filename for c in "\\:\x00")
                or ".." in path.parts
                or any(p.endswith((".", " ")) for p in path.parts)
                or stat.S_ISLNK(entry.external_attr >> 16)
                or str(path).casefold() in names
            ):
                raise WorkflowError("blender.integrity")
            names.add(str(path).casefold())
            target = folder.joinpath(*path.parts[1:]).resolve()
            if not target.is_relative_to(folder):
                raise WorkflowError("blender.integrity")
            if entry.is_dir() or target == folder:
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(entry) as src, target.open("xb") as dst:
                    while block := src.read(1024 * 1024):
                        check_cancel(cancel)
                        dst.write(block)


def render_frames(runtime, request, directory, cancel, progress=None):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    request = {**request, "output": str(directory)}
    write_json(directory / "request.json", request)
    try:
        run_owned(
            [
                Path(runtime) / "blender.exe",
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "12",
                "--python",
                WORKER,
                "--",
                "--request",
                directory / "request.json",
            ],
            directory,
            private_env(runtime),
            cancel,
            progress,
            timeout=3600,
        )
    except WorkflowError as error:
        if error.key in {"motion.failed", "motion.timeout"}:
            raise WorkflowError(
                "blender.failed", detail=error.params.get("detail", error.key)
            ) from error
        raise
    check_cancel(cancel)
    paths = sorted(directory.glob("frame-*.png"))
    if len(paths) != len(request["times"]):
        raise WorkflowError("blender.output")
    return paths


class BlenderRuntime:
    def __init__(self, root):
        self.root = Path(root)
        self.directory = self.root / "runtimes" / ("blender-" + VERSION)

    def installed(self):
        try:
            state = json.loads((self.directory / "installed.json").read_text(encoding="utf8"))
            return (
                state["version"] == VERSION
                and state.get("archive_sha") == ARCHIVE.sha256
                and state.get("smoke_rendered") is True
                and isinstance(state.get("exe_sha"), str)
                and len(state["exe_sha"]) == 64
                and (self.directory / "blender.exe").is_file()
            )
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def prepare(self, cancel):
        check_cancel(cancel)
        if not supported_platform():
            raise WorkflowError("blender.platform")
        if not self.installed():
            raise WorkflowError("blender.not_installed")
        state = json.loads((self.directory / "installed.json").read_text(encoding="utf8"))
        if state.get("exe_sha") != file_digest(self.directory / "blender.exe"):
            raise WorkflowError("blender.integrity")

    def install(self, report, cancel):
        try:
            with network_policy().operation(cancel):
                return self._install(report, cancel)
        except WorkflowError as error:
            key = {
                "voices.integrity": "blender.integrity",
                "voices.download_failed": "blender.download",
            }.get(error.key)
            if key:
                raise WorkflowError(key) from error
            raise

    def _install(self, report, cancel):
        network_policy().require_internet()
        if not supported_platform():
            raise WorkflowError("blender.platform")
        while not _install_lock.acquire(timeout=0.1):
            check_cancel(cancel)
        try:
            if self.installed():
                try:
                    self.prepare(cancel)
                    return True
                except Cancelled:
                    raise
                except WorkflowError:
                    pass
            base = self.directory.parent.resolve()
            base.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(base).free < 6 * 1024**3:
                raise WorkflowError("blender.disk")
            archive = download_asset(
                ARCHIVE,
                self.root / "cache/blender-downloads",
                lambda n: report(
                    Progress(
                        "content",
                        percent=round(n * 75 / ARCHIVE.size),
                        message="blender.downloading",
                    )
                ),
                cancel,
            )
            with TemporaryDirectory(prefix="blender-stage-", dir=base) as temporary:
                stage = Path(temporary).resolve()
                if not stage.is_relative_to(base):
                    raise WorkflowError("blender.integrity")
                report(Progress("content", percent=76, message="blender.extracting"))
                extract(archive, stage, cancel)
                report(Progress("content", percent=88, message="blender.testing"))
                render_frames(
                    stage,
                    {
                        "stage": "garden",
                        "width": 160,
                        "height": 284,
                        "duration": 1,
                        "times": [0],
                        "actions": [{"actor": "duck", "action": "point"}],
                        "initial_food": 4,
                    },
                    stage / "smoke",
                    cancel,
                )
                write_json(
                    stage / "installed.json",
                    {
                        "version": VERSION,
                        "archive_sha": ARCHIVE.sha256,
                        "exe_sha": file_digest(stage / "blender.exe"),
                        "smoke_rendered": True,
                    },
                )
                check_cancel(cancel)
                destination = self.directory.resolve()
                if not destination.is_relative_to(base):
                    raise WorkflowError("blender.integrity")
                backup = base / ("blender-old-" + __import__("uuid").uuid4().hex[:8])
                if destination.exists():
                    _rename_runtime(destination, backup, cancel)
                try:
                    _rename_runtime(stage, destination, cancel)
                except BaseException:
                    if backup.exists() and not destination.exists():
                        _rename_runtime(backup, destination, Event())
                    raise
            report(Progress("content", percent=100, message="blender.ready"))
            return True
        finally:
            _install_lock.release()


class BlenderSceneRenderer:
    def __init__(self, root, project, *, runtime=None):
        project.validate(complete=True)
        if project.mode != "animation3d":
            raise WorkflowError("animation.invalid")
        self.project = project
        self.runtime = Path(runtime) if runtime else BlenderRuntime(root).directory
        template = template_by_id(project.template)
        self.stage = template.stage if template and template.mode == "animation3d" else "garden"
        self.cache_key = {
            "renderer": "blender-3d-actors",
            "version": VERSION,
            "worker": file_digest(WORKER),
            "stage": self.stage,
            "direction": signature(
                {"scenes": [asdict(s) for s in project.scenes], "size": project.size}
            ),
        }

    def request(self, scene_index, times):
        if type(scene_index) is not int or not 0 <= scene_index < len(self.project.scenes):
            raise WorkflowError("animation.invalid")
        scene = self.project.scenes[scene_index]
        times = list(times)
        eaten = any(
            a.actor == "pig" and a.action == "eat"
            for s in self.project.scenes[:scene_index]
            for a in s.actions
        )
        return {
            "stage": self.stage,
            "width": self.project.size,
            "height": round(self.project.size * 16 / 9 / 2) * 2,
            "duration": scene.duration or max(times, default=0) + 1 / 30,
            "times": list(times),
            "actions": [asdict(a) for a in scene.actions],
            "initial_food": 0 if eaten else 4,
        }

    def render(self, image, audio, frames, output, cancel, report=None, *, scene_index=0):
        if type(frames) is not int or frames <= 0 or not audio:
            raise WorkflowError("animation.invalid")
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        seconds = frames / 30
        with TemporaryDirectory(prefix=".blender-", dir=output.parent) as temporary:
            directory = Path(temporary)
            request = self.request(scene_index, (i / 30 for i in range(frames)))
            request["duration"] = seconds
            render_frames(
                self.runtime,
                request,
                directory,
                cancel,
                lambda n: report(round(n * 0.85)) if report else None,
            )
            rendered = directory / "out.mp4"
            _run_export(
                [
                    ffmpeg_executable(),
                    "-nostdin",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-framerate",
                    "30",
                    "-i",
                    str(directory / "frame-%06d.png"),
                    "-i",
                    str(Path(audio).resolve()),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-frames:v",
                    str(frames),
                    "-t",
                    str(seconds),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "fast",
                    "-crf",
                    "20",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-af",
                    "apad",
                    "-movflags",
                    "+faststart",
                    str(rendered),
                ],
                rendered,
                cancel,
                on_progress=(lambda n: report(85 + round(n * 0.15))) if report else None,
                duration=seconds,
            )
            if abs(media_duration(rendered) - seconds) > 0.15:
                raise WorkflowError("blender.output")
            with av.open(str(rendered)) as media:
                if not media.streams.audio or (
                    media.streams.video[0].width,
                    media.streams.video[0].height,
                ) != (request["width"], request["height"]):
                    raise WorkflowError("blender.output")
            rendered.replace(output)
        if report:
            report(100)
