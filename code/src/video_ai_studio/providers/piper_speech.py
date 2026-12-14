"""Optional standalone Piper: pinned downloads, CPU synthesis, no Python SDK install."""

import hashlib
import json
import os
import platform
import shutil
import stat
import subprocess
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic
from uuid import uuid4
from zipfile import ZipFile

import httpx

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.voice_library import PIPER_MODELS, PIPER_REVISION, VoiceAsset
from video_ai_studio.services.connectivity import network_policy

RUNTIME = VoiceAsset(
    "piper_windows_amd64.zip",
    "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip",
    "f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea",
    22477236,
)
RUNTIME_VERSION = "2023.11.14-2"
_install_lock = Lock()


def supported_platform():
    return os.name == "nt" and platform.machine().lower() in {"amd64", "x86_64"}


def file_hash(path, cancel):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            check_cancel(cancel)
            digest.update(block)
    check_cancel(cancel)
    return digest.hexdigest()


def download_asset(asset, folder, report, cancel):
    """Only caller-supplied pinned assets; retain a valid completed cache after cancellation."""
    network_policy().require_internet()
    check_cancel(cancel)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / asset.sha256
    partial = target.with_suffix(".part")
    if target.is_symlink() or partial.is_symlink():
        raise WorkflowError("voices.integrity")
    if (
        target.is_file()
        and target.stat().st_size == asset.size
        and file_hash(target, cancel) == asset.sha256
    ):
        report(asset.size)
        return target
    try:
        with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(15, read=5)) as client:
            with client.stream("GET", asset.url) as response:
                response.raise_for_status()
                digest, size = hashlib.sha256(), 0
                with partial.open("wb") as output:
                    for block in response.iter_bytes(256 * 1024):
                        check_cancel(cancel)
                        network_policy().require_internet()
                        size += len(block)
                        if size > asset.size:
                            raise WorkflowError("voices.integrity")
                        digest.update(block)
                        output.write(block)
                        report(size)
        check_cancel(cancel)
        if size != asset.size or digest.hexdigest() != asset.sha256:
            raise WorkflowError("voices.integrity")
        partial.replace(target)
        return target
    except httpx.HTTPError as error:
        check_cancel(cancel)
        raise WorkflowError("voices.download_failed") from error
    finally:
        partial.unlink(missing_ok=True)


def extract_runtime(archive, destination, cancel):
    """Validate every ZIP member before extracting into a fresh owned directory."""
    with ZipFile(archive) as bundle:
        entries, names = bundle.infolist(), set()
        if len(entries) > 2000 or sum(e.file_size for e in entries) > 150 * 1024**2:
            raise WorkflowError("voices.integrity")
        for entry in entries:
            path = PurePosixPath(entry.filename)
            folded = str(path).casefold()
            if (
                path.is_absolute()
                or ".." in path.parts
                or any(c in entry.filename for c in "\\:\x00")
                or not path.parts
                or path.parts[0] != "piper"
                or stat.S_ISLNK(entry.external_attr >> 16)
                or folded in names
            ):
                raise WorkflowError("voices.integrity")
            names.add(folded)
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
                while block := source.read(256 * 1024):
                    check_cancel(cancel)
                    output.write(block)
    if (
        not (destination / "piper/piper.exe").is_file()
        or not (destination / "piper/espeak-ng-data").is_dir()
    ):
        raise WorkflowError("voices.integrity")


class PiperSpeech:
    def __init__(self, root):
        self.base = Path(root) / "models" / "voices"
        self.runtime = self.base / "runtime" / RUNTIME_VERSION
        self._verified = {}

    def model_folder(self, identifier):
        if identifier not in PIPER_MODELS:
            raise WorkflowError("voices.unknown")
        return self.base / identifier

    def ready(self, identifier):
        folder = self.model_folder(identifier)
        _, assets = PIPER_MODELS[identifier]
        try:
            return (
                (self.runtime / "piper/piper.exe").is_file()
                and (self.runtime / "installed.json").is_file()
                and all((folder / a.filename).stat().st_size == a.size for a in assets)
            )
        except OSError:
            return False

    def verify(self, identifier, cancel):
        folder = self.model_folder(identifier)
        if not self.ready(identifier):
            raise WorkflowError("voices.not_installed")
        # Hash on a worker, once per unchanged file, never on the UI thread.
        for asset in PIPER_MODELS[identifier][1]:
            path = folder / asset.filename
            info = path.stat()
            signature = (str(path), info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            if self._verified.get(asset.sha256) != signature:
                if path.is_symlink() or file_hash(path, cancel) != asset.sha256:
                    raise WorkflowError("voices.integrity")
                self._verified[asset.sha256] = signature
        self._verify_runtime(cancel)
        check_cancel(cancel)
        return folder

    def _verify_runtime(self, cancel):
        try:
            marker = self.runtime / "installed.json"
            if marker.stat().st_size > 1_000_000:
                raise WorkflowError("voices.integrity")
            manifest = json.loads(marker.read_text(encoding="utf8"))
            required = {
                "piper/piper.exe",
                "piper/onnxruntime.dll",
                "piper/espeak-ng.dll",
                "piper/piper_phonemize.dll",
            }
            if (
                manifest.get("archive") != RUNTIME.sha256
                or not required <= manifest["files"].keys()
            ):
                raise WorkflowError("voices.integrity")
            for relative, expected in manifest["files"].items():
                path = self.runtime / relative
                if not path.resolve().is_relative_to(self.runtime.resolve()) or path.is_symlink():
                    raise WorkflowError("voices.integrity")
                info = path.stat()
                signature = (str(path), info.st_size, info.st_mtime_ns, info.st_ctime_ns)
                if self._verified.get(relative) != signature:
                    if file_hash(path, cancel) != expected:
                        raise WorkflowError("voices.integrity")
                    self._verified[relative] = signature
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise WorkflowError("voices.integrity") from error
        check_cancel(cancel)

    def install(self, identifier, report, cancel, *, accepted=False):
        self.model_folder(identifier)
        if not accepted:
            raise WorkflowError("voices.download_consent")
        if not supported_platform():
            raise WorkflowError("voices.platform")
        with network_policy().operation(cancel):
            while not _install_lock.acquire(timeout=0.1):
                check_cancel(cancel)
                network_policy().require_internet()
            try:
                self._install(identifier, report, cancel)
            finally:
                _install_lock.release()

    def _install(self, identifier, report, cancel):
        folder = self.model_folder(identifier)
        try:
            self.verify(identifier, cancel)
        except WorkflowError:
            pass
        else:
            report(
                Progress(
                    "voice-library",
                    percent=100,
                    message="voices.downloaded",
                    params={"name": PIPER_MODELS[identifier][0].name},
                )
            )
            return
        assets = PIPER_MODELS[identifier][1]
        self.base.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.base).free < 300 * 1024**2:
            raise WorkflowError("voices.disk_space")
        total = sum(a.size for a in assets) + RUNTIME.size
        completed = 0

        def progress(size):
            report(
                Progress(
                    "voice-library",
                    percent=round(min(98, (completed + size) * 98 / total)),
                    message="voices.downloading",
                    params={
                        "mb": round((completed + size) / 1024**2, 1),
                        "total": round(total / 1024**2, 1),
                    },
                )
            )

        cache = self.base / "downloads"
        archive = download_asset(RUNTIME, cache, progress, cancel)
        completed += RUNTIME.size
        try:
            self._verify_runtime(cancel)
            runtime_valid = True
        except WorkflowError:
            runtime_valid = False
        if not runtime_valid:
            self.runtime.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(prefix=".piper-", dir=self.runtime.parent) as temporary:
                staging = Path(temporary) / "runtime"
                extract_runtime(archive, staging, cancel)
                hashes = {
                    p.relative_to(staging).as_posix(): file_hash(p, cancel)
                    for p in staging.rglob("*")
                    if p.is_file()
                }
                (staging / "installed.json").write_text(
                    json.dumps({"archive": RUNTIME.sha256, "files": hashes}), encoding="utf8"
                )
                # A failed prior installation has no valid marker. Keep it for diagnosis.
                if self.runtime.exists():
                    self.runtime.rename(self.runtime.with_name(f"incomplete-{uuid4().hex}"))
                staging.rename(self.runtime)
        downloaded = []
        for asset in assets:
            downloaded.append(download_asset(asset, cache, progress, cancel))
            completed += asset.size
        check_cancel(cancel)
        with TemporaryDirectory(prefix=".voice-", dir=self.base) as temporary:
            staging = Path(temporary) / "model"
            staging.mkdir()
            for asset, source in zip(assets, downloaded, strict=True):
                shutil.copyfile(source, staging / asset.filename)
            entry = PIPER_MODELS[identifier][0]
            (staging / "SOURCE.txt").write_text(
                f"{entry.source}\nDataset: {entry.license}\nRevision: {PIPER_REVISION}\n"
                "Runtime: https://github.com/rhasspy/piper/tree/2023.11.14-2 (MIT)\n"
                "eSpeak NG: https://github.com/espeak-ng/espeak-ng (GPL-3.0)\n",
                encoding="utf8",
            )
            if folder.exists():
                # Repair atomically, retaining the former installation until replacement succeeds.
                backup = folder.with_name(f".previous-{uuid4().hex}")
                folder.rename(backup)
                try:
                    staging.rename(folder)
                except BaseException:
                    backup.rename(folder)
                    raise
                shutil.rmtree(backup)
            else:
                staging.rename(folder)
        self.verify(identifier, cancel)
        report(
            Progress(
                "voice-library",
                percent=100,
                message="voices.downloaded",
                params={"name": PIPER_MODELS[identifier][0].name},
            )
        )

    def synthesize(self, identifier, text, output, cancel):
        if not supported_platform():
            raise WorkflowError("voices.platform")
        folder = self.verify(identifier, cancel)
        executable = self.runtime / "piper/piper.exe"
        # The old C++ CLI uses narrow argv for filenames. Relative ASCII arguments avoid
        # corruption under Vietnamese Windows paths; CreateProcess/cwd still use Unicode.
        name = f"preview-{uuid4().hex}.wav"
        temporary = folder / name
        data = os.path.relpath(self.runtime / "piper/espeak-ng-data", folder)
        command = [
            str(executable.resolve()),
            "--model",
            "voice.onnx",
            "--config",
            "voice.onnx.json",
            "--output_file",
            name,
            "--espeak_data",
            data,
        ]
        try:
            with subprocess.Popen(
                command,
                cwd=folder,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ) as process:
                start = monotonic()
                payload = (text.strip() + "\n").encode("utf8")
                try:
                    while True:
                        check_cancel(cancel)
                        if monotonic() - start > 300:
                            raise WorkflowError("voices.timeout")
                        try:
                            _, errors = process.communicate(input=payload, timeout=0.1)
                            break
                        except subprocess.TimeoutExpired:
                            payload = None
                    if (
                        process.returncode
                        or not temporary.is_file()
                        or temporary.stat().st_size <= 44
                    ):
                        raise WorkflowError(
                            "voice.error", detail=errors.decode("utf8", errors="replace")[-1500:]
                        )
                except BaseException:
                    process.kill()
                    process.communicate()
                    raise
            check_cancel(cancel)
            shutil.move(str(temporary), str(output))
        finally:
            temporary.unlink(missing_ok=True)
