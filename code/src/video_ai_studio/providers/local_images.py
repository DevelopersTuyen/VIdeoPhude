"""Pinned, optional local image generation; no cloud calls or Python ML installation."""

import json
import os
import queue
import re
import shutil
import stat
import subprocess
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import monotonic
from zipfile import ZipFile

from PIL import Image, ImageStat

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.guest_browser import _stop
from video_ai_studio.providers.piper_speech import download_asset, file_hash, supported_platform
from video_ai_studio.providers.voice_library import VoiceAsset
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.jobs import write_json

VERSION = "1247-bb5af6a"
MODEL_REVISION = "4645d8bc6a8e6b106d21606d63e8460cdad4f1a6"
MODEL = VoiceAsset(
    "DreamShaper8_LCM.safetensors",
    f"https://huggingface.co/Lykon/dreamshaper-8-lcm/resolve/{MODEL_REVISION}/DreamShaper8_LCM.safetensors",
    "a4f3e1526c5dc4fcbe342f5c410d83ae202c7a415fcefcbb92e0f93fcd0a87c3",
    2133804992,
)
CPU = VoiceAsset(
    "sd-cpu.zip",
    "https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1247-bb5af6a/sd-master-bb5af6a-bin-win-cpu-x64.zip",
    "01bb986dbeeadded7592326d5444922abb2e757066c0cd34a191175021441a58",
    20659824,
)
VULKAN = VoiceAsset(
    "sd-vulkan.zip",
    "https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1247-bb5af6a/sd-master-bb5af6a-bin-win-vulkan-x64.zip",
    "e7eb629d08ba95cb8352e4262e6c11f9151db61631c83619287dc916ca7cb59e",
    32690540,
)
_install_lock = Lock()


def settings(root):
    try:
        data = json.loads(
            (Path(root) / "cache/local-image-settings.json").read_text(encoding="utf8")
        )
        if data["device"] not in {"cpu", "vulkan"} or data["steps"] not in {4, 6, 8}:
            raise ValueError()
        return {"device": data["device"], "steps": data["steps"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {"device": "cpu", "steps": 6}


def save_settings(root, device, steps):
    if device not in {"cpu", "vulkan"} or type(steps) is not int or steps not in {4, 6, 8}:
        raise WorkflowError("art.invalid")
    folder = Path(root) / "cache"
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / "local-image-settings.json", {"device": device, "steps": steps})


def extract(archive, folder, cancel):
    folder.mkdir(parents=True, exist_ok=True)
    base = folder.resolve()
    with ZipFile(archive) as bundle:
        entries = bundle.infolist()
        if len(entries) > 500 or sum(e.file_size for e in entries) > 350 * 1024**2:
            raise WorkflowError("art.integrity")
        for entry in entries:
            check_cancel(cancel)
            path = PurePosixPath(entry.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or any(c in entry.orig_filename for c in "\\:\x00")
                or stat.S_ISLNK(entry.external_attr >> 16)
            ):
                raise WorkflowError("art.integrity")
            target = folder.joinpath(*path.parts).resolve()
            if not target.is_relative_to(base):
                raise WorkflowError("art.integrity")
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(bundle.read(entry))


def run(args, cwd, cancel, report, timeout=1200):
    check_cancel(cancel)
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "LOCALAPPDATA",
            "USERPROFILE",
            "PROGRAMFILES",
            "PROGRAMFILES(X86)",
        }
    }
    env["PATH"] = str(Path(os.environ.get("WINDIR", "C:/Windows")) / "System32")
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
    lines = queue.Queue(maxsize=200)

    def read():
        for line in process.stdout:
            try:
                lines.put_nowait(line[-1500:])
            except queue.Full:
                pass

    reader = Thread(target=read, daemon=True)
    reader.start()
    started, tail, errors = monotonic(), "", []
    try:
        while process.poll() is None or not lines.empty():
            check_cancel(cancel)
            if monotonic() - started > timeout:
                raise WorkflowError("art.timeout")
            try:
                line = lines.get(timeout=0.1)
            except queue.Empty:
                continue
            tail = (tail + line)[-4000:]
            if "[E]" in line or "error:" in line.lower():
                errors = [*errors[-2:], line.strip()]
            match = re.search(r"\b(\d+)\s*/\s*(\d+)\s*[-|]", line)
            if match and int(match[2]) in {4, 6, 8}:
                report(
                    Progress(
                        "content",
                        percent=min(95, round(int(match[1]) * 90 / int(match[2]))),
                        message="art.sampling",
                    )
                )
        if process.wait() != 0:
            raise WorkflowError(
                "art.failed", detail="\n".join(errors)[-1400:] if errors else tail[-1400:]
            )
        return tail
    finally:
        _stop(process, tree=True)
        reader.join(timeout=3)
        process.stdout.close()


class LocalImageEngine:
    def __init__(self, root):
        self.root = Path(root)
        self.directory = self.root / "runtimes" / ("local-images-" + VERSION)
        self._verified = None

    def installed(self, device="cpu"):
        try:
            data = json.loads(
                (self.directory / device / "installed.json").read_text(encoding="utf8")
            )
            return (
                data["version"] == VERSION
                and (self.directory / "model.safetensors").stat().st_size == MODEL.size
                and bool(data["files"])
            )
        except (OSError, ValueError, TypeError, KeyError):
            return False

    def prepare(self, cancel):
        if not supported_platform():
            raise WorkflowError("art.platform")
        device = settings(self.root)["device"]
        if not self.installed(device):
            raise WorkflowError("art.not_installed")
        model = self.directory / "model.safetensors"
        data = json.loads((self.directory / device / "installed.json").read_text(encoding="utf8"))
        current = (
            device,
            model.stat().st_mtime_ns,
            tuple((n, (self.directory / device / n).stat().st_mtime_ns) for n in data["files"]),
        )
        if current != self._verified:
            if file_hash(model, cancel) != MODEL.sha256:
                raise WorkflowError("art.integrity")
            for name, expected in data["files"].items():
                check_cancel(cancel)
                path = (self.directory / device / name).resolve()
                if (
                    not path.is_relative_to((self.directory / device).resolve())
                    or file_hash(path, cancel) != expected
                ):
                    raise WorkflowError("art.integrity")
            self._verified = current

    @property
    def fingerprint(self):
        return {"version": VERSION, "model": MODEL.sha256, **settings(self.root)}

    def install(self, report, cancel, *, device="cpu"):
        if device not in {"cpu", "vulkan"} or not supported_platform():
            raise WorkflowError("art.platform")
        with network_policy().operation(cancel):
            while not _install_lock.acquire(timeout=0.1):
                check_cancel(cancel)
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                if self.installed(device) and settings(self.root)["device"] == device:
                    try:
                        self.prepare(cancel)
                        report(Progress("content", percent=100, message="art.installed"))
                        return True
                    except WorkflowError:
                        pass
                if shutil.disk_usage(self.directory).free < 6 * 1024**3:
                    raise WorkflowError("art.disk")
                asset = CPU if device == "cpu" else VULKAN
                cache = self.root / "cache/local-image-downloads"
                done, total = 0, asset.size + MODEL.size
                try:
                    archive = download_asset(
                        asset,
                        cache,
                        lambda n: report(
                            Progress(
                                "content", percent=round(n * 95 / total), message="art.downloading"
                            )
                        ),
                        cancel,
                    )
                    done = asset.size
                    model = download_asset(
                        MODEL,
                        cache,
                        lambda n: report(
                            Progress(
                                "content",
                                percent=round((done + n) * 95 / total),
                                message="art.downloading",
                            )
                        ),
                        cancel,
                    )
                except WorkflowError as error:
                    if error.key.startswith("voices."):
                        raise WorkflowError(
                            "art.integrity"
                            if error.key.endswith("integrity")
                            else "art.download_failed"
                        ) from error
                    raise
                with TemporaryDirectory(prefix=".image-install-", dir=self.directory) as temporary:
                    stage = Path(temporary)
                    extract(archive, stage, cancel)
                    run([stage / "sd-cli.exe", "--help"], stage, cancel, report, timeout=30)
                    target = self.directory / device
                    if target.exists():
                        # Keep prior installations for diagnosis; never delete customer data.
                        from uuid import uuid4

                        target.rename(self.directory / (device + "-old-" + uuid4().hex[:8]))
                    stage.rename(target)
                target_model = self.directory / "model.safetensors"
                if not target_model.exists() or file_hash(target_model, cancel) != MODEL.sha256:
                    temp_model = self.directory / "model.new"
                    temp_model.unlink(missing_ok=True)
                    try:
                        os.link(model, temp_model)
                    except OSError:
                        shutil.copyfile(model, temp_model)
                    check_cancel(cancel)
                    temp_model.replace(target_model)
                write_json(
                    target / "installed.json",
                    {
                        "version": VERSION,
                        "model_sha": MODEL.sha256,
                        "files": {
                            p.name: file_digest(p)
                            for p in target.iterdir()
                            if p.suffix in {".dll", ".exe"}
                        },
                    },
                )
                (self.directory / "MODEL-LICENSE.txt").write_text(
                    "DreamShaper8 LCM\nSource: https://huggingface.co/Lykon/dreamshaper-8-lcm\n"
                    "Declared license: CreativeML Open RAIL-M (base model and use restrictions apply).\n"
                    "https://github.com/CompVis/stable-diffusion/blob/main/LICENSE\n",
                    encoding="utf8",
                )
                license_path = (
                    Path(__file__).resolve().parents[1] / "assets/image-model-license.txt"
                )
                if license_path.is_file():
                    shutil.copyfile(license_path, self.directory / "CreativeML-Open-RAIL-M.txt")
                report(Progress("content", percent=100, message="art.installed"))
                return True
            finally:
                _install_lock.release()

    def generate(self, prompt, output, width, height, seed, report, cancel):
        self.prepare(cancel)
        if (
            not isinstance(prompt, str)
            or not prompt.strip()
            or len(prompt) > 2500
            or "\x00" in prompt
            or (
                any(type(n) is not int for n in (width, height, seed))
                or not 256 <= width <= 768
                or not 256 <= height <= 768
                or width % 8
                or height % 8
                or not 0 <= seed < 2**31
            )
        ):
            raise WorkflowError("art.invalid")
        config = settings(self.root)
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        work = self.root / "cache/local-image-work"
        work.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix="scene-", dir=work) as temporary:
            scene = Path(temporary).resolve()
            # Relative paths keep the C++ CLI usable on Unicode Windows paths.
            try:
                os.link(self.directory / "model.safetensors", scene / "model.safetensors")
            except OSError:
                shutil.copyfile(self.directory / "model.safetensors", scene / "model.safetensors")
            (scene / "prompt.txt").write_text(prompt, encoding="utf8")
            (scene / "negative.txt").write_text(
                "text, watermark, logo, signature, letters, blurry, deformed, low quality",
                encoding="utf8",
            )
            report(Progress("content", message="art.loading"))
            binary = (self.directory / config["device"] / "sd-cli.exe").resolve()
            args = [
                binary,
                "-m",
                "model.safetensors",
                "--prompt-file",
                "prompt.txt",
                "--negative-prompt-file",
                "negative.txt",
                "-o",
                "out.png",
                "-W",
                str(width),
                "-H",
                str(height),
                "--steps",
                str(config["steps"]),
                "--cfg-scale",
                "1.5",
                "--sampling-method",
                "lcm",
                "--scheduler",
                "lcm",
                "-s",
                str(seed),
                "-t",
                str(max(1, min(8, os.cpu_count() or 1))),
                "--backend",
                "cpu" if config["device"] == "cpu" else "vulkan0",
                "--disable-image-metadata",
            ]
            run(args, scene, cancel, report)
            check_cancel(cancel)
            try:
                with Image.open(scene / "out.png") as image:
                    image.load()
                    if (
                        image.size != (width, height)
                        or max(ImageStat.Stat(image.convert("RGB")).stddev) < 2
                    ):
                        raise WorkflowError("art.invalid_output")
                    image.convert("RGB").save(output)
            except (OSError, ValueError) as error:
                raise WorkflowError("art.invalid_output") from error
        report(Progress("content", percent=100, message="art.image_ready"))
