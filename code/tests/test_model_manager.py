"""Model management HTTP streaming, cache detection and responsive dialog lifecycle."""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.workflow import Cancelled, WorkflowError, check_cancel
from video_ai_studio.providers.model_manager import manage_ollama, manage_whisper
from video_ai_studio.storage.config import Settings, load_settings
from video_ai_studio.ui.dialogs import SettingsDialog
from video_ai_studio.ui.i18n import translate


@pytest.fixture
def ollama_api(tmp_path):
    calls, slow, release = [], Event(), Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, data, status=200):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/tags":
                self.respond(
                    {
                        "models": [
                            {"name": "qwen2.5:1.5b"},
                            {"name": "bge-embed:latest"},
                            {"name": "remote", "remote_host": "host"},
                        ]
                    }
                )
            else:
                self.respond({"models": [{"name": "qwen2.5:1.5b", "size_vram": 1048576}]})

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, data))
            if data["model"] == "broken":
                self.respond({"error": "registry unavailable"}, 500)
            elif data["model"] == "slow":
                slow.set()
                release.wait(5)
                try:
                    self.respond({"status": "success"})
                except (BrokenPipeError, ConnectionResetError):
                    pass
            elif self.path == "/api/pull":
                body = b'{"status":"pulling","total":100,"completed":42}\n{"status":"success"}\n'
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.respond({"done": True})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    serving = Thread(target=server.serve_forever, daemon=True)
    serving.start()
    settings = Settings(output_dir=tmp_path, ollama_url=f"http://127.0.0.1:{server.server_port}")
    yield settings, calls, slow
    release.set()
    server.shutdown()
    server.server_close()
    serving.join(3)


def test_ollama_inventory_pull_load_and_server_errors(ollama_api):
    settings, calls, _ = ollama_api
    events = []
    result = manage_ollama(settings, "check", "", events.append, Event())
    assert result == {
        "installed": ["qwen2.5:1.5b"],
        "running": ["qwen2.5:1.5b"],
        "running_devices": [{"name": "qwen2.5:1.5b", "size_vram": 1048576}],
    }
    manage_ollama(settings, "load", "qwen2.5:1.5b", events.append, Event())
    assert calls[-1] == (
        "/api/generate",
        {
            "model": "qwen2.5:1.5b",
            "stream": False,
            "keep_alive": "10m",
            "options": {"num_ctx": 4096},
        },
    )
    assert "prompt" not in calls[-1][1]
    manage_ollama(settings, "pull", "new-model", events.append, Event())
    assert events[0]["percent"] == 42
    with pytest.raises(WorkflowError, match="ai.not_installed"):
        manage_ollama(settings, "load", "missing", events.append, Event())
    with pytest.raises(WorkflowError) as error:
        manage_ollama(settings, "pull", "broken", events.append, Event())
    assert error.value.params["detail"] == "registry unavailable"
    for invalid in ("model-cloud", "../model", "https://remote/model", "name;cmd"):
        with pytest.raises(WorkflowError, match="ai.invalid_model"):
            manage_ollama(settings, "pull", invalid, events.append, Event())


def test_cancel_stops_pending_model_download(ollama_api):
    settings, _, started = ollama_api
    cancel, errors = Event(), []

    def run():
        try:
            manage_ollama(settings, "pull", "slow", lambda event: None, cancel)
        except Exception as exc:
            errors.append(exc)

    worker = Thread(target=run)
    worker.start()
    assert started.wait(5)
    cancel.set()
    worker.join(2)
    assert not worker.is_alive()
    assert isinstance(errors[0], Cancelled)


def test_whisper_partial_cache_is_not_ready_and_download_uses_inference_cache(
    tmp_path, monkeypatch
):
    import faster_whisper.utils
    import huggingface_hub

    (tmp_path / "config.json").write_text("{}")
    monkeypatch.setattr(
        faster_whisper.utils, "download_model", lambda *args, **kwargs: str(tmp_path)
    )
    assert not manage_whisper("base", False, lambda e: None, Event())["ready"]
    calls = []

    def download(repo, **kwargs):
        calls.append((repo, kwargs))
        (tmp_path / "model.bin").write_bytes(b"weights")
        (tmp_path / "tokenizer.json").write_text("{}")
        return str(tmp_path)

    monkeypatch.setattr(huggingface_hub, "snapshot_download", download)
    assert manage_whisper("base", True, lambda e: None, Event())["ready"]
    assert calls[0][0] == "Systran/faster-whisper-base"
    assert "local_dir" not in calls[0][1]


def wait_for(app, predicate):
    deadline = time.monotonic() + 5
    while not predicate():
        app.processEvents()
        assert time.monotonic() < deadline
        time.sleep(0.005)
    app.processEvents()


def test_settings_background_action_close_cancel_and_save_choices(tmp_path, monkeypatch):
    import video_ai_studio.ui.ai_settings as panel

    app = QApplication.instance() or QApplication([])
    started = Event()

    def fake_manage(settings, action, name, report, cancel):
        started.set()
        while not cancel.wait(0.01):
            pass
        check_cancel(cancel)

    monkeypatch.setattr(panel, "manage_ollama", fake_manage)

    def text(key, **params):
        return translate("vi", key).format(**params)

    dialog = SettingsDialog(tmp_path, Settings(tmp_path / "output"), text)
    dialog.show()
    assert not started.is_set()  # No network or model load merely from opening settings.
    dialog.ai._start("pull")
    wait_for(app, started.is_set)
    assert dialog.ai.busy and dialog.ai.stop.isEnabled()
    dialog.reject()
    wait_for(app, lambda: not dialog.ai.busy)
    assert not dialog.isVisible()
    dialog.deleteLater()


def test_settings_inventory_and_progress_are_localized(tmp_path, monkeypatch):
    import video_ai_studio.ui.ai_settings as panel

    app = QApplication.instance() or QApplication([])

    def fake_manage(settings, action, name, report, cancel):
        report({"key": "ai.downloading", "params": {"model": name}, "percent": 42})
        return {"installed": ["qwen2.5:1.5b"], "running": ["qwen2.5:1.5b"]}

    monkeypatch.setattr(panel, "manage_ollama", fake_manage)
    for language in ("vi", "en"):

        def text(key, **params):
            return translate(language, key).format(**params)

        dialog = SettingsDialog(tmp_path, Settings(tmp_path / "output"), text)
        dialog.ai._start("check")
        wait_for(app, lambda: not dialog.ai.busy)
        assert "qwen2.5:1.5b" in dialog.ai.inventory.toPlainText()
        assert dialog.ai.status.text() == text("ai.checked")
        assert dialog.ai.progress.value() == 42
        dialog.reject()
        dialog.deleteLater()
    dialog = SettingsDialog(tmp_path, Settings(tmp_path / "output"), text)
    dialog.ai.model.setCurrentText("qwen2.5:1.5b")
    dialog.ai.whisper.setCurrentText("small")
    dialog._save()
    assert load_settings(tmp_path).ollama_model == "qwen2.5:1.5b"
    assert load_settings(tmp_path).whisper_model == "small"
    dialog.deleteLater()
