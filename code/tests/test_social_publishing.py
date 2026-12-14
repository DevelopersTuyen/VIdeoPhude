"""Official API packets, persistence after lost receipts, OAuth boundaries and Qt UI."""

import copy
import hashlib
import json
import os
import time
from dataclasses import replace
from threading import Event, Thread
from urllib.parse import parse_qs

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import httpx
import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.social import SocialAccount
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.providers.social_auth import (
    LoopbackConsent,
    SocialAuth,
    SocialHttp,
    challenge,
    load_social_config,
    save_social_config,
)
from video_ai_studio.providers.social_publish import OfficialPublisher
from video_ai_studio.services.connectivity import NetworkPolicy
from video_ai_studio.services.social import SocialEngine
from video_ai_studio.storage.social import SocialStore
from video_ai_studio.ui.i18n import SOCIAL_TEXT, translate
from video_ai_studio.ui.social_controller import SocialController
from video_ai_studio.ui.social_dialog import SocialDialog


class Vault:
    def __init__(self):
        self.data = {}

    def read(self):
        return copy.deepcopy(self.data)

    def write(self, value):
        self.data = copy.deepcopy(value)


def store_at(tmp_path, platform="youtube", clock=lambda: 1000):
    store = SocialStore(tmp_path, Vault(), Vault(), clock)
    account = SocialAccount(
        "a" * 32, platform, "UCchannel" if platform == "youtube" else "1234", "Kênh thử nghiệm"
    )
    store.add_accounts(
        [
            (
                account,
                {
                    "backend": "openclaw",
                    "access_token": "private-access",
                    "refresh_token": "private-refresh",
                    "expires": 10000,
                    "client_id": "test.apps.googleusercontent.com",
                    "client_secret": "desktop-value",
                    "user_token": "private-user",
                    "app_id": "111",
                    "graph_version": "v27.0",
                },
            )
        ]
    )
    return store, account


def enqueue(store, account, payload=b"video bytes", **fields):
    source = store.root / "video nguồn.mp4"
    source.write_bytes(payload)
    values = (
        dict(
            title="Tiêu đề",
            description="Nội dung\n\n#video",
            privacy="public",
            made_for_kids=False,
            synthetic=True,
            due=store.clock(),
        )
        | fields
    )
    identifier = store.enqueue(source, [account.id], values, lambda _: None, Event())[0]
    return store.posts[identifier]


def engine_at(store, handler):
    http = SocialHttp(httpx.Client(transport=httpx.MockTransport(handler)), NetworkPolicy("online"))
    auth = SocialAuth(store, http, clock=store.clock)
    return SocialEngine(store, OfficialPublisher(auth), policy=http.policy), auth


def test_snapshot_unicode_duplicate_and_plain_queue_has_no_credentials(tmp_path):
    store, account = store_at(tmp_path)
    post = enqueue(store, account)
    (tmp_path / "video nguồn.mp4").write_bytes(b"another export")
    assert store.media(post.id).read_bytes() == b"video bytes"
    assert post.sha256 == hashlib.sha256(b"video bytes").hexdigest()
    assert "private-access" not in store.path.read_text(encoding="utf8")
    assert "private-refresh" not in store.path.read_text(encoding="utf8")
    with pytest.raises(WorkflowError, match="social.duplicate"):
        enqueue(store, account)


@pytest.mark.parametrize(
    "state,expected",
    [
        ("queued", "paused"),
        ("uploading", "paused"),
        ("committing", "uncertain"),
        ("processing", "processing"),
        ("completed", "completed"),
    ],
)
def test_restart_never_reposts_ambiguous_or_missed_jobs(tmp_path, state, expected):
    store, account = store_at(tmp_path)
    post = enqueue(store, account)
    store.update(post.id, state=state)
    restored = SocialStore(tmp_path, store.secrets, store.sessions, clock=store.clock)
    assert not restored.load_error
    assert restored.posts[post.id].state == expected


def test_future_schedule_and_account_reconnect_keep_identity(tmp_path):
    store, account = store_at(tmp_path)
    post = enqueue(store, account, due=2000)
    restored = SocialStore(tmp_path, store.secrets, store.sessions, clock=store.clock)
    assert restored.posts[post.id].state == "queued"
    engine, _ = engine_at(restored, lambda _: pytest.fail("No request before the due time"))
    assert engine.due() is None
    restored.disconnect(account.id)
    restored.add_accounts([(replace(account, id="b" * 32), {"access_token": "new"})])
    assert restored.list_accounts()[0].id == account.id
    assert restored.posts[post.id].state == "paused"


def test_real_dpapi_credentials_are_not_plaintext(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows DPAPI")
    vault = LicenseStore("social-test", tmp_path / "secret.bin")
    vault.write({"access_token": "sensitive-test-only"})
    assert b"sensitive-test-only" not in vault.path.read_bytes()
    assert vault.read()["access_token"] == "sensitive-test-only"


def test_corrupt_state_blocks_scheduler_instead_of_silently_resetting(tmp_path):
    store, _ = store_at(tmp_path)
    store.path.parent.mkdir(parents=True)
    store.path.write_text('{"version": 2}', encoding="utf8")
    restored = SocialStore(tmp_path, store.secrets, store.sessions)
    assert restored.load_error.key == "social.storage_error"
    engine, _ = engine_at(restored, lambda _: pytest.fail("No API calls"))
    assert engine.due() is None


def test_youtube_multichunk_upload_and_processing_receipt(tmp_path):
    store, account = store_at(tmp_path)
    payload = b"a" * (4 * 1024 * 1024) + b"end"
    post = enqueue(store, account, payload)
    puts = []

    def handler(request):
        assert request.headers["Authorization"] == "Bearer private-access"
        if request.method == "POST":
            body = json.loads(request.content)
            assert body["status"]["containsSyntheticMedia"] is True
            assert body["status"]["selfDeclaredMadeForKids"] is False
            assert body["snippet"]["description"].endswith("#video")
            return httpx.Response(
                200,
                headers={
                    "Location": "https://www.googleapis.com/upload/youtube/v3/videos?upload_id=private-session"
                },
            )
        if request.method == "PUT":
            puts.append(request.content)
            if len(puts) == 1:
                assert request.headers["Content-Range"] == f"bytes 0-4194303/{len(payload)}"
                return httpx.Response(308, headers={"Range": "bytes=0-4194303"})
            assert store.posts[post.id].state == "committing"
            return httpx.Response(200, json={"id": "videoID12345"})
        return httpx.Response(200, json={"items": [{"status": {"uploadStatus": "processed"}}]})

    engine, _ = engine_at(store, handler)
    engine.run(post.id, lambda _: None, Event())
    assert b"".join(puts) == payload
    assert post.state == "completed" and post.percent == 100
    assert post.url == "https://www.youtube.com/watch?v=videoID12345"
    assert store.session(post.id) == {}


def test_lost_final_youtube_receipt_is_reconciled_without_second_upload(tmp_path):
    store, account = store_at(tmp_path)
    post = enqueue(store, account)
    calls = []
    recovering = False

    def handler(request):
        calls.append((request.method, request.headers.get("Content-Range")))
        if request.method == "POST":
            return httpx.Response(
                200,
                headers={
                    "Location": "https://www.googleapis.com/upload/youtube/v3/videos?upload_id=secret"
                },
            )
        if request.method == "PUT":
            if not recovering:
                raise httpx.ReadTimeout("Do not expose ?access_token=secret", request=request)
            assert request.content == b""
            return httpx.Response(200, json={"id": "completed123"})
        return httpx.Response(
            200, json={"items": [{"processingDetails": {"processingStatus": "succeeded"}}]}
        )

    engine, _ = engine_at(store, handler)
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "uncertain" and post.error == "social.network_error"
    with pytest.raises(WorkflowError):
        engine.retry(post.id)
    recovering = True
    engine.run(post.id, lambda _: None, Event(), verify=True)
    assert post.state == "completed"
    assert sum(method == "POST" for method, _ in calls) == 1
    assert sum(bool(value and not value.startswith("bytes */")) for _, value in calls) == 1
    assert "secret" not in store.path.read_text(encoding="utf8")


def test_partial_upload_resume_uses_server_offset_and_existing_session(tmp_path):
    store, account = store_at(tmp_path)
    post = enqueue(store, account, b"abcdef")
    store.session(
        post.id, {"url": "https://www.googleapis.com/upload/youtube/v3/videos?upload_id=s"}
    )
    calls = []

    def handler(request):
        calls.append(request.method)
        if request.method == "PUT" and not request.content:
            return httpx.Response(308, headers={"Range": "bytes=0-2"})
        if request.method == "PUT":
            assert request.content == b"def" and request.headers["Content-Range"] == "bytes 3-5/6"
            return httpx.Response(200, json={"id": "resume12345"})
        return httpx.Response(200, json={"items": [{"status": {"uploadStatus": "processed"}}]})

    engine, _ = engine_at(store, handler)
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "completed" and "POST" not in calls


@pytest.mark.parametrize(
    "bad_url",
    [
        "https://evil.example/upload",
        "http://www.googleapis.com/upload/youtube/x",
        "https://www.googleapis.com.evil.example/upload/youtube/x",
        "https://user:pass@www.googleapis.com/upload/youtube/x",
    ],
)
def test_upload_location_never_leaks_token_to_other_hosts(tmp_path, bad_url):
    store, account = store_at(tmp_path)
    post = enqueue(store, account)
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, headers={"Location": bad_url})

    engine, _ = engine_at(store, handler)
    engine.run(post.id, lambda _: None, Event())
    assert len(calls) == 1
    assert post.state == "failed" and post.error == "social.endpoint_error"


def test_facebook_file_handle_upload_and_no_duplicate_after_ambiguous_publish(tmp_path):
    store, account = store_at(tmp_path, "facebook_page")
    post = enqueue(store, account)
    calls = []

    def handler(request):
        calls.append(request)
        if request.url.path.endswith("/uploads"):
            assert request.headers["Authorization"] == "Bearer private-user"
            return httpx.Response(200, json={"id": "upload:session"})
        if "upload:session" in request.url.path:
            assert request.content == b"video bytes"
            return httpx.Response(200, json={"h": "private-handle"})
        assert store.posts[post.id].state == "committing"
        assert request.headers["Authorization"] == "Bearer private-access"
        assert parse_qs(request.content.decode())["fbuploader_video_file_chunk"] == [
            "private-handle"
        ]
        raise httpx.ReadTimeout("lost publish receipt", request=request)

    engine, _ = engine_at(store, handler)
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "uncertain" and len(calls) == 3
    assert "private-handle" not in store.path.read_text(encoding="utf8")
    engine.run(post.id, lambda _: None, Event(), verify=True)
    assert len(calls) == 3 and post.state == "uncertain"
    engine.resolve_unpublished(post.id)
    assert post.state == "cancelled"
    assert enqueue(store, account).id != post.id


def test_facebook_published_id_is_saved_before_status_network_failure(tmp_path):
    store, account = store_at(tmp_path, "facebook_page")
    post = enqueue(store, account)
    store.session(post.id, {"handle": "existing-handle"})
    publishing = []
    ready = False

    def handler(request):
        if request.method == "POST":
            publishing.append(request)
            return httpx.Response(200, json={"id": "123456"})
        if not ready:
            raise httpx.ConnectError("offline", request=request)
        return httpx.Response(200, json={"status": {"video_status": "ready"}})

    engine, _ = engine_at(store, handler)
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "paused" and post.remote_id == "123456"
    ready = True
    engine.retry(post.id)
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "completed" and len(publishing) == 1


def test_offline_and_license_denial_prevent_any_http(tmp_path):
    store, account = store_at(tmp_path)
    post = enqueue(store, account)
    engine, _ = engine_at(store, lambda _: pytest.fail("No network allowed"))
    engine.policy.set_mode("offline")
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "paused" and post.error == "network.offline"
    engine.policy.set_mode("online")
    engine.authorize = lambda: (_ for _ in ()).throw(WorkflowError("license.expired"))
    engine.retry(post.id)
    engine.run(post.id, lambda _: None, Event())
    assert post.error == "license.expired"


def test_refresh_token_is_persisted_protected_and_invalid_grant_is_actionable(tmp_path):
    store, account = store_at(tmp_path)
    _, creds = store.account(account.id)
    store.credentials(account.id, creds | {"expires": 1})

    def handler(request):
        assert parse_qs(request.content.decode())["refresh_token"] == ["private-refresh"]
        return httpx.Response(200, json={"access_token": "renewed-private", "expires_in": 3600})

    _, auth = engine_at(store, handler)
    assert auth.token(account.id, Event()) == "renewed-private"
    assert store.account(account.id)[1]["expires"] == 4600
    _, auth = engine_at(store, lambda _: httpx.Response(400, json={"error": "invalid_grant"}))
    store.credentials(account.id, creds | {"expires": 1})
    with pytest.raises(WorkflowError, match="social.reconnect"):
        auth.token(account.id, Event())


def test_loopback_state_host_and_path_and_cancellation():
    receiver = LoopbackConsent("expected-state")
    result = []
    thread = Thread(target=lambda: result.append(receiver.wait(Event(), timeout=5)))
    thread.start()
    try:
        with httpx.Client(trust_env=False) as client:
            assert (
                client.get(receiver.redirect, params={"state": "wrong", "code": "x"}).status_code
                == 400
            )
            assert (
                client.get(
                    receiver.redirect,
                    params={"state": "expected-state", "code": "x"},
                    headers={"Host": "evil.test"},
                ).status_code
                == 400
            )
            assert (
                client.get(
                    receiver.redirect, params={"state": "expected-state", "code": "accepted"}
                ).status_code
                == 200
            )
        thread.join(5)
        assert result == ["accepted"]
    finally:
        receiver.close()
    receiver = LoopbackConsent("state")
    cancel = Event()
    cancel.set()
    try:
        with pytest.raises(Cancelled):
            receiver.wait(cancel)
    finally:
        receiver.close()


def test_google_pkce_login_stores_selected_channel_and_closes_listener(tmp_path):
    store = SocialStore(tmp_path, Vault(), Vault(), clock=lambda: 1000)
    events = []

    class Listener:
        redirect = "http://127.0.0.1:50000/callback"
        closed = False

        def __init__(self, state):
            self.state = state

        def wait(self, cancel):
            return "oauth-code"

        def close(self):
            Listener.closed = True

    def handler(request):
        if request.method == "POST":
            body = parse_qs(request.content.decode())
            auth_url = events[0].params["url"]
            params = parse_qs(httpx.URL(auth_url).query.decode())
            assert params["code_challenge"] == [challenge(body["code_verifier"][0])]
            return httpx.Response(
                200, json={"access_token": "access", "refresh_token": "refresh", "expires_in": 3600}
            )
        return httpx.Response(
            200, json={"items": [{"id": "UCselected", "snippet": {"title": "Selected channel"}}]}
        )

    _, auth = engine_at(store, handler)
    auth.listener = Listener
    result = auth.connect(
        "youtube", {"youtube_client_id": "test.apps.googleusercontent.com"}, events.append, Event()
    )
    assert Listener.closed and result[0].target == "UCselected"
    assert store.account(result[0].id)[1]["refresh_token"] == "refresh"


@pytest.mark.parametrize(
    "config",
    [
        {"facebook_app_secret": "never bundle"},
        {"facebook_broker": "http://evil.test/exec"},
        {"youtube_client_id": "not-a-client"},
    ],
)
def test_owner_configuration_rejects_embedded_meta_secret_or_wrong_endpoints(tmp_path, config):
    with pytest.raises(WorkflowError):
        save_social_config(tmp_path, config)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_ui_vi_en_identity_consent_offline_and_newest_first(app, tmp_path):
    from video_ai_studio.services.connectivity import network_policy

    store, account = store_at(tmp_path)
    older = enqueue(store, account)
    store.clock = lambda: 1001
    newer = enqueue(store, account, b"different video")
    controller = SocialController(tmp_path, lambda: None, store=store)
    controller.timer.stop()
    language = "vi"

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = SocialDialog(controller, text, video=store.media(older.id))
    try:
        opened = []
        dialog._open_url = opened.append
        assert "OpenClaw" in dialog.connection_hint.text()
        assert not hasattr(dialog, "google_id") and not hasattr(dialog, "broker")
        assert dialog.youtube.isEnabled() and dialog.facebook.isEnabled()
        dialog.guide_button.click()
        guide = dialog._guide
        assert guide is not None and guide.isVisible()
        guide_page = guide.pages[0]
        assert "OpenClaw" in guide_page.toPlainText() and guide.tabs.count() == 2
        guide.tabs.setCurrentIndex(1)
        field, targets = dialog.title_input, dialog.targets
        dialog.targets.item(0).setCheckState(Qt.CheckState.Checked)
        assert not dialog.submit.isEnabled()
        dialog.consent.setChecked(True)
        assert dialog.submit.isEnabled()
        dialog.table.selectRow(0)
        assert dialog.selected().id == newer.id
        language = "en"
        dialog.retranslate()
        assert dialog.title_input is field and dialog.targets is targets
        assert dialog.tabs.tabText(1).replace("&&", "&") == "OpenClaw & destinations"
        assert dialog.targets.item(0).checkState() == Qt.CheckState.Checked
        assert (
            guide.pages[0] is guide_page and "Publish through OpenClaw" in guide_page.toPlainText()
        )
        assert guide.tabs.tabText(1) == "OpenClaw setup"
        dialog._notice = "social.enqueued"
        dialog.refresh()
        assert dialog.status.text() == translate("en", "social.enqueued")
        assert dialog.table.horizontalHeaderItem(1).text() == "Title"
        network_policy().set_mode("offline")
        dialog.refresh()
        assert not dialog.youtube.isEnabled() and not dialog.submit.isEnabled()
        assert not dialog.facebook.isEnabled()
        from PySide6.QtCore import QUrl

        guide._open_link(QUrl("https://docs.openclaw.ai/install"))
        assert not opened and guide._status_key == "network.offline"
        assert not dialog.verify.isEnabled()
        assert set(SOCIAL_TEXT["vi"]) == set(SOCIAL_TEXT["en"])
    finally:
        controller.shutdown()
        dialog.deleteLater()
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_facebook_only_does_not_require_youtube_children_setting(app, tmp_path):
    store, _ = store_at(tmp_path, "facebook_page")
    controller = SocialController(tmp_path, lambda: None, store=store)
    controller.timer.stop()
    dialog = SocialDialog(controller, lambda key, **params: translate("vi", key).format(**params))
    try:
        dialog.targets.item(0).setCheckState(Qt.CheckState.Checked)
        assert not dialog.children.isEnabled() and not dialog.privacy.isEnabled()
        assert not dialog.synthetic.isEnabled()
    finally:
        controller.shutdown()
        dialog.deleteLater()
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_native_video_enqueue_requires_consent_and_valid_shorts_geometry(tmp_path):
    import av
    import numpy as np

    def video(path, width, height):
        with av.open(str(path), "w") as output:
            stream = output.add_stream("libx264", rate=10)
            stream.width, stream.height, stream.pix_fmt = width, height, "yuv420p"
            for _ in range(5):
                for packet in stream.encode(
                    av.VideoFrame.from_ndarray(
                        np.zeros((height, width, 3), dtype=np.uint8), format="rgb24"
                    )
                ):
                    output.mux(packet)
            for packet in stream.encode():
                output.mux(packet)

    store, account = store_at(tmp_path)
    engine, _ = engine_at(store, lambda _: pytest.fail("Enqueue must not contact platforms"))
    path = tmp_path / "dọc.mp4"
    video(path, 128, 224)
    fields = dict(
        title="Video dọc",
        description="#test",
        privacy="private",
        made_for_kids=False,
        synthetic=False,
        due=1000,
    )
    with pytest.raises(WorkflowError, match="social.consent_required"):
        engine.enqueue(path, [account.id], fields, lambda _: None, Event())
    result = engine.enqueue(path, [account.id], fields, lambda _: None, Event(), consent=True)
    assert store.media(result[0]).read_bytes() == path.read_bytes()
    path = tmp_path / "ngang.mp4"
    video(path, 224, 128)
    with pytest.raises(WorkflowError, match="social.shorts_format"):
        engine.enqueue(path, [account.id], fields, lambda _: None, Event(), consent=True)
    assert load_social_config(tmp_path)["youtube_client_id"] == ""


def test_modified_snapshot_is_rejected_before_any_http(tmp_path):
    store, account = store_at(tmp_path)
    post = enqueue(store, account)
    store.media(post.id).write_bytes(b"tampered video")
    engine, _ = engine_at(store, lambda _: pytest.fail("Never send a changed snapshot"))
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "failed" and post.error == "social.media_changed"


def test_remote_id_survives_one_failed_checkpoint_write(tmp_path, monkeypatch):
    store, account = store_at(tmp_path, "facebook_page")
    post = enqueue(store, account)
    store.session(post.id, {"handle": "already-uploaded"})
    original = store.update
    fail_once = True

    def update(identifier, **changes):
        nonlocal fail_once
        if fail_once and changes.get("remote_id"):
            fail_once = False
            raise WorkflowError("social.storage_error")
        return original(identifier, **changes)

    monkeypatch.setattr(store, "update", update)
    engine, _ = engine_at(store, lambda _: httpx.Response(200, json={"id": "12345"}))
    engine.run(post.id, lambda _: None, Event())
    assert store.posts[post.id].remote_id == "12345"
    assert store.posts[post.id].state == "paused"
    restored = SocialStore(tmp_path, store.secrets, store.sessions, clock=store.clock)
    assert restored.posts[post.id].remote_id == "12345"


def test_facebook_broker_login_is_verifier_bound_and_acknowledges_after_save(tmp_path):
    store = SocialStore(tmp_path, Vault(), Vault(), clock=lambda: 1000)
    seen, events = [], []

    def handler(request):
        body = json.loads(request.content)
        seen.append(body)
        if body["action"] == "begin":
            return httpx.Response(
                200, json={"url": "https://www.facebook.com/v27.0/dialog/oauth?state=signed"}
            )
        assert challenge(body["verifier"]) == seen[0]["challenge"]
        if body["action"] == "poll":
            return httpx.Response(
                200,
                json={
                    "pages": [{"id": "123", "name": "Own Page", "access_token": "page-private"}],
                    "user_token": "user-private",
                    "app_id": "12345",
                    "graph_version": "v27.0",
                    "expires_in": 3600,
                },
            )
        assert store.list_accounts()[0].target == "123"
        return httpx.Response(200, json={"ok": True})

    _, auth = engine_at(store, handler)
    cancel = Event()
    cancel.wait = lambda _: False
    result = auth.connect(
        "facebook_page",
        {"facebook_broker": "https://script.google.com/macros/s/deployment/exec"},
        events.append,
        cancel,
    )
    assert result[0].platform == "facebook_page"
    assert [r["action"] for r in seen] == ["begin", "poll", "ack"]
    assert events[0].params["url"].startswith("https://www.facebook.com/")


def test_broker_redirect_cannot_forward_verifier_to_other_host(tmp_path):
    store, _ = store_at(tmp_path)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(302, headers={"Location": "https://evil.example/capture"})

    _, auth = engine_at(store, handler)
    with pytest.raises(WorkflowError, match="social.endpoint_error"):
        auth._broker(
            "https://script.google.com/macros/s/deployment/exec", {"verifier": "private"}, Event()
        )
    assert len(calls) == 1


def test_background_scheduler_uses_worker_thread_and_stops_cleanly(app, tmp_path):
    from PySide6.QtCore import QThread

    store, account = store_at(tmp_path)
    post = enqueue(store, account)
    entered, release = Event(), Event()
    thread_ids = []

    class Publisher:
        def publish(self, post, media, session, save, committing, report, cancel):
            thread_ids.append(QThread.currentThread())
            entered.set()
            while not release.wait(0.01):
                if cancel.is_set():
                    raise Cancelled()
            committing()
            return "safe1234567"

        def status(self, post, cancel):
            return True, "https://www.youtube.com/watch?v=safe1234567"

    controller = SocialController(tmp_path, lambda: None, store=store, publisher=Publisher())
    controller.timer.stop()
    try:
        controller.tick()
        end = time.monotonic() + 5
        while not entered.is_set() and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert entered.is_set() and thread_ids[0] != app.thread()
        controller.shutdown()
        end = time.monotonic() + 5
        while controller.busy and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert not controller.busy and post.state == "paused"
    finally:
        release.set()
        controller.shutdown()
        while controller.busy:
            app.processEvents()
            time.sleep(0.005)
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
