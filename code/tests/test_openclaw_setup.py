"""Model settings privacy, rollback, installation boundaries and protocol checks."""

import json
from dataclasses import replace
from pathlib import Path
from threading import Event

import httpx
import pytest

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.providers.openclaw_setup import OpenClawSetup
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage import openclaw as storage
from video_ai_studio.storage.openclaw import (
    OpenClawModel,
    OpenClawSettings,
    load_openclaw_model,
    load_openclaw_settings,
    managed_model_path,
    model_environment,
    model_secret,
    save_openclaw_model,
    save_openclaw_settings,
)


@pytest.fixture(autouse=True)
def isolated_secret_cipher(monkeypatch):
    # Protocol fixture; native QA separately uses actual Windows DPAPI.
    monkeypatch.setattr(
        storage,
        "LicenseStore",
        lambda product, path: LicenseStore(
            product, path, cipher=lambda data, entropy, decrypt: bytes(value ^ 91 for value in data)
        ),
    )


def test_save_keeps_external_config_and_key_out_of_plaintext(tmp_path):
    external = tmp_path / "operator.json"
    external.write_text('{"my_config":"kept"}', encoding="utf8")
    save_openclaw_settings(tmp_path, OpenClawSettings(config=str(external), timeout=120))
    model = OpenClawModel("compatible", "https://model.example/v1", "my-model")
    save_openclaw_model(tmp_path, model, "fixture-api-secret")
    assert external.read_text(encoding="utf8") == '{"my_config":"kept"}'
    assert load_openclaw_model(tmp_path) == model
    assert load_openclaw_settings(tmp_path).timeout == 120
    for path in (tmp_path / ".private/openclaw-ai").rglob("*"):
        if path.is_file():
            assert b"fixture-api-secret" not in path.read_bytes()
    assert model_environment(tmp_path)["VOT_OPENCLAW_API_KEY"] == "fixture-api-secret"
    assert (
        json.loads(managed_model_path(tmp_path).read_text())["models"]["providers"]["video-ot-ai"][
            "apiKey"
        ]
        == "${VOT_OPENCLAW_API_KEY}"
    )


def test_key_reuse_clear_and_service_change(tmp_path):
    model = OpenClawModel("compatible", "https://one.example/v1", "model-one")
    save_openclaw_model(tmp_path, model, "fixture-secret")
    save_openclaw_model(tmp_path, replace(model, model="model-two"))
    assert model_secret(tmp_path) == "fixture-secret"
    save_openclaw_model(tmp_path, replace(model, endpoint="https://two.example/v1"))
    assert model_secret(tmp_path) == ""
    save_openclaw_model(tmp_path, model, "fixture-secret")
    save_openclaw_model(tmp_path, model, clear_key=True)
    assert model_secret(tmp_path) == ""


def test_inflight_model_keeps_its_own_key_when_selected_service_changes(tmp_path):
    first = OpenClawModel("compatible", "https://one.example/v1", "qa-model")
    save_openclaw_model(tmp_path, first, "key-one")
    snapshot = managed_model_path(tmp_path)
    save_openclaw_model(tmp_path, replace(first, endpoint="https://two.example/v1"), "key-two")
    assert model_environment(tmp_path, snapshot)["VOT_OPENCLAW_API_KEY"] == "key-one"
    assert model_environment(tmp_path)["VOT_OPENCLAW_API_KEY"] == "key-two"


@pytest.mark.parametrize(
    "model",
    [
        OpenClawModel("ollama", "http://127.0.0.1:11434/v1", "test"),
        OpenClawModel("ollama", "https://external.example", "test"),
        OpenClawModel("compatible", "http://external.example/v1", "test"),
        OpenClawModel("compatible", "https://user:password@api.example/v1", "test"),
        OpenClawModel("compatible", "https://api.example/v1?key=secret", "test"),
        OpenClawModel("compatible", "https://api.example/v1", "test\nmodel"),
        OpenClawModel("ollama", model="test", context=10),
    ],
)
def test_invalid_configuration_does_not_change_saved_pointer(tmp_path, model):
    with pytest.raises(WorkflowError, match="ocsetup.invalid"):
        save_openclaw_model(tmp_path, model)
    assert not (tmp_path / "config/openclaw.json").exists()


def test_rejected_cli_config_restores_previous_profile(tmp_path, monkeypatch):
    original = OpenClawModel(model="test:old")
    save_openclaw_model(tmp_path, original)
    pointer = load_openclaw_settings(tmp_path)
    monkeypatch.setattr(
        "video_ai_studio.providers.openclaw_setup.OpenClawRuntime.check",
        lambda *args: {"command": ["openclaw"]},
    )
    service = OpenClawSetup(tmp_path, runner=lambda *args, **kwargs: (1, '{"valid":false}'))
    with pytest.raises(WorkflowError, match="ocsetup.validation_failed"):
        service.configure(replace(original, model="test:new"), "", False, lambda _: None, Event())
    assert load_openclaw_settings(tmp_path) == pointer
    assert load_openclaw_model(tmp_path) == original


@pytest.mark.parametrize("provider", ["ollama", "compatible"])
def test_model_probe_checks_tool_call_without_personal_content(tmp_path, provider):
    model = OpenClawModel(
        provider,
        "http://127.0.0.1:11434" if provider == "ollama" else "https://ai.example/v1",
        "qa-model",
    )
    save_openclaw_model(tmp_path, model, "fixture-secret" if provider == "compatible" else "")
    calls = []

    def handle(request):
        calls.append(request)
        data = json.loads(request.content)
        assert list(data)[0] == "model"
        assert "video_path" not in data and "caption" not in data
        nonce = data["messages"][0]["content"].split("nonce=")[1].split(".")[0]
        args = {"nonce": nonce}
        message = {
            "tool_calls": [
                {
                    "function": {
                        "name": "video_ot_check",
                        "arguments": args if provider == "ollama" else json.dumps(args),
                    }
                }
            ]
        }
        if provider == "ollama":
            assert request.url.path == "/api/chat" and data["options"]["num_ctx"] == model.context
        else:
            assert request.headers["Authorization"] == "Bearer fixture-secret"
            assert request.url.path == "/v1/chat/completions"
        return httpx.Response(
            200,
            json={"message": message}
            if provider == "ollama"
            else {"choices": [{"message": message}]},
        )

    assert OpenClawSetup(tmp_path).probe(
        lambda _: None, Event(), transport=httpx.MockTransport(handle)
    ) == {"model": "qa-model"}
    assert len(calls) == 1


def test_model_plain_text_is_not_reported_as_tool_ready(tmp_path):
    save_openclaw_model(tmp_path, OpenClawModel(model="qa-model"))
    with pytest.raises(WorkflowError, match="ocsetup.no_tools"):
        OpenClawSetup(tmp_path).probe(
            lambda _: None,
            Event(),
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, json={"message": {"content": "success"}})
            ),
        )


def test_redirect_does_not_forward_key_and_error_contains_no_secret(tmp_path):
    save_openclaw_model(
        tmp_path, OpenClawModel("compatible", "https://ai.example/v1", "qa-model"), "fixture-secret"
    )
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(302, headers={"Location": "https://elsewhere.example"})

    with pytest.raises(WorkflowError, match="ocsetup.http_error") as error:
        OpenClawSetup(tmp_path).probe(
            lambda _: None, Event(), transport=httpx.MockTransport(handle)
        )
    assert len(calls) == 1 and error.value.params == {"status": 302}


def test_offline_blocks_remote_probe_and_install_before_subprocess(tmp_path):
    save_openclaw_model(
        tmp_path, OpenClawModel("compatible", "https://ai.example/v1", "qa-model"), "fixture-secret"
    )
    network_policy().set_mode("offline")
    service = OpenClawSetup(tmp_path, runner=lambda *a, **kw: pytest.fail("subprocess not allowed"))
    with pytest.raises(WorkflowError, match="network.offline"):
        service.install(lambda _: None, Event())
    with pytest.raises(WorkflowError, match="network.offline"):
        service.probe(
            lambda _: None,
            Event(),
            transport=httpx.MockTransport(lambda _: pytest.fail("request not allowed")),
        )


@pytest.mark.parametrize("cancelled", [False, True])
def test_install_uses_app_prefix_and_never_changes_global_settings(
    tmp_path, monkeypatch, cancelled
):
    node = tmp_path / "node.exe"
    node.touch()
    npm = tmp_path / "node_modules/npm/bin/npm-cli.js"
    npm.parent.mkdir(parents=True)
    npm.touch()
    monkeypatch.setattr(
        "video_ai_studio.providers.openclaw_setup.shutil.which", lambda _: str(node)
    )
    calls = []
    cancel = Event()

    def runner(argv, _, **kwargs):
        calls.append(argv)
        if argv == [str(node), "--version"]:
            return 0, "v26.1.0"
        if "--version" in argv:
            return 0, "11.16.0"
        prefix = Path(argv[argv.index("--prefix") + 1])
        assert prefix.is_relative_to(tmp_path / "runtimes/openclaw")
        assert "-g" not in argv and "--allow-scripts=openclaw" in argv
        entry = prefix / "node_modules/openclaw/openclaw.mjs"
        entry.parent.mkdir(parents=True)
        entry.touch()
        if cancelled:
            cancel.set()
        return 0, "installed"

    service = OpenClawSetup(tmp_path, runner=runner)
    monkeypatch.setattr(
        service,
        "inspect",
        lambda *args: {"node": "v26.1.0", "version": "2026.11.1", "configured": False},
    )
    if cancelled:
        with pytest.raises(Cancelled):
            service.install(lambda _: None, cancel)
        assert load_openclaw_settings(tmp_path) == OpenClawSettings()
    else:
        result = service.install(lambda _: None, cancel)
        assert result["version"] == "2026.11.1"
        assert load_openclaw_settings(tmp_path).executable.endswith("openclaw.mjs")


def test_setup_ui_keeps_fields_masks_key_and_updates_language_offline(tmp_path):
    from PySide6.QtWidgets import QApplication, QLineEdit

    from video_ai_studio.ui.i18n import translate
    from video_ai_studio.ui.openclaw_settings import OpenClawSettingsDialog

    app = QApplication.instance() or QApplication([])
    language = "vi"

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = OpenClawSettingsDialog(tmp_path, text)
    dialog.show()
    app.processEvents()
    dialog.provider.setCurrentIndex(1)
    dialog.provider.activated.emit(1)
    dialog.endpoint.setText("https://ai.example/v1")
    dialog.model.setCurrentText("test-model")
    dialog.key.setText("fixture-secret")
    assert dialog.key.echoMode() == QLineEdit.EchoMode.Password
    assert not dialog.test.isEnabled()
    field = dialog.model
    language = "en"
    dialog.retranslate()
    assert dialog.model is field and field.currentText() == "test-model"
    assert dialog.key.text() == "fixture-secret" and dialog.save.text() == "Save model settings"
    network_policy().set_mode("offline")
    dialog.refresh()
    assert not dialog.install.isEnabled() and not dialog.node.isEnabled()
    assert dialog.save.isEnabled() and dialog.inspect.isEnabled()
    dialog.reject()
    app.processEvents()


def test_ai_settings_entry_survives_scroll_reparenting(tmp_path):
    from PySide6.QtWidgets import QApplication

    from video_ai_studio.storage.config import parse_settings
    from video_ai_studio.ui.dialogs import SettingsDialog
    from video_ai_studio.ui.i18n import translate

    app = QApplication.instance() or QApplication([])
    dialog = SettingsDialog(
        tmp_path,
        parse_settings(tmp_path, {}),
        lambda key, **params: translate("vi", key).format(**params),
    )
    dialog._hardware_timer.stop()
    assert dialog.ai._openclaw_root == tmp_path
    assert dialog.ai.openclaw_button.isEnabled()
    dialog.ai.read_only = True
    dialog.ai._network_changed()
    assert not dialog.ai.openclaw_button.isEnabled()
    dialog.reject()
    app.processEvents()
