"""Read-only engine capabilities; no model loading, downloads, or configuration changes."""

import os
from threading import Event

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.providers.cuda_runtime import probe_runtime
from video_ai_studio.providers.system_info import computer_info


def device_error(error, device, compute):
    """Classify actual engine errors without assuming that a CUDA selection is usable."""
    detail = str(error)[:800]
    message = detail.lower()
    key = "asr.device_error"
    if device in {"cuda", "auto"}:
        if any(term in message for term in ("out of memory", "cublas_status_alloc_failed")):
            key = "asr.cuda_memory"
        elif any(
            term in message
            for term in (
                "driver version is insufficient",
                "cuda driver",
                "nvcuda.dll",
                "driver too old",
            )
        ):
            key = "asr.cuda_driver"
        elif any(term in message for term in ("cudnn", "cublas", "cudart", "nvrtc")) and any(
            term in message
            for term in (
                "not found",
                "cannot be loaded",
                "cannot load",
                "could not load",
                "failed to load",
                "unable to load",
                "not loaded",
                "missing",
            )
        ):
            key = "asr.cuda_libraries"
    return WorkflowError(key, device=device, compute=compute, detail=detail)


def display_adapters():
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    class DisplayDevice(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("name", wintypes.WCHAR * 32),
            ("description", wintypes.WCHAR * 128),
            ("flags", wintypes.DWORD),
            ("device_id", wintypes.WCHAR * 128),
            ("key", wintypes.WCHAR * 128),
        ]

    api = ctypes.WinDLL("user32", use_last_error=True).EnumDisplayDevicesW
    api.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DisplayDevice), wintypes.DWORD]
    api.restype = wintypes.BOOL
    names = []
    for index in range(64):
        device = DisplayDevice()
        device.cb = ctypes.sizeof(device)
        if not api(None, index, ctypes.byref(device), 0):
            break
        if device.description and not device.flags & 8 and device.description not in names:
            names.append(device.description)
    return names


def hardware_info(cancel, *, load_libraries=True):
    import ctranslate2

    check_cancel(cancel)
    cuda_error = ""
    try:
        count = ctranslate2.get_cuda_device_count()
    except (RuntimeError, OSError, ValueError) as error:
        count, cuda_error = 0, str(error)[:600]
    result = {
        "cuda_count": count,
        "cpu_types": sorted(ctranslate2.get_supported_compute_types("cpu")),
        "cuda_types": [],
        "cuda_error": cuda_error,
        "adapters": [],
    }
    if count:
        try:
            result["cuda_types"] = sorted(ctranslate2.get_supported_compute_types("cuda"))
        except (RuntimeError, OSError, ValueError) as error:
            result["cuda_error"] = str(error)[:600]
    check_cancel(cancel)
    try:
        result["adapters"] = display_adapters()
    except OSError:
        pass
    result.update(computer_info(cancel))
    modern = any((device.get("compute_major") or 0) >= 10 for device in result["nvidia_devices"])
    libraries = probe_runtime(cancel, load=bool(count) and load_libraries, modern_required=modern)
    result["cuda_runtime"] = libraries
    result["cuda_libraries_ready"] = libraries["ready"]
    check_cancel(cancel)
    return result


def validate_requested_device(settings, cancel=None):
    import ctranslate2

    count = 0
    if settings.device in {"cuda", "auto"}:
        try:
            count = ctranslate2.get_cuda_device_count()
        except (RuntimeError, OSError, ValueError) as error:
            raise device_error(error, settings.device, settings.compute_type) from error
        if count == 0 and settings.device == "cuda":
            raise WorkflowError("asr.cuda_unavailable")
    if settings.device in {"cpu", "cuda"} and settings.compute_type != "auto":
        try:
            supported = ctranslate2.get_supported_compute_types(settings.device)
        except (RuntimeError, OSError, ValueError) as error:
            raise device_error(error, settings.device, settings.compute_type) from error
        if settings.compute_type not in supported:
            raise WorkflowError(
                "asr.compute_unsupported",
                device=settings.device,
                compute=settings.compute_type,
                supported=", ".join(sorted(supported)),
            )
    if count:
        libraries = probe_runtime(cancel or Event())
        if libraries.get("restart_required"):
            raise WorkflowError("runtime.restart_check")
        if not libraries["ready"]:
            missing = [
                name for item in libraries["components"].values() for name in item["missing"]
            ]
            raise WorkflowError("runtime.missing", names=", ".join(missing))
