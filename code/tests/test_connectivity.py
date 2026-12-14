"""Offline controls, provider enforcement, cached inference and reconnect authorization."""

import os
from threading import Event, Thread
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import httpx
import pytest
from PySide6.QtCore import QObject, QSettings, QTimer, Signal
from PySide6.QtWidgets import QApplication, QLineEdit
from test_licensing import DEVICE, KEY, Server, plain_cipher
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import AudioOptions, Options, VideoInfo, WorkflowError
from video_ai_studio.licensing.manager import LicenseManager
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.licensing.transport import LicenseTransport
from video_ai_studio.providers.asr import WhisperTranscriber
from video_ai_studio.providers.downloader import YtDlpDownloader
from video_ai_studio.providers.model_manager import manage_ollama, manage_whisper
from video_ai_studio.providers.speech import SpeechSynthesizer
from video_ai_studio.services.connectivity import NetworkPolicy, network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.ai_settings import AISettingsPanel
from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
from video_ai_studio.ui.connectivity import ConnectivityMonitor
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.license_dialog import LicenseDialog
from video_ai_studio.ui.main_window import MainWindow


def text(key, **params):
    return translate("vi", key).format(**params)


def test_closed_window_cannot_start_an_offline_cache_worker(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(
        settings=QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat),
        pipeline=Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator()),
    )
    window.show()
    app.processEvents()
    try:
        window.close()
        wait_for(app, lambda: not window._tasks)
        assert window._closing
        monkeypatch.setattr(
            window, "_launch", lambda *args: pytest.fail("No new worker after close")
        )
        network_policy().set_mode("offline")
        window._network_changed()
        assert not window._tasks
    finally:
        window.deleteLater()
        app.processEvents()


def granted(tmp_path):
    server = Server()
    manager = LicenseManager(
        server.policy,
        LicenseStore("video-o-t", tmp_path / "lease.bin", cipher=plain_cipher),
        server,
        DEVICE,
        lambda: server.now,
        lambda: 0,
    )
    manager.activate(KEY, Event())
    return manager, server


def test_offline_policy_is_closed_for_public_endpoints_but_keeps_loopback():
    policy = NetworkPolicy()
    with pytest.raises(WorkflowError, match="network.checking"):
        policy.require_internet()
    policy.set_mode("offline")
    for url in (
        "https://example.com",
        "http://localhost.evil",
        "http://127.0.0.1.evil",
        "http://192.168.1.3:11434",
    ):
        with pytest.raises(WorkflowError, match="network.offline"):
            policy.require_url(url)
    for url in ("http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434"):
        policy.require_url(url)
    policy.set_mode("online")
    policy.authorize_online = lambda: False
    with pytest.raises(WorkflowError, match="network.license_check"):
        policy.require_internet()
    policy.require_connection()  # License validation itself must still be able to run.


def test_network_loss_cancels_active_online_operations_only():
    policy = NetworkPolicy("online")
    online, local = Event(), Event()
    with policy.operation(online), policy.operation(local, "http://127.0.0.1:11434"):
        policy.set_mode("offline")
        assert online.is_set() and not local.is_set()


def test_license_callback_does_not_hold_network_lock():
    policy = NetworkPolicy("online")
    completed = Event()
    callbacks = []
    workers = []

    def authorize():
        def read_connection():
            assert policy.connected
            completed.set()

        worker = Thread(target=read_connection)
        workers.append(worker)
        worker.start()
        callbacks.append(completed.wait(1))
        return True

    policy.authorize_online = authorize
    with policy.operation(Event()):
        pass
    for worker in workers:
        worker.join(timeout=2)
    assert callbacks == [True]  # Concurrent license responses must never deadlock.


def test_provider_entry_points_block_network_before_creating_clients(tmp_path, monkeypatch):
    network_policy().set_mode("offline")
    calls = []
    monkeypatch.setattr(
        "video_ai_studio.providers.model_manager.local_models",
        lambda *a, **k: calls.append("ollama"),
    )
    with pytest.raises(WorkflowError, match="network.offline"):
        YtDlpDownloader().probe("https://example.com/video", Event())
    with pytest.raises(WorkflowError, match="network.offline"):
        YtDlpDownloader().download(
            VideoInfo("https://example.com/video", "Video"), tmp_path, lambda p: None, Event()
        )
    with pytest.raises(WorkflowError, match="network.offline"):
        manage_ollama(Settings(output_dir=tmp_path), "pull", "qwen2.5:3b", lambda p: None, Event())
    with pytest.raises(WorkflowError, match="network.offline"):
        manage_whisper("base", True, lambda p: None, Event())
    with pytest.raises(WorkflowError, match="network.offline"):
        SpeechSynthesizer().synthesize(
            "hello",
            "en",
            AudioOptions(generate_voice=True, allow_online=True),
            tmp_path / "voice.wav",
            Event(),
        )
    assert not calls


def test_incomplete_whisper_cache_cannot_trigger_hidden_tokenizer_download(tmp_path, monkeypatch):
    import faster_whisper
    import faster_whisper.utils

    network_policy().set_mode("offline")
    (tmp_path / "model.bin").write_bytes(b"model")
    (tmp_path / "config.json").write_text("{}")
    monkeypatch.setattr(
        faster_whisper.utils, "download_model", lambda name, **params: str(tmp_path)
    )
    constructor_calls = []
    monkeypatch.setattr(faster_whisper, "WhisperModel", lambda *a, **k: constructor_calls.append(k))
    with pytest.raises(WorkflowError, match="network.model_missing"):
        WhisperTranscriber().transcribe(
            tmp_path / "video.mp4",
            Options(),
            Settings(output_dir=tmp_path),
            lambda p: None,
            Event(),
        )
    assert constructor_calls == []


def test_complete_whisper_cache_can_transcribe_offline_without_network(tmp_path, monkeypatch):
    import faster_whisper
    import faster_whisper.utils

    network_policy().set_mode("offline")
    for name in ("model.bin", "config.json", "tokenizer.json"):
        (tmp_path / name).write_bytes(b"cache")

    def folder(name, **params):
        assert params == {"local_files_only": True}
        return str(tmp_path)

    monkeypatch.setattr(faster_whisper.utils, "download_model", folder)

    def model(path, **params):
        assert path == str(tmp_path) and params["local_files_only"] is True
        return SimpleNamespace(
            transcribe=lambda *a, **k: (
                iter([SimpleNamespace(text="Hello", start=0.0, end=1.0)]),
                SimpleNamespace(language="en", duration=1.0),
            )
        )

    monkeypatch.setattr(faster_whisper, "WhisperModel", model)
    segments, language = WhisperTranscriber().transcribe(
        tmp_path / "video.mp4", Options(), Settings(output_dir=tmp_path), lambda p: None, Event()
    )
    assert segments[0].text == "Hello" and language == "en"


def test_pipeline_blocks_remote_sources_before_download(tmp_path):
    network_policy().set_mode("offline")
    pipeline = Pipeline(
        tmp_path, StubDownloader(), StubTranscriber(), StubTranslator(), authorize=lambda: None
    )
    with pytest.raises(WorkflowError, match="network.offline"):
        pipeline.run(
            VideoInfo("https://example.com/video", "Video"),
            Options(mode="download"),
            lambda p: None,
            Event(),
        )
    assert pipeline.downloader.downloads == 0


@pytest.mark.parametrize("result", ["active", "revoked"])
def test_main_window_offline_controls_and_online_license_recheck(tmp_path, monkeypatch, result):
    app = QApplication.instance() or QApplication([])
    manager, server = granted(tmp_path)
    network_policy().authorize_online = lambda: manager.status().allowed and manager.status().online
    network_policy().set_mode("offline")
    monkeypatch.setattr(
        "video_ai_studio.providers.model_manager.manage_whisper",
        lambda name, *a: {"ready": name == "base"},
    )
    window = MainWindow(project_root=tmp_path, license_manager=manager)
    window.show()
    wait_for(app, lambda: window._cache_worker is None)
    assert not window.source_input.isEnabled() and window.browse_button.isEnabled()
    assert window.model_selector.isEnabled()
    assert window.model_selector.model().item(window.model_selector.findText("base")).isEnabled()
    assert (
        not window.model_selector.model()
        .item(window.model_selector.findText("large-v3"))
        .isEnabled()
    )
    window.source_input.setText("https://example.com/video")
    window._start_probe()
    assert window._probe_worker is None and window._error.key == "network.offline"
    local = tmp_path / "local.mp4"
    local.write_bytes(b"local")
    window.source_input.blockSignals(True)
    window.source_input.setText(str(local))
    window.source_input.blockSignals(False)
    window._info = VideoInfo(str(local), "Local", local_path=str(local))
    window._refresh_controls()
    assert window.start_button.isEnabled()
    server.status = result
    entered, release = Event(), Event()
    request = server.request

    def pending_request(*args):
        entered.set()
        assert release.wait(15), "Test did not release the license response"
        return request(*args)

    monkeypatch.setattr(server, "request", pending_request)
    network_policy().set_mode("online")
    try:
        window._network_changed()
        wait_for(app, entered.is_set)
        assert not window.source_input.isEnabled()
    finally:
        release.set()
    wait_for(app, lambda: window._license_worker is None)
    assert server.calls[-1]["action"] == "validate"
    assert window.source_input.isEnabled() == (result == "active")
    window.close()
    window.deleteLater()
    app.processEvents()


def test_model_download_controls_are_disabled_and_handlers_still_guard(tmp_path):
    app = QApplication.instance() or QApplication([])
    network_policy().set_mode("offline")
    panel = AISettingsPanel(
        Settings(output_dir=tmp_path), QLineEdit("http://127.0.0.1:11434"), text
    )
    assert not panel._actions["pull"].isEnabled()
    assert not panel._actions["whisper_pull"].isEnabled()
    assert panel._actions["check"].isEnabled() and panel._actions["whisper_check"].isEnabled()
    assert not panel.guide.openExternalLinks()
    panel._start("pull")
    assert panel._thread is None and panel.status.text() == text("network.offline")
    panel.deleteLater()
    app.processEvents()


def test_audio_dialog_blocks_edge_but_preserves_installed_voice_choice(tmp_path):
    app = QApplication.instance() or QApplication([])
    network_policy().set_mode("offline")
    dialog = AudioOptionsDialog(
        tmp_path,
        AudioOptions(generate_voice=True, allow_online=True),
        "en",
        "hello",
        text,
        SpeechSynthesizer(),
    )
    assert not dialog.engine.model().item(dialog.engine.findData("edge")).isEnabled()
    assert not dialog.listen.isEnabled() and not dialog.apply.isEnabled()
    dialog._listen()
    assert dialog._thread is None and dialog.status.text() == text("network.offline")
    dialog.engine.setCurrentIndex(dialog.engine.findData("windows"))
    assert dialog.listen.isEnabled() and dialog.apply.isEnabled()
    dialog.close()
    dialog.deleteLater()
    app.processEvents()


def test_offline_startup_disables_license_network_actions_without_sending_requests(tmp_path):
    app = QApplication.instance() or QApplication([])
    manager, server = granted(tmp_path)
    requests = []
    manager.transport = LicenseTransport(
        httpx.MockTransport(lambda request: requests.append(request))
    )
    network_policy().set_mode("offline")
    dialog = LicenseDialog(manager, text, auto_refresh=True, startup_check=True)
    dialog.show()
    wait_for(app, lambda: dialog._thread is None and not dialog._refresh_queued)
    assert requests == [] and dialog.continue_button.isEnabled()
    assert (
        not dialog.save_key.isEnabled()
        and not dialog.refresh.isEnabled()
        and not dialog.release.isEnabled()
    )
    assert dialog.clear_key.isEnabled()  # Local Key management remains available offline.
    assert text("license.using_offline") in dialog.details.text()
    dialog.close()
    dialog.deleteLater()
    app.processEvents()


def test_connectivity_monitor_falls_back_asynchronously_without_real_http(monkeypatch):
    app = QApplication.instance() or QApplication([])
    network_policy().set_mode("unknown")
    monitor = ConnectivityMonitor()
    monitor.info = None
    calls, statuses = [], iter([None, 200])

    class Reply(QObject):
        finished = Signal()

        def __init__(self, status):
            super().__init__()
            self.status = status

        def attribute(self, name):
            return self.status

        def abort(self):
            self.finished.emit()

    def head(request):
        calls.append(request.url().toString())
        reply = Reply(next(statuses))
        QTimer.singleShot(0, reply.finished.emit)
        return reply

    monkeypatch.setattr(monitor.manager, "head", head)
    wait_for(app, lambda: network_policy().connected)
    assert calls == list(ConnectivityMonitor.CHECKS)
    monitor.close()
    monitor.deleteLater()
    app.processEvents()
