"""Hardware recommendations preserve explicit choices and use only measured capabilities."""

import ctypes
import json
from threading import Event
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import Cancelled
from video_ai_studio.providers import system_info
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.hardware_advice import GIB, recommend_hardware
from video_ai_studio.storage.config import Settings, load_settings
from video_ai_studio.ui.dialogs import SettingsDialog
from video_ai_studio.ui.i18n import translate


def machine(ram=16, threads=8, vram=None):
    return {
        "ram_total": ram * GIB if ram else None,
        "ram_available": 8 * GIB,
        "cpu_name": "Controlled CPU",
        "cpu_threads": threads,
        "adapters": ["NVIDIA controlled GPU"] if vram is not None else ["Intel controlled GPU"],
        "cuda_count": int(vram is not None),
        "cuda_types": ["float16", "int8_float16", "float32"] if vram is not None else [],
        "cpu_types": ["int8", "float32"],
        "cuda_error": "",
        "nvidia_devices": [{"name": "Controlled NVIDIA", "memory_total": vram * GIB}]
        if vram is not None
        else [],
    }


@pytest.mark.parametrize(
    "ram,threads,vram,device,whisper,translation",
    [
        (4, 4, None, "cpu", "tiny", "qwen2.5:1.5b"),
        (8, 4, None, "cpu", "base", "qwen2.5:3b"),
        (16, 8, None, "cpu", "base", "qwen3.5:4b"),
        (32, 16, None, "cpu", "small", "qwen3.5:4b"),
        (16, 8, 4, "cuda", "small", "qwen3.5:4b"),
        (16, 8, 8, "cuda", "medium", "qwen3.5:4b"),
        (32, 16, 16, "cuda", "large-v3", "qwen3.5:4b"),
        (None, 4, None, "cpu", "base", "qwen2.5:1.5b"),
    ],
)
def test_size_suggestions_fit_cpu_ram_and_actual_cuda_support(
    ram, threads, vram, device, whisper, translation
):
    advice = recommend_hardware(machine(ram, threads, vram))
    assert (advice.device, advice.whisper_model, advice.translation_model) == (
        device,
        whisper,
        translation,
    )
    assert advice.compute == ("int8_float16" if device == "cuda" else "int8")


def test_missing_cuda_or_unknown_vram_never_claims_a_large_model_is_ready():
    data = machine(vram=24)
    data["cuda_error"] = "cudnn library missing"
    advice = recommend_hardware(data)
    assert advice.device == "cpu" and advice.whisper_model == "base"
    assert "advice.cuda_setup" in advice.warnings
    data["cuda_error"] = ""
    data["nvidia_devices"] = []
    advice = recommend_hardware(data)
    assert advice.whisper_model == "base" and "advice.vram_unknown" in advice.warnings
    data["cuda_types"] = []
    assert recommend_hardware(data).device == "cpu"


def test_multiple_gpus_cpu_override_and_low_available_memory_are_conservative():
    data = machine(ram=32, threads=16, vram=24)
    data["nvidia_devices"].append({"name": "Smaller board", "memory_total": 4 * GIB})
    data["ram_available"] = 0
    advice = recommend_hardware(data)
    assert advice.whisper_model == "small"
    assert {"advice.multiple_gpus", "advice.low_available"} <= set(advice.warnings)
    advice = recommend_hardware(data, "cpu")
    assert advice.device == "cpu" and advice.compute == "int8"
    data["cpu_types"] = ["float32"]
    assert recommend_hardware(data, "cpu").compute == "float32"


def test_nvidia_driver_metadata_reads_total_memory_without_creating_a_context(monkeypatch):
    def init(flags):
        assert flags == 0
        return 0

    def count(pointer):
        ctypes.cast(pointer, ctypes.POINTER(ctypes.c_int)).contents.value = 1
        return 0

    def device(pointer, ordinal):
        ctypes.cast(pointer, ctypes.POINTER(ctypes.c_int)).contents.value = ordinal
        return 0

    def name(buffer, size, device):
        buffer.value = b"NVIDIA controlled GPU"
        return 0

    def memory(pointer, device):
        ctypes.cast(pointer, ctypes.POINTER(ctypes.c_size_t)).contents.value = 4 * GIB
        return 0

    driver = SimpleNamespace(
        cuInit=init,
        cuDeviceGetCount=count,
        cuDeviceGet=device,
        cuDeviceGetName=name,
        cuDeviceTotalMem_v2=memory,
    )
    monkeypatch.setattr(ctypes, "WinDLL", lambda _: driver, raising=False)
    assert system_info.nvidia_devices(Event()) == [
        {"name": "NVIDIA controlled GPU", "memory_total": 4 * GIB}
    ]
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        system_info.nvidia_devices(cancel)


def test_auto_detection_in_general_tab_runs_in_worker_and_changes_only_on_apply_and_save(
    tmp_path, monkeypatch
):
    import video_ai_studio.ui.ai_settings as panel

    app = QApplication.instance() or QApplication([])
    threads = []
    data = machine(vram=4)

    def hardware(cancel):
        threads.append(QThread.currentThread())
        return data

    monkeypatch.setattr(panel, "hardware_info", hardware)
    monkeypatch.setattr(panel, "manage_ollama", lambda *a: pytest.fail("No network/model request"))
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"marker": "keep", "whisper_model": "large-v3"}))
    before = path.read_bytes()
    dialog = SettingsDialog(
        tmp_path,
        Settings(tmp_path / "output", whisper_model="large-v3"),
        lambda key, **p: translate("vi", key).format(**p),
    )
    dialog.show_tab("hardware")
    dialog.show()
    try:
        wait_for(app, lambda: dialog.ai._hardware is not None and not dialog.ai.busy)
        assert len(threads) == 1 and threads[0] != app.thread()
        assert (
            "16.0 GiB" in dialog.hardware_summary.text()
            and "4.0 GiB" in dialog.hardware_summary.text()
        )
        assert (
            dialog.device.currentText() == "cpu" and dialog.ai.whisper.currentText() == "large-v3"
        )
        assert "nặng hơn" in dialog.ai.whisper_advice.text()
        dialog.device_apply.click()
        assert (
            dialog.device.currentText() == "cuda" and dialog.compute.currentText() == "int8_float16"
        )
        assert "small" in dialog.ai.whisper_advice.text()
        dialog.ai.whisper_apply.click()
        assert dialog.ai.whisper.currentText() == "small"
        dialog.ai.model.setCurrentText("custom-model:7b")
        assert "tự nhập" in dialog.ai.translation_advice.text()
        dialog.ai.translation_apply.click()
        assert dialog.ai.model.currentText() == "qwen3.5:4b"
        assert path.read_bytes() == before and dialog.saved is None
        dialog._save()
        saved = load_settings(tmp_path)
        assert (saved.device, saved.compute_type, saved.whisper_model) == (
            "cuda",
            "int8_float16",
            "small",
        )
        assert json.loads(path.read_text())["marker"] == "keep"
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.ai.busy)
        dialog.deleteLater()


def test_advice_localizes_in_place_and_is_readonly_offline_even_with_invalid_ollama_url(
    tmp_path, monkeypatch
):
    import video_ai_studio.ui.ai_settings as panel

    app = QApplication.instance() or QApplication([])
    network_policy().set_mode("offline")
    monkeypatch.setattr(panel, "hardware_info", lambda _: machine())
    language = ["vi"]
    dialog = SettingsDialog(
        tmp_path,
        Settings(tmp_path / "out", whisper_model="large-v3"),
        lambda key, **p: translate(language[0], key).format(**p),
        read_only=True,
    )
    dialog.endpoint.setText("invalid unrelated endpoint")
    dialog.show()
    try:
        wait_for(app, lambda: dialog.ai._hardware is not None and not dialog.ai.busy)
        label = dialog.ai.whisper_advice
        language[0] = "en"
        dialog.retranslate()
        assert dialog.ai.whisper_advice is label and "Recommended model" in label.text()
        assert "logical processors" in dialog.hardware_summary.text()
        assert not dialog.device_apply.isEnabled() and not dialog.ai.whisper_apply.isEnabled()
        assert dialog.hardware_refresh.isEnabled()
        dialog._apply_device_advice()
        dialog.ai._apply_model("whisper")
        assert (
            dialog.device.currentText() == "cpu" and dialog.ai.whisper.currentText() == "large-v3"
        )
        assert not (tmp_path / "config.json").exists()
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.ai.busy)
        dialog.deleteLater()
