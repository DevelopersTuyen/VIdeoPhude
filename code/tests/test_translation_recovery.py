"""Token-repeat recovery, actionable server errors and batch checkpoint persistence."""

import json
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import httpx
import pytest

from video_ai_studio.domain.workflow import Segment, WorkflowError
from video_ai_studio.providers.model_manager import manage_ollama
from video_ai_studio.providers.translation import OllamaTranslator, server_error
from video_ai_studio.services.translation import translate_with_checkpoint
from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.i18n import translate


def rows(count=8):
    return [
        Segment(index, float(index), float(index + 1), f"Source {index}", f"Source {index}")
        for index in range(1, count + 1)
    ]


TOOLCHAIN_FAILURE = (
    "llama-server process has terminated: exit status 0xc0000409: "
    "The system detected an overrun of a stack-based buffer in this application. "
    "CUDA error: the provided PTX was compiled with an unsupported toolchain."
)


@pytest.mark.parametrize(
    "detail",
    [
        TOOLCHAIN_FAILURE,
        "CUDA_ERROR_UNSUPPORTED_PTX_VERSION (222)",
        "CUDA error: unsupported PTX version",
        "Server diagnostic: " + "x" * 1300 + TOOLCHAIN_FAILURE,
    ],
)
def test_toolchain_mismatch_has_driver_guidance_and_preserves_bounded_detail(detail):
    error = server_error(httpx.Response(500, json={"error": detail}))
    assert error.key == "error.ollama_cuda_toolchain"
    assert error.params["detail"] == detail[:1200]
    for language in ("vi", "en"):
        message = translate(language, error.key).format(**error.params)
        assert "driver" in message and "Whisper" in message and "Ollama" in message


@pytest.mark.integration
def test_toolchain_mismatch_stops_translation_without_retries_or_device_mutation(tmp_path):
    with ApiServer(lambda payload: (500, {"error": TOOLCHAIN_FAILURE})) as server:
        settings = server.settings(tmp_path)
        with pytest.raises(WorkflowError, match="error.ollama_cuda_toolchain"):
            OllamaTranslator().translate(rows(), "vi", settings, lambda _: None, Event())
        assert len(server.requests) == 1
        assert "num_gpu" not in server.requests[0]["options"]
        assert settings.device == "cpu" and not (tmp_path / "config.json").exists()


@pytest.mark.integration
def test_load_model_uses_same_toolchain_diagnostic(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "video_ai_studio.providers.model_manager.local_models", lambda *a, **k: ["test-model"]
    )
    with ApiServer(lambda payload: (500, {"error": TOOLCHAIN_FAILURE})) as server:
        with pytest.raises(WorkflowError, match="error.ollama_cuda_toolchain"):
            manage_ollama(server.settings(tmp_path), "load", "test-model", lambda _: None, Event())
        assert len(server.requests) == 1 and "prompt" not in server.requests[0]


class ApiServer:
    def __init__(self, respond):
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.requests.append(payload)
                status, body = respond(payload)
                content = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def settings(self, tmp_path):
        return Settings(
            output_dir=tmp_path, ollama_url=f"http://127.0.0.1:{self.server.server_port}"
        )


@pytest.mark.integration
def test_repeat_limit_splits_group_and_preserves_every_id(tmp_path):
    def respond(payload):
        batch = json.loads(payload["messages"][1]["content"])
        if len(batch) > 2:
            return 500, {"error": "prediction aborted, token repeat limit reached"}
        return 200, {
            "message": {
                "content": json.dumps(
                    {
                        "translations": [
                            {"id": item["id"], "text": f"Dịch {item['id']}"} for item in batch
                        ]
                    }
                )
            }
        }

    with ApiServer(respond) as server:
        events = []
        result = OllamaTranslator().translate(
            rows(), "vi", server.settings(tmp_path), events.append, Event()
        )
        assert [item.id for item in result] == list(range(1, 9))
        assert [item.text for item in result] == [f"Dịch {index}" for index in range(1, 9)]
        assert len(server.requests) == 7
        assert any(event.message == "progress.translation_recovery" for event in events)
        for request in server.requests:
            batch = json.loads(request["messages"][1]["content"])
            schema = request["format"]["properties"]["translations"]
            assert schema["minItems"] == schema["maxItems"] == len(batch)
            assert schema["items"]["properties"]["id"]["enum"] == [item["id"] for item in batch]
            assert request["options"]["temperature"] > 0


@pytest.mark.integration
def test_single_cue_repetition_stops_after_two_different_attempts(tmp_path):
    with ApiServer(
        lambda payload: (500, {"error": "prediction aborted, token repeat limit reached"})
    ) as server:
        with pytest.raises(WorkflowError) as error:
            OllamaTranslator().translate(
                rows(1), "vi", server.settings(tmp_path), lambda event: None, Event()
            )
        assert error.value.key == "error.translation_repetition"
        assert len(server.requests) == 2
        assert server.requests[0]["options"] != server.requests[1]["options"]


@pytest.mark.integration
def test_server_error_exposes_ollama_body_without_generic_help_url(tmp_path):
    with ApiServer(
        lambda payload: (400, {"error": "model does not support this format"})
    ) as server:
        with pytest.raises(WorkflowError) as error:
            OllamaTranslator().translate(
                rows(1), "vi", server.settings(tmp_path), lambda event: None, Event()
            )
        assert error.value.key == "error.translation_server"
        assert error.value.params == {"status": 400, "detail": "model does not support this format"}
        assert len(server.requests) == 1


def test_checkpoint_keeps_completed_groups_and_only_translates_remaining(tmp_path):
    source = rows(18)
    settings = Settings(output_dir=tmp_path)
    checkpoint = tmp_path / "progress.json"

    class Translator:
        def __init__(self):
            self.calls = []
            self.fail = True

        def translate(self, batch, *args):
            self.calls.append([item.id for item in batch])
            if self.fail and batch[0].id == 9:
                raise WorkflowError("error.translation_repetition")
            return [replace(item, text=f"Dịch {item.id}") for item in batch]

    translator = Translator()
    with pytest.raises(WorkflowError):
        translate_with_checkpoint(
            source, "vi", settings, translator, checkpoint, lambda event: None, Event()
        )
    assert len(json.loads(checkpoint.read_text(encoding="utf-8"))["translations"]) == 8
    translator.fail = False
    translator.calls.clear()
    result = translate_with_checkpoint(
        source, "vi", settings, translator, checkpoint, lambda event: None, Event()
    )
    assert translator.calls == [list(range(9, 17)), [17, 18]]
    assert len(result) == 18
    translator.calls.clear()
    translate_with_checkpoint(
        source, "en", settings, translator, checkpoint, lambda event: None, Event()
    )
    assert translator.calls[0] == list(range(1, 9)), (
        "Changing the target invalidates old translations"
    )


def test_source_or_model_change_invalidates_partial_checkpoint(tmp_path):
    source = rows(2)
    settings = Settings(output_dir=tmp_path)

    class Translator:
        def __init__(self):
            self.calls = 0

        def translate(self, batch, *args):
            self.calls += 1
            return [replace(item, text=f"Dịch {item.id}") for item in batch]

    translator = Translator()
    checkpoint = tmp_path / "progress.json"

    def run(values, configuration):
        return translate_with_checkpoint(
            values, "vi", configuration, translator, checkpoint, lambda event: None, Event()
        )

    run(source, settings)
    run(source, settings)
    assert translator.calls == 1
    run([replace(source[0], source_text="Changed"), source[1]], settings)
    assert translator.calls == 2
    run(source, replace(settings, ollama_model="different-local-model"))
    assert translator.calls == 3
