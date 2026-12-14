"""Bot ownership, durable commands, redaction and actual delivery-file contracts."""

import os
from dataclasses import replace
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import httpx
import pytest

from video_ai_studio.domain.telegram import (
    TELEGRAM_UPLOAD_LIMIT,
    TelegramSettings,
    callback,
    cycle_request,
    remote_url,
)
from video_ai_studio.domain.workflow import Cancelled, Options, WorkflowError
from video_ai_studio.providers.telegram import TelegramAPI
from video_ai_studio.services import connectivity
from video_ai_studio.services.telegram import DeliveryCancel, TelegramEngine
from video_ai_studio.storage.telegram import TelegramStore
from video_ai_studio.ui.i18n import TELEGRAM_TEXT, translate

TOKEN = "123456789:" + "fake_test_secret_not_a_real_bot_token"
URL = "https://www.youtube.com/watch?v=abcdefghijk"
OWNER = 123456789012


class SecretStore:
    def __init__(self):
        self.data = {}

    def read(self):
        return dict(self.data)

    def write(self, data):
        self.data = dict(data)


@pytest.fixture(autouse=True)
def online(monkeypatch):
    policy = connectivity.NetworkPolicy("online")
    monkeypatch.setattr(connectivity, "_policy", policy)
    return policy


def text(key, **params):
    return translate("vi", key).format(**params)


def make_engine(tmp_path, *, owner=OWNER, api=None):
    secrets = SecretStore()
    store = TelegramStore(tmp_path, secrets)
    store.save_settings(TelegramSettings(token=TOKEN, bot_id=42, owner_id=owner))
    submits, controls = [], []
    engine = TelegramEngine(
        store,
        api,
        text,
        lambda: Options(),
        submits.append,
        lambda *args: controls.append(args),
        clock=lambda: 100000,
    )
    return engine, store, submits, controls, secrets


def message(identifier, text, *, owner=OWNER, private=True):
    return {
        "update_id": identifier,
        "message": {
            "message_id": identifier,
            "chat": {
                "id": owner if private else -100000,
                "type": "private" if private else "group",
            },
            "from": {"id": owner, "is_bot": False},
            "text": text,
        },
    }


def click(identifier, request, action, *, owner=OWNER, private=True):
    row = message(identifier, "", owner=owner, private=private)
    return {
        "update_id": identifier,
        "callback_query": {
            "id": str(identifier),
            "from": row["message"]["from"],
            "message": row["message"],
            "data": f"vot:{request.id}:{action}",
        },
    }


@pytest.mark.parametrize(
    "url",
    [
        "https://www.tiktok.com/@someone/video/1234567890123456789",
        "https://v.douyin.com/abcde/",
        URL,
        "https://www.rednote.com/discovery/item/6b065cbc000000002a024fb4",
    ],
)
def test_remote_sources_are_explicit_video_platforms(url):
    assert remote_url("Link video: " + url) == url


@pytest.mark.parametrize(
    "url",
    [
        "file:///C:/private.txt",
        "http://127.0.0.1:11434",
        "https://localhost/file",
        "https://youtube.com.evil.test/x",
        "https://u:p@youtube.com/x",
        "https://www.youtube.com:9999/x",
        URL + " https://www.douyin.com/video/123",
    ],
)
def test_remote_commands_cannot_reference_local_files_or_arbitrary_hosts(url):
    with pytest.raises(WorkflowError):
        remote_url(url)


def test_pairing_requires_exact_secret_and_private_sender(tmp_path):
    engine, store, submits, _, _ = make_engine(tmp_path, owner=0)
    engine.pair()
    code = engine.pair_code
    engine.process_update(message(1, "Xin chào, tôi là chủ bot"))
    engine.process_update(message(2, "/start wrong"))
    engine.process_update(message(3, "/start " + code, private=False))
    assert not store.settings.owner_id and not submits
    engine.process_update(message(4, "/start " + code))
    assert store.settings.owner_id == OWNER and not engine.pair_code
    engine.process_update(message(5, URL, owner=88))
    assert not store.requests


def test_repeated_start_and_replayed_callback_never_enqueue_twice(tmp_path):
    engine, store, submits, _, secrets = make_engine(tmp_path)
    engine.process_update(message(1, URL))
    request = next(iter(store.requests.values()))
    engine.process_update(click(2, request, "voice"))
    assert request.options.audio.generate_voice and request.options.audio.allow_online
    engine.process_update(click(3, request, "start"))
    engine.process_update(click(3, request, "start"))
    engine.process_update(click(4, request, "start"))
    assert len(submits) == 1 and request.phase == "starting"
    restored = TelegramStore(tmp_path, secrets)
    second = TelegramEngine(restored, None, text, Options, submits.append, lambda *args: None)
    second.process_update(click(5, request, "start"))
    assert len(submits) == 1 and restored.offset == 6
    assert TOKEN not in restored.path.read_text(encoding="utf8")


def test_foreign_and_group_callbacks_cannot_change_a_job(tmp_path):
    engine, store, submits, _controls, _ = make_engine(tmp_path)
    engine.process_update(message(1, URL))
    request = next(iter(store.requests.values()))
    engine.process_update(click(2, request, "start", owner=88))
    engine.process_update(click(3, request, "start", private=False))
    assert not submits and request.phase == "configure"
    engine.process_update({"update_id": 4, "message": {"from": None, "chat": None}})
    assert not submits and request.phase == "configure"
    assert callback(f"vot:{request.id}:start") == (request.id, "start")


def test_buttons_are_fixed_validated_choices_and_remain_under_callback_limit(tmp_path):
    engine, store, _, _, _ = make_engine(tmp_path)
    engine.process_update(message(1, URL))
    request = next(iter(store.requests.values()))
    for action in (
        "mode",
        "target_language",
        "whisper_model",
        "quality",
        "subtitle_style",
        "voice",
        "mute",
    ):
        for _ in range(6):
            cycle_request(request, action)
            request.options.validate()
    body, buttons = engine.render(request)
    assert len(body) < 4096
    assert all(
        len(b["callback_data"].encode()) <= 64 for row in buttons["inline_keyboard"] for b in row
    )
    with pytest.raises(WorkflowError):
        cycle_request(request, "execute_shell")


def test_unknown_delivery_requires_manual_retry_after_restart(tmp_path):
    engine, store, _, _, secrets = make_engine(tmp_path)
    engine.process_update(message(1, URL))
    request = next(iter(store.requests.values()))
    store.update(request.id, phase="completed", delivery="preparing")
    assert TelegramStore(tmp_path, secrets).requests[request.id].delivery == "ready"
    store.update(request.id, phase="completed", delivery="sending")
    restored = TelegramStore(tmp_path, secrets)
    assert restored.requests[request.id].delivery == "uncertain"
    engine = TelegramEngine(restored, None, text, Options, lambda _: None, lambda *args: None)
    engine.process_update(click(2, request, "retry_send"))
    assert restored.requests[request.id].delivery == "ready"
    # An explicit Stop during compression must not restart the upload itself.
    current = restored.requests[request.id]
    directory = tmp_path / current.job_id
    directory.mkdir()
    source = directory / "result.mp4"
    source.write_bytes(b"fixture: compression is mocked in this case")
    restored.update(current.id, directory=str(directory), artifact=str(source))
    local = Event()
    local.set()

    def cancelled(*args, **kwargs):
        raise Cancelled()

    engine.prepare_video = cancelled
    engine._deliver(current.id, DeliveryCancel(Event(), local))
    assert current.delivery == "paused"
    engine.process_update(click(3, current, "retry_send"))
    assert current.delivery == "ready"


def test_bot_switch_and_owner_switch_cannot_deliver_old_customer_results(tmp_path):
    engine, store, _, _, _ = make_engine(tmp_path)
    engine.process_update(message(1, URL))
    request = next(iter(store.requests.values()))
    store.save_settings(replace(store.settings, owner_id=88))
    assert not engine._owned(request)
    store.save_settings(replace(store.settings, bot_id=99, owner_id=0))
    assert not store.requests and store.offset == 0


def test_http_client_encodes_upload_without_leaking_token_on_network_error(tmp_path):
    captured = []

    def handler(request):
        captured.append(request)
        assert request.url.host == "api.telegram.org"
        if request.url.path.endswith("sendVideo"):
            assert b'name="video"' in request.content and b"fixture video bytes" in request.content
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 45}})
        raise httpx.ConnectError("contains secret " + TOKEN, request=request)

    api = TelegramAPI(TOKEN, transport=httpx.MockTransport(handler))
    file = tmp_path / "phụ đề.mp4"
    file.write_bytes(b"fixture video bytes")
    assert (
        api.call("sendVideo", {"chat_id": str(OWNER)}, video=file, cancel=Event())["message_id"]
        == 45
    )
    with pytest.raises(WorkflowError) as raised:
        api.call("getMe", cancel=Event())
    assert raised.value.key == "telegram.network_error"
    assert TOKEN not in str(raised.value) + repr(raised.value.params)


def test_http_offline_cancel_oversize_and_api_limits_are_explicit(tmp_path, online):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            429, json={"ok": False, "error_code": 429, "parameters": {"retry_after": 15}}
        )

    api = TelegramAPI(TOKEN, transport=httpx.MockTransport(handler))
    with pytest.raises(WorkflowError) as error:
        api.call("getMe", cancel=Event())
    assert error.value.key == "telegram.rate_limited" and error.value.params["retry_after"] == 15
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        api.call("getMe", cancel=cancel)
    online.set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        api.call("getMe", cancel=Event())
    assert len(calls) == 1
    online.set_mode("online")
    huge = tmp_path / "oversize.mp4"
    with huge.open("wb") as stream:
        stream.truncate(TELEGRAM_UPLOAD_LIMIT + 1)
    with pytest.raises(WorkflowError, match="telegram.file_large"):
        api.call("sendVideo", cancel=Event(), video=huge)
    assert len(calls) == 1


def test_all_telegram_strings_have_both_languages_and_valid_placeholders():
    assert TELEGRAM_TEXT["vi"].keys() == TELEGRAM_TEXT["en"].keys()
    for key in TELEGRAM_TEXT["vi"]:
        for language in ("vi", "en"):
            assert translate(language, key) != key
            translate(language, key).format(
                owner=OWNER, username="test_bot", id="test", code=400, retry_after=1
            )


def test_deleted_menu_is_replaced_instead_of_blocking_new_commands(tmp_path):
    calls = []

    class API:
        def call(self, method, params, **kwargs):
            calls.append(method)
            if method == "editMessageText":
                raise WorkflowError("telegram.api_error", code=400)
            return {"message_id": 900}

    engine, store, _, _, _ = make_engine(tmp_path, api=API())
    engine.process_update(message(1, URL))
    request = next(iter(store.requests.values()))
    request.message_id = 123
    engine._flush_messages(Event())
    assert calls == ["editMessageText", "sendMessage"]
    assert request.message_id == 900 and not request.dirty


def test_bad_telegram_state_disables_feature_without_breaking_the_application(tmp_path):
    secrets = SecretStore()
    secrets.data = {"token": None}
    store = TelegramStore(tmp_path, secrets)
    assert store.load_error and not store.settings.enabled


@pytest.mark.skipif(os.name != "nt", reason="Actual Windows DPAPI")
def test_actual_windows_token_storage_is_encrypted(tmp_path):
    store = TelegramStore(tmp_path)
    store.save_settings(TelegramSettings(token=TOKEN))
    assert TOKEN.encode() not in store.secrets.path.read_bytes()
    assert TelegramStore(tmp_path).settings.token == TOKEN
    assert TOKEN not in repr(store.settings)
