"""Native platform search owns one headless session and reaches 100 only after cleanup."""

import os
from contextlib import contextmanager
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.content import ResearchQuery
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers.platform_search import (
    NativeSearchPage,
    PlatformBrowserSearch,
    current_search_page,
)
from video_ai_studio.services import connectivity
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.research_dialog import ResearchDialog

YT = "https://www.youtube.com/watch?v=abcdefghijk"
TT = "https://www.tiktok.com/@sample/video/1234567890123456789"


@pytest.fixture(autouse=True)
def policy(monkeypatch):
    p = connectivity.NetworkPolicy("online")
    monkeypatch.setattr(connectivity, "_policy", p)
    return p


def harness(*, failure=None, closed=True):
    lifecycle, calls = [], []

    @contextmanager
    def session(cancel):
        lifecycle.append("session-open")
        try:
            yield 45001
        finally:
            lifecycle.append("session-cleanup")

    class Page:
        def __init__(self, port):
            assert port == 45001

        async def __aenter__(self):
            lifecycle.append("page-open")
            return self

        async def __aexit__(self, *_):
            lifecycle.append("page-close")

        async def search(self, platform, phrase, limit, cancel, on_count):
            calls.append((platform, phrase))
            if failure:
                failure(platform, cancel)
            on_count(2)
            return [
                {"url": YT if platform == "youtube" else TT, "title": "Makeup foundation #makeup"},
                {
                    "url": "https://www.youtube.com/watch?v=bbbbbbbbbbb",
                    "title": "MỸ MỸ DANCE MUSIC",
                },
            ], "https://www.youtube.com/results?search_query=Makeup%20foundation"

        async def close_browser(self):
            lifecycle.append("Browser.close")

    def check(port):
        lifecycle.append("port-closed-check")
        return closed

    return PlatformBrowserSearch(session, Page, check), lifecycle, calls


def test_one_browser_for_all_platforms_and_completion_after_verified_close():
    provider, lifecycle, calls = harness()
    events = []

    def report(p):
        if p.percent == 100:
            assert lifecycle[-1] == "port-closed-check"
        events.append(p)

    query = ResearchQuery("makeup foundation", ("youtube", "tiktok"))
    results = provider.search(query, report, Event())
    assert len(results.items) == 2 and results.filtered_count == 1
    assert results.method == "platform_browser"
    assert calls == [("youtube", "makeup foundation"), ("tiktok", "makeup foundation")]
    assert lifecycle == [
        "session-open",
        "page-open",
        "Browser.close",
        "page-close",
        "session-cleanup",
        "port-closed-check",
    ]
    assert events[-1].percent == 100 and events[-1].state == "done"
    assert all(p.percent is None or p.percent < 100 for p in events[:-1])
    assert any("research_results" in p.params for p in events)


def test_individual_platform_verification_preserves_others_and_closes_browser():
    def fail(platform, cancel):
        if platform == "tiktok":
            raise WorkflowError("content.platform_login")

    provider, lifecycle, _ = harness(failure=fail)
    r = provider.search(
        ResearchQuery("makeup foundation", ("youtube", "tiktok")), lambda _: None, Event()
    )
    assert len(r.items) == 1 and r.issues == {"tiktok": "content.platform_login"}
    assert "Browser.close" in lifecycle


@pytest.mark.parametrize("error", [Cancelled(), RuntimeError("unexpected failure")])
def test_cancel_and_unexpected_failure_always_close_the_owned_browser(error):
    def fail(platform, cancel):
        raise error

    provider, lifecycle, _ = harness(failure=fail)
    events = []
    with pytest.raises(type(error)):
        provider.search(ResearchQuery("makeup foundation"), events.append, Event())
    assert lifecycle[-4:] == ["Browser.close", "page-close", "session-cleanup", "port-closed-check"]
    assert not any(p.percent == 100 for p in events)


def test_offline_change_closes_browser_and_never_reports_success(policy):
    def fail(platform, cancel):
        policy.set_mode("offline")
        raise WorkflowError("network.offline")

    provider, lifecycle, _ = harness(failure=fail)
    events = []
    with pytest.raises(WorkflowError, match="network.offline"):
        provider.search(ResearchQuery("makeup foundation"), events.append, Event())
    assert "Browser.close" in lifecycle and not any(p.percent == 100 for p in events)


def test_cannot_claim_100_when_owned_debug_port_is_still_open():
    provider, lifecycle, _ = harness(closed=False)
    events = []
    with pytest.raises(WorkflowError, match="content.browser_cleanup_failed"):
        provider.search(ResearchQuery("makeup foundation"), events.append, Event())
    assert lifecycle[-1] == "port-closed-check"
    assert not any(p.percent == 100 for p in events)


def test_pre_cancelled_search_never_opens_browser():
    provider, lifecycle, _ = harness()
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        provider.search(ResearchQuery("makeup foundation"), lambda _: None, cancel)
    assert not lifecycle


@pytest.mark.parametrize(
    "platform,current,source,expected",
    [
        (
            "youtube",
            "https://www.youtube.com/results?search_query=old",
            "https://www.youtube.com/results?search_query=new",
            False,
        ),
        (
            "youtube",
            "https://evil.example/results?search_query=new",
            "https://www.youtube.com/results?search_query=new",
            False,
        ),
        (
            "youtube",
            "https://www.youtube.com/results?search_query=makeup+foundation",
            "https://www.youtube.com/results?search_query=makeup%20foundation",
            True,
        ),
        (
            "douyin",
            "https://www.douyin.com/search/%E7%B2%89%E5%BA%95",
            "https://www.douyin.com/search/粉底",
            True,
        ),
        (
            "tiktok",
            "https://www.tiktok.com/search?q=foundation",
            "https://www.tiktok.com/search?q=makeup",
            False,
        ),
    ],
)
def test_navigation_does_not_read_stale_or_foreign_result_cards(
    platform, current, source, expected
):
    assert current_search_page(current, source, platform) is expected


def test_button_updates_internal_table_without_opening_external_tabs(tmp_path):
    import time

    app = QApplication.instance() or QApplication([])
    opened = []
    provider, lifecycle, calls = harness()

    def text(key, **params):
        return translate("vi", key).format(**params)

    dialog = ResearchDialog(
        tmp_path,
        text,
        query="makeup foundation",
        open_url=opened.append,
        browser_search_factory=lambda: provider,
    )
    try:
        dialog.platforms["tiktok"].setChecked(False)
        dialog.platforms["youtube"].setChecked(True)
        dialog.consent.setChecked(True)
        dialog.native_button.click()
        deadline = time.monotonic() + 4
        while dialog.busy and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.005)
        assert not dialog.busy and dialog.table.rowCount() == 1 and not opened
        assert dialog.progress.value() == 100 and not dialog.progress.isHidden()
        assert "100%" in dialog.status.text()
        assert lifecycle[-1] == "port-closed-check"
        assert dialog.store.history()[0].method == "platform_browser"
    finally:
        dialog.close()
        dialog.deleteLater()


@pytest.mark.parametrize(
    "flag,key",
    [
        ("verification", "content.search_blocked"),
        ("login", "content.platform_login"),
        ("restricted", "content.platform_restricted"),
        ("unavailable", "content.platform_unavailable"),
    ],
)
def test_native_page_reports_actual_blockers_and_clears_previous_dom(flag, key):
    import asyncio

    navigations = []

    class Page(NativeSearchPage):
        async def rpc(self, method, params, cancel):
            if method == "Page.navigate":
                navigations.append(params["url"])
            if method == "Runtime.evaluate" and params["expression"] == "location.href":
                return {"result": {"value": "about:blank"}}
            if method == "Runtime.evaluate":
                return {
                    "result": {
                        "value": {
                            "url": "https://www.youtube.com/results?search_query=makeup",
                            flag: True,
                            "rows": [],
                        }
                    }
                }
            return {}

    page = Page(45001, timeout=1, pause=0.1)
    with pytest.raises(WorkflowError, match=key):
        asyncio.run(page.search("youtube", "makeup", 3, Event(), lambda _: None))
    assert navigations[0] == "about:blank" and navigations[1].startswith(
        "https://www.youtube.com/results?"
    )
