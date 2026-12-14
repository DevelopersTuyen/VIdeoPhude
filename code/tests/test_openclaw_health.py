"""Fast local model preflight and visible progress while an agent turn is waiting."""

import json
import time
from threading import Event

import httpx
import pytest

from video_ai_studio.domain.workflow import Progress, WorkflowError
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.providers.openclaw_health import check_model_service
from video_ai_studio.storage import openclaw as storage
from video_ai_studio.storage.openclaw import OpenClawModel, managed_model_path, save_openclaw_model


@pytest.fixture(autouse=True)
def secret_store(monkeypatch):
    monkeypatch.setattr(
        storage,
        "LicenseStore",
        lambda product, path: LicenseStore(
            product, path, cipher=lambda data, entropy, decrypt: bytes(v ^ 91 for v in data)
        ),
    )


@pytest.fixture(scope="session")
def social_qt_application(qt_application):
    return qt_application


def test_preflight_reads_only_metadata_at_the_selected_port(tmp_path):
    save_openclaw_model(tmp_path, OpenClawModel(endpoint="http://127.0.0.1:11435", model="test:4b"))
    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.port == 11435
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "test:4b"}]})
        assert request.url.path == "/api/show" and json.loads(request.content) == {
            "model": "test:4b"
        }
        return httpx.Response(200, json={"capabilities": ["completion", "tools"]})

    check_model_service(
        tmp_path,
        managed_model_path(tmp_path),
        lambda _: None,
        Event(),
        transport=httpx.MockTransport(handler),
    )
    assert len(calls) == 2


def test_wrong_service_port_returns_actionable_error(tmp_path):
    save_openclaw_model(tmp_path, OpenClawModel(model="test:4b"))

    def handler(request):
        raise httpx.ConnectError("private backend diagnostics", request=request)

    with pytest.raises(WorkflowError, match="openclaw.model_service_unavailable") as error:
        check_model_service(
            tmp_path,
            managed_model_path(tmp_path),
            lambda _: None,
            Event(),
            transport=httpx.MockTransport(handler),
        )
    assert error.value.params == {"endpoint": "http://127.0.0.1:11434"}


@pytest.mark.parametrize("missing", ["model", "tools"])
def test_missing_local_model_or_tools_stops_before_generation(tmp_path, missing):
    save_openclaw_model(tmp_path, OpenClawModel(model="test:4b"))

    def handler(request):
        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [] if missing == "model" else [{"name": "test:4b"}]}
            )
        assert request.url.path == "/api/show"
        return httpx.Response(200, json={"capabilities": ["completion"]})

    with pytest.raises(
        WorkflowError, match="ai.not_installed" if missing == "model" else "ocsetup.no_tools"
    ):
        check_model_service(
            tmp_path,
            managed_model_path(tmp_path),
            lambda _: None,
            Event(),
            transport=httpx.MockTransport(handler),
        )


def test_external_api_has_no_unrequested_preflight_request(tmp_path):
    save_openclaw_model(
        tmp_path, OpenClawModel("compatible", "https://ai.example/v1", "test-model")
    )
    check_model_service(
        tmp_path,
        managed_model_path(tmp_path),
        lambda _: None,
        Event(),
        transport=httpx.MockTransport(
            lambda _: pytest.fail("API preflight must not make a request")
        ),
    )


def test_overlay_restores_native_context_for_existing_ui_profiles(tmp_path):
    from video_ai_studio.providers.openclaw import OpenClawRuntime

    model = OpenClawModel(model="test:4b", context=32768)
    save_openclaw_model(tmp_path, model)
    config = managed_model_path(tmp_path)
    old = json.loads(config.read_text(encoding="utf8"))
    old["models"]["providers"]["ollama"]["models"][0].pop("params")
    config.write_text(json.dumps(old), encoding="utf8")
    directory = tmp_path / "run-fixture"
    directory.mkdir()
    overlay = OpenClawRuntime(tmp_path, None)._overlay(config, 18888, directory)
    controls = json.loads(overlay.read_text(encoding="utf8"))
    entry = controls["models"]["providers"]["ollama"]["models"][0]
    assert entry["params"] == {"num_ctx": 32768, "num_predict": 4096}
    assert controls["tools"]["toolSearch"] is False
    assert json.loads(config.read_text(encoding="utf8")) == old


def test_background_progress_and_elapsed_time_are_visible(
    tmp_path, monkeypatch, social_qt_application
):
    from PySide6.QtCore import QEvent
    from test_openclaw import fixture_engine

    from video_ai_studio.ui.i18n import translate
    from video_ai_studio.ui.social_controller import SocialController
    from video_ai_studio.ui.social_dialog import SocialDialog

    app = social_qt_application
    engine, _, post = fixture_engine(tmp_path)
    engine.store.update(post.id, state="uploading", percent=5)
    controller = SocialController(
        tmp_path, lambda: None, store=engine.store, publisher=engine.publisher
    )
    controller.timer.stop()
    language = "vi"

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = SocialDialog(controller, text)
    dialog.table.selectRow(0)
    release = Event()

    def task(report, cancel):
        report(Progress("social", message="openclaw.model_wait"))
        while not release.wait(0.01) and not cancel.is_set():
            pass

    try:
        controller._launch(task, post.id)
        end = time.monotonic() + 5
        while controller.progress_event is None and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert controller.progress_event is not None
        assert text("openclaw.model_wait") in dialog.details.text()
        assert "Đã chạy" in dialog.details.text()
        assert dialog.table.item(0, 2).text() == text("social.state.preparing")
        controller.started_at -= 5
        monkeypatch.setattr(
            controller.engine, "due", lambda: pytest.fail("Heartbeat must not launch another post")
        )
        controller.tick()
        assert "00:05" in dialog.details.text()
        language = "en"
        dialog.retranslate()
        assert (
            "Elapsed" in dialog.details.text() and "Waiting for OpenClaw" in dialog.details.text()
        )
    finally:
        release.set()
        controller.shutdown()
        end = time.monotonic() + 5
        while controller.busy and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert not controller.busy
        dialog.reject()
        dialog.deleteLater()
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_add_new_page_preserves_old_page_and_clears_only_successful_form(
    tmp_path, social_qt_application
):
    from PySide6.QtCore import QEvent, Qt
    from test_social_publishing import store_at

    from video_ai_studio.ui.i18n import translate
    from video_ai_studio.ui.social_controller import SocialController
    from video_ai_studio.ui.social_dialog import SocialDialog

    app = social_qt_application
    store, _ = store_at(tmp_path)
    controller = SocialController(tmp_path, lambda: None, store=store)
    controller.timer.stop()
    language = "vi"

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = SocialDialog(controller, text)
    try:
        dialog.tabs.setCurrentIndex(1)
        for index in (1, 2):
            dialog.destination_name.setText(f"Fanpage {index}")
            dialog.destination_url.setText(
                f"https://www.facebook.com/profile.php?id=6150000000000{index}"
            )
            dialog.add_destination.click()
            assert not dialog._task_error
            assert not dialog.destination_name.text() and not dialog.destination_url.text()
            assert len(store.list_accounts()) == index + 1
            selected = dialog.account_list.currentItem().data(Qt.ItemDataRole.UserRole)
            assert store.account(selected)[0].name == f"Fanpage {index}"
        before = store.secrets.read()
        name_input, url_input = dialog.destination_name, dialog.destination_url
        name_input.setText("Tên mới nhưng URL cũ")
        url_input.setText("https://facebook.com/profile.php?id=61500000000001")
        dialog.add_destination.click()
        assert dialog._task_error.key == "openclaw.destination_exists"
        assert store.secrets.read() == before
        assert name_input.text() == "Tên mới nhưng URL cũ" and url_input.text()
        assert "Fanpage 1" in dialog.status.text()
        language = "en"
        dialog.retranslate()
        assert dialog.destination_name is name_input and dialog.destination_url is url_input
        assert "already saved" in dialog.status.text()
        assert dialog.add_destination.text() == "Add new destination"
    finally:
        dialog.reject()
        controller.shutdown()
        dialog.deleteLater()
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_queue_time_editor_saves_existing_row_and_survives_refresh_and_translation(
    tmp_path, social_qt_application
):
    from PySide6.QtCore import QDateTime, QEvent
    from test_openclaw import fixture_engine

    from video_ai_studio.ui.i18n import translate
    from video_ai_studio.ui.social_controller import SocialController
    from video_ai_studio.ui.social_dialog import SocialDialog

    app = social_qt_application
    engine, runtime, post = fixture_engine(tmp_path)
    engine.reschedule(post.id, 2000)
    controller = SocialController(
        tmp_path, lambda: None, store=engine.store, publisher=engine.publisher
    )
    controller.timer.stop()
    language = "vi"

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = SocialDialog(controller, text)
    try:
        dialog.tabs.setCurrentIndex(2)
        assert not dialog.reschedule.isEnabled()
        dialog.table.selectRow(0)
        assert dialog.queue_when.isEnabled() and dialog.reschedule.isEnabled()
        dialog.queue_when.setDateTime(QDateTime.fromSecsSinceEpoch(3600))
        controller.changed.emit()
        assert dialog.queue_when.dateTime().toSecsSinceEpoch() == 3600
        editor = dialog.queue_when
        language = "en"
        dialog.retranslate()
        assert dialog.queue_when is editor and dialog.reschedule.text() == "Save posting time"
        assert editor.dateTime().toSecsSinceEpoch() == 3600
        dialog.reschedule.click()
        assert post.due == 3600 and post.state == "queued"
        assert not dialog._task_error and "New posting time saved" in dialog.status.text()
        assert dialog.table.item(0, 4).text() == editor.dateTime().toString("dd/MM/yyyy HH:mm")
        editor.setDateTime(QDateTime.fromSecsSinceEpoch(1000))
        assert not dialog.reschedule.isEnabled()
        engine.store.update(post.id, state="uploading")
        controller.changed.emit()
        assert not editor.isEnabled() and not dialog.reschedule.isEnabled()
        assert runtime.actions == [] and len(engine.store.posts) == 1
    finally:
        dialog.reject()
        controller.shutdown()
        dialog.deleteLater()
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_existing_tab_failure_is_visible_without_mutating_saved_step_history(
    tmp_path, social_qt_application
):
    from copy import deepcopy

    from PySide6.QtCore import QEvent
    from test_openclaw import fixture_engine

    from video_ai_studio.ui.i18n import translate
    from video_ai_studio.ui.social_flow import SocialFlowPanel

    app = social_qt_application
    engine, _, post = fixture_engine(tmp_path)
    steps = {
        key: {"state": "done", "started": 0, "elapsed": 2, "warnings": 0}
        for key in ("prepare", "browser", "account", "media")
    }
    engine.store.update(
        post.id, state="failed", error="openclaw.tabs_check_failed", flow_steps=steps
    )
    before = deepcopy(post.flow_steps)
    panel = SocialFlowPanel(lambda key, **p: translate("vi", key).format(**p))
    try:
        panel.render(post, 1000)
        assert panel.table.item(1, 1).text() == "Có lỗi"
        assert post.flow_steps == before and post.flow_steps["browser"]["state"] == "done"
    finally:
        panel.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_per_platform_flow_follows_active_request_and_preserves_manual_selection(
    tmp_path, social_qt_application
):
    from PySide6.QtCore import QEvent, Qt
    from test_social_flow import batch

    from video_ai_studio.domain.social_flow import FlowTracker
    from video_ai_studio.ui.i18n import translate
    from video_ai_studio.ui.social_controller import SocialController
    from video_ai_studio.ui.social_dialog import SocialDialog

    app = social_qt_application
    engine, ids, clock = batch(tmp_path)
    flow = FlowTracker({}, clock)
    flow.observe(Progress("social_flow.prepare"))
    clock.now += 3
    flow.observe(Progress("social_flow.upload", state="waiting"))
    engine.store.update(
        ids[0], state="committing", percent=50, flow_steps=flow.steps, flow_updated=clock()
    )
    controller = SocialController(tmp_path, lambda: None, store=engine.store, publisher=object())
    controller.timer.stop()
    controller.active_id = ids[0]
    language = "vi"

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = SocialDialog(controller, text)
    try:
        dialog.tabs.setCurrentIndex(2)
        assert dialog.selected().id == ids[0]
        assert "Fanpage" in dialog.flow_panel.heading.text()
        assert "1/3" in dialog.flow_panel.heading.text()
        assert dialog.flow_panel.table.item(4, 1).text() == "Chờ OpenClaw"
        original_table = dialog.flow_panel.table
        language = "en"
        dialog.retranslate()
        assert dialog.flow_panel.table is original_table
        assert dialog.flow_panel.table.item(4, 1).text() == "Waiting for OpenClaw"
        row = next(
            i
            for i in range(dialog.table.rowCount())
            if dialog.table.item(i, 0).data(Qt.ItemDataRole.UserRole) == ids[1]
        )
        dialog.table.selectRow(row)
        assert not dialog.follow_active.isChecked()
        assert dialog.selected().id == ids[1] and "YouTube" in dialog.flow_panel.heading.text()
        assert "facebook_page" in dialog.flow_panel.hint.text()
        controller.progressed.emit()
        assert dialog.selected().id == ids[1]
        dialog.follow_active.setChecked(True)
        assert dialog.selected().id == ids[0]
        controller.active_id = ids[2]
        controller.changed.emit()
        assert dialog.selected().id == ids[2] and "TikTok" in dialog.flow_panel.heading.text()
        assert not dialog.consent.isChecked()
    finally:
        controller.active_id = None
        dialog.reject()
        controller.shutdown()
        dialog.deleteLater()
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
