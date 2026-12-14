"""Real Windows readers must not turn a successful upload's metadata into a failure."""

import json
import os
from threading import Event, Thread

import pytest

from video_ai_studio.storage.jobs import write_json

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows file sharing semantics")


def test_short_reader_lock_keeps_old_json_then_commits_complete_new_json(tmp_path):
    path = tmp_path / "trạng thái tác vụ.json"
    write_json(path, {"delivery": "sending"})
    locked, release = Event(), Event()

    def reader():
        with path.open("rb") as stream:
            assert json.load(stream) == {"delivery": "sending"}
            locked.set()
            release.wait(0.08)

    thread = Thread(target=reader)
    thread.start()
    assert locked.wait(2)
    try:
        write_json(path, {"delivery": "sent", "message_id": 123})
    finally:
        release.set()
        thread.join(2)
    assert not thread.is_alive()
    assert json.loads(path.read_text(encoding="utf8")) == {"delivery": "sent", "message_id": 123}
    assert list(tmp_path.iterdir()) == [path]


def test_long_reader_lock_reports_error_and_preserves_original_without_partial_json(tmp_path):
    path = tmp_path / "state.json"
    original = {"delivery": "sending", "task_name": "Video • test"}
    write_json(path, original)
    with path.open("rb") as stream:
        with pytest.raises(PermissionError):
            write_json(path, {"delivery": "sent"})
        assert json.load(stream) == original
    assert json.loads(path.read_text(encoding="utf8")) == original
    assert list(tmp_path.iterdir()) == [path]
