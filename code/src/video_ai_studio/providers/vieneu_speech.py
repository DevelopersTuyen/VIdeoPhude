"""Pinned, isolated VieNeu CPU runtime and a reusable cancellable local worker."""

import atexit
import hashlib
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path, PurePosixPath
from queue import Empty, Queue
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import monotonic
from uuid import uuid4
from weakref import WeakSet
from zipfile import ZipFile

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.piper_speech import download_asset, file_hash, supported_platform
from video_ai_studio.providers.voice_library import (
    VIENEU_MANIFEST,
    VIENEU_SIZE,
    VIENEU_VOICES,
    VoiceAsset,
)
from video_ai_studio.services.connectivity import network_policy

WORKER_PATH = Path(__file__).parents[1] / "assets" / "vieneu-worker.py"
MANIFEST_HASH = hashlib.sha256(json.dumps(VIENEU_MANIFEST, sort_keys=True).encode()).hexdigest()
INSTALL_ID = f"vieneu-{VIENEU_MANIFEST['sdk']}-{MANIFEST_HASH[:12]}"
_installation_lock = Lock()
_instances = WeakSet()


def _asset(item):
    return VoiceAsset(**{k: item[k] for k in ("filename", "url", "sha256", "size")})


def unpack(archive, destination, cancel):
    """Pinned CPython/wheels only; validate all paths before writing any entry."""
    with ZipFile(archive) as bundle:
        entries, names = bundle.infolist(), set()
        if len(entries) > 12000 or sum(e.file_size for e in entries) > 500 * 1024**2:
            raise WorkflowError("voices.integrity")
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if (
                not path.parts
                or path.is_absolute()
                or ".." in path.parts
                or any(c in entry.orig_filename for c in "\\:\x00")
                or stat.S_ISLNK(entry.external_attr >> 16)
                or str(path).casefold() in names
            ):
                raise WorkflowError("voices.integrity")
            names.add(str(path).casefold())
        for entry in entries:
            check_cancel(cancel)
            target = destination / entry.filename
            if not target.resolve().is_relative_to(destination.resolve()):
                raise WorkflowError("voices.integrity")
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(entry) as source, target.open("xb") as output:
                while block := source.read(1024 * 1024):
                    check_cancel(cancel)
                    output.write(block)


class _Session:
    def __init__(self, root, log_path, cancel, *, probe=False):
        self.events = Queue()
        self.log = log_path.open("ab")
        environment = os.environ.copy()
        for key in ("PYTHONHOME", "PYTHONPATH"):
            environment.pop(key, None)
        environment.update(
            {"PYTHONUTF8": "1", "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"}
        )
        self.process = subprocess.Popen(
            [
                str(root / "python/python.exe"),
                "-I",
                "-X",
                "utf8",
                str(WORKER_PATH),
                str(root),
                *(["--probe"] if probe else []),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            cwd=root,
            env=environment,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        process, events = self.process, self.events

        def read():
            try:
                while line := process.stdout.readline(65537):
                    if len(line) > 65536:
                        events.put({"type": "error", "detail": "Invalid worker response"})
                        break
                    events.put(json.loads(line))
            except (ValueError, OSError):
                events.put({"type": "error", "detail": "Invalid worker response"})
            finally:
                events.put(None)

        self.reader = Thread(target=read, name="vieneu-output", daemon=True)
        self.reader.start()
        try:
            result = self.wait(cancel, 180)
            expected = {v.name for v in VIENEU_VOICES}
            if result.get("type") != "ready" or set(result.get("voices", ())) != expected:
                raise WorkflowError(
                    "vieneu.runtime_failed",
                    detail="Preset roster differs from the pinned catalogue",
                )
        except BaseException:
            self.close()
            raise

    def wait(self, cancel, timeout):
        start = monotonic()
        while True:
            check_cancel(cancel)
            if monotonic() - start > timeout:
                raise WorkflowError("vieneu.timeout")
            try:
                result = self.events.get(timeout=0.1)
            except Empty:
                continue
            if not isinstance(result, dict):
                raise WorkflowError(
                    "vieneu.runtime_failed", detail=f"Worker exited ({self.process.poll()})"
                )
            if result.get("type") == "error":
                raise WorkflowError(
                    "vieneu.runtime_failed", detail=str(result.get("detail", ""))[:1200]
                )
            return result

    def speak(self, name, text, output, cancel):
        request = {"action": "speak", "voice": name, "text": text, "output": str(output.resolve())}
        try:
            self.process.stdin.write((json.dumps(request) + "\n").encode("utf8"))
            self.process.stdin.flush()
            result = self.wait(cancel, min(900, max(120, len(text) * 0.5)))
            if result.get("type") != "done" or result.get("output") != str(output.resolve()):
                raise WorkflowError("vieneu.runtime_failed", detail="Invalid synthesis response")
            if not output.is_file() or output.stat().st_size <= 44:
                raise WorkflowError("voice.empty")
        except (OSError, BrokenPipeError) as error:
            raise WorkflowError(
                "vieneu.runtime_failed", detail="Worker connection closed"
            ) from error

    def close(self):
        process = self.process
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)
        self.reader.join(timeout=1)
        for stream in (process.stdin, process.stdout, self.log):
            stream.close()


class VieNeuSpeech:
    def __init__(self, root):
        self.root = Path(root)
        self.base = self.root / "models/voices"
        self.directory = self.base / INSTALL_ID
        self.marker = self.directory / "installed.json"
        self._verified = {}
        self._lock = Lock()
        self._session = None
        self._verified_install = None
        _instances.add(self)

    def ready(self):
        try:
            return (
                self.marker.is_file()
                and (self.directory / "python/python.exe").is_file()
                and all(
                    (self.directory / a["filename"]).stat().st_size == a["size"]
                    for a in VIENEU_MANIFEST["assets"]
                )
            )
        except OSError:
            return False

    def verify(self, cancel):
        if not self.ready():
            raise WorkflowError("vieneu.not_installed")
        try:
            marker_info = self.marker.stat()
            marker_signature = (
                marker_info.st_size,
                marker_info.st_mtime_ns,
                marker_info.st_ctime_ns,
            )
            if (
                self._session is not None
                and self._session.process.poll() is None
                and self._verified_install == marker_signature
            ):
                # This worker already holds the verified model in RAM. Full integrity checks
                # run again before starting a new worker; avoid thousands of stats per cue.
                check_cancel(cancel)
                return
            if self.marker.stat().st_size > 4 * 1024**2:
                raise WorkflowError("voices.integrity")
            data = json.loads(self.marker.read_text(encoding="utf8"))
            required = {
                "python/python.exe",
                "python/python312.dll",
                "python/python312.zip",
                "python/python312._pth",
                "python/Lib/site-packages/vieneu/assets/voices_v3_turbo.json",
                *[a["filename"] for a in VIENEU_MANIFEST["assets"]],
            }
            if data["manifest"] != MANIFEST_HASH or not required <= data["files"].keys():
                raise WorkflowError("voices.integrity")
            pinned = {a["filename"]: a["sha256"] for a in VIENEU_MANIFEST["assets"]}
            for relative, expected in data["files"].items():
                path = self.directory / relative
                if path.is_symlink() or not path.resolve().is_relative_to(self.directory.resolve()):
                    raise WorkflowError("voices.integrity")
                if relative in pinned and expected != pinned[relative]:
                    raise WorkflowError("voices.integrity")
                info = path.stat()
                signature = (info.st_size, info.st_mtime_ns, info.st_ctime_ns)
                if self._verified.get(relative) != signature:
                    if file_hash(path, cancel) != expected:
                        raise WorkflowError("voices.integrity")
                    self._verified[relative] = signature
            check_cancel(cancel)
            self._verified_install = marker_signature
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise WorkflowError("voices.integrity") from error

    def install(self, identifier, report, cancel, *, accepted=False):
        if identifier not in {v.id for v in VIENEU_VOICES}:
            raise WorkflowError("voices.unknown")
        if not accepted:
            raise WorkflowError("voices.download_consent")
        if not supported_platform():
            raise WorkflowError("voices.platform")
        with network_policy().operation(cancel):
            while not _installation_lock.acquire(timeout=0.1):
                check_cancel(cancel)
            try:
                self._install(report, cancel)
            finally:
                _installation_lock.release()

    def _install(self, report, cancel):
        try:
            self.verify(cancel)
        except WorkflowError:
            pass
        else:
            report(Progress("voice-library", percent=100, message="vieneu.installed"))
            return
        self.base.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.base).free < 2500 * 1024**2:
            raise WorkflowError("vieneu.disk_space")
        items = [VIENEU_MANIFEST["python"], *VIENEU_MANIFEST["wheels"], *VIENEU_MANIFEST["assets"]]
        completed, downloaded = 0, []
        for item in items:
            check_cancel(cancel)

            def progress(size):
                report(
                    Progress(
                        "voice-library",
                        percent=round((completed + size) * 90 / VIENEU_SIZE),
                        message="voices.downloading",
                        params={
                            "mb": round((completed + size) / 1024**2, 1),
                            "total": round(VIENEU_SIZE / 1024**2, 1),
                        },
                    )
                )

            downloaded.append(
                download_asset(_asset(item), self.base / "downloads", progress, cancel)
            )
            completed += item["size"]
        report(Progress("voice-library", percent=91, message="vieneu.installing"))
        with TemporaryDirectory(prefix=".vieneu-", dir=self.base) as temporary:
            staging = Path(temporary) / "runtime"
            staging.mkdir()
            unpack(downloaded[0], staging / "python", cancel)
            for archive in downloaded[1 : 1 + len(VIENEU_MANIFEST["wheels"])]:
                unpack(archive, staging / "python/Lib/site-packages", cancel)
            (staging / "python/python312._pth").write_text(
                "python312.zip\n.\nLib/site-packages\n", encoding="ascii"
            )
            for item, source in zip(
                VIENEU_MANIFEST["assets"],
                downloaded[1 + len(VIENEU_MANIFEST["wheels"]) :],
                strict=True,
            ):
                target = staging / item["filename"]
                target.parent.mkdir(parents=True, exist_ok=True)
                with source.open("rb") as src, target.open("xb") as output:
                    while block := src.read(1024 * 1024):
                        check_cancel(cancel)
                        output.write(block)
            reference = (
                staging / "hf-cache/models--OpenMOSS-Team--MOSS-Audio-Tokenizer-Nano-ONNX/refs/main"
            )
            reference.parent.mkdir(parents=True)
            reference.write_text(VIENEU_MANIFEST["codec_revision"], encoding="ascii")
            (staging / "SOURCE.txt").write_text(
                "VieNeu-TTS / Phạm Nguyễn Ngọc Bảo — Apache-2.0\nhttps://github.com/pnnbao97/VieNeu-TTS\n"
                "https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo\n"
                "MOSS codec: https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX\n"
                "Preset CPU inference only. SDK UI/cloning dependencies are not installed.\n"
                "CPython and wheel licenses are retained in their original files.\n",
                encoding="utf8",
            )
            report(Progress("voice-library", percent=95, message="vieneu.checking"))
            log = self.root / "logs/vieneu-runtime.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            probe = _Session(staging, log, cancel, probe=True)
            probe.close()
            # Exclude bytecode caches created by the import probe.
            files = {
                p.relative_to(staging).as_posix(): file_hash(p, cancel)
                for p in staging.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            }
            (staging / "installed.json").write_text(
                json.dumps({"manifest": MANIFEST_HASH, "files": files}), encoding="utf8"
            )
            check_cancel(cancel)
            self.close()
            backup = self.directory.with_name(f".vieneu-previous-{uuid4().hex}")
            if self.directory.exists():
                self.directory.rename(backup)
            try:
                staging.rename(self.directory)
            except BaseException:
                if backup.exists():
                    backup.rename(self.directory)
                raise
            if backup.exists():
                shutil.rmtree(backup)
        self.verify(cancel)
        report(Progress("voice-library", percent=100, message="vieneu.installed"))

    def synthesize(self, identifier, text, output, cancel, report=None):
        entry = next((v for v in VIENEU_VOICES if v.id == identifier), None)
        if entry is None:
            raise WorkflowError("voices.unknown")
        report = report or (lambda event: None)
        while not self._lock.acquire(timeout=0.1):
            check_cancel(cancel)
        try:
            self.verify(cancel)
            if self._session is None or self._session.process.poll() is not None:
                self._close()
                report(Progress("voice", message="vieneu.loading"))
                log = self.root / "logs/vieneu-runtime.log"
                log.parent.mkdir(parents=True, exist_ok=True)
                self._session = _Session(self.directory, log, cancel)
            report(Progress("voice", message="vieneu.creating", params={"name": entry.name}))
            self._session.speak(entry.name, text, output, cancel)
        except BaseException:
            self._close()
            output.unlink(missing_ok=True)
            raise
        finally:
            self._lock.release()

    def _close(self):
        if self._session is not None:
            session, self._session = self._session, None
            session.close()

    def close(self):
        with self._lock:
            self._close()

    def __del__(self):
        try:
            self._close()
        except (OSError, AttributeError, RuntimeError):
            pass


def close_vieneu_workers():
    for instance in list(_instances):
        instance.close()


atexit.register(close_vieneu_workers)
