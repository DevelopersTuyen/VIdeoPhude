"""A short creation flow, explicit approval and resumable work without visible clutter."""

import time
from dataclasses import replace
from threading import Event, get_ident
from types import SimpleNamespace

import av
import pytest
from PySide6.QtWidgets import QApplication, QPushButton
from test_automatic_creation import Images
from test_image_video import Speech

from video_ai_studio.domain.creation import CreativeProject, CreativeScene
from video_ai_studio.domain.series import SeriesProfile
from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.creation import CreationService
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.jobs import list_jobs
from video_ai_studio.storage.series import SeriesStore
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import SIMPLE_CREATION_TEXT, translate


def text(key, **kw):
    return translate("vi", key).format(**kw)


def wait(dialog):
    app, end = QApplication.instance(), time.monotonic() + 15
    while dialog.busy and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert not dialog.busy
    app.processEvents()


@pytest.mark.parametrize("size", [(980, 760), (800, 600)])
def test_three_steps_show_one_primary_and_at_most_five_buttons(tmp_path, qt_application, size):
    d = CreationDialog(tmp_path, Speech(), text)
    try:
        wait(d)
        d.resize(*size)
        d.show()
        assert d.tabs.count() == 3
        for step in range(3):
            d.tabs.setCurrentIndex(step)
            QApplication.instance().processEvents()
            visible = [b for b in d.findChildren(QPushButton) if b.isVisible()]
            assert len(visible) <= 5, [(b.text(), b.objectName()) for b in visible]
            assert [b for b in visible if b.property("variant") == "primary"] == [d.primary_button]
        assert not d.runtime_box.isChecked() and not d.manual_box.isChecked()
        assert not d.generate_button.isVisible() and not d.approved.isVisible()
    finally:
        d.reject()
        wait(d)


def test_step_selection_applies_profile_once_and_keeps_snapshot_on_reentry(
    tmp_path, qt_application
):
    profile = SeriesProfile()
    SeriesStore(tmp_path).save(profile)
    d = CreationDialog(tmp_path, Speech(), text)
    try:
        wait(d)
        d.mode.setCurrentIndex(d.mode.findData("animation3d"))
        d.series_choice.setCurrentIndex(d.series_choice.findData(profile.id))
        d.primary_button.click()
        assert (
            d.tabs.currentIndex() == 1
            and d.project.series == profile
            and d.project.episode_number == 1
        )
        assert d.seconds.value() == 60
        updated = replace(profile, style="New library style")
        SeriesStore(tmp_path).save(updated)
        d.tabs.setCurrentIndex(0)
        d._reload_series(profile.id)
        d.tabs.setCurrentIndex(1)
        assert d.project.series == profile and d.project.episode_number == 1
        d.project_menu.popup(d.mapToGlobal(d.rect().topLeft()))
        d.project_menu.close()
        d.episode_new.trigger()
        assert d.project.episode_number == 2 and d.tabs.currentIndex() == 1
    finally:
        d.reject()
        wait(d)


def test_one_click_image_pipeline_and_explicit_final_approval_use_real_media(
    tmp_path, qt_application
):
    main_thread = get_ident()

    class AI:
        def prepare(self, cancel):
            assert get_ident() != main_thread

        def ask(self, instruction, data, schema, cancel):
            return {
                "title": "One click",
                "caption": "Caption",
                "hashtags": [],
                "scenes": [
                    {
                        "title": "Scene",
                        "narration": "First",
                        "visual": "A room",
                        "image_prompt": "a cozy room",
                        "duration": 1,
                    },
                    {
                        "title": "Scene two",
                        "narration": "Next",
                        "visual": "A chair",
                        "image_prompt": "an orange chair",
                        "duration": 1,
                    },
                ],
            }

    service = CreationService(tmp_path, Speech(), lambda: None, ai=AI(), image_generator=Images())
    d = CreationDialog(tmp_path, service.speech, text, service=service)
    try:
        wait(d)
        d.size.setCurrentIndex(d.size.findData(480))
        d.primary_button.click()
        d.brief.setPlainText("A useful tip")
        d.primary_button.click()
        wait(d)
        assert d._task_error is None and d.tabs.currentIndex() == 2
        assert not d.project.approved and not list_jobs(tmp_path / "output")
        assert not d.manual_box.isChecked()
        path = d._result.export_path
        with av.open(str(path)) as media:
            assert media.streams.audio and media.streams.video
            assert sum(1 for _ in media.decode(video=0)) == 60
        assert d.primary_button.text() == text("creation.accept_video")
        # Editing invalidates the preview; the next click updates it instead of approving stale media.
        d.table.item(0, 1).setText("Edited line")
        assert not d._preview_current() and d.primary_button.text() == text("creation.update_video")
        d.primary_button.click()
        wait(d)
        assert d._task_error is None and not d.project.approved
        assert d._result.export_path != path and path.is_file()
        d.primary_button.click()
        wait(d)
        assert d._task_error is None and d.project.approved and list_jobs(tmp_path / "output")
        assert d.primary_button.text() == text("creation.watch")
    finally:
        d.reject()
        wait(d)


def test_partial_failure_resumes_saved_scenes_without_rewriting_script(tmp_path, qt_application):
    calls = []

    class Service:
        def restore_preview(self, p):
            return None

        def storyboard(self, p, report, cancel):
            calls.append("plan")
            p = replace(
                p,
                title="Saved",
                scenes=(CreativeScene(narration="Kept dialogue", image_prompt="A room"),),
            )
            CreationStore(tmp_path).save(p)
            raise WorkflowError("motion.not_installed")

        def generate_images(self, p, report, cancel):
            calls.append(("resume", p.scenes[0].id))
            return p

        def render(self, p, report, cancel, *, preview_only=False):
            assert preview_only and not p.approved
            return SimpleNamespace(info=SimpleNamespace(duration=1))

    d = CreationDialog(tmp_path, Speech(), text, service=Service())
    try:
        wait(d)
        d.tabs.setCurrentIndex(1)
        d.brief.setPlainText("Original idea")
        d.primary_button.click()
        wait(d)
        assert d._task_error.key == "motion.not_installed" and d.tabs.currentIndex() == 2
        identifier = d.project.scenes[0].id
        assert d.recovery_button.isHidden() is False
        d.primary_button.click()
        wait(d)
        assert d._task_error is None and d.project.scenes[0].id == identifier
        assert calls == ["plan", ("resume", identifier)]
    finally:
        d.reject()
        wait(d)


def test_cancel_closing_and_live_language_keep_widgets_and_entered_script(tmp_path, qt_application):
    ended = Event()

    class Service:
        def restore_preview(self, p):
            return None

        def storyboard(self, p, report, cancel):
            cancel.wait(10)
            ended.set()
            check_cancel(cancel)

    d = CreationDialog(tmp_path, Speech(), text, service=Service())
    wait(d)
    d.tabs.setCurrentIndex(1)
    d.brief.setPlainText("Keep these words")
    brief, table = d.brief, d.table
    d.text = lambda key, **kw: translate("en", key).format(**kw)
    d.retranslate()
    assert d.brief is brief and d.table is table and d.brief.toPlainText() == "Keep these words"
    assert d.tabs.currentIndex() == 1 and d.primary_button.text() == "Create video"
    d.primary_button.click()
    assert d.busy and not d.primary_button.isEnabled() and not d.project_button.isEnabled()
    d.reject()
    wait(d)
    assert ended.is_set() and d._pending_close
    assert CreationStore(tmp_path).load().brief == "Keep these words"
    assert SIMPLE_CREATION_TEXT["vi"].keys() == SIMPLE_CREATION_TEXT["en"].keys()


def test_opening_keeps_distinct_profile_and_episode_voice_for_preview_identity(
    tmp_path, qt_application
):
    original = CreativeProject(
        title="Saved video",
        brief="A story",
        audio=replace(CreativeProject().audio, gender="male"),
        scenes=(CreativeScene(narration="Saved speech"),),
    )
    CreationStore(tmp_path).save(original)
    seen = []

    class Service:
        def restore_preview(self, project):
            seen.append(project)
            return SimpleNamespace(info=SimpleNamespace(duration=1))

    dialog = CreationDialog(tmp_path, Speech(), text, service=Service())
    try:
        wait(dialog)
        assert seen == [original] and dialog.project == original
        assert dialog._preview_current() and dialog.tabs.currentIndex() == 2
    finally:
        dialog.reject()
        wait(dialog)
