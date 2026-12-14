"""Signed leases, device binding, offline state and cross-language Apps Script protocol."""

import asyncio
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from PySide6.QtWidgets import QApplication, QLineEdit
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import Cancelled, Options, VideoInfo, WorkflowError
from video_ai_studio.licensing.bootstrap import startup_policy
from video_ai_studio.licensing.manager import LicenseManager
from video_ai_studio.licensing.protocol import ISSUER, LicensePolicy, verify_token
from video_ai_studio.licensing.storage import LicenseStore, device_id
from video_ai_studio.licensing.transport import LicenseTransport
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.license_dialog import LicenseDialog
from video_ai_studio.ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[2]
DEVICE = "a" * 64
KEY = "VOT-" + "1234567890ABCDEF" * 4


def plain_cipher(data, entropy, decrypt=False):
    return data


def signed(key, claims, header=None):
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()

    first = encode(header or {"alg": "RS256", "typ": "JWT", "kid": "test"})
    second = encode(claims)
    signature = key.sign((first + "." + second).encode(), padding.PKCS1v15(), hashes.SHA256())
    return first + "." + second + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


class Server:
    def __init__(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = (
            self.key.public_key()
            .public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
            )
            .decode()
        )
        self.policy = LicensePolicy.parse(
            {
                "enabled": True,
                "endpoint": "https://script.google.com/macros/s/test-deployment/exec",
                "public_keys": {"test": pem},
            }
        )
        self.now = 1796032800
        self.status = "active"
        self.network_error = False
        self.calls = []
        self.drop_after_binding = False
        self.bound_secret = None

    def request(self, endpoint, payload, cancel):
        self.calls.append(payload.copy())
        if self.network_error:
            raise WorkflowError("license.network")
        if self.bound_secret is None:
            self.bound_secret = payload["device_secret"]
        assert self.bound_secret == payload["device_secret"]
        if self.drop_after_binding:
            self.drop_after_binding = False
            raise WorkflowError("license.network")
        claims = {
            "version": 1,
            "iss": ISSUER,
            "aud": payload["product_id"],
            "sub": payload["device_id"],
            "license_id": hashlib.sha256(payload["license_key"].encode()).hexdigest(),
            "nonce": payload["nonce"],
            "action": payload["action"],
            "iat": self.now,
            "exp": self.now + (72 * 3600 if self.status == "active" else 60),
            "status": self.status,
            "valid_from": self.now - 3600,
            "license_exp": self.now + 365 * 86400,
            "refresh_after": self.now + 3600,
            "customer": "Khách thử",
            "plan": "1 năm",
        }
        return signed(self.key, claims)


@pytest.fixture
def setup(tmp_path):
    server = Server()
    clock = {"wall": server.now, "mono": 0.0}
    store = LicenseStore("video-o-t", tmp_path / "license.bin", cipher=plain_cipher)
    manager = LicenseManager(
        server.policy, store, server, DEVICE, lambda: clock["wall"], lambda: clock["mono"]
    )
    return manager, server, clock, store


def test_node_apps_script_signatures_verify_in_python_and_dates_are_untouched():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed for the Apps Script protocol test")
    result = subprocess.run(
        [node, str(ROOT / "license-server/tests/fixture.cjs")],
        capture_output=True,
        text=True,
        check=True,
    )
    fixture = json.loads(result.stdout)
    policy = LicensePolicy.parse(
        {
            "enabled": True,
            "endpoint": "https://script.google.com/macros/s/test/exec",
            "public_keys": {"test-v1": fixture["public_key"]},
        }
    )
    request = fixture["request"]
    claims = verify_token(
        fixture["response"]["token"],
        policy,
        DEVICE,
        hashlib.sha256(request["license_key"].encode()).hexdigest(),
        request["nonce"],
        "activate",
    )
    assert claims["status"] == "active" and claims["exp"] - claims["iat"] == 72 * 3600
    for wrong in ({"device": "b" * 64}, {"nonce": "wrong"}, {"action": "deactivate"}):
        with pytest.raises(WorkflowError, match="license.bad_response"):
            verify_token(
                fixture["response"]["token"],
                policy,
                wrong.get("device", DEVICE),
                claims["license_id"],
                wrong.get("nonce", request["nonce"]),
                wrong.get("action", "activate"),
            )


def test_tampering_algorithm_confusion_and_excessive_offline_lease_fail(setup):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    token = store.read()["token"]
    claims = verify_token(token, server.policy, DEVICE, hashlib.sha256(KEY.encode()).hexdigest())
    with pytest.raises(WorkflowError):
        verify_token(token[:-8] + "AAAAAAAA", server.policy, DEVICE, claims["license_id"])
    for header in (
        {"alg": "none", "typ": "JWT", "kid": "test"},
        {"alg": "HS256", "typ": "JWT", "kid": "test"},
    ):
        with pytest.raises(WorkflowError):
            verify_token(
                signed(server.key, claims, header), server.policy, DEVICE, claims["license_id"]
            )
    for changed in (
        {"exp": server.now + 200 * 86400},
        {"license_exp": server.now + 60},
        {"valid_from": server.now + 60},
    ):
        with pytest.raises(WorkflowError):
            verify_token(
                signed(server.key, claims | changed), server.policy, DEVICE, claims["license_id"]
            )


def test_network_grace_expires_and_monotonic_time_prevents_in_session_extension(setup):
    manager, server, clock, store = setup
    status = manager.activate(KEY, Event())
    assert status.allowed and status.online
    server.network_error = True
    clock["mono"] += 3600
    assert manager.refresh(Event()).allowed
    assert not manager.status().online
    clock["wall"] -= 7 * 86400
    clock["mono"] += 72 * 3600
    assert not manager.status().allowed
    assert manager.status().kind == "offline_expired"


def test_restart_clock_rollback_and_copy_to_another_device_do_not_grant_access(setup):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    clock["mono"] += 7200
    assert manager.status().allowed  # Persists the high-water mark.
    restarted = LicenseManager(server.policy, store, server, DEVICE, lambda: server.now, lambda: 0)
    assert restarted.status().kind == "clock"
    copied = LicenseManager(
        server.policy, store, server, "b" * 64, lambda: server.now + 7200, lambda: 0
    )
    assert not copied.status().allowed


def test_signed_revocation_is_latched_and_renewal_updates_without_application_change(setup):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    server.status = "revoked"
    assert manager.refresh(Event()).kind == "revoked"
    server.network_error = True
    with pytest.raises(WorkflowError):
        manager.refresh(Event())
    restarted = LicenseManager(server.policy, store, server, DEVICE, lambda: server.now, lambda: 0)
    assert restarted.status().kind == "revoked"
    server.network_error = False
    server.status = "active"
    server.now += 30 * 86400
    assert restarted.refresh(Event()).allowed
    assert restarted.status().license_exp > server.now


def test_lost_activation_response_reuses_persisted_device_proof(setup):
    manager, server, clock, store = setup
    server.drop_after_binding = True
    with pytest.raises(WorkflowError):
        manager.activate(KEY, Event())
    proof = store.read()["device_secret"]
    restarted = LicenseManager(server.policy, store, server, DEVICE, lambda: server.now, lambda: 0)
    assert restarted.activate(KEY, Event()).allowed
    assert server.calls[-1]["device_secret"] == proof


def test_google_content_redirect_does_not_forward_key_and_rejects_login_or_external_hosts():
    calls = []

    def redirect(request):
        calls.append(request)
        return (
            httpx.Response(
                302,
                headers={"location": "https://script.googleusercontent.com/macros/echo?opaque=1"},
            )
            if len(calls) == 1
            else httpx.Response(200, json={"token": "signed-response"})
        )

    transport = LicenseTransport(httpx.MockTransport(redirect))
    assert (
        transport.request(
            "https://script.google.com/macros/s/test/exec", {"license_key": KEY}, Event()
        )
        == "signed-response"
    )
    assert calls[1].method == "GET" and not calls[1].content and KEY not in str(calls[1].url)
    for location in (
        "https://accounts.google.com/login",
        "https://evil.example/steal",
        "http://script.googleusercontent.com/x",
    ):
        client = LicenseTransport(
            httpx.MockTransport(lambda req: httpx.Response(302, headers={"location": location}))
        )
        with pytest.raises(WorkflowError, match="license.network"):
            client.request(
                "https://script.google.com/macros/s/test/exec", {"license_key": KEY}, Event()
            )


def test_licensing_transport_cancel_is_prompt():
    started = Event()

    async def wait(request):
        started.set()
        await asyncio.sleep(5)
        return httpx.Response(200, json={"token": "unused"})

    cancel = Event()
    from threading import Thread

    def stop():
        started.wait(2)
        cancel.set()

    stopper = Thread(target=stop)
    stopper.start()
    with pytest.raises(Cancelled):
        LicenseTransport(httpx.MockTransport(wait)).request(
            "https://script.google.com/macros/s/test/exec", {}, cancel
        )
    stopper.join(2)


def test_dpapi_seals_credentials_and_binds_entropy(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows DPAPI")
    store = LicenseStore("video-o-t", tmp_path / "sealed.bin")
    state = {"license_key": KEY, "device_secret": "1" * 64}
    store.write(state)
    assert KEY.encode() not in store.path.read_bytes()
    assert store.read() == state
    with pytest.raises(WorkflowError, match="license.storage"):
        LicenseStore("different-product", store.path).read()
    assert device_id() == device_id() and len(device_id()) == 64


def test_public_build_configuration_is_validated_and_never_embeds_private_keys(setup, tmp_path):
    _, server, _, _ = setup
    config = tmp_path / "public.json"
    output = tmp_path / "policy.py"
    data = {"endpoint": server.policy.endpoint, "public_keys": server.policy.public_keys}
    config.write_text(json.dumps(data))
    env = os.environ.copy() | {"VOT_LICENSE_CONFIG": str(config)}
    script = ROOT / "code/scripts/prepare_license_build.py"
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(script), "--output", str(output)],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0 and "'enabled': True" in output.read_text()
    assert "PRIVATE KEY" not in output.read_text()
    for bad in (data | {"endpoint": ""}, data | {"private_key": "secret"}):
        config.write_text(json.dumps(bad))
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(script), "--output", str(output)],
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0


def test_pipeline_backend_is_gated_before_download_or_export(tmp_path):
    def denied():
        raise WorkflowError("license.expired")

    pipeline = Pipeline(
        tmp_path, StubDownloader(), StubTranscriber(), StubTranslator(), authorize=denied
    )
    with pytest.raises(WorkflowError, match="license.expired"):
        pipeline.run(
            VideoInfo("https://example.com/video", "Video"), Options(), lambda e: None, Event()
        )
    assert pipeline.downloader.downloads == pipeline.transcriber.calls == 0
    with pytest.raises(WorkflowError, match="license.expired"):
        pipeline.save_edits(None, [], lambda e: None, Event())


def test_license_dialog_activates_in_background_and_can_recheck(setup):
    manager, server, clock, store = setup
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return translate("vi", key).format(**params)

    dialog = LicenseDialog(manager, text)
    dialog.show()
    assert not server.calls
    assert not dialog.continue_button.isEnabled()
    dialog.key.setText(KEY)
    dialog._start("activate")
    wait_for(app, lambda: dialog._thread is None)
    assert dialog.continue_button.isEnabled()
    assert "Khách thử" in dialog.details.text()
    dialog._continue()
    assert not dialog.isVisible()
    dialog.deleteLater()


def test_main_window_gates_actions_when_offline_lease_expires(setup, tmp_path):
    manager, server, clock, store = setup
    app = QApplication.instance() or QApplication([])
    window = MainWindow(project_root=tmp_path, license_manager=manager)
    window.show()
    app.processEvents()
    # Populate metadata without a downloader or external network request.
    url = "https://example.com/video"
    window.source_input.blockSignals(True)
    window.source_input.setText(url)
    window.source_input.blockSignals(False)
    window._info = VideoInfo(url, "Video")
    window._refresh_controls()
    assert not window.start_button.isEnabled()
    assert window.history_button.isEnabled() and window.license_button.isEnabled()
    assert not server.calls
    manager.activate(KEY, Event())
    window._refresh_controls()
    assert window.start_button.isEnabled()
    clock["mono"] += 72 * 3600 + 1
    window._license_tick()
    assert not window.start_button.isEnabled()
    assert not window.save_button.isEnabled()
    assert window.history_button.isEnabled() and window._info.title == "Video"
    window.close()
    window.deleteLater()
    app.processEvents()


def test_normal_startup_requires_enabled_public_policy_even_for_source(setup, tmp_path):
    _, server, _, _ = setup
    path = tmp_path / ".private/licensing/public-client.json"
    path.parent.mkdir(parents=True)
    with pytest.raises(WorkflowError, match="license.configuration"):
        startup_policy(tmp_path, {"enabled": False}, False)
    data = {
        "enabled": False,
        "endpoint": server.policy.endpoint,
        "public_keys": server.policy.public_keys,
    }
    path.write_text(json.dumps(data), encoding="utf8")
    policy = startup_policy(tmp_path, {"enabled": False}, False)
    assert policy.enabled
    with pytest.raises(WorkflowError, match="license.configuration"):
        startup_policy(tmp_path, {"enabled": False}, True)
    assert startup_policy(tmp_path, data | {"enabled": True}, True).enabled
    path.write_text(json.dumps(data | {"private_key": "never embed"}), encoding="utf8")
    with pytest.raises(WorkflowError, match="license.configuration"):
        startup_policy(tmp_path, {"enabled": False}, False)


@pytest.mark.parametrize(
    "reason", ["expired", "blocked", "revoked", "not_started", "device_mismatch"]
)
def test_startup_online_check_blocks_cached_access_on_authoritative_denial(setup, reason):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    server.status = reason
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return translate("vi", key).format(**params)

    dialog = LicenseDialog(manager, text, auto_refresh=True, startup_check=True)
    assert not dialog.continue_button.isEnabled()
    dialog._continue()
    assert dialog.result() != dialog.DialogCode.Accepted
    dialog.show()
    wait_for(app, lambda: not dialog._refresh_queued and dialog._thread is None)
    assert server.calls[-1]["action"] == "validate"
    assert not manager.status().allowed and manager.status().kind == reason
    assert not dialog.continue_button.isEnabled() and dialog.isVisible()
    assert dialog.status.text() == text("license." + reason)
    if reason == "expired":
        assert text("license.ends", date="").split(":")[0] in dialog.details.text()
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()


def test_valid_startup_checks_online_before_automatically_opening_app(setup):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    app = QApplication.instance() or QApplication([])
    before = len(server.calls)
    dialog = LicenseDialog(
        manager,
        lambda key, **params: translate("en", key).format(**params),
        auto_refresh=True,
        startup_check=True,
    )
    assert not dialog.continue_button.isEnabled()
    dialog.show()
    wait_for(app, lambda: dialog._thread is None and not dialog._refresh_queued)
    assert len(server.calls) == before + 1 and server.calls[-1]["action"] == "validate"
    assert dialog.result() == dialog.DialogCode.Accepted and not dialog.isVisible()
    dialog.deleteLater()
    app.processEvents()


def test_startup_offline_cache_requires_visible_confirmation_and_expired_key_is_explicit(setup):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    server.network_error = True
    app = QApplication.instance() or QApplication([])
    dialog = LicenseDialog(
        manager,
        lambda key, **params: translate("vi", key).format(**params),
        auto_refresh=True,
        startup_check=True,
    )
    dialog.show()
    wait_for(app, lambda: dialog._thread is None and not dialog._refresh_queued)
    assert dialog.isVisible() and dialog.continue_button.isEnabled()
    assert translate("vi", "license.using_offline") in dialog.details.text()
    dialog._continue()
    assert dialog.result() == dialog.DialogCode.Accepted
    clock["mono"] += 365 * 86400 + 1
    assert manager.status().kind == "expired" and not manager.status().allowed
    dialog.deleteLater()
    app.processEvents()


def test_closing_startup_before_queued_check_prevents_hidden_request(setup):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    app = QApplication.instance() or QApplication([])
    before = len(server.calls)
    dialog = LicenseDialog(
        manager,
        lambda key, **params: translate("vi", key).format(**params),
        auto_refresh=True,
        startup_check=True,
    )
    dialog.reject()
    app.processEvents()
    assert len(server.calls) == before and dialog._thread is None
    dialog.deleteLater()
    app.processEvents()


def test_first_launch_stays_at_activation_until_a_key_is_validated(setup):
    manager, server, clock, store = setup
    app = QApplication.instance() or QApplication([])
    dialog = LicenseDialog(
        manager,
        lambda key, **params: translate("vi", key).format(**params),
        auto_refresh=True,
        startup_check=True,
    )
    dialog.show()
    app.processEvents()
    assert not server.calls and not dialog.continue_button.isEnabled()
    assert dialog.status.text() == translate("vi", "license.activation_required")
    dialog.key.setText(KEY)
    dialog._start("activate")
    wait_for(app, lambda: dialog._thread is None)
    assert server.calls[-1]["action"] == "activate"
    assert dialog.result() == dialog.DialogCode.Accepted
    dialog.deleteLater()
    app.processEvents()


def test_saved_key_persists_without_network_and_is_activated_on_next_check(setup):
    manager, server, clock, store = setup
    assert manager.save_key("  " + KEY.lower() + "\n").kind == "activation_required"
    assert manager.saved_key == KEY and not server.calls
    assert not manager.status().allowed and store.read()["pending_activation"]
    restarted = LicenseManager(server.policy, store, server, DEVICE, lambda: server.now)
    assert restarted.saved_key == KEY
    assert restarted.refresh(Event()).allowed
    assert server.calls[-1]["action"] == "activate"
    assert not store.read().get("pending_activation")
    assert restarted.refresh(Event()).allowed
    assert server.calls[-1]["action"] == "validate"


def test_removing_and_reentering_key_keeps_device_proof_but_discards_access(setup):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    old = store.read()
    manager.save_key(KEY)
    assert store.read() == old and manager.status().allowed
    with pytest.raises(WorkflowError, match="license.change_key"):
        manager.save_key("VOT-" + "A" * 64)
    before = len(server.calls)
    manager.clear_key()
    assert len(server.calls) == before  # Local removal must not silently release a server binding.
    assert not manager.saved_key and not manager.has_credentials and not manager.status().allowed
    assert "token" not in store.read() and "license_key" not in store.read()
    restarted = LicenseManager(server.policy, store, server, DEVICE, lambda: server.now)
    restarted.save_key(KEY)
    assert restarted.refresh(Event()).allowed
    assert server.calls[-1]["device_secret"] == old["device_secret"]


def test_key_removal_or_save_failure_keeps_previous_durable_state(setup, monkeypatch):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    before = store.read()

    def fail(state):
        raise WorkflowError("license.storage")

    with monkeypatch.context() as scoped:
        scoped.setattr(store, "write", fail)
        with pytest.raises(WorkflowError, match="license.storage"):
            manager.clear_key()
        assert manager.saved_key == KEY and manager.status().allowed
    assert store.read() == before
    manager.clear_key()
    with monkeypatch.context() as scoped:
        scoped.setattr(store, "write", fail)
        with pytest.raises(WorkflowError, match="license.storage"):
            manager.save_key(KEY)
        assert not manager.saved_key and not manager.status().allowed


@pytest.mark.parametrize("reason", ["blocked", "revoked", "expired"])
def test_removing_then_saving_a_denied_key_does_not_restore_offline_access(setup, reason):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    server.status = reason
    assert manager.refresh(Event()).kind == reason
    manager.clear_key()
    manager.save_key(KEY)
    server.network_error = True
    with pytest.raises(WorkflowError, match="license.network"):
        manager.refresh(Event())
    assert not manager.status().allowed
    server.network_error = False
    assert manager.refresh(Event()).kind == reason and not manager.status().allowed


@pytest.mark.parametrize("language", ["vi", "en"])
def test_license_dialog_restores_saved_key_and_only_reveals_it_on_request(setup, language):
    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = LicenseDialog(manager, text)
    dialog.show()
    app.processEvents()
    assert dialog.key.text() == KEY and dialog.key.isReadOnly()
    assert dialog.clear_key.height() >= dialog.clear_key.sizeHint().height()
    assert dialog.details.height() >= dialog.details.heightForWidth(dialog.details.width())
    assert dialog.key.echoMode() == QLineEdit.EchoMode.Password
    assert not dialog.save_key.isEnabled() and dialog.clear_key.isEnabled()
    dialog.show_key.click()
    assert dialog.key.echoMode() == QLineEdit.EchoMode.Normal and dialog.key.text() == KEY
    dialog._check_network()
    wait_for(app, lambda: dialog._thread is None)
    assert dialog.key.text() == KEY  # Refresh must never erase the displayed saved Key.
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("language", ["vi", "en"])
def test_registration_is_available_offline_before_first_key_without_license_request(
    setup, tmp_path, monkeypatch, language
):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QImage

    from video_ai_studio.ui import support_dialog

    manager, server, clock, store = setup
    app = QApplication.instance() or QApplication([])
    image = QImage(240, 320, QImage.Format.Format_RGB32)
    image.fill(0xFFFFFF)
    raster = tmp_path / "render-fixture.png"
    assert image.save(str(raster))
    monkeypatch.setattr(support_dialog, "support_qr_path", lambda: raster)
    network_policy().set_mode("offline")
    dialog = LicenseDialog(manager, lambda key, **params: translate(language, key).format(**params))
    dialog.show()
    app.processEvents()
    try:
        assert not manager.saved_key and not manager.status().allowed
        assert not dialog.refresh.isEnabled() and not dialog.continue_button.isEnabled()
        assert dialog.register_button.isEnabled() and dialog.register_button.isVisible()
        dialog.register_button.click()
        app.processEvents()
        contact = dialog._support_dialog
        assert contact.isVisible() and contact.has_qr and contact.registration
        assert contact.heading.text() == translate(language, "support.register")
        assert not server.calls and not manager.saved_key and not manager.status().allowed
        assert not store.path.exists()
        contact.reject()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert dialog._support_dialog is None
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_license_dialog_remove_save_check_flow_works_offline_then_online(setup):
    from video_ai_studio.services.connectivity import network_policy

    manager, server, clock, store = setup
    manager.activate(KEY, Event())
    app = QApplication.instance() or QApplication([])
    dialog = LicenseDialog(manager, lambda key, **params: translate("vi", key).format(**params))
    dialog.show()
    network_policy().set_mode("offline")
    dialog._network_changed()
    before = len(server.calls)
    dialog.clear_key.click()
    wait_for(app, lambda: dialog._thread is None)
    assert dialog.key.text() == "" and not dialog.key.isReadOnly()
    assert not dialog.continue_button.isEnabled() and not dialog.refresh.isEnabled()
    key = "VOT-" + "B" * 64
    dialog.key.setText(key)
    dialog.save_key.click()
    wait_for(app, lambda: dialog._thread is None)
    assert manager.saved_key == key and dialog.key.isReadOnly()
    assert len(server.calls) == before and not manager.status().allowed
    assert translate("vi", "license.key_saved") in dialog.feedback.text()
    network_policy().set_mode("online")
    dialog._network_changed()
    dialog._check_network()
    wait_for(app, lambda: dialog._thread is None)
    assert server.calls[-1]["action"] == "activate" and server.calls[-1]["license_key"] == key
    assert dialog.key.text() == key and manager.status().allowed
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()
