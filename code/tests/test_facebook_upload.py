"""Exact-tab/file attachment and safe failure without an agent or publication."""

from collections import deque
from threading import Event

import pytest

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import facebook_upload


def fixture(tmp_path, monkeypatch, *, proof=None, node=True, files=True, preview=True, tab=True):
    path = tmp_path / "đoạn phim có dấu.mp4"
    path.write_bytes(b"fixture-video")
    calls, replies = [], deque()

    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def send_json(self, command):
            calls.append(command)
            method, params = command["method"], command["params"]
            result = {}
            if method == "Runtime.evaluate":
                if params["expression"] == facebook_upload.FILE_INPUT:
                    result = {"result": {"objectId": "composer-file"}} if node else {"result": {}}
                elif params["expression"] == facebook_upload.PREVIEW:
                    result = {"result": {"value": preview}}
                else:
                    result = {"result": {"value": proof or {"ready": True, "reason": "none"}}}
            elif method == "Runtime.callFunctionOn" and params.get("returnByValue"):
                result = {
                    "result": {
                        "value": [{"name": path.name, "size": path.stat().st_size}] if files else []
                    }
                }
            replies.append({"id": command["id"], "result": result})

        async def receive_json(self):
            return replies.popleft()

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        def ws_connect(self, endpoint):
            assert endpoint == "ws://127.0.0.1:12345/devtools/page/exact-tab"
            return Socket()

    class Runtime:
        port = 12345

        async def _browser_request(self, method, endpoint):
            assert (method, endpoint) == ("GET", "/json/list")
            return (
                [
                    {
                        "id": "exact-tab",
                        "type": "page",
                        "url": "https://www.facebook.com/Page",
                        "webSocketDebuggerUrl": "ws://127.0.0.1:12345/devtools/page/exact-tab",
                    }
                ]
                if tab
                else []
            )

    monkeypatch.setattr(facebook_upload.aiohttp, "ClientSession", lambda **_: Client())
    return Runtime(), path, calls


def attach(runtime, path, cancel=None):
    return facebook_upload.attach_facebook_video(
        runtime, "https://www.facebook.com/Page", "Page", "exact-tab", path, cancel or Event()
    )


def test_attach_exact_unicode_file_to_verified_composer_without_clicking_or_posting(
    tmp_path, monkeypatch
):
    runtime, path, calls = fixture(tmp_path, monkeypatch)
    attach(runtime, path)
    selected = [c for c in calls if c["method"] == "DOM.setFileInputFiles"]
    assert len(selected) == 1 and selected[0]["params"] == {
        "objectId": "composer-file",
        "files": [str(path)],
    }
    assert not any(
        c["method"]
        in {"Page.navigate", "Page.reload", "Input.insertText", "Input.dispatchMouseEvent"}
        for c in calls
    )
    assert calls[-1]["method"] == "Runtime.releaseObject"


@pytest.mark.parametrize("reason", ["draft", "actor", "destination", "dialog", "login"])
def test_keep_existing_draft_or_wrong_page_without_selecting_file(tmp_path, monkeypatch, reason):
    runtime, path, calls = fixture(tmp_path, monkeypatch, proof={"ready": False, "reason": reason})
    with pytest.raises(WorkflowError):
        attach(runtime, path)
    assert [c["method"] for c in calls] == ["Runtime.evaluate"]


def test_ambiguous_or_absent_composer_input_does_not_fall_back_to_feed_input(tmp_path, monkeypatch):
    runtime, path, calls = fixture(tmp_path, monkeypatch, node=False)
    with pytest.raises(WorkflowError, match="openclaw.facebook_file_input"):
        attach(runtime, path)
    assert not any(c["method"] == "DOM.setFileInputFiles" for c in calls)


def test_rejected_selection_is_not_reported_successful(tmp_path, monkeypatch):
    runtime, path, calls = fixture(tmp_path, monkeypatch, files=False)
    with pytest.raises(WorkflowError, match="openclaw.facebook_file_failed"):
        attach(runtime, path)
    assert calls[-1]["method"] == "Runtime.releaseObject"


def test_missing_preview_never_reports_attachment_success(tmp_path, monkeypatch):
    runtime, path, calls = fixture(tmp_path, monkeypatch, preview=False)

    async def deadline(_):
        raise TimeoutError()

    monkeypatch.setattr(facebook_upload.asyncio, "sleep", deadline)
    with pytest.raises(WorkflowError, match="openclaw.facebook_file_failed"):
        attach(runtime, path)
    assert calls[-1]["method"] == "Runtime.releaseObject"


def test_changed_tab_stops_without_evaluating_or_selecting(tmp_path, monkeypatch):
    runtime, path, calls = fixture(tmp_path, monkeypatch, tab=False)
    with pytest.raises(WorkflowError, match="openclaw.tabs_changed"):
        attach(runtime, path)
    assert not calls


def test_cancelled_attachment_does_not_inspect_browser(tmp_path, monkeypatch):
    runtime, path, calls = fixture(tmp_path, monkeypatch)
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        attach(runtime, path, cancel)
    assert not calls
