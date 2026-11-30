"""Exercise the actual HTTP adapter against a local controlled Ollama-shaped API."""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest

from video_ai_studio.domain.workflow import Cancelled, Segment
from video_ai_studio.providers.translation import OllamaTranslator
from video_ai_studio.storage.config import Settings

pytestmark = pytest.mark.integration


def test_ollama_http_batches_retry_and_id_mapping(tmp_path):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, data):
            body = json.dumps(data).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            assert self.path == "/api/tags"
            self.respond({"models": [{"name": "qwen3:4b"}]})

        def do_POST(self):
            assert self.path == "/api/chat"
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(request)
            segments = json.loads(request["messages"][1]["content"])
            translations = (
                []
                if len(requests) == 1
                else [{"id": row["id"], "text": f"Dịch {row['id']}"} for row in reversed(segments)]
            )
            self.respond({"message": {"content": json.dumps({"translations": translations})}})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        settings = Settings(
            output_dir=tmp_path,
            ollama_url=f"http://127.0.0.1:{server.server_port}",
            ollama_model="qwen3:4b",
        )
        translator = OllamaTranslator()
        translator.prepare(settings, Event())
        source = [Segment(index, index, index + 1, "Hello", "Hello") for index in range(1, 10)]
        result = translator.translate(source, "vi", settings, lambda event: None, Event())
        assert [item.text for item in result] == [f"Dịch {index}" for index in range(1, 10)]
        assert len(requests) == 3
        assert all(
            request["stream"] is False and request["format"]["type"] == "object"
            for request in requests
        )
        assert [(item.id, item.start, item.end) for item in result] == [
            (item.id, item.start, item.end) for item in source
        ]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_stop_cancels_a_pending_translation_request(tmp_path):
    started, release, cancel = Event(), Event(), Event()
    errors = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            started.set()
            release.wait(timeout=5)
            try:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    serving = Thread(target=server.serve_forever, daemon=True)
    serving.start()
    settings = Settings(output_dir=tmp_path, ollama_url=f"http://127.0.0.1:{server.server_port}")

    def run():
        try:
            OllamaTranslator().translate(
                [Segment(1, 0, 1, "Hello", "Hello")], "vi", settings, lambda event: None, cancel
            )
        except Exception as exc:
            errors.append(exc)

    worker = Thread(target=run)
    worker.start()
    try:
        assert started.wait(timeout=5)
        before = time.monotonic()
        cancel.set()
        worker.join(timeout=2)
        assert not worker.is_alive()
        assert errors and isinstance(errors[0], Cancelled)
        assert time.monotonic() - before < 2
    finally:
        release.set()
        worker.join(timeout=5)
        server.shutdown()
        server.server_close()
        serving.join(timeout=3)
