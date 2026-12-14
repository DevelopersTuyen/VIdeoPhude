"""Completed-export selection, missing files and direct in-app picking."""

import json
import time
from threading import Event

import pytest

from video_ai_studio.domain.workflow import Cancelled
from video_ai_studio.storage.completed_videos import completed_videos
from video_ai_studio.ui.i18n import translate


def job(root, name, stamp="2026-12-06T12:00:00Z", **changes):
    folder = root / "output" / name
    folder.mkdir(parents=True)
    source = folder / "source.mp4"
    source.write_bytes(b"library metadata fixture")
    export = folder / "revisions/latest/subtitled.mp4"
    export.parent.mkdir(parents=True)
    export.write_bytes(b"final export fixture")
    data = {
        "schema_version": 1,
        "task_name": name,
        "status": "completed",
        "updated_at": stamp,
        "artifacts": {"video": str(source), "export": str(export)},
    } | changes
    (folder / "job.json").write_text(json.dumps(data), encoding="utf8")
    return folder, source, export


def test_completed_library_uses_latest_export_even_if_source_is_gone(tmp_path):
    _, source, export = job(tmp_path, "Video đã dịch")
    source.unlink()
    rows = completed_videos(tmp_path / "output", Event())
    assert len(rows) == 1 and rows[0]["video"] == export
    assert rows[0]["title"] == "Video đã dịch"


def test_missing_export_does_not_fall_back_to_unsubtitled_original(tmp_path):
    _, _, export = job(tmp_path, "Video thiếu bản xuất")
    export.unlink()
    assert completed_videos(tmp_path / "output", Event()) == []


def test_library_filters_incomplete_jobs_and_sorts_actual_time(tmp_path):
    job(tmp_path, "Mới nhất", "2026-12-06T11:00:00Z")
    job(tmp_path, "Cũ hơn", "2026-12-06T15:00:00+07:00")
    job(tmp_path, "Đang xử lý", status="running")
    job(tmp_path, "Lỗi", status="failed")
    rows = completed_videos(tmp_path / "output", Event())
    assert [row["title"] for row in rows] == ["Mới nhất", "Cũ hơn"]


def test_download_only_jobs_allow_source_and_ignore_outside_artifact(tmp_path):
    folder, source, _ = job(tmp_path, "Chỉ tải")
    path = folder / "job.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data["artifacts"]["export"] = None
    path.write_text(json.dumps(data), encoding="utf8")
    assert completed_videos(tmp_path / "output", Event())[0]["video"] == source
    outside = tmp_path / "outside.mp4"
    outside.write_bytes(b"outside")
    job(tmp_path, "Ngoài tác vụ", artifacts={"export": str(outside)})
    assert len(completed_videos(tmp_path / "output", Event())) == 1


def test_cancelled_library_scan_stops(tmp_path):
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        completed_videos(tmp_path, cancel)


def wait(app, dialog):
    end = time.monotonic() + 10
    while (dialog.busy or dialog._load_timer.isActive()) and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert not dialog.busy
    app.processEvents()


def test_library_ui_search_translate_and_select_without_file_dialog(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from video_ai_studio.ui.video_library import VideoLibraryDialog

    monkeypatch.setattr(
        "video_ai_studio.ui.video_library.QFileDialog.getOpenFileName",
        lambda *args: pytest.fail("folder picker must not open"),
    )
    app = QApplication.instance() or QApplication([])
    _, _, chosen = job(tmp_path, "Video hài đã dịch")
    job(tmp_path, "Mỹ phẩm", "2026-12-05T12:00:00Z")
    language = "vi"

    def text(key, **params):
        return translate(language, key).format(**params)

    dialog = VideoLibraryDialog(tmp_path, text)
    dialog.show()
    wait(app, dialog)
    assert dialog.table.rowCount() == 2
    dialog.search.setText("hài")
    assert dialog.table.rowCount() == 1 and dialog.selected() == chosen
    field = dialog.search
    language = "en"
    dialog.retranslate()
    assert dialog.search is field and field.text() == "hài"
    assert dialog.select.text() == "Use this video"
    dialog.select.click()
    wait(app, dialog)
    assert dialog.result() == dialog.DialogCode.Accepted and dialog.video == chosen


def test_video_removed_after_scan_shows_error_and_retains_dialog(tmp_path):
    from PySide6.QtWidgets import QApplication

    from video_ai_studio.ui.video_library import VideoLibraryDialog

    app = QApplication.instance() or QApplication([])
    _, _, chosen = job(tmp_path, "Video đã xóa")
    dialog = VideoLibraryDialog(
        tmp_path, lambda key, **params: translate("vi", key).format(**params)
    )
    dialog.show()
    wait(app, dialog)
    chosen.unlink()
    dialog.select.click()
    wait(app, dialog)
    assert dialog._task_error.key == "video_library.missing" and dialog.video is None
    dialog.reject()
    app.processEvents()
