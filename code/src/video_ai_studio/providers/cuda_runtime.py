"""Verified, cancellable per-user CUDA libraries; never modifies drivers or system PATH."""

import ctypes
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import sys
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import sleep
from urllib.parse import urlsplit
from zipfile import ZipFile

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.providers.runtime_packages import PACKAGES
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.jobs import write_json

_lock = threading.RLock()
_handles = {}
_directories = {}
_validated = {}
_needs_restart = False
GIB = 1024**3


def restart_required():
    return _needs_restart


def supported_platform():
    return os.name == "nt" and platform.machine().lower() in {"amd64", "x86_64"}


def runtime_root():
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData/Local"))
    return (base / "VideoOT/gpu-runtime").resolve()


def file_hash(path, cancel):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            check_cancel(cancel)
            digest.update(block)
    return digest.hexdigest()


def active_packages(root):
    try:
        path = root / "active.json"
        if path.is_symlink() or path.stat().st_size > 64 * 1024:
            return {}
        data = json.loads(path.read_text(encoding="utf8"))
        if not isinstance(data, dict):
            return {}
        return {
            package.id: data[package.id]
            for package in PACKAGES
            if isinstance(data.get(package.id), str)
            and re.fullmatch(package.id + r"-[0-9a-f]{32}", data[package.id])
        }
    except (OSError, ValueError):
        return {}


def save_active(root, data):
    # A unique file avoids following a stale/malicious .tmp symlink.
    with NamedTemporaryFile(
        mode="w", encoding="utf8", prefix="active-", suffix=".tmp", dir=root, delete=False
    ) as stream:
        json.dump(data, stream)
        temporary = Path(stream.name)
    temporary.replace(root / "active.json")


def installed_directory(package, root, cancel):
    """Accept only a complete generation extracted from the pinned archive."""
    try:
        name = active_packages(root).get(package.id, "")
        if not re.fullmatch(package.id + r"-[0-9a-f]{32}", name):
            return None
        folder = root / name
        if folder.is_symlink() or folder.is_junction():
            return None
        marker = folder / "installed.json"
        if marker.stat().st_size > 256 * 1024:
            return None
        data = json.loads(marker.read_text(encoding="utf8"))
        if data["archive_sha256"] != package.sha256 or data["version"] != package.version:
            return None
        files = data["dlls"]
        if not isinstance(files, dict) or not set(package.required) <= set(files):
            return None
        fingerprints = []
        for name in files:
            if Path(name).name != name or not re.fullmatch(r"[\w.-]+\.dll", name, re.I):
                return None
            path = folder / "bin" / name
            if path.is_symlink() or not path.resolve().is_relative_to(folder.resolve()):
                return None
            info = path.stat()
            fingerprints.append((name, info.st_size, info.st_mtime_ns))
        signature = (str(folder), marker.stat().st_mtime_ns, tuple(fingerprints))
        if signature not in _validated:
            if any(
                file_hash(folder / "bin" / name, cancel) != checksum
                for name, checksum in files.items()
            ):
                return None
            _validated[signature] = True
        return folder / "bin"
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def search_directories(root, cancel):
    found = []
    for package in PACKAGES:
        if folder := installed_directory(package, root, cancel):
            found.append(folder)
    verified_private = {path.resolve() for path in found}
    for variable in ("CUDA_PATH", "CUDNN_PATH"):
        if value := os.environ.get(variable):
            found.append(Path(value) / "bin")
    if getattr(sys, "frozen", False):
        found.append(Path(sys._MEIPASS))
    if base := os.environ.get("ProgramFiles"):
        found.extend(Path(base).glob("NVIDIA GPU Computing Toolkit/CUDA/v12*/bin"))
        for folder in Path(base).glob("NVIDIA/CUDNN/v9*/bin"):
            found.append(folder)
            found.extend(folder.glob("12*"))
    found.extend(Path(value) for value in os.environ.get("PATH", "").split(os.pathsep) if value)
    result = []
    for path in found:
        check_cancel(cancel)
        if str(path).startswith("\\\\") or not path.is_dir():
            continue
        resolved = path.resolve()
        if resolved.is_relative_to(root) and resolved not in verified_private:
            continue
        if resolved not in result:
            result.append(resolved)
    return result


def uses_modern_gpu(cancel):
    from video_ai_studio.providers.system_info import nvidia_devices

    return any((device.get("compute_major") or 0) >= 10 for device in nvidia_devices(cancel))


def modern_version_ok(package):
    """Blackwell needs CUDA 12.8+ and cuDNN 9.7+, not merely matching DLL filenames."""
    try:
        if package.id == "cudnn":
            function = _handles["cudnn64_9.dll"].cudnnGetVersion
            function.argtypes, function.restype = [], ctypes.c_size_t
            return function() >= 90700
        if package.id == "cudart":
            function = _handles["cudart64_12.dll"].cudaRuntimeGetVersion
            function.argtypes, function.restype = [ctypes.POINTER(ctypes.c_int)], ctypes.c_int
            value = ctypes.c_int()
            return function(ctypes.byref(value)) == 0 and value.value >= 12080
        major, minor = ctypes.c_int(), ctypes.c_int()
        if package.id == "cublas":
            function = _handles["cublas64_12.dll"].cublasGetProperty
            function.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
            function.restype = ctypes.c_int
            if function(0, ctypes.byref(major)) or function(1, ctypes.byref(minor)):
                return False
            lt = _handles["cublasLt64_12.dll"].cublasLtGetVersion
            lt.argtypes, lt.restype = [], ctypes.c_size_t
            return (major.value, minor.value) >= (12, 8) and lt() >= 120800
        name = "nvrtcVersion" if package.id == "nvrtc" else "nvJitLinkVersion"
        function = getattr(_handles[package.required[0]], name)
        function.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
        function.restype = ctypes.c_int
        return function(ctypes.byref(major), ctypes.byref(minor)) == 0 and (
            major.value,
            minor.value,
        ) >= (12, 8)
    except (AttributeError, KeyError, OSError, TypeError):
        return False


def probe_runtime(cancel, *, root=None, load=True, modern_required=None):
    result = {"supported": supported_platform(), "ready": False, "components": {}}
    for package in PACKAGES:
        result["components"][package.id] = {"ready": False, "missing": list(package.required)}
    if _needs_restart:
        result["restart_required"] = True
        return result
    if not result["supported"] or not load:
        return result
    modern_required = uses_modern_gpu(cancel) if modern_required is None else modern_required
    result["modern_required"] = modern_required
    with _lock:
        directories = search_directories((root or runtime_root()).resolve(), cancel)
        for path in directories:
            if str(path) not in _directories:
                try:
                    _directories[str(path)] = os.add_dll_directory(str(path))
                except OSError:
                    pass
        # Process-only search path also supports the engine's LoadLibraryA calls.
        private = [
            str(path)
            for path in directories
            if path.is_relative_to((root or runtime_root()).resolve())
        ]
        existing = os.environ.get("PATH", "").split(os.pathsep)
        os.environ["PATH"] = os.pathsep.join(dict.fromkeys([*private, *existing]))
        for package in PACKAGES:
            missing = []
            # The generic NVRTC DLL may belong to another CUDA 12 minor release.
            # Its matching builtins are checked in managed packages, not hardcoded
            # to 12.6 when loading a complete system CUDA installation.
            checked_names = package.required[:1] if package.id == "nvrtc" else package.required
            for name in checked_names:
                check_cancel(cancel)
                if name not in _handles:
                    candidate = next(
                        (path / name for path in directories if (path / name).is_file()), None
                    )
                    try:
                        _handles[name] = ctypes.WinDLL(str(candidate) if candidate else name)
                    except OSError:
                        missing.append(name)
            upgrade = bool(not missing and modern_required and not modern_version_ok(package))
            if upgrade:
                missing = list(checked_names)
            result["components"][package.id] = {
                "ready": not missing,
                "missing": missing,
                "upgrade": upgrade,
            }
        result["ready"] = all(item["ready"] for item in result["components"].values())
    return result


@contextmanager
def installation_lock(root, cancel):
    import msvcrt

    root.mkdir(parents=True, exist_ok=True)
    with (root / "install.lock").open("a+b") as stream:
        stream.write(b"0")
        stream.flush()
        while True:
            check_cancel(cancel)
            network_policy().require_internet()
            try:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                sleep(0.1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def download_package(package, folder, report, cancel):
    import httpx

    check_cancel(cancel)
    network_policy().require_internet()
    source = urlsplit(package.url)
    if (
        source.scheme != "https"
        or source.hostname != "developer.download.nvidia.com"
        or source.port not in {None, 443}
        or source.username
        or source.password
        or source.query
        or source.fragment
        or not source.path.startswith(("/compute/cuda/redist/", "/compute/cudnn/redist/"))
    ):
        raise WorkflowError("runtime.invalid_files")
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / (package.sha256 + ".zip")
    partial = archive.with_suffix(".part")
    if archive.is_symlink() or partial.is_symlink():
        raise WorkflowError("runtime.invalid_files")
    if archive.is_file() and file_hash(archive, cancel) == package.sha256:
        report(package.size)
        return archive
    if partial.is_file() and partial.stat().st_size == package.size:
        if file_hash(partial, cancel) == package.sha256:
            partial.replace(archive)
            report(package.size)
            return archive
        partial.write_bytes(b"")
    offset = partial.stat().st_size if partial.exists() else 0
    if offset > package.size:
        partial.write_bytes(b"")
        offset = 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    with httpx.Client(
        timeout=httpx.Timeout(10, read=5), trust_env=False, follow_redirects=False
    ) as client:
        with client.stream("GET", package.url, headers=headers) as response:
            if response.status_code not in {200, 206}:
                raise WorkflowError("runtime.download_failed", component=package.name)
            if response.status_code == 206:
                match = re.fullmatch(
                    r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", "")
                )
                if not match or int(match[1]) != offset or int(match[3]) != package.size:
                    raise WorkflowError("runtime.download_failed", component=package.name)
            else:
                offset = 0
            with partial.open("ab" if offset else "wb") as output:
                for block in response.iter_bytes(1024 * 1024):
                    check_cancel(cancel)
                    network_policy().require_internet()
                    offset += len(block)
                    if offset > package.size:
                        raise WorkflowError("runtime.integrity", component=package.name)
                    output.write(block)
                    report(offset)
    check_cancel(cancel)
    if offset != package.size or file_hash(partial, cancel) != package.sha256:
        if offset == package.size:
            partial.write_bytes(b"")
        raise WorkflowError("runtime.integrity", component=package.name)
    partial.replace(archive)
    return archive


def extract_package(package, archive, destination, cancel):
    """Flat DLL directory plus original notices; reject unsafe/duplicate ZIP entries."""
    with ZipFile(archive) as bundle:
        members, names = [], set()
        for entry in bundle.infolist():
            path = PurePosixPath(entry.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or any(char in entry.filename for char in "\\:\x00")
                or stat.S_ISLNK(entry.external_attr >> 16)
            ):
                raise WorkflowError("runtime.invalid_files")
            if entry.is_dir():
                continue
            dll = path.suffix.lower() == ".dll" and "bin" in path.parts
            notice = any(
                word in path.name.lower() for word in ("license", "eula", "copying", "notice")
            )
            if not dll and not notice:
                continue
            if dll and not re.fullmatch(
                r"(?:cublas|cudart|cudnn|nvrtc|nvJitLink|nvblas)[\w.-]*\.dll", path.name, re.I
            ):
                raise WorkflowError("runtime.invalid_files")
            relative = Path("bin") / path.name if dll else Path("licenses") / Path(*path.parts)
            if str(relative).lower() in names:
                raise WorkflowError("runtime.invalid_files")
            names.add(str(relative).lower())
            members.append((entry, relative, dll))
        total = sum(entry.file_size for entry, _, _ in members)
        if not members or len(members) > 5000 or total > 6 * GIB:
            raise WorkflowError("runtime.invalid_files")
        if shutil.disk_usage(destination.parent).free < total + 256 * 1024**2:
            raise WorkflowError("runtime.disk_space", gib=round((total + 256 * 1024**2) / GIB, 1))
        hashes = {}
        for entry, relative, dll in members:
            check_cancel(cancel)
            target = destination / relative
            if not target.resolve().is_relative_to(destination.resolve()):
                raise WorkflowError("runtime.invalid_files")
            target.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            with bundle.open(entry) as source, target.open("xb") as output:
                while block := source.read(1024 * 1024):
                    check_cancel(cancel)
                    digest.update(block)
                    output.write(block)
            if dll:
                hashes[relative.name] = digest.hexdigest()
        if not set(package.required) <= set(hashes) or not any(
            (destination / "licenses").rglob("*")
        ):
            raise WorkflowError("runtime.invalid_files")
        write_json(
            destination / "installed.json",
            {"version": package.version, "archive_sha256": package.sha256, "dlls": hashes},
        )


def install_runtime(report, cancel, *, accepted=False):
    global _needs_restart
    import ctranslate2

    from video_ai_studio.providers.acceleration import hardware_info

    if accepted is not True:
        raise WorkflowError("runtime.accept_terms")
    if _needs_restart:
        raise WorkflowError("runtime.restart_check")
    if not supported_platform():
        raise WorkflowError("runtime.unsupported")
    if not ctranslate2.get_cuda_device_count():
        raise WorkflowError("runtime.driver_required")
    try:
        if not ctranslate2.get_supported_compute_types("cuda"):
            raise WorkflowError("runtime.driver_required")
    except (RuntimeError, ValueError) as error:
        raise WorkflowError("runtime.driver_required") from error
    root = runtime_root()
    with network_policy().operation(cancel), installation_lock(root, cancel):
        before = probe_runtime(cancel, root=root)
        missing = [package for package in PACKAGES if not before["components"][package.id]["ready"]]
        total = sum(package.size for package in missing)
        required = total * 4 + 256 * 1024**2
        if shutil.disk_usage(root).free < required:
            raise WorkflowError("runtime.disk_space", gib=round(required / GIB, 1))
        completed, restart = 0, False
        for package in missing:
            check_cancel(cancel)

            def progress(count):
                report(
                    {
                        "key": "runtime.downloading",
                        "params": {
                            "component": package.name,
                            "downloaded": round(count / 1024**2),
                            "total": round(package.size / 1024**2),
                        },
                        "percent": min(90, int((completed + count) * 90 / max(1, total))),
                    }
                )

            import httpx

            try:
                archive = download_package(package, root / "downloads", progress, cancel)
            except httpx.HTTPError as error:
                raise WorkflowError("runtime.download_failed", component=package.name) from error
            report(
                {
                    "key": "runtime.extracting",
                    "params": {"component": package.name},
                    "percent": min(90, int((completed + package.size) * 90 / max(1, total))),
                }
            )
            with TemporaryDirectory(prefix="staging-", dir=root) as temporary:
                stage = Path(temporary) / "package"
                stage.mkdir()
                extract_package(package, archive, stage, cancel)
                check_cancel(cancel)
                network_policy().require_internet()
                name = package.id + "-" + uuid.uuid4().hex
                stage.replace(root / name)
                mapping = active_packages(root)
                mapping[package.id] = name
                save_active(root, mapping)
            restart = restart or any(name in _handles for name in package.required)
            _needs_restart = restart
            completed += package.size
        if restart:
            report({"key": "runtime.restart", "percent": 100})
            return {
                "hardware": hardware_info(cancel, load_libraries=False),
                "runtime_restart": True,
            }
        data = hardware_info(cancel)
        report(
            {
                "key": "runtime.installed"
                if data["cuda_libraries_ready"]
                else "runtime.verify_failed",
                "percent": 100,
            }
        )
        return {"hardware": data, "runtime_restart": False}
