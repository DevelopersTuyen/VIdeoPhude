"""Saved discovery login, browser ownership, and UI controls without personal accounts."""

import time
from contextlib import contextmanager
from threading import Event, get_ident

import pytest
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import platform_sessions as module
from video_ai_studio.providers.platform_sessions import PlatformSessions, profile_lock
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.i18n import CONTENT_TEXT, translate
from video_ai_studio.ui.research_dialog import ResearchDialog


def provider(tmp_path, monkeypatch, states, *, action=None):
    calls, lifecycle = [], []

    @contextmanager
    def session(cancel, **kwargs):
        calls.append(kwargs)
        marker = kwargs["profile_dir"] / "fixture-session"
        marker.write_text("saved", encoding="utf8")
        lifecycle.append("open")
        try:
            yield 45011
        finally:
            lifecycle.append("closed")

    class Page:
        def __init__(self, port):
            assert port == 45011

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            lifecycle.append("page-exit")

        async def rpc(self, method, params, cancel):
            if action:
                action(cancel)
            if method == "Runtime.evaluate":
                state = states.pop(0) if len(states) > 1 else states[0]
                return {"result": {"value": state}}
            return {}

        async def close_browser(self):
            lifecycle.append("Browser.close")

    async def immediate(_):
        pass

    monkeypatch.setattr(module.asyncio, "sleep", immediate)
    monkeypatch.setattr(module, "browser_closed", lambda *a, **kw: True)
    return PlatformSessions(tmp_path, session_factory=session, page_factory=Page), calls, lifecycle


@pytest.mark.parametrize("state", ["signed_in", "required", "verification", "restricted"])
def test_check_reports_evidence_and_closes_before_releasing_profile(tmp_path, monkeypatch, state):
    sessions, calls, lifecycle = provider(tmp_path, monkeypatch, [state])
    assert sessions.check("douyin", lambda _: None, Event()) == state
    assert calls == [{"profile_dir": sessions.directory, "headless": True}]
    assert lifecycle == ["open", "Browser.close", "page-exit", "closed"]
    # Same session is used for a visible login and the subsequent background search.
    if state == "signed_in":
        assert sessions.login("rednote", lambda _: None, Event()) == state
    with sessions.session(Event()):
        assert (sessions.directory / "fixture-session").read_text(encoding="utf8") == "saved"
    assert len({str(call["profile_dir"]) for call in calls}) == 1


def test_interactive_login_waits_until_positive_evidence_then_closes(tmp_path, monkeypatch):
    sessions, calls, lifecycle = provider(
        tmp_path, monkeypatch, ["required", "unknown", "signed_in"]
    )
    assert sessions.login("rednote", lambda _: None, Event()) == "signed_in"
    assert calls[0]["headless"] is False and lifecycle[-1] == "closed"


def test_unknown_is_not_reported_as_logged_out_or_signed_in(tmp_path, monkeypatch):
    sessions, _, _ = provider(tmp_path, monkeypatch, ["unknown"])
    clock = iter([0, 0, 19])
    monkeypatch.setattr(module, "monotonic", lambda: next(clock))
    assert sessions.check("douyin", lambda _: None, Event()) == "unknown"


def test_cancel_releases_profile_and_does_not_erase_it(tmp_path, monkeypatch):
    def cancel_now(cancel):
        cancel.set()

    sessions, _, lifecycle = provider(tmp_path, monkeypatch, ["required"], action=cancel_now)
    with pytest.raises(Cancelled):
        sessions.login("rednote", lambda _: None, Event())
    assert lifecycle[-3:] == ["Browser.close", "page-exit", "closed"]
    assert (sessions.directory / "fixture-session").is_file()
    with profile_lock(sessions.directory):
        pass


def test_profile_busy_does_not_launch_or_attach_to_existing_browser(tmp_path, monkeypatch):
    sessions, calls, _ = provider(tmp_path, monkeypatch, ["signed_in"])
    with profile_lock(sessions.directory):
        with pytest.raises(WorkflowError, match="content.login_busy"):
            sessions.check("douyin", lambda _: None, Event())
    assert not calls


def test_offline_blocks_before_browser_is_launched(tmp_path, monkeypatch):
    sessions, calls, _ = provider(tmp_path, monkeypatch, ["signed_in"])
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        sessions.check("douyin", lambda _: None, Event())
    assert not calls


def wait(app, dialog):
    deadline = time.monotonic() + 4
    while dialog.busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert not dialog.busy


def test_ui_selection_signin_worker_offline_and_in_place_language(tmp_path):
    app = QApplication.instance() or QApplication([])
    language, calls = ["vi"], []
    main = get_ident()

    class Sessions:
        def check(self, platform, report, cancel):
            calls.append(("check", platform, get_ident()))
            return "required"

        def login(self, platform, report, cancel):
            calls.append(("login", platform, get_ident()))
            return "signed_in"

        @contextmanager
        def session(self, cancel):
            yield 1234

    def text(key, **params):
        return translate(language[0], key).format(**params)

    dialog = ResearchDialog(tmp_path, text, sessions=Sessions())
    try:
        assert not calls and dialog.login_box.isHidden()
        dialog.platforms["douyin"].setChecked(True)
        assert dialog.login_box.isHidden() and not calls
        dialog.filters_button.setChecked(True)
        assert not dialog.login_box.isHidden()
        row, label, check, login = dialog.login_rows["douyin"]
        assert not row.isHidden() and "Chưa kiểm tra" in label.text()
        assert dialog.login_rows["rednote"][0].isHidden()
        check.click()
        wait(app, dialog)
        assert "Chưa đăng nhập" in label.text() and login.isEnabled()
        assert calls[-1][:2] == ("check", "douyin") and calls[-1][2] != main
        login.click()
        wait(app, dialog)
        assert "Đã nhận diện" in label.text()
        language[0] = "en"
        dialog.retranslate()
        assert dialog.login_rows["douyin"][1] is label
        assert check.text() == "Check sign-in" and "Sign-in detected" in label.text()
        provider = dialog.browser_search_factory()
        assert provider.session_factory.__self__ is dialog.sessions
        assert (
            dialog.search_factory("").platform_factory().session_factory.__self__ is dialog.sessions
        )
        network_policy().set_mode("offline")
        dialog.refresh()
        assert not check.isEnabled() and not login.isEnabled()
        previous = list(calls)
        dialog._check_login("douyin", login=True)
        assert calls == previous
        assert set(CONTENT_TEXT["vi"]) == set(CONTENT_TEXT["en"])
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.processEvents()
