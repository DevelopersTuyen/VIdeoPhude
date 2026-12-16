"""User-visible wizard behavior with controlled providers, without model downloads."""

import os
import time
from dataclasses import replace
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator

from video_ai_studio.domain.workflow import STEPS, AudioOptions, Progress, check_cancel
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.main_window import MainWindow


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


def wait_for(app, predicate, timeout=5):
    end = time.monotonic() + timeout
    while not predicate():
        app.processEvents()
        if time.monotonic() > end:
            raise AssertionError("Qt operation did not finish")
        time.sleep(0.005)
    app.processEvents()


@pytest.fixture
def window(app, tmp_path):
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    widget = MainWindow(settings, pipeline=pipeline)
    yield widget
    widget.close()
    wait_for(app, lambda: not widget._tasks)
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def test_paste_options_automatic_pipeline_and_edit(app, window):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    assert window.pages.currentWidget() is window.options_page
    assert window.navigation.currentRow() == STEPS.index("options")
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy)
    assert window.pages.currentWidget() is window.result_page
    assert window.editor.rowCount() == 2
    assert window.editor.item(0, 3).text() == "Xin chào"
    assert all(window._states[step] == "done" for step in STEPS)
    window.editor.item(0, 3).setText("Đã sửa trong giao diện")
    original_editor = window.editor
    window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
    assert window.editor is original_editor
    assert window.editor.item(0, 3).text() == "Đã sửa trong giao diện"
    assert "Complete & edit" in window.navigation.item(6).text()
    window.save_button.click()
    wait_for(app, lambda: not window._busy)
    assert "Đã sửa trong giao diện" in window._result.subtitle_path.read_text(encoding="utf-8")
    assert window._pipeline.downloader.downloads == window._pipeline.transcriber.calls == 1
    assert window.pages.currentWidget() is window.result_page


def test_options_and_invalid_editor_input(app, window):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.mode_selector.setCurrentIndex(window.mode_selector.findData("download"))
    assert not window.target_selector.isEnabled()
    assert not window.embed_checkbox.isEnabled()
    window.mode_selector.setCurrentIndex(window.mode_selector.findData("transcribe"))
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy)
    assert window._states["translate"] == "skipped"
    window.editor.item(0, 1).setText("-1")
    window.save_button.click()
    assert not window._busy
    assert window._error.key == "error.segment"
    assert "Hello" in window._result.subtitle_path.read_text(encoding="utf-8")


def test_invalid_link_does_not_start_a_worker(window):
    window.source_input.setText("not-a-video-URL")
    assert not window.start_button.isEnabled()
    assert not window._tasks
    assert window._error.key == "error.url"


def test_narrated_result_preview_uses_exported_audio_instead_of_original(app, window):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy)
    result = window._result
    exported = result.output_dir / "narrated.mp4"
    exported.write_bytes(b"controlled media")
    window._result = replace(
        result,
        options=replace(result.options, audio=AudioOptions(mute_original=True)),
        export_path=exported,
    )
    window._populate_editor()
    assert window.preview._source == exported
    assert not window.preview.audio_hint.isHidden()


@pytest.mark.parametrize("style", ["burn", "overlay"])
def test_existing_job_can_switch_to_visible_subtitles_without_running_ai(app, window, style):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy)
    captured = []

    def save(result, segments, report, cancel):
        captured.append(result.options)
        return replace(result, segments=segments)

    window._pipeline.save_edits = save
    window.export_style_selector.setCurrentIndex(window.export_style_selector.findData(style))
    selected = window.export_style_selector
    window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
    assert selected is window.export_style_selector and selected.currentData() == style
    window.save_button.click()
    wait_for(app, lambda: not window._busy)
    assert captured[0].embed_subtitles and captured[0].subtitle_style == style
    assert window._pipeline.downloader.downloads == window._pipeline.transcriber.calls == 1


def test_draft_history_and_added_caption_survive_reopening(app, window):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy)
    directory = window._result.output_dir
    window.editor.item(0, 3).setText("Bản nháp chưa xuất")
    window.editor.setCurrentCell(1, 3)
    window._add_row()
    window.editor.item(2, 3).setText("Dòng mới")
    window.new_task_button.click()
    assert window.pages.currentWidget() is window.input_page
    assert window._result is None and window._view_job is None and not window.source_input.text()
    assert window.navigation.currentRow() == STEPS.index("source")
    new_task_button = window.new_task_button
    window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
    assert window.new_task_button is new_task_button and new_task_button.text() == "New task"
    assert new_task_button.shortcut().toString() == "Ctrl+N"
    window.language_selector.setCurrentIndex(window.language_selector.findData("vi"))
    assert new_task_button.text() == "Tác vụ mới"
    assert new_task_button.shortcut().toString() == "Ctrl+N"
    window._open_job(directory)
    assert window.editor.rowCount() == 3
    assert window.editor.item(0, 3).text() == "Bản nháp chưa xuất"
    assert window.editor.item(2, 3).text() == "Dòng mới"
    window.save_button.click()
    wait_for(app, lambda: not window._busy)
    assert len(window._result.segments) == 3
    assert not window._draft_path(window._result).exists()


def test_opening_history_discards_a_queued_source_probe(app, window):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy)
    directory = window._result.output_dir
    started, release = Event(), Event()

    class WaitingDownloader(StubDownloader):
        def probe(self, url, cancel):
            started.set()
            release.wait(timeout=4)
            return super().probe(url, cancel)

    window._pipeline.downloader = WaitingDownloader()
    window.source_input.setText("https://example.com/old.mp4")
    wait_for(app, started.is_set)
    window.source_input.setText("https://example.com/queued.mp4")
    wait_for(app, lambda: window._probe_pending)
    window._open_job(directory)
    release.set()
    wait_for(app, lambda: not window._tasks)
    assert window._result.output_dir == directory
    assert window.pages.currentWidget() is window.result_page
    assert window._error is None


def test_history_opens_interrupted_edit_with_saved_percent_and_resume(app, window):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy and not window._jobs.any_threads())
    result = window._result
    window._jobs.max_active = 0
    job_id = window._jobs.enqueue_edit(result, result.segments)
    window._jobs._on_progress(job_id, Progress("subtitles", percent=73))
    window._jobs.cancel(job_id)
    window._open_job(result.output_dir)
    assert window._result is None and window._view_job == job_id
    assert window._jobs.entry(job_id).step_progress.steps["subtitles"].percent == 73
    assert window.progress_bar.value() == 73
    assert window.pages.currentWidget() is window.progress_page
    assert window.retry_job_button.isEnabled()


def test_changing_link_discards_an_old_detection(app, window):
    started, release = Event(), Event()

    class WaitingDownloader(StubDownloader):
        def probe(self, url, cancel):
            started.set()
            release.wait(timeout=3)
            return super().probe(url, cancel)

    window._pipeline.downloader = WaitingDownloader()
    window.source_input.setText("https://example.com/old.mp4")
    wait_for(app, started.is_set)
    window.source_input.setText("invalid-replacement")
    release.set()
    wait_for(app, lambda: not window._tasks)
    assert window._info is None
    assert not window.start_button.isEnabled()
    assert window._error.key == "error.url"
    assert window.pages.currentWidget() is window.input_page


def test_stop_keeps_the_failed_step_and_never_opens_completion(app, window):
    started = Event()

    class WaitingTranscriber(StubTranscriber):
        def transcribe(self, video, options, settings, report, cancel):
            started.set()
            cancel.wait(timeout=3)
            check_cancel(cancel)
            return super().transcribe(video, options, settings, report, cancel)

    window._pipeline.transcriber = WaitingTranscriber()
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, started.is_set)
    assert window.navigation.currentRow() == STEPS.index("transcribe")
    window.cancel_button.click()
    wait_for(app, lambda: not window._busy)
    assert window._states["transcribe"] == "cancelled"
    assert window._states["complete"] != "done"
    assert window._result is None
