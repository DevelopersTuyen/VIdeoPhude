"""Optional pinned LumReels runtime. Only application-owned scene templates execute."""

import json
import os
import queue
import re
import shutil
import stat
import subprocess
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import monotonic
from uuid import uuid4
from zipfile import ZipFile

from PIL import Image, ImageDraw

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.media.probe import media_duration
from video_ai_studio.providers.guest_browser import _stop, browser_executable
from video_ai_studio.providers.piper_speech import download_asset, supported_platform
from video_ai_studio.providers.voice_library import VoiceAsset
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.jobs import write_json

COMMIT = "161897ab2cf90f7e1396f157bd9ce6e8d2ad0d75"
VERSION = "0.5.0-161897ab"
ASSETS = (
    VoiceAsset(
        "node-v24.24.0-win-x64.zip",
        "https://nodejs.org/dist/v24.24.0/node-v24.24.0-win-x64.zip",
        "97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc",
        37858374,
    ),
    VoiceAsset(
        "lumreels.zip",
        "https://codeload.github.com/lumtekvn/lumreels/zip/" + COMMIT,
        "44b1787fdc55361ef791dd476d28ae83c052f511793299deb99402b7af470f87",
        16385529,
    ),
    VoiceAsset(
        "ffmpeg-9.0.2-essentials_build.zip",
        "https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.0.2-essentials_build.zip",
        "60f467265b1e312373dbcd92200c2618a74850f98d3d078e94296bb3fa2047ba",
        114768076,
    ),
)
MODES = ("still", "pan_zoom", "slide", "float")
_install_lock = Lock()
CRITICAL_FILES = (
    "node/node.exe",
    "media/bin/ffmpeg.exe",
    "media/bin/ffprobe.exe",
    "app/package-lock.json",
    "app/engine/render.mjs",
    "app/engine/lib.mjs",
    "app/engine/sandbox.mjs",
    "app/engine/runtime/scene.js",
    "app/node_modules/hyperframes/bin/hyperframes.mjs",
)


def _rename_runtime(source, destination, cancel):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source.parent != destination.parent or source == destination:
        raise WorkflowError("motion.integrity")
    deadline = monotonic() + 12
    while True:
        check_cancel(cancel)
        try:
            source.rename(destination)
            return
        except PermissionError as error:
            if monotonic() >= deadline:
                raise WorkflowError("motion.install_locked") from error
            cancel.wait(0.25)


def unpack(archive, folder, cancel):
    """Only known pinned archives; reject traversal, links and Windows special paths."""
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as source:
        entries = source.infolist()
        if len(entries) > 25000 or sum(e.file_size for e in entries) > 1024**3:
            raise WorkflowError("motion.integrity")
        for entry in entries:
            check_cancel(cancel)
            raw_name = entry.orig_filename
            path = PurePosixPath(entry.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in raw_name
                or "\x00" in raw_name
                or any(":" in part or part.endswith((".", " ")) for part in path.parts)
                or stat.S_ISLNK(entry.external_attr >> 16)
            ):
                raise WorkflowError("motion.integrity")
            target = folder.joinpath(*path.parts[1:]).resolve()
            if not target.is_relative_to(folder):
                raise WorkflowError("motion.integrity")
            if entry.is_dir() or target == folder:
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with source.open(entry) as src, target.open("wb") as dst:
                    while block := src.read(1024 * 1024):
                        check_cancel(cancel)
                        dst.write(block)


def private_env(runtime, *, scene=None):
    """Do not forward model/API secrets, npm credentials or browser profile flags."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "LOCALAPPDATA",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
        }
    }
    runtime = Path(runtime).resolve()
    env.update(
        PATH=os.pathsep.join(
            [
                str(runtime / "media/bin"),
                str(runtime / "node"),
                str(Path(os.environ.get("WINDIR", "C:/Windows")) / "System32"),
            ]
        ),
        HYPERFRAMES_FFMPEG_PATH=str(runtime / "media/bin/ffmpeg.exe"),
        HYPERFRAMES_FFPROBE_PATH=str(runtime / "media/bin/ffprobe.exe"),
        LUMREELS_HOME=str(runtime / "private"),
        VIDEOAI_FONTCHECK="0",
        LUMREELS_HF_SLOTS="1",
        HYPERFRAMES_NO_TELEMETRY="1",
        HYPERFRAMES_NO_UPDATE_CHECK="1",
        HYPERFRAMES_SKIP_SKILLS="1",
        DO_NOT_TRACK="1",
        NPM_CONFIG_USERCONFIG=str(runtime / "user.npmrc"),
        NPM_CONFIG_GLOBALCONFIG=str(runtime / "global.npmrc"),
        NPM_CONFIG_CACHE=str(runtime / "npm-cache"),
        NPM_CONFIG_REGISTRY="https://registry.npmjs.org",
    )
    if scene is not None:
        env.update(
            LUMREELS_JAIL=str(Path(scene).resolve()),
            LUMREELS_RESTRICT="all",
            HYPERFRAMES_BROWSER_PATH=str(browser_executable()),
        )
    return env


def run_owned(args, cwd, env, cancel, progress=None, *, timeout=1800):
    """Drain bounded output while cancellation can terminate this process tree only."""
    check_cancel(cancel)
    messages = queue.Queue(maxsize=1000)
    process = subprocess.Popen(
        [str(a) for a in args],
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf8",
        errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )

    def read():
        for line in process.stdout:
            try:
                messages.put_nowait(line[:2000])
            except queue.Full:
                pass

    reader = Thread(target=read, daemon=True)
    reader.start()
    started, tail = monotonic(), ""
    try:
        while process.poll() is None or not messages.empty():
            check_cancel(cancel)
            if monotonic() - started > timeout:
                raise WorkflowError("motion.timeout")
            try:
                line = messages.get(timeout=0.1)
            except queue.Empty:
                continue
            tail = (tail + line)[-4000:]
            match = re.search(r"render\s+(\d+)%", line)
            if match and progress:
                progress(min(99, int(match[1])))
        if process.wait() != 0:
            raise WorkflowError("motion.failed", detail=tail[-1200:])
    finally:
        _stop(process, tree=True)
        reader.join(timeout=3)
        process.stdout.close()


def scene_html(width, height, seconds, mode):
    if mode not in MODES[1:]:
        raise WorkflowError("motion.invalid")
    # All dynamic values are validated numbers or this fixed enum. User text remains baked PNG.
    transform = {
        "pan_zoom": "'scale('+(1+0.045*p)+')'",
        "slide": "'scale(1.055) translateX('+(-1.8+3.6*p)+'%)'",
        "float": "'scale(1.04) translateY('+(Math.sin(p*Math.PI*2)*0.8)+'%)'",
    }[mode]
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;overflow:hidden;background:#08121f}}#root{{position:relative;width:{width}px;height:{height}px;overflow:hidden}}
#frame{{position:absolute;width:100%;height:100%;object-fit:cover;transform-origin:center}}
</style></head><body><div id="root" data-composition-id="main" data-duration="{seconds:.6f}" data-width="{width}" data-height="{height}">
<img id="frame" src="./frame.png"></div><script src="./lib/vendor/gsap.min.js"></script><script src="./lib/runtime/scene.js"></script>
<script>VideoScene.define({{duration:{seconds:.6f},fps:30,width:{width},height:{height},render(t){{
const p=Math.max(0,Math.min(1,t/{seconds:.6f}));document.getElementById('frame').style.transform={transform};
}}}});</script></body></html>'''


class LumReelsRuntime:
    def __init__(self, root):
        self.root = Path(root)
        self.directory = self.root / "runtimes" / ("lumreels-" + VERSION)

    def installed(self):
        try:
            marker = json.loads((self.directory / "installed.json").read_text(encoding="utf8"))
            return (
                marker["commit"] == COMMIT
                and set(marker["files"]) == set(CRITICAL_FILES)
                and all((self.directory / p).is_file() for p in marker["files"])
            )
        except (OSError, ValueError, TypeError, KeyError):
            return False

    def prepare(self, cancel):
        if not supported_platform():
            raise WorkflowError("motion.platform")
        if not self.installed():
            raise WorkflowError("motion.not_installed")
        marker = json.loads((self.directory / "installed.json").read_text(encoding="utf8"))
        for name, expected in marker["files"].items():
            check_cancel(cancel)
            path = (self.directory / name).resolve()
            if not path.is_relative_to(self.directory.resolve()) or file_digest(path) != expected:
                raise WorkflowError("motion.integrity")
        browser_executable()

    def install(self, report, cancel):
        try:
            with network_policy().operation(cancel):
                return self._install(report, cancel)
        except WorkflowError as error:
            key = {
                "voices.integrity": "motion.integrity",
                "voices.download_failed": "motion.download_failed",
            }.get(error.key)
            if key:
                raise WorkflowError(key) from error
            raise

    def _install(self, report, cancel):
        network_policy().require_internet()
        if not supported_platform():
            raise WorkflowError("motion.platform")
        while not _install_lock.acquire(timeout=0.1):
            check_cancel(cancel)
        try:
            if self.installed():
                try:
                    self.prepare(cancel)
                    return True
                except WorkflowError:
                    pass
            base = self.directory.parent.resolve()
            base.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(base).free < 2 * 1024**3:
                raise WorkflowError("motion.disk")
            browser_executable()
            with TemporaryDirectory(prefix="lum-", dir=base) as temporary:
                stage = Path(temporary).resolve()
                total = sum(a.size for a in ASSETS)
                done = 0
                for asset, name in zip(ASSETS, ("node", "app", "media"), strict=True):
                    report(Progress("content", message="motion.downloading"))
                    archive = download_asset(
                        asset,
                        self.root / "cache/lumreels-downloads",
                        lambda n: report(
                            Progress(
                                "content",
                                percent=round((done + n) * 60 / total),
                                message="motion.downloading",
                            )
                        ),
                        cancel,
                    )
                    unpack(archive, stage / name, cancel)
                    done += asset.size
                lock = json.loads((stage / "app/package-lock.json").read_text(encoding="utf8"))
                for package in lock["packages"].values():
                    if package.get("resolved") and not package["resolved"].startswith(
                        "https://registry.npmjs.org/"
                    ):
                        raise WorkflowError("motion.integrity")
                for name in ("user.npmrc", "global.npmrc"):
                    (stage / name).write_text("", encoding="utf8")
                report(Progress("content", message="motion.installing"))
                env = private_env(stage)
                run_owned(
                    [
                        stage / "node/node.exe",
                        stage / "node/node_modules/npm/bin/npm-cli.js",
                        "ci",
                        "--ignore-scripts",
                        "--no-audit",
                        "--no-fund",
                    ],
                    stage / "app",
                    env,
                    cancel,
                )
                run_owned(
                    [stage / "node/node.exe", stage / "app/engine/setup.mjs"],
                    stage / "app",
                    env,
                    cancel,
                )
                report(Progress("content", message="motion.testing"))
                probe = stage / "check.png"
                image = Image.new("RGB", (480, 480), "#126b91")
                ImageDraw.Draw(image).rectangle((180, 100, 330, 390), fill="white")
                image.save(probe)
                renderer = LumReelsRenderer(self.root, "pan_zoom", runtime=stage)
                renderer.render(probe, None, 15, stage / "check.mp4", cancel)
                # Never replace a prior runtime; incomplete folders are retained for diagnosis.
                destination = self.directory.resolve()
                if not destination.is_relative_to(base) or not stage.is_relative_to(base):
                    raise WorkflowError("motion.integrity")
                backup = base / ("old-" + uuid4().hex[:8])
                if destination.exists():
                    _rename_runtime(destination, backup, cancel)
                try:
                    # A scanner can briefly hold newly executed binaries after the smoke test.
                    _rename_runtime(stage, destination, cancel)
                except BaseException:
                    if backup.exists() and not destination.exists():
                        _rename_runtime(backup, destination, Event())
                    raise
                write_json(
                    destination / "installed.json",
                    {
                        "commit": COMMIT,
                        "files": {p: file_digest(destination / p) for p in CRITICAL_FILES},
                    },
                )
            report(Progress("content", percent=100, message="motion.ready"))
            return True
        finally:
            _install_lock.release()


class LumReelsRenderer:
    def __init__(self, root, mode, *, runtime=None):
        if mode not in MODES[1:]:
            raise WorkflowError("motion.invalid")
        self.runtime = Path(runtime) if runtime else LumReelsRuntime(root).directory
        self.mode = mode
        self.cache_key = {"renderer": "lumreels", "commit": COMMIT, "mode": mode, "template": 1}

    def render(self, image, audio, frames, output, cancel, report=None, *, scene_index=0):
        if type(frames) is not int or frames <= 0:
            raise WorkflowError("motion.invalid")
        check_cancel(cancel)
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".motion-", dir=output.parent) as temporary:
            scene = Path(temporary).resolve()
            shutil.copyfile(image, scene / "frame.png")
            with Image.open(scene / "frame.png") as png:
                width, height = png.size
            seconds = frames / 30
            (scene / "index.html").write_text(
                scene_html(width, height, seconds, self.mode), encoding="utf8"
            )
            voice = scene / "voice.wav"
            if audio:
                shutil.copyfile(audio, voice)
            else:
                import wave

                with wave.open(str(voice), "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(24000)
                    wav.writeframes(bytes(round(seconds * 24000) * 2))
            # Explicit audio prevents all built-in TTS/API paths in the upstream renderer.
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
            import av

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
