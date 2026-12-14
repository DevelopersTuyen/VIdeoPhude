"""GPU runtime readiness, verified/resumable installs and customer-facing controls."""

import hashlib
import io
import json
import os
import stat
from dataclasses import replace
from threading import Event
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import ctranslate2
import httpx
import pytest
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from test_hardware_advice import machine
from test_pipeline import StubDownloader, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import acceleration
from video_ai_studio.providers import cuda_runtime as runtime
from video_ai_studio.providers.asr import WhisperTranscriber
from video_ai_studio.providers.runtime_packages import PACKAGES, RuntimePackage
from video_ai_studio.providers.system_info import gpu_vendor
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.hardware_advice import recommend_hardware
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.dialogs import SettingsDialog
from video_ai_studio.ui.i18n import translate


def archive_bytes(entries=None):
    output = io.BytesIO()
    with ZipFile(output, "w", compression=ZIP_STORED) as bundle:
        for name, data in entries or [
            ("package/bin/cublas64_12.dll", b"controlled DLL"),
            ("package/LICENSE.txt", b"controlled terms"),
        ]:
            bundle.writestr(name, data)
    return output.getvalue()


def package_for(data):
    return RuntimePackage(
        "cublas",
        "cuBLAS test",
        "12.0",
        "https://developer.download.nvidia.com/compute/cuda/redist/test.zip",
        hashlib.sha256(data).hexdigest(),
        len(data),
        ("cublas64_12.dll",),
    )


@pytest.fixture(autouse=True)
def isolated_loader(monkeypatch):
    monkeypatch.setattr(runtime, "_handles", {})
    monkeypatch.setattr(runtime, "_directories", {})
    monkeypatch.setattr(runtime, "_validated", {})
    monkeypatch.setattr(runtime, "_needs_restart", False)
    monkeypatch.setattr(runtime, "uses_modern_gpu", lambda _: False)
    monkeypatch.setenv("PATH", os.environ.get("PATH", ""))


def fake_http(monkeypatch, handler):
    original = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs)
    )


def state(ready=False):
    return {
        "supported": True,
        "ready": ready,
        "components": {
            package.id: {"ready": ready, "missing": [] if ready else list(package.required)}
            for package in PACKAGES
        },
    }


def test_gpu_device_detection_does_not_recommend_cuda_if_dlls_cannot_load(monkeypatch, tmp_path):
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda _: {"float32", "int8"})
    monkeypatch.setattr(acceleration, "display_adapters", lambda: ["NVIDIA controlled GPU"])
    monkeypatch.setattr(acceleration, "computer_info", lambda _: machine(vram=4))
    monkeypatch.setattr(runtime, "search_directories", lambda *a: [])
    monkeypatch.setattr(
        runtime.ctypes,
        "WinDLL",
        lambda *a: (_ for _ in ()).throw(OSError("controlled missing library")),
    )
    data = acceleration.hardware_info(Event())
    assert data["cuda_count"] == 1 and not data["cuda_libraries_ready"]
    assert recommend_hardware(data).device == "cpu"
    with pytest.raises(WorkflowError, match="runtime.missing") as caught:
        acceleration.validate_requested_device(
            Settings(tmp_path, device="cuda", compute_type="auto")
        )
    assert "cublas64_12.dll" in caught.value.params["names"]


def test_preflight_loads_libraries_without_claiming_inference(monkeypatch):
    monkeypatch.setattr(runtime, "search_directories", lambda *a: [])
    seen = []
    monkeypatch.setattr(runtime.ctypes, "WinDLL", lambda name: seen.append(name) or object())
    result = runtime.probe_runtime(Event())
    assert result["ready"] and "cublas64_12.dll" in seen and "cudnn64_9.dll" in seen
    assert next(package.required[1] for package in PACKAGES if package.id == "nvrtc") not in seen
    again = runtime.probe_runtime(Event())
    assert again == result and len(seen) == len(set(seen))


def test_modern_gpu_checks_versions_even_when_older_dlls_load(monkeypatch):
    monkeypatch.setattr(runtime, "search_directories", lambda *a: [])
    monkeypatch.setattr(runtime.ctypes, "WinDLL", lambda name: object())
    monkeypatch.setattr(runtime, "modern_version_ok", lambda package: package.id != "cudnn")
    result = runtime.probe_runtime(Event(), modern_required=True)
    assert not result["ready"] and result["components"]["cudnn"]["upgrade"]
    assert result["components"]["cublas"]["ready"]


def test_restart_state_blocks_mixed_libraries_and_repeated_install(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "_needs_restart", True)
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    assert runtime.probe_runtime(Event())["restart_required"]
    with pytest.raises(WorkflowError, match="runtime.restart_check"):
        acceleration.validate_requested_device(
            Settings(tmp_path, device="cuda", compute_type="auto")
        )
    with pytest.raises(WorkflowError, match="runtime.restart_check"):
        runtime.install_runtime(lambda _: None, Event(), accepted=True)


def test_gpu_preflight_fails_before_downloading_video_or_creating_a_job(monkeypatch, tmp_path):
    from video_ai_studio.domain.workflow import Options, VideoInfo

    (tmp_path / "config.json").write_text(json.dumps({"device": "cuda", "compute_type": "auto"}))
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    monkeypatch.setattr(acceleration, "probe_runtime", lambda _: state())
    downloader = StubDownloader()
    pipeline = Pipeline(tmp_path, downloader, WhisperTranscriber(), StubTranslator())
    with pytest.raises(WorkflowError, match="runtime.missing"):
        pipeline.run(
            VideoInfo("https://example.com/video.mp4", "Controlled video"),
            Options(mode="transcribe", embed_subtitles=False),
            lambda _: None,
            Event(),
        )
    assert downloader.downloads == 0 and pipeline.last_job_dir is None


def test_download_verifies_sha_and_reuses_valid_cache(monkeypatch, tmp_path):
    data = archive_bytes()
    package = package_for(data)
    requests = []
    fake_http(
        monkeypatch, lambda request: requests.append(request) or httpx.Response(200, content=data)
    )
    target = runtime.download_package(package, tmp_path, lambda _: None, Event())
    assert target.read_bytes() == data and len(requests) == 1
    assert runtime.download_package(package, tmp_path, lambda _: None, Event()) == target
    assert len(requests) == 1


def test_cancelled_download_resumes_with_range_without_restarting(monkeypatch, tmp_path):
    data = archive_bytes(
        [("package/bin/cublas64_12.dll", b"A" * (2 * 1024**2)), ("package/LICENSE.txt", b"terms")]
    )
    package = package_for(data)
    ranges = []

    def server(request):
        value = request.headers.get("Range", "")
        ranges.append(value)
        if not value:
            return httpx.Response(200, content=data)
        start = int(value.removeprefix("bytes=").removesuffix("-"))
        return httpx.Response(
            206,
            headers={"Content-Range": f"bytes {start}-{len(data) - 1}/{len(data)}"},
            content=data[start:],
        )

    fake_http(monkeypatch, server)
    cancel = Event()
    with pytest.raises(Cancelled):
        runtime.download_package(package, tmp_path, lambda count: cancel.set(), cancel)
    partial = tmp_path / (package.sha256 + ".part")
    assert partial.stat().st_size == 1024**2
    path = runtime.download_package(package, tmp_path, lambda _: None, Event())
    assert path.read_bytes() == data and ranges == ["", "bytes=1048576-"]


@pytest.mark.parametrize(
    "mode", ["wrong_hash", "redirect", "bad_range", "offline", "untrusted_host"]
)
def test_invalid_downloads_never_become_installed_archives(monkeypatch, tmp_path, mode):
    data = archive_bytes()
    package = package_for(data)
    if mode == "wrong_hash":
        package = replace(package, sha256="0" * 64)
    if mode == "offline":
        network_policy().set_mode("offline")
    if mode == "untrusted_host":
        package = replace(package, url="https://example.org/code.zip")
    code = 302 if mode == "redirect" else 206 if mode == "bad_range" else 200
    fake_http(monkeypatch, lambda _: httpx.Response(code, content=data))
    with pytest.raises(WorkflowError):
        runtime.download_package(package, tmp_path, lambda _: None, Event())
    assert not list(tmp_path.glob("*.zip"))


@pytest.mark.parametrize(
    "bad",
    [
        "../escape.dll",
        "/absolute.dll",
        "package/bin/evil.dll",
        "package/bin/a:ads.dll",
        "package\\bin\\escape.dll",
    ],
)
def test_archive_paths_and_unknown_dlls_are_rejected(tmp_path, bad):
    data = archive_bytes([(bad, b"bad"), ("package/LICENSE.txt", b"terms")])
    source = tmp_path / "input.zip"
    source.write_bytes(data)
    destination = tmp_path / "stage"
    destination.mkdir()
    with pytest.raises(WorkflowError, match="runtime.invalid_files"):
        runtime.extract_package(package_for(data), source, destination, Event())
    assert not (destination / "installed.json").exists()


def test_symlinks_and_case_duplicate_zip_members_are_rejected(tmp_path):
    for case in ("link", "duplicate"):
        source = tmp_path / (case + ".zip")
        with ZipFile(source, "w") as bundle:
            if case == "link":
                entry = ZipInfo("package/bin/cublas64_12.dll")
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                bundle.writestr(entry, "outside")
            else:
                bundle.writestr("a/bin/cublas64_12.dll", "one")
                bundle.writestr("b/bin/CUBLAS64_12.dll", "two")
        destination = tmp_path / case
        destination.mkdir()
        with pytest.raises(WorkflowError, match="runtime.invalid_files"):
            runtime.extract_package(package_for(source.read_bytes()), source, destination, Event())


def test_completed_install_requires_valid_marker_and_untampered_dlls(monkeypatch, tmp_path):
    data = archive_bytes()
    package = package_for(data)
    monkeypatch.setattr(runtime, "PACKAGES", (package,))
    source = tmp_path / "archive.zip"
    source.write_bytes(data)
    name = "cublas-" + "a" * 32
    folder = tmp_path / name
    folder.mkdir()
    runtime.extract_package(package, source, folder, Event())
    runtime.save_active(tmp_path, {"cublas": name})
    assert runtime.installed_directory(package, tmp_path, Event()) == folder / "bin"
    assert list((folder / "licenses").rglob("LICENSE.txt"))
    (folder / "bin/cublas64_12.dll").write_bytes(b"corrupt")
    assert runtime.installed_directory(package, tmp_path, Event()) is None
    monkeypatch.setenv("PATH", str(folder / "bin"))
    monkeypatch.delenv("CUDA_PATH", raising=False)
    monkeypatch.delenv("CUDNN_PATH", raising=False)
    assert (folder / "bin").resolve() not in runtime.search_directories(tmp_path.resolve(), Event())
    (tmp_path / "active.json").write_text('{"cublas":"../escape"}')
    assert runtime.installed_directory(package, tmp_path, Event()) is None


@pytest.mark.parametrize("restart", [False, True])
def test_install_commits_only_verified_generation_and_reports_restart(
    monkeypatch, tmp_path, restart
):
    data = archive_bytes()
    package = package_for(data)
    source = tmp_path / "archive.zip"
    source.write_bytes(data)
    root = tmp_path / "runtime"
    monkeypatch.setattr(runtime, "PACKAGES", (package,))
    monkeypatch.setattr(runtime, "runtime_root", lambda: root)
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda _: {"float32"})
    monkeypatch.setattr(
        runtime, "probe_runtime", lambda *a, **k: {"components": {"cublas": {"ready": False}}}
    )
    monkeypatch.setattr(
        runtime, "download_package", lambda p, f, report, cancel: report(p.size) or source
    )
    monkeypatch.setattr(
        acceleration,
        "hardware_info",
        lambda cancel, load_libraries=True: {"cuda_libraries_ready": load_libraries},
    )
    if restart:
        runtime._handles["cublas64_12.dll"] = object()
    events = []
    result = runtime.install_runtime(events.append, Event(), accepted=True)
    assert result["runtime_restart"] is restart
    assert runtime.installed_directory(package, root, Event()) is not None
    assert events[-1]["percent"] == 100
    assert [event["percent"] for event in events] == sorted(event["percent"] for event in events)


def test_cancellation_before_commit_preserves_old_active_mapping(monkeypatch, tmp_path):
    data = archive_bytes()
    package = package_for(data)
    source = tmp_path / "archive.zip"
    source.write_bytes(data)
    root = tmp_path / "runtime"
    root.mkdir()
    runtime.save_active(root, {})
    original = (root / "active.json").read_bytes()
    monkeypatch.setattr(runtime, "PACKAGES", (package,))
    monkeypatch.setattr(runtime, "runtime_root", lambda: root)
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda _: {"float32"})
    monkeypatch.setattr(
        runtime, "probe_runtime", lambda *a, **k: {"components": {"cublas": {"ready": False}}}
    )
    monkeypatch.setattr(runtime, "download_package", lambda *a: source)
    extract = runtime.extract_package

    def cancel_after_extract(package, archive, stage, cancel):
        extract(package, archive, stage, cancel)
        cancel.set()

    monkeypatch.setattr(runtime, "extract_package", cancel_after_extract)
    with pytest.raises(Cancelled):
        runtime.install_runtime(lambda _: None, Event(), accepted=True)
    assert (root / "active.json").read_bytes() == original
    assert not list(root.glob("cublas-*")) and not list(root.glob("staging-*"))


def test_install_requires_explicit_terms_gpu_and_internet(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "runtime_root", lambda: tmp_path / "runtime")
    with pytest.raises(WorkflowError, match="runtime.accept_terms"):
        runtime.install_runtime(lambda _: None, Event())
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 0)
    with pytest.raises(WorkflowError, match="runtime.driver_required"):
        runtime.install_runtime(lambda _: None, Event(), accepted=True)
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types", lambda _: {"float32"})
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        runtime.install_runtime(lambda _: None, Event(), accepted=True)
    assert not (tmp_path / "runtime").exists()


def test_component_install_ui_consent_background_thread_localization_and_offline(
    tmp_path, monkeypatch
):
    import video_ai_studio.ui.ai_settings as panel

    app = QApplication.instance() or QApplication([])
    language = ["vi"]
    dialog = SettingsDialog(
        tmp_path,
        Settings(tmp_path / "out"),
        lambda key, **p: translate(language[0], key).format(**p),
    )
    hardware = machine(vram=4) | {"cuda_runtime": state(), "cuda_libraries_ready": False}
    dialog.ai._on_success("ai", 0, {"hardware": hardware})
    box = dialog.ai.runtime_components
    assert not box.install.isEnabled() and "Thiếu" in box.rows["cublas"].text()
    box.agreed.setChecked(True)
    assert box.install.isEnabled()
    calls = []

    def install(report, cancel, *, accepted):
        calls.append((accepted, QThread.currentThread() != app.thread()))
        return {"hardware": hardware | {"cuda_runtime": state(True), "cuda_libraries_ready": True}}

    monkeypatch.setattr(panel, "install_runtime", install)
    box.install.click()
    wait_for(app, lambda: not dialog.ai.busy)
    assert calls == [(True, True)] and not box.install.isEnabled()
    language[0] = "en"
    dialog.retranslate()
    assert box.install.text() == "Install missing components" and box.agreed.isChecked()
    network_policy().set_mode("offline")
    dialog.ai._network_changed()
    assert not box.terms.openExternalLinks() and not box.driver.isEnabled()
    assert not (tmp_path / "config.json").exists()
    dialog.reject()
    dialog.deleteLater()


def test_component_install_is_blocked_during_active_jobs_and_for_intel_amd(tmp_path):
    app = QApplication.instance() or QApplication([])
    dialog = SettingsDialog(
        tmp_path,
        Settings(tmp_path),
        lambda key, **p: translate("en", key).format(**p),
        read_only=True,
    )
    data = machine(vram=4) | {"cuda_runtime": state(), "cuda_libraries_ready": False}
    dialog.ai._on_success("ai", 0, {"hardware": data})
    box = dialog.ai.runtime_components
    box.agreed.setChecked(True)
    assert not box.install.isEnabled()
    dialog.ai._start("runtime_install")
    assert not dialog.ai.busy
    dialog.ai._on_success("ai", 0, {"hardware": machine() | {"cuda_runtime": state()}})
    assert "Intel/AMD" in box.hint.text() and not box.install.isEnabled()
    assert not box.driver.isEnabled()
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()


@pytest.mark.parametrize(
    "name,identifier,vendor",
    [
        ("Microsoft Basic Display Adapter", "PCI\\VEN_10DE&DEV_TEST", "nvidia"),
        ("Microsoft Basic Display Adapter", "PCI\\VEN_1002&DEV_TEST", "amd"),
        ("Microsoft Basic Display Adapter", "PCI\\VEN_8086&DEV_TEST", "intel"),
        ("AMD Radeon RX 6600", "", "amd"),
        ("Intel Arc A770", "", "intel"),
        ("NVIDIA GeForce RTX 5090", "", "nvidia"),
        ("Remote Display Adapter", "", "unknown"),
    ],
)
def test_vendor_detection_uses_pci_even_without_a_named_driver(name, identifier, vendor):
    assert gpu_vendor(name, identifier) == vendor


def test_multiple_gpu_brands_offer_only_their_official_driver_links(tmp_path, monkeypatch):
    from video_ai_studio.ui.runtime_components import QDesktopServices

    app = QApplication.instance() or QApplication([])
    dialog = SettingsDialog(
        tmp_path, Settings(tmp_path), lambda key, **p: translate("en", key).format(**p)
    )
    data = machine() | {
        "cuda_runtime": state(),
        "gpu_devices": [
            {"name": "Intel Arc", "vendor": "intel", "status": "detected"},
            {"name": "AMD Radeon", "vendor": "amd", "status": "detected"},
            {
                "name": "Microsoft Basic Display Adapter",
                "vendor": "nvidia",
                "status": "missing_driver",
            },
        ],
    }
    dialog.ai._on_success("ai", 0, {"hardware": data})
    box = dialog.ai.runtime_components
    assert "Driver missing" in box.gpu_summary.text()
    assert not box.install.isEnabled()  # No CUDA device/driver despite the PCI vendor.
    links = []
    monkeypatch.setattr(
        QDesktopServices, "openUrl", lambda url: links.append(url.toString()) or True
    )
    for vendor, expected in (
        ("nvidia", "www.nvidia.com"),
        ("amd", "www.amd.com"),
        ("intel", "www.intel.com"),
    ):
        box.driver_vendor.setCurrentIndex(box.driver_vendor.findData(vendor))
        box.driver.click()
        assert expected in links[-1]
    network_policy().set_mode("offline")
    dialog.ai._network_changed()
    before = len(links)
    box._open_driver()
    assert len(links) == before
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()


def test_runtime_progress_and_stop_are_visible_next_to_install_controls(tmp_path, monkeypatch):
    import video_ai_studio.ui.ai_settings as panel
    from video_ai_studio.domain.workflow import check_cancel

    app = QApplication.instance() or QApplication([])
    dialog = SettingsDialog(
        tmp_path, Settings(tmp_path), lambda key, **p: translate("en", key).format(**p)
    )
    data = machine(vram=4) | {"cuda_runtime": state(), "cuda_libraries_ready": False}
    dialog.ai._on_success("ai", 0, {"hardware": data})
    dialog.ai._hardware_attempted = True
    box = dialog.ai.runtime_components
    box.agreed.setChecked(True)

    def blocked(report, cancel, *, accepted):
        report(
            {
                "key": "runtime.downloading",
                "params": {"component": "Controlled", "downloaded": 42, "total": 100},
                "percent": 42,
            }
        )
        cancel.wait(10)
        check_cancel(cancel)

    monkeypatch.setattr(panel, "install_runtime", blocked)
    dialog.show()
    box.install.click()
    wait_for(app, lambda: box.progress.value() == 42)
    assert dialog.ai.busy and not box.install_stop.isHidden()
    assert "42/100" in box.install_status.text()
    box.install_stop.click()
    wait_for(app, lambda: not dialog.ai.busy)
    assert box.progress.isHidden() and box.install_stop.isHidden()
    assert not (tmp_path / "config.json").exists()
    dialog.reject()
    dialog.deleteLater()
