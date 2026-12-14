"""Measured per-destination milestones and real SQLite tool-event observation."""

import json
import sys
from dataclasses import asdict
from threading import Event

import pytest
from test_openclaw import fixture_engine
from test_social_publishing import Vault

from video_ai_studio.domain.social import SocialAccount
from video_ai_studio.domain.social_flow import (
    FLOW_STEPS,
    FlowTracker,
    active_flow,
    displayed_flow,
    flow_elapsed,
)
from video_ai_studio.domain.workflow import Progress, WorkflowError
from video_ai_studio.providers.openclaw import command_output
from video_ai_studio.providers.openclaw_progress import AgentProgress
from video_ai_studio.services.social import SocialEngine
from video_ai_studio.storage.social import SocialStore
from video_ai_studio.ui.i18n import SOCIAL_FLOW_TEXT, translate


class Clock:
    now = 1000

    def __call__(self):
        return self.now


def test_waiting_time_never_completes_unobserved_steps_and_second_preflight_does_not_reset():
    clock = Clock()
    flow = FlowTracker({}, clock)
    flow.observe(Progress("social_flow.prepare"))
    clock.now += 3
    flow.observe(Progress("social", message="openclaw.cleaning_tabs"))
    clock.now += 2
    flow.observe(Progress("social", message="openclaw.facebook_checking"))
    clock.now += 4
    flow.observe(Progress("social_flow.media"))
    clock.now += 1
    flow.observe(Progress("social_flow.media", state="done"))
    assert not flow.observe(Progress("social", message="openclaw.checking_runtime"))
    assert not flow.observe(Progress("social", message="openclaw.facebook_checking"))
    flow.observe(Progress("social_flow.upload", state="waiting"))
    clock.now += 600
    assert active_flow(flow.steps) == "upload"
    assert flow.steps["upload"]["state"] == "waiting"
    assert "content" not in flow.steps and flow_elapsed(flow.steps["upload"], clock()) == 600
    steps = flow.stop("uncertain")
    assert steps["upload"]["state"] == "uncertain" and steps["upload"]["elapsed"] == 600
    assert steps["prepare"]["elapsed"] == 3 and steps["media"]["elapsed"] == 1


def test_completion_distinguishes_observed_steps_from_confirmation_by_final_result():
    clock = Clock()
    flow = FlowTracker({}, clock)
    flow.observe(Progress("social_flow.verify"))
    clock.now += 2
    steps = flow.stop("completed")
    assert steps["verify"]["state"] == "done" and steps["verify"]["elapsed"] == 2
    assert steps["upload"]["state"] == "confirmed" and steps["upload"]["elapsed"] == 0


def test_repeated_preflight_failure_marks_its_step_when_prior_steps_were_already_done():
    clock = Clock()
    flow = FlowTracker({}, clock)
    for key in ("prepare", "browser", "account", "media"):
        flow.observe(Progress("social_flow." + key))
        clock.now += 1
    flow.observe(Progress("social_flow.media", state="done"))
    assert not active_flow(flow.steps)
    assert not flow.observe(Progress("social", message="openclaw.cleaning_tabs"))
    stopped = flow.stop("failed")
    assert stopped["browser"]["state"] == "error" and displayed_flow(stopped) == "browser"
    assert stopped["media"]["state"] == "done"


def test_readonly_agent_errors_do_not_appear_as_upload_or_publish_activity(tmp_path):
    events = []
    observer = AgentProgress(
        tmp_path,
        {"video_path": "D:/video.mp4"},
        "tab",
        events.append,
        phase="verify",
        allow_edit=False,
    )
    observer.observe(call("mistake", {"action": "upload", "paths": ["D:/video.mp4"]}))
    assert not events
    observer.observe(result("mistake", error=True))
    assert events[0].stage == "social_flow.verify" and events[0].state == "warning"


def test_crash_freezes_elapsed_at_last_saved_event_instead_of_counting_offline_time(tmp_path):
    engine, _, post = fixture_engine(tmp_path)
    steps = {"upload": {"state": "waiting", "started": 1000, "elapsed": 0, "warnings": 0}}
    engine.store.update(post.id, state="committing", flow_steps=steps, flow_updated=1007)
    restored = SocialStore(
        tmp_path, engine.store.secrets, engine.store.sessions, clock=lambda: 99999
    )
    saved = restored.posts[post.id]
    assert saved.state == "uncertain" and saved.flow_steps["upload"]["state"] == "uncertain"
    assert flow_elapsed(saved.flow_steps["upload"], 99999) == 7
    assert displayed_flow(saved.flow_steps) == "upload"


@pytest.mark.parametrize(
    "invalid",
    [
        {"invented": {}},
        {"upload": {"state": "done", "elapsed": -1, "started": 0, "warnings": 0}},
        {"upload": {"state": [], "elapsed": 0, "started": 0, "warnings": 0}},
    ],
)
def test_invalid_flow_data_does_not_overwrite_queue(tmp_path, invalid):
    engine, _, post = fixture_engine(tmp_path)
    before = engine.store.path.read_bytes()
    with pytest.raises(WorkflowError):
        engine.store.update(post.id, flow_steps=invalid)
    assert engine.store.path.read_bytes() == before


def batch(tmp_path):
    clock = Clock()
    store = SocialStore(tmp_path, Vault(), Vault(), clock=clock)
    accounts = [
        SocialAccount(str(i) * 32, p, "target" + str(i), p)
        for i, p in enumerate(("facebook_page", "youtube", "tiktok"), 1)
    ]
    store.add_accounts([(a, {"backend": "openclaw"}) for a in accounts])
    source = tmp_path / "source.mp4"
    source.write_bytes(b"local queue fixture")
    fields = dict(
        title="Test video",
        description="Caption",
        privacy="public",
        made_for_kids=False,
        synthetic=False,
        due=1000,
    )
    ids = store.enqueue(source, [a.id for a in accounts], fields, lambda _: None, Event())
    return SocialEngine(store, object()), ids, clock


def test_batch_runs_destinations_in_order_and_holds_only_while_previous_is_running(tmp_path):
    engine, ids, clock = batch(tmp_path)
    assert engine.due() == ids[0]
    assert [engine.store.posts[i].batch_index for i in ids] == [1, 2, 3]
    assert len({engine.store.posts[i].batch_id for i in ids}) == 1
    engine.store.update(ids[0], state="processing", next_check=1015)
    assert engine.due() is None  # Do not switch Pages during platform processing.
    clock.now = 1015
    assert engine.due() == ids[0]
    engine.store.update(ids[0], state="completed", percent=100)
    assert engine.due() == ids[1]
    engine.store.update(ids[1], state="committing")
    assert engine.due() is None and engine.queue_blocker(ids[2]) == ids[1]
    # A finished destination, even an unclear or failed one, lets the rest of the batch run.
    for state in ("uncertain", "failed", "paused", "cancelled"):
        engine.store.update(ids[1], state=state)
        assert engine.due() == ids[2] and engine.queue_blocker(ids[2]) is None


def test_explicit_rescheduling_changes_order_without_holding_earlier_due_destinations(tmp_path):
    engine, ids, _ = batch(tmp_path)
    engine.reschedule(ids[0], 2000)
    assert engine.due() == ids[1] and engine.queue_blocker(ids[1]) is None


def call(identifier, args):
    return {
        "message": {
            "role": "assistant",
            "content": [
                {"type": "toolCall", "id": identifier, "name": "browser", "arguments": args}
            ],
        }
    }


def result(identifier, *, error=False, text=""):
    return {
        "message": {
            "role": "toolResult",
            "toolName": "browser",
            "toolCallId": identifier,
            "isError": error,
            "content": [{"type": "text", "text": text}],
        }
    }


def test_agent_progress_uses_actual_browser_events_and_never_logs_page_or_error_content(tmp_path):
    events = []
    observer = AgentProgress(
        tmp_path,
        {"video_path": "D:/video.mp4", "title": "Title", "description": "Caption"},
        "tab",
        events.append,
    )
    observer.observe(call("snapshot", {"action": "snapshot", "targetId": "tab"}))
    observer.observe(result("snapshot", text='- button "Đăng" [ref=e9]'))
    observer.observe(call("upload", {"action": "upload", "paths": ["D:/video.mp4"]}))
    observer.observe(result("upload"))
    observer.observe(
        call("content", {"action": "act", "request": {"kind": "type", "text": "Caption"}})
    )
    observer.observe(result("content"))
    observer.observe(call("publish", {"action": "act", "request": {"kind": "click", "ref": "e9"}}))
    observer.observe(result("publish", error=True, text="private-token-must-not-leak"))
    assert [(e.stage, e.state) for e in events] == [
        ("social_flow.upload", "running"),
        ("social_flow.upload", "done"),
        ("social_flow.content", "running"),
        ("social_flow.content", "done"),
        ("social_flow.submit", "running"),
        ("social_flow.submit", "warning"),
    ]
    assert "private-token" not in json.dumps([asdict(e) for e in events])
    assert not any(e.percent == 100 for e in events)
    observer.observe(
        call("wrong", {"action": "upload", "targetId": "other", "paths": ["D:/video.mp4"]})
    )
    observer.observe(result("wrong"))
    observer.observe(call("bad", {"action": "act", "request": {"kind": "click", "ref": []}}))
    observer.observe({"message": {"role": "toolResult", "toolName": "browser", "toolCallId": []}})
    assert len(events) == 6


def test_actual_subprocess_sqlite_updates_are_observed_while_agent_is_running(tmp_path):
    events = []
    observer = AgentProgress(tmp_path, {"video_path": "D:/video.mp4"}, "tab", events.append)
    script = "\n".join(
        [
            "import json, sqlite3, time, sys",
            "db=sqlite3.connect(sys.argv[1])",
            "db.execute('CREATE TABLE transcript_events(seq INTEGER, message_role TEXT, event_json TEXT)')",
            "events=json.loads(sys.argv[2])",
            "for i,event in enumerate(events,1):",
            " db.execute('INSERT INTO transcript_events VALUES (?,?,?)',(i,event['message']['role'],json.dumps(event)))",
            " db.commit()",
            " time.sleep(.7)",
            "db.close()",
            "print('finished')",
        ]
    )
    rows = [call("file", {"action": "upload", "paths": ["D:/video.mp4"]}), result("file")]
    code, output = command_output(
        [sys.executable, "-c", script, str(tmp_path / "openclaw-agent.sqlite"), json.dumps(rows)],
        Event(),
        on_tick=observer.poll,
    )
    observer.poll(force=True)
    assert code == 0 and "finished" in output
    assert [e.state for e in events] == ["running", "done"]
    # No replay on subsequent polling or schema failures.
    observer.poll(force=True)
    assert len(events) == 2


def test_flow_labels_cover_both_languages_and_all_platforms():
    assert SOCIAL_FLOW_TEXT["vi"].keys() == SOCIAL_FLOW_TEXT["en"].keys()
    for language in ("vi", "en"):
        for step in FLOW_STEPS:
            assert translate(language, "social.flow." + step) != "social.flow." + step
        for platform in ("facebook_page", "youtube", "tiktok"):
            for step in ("account", "upload", "content"):
                key = f"social.flow.{platform}.{step}"
                assert translate(language, key) != key
