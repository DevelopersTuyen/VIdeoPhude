"""A single pinned automation tab; preserve drafts, uploads and unrelated tabs."""

from copy import deepcopy
from threading import Event

import pytest

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import browser_tabs


class Runtime:
    port = 18888

    def __init__(self, rows):
        self.rows, self.calls = deepcopy(rows), []

    async def _browser_request(self, method, path):
        self.calls.append((method, path))
        if path == "/json/list":
            return deepcopy(self.rows)
        if path.startswith("/json/close/"):
            self.rows = [t for t in self.rows if t["id"] != path.rsplit("/", 1)[-1]]
            return {"closed": True}
        if path == "/json/new?about:blank":
            item = tab("new", "about:blank")
            self.rows.append(item)
            return item
        pytest.fail("Unexpected browser mutation: " + path)


def tab(identifier, url):
    return {
        "id": identifier,
        "type": "page",
        "url": url,
        "webSocketDebuggerUrl": "ws://127.0.0.1:18888/devtools/page/" + identifier,
    }


def allow_tabs(monkeypatch, protected=None):
    async def state(_runtime, item, _cancel):
        return {
            "safe": item["id"] != protected,
            "reason": "draft" if item["id"] == protected else "none",
        }

    monkeypatch.setattr(browser_tabs, "tab_state", state)


def test_close_old_pages_keep_exact_target_and_unrelated_tab(monkeypatch):
    url = "https://www.facebook.com/profile.php?id=2222"
    runtime = Runtime(
        [
            tab("old", "https://www.facebook.com/OtherPage"),
            tab("correct", url),
            tab("other", "https://example.org/help"),
        ]
    )
    allow_tabs(monkeypatch)
    assert browser_tabs.single_work_tab(runtime, url, Event()) == "correct"
    assert {t["id"] for t in runtime.rows} == {"correct", "other"}
    assert ("GET", "/json/close/old") in runtime.calls


def test_reuse_pinned_tab_instead_of_creating_a_new_one_for_each_page(monkeypatch):
    runtime = Runtime(
        [
            tab("working", "https://www.facebook.com/PreviousPage"),
            tab("new-page", "https://www.facebook.com/NextPage"),
        ]
    )
    runtime._work_tab_id = "working"
    allow_tabs(monkeypatch)
    assert (
        browser_tabs.single_work_tab(runtime, "https://www.facebook.com/NextPage", Event())
        == "working"
    )
    assert [t["id"] for t in runtime.rows] == ["working"]
    assert not any(method == "PUT" for method, _ in runtime.calls)


def test_do_not_close_any_tabs_when_existing_draft_or_upload_is_found(monkeypatch):
    runtime = Runtime(
        [
            tab("old", "https://www.facebook.com/Old"),
            tab("draft", "https://www.youtube.com/@channel"),
        ]
    )
    allow_tabs(monkeypatch, "draft")
    before = deepcopy(runtime.rows)
    with pytest.raises(WorkflowError, match="openclaw.tabs_protected"):
        browser_tabs.single_work_tab(runtime, "https://www.facebook.com/Target", Event())
    assert runtime.rows == before and all(path == "/json/list" for _, path in runtime.calls)


def test_keep_first_blank_and_create_new_blank_only_when_needed(monkeypatch):
    allow_tabs(monkeypatch)
    for rows, expected in (
        ([tab("blank", "about:blank")], "blank"),
        ([tab("help", "https://example.org")], "new"),
    ):
        runtime = Runtime(rows)
        assert (
            browser_tabs.single_work_tab(runtime, "https://www.facebook.com/Page", Event())
            == expected
        )
        assert len([t for t in runtime.rows if browser_tabs.managed_tab(t)]) == 1


def test_new_draft_created_during_cleanup_is_not_closed(monkeypatch):
    runtime = Runtime(
        [
            tab("main", "https://www.facebook.com/Page"),
            tab("other", "https://www.facebook.com/Other"),
        ]
    )
    counts = {}

    async def state(_runtime, item, _cancel):
        counts[item["id"]] = counts.get(item["id"], 0) + 1
        return {"safe": item["id"] != "other" or counts["other"] == 1, "reason": "draft"}

    monkeypatch.setattr(browser_tabs, "tab_state", state)
    with pytest.raises(WorkflowError, match="openclaw.tabs_protected"):
        browser_tabs.single_work_tab(runtime, "https://www.facebook.com/Page", Event())
    assert len(runtime.rows) == 2


def test_added_or_closed_tab_before_dispatch_stops_without_mutation(monkeypatch):
    allow_tabs(monkeypatch)
    runtime = Runtime([tab("main", "https://www.facebook.com/Page")])
    browser_tabs.verify_work_tab(runtime, "main", Event())
    runtime.rows.append(tab("new", "https://www.facebook.com/Other"))
    with pytest.raises(WorkflowError, match="openclaw.tabs_changed"):
        browser_tabs.verify_work_tab(runtime, "main", Event())
    assert len(runtime.rows) == 2
    runtime.rows = []
    with pytest.raises(WorkflowError, match="openclaw.tabs_changed"):
        browser_tabs.verify_work_tab(runtime, "main", Event())


def test_cancelled_cleanup_does_not_query_or_close_tabs():
    runtime = Runtime([tab("main", "about:blank")])
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        browser_tabs.single_work_tab(runtime, "https://www.facebook.com/Page", cancel)
    assert runtime.calls == []


def test_wait_for_chromium_to_finish_closing_a_tab(monkeypatch):
    allow_tabs(monkeypatch)

    class DelayedRuntime(Runtime):
        pending = None
        checks = 0

        async def _browser_request(self, method, path):
            if path.startswith("/json/close/"):
                self.calls.append((method, path))
                self.pending = path.rsplit("/", 1)[-1]
                return {"closed": True}
            if path == "/json/list" and self.pending:
                self.checks += 1
                if self.checks == 2:
                    self.rows = [t for t in self.rows if t["id"] != self.pending]
                    self.pending = None
            return await super()._browser_request(method, path)

    runtime = DelayedRuntime(
        [tab("main", "https://www.facebook.com/Page"), tab("old", "https://www.facebook.com/Old")]
    )
    assert browser_tabs.single_work_tab(runtime, "https://www.facebook.com/Page", Event()) == "main"
    assert runtime.checks == 2 and len(runtime.rows) == 1


def test_working_tab_is_checked_again_before_navigation(monkeypatch):
    runtime = Runtime([tab("main", "https://www.facebook.com/Page")])
    checks = 0

    async def state(*_):
        nonlocal checks
        checks += 1
        return {"safe": checks == 1, "reason": "draft"}

    monkeypatch.setattr(browser_tabs, "tab_state", state)
    with pytest.raises(WorkflowError, match="openclaw.tabs_protected"):
        browser_tabs.single_work_tab(runtime, "https://www.facebook.com/Page", Event())
    assert runtime.rows[0]["url"] == "https://www.facebook.com/Page"


def test_tab_inspection_does_not_connect_to_a_remote_debugger():
    import asyncio

    runtime = Runtime([])
    item = tab("external", "https://www.facebook.com/Page")
    item["webSocketDebuggerUrl"] = "ws://example.org/devtools/page/external"
    with pytest.raises(WorkflowError, match="openclaw.browser_error"):
        asyncio.run(browser_tabs.tab_state(runtime, item, Event()))
