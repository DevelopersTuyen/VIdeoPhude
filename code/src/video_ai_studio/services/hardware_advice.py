"""Conservative setup suggestions from measured capabilities; no SDK/Qt/model loading."""

import re
from dataclasses import dataclass

GIB = 1024**3
WHISPER_MODELS = ("tiny", "base", "small", "medium", "large-v3")
TRANSLATION_MODELS = ("qwen2.5:1.5b", "qwen2.5:3b", "qwen3.5:4b")


def ollama_driver_advice(data):
    """Advisory minimums from docs.ollama.com/gpu, checked 2026-12-04.

    This is not a version-specific compatibility test for an installed Ollama.
    Meeting a documentation minimum cannot certify a particular CUDA/PTX build.
    """
    boards = data.get("nvidia_devices", [])
    present = bool(
        boards
        or data.get("cuda_count")
        or any(item.get("vendor") == "nvidia" for item in data.get("gpu_devices", []))
        or any("nvidia" in name.lower() for name in data.get("adapters", []))
    )
    if not present:
        return {"state": "not_applicable"}
    version = data.get("nvidia_driver")
    match = re.fullmatch(r"([0-9]{3,4})\.([0-9]{2})", version or "")
    if not match:
        return {"state": "unknown", "version": None, "minimum": None}
    actual = (int(match[1]), int(match[2]))
    capabilities = [
        (board["compute_major"], board["compute_minor"])
        for board in boards
        if type(board.get("compute_major")) is int
        and type(board.get("compute_minor")) is int
        and 0 < board["compute_major"] < 100
        and 0 <= board["compute_minor"] < 10
    ]
    if any(capability < (5, 0) for capability in capabilities):
        return {"state": "unsupported", "version": version, "minimum": None}
    minimum = 570 if any((5, 0) <= capability <= (6, 2) for capability in capabilities) else 550
    known = bool(boards) and len(capabilities) == len(boards)
    state = "old" if actual < (minimum, 0) else "minimum_met" if known else "capability_unknown"
    return {"state": state, "version": version, "minimum": f"{minimum}.00"}


@dataclass(frozen=True)
class HardwareAdvice:
    device: str
    compute: str
    whisper_model: str
    translation_model: str
    reason: str
    warnings: tuple[str, ...]


def recommend_hardware(data, requested_device=None):
    ram = (data.get("ram_total") or 0) / GIB
    available = data.get("ram_available")
    threads = data.get("cpu_threads") or 0
    # Use the smallest board as a conservative budget, never assume the largest is selected.
    boards = data.get("nvidia_devices", [])
    sizes = [board.get("memory_total") for board in boards]
    vram = min(sizes) / GIB if sizes and all(sizes) else 0
    supported = set(data.get("cuda_types", []))
    cuda = bool(
        data.get("cuda_count")
        and supported
        and not data.get("cuda_error")
        and data.get("cuda_libraries_ready", True)
    )
    use_cuda = cuda and requested_device != "cpu"
    device = "cuda" if use_cuda else "cpu"
    compute = next(
        (
            kind
            for kind in (
                ("int8_float16", "float16", "int8", "float32") if use_cuda else ("int8", "float32")
            )
            if kind in (supported if use_cuda else set(data.get("cpu_types", [])))
        ),
        "auto",
    )
    warnings = []
    if not ram:
        warnings.append("advice.memory_unknown")
    elif ram < 6:
        warnings.append("advice.low_ram")
    if available is not None and available < 3 * GIB:
        warnings.append("advice.low_available")
    if data.get("cuda_error") or (
        not cuda and any("nvidia" in name.lower() for name in data.get("adapters", []))
    ):
        warnings.append("advice.cuda_setup")
    if use_cuda:
        reason = "advice.reason_cuda"
        if not vram:
            warnings.append("advice.vram_unknown")
        if len(boards) > 1:
            warnings.append("advice.multiple_gpus")
        if vram >= 12 and ram >= 28:
            whisper = "large-v3"
        elif vram >= 6 and ram >= 14:
            whisper = "medium"
        elif vram >= 3 and ram >= 7:
            whisper = "small"
        else:
            whisper = "base"
    else:
        reason = "advice.reason_cpu"
        whisper = "small" if ram >= 28 and threads >= 12 else "base"
    if ram and ram < 6:
        whisper = "tiny"
    translation = (
        "qwen3.5:4b"
        if ram >= 14 and (threads >= 8 or vram >= 6)
        else "qwen2.5:3b"
        if ram >= 7
        else "qwen2.5:1.5b"
    )
    return HardwareAdvice(device, compute, whisper, translation, reason, tuple(warnings))


def model_warning(current, recommended, choices):
    if current not in choices:
        return "advice.custom_model"
    if choices.index(current) > choices.index(recommended):
        return "advice.heavier_model"
    return ""
