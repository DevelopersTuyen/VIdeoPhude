"""Acting-Page checks and dispatch checkpoints; never publish to a real account."""

import json
from collections import deque
from threading import Event

import pytest
from test_openclaw import fixture_engine
from test_social_publishing import store_at

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import facebook_session, openclaw
from video_ai_studio.storage.openclaw import OpenClawSettings


def browser(monkeypatch, states, *, endpoint=None):
    target = "https://www.facebook.com/profile.php?id=1234"
    calls, responses = [], deque()
    states = iter(states)

    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def send_json(self, message):
            calls.append(message)
            value = next(states) if message["method"] == "Runtime.evaluate" else {}
            responses.append({"id": message["id"], "result": {"result": {"value": value}}})

        async def receive_json(self):
            return responses.popleft()

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        def ws_connect(self, address):
            assert address == endpoint if endpoint else address.startswith("ws://127.0.0.1:18888/")
            return Socket()

    class Runtime:
        port = 18888

        async def _browser_request(self, method, path):
            assert (method, path) == ("GET", "/json/list")
            return [
                {
                    "type": "page",
                    "url": target,
                    "webSocketDebuggerUrl": endpoint
                    or "ws://127.0.0.1:18888/devtools/page/fixture",
                }
            ]

    async def no_delay(_):
        pass

    monkeypatch.setattr(facebook_session.aiohttp, "ClientSession", lambda **_: Client())
    monkeypatch.setattr(facebook_session.asyncio, "sleep", no_delay)
    return Runtime(), target, calls


@pytest.mark.parametrize("suffix", ["", "/", "?ref=page"])
@pytest.mark.parametrize("extra_page", [False, True])
def test_page_redirect_to_full_composer_uses_only_the_owned_work_tab(
    monkeypatch, suffix, extra_page
):
    endpoint = "ws://127.0.0.1:18888/devtools/page/working"
    runtime, target, calls = browser(
        monkeypatch,
        [{"ready": True, "reason": "none", "page": "create"}] * 2,
        endpoint=endpoint,
    )
    runtime._work_tab_id = "working"

    async def tabs(method, path):
        assert (method, path) == ("GET", "/json/list")
        other = (
            [
                {
                    "id": "other",
                    "type": "page",
                    "url": target,
                    "webSocketDebuggerUrl": endpoint + "-other",
                }
            ]
            if extra_page
            else []
        )
        return other + [
            {
                "id": "working",
                "type": "page",
                "url": "https://www.facebook.com/post/create" + suffix,
                "webSocketDebuggerUrl": endpoint,
            },
        ]

    runtime._browser_request = tabs
    result = facebook_session.prepare_page_session(runtime, target, "Page A", Event())
    assert result["ready"] and result["page"] == "create"
    assert sum(c["method"] == "Page.reload" for c in calls) == 1


@pytest.mark.parametrize(
    "url,pinned",
    [
        ("https://www.facebook.com/post/create", None),
        ("https://other.example/post/create", "working"),
        ("https://www.facebook.com/profile.php?id=9999", "working"),
    ],
)
def test_full_composer_or_another_page_is_not_trusted_without_the_owned_tab(
    monkeypatch, url, pinned
):
    runtime, target, calls = browser(monkeypatch, [])
    if pinned:
        runtime._work_tab_id = pinned

    async def tabs(*_):
        rows = [{"id": "working", "type": "page", "url": url}]
        if pinned:
            rows.append({"id": "other", "type": "page", "url": target})
        return rows

    runtime._browser_request = tabs
    result = facebook_session.prepare_page_session(runtime, target, "Page A", Event())
    assert result == {"ready": False, "reason": "destination"} and not calls


def test_switch_context_waits_for_loaded_composer_and_refreshes_stale_tabs(monkeypatch):
    runtime, target, calls = browser(
        monkeypatch,
        [
            {"ready": False, "reason": "switch", "stage": "banner"},
            {"ready": False, "reason": "switch", "stage": "banner"},
            {"ready": False, "reason": "loading", "clicked": "banner"},
            {"ready": False, "reason": "switch", "stage": "confirm"},
            {"ready": False, "reason": "loading", "clicked": "confirm"},
            {"ready": False, "reason": "open"},
            {"ready": False, "reason": "loading", "clicked": "open"},
            {"ready": False, "reason": "loading"},
            {"ready": True, "reason": "none", "actor": "Page A"},
        ],
    )
    result = facebook_session.prepare_page_session(runtime, target, "Page A", Event())
    assert result["ready"] and sum(c["method"] == "Page.reload" for c in calls) == 1
    actions = [
        json.loads(c["params"]["expression"].rsplit("})(", 1)[1][:-1])["action"]
        for c in calls
        if c["method"] == "Runtime.evaluate"
    ]
    assert actions == [
        "inspect",
        "inspect",
        "switch",
        "inspect",
        "switch",
        "inspect",
        "open",
        "inspect",
        "inspect",
    ]


@pytest.mark.parametrize("reason", ["draft", "login", "destination", "dialog"])
def test_blocking_dialog_or_draft_is_preserved_without_reload_or_click(monkeypatch, reason):
    runtime, target, calls = browser(monkeypatch, [{"ready": False, "reason": reason}])
    result = facebook_session.prepare_page_session(runtime, target, "Page A", Event())
    assert not result["ready"] and result["reason"] == reason and len(calls) == 1
    assert calls[0]["method"] == "Runtime.evaluate"


def test_only_own_loopback_debugger_is_allowed(monkeypatch):
    runtime, target, calls = browser(monkeypatch, [], endpoint="ws://example.com/devtools/page/no")
    with pytest.raises(WorkflowError, match="openclaw.browser_error"):
        facebook_session.prepare_page_session(runtime, target, "Page A", Event())
    assert calls == []


def test_cancelled_check_does_not_inspect_the_browser(monkeypatch):
    runtime, target, calls = browser(monkeypatch, [])
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        facebook_session.prepare_page_session(runtime, target, "Page A", cancel)
    assert calls == []


@pytest.mark.parametrize("dispatched", [False, True])
def test_failure_before_dispatch_remains_retryable_but_after_dispatch_is_uncertain(
    tmp_path, dispatched
):
    engine, runtime, post = fixture_engine(tmp_path)
    original = runtime.run

    def run(action, account, payload, report, cancel, *, on_dispatch=None):
        if action == "prepare":
            return original(action, account, payload, report, cancel)
        if dispatched:
            on_dispatch()
        raise WorkflowError("openclaw.agent_failed", ref="fixture")

    runtime.run = run
    engine.run(post.id, lambda _: None, Event())
    assert engine.store.session(post.id)["attempted"] is dispatched
    assert engine.retry_requires_confirmation(post.id) is dispatched
    assert (post.state == "uncertain") is dispatched


def configured_runtime(tmp_path, monkeypatch, runner, proof, platform="facebook_page"):
    store, account = store_at(tmp_path, platform)
    target = (
        "https://www.facebook.com/profile.php?id=1234"
        if platform == "facebook_page"
        else "https://www.youtube.com/@fixture"
    )
    store.credentials(account.id, {"backend": "openclaw", "target_url": target})
    config = tmp_path / "external-model.json"
    config.write_text("{}", encoding="utf8")
    runtime = openclaw.OpenClawRuntime(tmp_path, store, runner=runner)
    monkeypatch.setattr(
        runtime,
        "check",
        lambda *_: {
            "configured": True,
            "config": config,
            "command": ["fixture-node"],
            "settings": OpenClawSettings(),
        },
    )
    monkeypatch.setattr(runtime, "_ensure_browser", lambda _: 18888)
    monkeypatch.setattr(runtime, "prepare_work_tab", lambda *_: "working-tab")
    monkeypatch.setattr(openclaw, "verify_work_tab", lambda *_: None)
    monkeypatch.setattr(runtime, "navigate", lambda *_: None)
    monkeypatch.setattr(runtime, "expand_caption", lambda *_: None)
    monkeypatch.setattr(openclaw, "prepare_page_session", lambda *_: proof)
    monkeypatch.setattr(openclaw, "attach_facebook_video", lambda *_: None)
    return runtime, account


def test_native_prepare_does_not_ask_model_to_guess_page_identity(tmp_path, monkeypatch):
    runtime, account = configured_runtime(
        tmp_path,
        monkeypatch,
        lambda *_args, **_kwargs: pytest.fail("Native Page prepare must not run the model"),
        {"ready": True, "reason": "none"},
    )
    result = runtime.run("prepare", account, {}, lambda _: None, Event())
    assert result["status"] == "ready" and result["verified_by"] == "facebook_dom"


def test_native_attachment_failure_keeps_dispatch_marker_and_never_runs_agent(
    tmp_path, monkeypatch
):
    events = []
    runtime, account = configured_runtime(
        tmp_path,
        monkeypatch,
        lambda *_a, **_k: pytest.fail("No agent after file rejection"),
        {"ready": True, "reason": "none"},
    )

    def rejected(*_):
        events.append("attach")
        raise WorkflowError("openclaw.facebook_file_failed")

    monkeypatch.setattr(openclaw, "attach_facebook_video", rejected)
    with pytest.raises(WorkflowError, match="openclaw.facebook_file_failed"):
        runtime.run(
            "publish",
            account,
            {"video_path": "fixture.mp4"},
            lambda _: None,
            Event(),
            on_dispatch=lambda: events.append("dispatch"),
        )
    assert events == ["dispatch", "attach"]


def test_facebook_finishes_without_a_model_after_exactly_one_dispatch(tmp_path, monkeypatch):
    events = []

    def runner(*_a, **_k):
        pytest.fail("Native Facebook must not call model exec")

    runtime, account = configured_runtime(
        tmp_path, monkeypatch, runner, {"ready": True, "reason": "none"}
    )
    monkeypatch.setattr(openclaw, "attach_facebook_video", lambda *_: events.append("attach"))
    monkeypatch.setattr(
        openclaw,
        "check_model_service",
        lambda *_: pytest.fail("No model needed for native Facebook"),
    )

    def finish(*_a, **_k):
        events.append("finish")
        return ["https://www.facebook.com/reel/123456789"]

    monkeypatch.setattr(openclaw, "finish_facebook_post", finish)
    monkeypatch.setattr(
        runtime,
        "observe",
        lambda *_: {
            "url": "https://www.facebook.com/reel/123456789",
            "videos": 1,
            "text": account.name + " Native Facebook caption",
        },
    )
    reports = []
    result = runtime.run(
        "publish",
        account,
        {"video_path": "fixture.mp4", "title": "Native Facebook caption"},
        reports.append,
        Event(),
        on_dispatch=lambda: events.append("dispatch"),
    )
    assert (
        result["status"] == "published"
        and result["verified_by"] == "facebook_dom"
        and events == ["dispatch", "attach", "finish"]
    )
    assert any(e.stage == "social_flow.upload" and e.state == "done" for e in reports)


def test_publish_guard_blocks_before_dispatch_when_page_has_a_draft(tmp_path, monkeypatch):
    runtime, account = configured_runtime(
        tmp_path,
        monkeypatch,
        lambda *_args, **_kwargs: pytest.fail("Blocked Page must not reach agent"),
        {"ready": False, "reason": "draft"},
    )
    with pytest.raises(WorkflowError, match="openclaw.facebook_draft"):
        runtime.run(
            "publish",
            account,
            {},
            lambda _: None,
            Event(),
            on_dispatch=lambda: pytest.fail("Blocked Page must not be committed"),
        )


def test_changed_working_tab_stops_before_agent_dispatch(tmp_path, monkeypatch):
    runtime, account = configured_runtime(
        tmp_path,
        monkeypatch,
        lambda *_args, **_kwargs: pytest.fail("Changed tab must not reach agent"),
        {"ready": True, "reason": "none"},
    )

    def changed(*_):
        raise WorkflowError("openclaw.tabs_changed")

    monkeypatch.setattr(openclaw, "verify_work_tab", changed)
    with pytest.raises(WorkflowError, match="openclaw.tabs_changed"):
        runtime.run(
            "publish",
            account,
            {},
            lambda _: None,
            Event(),
            on_dispatch=lambda: pytest.fail("Changed tab must not be committed"),
        )


def test_invalid_confirmation_has_a_private_diagnostic_ref_without_saving_model_text(
    tmp_path, monkeypatch
):
    runtime, account = configured_runtime(
        tmp_path,
        monkeypatch,
        lambda *_args, **_kwargs: (0, json.dumps({"ok": True, "final": "private-output-not-json"})),
        {"ready": True, "reason": "none"},
        platform="youtube",
    )
    with pytest.raises(WorkflowError, match="openclaw.receipt_invalid") as error:
        runtime.run("publish", account, {}, lambda _: None, Event())
    diagnostic = tmp_path / ".private/openclaw-runs" / error.value.params["ref"] / "diagnostic.json"
    text = diagnostic.read_text(encoding="utf8")
    assert json.loads(text)["reason"] == "final_json" and "private-output" not in text


def test_failed_agent_keeps_safe_diagnostic_reference_without_raw_response(tmp_path, monkeypatch):
    events = []

    def runner(*_args, **_kwargs):
        events.append("agent")
        return 1, json.dumps(
            {
                "status": "timeout",
                "error": "secret-credential-example",
                "toolSummary": {"calls": 3, "failures": 2},
            }
        )

    runtime, account = configured_runtime(
        tmp_path, monkeypatch, runner, {"ready": True, "reason": "none"}, platform="youtube"
    )
    with pytest.raises(WorkflowError, match="openclaw.agent_timeout") as error:
        runtime.run(
            "publish",
            account,
            {},
            lambda _: None,
            Event(),
            on_dispatch=lambda: events.append("dispatch"),
        )
    assert events == ["dispatch", "agent"]
    path = tmp_path / ".private/openclaw-runs" / error.value.params["ref"] / "diagnostic.json"
    content = path.read_text(encoding="utf8")
    assert "secret-credential-example" not in content
    assert json.loads(content)["browser_calls"] == 3


def test_reconcile_known_facebook_receipt_reopens_result_instead_of_publishing(tmp_path):
    from test_social_publishing import enqueue

    store, account = store_at(tmp_path, "facebook_page")
    post = enqueue(store, account, title="Nội dung Facebook cần kiểm tra")
    url = "https://www.facebook.com/reel/123456789"
    receipt = {"status": "published", "post_url": url}
    store.session(post.id, {"backend": "openclaw", "attempted": True, "receipt": receipt})
    calls = []

    class Runtime:
        port = 12345

        def __init__(self):
            self.store = store

        def observe(self, *_):
            return None  # The owner moved the browser to another page.

        def run(self, action, selected, payload, *_):
            assert action == "verify" and selected == account and payload["post_url"] == url
            calls.append(action)
            return dict(status="found", post_url=url)

    remote = openclaw.OpenClawPublisher(Runtime()).reconcile(post, store.session(post.id), Event())
    assert remote.startswith("oc_") and calls == ["verify"] and not post.url
