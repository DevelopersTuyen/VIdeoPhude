"""Image/narration synchronization, local OCR contract, durable work and Qt review."""

import json
from dataclasses import asdict, replace
from pathlib import Path
from threading import Event

import httpx
import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from test_caption_music import frame_at
from test_narration import pcm, power, tone
from test_workflow_ui import wait_for
from test_workflow_ui import window as window

from video_ai_studio.domain.image_video import (
    ImageRect,
    ImageScene,
    ImageVideoProject,
    image_project,
)
from video_ai_studio.domain.workflow import AudioOptions, Cancelled, WorkflowError
from video_ai_studio.media.image_video import load_image
from video_ai_studio.media.probe import media_duration
from video_ai_studio.providers.image_reader import OllamaImageReader
from video_ai_studio.providers.speech import write_pcm
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.image_video import ImageVideoService
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import load_job
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.image_video_dialog import ImageVideoDialog


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


class Speech:
    def __init__(self):
        self.calls = []

    def voice(self, language, options, cancel):
        return f"fixture-{language}-{options.gender}"

    def synthesize(self, text, language, options, output, cancel, report=None):
        self.calls.append(text)
        write_pcm(output, tone(0.61 if text == "First" else 1.07, 700 if text == "First" else 1200))
        return self.voice(language, options, cancel)


@pytest.fixture
def project(tmp_path):
    paths = []
    for index, color in enumerate(("blue", "lime", "red", "yellow")):
        path = tmp_path / f"Ảnh {index} 'mẫu'.png"
        Image.new("RGB", (100, 100), color).save(path)
        paths.append(str(path))
    return ImageVideoProject(
        title="Ảnh thử",
        background=paths[0],
        base=paths[1],
        base_rect=ImageRect(0, 0, 25, 25),
        scene_rect=ImageRect(25, 25, 50, 50),
        scenes=(ImageScene(paths[2], "First", "First"), ImageScene(paths[3], "Second", "Second")),
        aspect="1:1",
        size=480,
        language="en",
        model="fixture:vision",
        gap=0.2,
        audio=AudioOptions(engine="windows", generate_voice=True),
    )


@pytest.mark.parametrize(
    "change",
    [
        {"gap": float("nan")},
        {"gap": -1},
        {"size": 360},
        {"language": "xx"},
        {"base_rect": ImageRect(95, 0, 20, 20)},
        {"scenes": ()},
    ],
)
def test_invalid_export_is_rejected(project, change):
    with pytest.raises(WorkflowError):
        replace(project, **change).validate(export=True)


def test_project_roundtrip_keeps_original_spoken_and_layout(project):
    data = json.loads(json.dumps({"version": 1, "project": asdict(project)}))
    assert image_project(data) == project
    with pytest.raises(WorkflowError, match="voice.consent_required"):
        replace(project, audio=AudioOptions(generate_voice=True)).validate(export=True)


class Reader:
    def __init__(self):
        self.calls = []

    def prepare(self, cancel):
        pass

    def read(self, image, cancel):
        self.calls.append(image)
        return "Original text"


class Translator:
    def prepare(self, settings, cancel):
        pass

    def translate(self, cues, target, settings, report, cancel):
        return [replace(cue, text="Bản dịch") for cue in cues]


def test_original_and_translation_are_separate_reviewable_and_ocr_is_cached(project, tmp_path):
    reader = Reader()
    service = ImageVideoService(
        tmp_path, Speech(), lambda: None, reader=reader, translator=Translator()
    )
    original = service.prepare_text(project, (0,), lambda _: None, Event())
    assert original.scenes[0].original == original.scenes[0].text == "Original text"
    translated = service.prepare_text(
        replace(original, translate=True, language="vi"), (0,), lambda _: None, Event()
    )
    assert len(reader.calls) == 1
    assert (
        translated.scenes[0].original == "Original text" and translated.scenes[0].text == "Bản dịch"
    )
    manual = service.prepare_text(
        replace(translated, translate=False), (0,), lambda _: None, Event(), ocr=False
    )
    assert manual.scenes[0].text == "Original text" and len(reader.calls) == 1


def test_ollama_image_request_is_local_contains_pixels_and_checks_vision(
    project, tmp_path, monkeypatch
):
    from video_ai_studio.providers import content_ai

    requests = []

    def handle(request):
        requests.append(request)
        if request.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion", "vision"]})
        return httpx.Response(
            200, json={"message": {"content": json.dumps({"text": "Visible text"})}}
        )

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs),
    )
    monkeypatch.setattr(content_ai, "local_models", lambda *a, **k: [project.model])
    settings = replace(load_settings(tmp_path), ollama_model=project.model)
    reader = OllamaImageReader(settings)
    network_policy().set_mode("offline")
    reader.prepare(Event())
    assert reader.read(Path(project.scenes[0].image), Event()) == "Visible text"
    payload = json.loads(requests[-1].content)
    assert payload["messages"][1]["images"][0] and requests[-1].url.host == "127.0.0.1"
    remote = OllamaImageReader(replace(settings, ollama_url="https://example.com"))
    with pytest.raises(WorkflowError, match="error.ollama"):
        remote.prepare(Event())


def test_nonvision_model_is_rejected_without_sending_images(project, tmp_path, monkeypatch):
    from video_ai_studio.providers import content_ai

    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"capabilities": ["completion"]})

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs),
    )
    monkeypatch.setattr(content_ai, "local_models", lambda *a, **k: [project.model])
    reader = OllamaImageReader(replace(load_settings(tmp_path), ollama_model=project.model))
    with pytest.raises(WorkflowError, match="image_video.no_vision"):
        reader.prepare(Event())
    assert len(requests) == 1 and requests[0].url.path == "/api/show"


def test_export_matches_actual_speech_and_hides_only_the_narrated_image(project, tmp_path):
    speech, events = Speech(), []
    service = ImageVideoService(tmp_path, speech, lambda: None)
    before = [file_digest(Path(s.image)) for s in project.scenes]
    result = service.export(project, tmp_path / "output" / "images", events.append, Event())
    schedule = json.loads((result.video_path.parent / "schedule.json").read_text(encoding="utf8"))
    assert schedule[0]["speech_end"] == pytest.approx(0.61)
    assert schedule[0]["end"] == pytest.approx(19 / 30)
    assert schedule[1]["start"] == pytest.approx(25 / 30)
    assert media_duration(result.export_path) == pytest.approx(58 / 30, abs=0.06)
    for frame_index, color in ((5, "red"), (21, "blue"), (35, "yellow")):
        frame = frame_at(result.video_path, frame_index)
        center, base, bg = frame[240, 240], frame[60, 60], frame[450, 450]
        assert base[1] > 200 and base[0] < 40 and base[2] < 40
        assert bg[2] > 200 and bg[0] < 40
        if color == "red":
            assert center[0] > 200 and center[1] < 40
        elif color == "blue":
            assert center[2] > 200 and center[0] < 40
        else:
            assert center[0] > 200 and center[1] > 200 and center[2] < 40
    samples = pcm(result.video_path)
    assert power(samples[2400:10000], 700) > power(samples[2400:10000], 1200) * 10
    assert np.max(abs(samples[17000:18500])) < 300
    assert power(samples[26000:35000], 1200) > power(samples[26000:35000], 700) * 10
    assert before == [file_digest(Path(s.image)) for s in project.scenes]
    restored = load_job(result.output_dir)
    assert restored.segments == result.segments and restored.export_path == result.export_path
    assert events[-1].percent == 100 and speech.calls == ["First", "Second"]
    snapshot = image_project(
        json.loads((result.video_path.parent / "project.json").read_text(encoding="utf8"))
    )
    assert not Path(snapshot.scenes[0].image).is_absolute()


def test_cancel_resume_keeps_voice_and_completed_scene_and_reexport_preserves_old_video(
    project, tmp_path, monkeypatch
):
    import video_ai_studio.services.image_video as module

    speech, cancel, cuts = Speech(), Event(), []
    service = ImageVideoService(tmp_path, speech, lambda: None)
    original = module.render_still

    def render(*args, **kwargs):
        cuts.append(args[3].name)
        original(*args, **kwargs)
        if len(cuts) == 1:
            cancel.set()

    monkeypatch.setattr(module, "render_still", render)
    directory = tmp_path / "output" / "images"
    with pytest.raises(Cancelled):
        service.export(project, directory, lambda _: None, cancel)
    assert not (directory / "job.json").exists()
    cancel.clear()
    result = service.export(project, directory, lambda _: None, cancel)
    assert cuts.count("scene-000.mp4") == 1 and speech.calls == ["First", "Second"]
    before = file_digest(result.video_path)
    changed = service.export(
        replace(project, scene_rect=ImageRect(30, 30, 50, 50)), directory, lambda _: None, Event()
    )
    assert changed.video_path != result.video_path and file_digest(result.video_path) == before
    assert speech.calls == ["First", "Second"]


def test_invalid_image_is_useful_error_and_no_voice_is_sent(tmp_path):
    path = tmp_path / "bad.png"
    path.write_bytes(b"not an image")
    with pytest.raises(WorkflowError, match="image_video.image_failed"):
        load_image(path)


def test_refuses_foreign_output_and_license_before_voice(project, tmp_path):
    speech = Speech()
    directory = tmp_path / "foreign"
    directory.mkdir()
    (directory / "important.txt").write_text("Keep", encoding="utf8")
    service = ImageVideoService(tmp_path, speech, lambda: None)
    with pytest.raises(WorkflowError, match="image_video.output_invalid"):
        service.export(project, directory, lambda _: None, Event())
    assert (directory / "important.txt").read_text(encoding="utf8") == "Keep"
    assert not speech.calls

    def deny():
        raise WorkflowError("license.required")

    service.authorize = deny
    with pytest.raises(WorkflowError, match="license.required"):
        service.export(project, tmp_path / "denied", lambda _: None, Event())
    assert not (tmp_path / "denied").exists()


def test_corrupt_speech_cache_is_regenerated_and_voice_change_has_its_own_cache(project, tmp_path):
    speech = Speech()
    service = ImageVideoService(tmp_path, speech, lambda: None)
    directory = tmp_path / "images"
    result = service.export(project, directory, lambda _: None, Event())
    old_hash = file_digest(result.video_path)
    for cached in (tmp_path / "cache/image-speech").glob("*.wav"):
        cached.write_bytes(b"broken wave")
    service.export(project, directory, lambda _: None, Event())
    assert len(speech.calls) == 4 and file_digest(result.video_path) == old_hash
    service.export(
        replace(project, audio=replace(project.audio, gender="male")),
        directory,
        lambda _: None,
        Event(),
    )
    assert len(speech.calls) == 6


def test_ui_review_reorder_language_draft_drag_and_offline_gates(app, project, tmp_path):
    language = ["vi"]
    dialog = ImageVideoDialog(
        tmp_path,
        Speech(),
        lambda key, **p: translate(language[0], key).format(**p),
        authorize=lambda: None,
    )
    dialog._project = project
    dialog._populate()
    dialog.show()
    try:
        wait_for(app, lambda: not dialog.busy)
        dialog.scenes.setCurrentRow(1)
        wait_for(app, lambda: not dialog.busy)
        dialog.spoken.setPlainText("Updated speech")
        dialog._reorder(-1)
        wait_for(app, lambda: not dialog.busy)
        assert dialog._project.scenes[0].text == "Updated speech"
        dialog.layer.setCurrentIndex(dialog.layer.findData("scene"))
        dialog._move_rect(ImageRect(30, 35, 50, 50))
        assert dialog._project.scene_rect.y == 35
        preview = dialog.canvas
        width, height, scale, origin = preview.placement()
        grab = origin + QPointF(width * 0.55, height * 0.6) * scale
        drop = grab + QPointF(width * 0.1, height * 0.1) * scale
        for kind, point, button, buttons in (
            (
                QMouseEvent.Type.MouseButtonPress,
                grab,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
            ),
            (QMouseEvent.Type.MouseMove, drop, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton),
            (
                QMouseEvent.Type.MouseButtonRelease,
                drop,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.NoButton,
            ),
        ):
            QApplication.sendEvent(
                preview,
                QMouseEvent(
                    kind,
                    point,
                    QPointF(preview.mapToGlobal(point.toPoint())),
                    button,
                    buttons,
                    Qt.KeyboardModifier.NoModifier,
                ),
            )
        assert dialog._project.scene_rect.x == 40 and dialog._project.scene_rect.y == 45
        table, editor, canvas = dialog.scenes, dialog.spoken, dialog.canvas
        language[0] = "en"
        dialog.retranslate()
        assert dialog.scenes is table and dialog.spoken is editor and dialog.canvas is canvas
        assert dialog.read_one.text() == "Extract selected text"
        network_policy().set_mode("offline")
        dialog.engine.setCurrentIndex(dialog.engine.findData("edge"))
        dialog.refresh()
        assert not dialog.export_button.isEnabled() and not dialog.listen.isEnabled()
        assert dialog.read_one.isEnabled()
        dialog.engine.setCurrentIndex(dialog.engine.findData("windows"))
        assert dialog.export_button.isEnabled()
        dialog._save_draft()
        data = json.loads(dialog._draft.read_text(encoding="utf8"))
        assert image_project(data).scenes[0].text == "Updated speech"
        assert image_project(data).scene_rect.y == 45
        dialog._new_project()
        assert not dialog._project.scenes and dialog.scenes.count() == 0
        assert not dialog.canvas.scene
        assert list((tmp_path / "cache/image-project-drafts").glob("*.json"))
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.busy)
        dialog.deleteLater()
        app.processEvents()


def test_dialog_close_cancels_worker_saves_project_and_waits_before_deletion(
    app, project, tmp_path
):
    from video_ai_studio.domain.workflow import check_cancel

    dialog = ImageVideoDialog(
        tmp_path,
        Speech(),
        lambda key, **p: translate("vi", key).format(**p),
        authorize=lambda: None,
    )
    dialog._project = project
    dialog._populate()
    dialog.show()
    started = Event()

    def task(report, cancel):
        started.set()
        cancel.wait(10)
        check_cancel(cancel)

    try:
        wait_for(app, lambda: not dialog.busy)
        dialog.run_task(task, lambda _: None)
        wait_for(app, started.is_set)
        dialog.reject()
        assert dialog._pending_close
        wait_for(app, lambda: not dialog.busy)
        assert dialog.player.source().isEmpty()
        assert (
            image_project(json.loads(dialog._draft.read_text(encoding="utf8"))).scenes
            == project.scenes
        )
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.busy)
        dialog.deleteLater()
        app.processEvents()


def test_main_button_works_while_other_job_is_busy_and_dialog_retranslates(
    app, window, monkeypatch
):
    from PySide6.QtCore import QTimer

    dialogs = []

    def factory(*args, **kwargs):
        dialog = ImageVideoDialog(*args, **kwargs)
        dialogs.append(dialog)

        def close():
            spoken = dialog.spoken
            window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
            assert dialog.read_one.text() == "Extract selected text"
            assert dialog.spoken is spoken
            dialog.reject()

        QTimer.singleShot(0, close)
        return dialog

    monkeypatch.setattr("video_ai_studio.ui.main_window.ImageVideoDialog", factory)
    window._busy = True
    window._refresh_controls()
    assert window.image_video_button.isEnabled()
    window.image_video_button.click()
    window._open_image_video()
    wait_for(app, lambda: window._image_video_dialog is None)
    assert len(dialogs) == 1 and window._image_video_dialog is None
    window._busy = False


def test_main_close_waits_for_image_worker_and_saves_draft(app, window, project):
    from video_ai_studio.domain.workflow import check_cancel

    window._open_image_video()
    dialog = window._image_video_dialog
    assert not dialog.isModal()
    wait_for(app, lambda: not dialog.busy)
    dialog._project = project
    dialog._populate()
    wait_for(app, lambda: not dialog.busy)
    started, cancelled = Event(), Event()

    def task(report, cancel):
        started.set()
        if cancel.wait(10):
            cancelled.set()
        check_cancel(cancel)

    dialog.run_task(task, lambda _: None)
    wait_for(app, started.is_set)
    assert window.settings_button.isEnabled()
    window.close()
    wait_for(app, lambda: window._image_video_dialog is None and not window._tasks)
    assert cancelled.is_set() and dialog._draft.is_file()


def test_small_window_keeps_export_controls_visible_and_scrolls_content(app, project, tmp_path):
    dialog = ImageVideoDialog(
        tmp_path,
        Speech(),
        lambda key, **p: translate("en", key).format(**p),
        authorize=lambda: None,
    )
    dialog._project = project
    dialog._populate()
    dialog.show()
    try:
        wait_for(app, lambda: not dialog.busy)
        dialog.resize(800, 600)
        app.processEvents()
        assert dialog.height() <= 600
        assert dialog.editor_scroll.verticalScrollBar().maximum() > 0
        assert (
            dialog.export_button.mapTo(dialog, dialog.export_button.rect().bottomRight()).y()
            < dialog.height()
        )
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.busy)
        dialog.deleteLater()
        app.processEvents()
