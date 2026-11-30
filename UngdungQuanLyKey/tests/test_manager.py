import asyncio
import hmac
import json
import os
import shutil
import subprocess
import time
from dataclasses import replace
from pathlib import Path
from threading import Event, Thread, get_ident

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import httpx
import pytest
from PySide6.QtCore import QDate, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from video_ai_studio.licensing.storage import LicenseStore

from key_manager.client import AdminClient, AdminError, Connection, mac
from key_manager.i18n import CATALOG
from key_manager.ui import MainWindow, RecordDialog

ROOT = Path(__file__).resolve().parents[2]
CONNECTION = Connection(endpoint="https://script.google.com/macros/s/test/exec", secret="c" * 64)
RECORD = {
    "row": 2,
    "serial": "1",
    "customer": "Khách mẫu",
    "start": "30/11/2026",
    "end": "30/12/2026",
    "plan": "1 tháng",
    "key": "VOT-" + "D" * 64,
    "device": "a" * 64,
    "status": "Hoạt động",
    "notes": "",
    "revision": "r1",
}


def response(request, data=None):
    wrapper = json.loads(request.content)
    assert "secret" not in wrapper
    assert hmac.compare_digest(mac(wrapper["payload"], CONNECTION.secret), wrapper["signature"])
    payload = json.loads(wrapper["payload"])
    body = json.dumps(
        {
            "version": 1,
            "nonce": payload["nonce"],
            "operation": payload["operation"],
            "ok": True,
            "data": data or {"records": [], "offset": 0, "total": 0},
        },
        ensure_ascii=False,
    )
    return httpx.Response(200, json={"payload": body, "signature": mac(body, CONNECTION.secret)})


def wait_for(app, predicate):
    until = time.monotonic() + 5
    while time.monotonic() < until:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Qt worker did not finish")


def test_client_calls_actual_apps_script_admin_protocol():
    if not shutil.which("node"):
        pytest.skip("Node is needed for cross-language fixture")

    def serve(request):
        result = subprocess.run(
            ["node", str(ROOT / "license-server/tests/admin-fixture.cjs")],
            input=request.content,
            capture_output=True,
            check=True,
        )
        return httpx.Response(200, json=json.loads(result.stdout))

    data = AdminClient(CONNECTION, httpx.MockTransport(serve)).call("list")
    assert data["total"] == 1 and data["records"][0]["customer"] == "Test customer"
    assert data["records"][0]["device"] == ""


@pytest.mark.parametrize("change", ["signature", "nonce", "operation"])
def test_tampered_or_replayed_response_is_not_accepted(change):
    def serve(request):
        valid = response(request)
        value = valid.json()
        if change == "signature":
            value["signature"] = "0" * 64
        else:
            claims = json.loads(value["payload"])
            claims[change] = "wrong"
            value["payload"] = json.dumps(claims)
            value["signature"] = mac(value["payload"], CONNECTION.secret)
        return httpx.Response(200, json=value)

    with pytest.raises(AdminError, match="response"):
        AdminClient(CONNECTION, httpx.MockTransport(serve)).call("list")


def test_redirects_fetch_google_content_without_forwarding_admin_body():
    requests = []
    first = None

    def serve(request):
        nonlocal first
        requests.append(request)
        if len(requests) == 1:
            first = request
            return httpx.Response(
                302,
                headers={"location": "https://script.googleusercontent.com/macros/echo?id=content"},
            )
        return response(first)

    AdminClient(CONNECTION, httpx.MockTransport(serve)).call("list")
    assert requests[1].method == "GET" and not requests[1].content
    assert CONNECTION.secret not in str(requests[1].url)

    def attack(request):
        return httpx.Response(307, headers={"location": "https://example.com/stolen"})

    with pytest.raises(AdminError, match="deployment"):
        AdminClient(CONNECTION, httpx.MockTransport(attack)).call("list")


def test_pending_admin_request_can_be_cancelled():
    started, cancel = Event(), Event()

    async def serve(request):
        started.set()
        await asyncio.sleep(5)
        return response(request)

    def stop():
        started.wait(2)
        cancel.set()

    thread = Thread(target=stop)
    thread.start()
    before = time.monotonic()
    with pytest.raises(AdminError, match="cancelled"):
        AdminClient(CONNECTION, httpx.MockTransport(serve)).call("list", cancel)
    thread.join(2)
    assert time.monotonic() - before < 2


def test_connection_validation_and_dpapi_secrets(tmp_path):
    for bad in (
        replace(CONNECTION, endpoint="http://script.google.com/macros/s/x/exec"),
        replace(CONNECTION, secret="short"),
        replace(CONNECTION, product_id="../test"),
    ):
        with pytest.raises(AdminError, match="configuration"):
            bad.validate()
    if os.name == "nt":
        store = LicenseStore("video-o-t-owner-manager", tmp_path / "settings.bin")
        store.write({"secret": CONNECTION.secret})
        assert CONNECTION.secret.encode() not in store.path.read_bytes()
        assert store.read()["secret"] == CONNECTION.secret


def test_ui_loads_on_worker_keeps_data_after_error_and_retranslates(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("key_manager.ui.save_settings", lambda *args: None)
    main_thread, call_threads = get_ident(), []
    fail = []

    class Client:
        def __init__(self, connection):
            pass

        def call(self, operation, cancel, **params):
            call_threads.append(get_ident())
            if fail:
                raise AdminError("network")
            return {"records": [RECORD.copy()], "offset": 0, "total": 1}

    window = MainWindow(CONNECTION, client_factory=Client, auto_load=False)
    window.show()
    window.refresh()
    wait_for(app, lambda: window._thread is None)
    assert call_threads[0] != main_thread
    assert window.table.item(0, 1).text() == "Khách mẫu"
    window.table.selectRow(0)
    assert window.buttons["edit"].isEnabled()
    window.search.setText("mẫu")
    window.language_box.setCurrentIndex(1)
    assert window.search.text() == "mẫu" and window.table.item(0, 1).text() == "Khách mẫu"
    assert "Key Manager" in window.windowTitle()
    fail.append(True)
    window.total = 201
    window._page(200)
    wait_for(app, lambda: window._thread is None)
    assert window.offset == 0
    assert window.records[0]["key"] == RECORD["key"]
    assert "Could not connect" in window.error.text()
    window.close()
    window.deleteLater()
    app.processEvents()


def test_record_editor_preserves_key_device_and_manual_dates():
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return CATALOG["vi"][key].format(**params)

    dialog = RecordDialog(text, RECORD)
    assert dialog.fields["key"].isReadOnly()
    dialog.fields["end"].setDate(QDate(2027, 12, 30))
    assert dialog.values()["end"] == "2027-12-30"
    assert dialog.fields["plan"].isReadOnly()
    assert dialog.values()["plan"] == "396 ngày"
    assert not dialog.generate.isEnabled()
    assert "key" not in dialog.values() and "device" not in dialog.values()
    new = RecordDialog(text)
    assert new.fields["key"].text() == "" and new.fields["end"].value() == ""
    assert new.generate.isEnabled() and not new.save.isEnabled()
    assert CATALOG["vi"].keys() == CATALOG["en"].keys()
    dialog.deleteLater()
    new.deleteLater()
    app.processEvents()


def test_calendar_duration_lifetime_and_invalid_legacy_date():
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return CATALOG["vi"][key].format(**params)

    dialog = RecordDialog(text, RECORD | {"end": "3026-11-30"})
    assert dialog.fields["start"].calendarPopup() and dialog.fields["end"].calendarPopup()
    assert dialog.fields["end"].source_invalid and not dialog.save.isEnabled()
    dialog.fields["start"].setDate(QDate(2028, 2, 28))
    dialog.fields["end"].setDate(QDate(2028, 2, 29))
    assert dialog.fields["plan"].text() == "2 ngày" and dialog.save.isEnabled()
    dialog.fields["end"].setDate(QDate(2028, 2, 27))
    assert not dialog.save.isEnabled()
    dialog.lifetime.setChecked(True)
    assert dialog.save.isEnabled() and not dialog.fields["end"].isEnabled()
    assert dialog.values()["end"] == "" and dialog.values()["plan"] == "Vĩnh viễn"
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()


def test_generate_key_runs_in_background_without_saving_or_closing_editor(monkeypatch):
    app = QApplication.instance() or QApplication([])
    calls = []

    class Client:
        def __init__(self, connection):
            pass

        def call(self, operation, cancel, **params):
            calls.append((operation, get_ident()))
            return {"key": "VOT-" + "E" * 64}

    window = MainWindow(CONNECTION, client_factory=Client, auto_load=False)
    dialog = RecordDialog(window.text, RECORD | {"key": ""}, window)
    window._editor = dialog
    dialog.generate.clicked.connect(window._generate_key)
    dialog.show()
    dialog.generate.click()
    assert len(dialog.fields["key"].text()) == 68
    wait_for(app, lambda: window._thread is None)
    assert calls == [("check_key", calls[0][1])] and calls[0][1] != get_ident()
    assert dialog.isVisible() and dialog.fields["key"].text() == "VOT-" + "E" * 64
    assert dialog.save.isEnabled() and not window._reload
    captured = {}
    monkeypatch.setattr(
        window, "_run", lambda operation, **params: captured.update(operation=operation, **params)
    )
    window._save_editor()
    assert captured["operation"] == "assign_key" and captured["row"] == RECORD["row"]
    assert captured["auto_duration"] is True and captured["fields"]["plan"] == "31 ngày"
    dialog.close()
    window._editor = None
    window.close()
    dialog.deleteLater()
    window.deleteLater()
    app.processEvents()


def test_empty_end_date_calendar_opens_at_current_month():
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return CATALOG["vi"][key].format(**params)

    dialog = RecordDialog(text, RECORD | {"end": ""})
    dialog.show()
    app.processEvents()
    end = dialog.fields["end"]
    QTest.mouseClick(end, Qt.MouseButton.LeftButton, pos=QPoint(end.width() - 8, end.height() // 2))
    app.processEvents()
    app.processEvents()
    calendar = end.calendarWidget()
    assert calendar.isVisible()
    assert (calendar.yearShown(), calendar.monthShown()) == (
        QDate.currentDate().year(),
        QDate.currentDate().month(),
    )
    assert end.value() == ""
    calendar.parentWidget().hide()
    dialog.close()
    dialog.deleteLater()
    app.processEvents()


def test_key_check_uses_legacy_list_pagination_and_handles_a_collision():
    requests = []
    candidate = RECORD["key"]

    def serve(request):
        payload = json.loads(json.loads(request.content)["payload"])
        requests.append(payload)
        assert payload["operation"] == "list"
        if payload["offset"] == 0:
            records = [{"key": "VOT-" + str(index).zfill(64)} for index in range(200)]
        else:
            records = [{"key": candidate.lower()}]
        return response(request, {"records": records, "total": 201, "offset": payload["offset"]})

    result = AdminClient(CONNECTION, httpx.MockTransport(serve)).call("check_key", key=candidate)
    assert result["key"] != candidate and len(result["key"]) == 68
    assert [request["offset"] for request in requests] == [0, 200]


def test_legacy_server_explains_upgrade_before_sending_a_mutation():
    calls = []

    def serve(request):
        calls.append(json.loads(json.loads(request.content)["payload"])["operation"])
        return response(request, {"records": [], "total": 0, "offset": 0})

    with pytest.raises(AdminError, match="upgrade"):
        AdminClient(CONNECTION, httpx.MockTransport(serve)).call(
            "assign_key", key=RECORD["key"], fields={"customer": "Tên bất kỳ"}
        )
    assert calls == ["list"]


def test_free_text_customer_name_round_trips_through_actual_apps_script():
    if not shutil.which("node"):
        pytest.skip("Node is needed for cross-language fixture")
    calls = []

    def serve(request):
        calls.append(json.loads(json.loads(request.content)["payload"])["operation"])
        result = subprocess.run(
            ["node", str(ROOT / "license-server/tests/admin-fixture.cjs")],
            input=request.content,
            capture_output=True,
            check=True,
        )
        return httpx.Response(200, json=json.loads(result.stdout))

    name = "=@ Nhóm khách 😀 + - " + "A" * 220
    data = AdminClient(CONNECTION, httpx.MockTransport(serve)).call(
        "create",
        key=RECORD["key"],
        fields={
            "customer": name,
            "start": "30/11/2026",
            "end": "",
            "plan": "Vĩnh viễn",
            "status": "Hoạt động",
            "notes": "",
        },
    )
    assert data["customer"] == name and calls == ["list", "create"]


def test_generated_key_is_immediate_and_survives_network_failure():
    app = QApplication.instance() or QApplication([])

    class Client:
        def __init__(self, connection):
            pass

        def call(self, operation, cancel, **params):
            assert operation == "check_key"
            raise AdminError("network")

    window = MainWindow(CONNECTION, client_factory=Client, auto_load=False)
    dialog = RecordDialog(window.text, RECORD | {"key": "", "customer": ""}, window)
    window._editor = dialog
    dialog.generate.clicked.connect(window._generate_key)
    dialog.show()
    dialog.generate.click()
    value = dialog.fields["key"].text()
    assert len(value) == 68
    wait_for(app, lambda: window._thread is None)
    assert dialog.fields["key"].text() == value
    assert CATALOG["vi"]["key_unchecked"] in dialog.feedback.text()
    assert dialog.save.isEnabled()
    dialog.close()
    window._editor = None
    window.close()
    dialog.deleteLater()
    window.deleteLater()
    app.processEvents()


def test_empty_status_is_explicit_and_does_not_prevent_generating_a_key():
    app = QApplication.instance() or QApplication([])

    class Client:
        def __init__(self, connection):
            pass

        def call(self, operation, cancel, **params):
            assert operation == "check_key"
            return {"key": params["key"]}

    window = MainWindow(CONNECTION, client_factory=Client, auto_load=False)
    dialog = RecordDialog(
        window.text, RECORD | {"key": "", "status": "", "customer": "= + @ tên bất kỳ 😀"}, window
    )
    window._editor = dialog
    dialog.generate.clicked.connect(window._generate_key)
    dialog.show()
    assert not dialog.save.isEnabled() and dialog.generate.isEnabled()
    assert CATALOG["vi"]["error.invalid_status"] in dialog.feedback.text()
    dialog.generate.click()
    wait_for(app, lambda: window._thread is None)
    assert len(dialog.fields["key"].text()) == 68 and not dialog.save.isEnabled()
    dialog.fields["status"].setCurrentIndex(dialog.fields["status"].findData("Hoạt động"))
    assert dialog.save.isEnabled()
    dialog.close()
    window._editor = None
    window.close()
    dialog.deleteLater()
    window.deleteLater()
    app.processEvents()
