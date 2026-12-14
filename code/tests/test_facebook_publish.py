"""Deterministic Reel steps, exact content/settings and one-shot submission."""

import asyncio
from copy import deepcopy
from threading import Event

import pytest

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers.facebook_publish import FacebookSteps


class Form(FacebookSteps):
    settle = 0  # Fail at once unless a test opts into the settle window.
    quiet = 0

    def __init__(
        self,
        *,
        stage="composer",
        mismatch=False,
        audience=True,
        ai=False,
        synthetic=False,
        existing=False,
    ):
        super().__init__(
            None,
            "https://www.facebook.com/Page",
            "Page",
            "Nội dung cần đăng #test",
            synthetic,
            Event(),
        )
        self.stage, self.mismatch, self.audience, self.ai, self.existing = (
            stage,
            mismatch,
            audience,
            ai,
            existing,
        )
        self.typed = stage == "reel_settings"
        self.actions = []

    async def state(self, action="inspect", **params):
        self.actions.append(action)
        row = dict(
            stage=self.stage,
            identity=True,
            all_links=[],
            links=["https://www.facebook.com/reel/123456789"]
            if self.existing or self.stage == "closed"
            else [],
            editor=self.stage in {"composer", "reel_settings"},
            caption_matches=self.typed and not self.mismatch,
            caption_empty=not self.typed and not self.mismatch,
            audience=self.audience,
            ai=self.ai,
            next=self.stage in {"composer", "reel_edit"},
            post=self.stage == "reel_settings",
            busy=False,
            video=True,
        )
        if action == "focus":
            row["focused"] = True
        elif action == "ai":
            self.ai = self.config["synthetic"]
            row["clicked"] = True
        elif action == "next":
            self.stage = {"composer": "reel_edit", "reel_edit": "reel_settings"}[self.stage]
            row["clicked"] = True
        elif action == "submit":
            assert (
                params["caption_verified"] and self.ai == self.config["synthetic"] and self.audience
            )
            self.stage = "closed"
            row["clicked"] = True
        elif action == "dismiss":
            self.stage = "closed"
            row["clicked"] = True
        return deepcopy(row)

    async def call(self, method, params):
        assert method == "Input.insertText" and params["text"] == self.config["caption"]
        self.actions.append("type")
        self.typed = True


def test_composer_edit_reel_settings_and_submit_run_in_order_once():
    flow, events = Form(), []
    result = asyncio.run(flow.finish(events.append, 10))
    assert result == ["https://www.facebook.com/reel/123456789"]
    assert [a for a in flow.actions if a in {"type", "next", "submit"}] == [
        "type",
        "next",
        "next",
        "submit",
    ]
    assert any(e.stage == "social_flow.content" and e.state == "done" for e in events)
    assert any(e.stage == "social_flow.verify" for e in events)


def test_matching_existing_caption_is_kept_and_ai_flag_is_checked():
    flow = Form(stage="reel_settings", synthetic=True)
    asyncio.run(flow.finish(lambda _: None, 10))
    assert (
        flow.actions.count("type") == 0
        and flow.actions.count("ai") == 1
        and flow.actions.count("submit") == 1
    )


@pytest.mark.parametrize(
    "option,key",
    [
        (dict(mismatch=True), "openclaw.facebook_caption_mismatch"),
        (dict(audience=False), "openclaw.facebook_settings_failed"),
        (dict(ai=None), "openclaw.facebook_settings_failed"),
        (dict(existing=True), "openclaw.verify_needed"),
        (dict(stage="unknown"), "openclaw.facebook_steps_failed"),
    ],
)
def test_uncertain_content_settings_or_existing_post_never_submits(option, key):
    flow = (
        Form(stage="reel_settings", **{k: v for k, v in option.items() if k != "stage"})
        if "stage" not in option
        else Form(**option)
    )
    with pytest.raises(WorkflowError, match=key):
        asyncio.run(flow.finish(lambda _: None, 10))
    assert "submit" not in flow.actions


def test_review_boundary_stops_after_checks_and_before_post():
    flow = Form(stage="reel_settings")

    class Ready(Exception):
        pass

    def stop():
        raise Ready()

    with pytest.raises(Ready):
        asyncio.run(flow.finish(lambda _: None, 10, before_submit=stop))
    assert "submit" not in flow.actions


def test_cancel_does_not_send_any_browser_command():
    cancel = Event()
    cancel.set()
    flow = FacebookSteps(None, "target", "name", "caption", False, cancel)
    with pytest.raises(Cancelled):
        asyncio.run(flow.call("Input.insertText", {"text": "caption"}))


def test_whatsapp_offer_is_skipped_once_without_repeating_post():
    flow = Form(stage="post_offer")
    result = asyncio.run(flow.find_result(lambda _: None, set()))
    assert result and flow.actions.count("dismiss") == 1 and "submit" not in flow.actions


def test_unknown_modal_is_preserved_after_submit(tmp_path, monkeypatch):
    flow = Form(stage="unknown")

    async def stop(_):
        raise Cancelled()

    monkeypatch.setattr(asyncio, "sleep", stop)
    with pytest.raises(Cancelled):
        asyncio.run(flow.find_result(lambda _: None, set()))
    assert "dismiss" not in flow.actions and "submit" not in flow.actions


def test_waits_for_upload_before_submitting():
    class Uploading(Form):
        polls = 0

        async def state(self, action="inspect", **params):
            self.polls += 1
            row = await super().state(action, **params)
            if action == "submit":
                assert self.polls >= 5
            row["busy"] = self.polls < 4
            return row

    flow, events = Uploading(stage="reel_settings"), []
    asyncio.run(flow.finish(events.append, 10))
    assert flow.actions.count("submit") == 1
    assert any(e.message == "openclaw.facebook_wait_upload" for e in events)


def test_settings_screen_that_renders_in_parts_is_waited_for_then_submitted():
    class Partial(Form):
        settle = 5
        settings_polls = 0

        async def state(self, action="inspect", **params):
            row = await super().state(action, **params)
            if row["stage"] == "reel_settings" and action == "inspect":
                self.settings_polls += 1
                if self.settings_polls < 4:  # Post shows before audience, caption and AI label.
                    row.update(audience=False, ai=None, editor=False, caption_matches=False)
            return row

    flow = Partial()
    asyncio.run(flow.finish(lambda _: None, 10))
    assert flow.settings_polls >= 4
    assert [a for a in flow.actions if a in {"type", "next", "submit"}] == [
        "type",
        "next",
        "next",
        "submit",
    ]


def test_settings_that_never_become_ready_still_fail_after_settling():
    class Stuck(Form):
        settle = 0.5

    flow = Stuck(stage="reel_settings", audience=False)
    with pytest.raises(WorkflowError, match="openclaw.facebook_settings_failed"):
        asyncio.run(flow.finish(lambda _: None, 10))
    assert "submit" not in flow.actions


class Processing(Form):
    """Closed composer on the Page; the Reel shows up only after `ready_after` reloads."""

    reload_every = first_reload = 0.05

    def __init__(self, ready_after, wait):
        super().__init__(stage="closed")
        self.ready_after, self.verify_wait, self.reloads = ready_after, wait, 0

    async def state(self, action="inspect", **params):
        self.actions.append(action)
        ready = self.reloads >= self.ready_after
        return dict(
            stage="closed",
            identity=True,
            url=self.config["target"],
            links=["https://www.facebook.com/reel/42"] if ready else [],
            all_links=[],
        )

    async def call(self, method, params):
        if method == "Page.reload":
            self.reloads += 1
        return {"result": {"value": {"safe": True}}}


def fast_sleep(monkeypatch):
    real = asyncio.sleep
    monkeypatch.setattr(asyncio, "sleep", lambda _s: real(0.01))


def test_verify_keeps_reloading_until_facebook_finishes_processing(monkeypatch):
    fast_sleep(monkeypatch)
    flow, events = Processing(ready_after=4, wait=30), []
    assert asyncio.run(flow.find_result(events.append, set())) == [
        "https://www.facebook.com/reel/42"
    ]
    assert flow.reloads == 4 and "submit" not in flow.actions
    assert any(e.message == "openclaw.facebook_verify_waiting" for e in events)


def test_submitted_post_without_a_link_yet_still_counts_as_posted(monkeypatch):
    """Clicking Post is the success point; the link is only a short best-effort look."""
    fast_sleep(monkeypatch)
    flow = Processing(ready_after=10_000, wait=0.5)
    assert asyncio.run(flow.find_result(lambda _: None, set())) == []
    assert "submit" not in flow.actions


def test_after_full_page_composer_posts_the_page_is_reopened_to_find_the_link(monkeypatch):
    """Facebook may leave /post/create for the home feed; that URL is not the post."""
    fast_sleep(monkeypatch)

    class Home(Processing):
        navigations = 0
        unreadable = 2

        async def state(self, action="inspect", **params):
            if self.unreadable:  # The composer page changes right after Post.
                self.unreadable -= 1
                raise WorkflowError("openclaw.wrong_target")
            row = await super().state(action, **params)
            if not self.navigations:
                row.update(url="https://www.facebook.com/", links=[])
            return row

        async def call(self, method, params):
            if method == "Page.navigate":
                assert params == {"url": self.config["target"]}
                self.navigations += 1
                self.reloads += 1
            return await super().call(method, params)

    flow = Home(ready_after=1, wait=30)
    assert asyncio.run(flow.find_result(lambda _: None, set())) == [
        "https://www.facebook.com/reel/42"
    ]
    assert flow.navigations == 1 and "submit" not in flow.actions


def test_post_waits_for_a_quiet_period_after_upload_and_copyright_check():
    """Facebook enables Post during upload; a gap between phases must not trigger the submit."""

    class Phases(Form):
        quiet = 0.5
        polls = 0

        async def state(self, action="inspect", **params):
            self.polls += 1
            row = await super().state(action, **params)
            # busy (upload) -> one idle poll (gap) -> busy (copyright check) -> idle
            row["busy"] = self.polls in {1, 2, 4, 5}
            if action == "submit":
                assert self.polls > 6
            return row

    flow, events = Phases(stage="reel_settings"), []
    asyncio.run(flow.finish(events.append, 10))
    assert flow.actions.count("submit") == 1
