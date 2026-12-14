"""Settings inspection during work and requested versus actual Whisper acceleration."""

import sys
from threading import Event
from types import SimpleNamespace

import ctranslate2
import pytest
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from test_job_queue import start_video
from test_job_queue import window as window
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import Options, WorkflowError
from video_ai_studio.providers import acceleration, asr
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.config import Settings, load_settings
from video_ai_studio.ui.dialogs import SettingsDialog
from video_ai_studio.ui.i18n import translate


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


def test_settings_can_be_inspected_during_active_task_without_mutation(app, window, monkeypatch):
    import video_ai_studio.ui.ai_settings as panel

    job = start_video(app, window, "active-settings")
    wait_for(app, lambda: window.transcriber.started == [job])
    threads = []

    def hardware(cancel):
        threads.append(QThread.currentThread())
        return {
            "adapters": ["Controlled adapter"],
            "cuda_count": 0,
            "cuda_types": [],
            "cpu_types": ["int8", "float32"],
            "cuda_error": "",
        }

    monkeypatch.setattr(panel, "hardware_info", hardware)
    monkeypatch.setattr(panel, "manage_ollama", lambda *a: pytest.fail("No model mutation"))
    observed = []

    def inspect(dialog):
        observed.append(dialog)
        assert dialog.read_only and not dialog.save_button.isEnabled()
        assert not dialog.device.isEnabled() and not dialog.compute.isEnabled()
        before = (
            (dialog.root / "config.json").read_bytes()
            if (dialog.root / "config.json").exists()
            else None
        )
        dialog._save()
        assert dialog.saved is None
        after = (
            (dialog.root / "config.json").read_bytes()
            if (dialog.root / "config.json").exists()
            else None
        )
        assert before == after
        for action in ("load", "pull", "service", "whisper_pull", "catalog_pull:nllb_600m"):
            dialog.ai._start(action)
            assert not dialog.ai.busy
        dialog.ai.hardware_button.click()
        wait_for(app, lambda: not dialog.ai.busy)
        assert threads and all(thread != app.thread() for thread in threads)
        assert "Controlled adapter" in dialog.ai.hardware_status.text()
        assert not dialog.endpoint.isEnabled() and not dialog.ai.model.isEnabled()
        hardware_button = dialog.ai.hardware_button
        window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
        assert dialog.ai.hardware_button is hardware_button
        assert hardware_button.text() == translate("en", "ai.hardware_check")
        assert dialog.ai._actions["whisper_check"].text() == translate("en", "ai.whisper_check")
        assert "Auto uses CPU" in dialog.ai.hardware_status.text()
        assert not dialog.save_button.isEnabled()
        return 0

    monkeypatch.setattr(SettingsDialog, "exec", inspect)
    assert window.settings_button.isEnabled()
    window.settings_button.click()
    assert observed and window._jobs.entry(job).active
    window.new_task_button.click()
    assert not window._busy and window._jobs.entry(job).active
    window.settings_button.click()
    assert len(observed) == 2 and observed[-1].read_only


def test_idle_settings_remain_editable_and_save_auto(app, tmp_path):
    dialog = SettingsDialog(
        tmp_path, Settings(tmp_path / "output"), lambda key, **p: translate("vi", key).format(**p)
    )
    assert dialog.save_button.isEnabled() and dialog.device.isEnabled()
    dialog.device.setCurrentText("auto")
    dialog.compute.setCurrentText("auto")
    dialog._save()
    assert load_settings(tmp_path).device == "auto"
    assert load_settings(tmp_path).compute_type == "auto"
    dialog.deleteLater()


def test_ollama_memory_status_does_not_claim_full_gpu_execution(app, tmp_path, monkeypatch):
    import video_ai_studio.ui.ai_settings as panel

    def check(*args):
        return {
            "installed": ["cpu-model", "mixed-model"],
            "running": ["cpu-model", "mixed-model"],
            "running_devices": [
                {"name": "cpu-model", "size_vram": 0},
                {"name": "mixed-model", "size_vram": 1024**2},
            ],
        }

    monkeypatch.setattr(panel, "manage_ollama", check)
    dialog = SettingsDialog(
        tmp_path,
        Settings(tmp_path / "output"),
        lambda key, **p: translate("en", key).format(**p),
        read_only=True,
    )
    dialog.ai._start("check")
    wait_for(app, lambda: not dialog.ai.busy)
    content = dialog.ai.inventory.toPlainText()
    assert "cpu-model: GPU memory = 0" in content
    assert "mixed-model: 1 MiB" in content and "100%" not in content
    assert not dialog.ai.model.isEnabled() and not dialog.ai._actions["load"].isEnabled()
    dialog.reject()
    dialog.deleteLater()


def test_explicit_cuda_and_incompatible_cpu_type_report_actionable_errors(monkeypatch, tmp_path):
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 0)
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda _: {"int8", "float32"})
    with pytest.raises(WorkflowError, match="asr.cuda_unavailable"):
        acceleration.validate_requested_device(Settings(tmp_path, device="cuda"))
    with pytest.raises(WorkflowError, match="asr.compute_unsupported"):
        acceleration.validate_requested_device(
            Settings(tmp_path, device="cpu", compute_type="float16")
        )
    acceleration.validate_requested_device(Settings(tmp_path, device="auto", compute_type="auto"))


@pytest.mark.parametrize(
    "message,key",
    [
        ("Library cublas64_12.dll is not found or cannot be loaded", "asr.cuda_libraries"),
        ("Unable to load any of {cudnn_ops64_9.dll}", "asr.cuda_libraries"),
        ("CUDA failed with error out of memory", "asr.cuda_memory"),
        ("CUBLAS_STATUS_ALLOC_FAILED", "asr.cuda_memory"),
        ("CUDA driver version is insufficient for CUDA runtime version", "asr.cuda_driver"),
        ("CUDNN_STATUS_EXECUTION_FAILED", "asr.device_error"),
    ],
)
@pytest.mark.parametrize("lazy", [False, True])
def test_actual_cuda_errors_show_the_correct_recovery(monkeypatch, tmp_path, message, key, lazy):
    class Model:
        model = SimpleNamespace(device="cuda", compute_type="float16")

        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, *args, **kwargs):
            def stream():
                raise RuntimeError(message)
                yield

            if not lazy:
                raise RuntimeError(message)
            return stream(), SimpleNamespace(language="en", duration=1)

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Model))
    monkeypatch.setattr(asr, "cached_model_path", lambda _: tmp_path)
    with pytest.raises(WorkflowError) as caught:
        asr.WhisperTranscriber().transcribe(
            tmp_path / "unused.mp4",
            Options(),
            Settings(tmp_path, device="auto"),
            lambda _: None,
            Event(),
        )
    assert caught.value.key == key
    for language in ("vi", "en"):
        assert message in translate(language, key).format(**caught.value.params)


def test_driver_query_failure_is_actionable_and_hardware_check_survives(monkeypatch, tmp_path):
    def fail():
        raise RuntimeError("CUDA driver version is insufficient")

    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", fail)
    monkeypatch.setattr(acceleration, "display_adapters", lambda: ["NVIDIA test"])
    with pytest.raises(WorkflowError, match="asr.cuda_driver"):
        acceleration.validate_requested_device(Settings(tmp_path, device="cuda"))
    hardware = acceleration.hardware_info(Event())
    assert hardware["cuda_count"] == 0 and "CUDA driver" in hardware["cuda_error"]
    assert hardware["adapters"] == ["NVIDIA test"]
    assert (
        acceleration.device_error(RuntimeError("cudnn library missing"), "cpu", "int8").key
        == "asr.device_error"
    )


def test_cuda_guide_is_available_during_tasks_retranslates_and_locks_links_offline(app, tmp_path):
    language = ["vi"]
    dialog = SettingsDialog(
        tmp_path,
        Settings(tmp_path / "output"),
        lambda key, **p: translate(language[0], key).format(**p),
        read_only=True,
    )
    panel = dialog.ai
    button, guide = panel.cuda_help_button, panel.cuda_guide
    assert button.isEnabled() and guide.isHidden()
    button.click()
    assert not guide.isHidden() and guide.openExternalLinks()
    panel._hardware = {
        "cuda_count": 0,
        "cuda_types": [],
        "cpu_types": ["int8"],
        "adapters": [],
        "cuda_error": "Library cublas64_12.dll is not found",
    }
    language[0] = "en"
    panel.retranslate()
    assert panel.cuda_guide is guide and panel.cuda_help_button is button
    assert "CUDA setup" in button.text() and "CUDA Toolkit 12.x" in guide.text()
    assert "CUDA 12.x" in panel.hardware_status.text()
    assert not guide.isHidden() and button.isChecked()
    network_policy().set_mode("offline")
    panel._network_changed()
    assert button.isEnabled() and not guide.openExternalLinks()
    assert not panel._actions["whisper_pull"].isEnabled()
    dialog.reject()
    dialog.deleteLater()


def test_runtime_log_uses_engine_device_instead_of_requested_auto(monkeypatch, tmp_path):
    calls = []

    class Model:
        def __init__(self, path, **kwargs):
            calls.append(kwargs)
            self.model = SimpleNamespace(device="cuda", compute_type="int8_float16")

        def transcribe(self, *args, **kwargs):
            return iter([SimpleNamespace(start=0, end=1, text="A sentence")]), SimpleNamespace(
                language="en", duration=1
            )

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Model))
    monkeypatch.setattr(asr, "cached_model_path", lambda _: tmp_path)
    transcriber = asr.WhisperTranscriber()
    events = []
    transcriber.transcribe(
        tmp_path / "unused.mp4",
        Options(),
        Settings(tmp_path, device="auto", compute_type="auto"),
        events.append,
        Event(),
    )
    assert calls[0]["device"] == "auto" and calls[0]["compute_type"] == "auto"
    runtime = next(event for event in events if event.message == "asr.runtime")
    assert runtime.params["device"] == "cuda" and runtime.params["requested"] == "auto"
    assert runtime.params["compute"] == "int8_float16"


def test_compute_or_device_load_error_is_not_treated_as_missing_download(monkeypatch, tmp_path):
    import video_ai_studio.providers.model_manager as models

    def fail(*args, **kwargs):
        raise ValueError("controlled backend failure")

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=fail))
    monkeypatch.setattr(asr, "cached_model_path", lambda _: tmp_path)
    monkeypatch.setattr(
        models, "manage_whisper", lambda *a: pytest.fail("No model download on backend failure")
    )
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="asr.device_error"):
        asr.WhisperTranscriber().transcribe(
            tmp_path / "unused.mp4",
            Options(),
            Settings(tmp_path, device="auto"),
            lambda _: None,
            Event(),
        )


@pytest.mark.parametrize("lazy", [False, True])
def test_cuda_library_failure_at_inference_is_reported_as_device_error(monkeypatch, tmp_path, lazy):
    class Model:
        model = SimpleNamespace(device="cuda", compute_type="float16")

        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, *args, **kwargs):
            def fail():
                raise RuntimeError("controlled missing CUDA library")
                yield

            if not lazy:
                raise RuntimeError("controlled missing CUDA library")
            return fail(), SimpleNamespace(language="en", duration=1)

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Model))
    monkeypatch.setattr(asr, "cached_model_path", lambda _: tmp_path)
    with pytest.raises(WorkflowError, match="asr.device_error"):
        asr.WhisperTranscriber().transcribe(
            tmp_path / "unused.mp4",
            Options(),
            Settings(tmp_path, device="auto"),
            lambda _: None,
            Event(),
        )
