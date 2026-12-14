"""Task labels survive resume/edits while stable IDs and source titles stay intact."""

import json
from dataclasses import replace
from datetime import datetime

from PySide6.QtWidgets import QApplication
from test_job_queue import OPTIONS, info, make_pipeline

from video_ai_studio.domain.job_names import job_name
from video_ai_studio.storage.jobs import list_jobs, load_job, write_manifest
from video_ai_studio.ui.job_manager import JobManager


def test_name_uses_local_creation_date_duration_and_omits_numeric_source_id():
    stamp = "2026-12-04T10:02:03+00:00"
    local = datetime.fromisoformat(stamp).astimezone().strftime("%d/%m/%Y %H:%M:%S")
    source = replace(info("test"), title="7694206162778017058", duration=142)
    assert job_name(source, stamp) == f"Video • {local} • 02:22"
    assert "1:02:22" in job_name(replace(source, duration=3742), stamp)
    assert "Video" in job_name(source, "legacy-invalid")
    assert "bài học vui" in job_name(replace(source, title="bài học vui"), stamp)


def test_queue_history_restore_and_export_keep_same_persisted_name(tmp_path):
    app = QApplication.instance() or QApplication([])
    manager = JobManager(make_pipeline(tmp_path), tmp_path, max_active=0)
    restored = JobManager(make_pipeline(tmp_path), tmp_path, max_active=0)
    source = replace(info("test"), title="7694206162778017058", duration=142)
    try:
        identifier = manager.enqueue(source, OPTIONS)
        entry = manager.entry(identifier)
        saved = load_job(entry.directory)
        assert saved.task_name == entry.title == list_jobs(entry.directory.parent)[0]["title"]
        assert saved.info == source and identifier == entry.directory.name
        assert "02:22" in entry.title and source.title not in entry.title
        assert restored.restore() == 1
        assert restored.entry(identifier).title == entry.title
        write_manifest(replace(saved, stage="subtitles"), "running")
        assert load_job(entry.directory).task_name == entry.title
        manager.cancel(identifier)
        manager.enqueue_edit(saved, [])
        assert manager.entry(identifier).title == entry.title
    finally:
        manager.shutdown()
        restored.shutdown()
        manager.deleteLater()
        restored.deleteLater()
        app.processEvents()


def test_legacy_jobs_gain_readable_name_without_changing_their_folder(tmp_path):
    app = QApplication.instance() or QApplication([])
    manager = JobManager(make_pipeline(tmp_path), tmp_path, max_active=0)
    try:
        identifier = manager.enqueue(replace(info("test"), title="1234567890123456789"), OPTIONS)
        path = manager.entry(identifier).directory / "job.json"
        data = json.loads(path.read_text(encoding="utf8"))
        data.pop("task_name")
        path.write_text(json.dumps(data), encoding="utf8")
        saved = load_job(path.parent)
        assert saved.task_name.startswith("Video • ")
        assert list_jobs(path.parent.parent)[0]["title"] == saved.task_name
        assert saved.info.title == "1234567890123456789" and path.parent.name == identifier
        write_manifest(saved, "queued")
        assert json.loads(path.read_text(encoding="utf8"))["task_name"] == saved.task_name
    finally:
        manager.shutdown()
        manager.deleteLater()
        app.processEvents()
