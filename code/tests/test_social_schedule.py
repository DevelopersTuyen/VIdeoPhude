"""Saved schedules move without duplicating media or reopening publication attempts."""

from threading import Event

import pytest
from test_openclaw import fixture_engine

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.storage.social import SocialStore


@pytest.mark.parametrize("state", ["queued", "paused", "failed"])
def test_reschedule_persists_time_without_copying_video_or_creating_a_job(tmp_path, state):
    engine, runtime, post = fixture_engine(tmp_path)
    engine.store.update(post.id, state=state, percent=5, error="social.overdue")
    before = engine.store.media(post.id).read_bytes()
    engine.reschedule(post.id, 2000)
    assert post.due == 2000 and post.original_due == 1000
    assert post.state == "queued" and post.percent == 0 and not post.error
    assert engine.due() is None and runtime.actions == []
    restored = SocialStore(
        tmp_path, engine.store.secrets, engine.store.sessions, clock=engine.store.clock
    )
    assert not restored.load_error and len(restored.posts) == 1
    assert restored.posts[post.id].due == 2000 and restored.posts[post.id].state == "queued"
    assert restored.media(post.id).read_bytes() == before
    engine.reschedule(post.id, 3000)
    assert post.original_due == 1000 and post.due == 3000


@pytest.mark.parametrize("due", [0, 1000, 999, float("nan"), float("inf"), True, "2000"])
def test_reschedule_requires_a_real_future_time(tmp_path, due):
    engine, _, post = fixture_engine(tmp_path)
    before = engine.store.path.read_bytes()
    with pytest.raises(WorkflowError, match="social.reschedule_future"):
        engine.reschedule(post.id, due)
    assert engine.store.path.read_bytes() == before and post.due == 1000


@pytest.mark.parametrize(
    "changes,session",
    [
        ({"state": state}, {})
        for state in (
            "uploading",
            "committing",
            "processing",
            "completed",
            "cancelled",
            "uncertain",
        )
    ]
    + [
        ({"state": "paused", "remote_id": "oc_known"}, {}),
        ({"state": "failed", "url": "https://www.youtube.com/watch?v=abc12345678"}, {}),
        ({"state": "paused"}, {"backend": "openclaw", "attempted": True}),
    ],
)
def test_reschedule_never_restarts_an_active_or_possibly_published_job(tmp_path, changes, session):
    engine, runtime, post = fixture_engine(tmp_path)
    engine.store.update(post.id, **changes)
    engine.store.session(post.id, session)
    before = engine.store.path.read_bytes()
    assert not engine.can_reschedule(post.id)
    with pytest.raises(WorkflowError, match="social.reschedule_blocked"):
        engine.reschedule(post.id, 2000)
    assert engine.store.path.read_bytes() == before and runtime.actions == []


def test_scheduler_candidate_cannot_start_early_after_time_is_changed(tmp_path):
    engine, runtime, post = fixture_engine(tmp_path)
    assert engine.due() == post.id
    engine.reschedule(post.id, 2000)
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "queued" and runtime.actions == []
    engine.store.clock = lambda: 2000
    assert engine.due() == post.id
    engine.run(post.id, lambda _: None, Event())
    assert post.state == "completed" and runtime.actions == ["prepare", "publish"]


def test_failed_save_keeps_the_previous_schedule(tmp_path, monkeypatch):
    engine, _, post = fixture_engine(tmp_path)
    before = engine.store.path.read_bytes()

    def unavailable():
        raise OSError("disk unavailable")

    monkeypatch.setattr(engine.store, "flush", unavailable)
    with pytest.raises(WorkflowError, match="social.storage_error"):
        engine.reschedule(post.id, 2000)
    assert engine.store.posts[post.id].due == 1000
    assert engine.store.posts[post.id].original_due is None
    assert engine.store.path.read_bytes() == before
