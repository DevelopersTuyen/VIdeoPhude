"""Retry controls preserve duplicate protection and open the real saved destination."""

import time

from PySide6.QtWidgets import QApplication
from test_openclaw import fixture_engine

from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.social_controller import SocialController
from video_ai_studio.ui.social_dialog import SocialDialog


def text(key, **params):
    return translate("vi", key).format(**params)


def test_ui_retries_preparation_directly_and_asks_before_uncertain_publish(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    engine, runtime, post = fixture_engine(tmp_path)
    engine.store.update(post.id, state="uncertain", percent=5, error="social.interrupted")
    controller = SocialController(
        tmp_path, lambda: None, store=engine.store, publisher=engine.publisher
    )
    controller.timer.stop()
    dialog = SocialDialog(controller, text)
    dialog.table.selectRow(0)
    assert dialog.retry.isEnabled()
    monkeypatch.setattr(
        dialog,
        "_confirm_retry",
        lambda *args: (_ for _ in ()).throw(AssertionError("safe retry should not ask")),
    )
    dialog.retry.click()
    assert post.state == "queued" and runtime.actions == []
    engine.store.session(post.id, {"backend": "openclaw", "attempted": True})
    engine.store.update(post.id, state="uncertain", percent=50, error="openclaw.timeout")
    controller.changed.emit()
    assert dialog.retry.isEnabled()
    monkeypatch.setattr(dialog, "_confirm_retry", lambda *args: False)
    dialog.retry.click()
    assert post.state == "uncertain" and engine.store.session(post.id)["attempted"]
    monkeypatch.setattr(dialog, "_confirm_retry", lambda *args: True)
    dialog.retry.click()
    assert post.state == "queued" and post.percent == 0 and engine.store.session(post.id) == {}
    assert runtime.actions == []
    dialog.reject()
    controller.shutdown()
    app.processEvents()


def test_open_channel_uses_saved_openclaw_destination_in_its_browser(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    engine, runtime, post = fixture_engine(tmp_path)
    _, credentials = engine.store.account(post.account)
    target = "https://www.youtube.com/@MyActualChannel"
    engine.store.credentials(post.account, credentials | {"target_url": target})
    controller = SocialController(
        tmp_path, lambda: None, store=engine.store, publisher=engine.publisher
    )
    controller.timer.stop()
    calls = []

    def open_destination(account, report, cancel):
        calls.append(controller.store.account(account.id)[1]["target_url"])
        return target

    monkeypatch.setattr(controller.runtime, "open_destination", open_destination)
    dialog = SocialDialog(
        controller,
        text,
        open_url=lambda _: (_ for _ in ()).throw(AssertionError("must use separate browser")),
    )
    dialog.table.selectRow(0)
    dialog.open_channel.click()
    end = time.monotonic() + 5
    while dialog.busy and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert not dialog.busy and calls == [target]
    dialog.reject()
    controller.shutdown()
    app.processEvents()


def test_private_browser_opens_exact_destination_without_calling_model(tmp_path, monkeypatch):
    from threading import Event

    from video_ai_studio.providers.openclaw import OpenClawRuntime

    engine, _, post = fixture_engine(tmp_path)
    account, credentials = engine.store.account(post.account)
    target = "https://www.youtube.com/@MyActualChannel"
    engine.store.credentials(post.account, credentials | {"target_url": target})
    runtime = OpenClawRuntime(
        tmp_path,
        engine.store,
        runner=lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("must not call model/CLI")
        ),
    )
    monkeypatch.setattr(runtime, "_ensure_browser", lambda cancel: 12345)
    calls = []

    monkeypatch.setattr(runtime, "navigate", lambda url, report, cancel: calls.append(url))
    assert runtime.open_destination(account, lambda _: None, Event()) == target
    assert calls == [target]
