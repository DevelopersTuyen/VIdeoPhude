"""Measured display-driver versions and advisory Ollama minimums, not GPU readiness."""

import ctypes
import json
from threading import Event
from types import SimpleNamespace

import httpx
import pytest
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication
from test_hardware_advice import machine
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import Cancelled
from video_ai_studio.providers import model_manager, system_info
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.hardware_advice import ollama_driver_advice
from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.dialogs import SettingsDialog
from video_ai_studio.ui.i18n import translate


@pytest.mark.parametrize(
    "version,capability,state,minimum",
    [
        ("569.99", (6, 1), "old", "570.00"),
        ("570.00", (6, 1), "minimum_met", "570.00"),
        ("582.78", (6, 1), "minimum_met", "570.00"),
        ("550.54", (5, 0), "old", "570.00"),
        ("549.99", (8, 6), "old", "550.00"),
        ("550.00", (8, 6), "minimum_met", "550.00"),
        ("620.01", (12, 0), "minimum_met", "550.00"),
        ("582.78", (3, 5), "unsupported", None),
        (None, (6, 1), "unknown", None),
        ("12.8", (6, 1), "unknown", None),  # CUDA API version is not a display driver version.
        ("32.0.15.8278", (6, 1), "unknown", None),
    ],
)
def test_measured_driver_is_compared_with_documented_minimum(version, capability, state, minimum):
    data = machine(vram=8)
    data["nvidia_driver"] = version
    data["nvidia_devices"][0].update(compute_major=capability[0], compute_minor=capability[1])
    result = ollama_driver_advice(data)
    assert result["state"] == state and result["minimum"] == minimum
    assert data["nvidia_driver"] == version


def test_unknown_compute_and_mixed_cards_cannot_claim_compatibility():
    assert ollama_driver_advice(machine())["state"] == "not_applicable"
    data = machine(vram=8)
    data["nvidia_driver"] = "582.78"
    assert ollama_driver_advice(data)["state"] == "capability_unknown"
    data["nvidia_devices"][0].update(compute_major=8, compute_minor=6)
    data["nvidia_devices"].append({"name": "Legacy", "compute_major": 6, "compute_minor": 1})
    data["nvidia_driver"] = "560.94"
    assert ollama_driver_advice(data)["state"] == "old"
    assert ollama_driver_advice(data)["minimum"] == "570.00"


@pytest.mark.parametrize("failure", ["none", "initialize", "read", "cancel"])
def test_nvapi_reads_display_version_and_balances_initialize_unload(monkeypatch, failure):
    calls, cancel = [], Event()

    def initialize():
        calls.append("initialize")
        return -1 if failure == "initialize" else 0

    def read(pointer, branch):
        calls.append("read")
        pointer[0] = 58278
        if failure == "cancel":
            cancel.set()
        return -1 if failure == "read" else 0

    def unload():
        calls.append("unload")
        return 0

    init = ctypes.CFUNCTYPE(ctypes.c_int)(initialize)
    get = ctypes.CFUNCTYPE(
        ctypes.c_int, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_char)
    )(read)
    end = ctypes.CFUNCTYPE(ctypes.c_int)(unload)
    addresses = {0x0150E828: init, 0x2926AAAD: get, 0xD22BDD7E: end}

    def query(key):
        return ctypes.cast(addresses[key], ctypes.c_void_p).value

    def dll(name, **params):
        assert name == "nvapi64.dll" and params == {"winmode": 0x800}
        return SimpleNamespace(nvapi_QueryInterface=query)

    monkeypatch.setattr(ctypes, "WinDLL", dll)
    if failure == "cancel":
        with pytest.raises(Cancelled):
            system_info.nvidia_driver_version(cancel)
    else:
        result = system_info.nvidia_driver_version(cancel)
        assert result == ("582.78" if failure == "none" else None)
    assert calls == (
        ["initialize"] if failure == "initialize" else ["initialize", "read", "unload"]
    )


def test_missing_nvapi_is_unknown_and_does_not_start_a_process(monkeypatch):
    def missing(*args, **kwargs):
        raise OSError("NVIDIA driver API is unavailable")

    monkeypatch.setattr(ctypes, "WinDLL", missing)
    assert system_info.nvidia_driver_version(Event()) is None
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        system_info.nvidia_driver_version(cancel)


@pytest.mark.parametrize("version", ["0.40.13", None, "malformed"])
def test_optional_ollama_version_does_not_break_inventory(monkeypatch, tmp_path, version):
    original = httpx.AsyncClient
    paths = []

    def respond(request):
        paths.append(request.url.path)
        if request.url.path == "/api/version":
            return (
                httpx.Response(200, json={"version": version})
                if version is not None
                else httpx.Response(404)
            )
        return httpx.Response(200, json={"models": []})

    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(respond), **kw)
    )
    result = model_manager.manage_ollama(Settings(tmp_path), "check", "", lambda _: None, Event())
    assert result["installed"] == [] and result["running"] == []
    assert result.get("ollama_version") == (version if version == "0.40.13" else None)
    assert paths == ["/api/tags", "/api/ps", "/api/version"]


def test_driver_warning_and_link_retranslate_stay_readonly_and_lock_offline(monkeypatch, tmp_path):
    import video_ai_studio.ui.ai_settings as panel

    app = QApplication.instance() or QApplication([])
    data = machine(vram=8)
    data["nvidia_driver"] = "560.94"
    data["nvidia_devices"][0].update(compute_major=6, compute_minor=1)
    monkeypatch.setattr(panel, "hardware_info", lambda cancel: data)
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    language = ["vi"]
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"marker": "keep"}))
    before = path.read_bytes()
    dialog = SettingsDialog(
        tmp_path,
        Settings(tmp_path),
        lambda key, **p: translate(language[0], key).format(**p),
        read_only=True,
    )
    dialog.show()
    try:
        wait_for(app, lambda: dialog.ai._hardware is not None and not dialog.ai.busy)
        label, button = dialog.ai.driver_advice, dialog.ai.driver_update
        assert "560.94" in label.text() and "570.00" in label.text()
        assert "thấp hơn" in label.text() and "560.94" in dialog.hardware_summary.text()
        dialog.show_tab("hardware")
        app.processEvents()
        summary = dialog.hardware_summary
        assert summary.height() >= summary.heightForWidth(summary.width())
        dialog.show_tab("translation")
        app.processEvents()
        assert button.isEnabled() and not dialog.save_button.isEnabled()
        button.click()
        assert opened == ["https://www.nvidia.com/Download/index.aspx"]
        language[0] = "en"
        dialog.retranslate()
        assert dialog.ai.driver_advice is label and "below" in label.text()
        dialog.ai._render_ollama_devices({"ollama_version": "0.40.13"})
        assert "0.40.13" in dialog.ai.inventory.toPlainText()
        network_policy().set_mode("offline")
        dialog.ai._network_changed()
        assert not button.isEnabled()
        dialog.ai._open_nvidia_driver()
        assert len(opened) == 1 and path.read_bytes() == before
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.ai.busy)
        dialog.deleteLater()
        app.processEvents()
