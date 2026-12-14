"""Task creation chronology is independent of resource scheduling priority."""

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QApplication
from test_job_queue import OPTIONS, info, make_pipeline

from video_ai_studio.storage.jobs import load_job, write_manifest
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.job_manager import JobManager
from video_ai_studio.ui.tasks_dialog import TasksDialog


def row_ids(dialog):
    return [
        dialog.list.item(row).data(Qt.ItemDataRole.UserRole) for row in range(dialog.list.count())
    ]


def test_newest_default_does_not_change_priority_and_selection_survives_language(tmp_path):
    app = QApplication.instance() or QApplication([])
    manager = JobManager(make_pipeline(tmp_path), tmp_path, max_active=0)
    first, second, third = [manager.enqueue(info(name), OPTIONS) for name in ("a", "b", "c")]
    language = ["vi"]

    def text(key, **params):
        return translate(language[0], key).format(**params)

    dialog = TasksDialog(manager, text)
    try:
        assert dialog.sort_selector.currentData() == "recent"
        assert row_ids(dialog) == [third, second, first]
        assert manager.order == [first, second, third]
        assert dialog.list.dragDropMode() == QAbstractItemView.DragDropMode.NoDragDrop
        dialog.list.setCurrentRow(1)
        assert dialog.selected() == second
        manager.move(third, 0)
        assert row_ids(dialog) == [third, second, first]
        assert manager.order == [third, first, second]
        assert dialog.selected() == second
        assert text("queue.created", created="") in dialog.list.item(0).text()
        language[0] = "en"
        selector = dialog.sort_selector
        dialog.retranslate()
        assert dialog.sort_selector is selector and dialog.selected() == second
        assert selector.currentText() == "Newest first"
        assert "Created:" in dialog.list.item(0).text()
        dialog.sort_selector.setCurrentIndex(dialog.sort_selector.findData("priority"))
        assert row_ids(dialog) == manager.order
        assert dialog.list.dragDropMode() == QAbstractItemView.DragDropMode.InternalMove
        assert dialog.selected() == second
    finally:
        manager.shutdown()
        dialog.deleteLater()
        manager.deleteLater()
        app.processEvents()


def test_restored_dates_sort_by_utc_creation_not_restore_or_priority_order(tmp_path):
    app = QApplication.instance() or QApplication([])
    manager = JobManager(make_pipeline(tmp_path), tmp_path, max_active=0)
    first, second = [manager.enqueue(info(name), OPTIONS) for name in ("a", "b")]
    stamps = {first: "2026-12-01T00:00:00+00:00", second: "2026-12-01T01:00:00+07:00"}
    for job_id, stamp in stamps.items():
        result = load_job(manager.entry(job_id).directory)
        write_manifest(replace(result, created_at=stamp), "queued")
    manager.reorder([second, first])
    restored = JobManager(make_pipeline(tmp_path), tmp_path, max_active=0)
    try:
        assert restored.restore() == 2
        assert restored.order == [second, first]
        assert [entry.job_id for entry in restored.newest()] == [first, second]
        assert all(restored.entry(job_id).created_at == stamp for job_id, stamp in stamps.items())
    finally:
        manager.shutdown()
        restored.shutdown()
        manager.deleteLater()
        restored.deleteLater()
        app.processEvents()


def test_equal_and_invalid_dates_are_stable_and_recent_view_cannot_reorder_jobs(tmp_path):
    app = QApplication.instance() or QApplication([])
    manager = JobManager(make_pipeline(tmp_path), tmp_path, max_active=0)
    first, second, third = [manager.enqueue(info(name), OPTIONS) for name in ("a", "b", "c")]
    manager.entry(first).created_at = manager.entry(second).created_at = "2026-12-01T01:00:00Z"
    manager.entry(third).created_at = "invalid legacy date"
    dialog = TasksDialog(manager, lambda key, **params: translate("vi", key).format(**params))
    try:
        assert row_ids(dialog) == [second, first, third]
        assert "—" in dialog.list.item(2).text()
        item = dialog.list.takeItem(0)
        dialog.list.insertItem(2, item)
        dialog._apply_order()
        assert manager.order == [first, second, third]
        assert row_ids(dialog) == [second, first, third]
    finally:
        manager.shutdown()
        dialog.deleteLater()
        manager.deleteLater()
        app.processEvents()
