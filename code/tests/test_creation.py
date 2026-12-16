"""Real local media, approval gates, scene reuse and desktop creative workflow."""

import copy
import time
from dataclasses import asdict, replace
from threading import Event, get_ident

import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication
from test_image_video import Speech
from test_workflow_ui import window as window

from video_ai_studio.domain.content import VideoReference
from video_ai_studio.domain.creation import (
    ChannelProfile,
    CreativeProject,
    CreativeScene,
    creative_project,
    source_reference,
)
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.media.probe import media_duration
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.creation import CreationService
from video_ai_studio.services.publishing import suggest_draft
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.jobs import list_jobs, load_job
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import CREATION_TEXT, translate


@pytest.fixture
def app(qt_application):
    return QApplication.instance()


@pytest.fixture
def project(tmp_path):
    image = tmp_path / "Sản phẩm 'mẫu'.png"
    Image.new("RGB", (320, 180), "#4080c0").save(image)
    return CreativeProject(
        title="Góc làm việc",
        brief="Giới thiệu góc làm việc",
        facts="Bàn rộng 100 cm",
        caption="Một góc nhỏ sáng hơn",
        hashtags="#decor #ban",
        size=480,
        aspect="1:1",
        scenes=(
            CreativeScene(
                title="Mở đầu", narration="First", visual="Góc làm việc", image=str(image)
            ),
            CreativeScene(title="Sắp xếp", narration="Second", visual="Giữ bàn gọn"),
        ),
    ).approve()


def test_project_roundtrip_approval_changes_and_profile(project, tmp_path):
    assert creative_project({"kind": "creative-v1", "project": asdict(project)}) == project
    changed = replace(
        project, scenes=(replace(project.scenes[0], narration="Changed"), *project.scenes[1:])
    )
    assert not changed.approved and changed.approve().approved
    assert replace(project, profile=ChannelProfile(name="Channel", color="#ff0044")).approved
    store = CreationStore(tmp_path)
    store.save(project)
    store.save(changed)
    assert store.load() == changed
    assert (
        store.project_dir(project) / "approved" / (project.approved_hash[:24] + ".json")
    ).is_file()
    store.save_profile(ChannelProfile(name="Shop", color="#000000"))
    store.save_profile(ChannelProfile(name=" shop ", color="#ffffff"))
    assert len(store.profiles()) == 1 and store.profiles()[0].color == "#ffffff"
    with pytest.raises(WorkflowError):
        store.load("../../config")


@pytest.mark.parametrize(
    "change",
    [
        {"id": "../outside"},
        {"profile": ChannelProfile(color="red")},
        {"scenes": tuple(CreativeScene() for _ in range(21))},
        {"source": {"url": "https://example.com/secret", "platform": "youtube"}},
        {"facts": "x" * 6001},
        {"seconds": True},
        {"language": []},
    ],
)
def test_invalid_input_rejected(project, change):
    with pytest.raises(WorkflowError):
        replace(project, **change).validate()


def test_generation_uses_metadata_only_and_never_model_image_paths(project, tmp_path):
    data = {
        "title": "Góc làm việc",
        "caption": "Caption",
        "hashtags": ["#decor"],
        "scenes": [
            {"title": "Mở", "narration": "Nội dung mới", "visual": "Một góc nhỏ"},
            {"title": "Kết", "narration": "Xem thêm", "visual": "Gọn gàng"},
        ],
    }

    class AI:
        def prepare(self, cancel):
            pass

        def ask(self, instruction, received, schema, cancel):
            assert received["verified_facts"] == project.facts
            assert "not a watched video" in instruction
            assert "image" not in schema["properties"]["scenes"]["items"]["properties"]
            return copy.deepcopy(data)

    service = CreationService(tmp_path, Speech(), lambda: None, ai=AI())
    generated = service.generate(project, lambda _: None, Event())
    assert not generated.approved and generated.facts == project.facts
    assert generated.scenes[0].image == project.scenes[0].image
    assert generated.scenes[1].image == project.scenes[0].image
    data["scenes"][0]["narration"] = "x" * 701
    with pytest.raises(WorkflowError, match="content.invalid_ai"):
        service.generate(project, lambda _: None, Event())
    assert project.scenes[0].narration == "First"


def test_actual_video_preview_final_bundle_and_reuse(project, tmp_path, monkeypatch):
    from video_ai_studio.services import image_video

    speech, rendered = Speech(), []
    original = image_video.render_still

    def render(*args, **kwargs):
        rendered.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(image_video, "render_still", render)
    service = CreationService(tmp_path, speech, lambda: None)
    events = []
    with pytest.raises(WorkflowError, match="creation.approval_required"):
        service.render(replace(project, approved_hash=""), events.append, Event())
    assert not speech.calls
    preview = service.render(project, events.append, Event())
    assert 1 < media_duration(preview.export_path) < 3
    assert preview.export_path.is_file() and preview.subtitle_path.is_file()
    assert (preview.export_path.parent / "cover.png").is_file()
    assert not list_jobs(preview.output_dir.parent)
    assert not (preview.output_dir / "job.json").exists()
    assert len(speech.calls) == 2 and len(rendered) == 2
    again = service.render(project, events.append, Event())
    assert again.export_path == preview.export_path and len(rendered) == 2
    result = service.finalize(project, events.append, Event())
    assert result.options.embed_subtitles and result.options.subtitle_style == "overlay"
    assert not result.options.audio.generate_voice
    assert load_job(result.output_dir).export_path == result.export_path
    assert suggest_draft(result, "youtube").caption == project.caption
    assert (result.export_path.parent / "final-approval.json").exists()
    changed = replace(
        project,
        scenes=(
            project.scenes[0],
            replace(project.scenes[1], narration="New speech", visual="New on-screen text"),
        ),
    ).approve()
    with pytest.raises(WorkflowError, match="creation.preview_stale"):
        service.finalize(changed, events.append, Event())
    service.render(changed, events.append, Event())
    assert len(speech.calls) == 3 and len(rendered) == 3
    assert (
        load_job(result.output_dir).export_path == result.export_path
    )  # Prior approved revision survives.


def test_cancel_after_scenes_reuses_finished_work(project, tmp_path):
    service = CreationService(tmp_path, Speech(), lambda: None)
    cancel = Event()

    def progress(event):
        if event.percent is not None and event.percent >= 80:
            cancel.set()

    with pytest.raises(Cancelled):
        service.render(project, progress, cancel)
    assert len(service.speech.calls) == 2
    result = service.render(project, lambda _: None, Event())
    assert result.export_path.is_file() and len(service.speech.calls) == 2
    Image.new("RGB", (100, 100), "yellow").save(project.scenes[0].image)
    with pytest.raises(WorkflowError, match="creation.preview_stale"):
        service.finalize(project, lambda _: None, Event())


def wait(app, dialog):
    end = time.monotonic() + 5
    while dialog.busy and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert not dialog.busy


def test_ui_manual_edit_approval_draft_language_and_worker(tmp_path):
    app = QApplication.instance()
    calls = []
    main = get_ident()

    class Service:
        def restore_preview(self, project):
            calls.append(get_ident())
            return None

        def generate(self, project, report, cancel):
            calls.append(get_ident())
            return replace(project, title="Draft", scenes=(CreativeScene(narration="Hello"),))

    dialog = CreationDialog(
        tmp_path, Speech(), lambda key, **kw: translate("vi", key).format(**kw), service=Service()
    )
    try:
        wait(app, dialog)
        assert not dialog._task_error
        dialog.brief.setPlainText("My idea")
        dialog.manual_box.setChecked(True)
        dialog.generate_button.click()
        wait(app, dialog)
        assert all(thread != main for thread in calls)
        assert dialog.table.rowCount() == 1 and not dialog.render_button.isEnabled()
        dialog.approved.setChecked(True)
        assert dialog.project.approved and dialog.render_button.isEnabled()
        table = dialog.table
        dialog.text = lambda key, **kw: translate("en", key).format(**kw)
        dialog.retranslate()
        assert dialog.table is table and dialog.project.approved
        dialog.table.item(0, 1).setText("Edited speech")
        assert not dialog.approved.isChecked() and not dialog.render_button.isEnabled()
        dialog._save()
        assert CreationStore(tmp_path).load().scenes[0].narration == "Edited speech"
        assert set(CREATION_TEXT["vi"]) == set(CREATION_TEXT["en"])
    finally:
        dialog.reject()


def test_discovery_source_is_preserved_without_claiming_video_was_watched():
    item = VideoReference(
        "youtube", "https://www.youtube.com/watch?v=abcdefghijk", "Title", snippet="Summary"
    )
    project = CreativeProject(source=source_reference(item))
    project.validate()
    assert project.source["url"] == item.url and project.source["snippet"] == "Summary"


def test_music_retry_and_new_metadata_keep_approved_files_immutable(project, tmp_path, monkeypatch):
    from test_narration import tone

    from video_ai_studio.providers.speech import write_pcm
    from video_ai_studio.services import creation

    music = tmp_path / "nhạc thử.wav"
    write_pcm(music, tone(0.4, 330))
    project = replace(project, audio=replace(project.audio, music_path=str(music)))
    original, original_burn = creation.export_audio, creation.burn_subtitles
    attempts, burns = [], []

    def mix(*args, **kw):
        attempts.append(1)
        if len(attempts) == 1:
            raise WorkflowError("music.invalid")
        return original(*args, **kw)

    def burn(*args, **kw):
        burns.append(1)
        return original_burn(*args, **kw)

    monkeypatch.setattr(creation, "export_audio", mix)
    monkeypatch.setattr(creation, "burn_subtitles", burn)
    speech = Speech()
    service = CreationService(tmp_path, speech, lambda: None)
    with pytest.raises(WorkflowError):
        service.render(project, lambda _: None, Event())
    first = service.render(project, lambda _: None, Event())
    assert len(burns) == 1 and len(speech.calls) == 2
    service.finalize(project, lambda _: None, Event())
    old_sha = file_digest(first.export_path)
    old_creation = (first.export_path.parent / "creation.json").read_bytes()
    changed = replace(project, caption="A new post caption").approve()
    second = service.render(changed, lambda _: None, Event())
    assert second.export_path.parent != first.export_path.parent
    assert file_digest(first.export_path) == old_sha
    assert (first.export_path.parent / "creation.json").read_bytes() == old_creation
    assert len(burns) == 1 and len(speech.calls) == 2


def test_main_creation_entry_and_close_wait_for_worker(window):
    app = QApplication.instance()
    window._open_creation()
    dialog = window._creation_dialog
    wait(app, dialog)
    assert not dialog.isModal() and window.creation_button.isEnabled()
    ended = Event()

    def task(report, cancel):
        cancel.wait(5)
        ended.set()
        from video_ai_studio.domain.workflow import check_cancel

        check_cancel(cancel)

    dialog.run_task(task, lambda _: None)
    window.close()
    until = time.monotonic() + 5
    while window._creation_dialog is not None and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    assert ended.is_set() and window._creation_dialog is None


def test_profile_saves_voice_and_language(project, tmp_path):
    store = CreationStore(tmp_path)
    profile = ChannelProfile(
        name="My channel", language="en", audio=replace(project.audio, gender="male")
    )
    store.save_profile(profile)
    assert store.profiles() == [profile]


def test_discovery_action_opens_creation_with_original_source(window, monkeypatch):
    from PySide6.QtCore import QTimer

    from video_ai_studio.domain.content import ResearchQuery, ResearchResults
    from video_ai_studio.ui.research_dialog import ResearchDialog

    item = VideoReference(
        "youtube", "https://www.youtube.com/watch?v=abcdefghijk", "My chosen idea"
    )

    def factory(*args, **kwargs):
        dialog = ResearchDialog(*args, **kwargs)

        def choose():
            dialog._searched(ResearchResults(ResearchQuery("idea", ("youtube",)), [item]))
            dialog._create_content()

        QTimer.singleShot(0, choose)
        return dialog

    monkeypatch.setattr("video_ai_studio.ui.main_window.ResearchDialog", factory)
    window._open_research()
    created = window._creation_dialog
    wait(QApplication.instance(), created)
    assert created.project.source["url"] == item.url
    assert created.project.brief == item.title
    assert window._research_dialog is None
    created.reject()
