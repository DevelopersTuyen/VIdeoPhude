"""Real gallery assets, mode routing, 3D runtime boundaries and export contracts."""

import json
import time
import wave
from dataclasses import asdict, replace
from threading import Event
from zipfile import ZipFile, ZipInfo

import av
import pytest
from PIL import Image, ImageChops
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from test_image_video import Speech

from video_ai_studio.domain.animation import ActorAction
from video_ai_studio.domain.creation import CreativeProject, CreativeScene, creative_project
from video_ai_studio.domain.creative_templates import ALL_TEMPLATES, ANIMATION_TEMPLATES
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.media.image_video import join_stills, render_still
from video_ai_studio.providers import blender_animation as blender
from video_ai_studio.providers.actor_animation import ASSETS, ActorAnimationRenderer
from video_ai_studio.services import creation
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.creation import CreationService
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import ANIMATED_TEMPLATE_TEXT, translate
from video_ai_studio.ui.template_gallery import MotionDemoDialog, TemplateGalleryDialog


def text(key, **kw):
    return translate("vi", key).format(**kw)


def wait(dialog):
    deadline = time.monotonic() + 15
    while dialog.busy and time.monotonic() < deadline:
        QApplication.instance().processEvents()
        time.sleep(0.01)
    assert not dialog.busy


@pytest.fixture
def project():
    return CreativeProject(
        title="Diễn hoạt",
        mode="animation3d",
        template="cartoon3d_garden",
        size=480,
        scenes=(
            CreativeScene(
                narration="Same speech", duration=1, actions=(ActorAction("pig", "eat"),)
            ),
            CreativeScene(
                narration="Same speech", duration=1, actions=(ActorAction("dog", "bbq"),)
            ),
        ),
    )


def test_all_animated_presets_have_real_distinct_motion_and_license_assets():
    assert len(ALL_TEMPLATES) == 30 and len(ANIMATION_TEMPLATES) == 6
    frames = set()
    for template in ANIMATION_TEMPLATES:
        with Image.open(ASSETS / (template.id + ".png")) as image:
            assert image.size == (320, 568)
        with Image.open(ASSETS / (template.id + ".gif")) as movie:
            assert movie.n_frames >= 20
            first = movie.convert("RGB")
            movie.seek(8)
            assert ImageChops.difference(first, movie.convert("RGB")).getbbox()
            frames.add(first.tobytes())
        for lang in ("vi", "en"):
            assert translate(lang, "template." + template.id)
            assert translate(lang, "template.description." + template.id)
    assert len(frames) == 6
    assert ANIMATED_TEMPLATE_TEXT["vi"].keys() == ANIMATED_TEMPLATE_TEXT["en"].keys()
    assert "GNU GENERAL PUBLIC LICENSE" in (ASSETS / "blender-worker-license.txt").read_text()
    assert "SPDX-License-Identifier: GPL-3.0-or-later" in blender.WORKER.read_text()


def test_3d_project_roundtrip_validation_and_data_only_requests(project, tmp_path):
    project.validate(complete=True)
    assert creative_project({"kind": "creative-v1", "project": asdict(project)}) == project
    renderer = blender.BlenderSceneRenderer(tmp_path, project)
    request = renderer.request(1, (i / 30 for i in range(30)))
    assert request["initial_food"] == 0 and len(request["times"]) == 30
    assert (request["width"], request["height"]) == (480, 854)
    assert "script" not in request and "code" not in request and "image" not in request
    assert (
        renderer.cache_key
        != blender.BlenderSceneRenderer(
            tmp_path, replace(project, template="cartoon3d_moon")
        ).cache_key
    )
    assert renderer.cache_key == blender.BlenderSceneRenderer(tmp_path, project.approve()).cache_key
    with pytest.raises(WorkflowError, match="animation.template_mode"):
        replace(project, mode="images").validate()
    with pytest.raises(WorkflowError, match="animation.portrait"):
        replace(project, aspect="16:9").validate()
    with pytest.raises(WorkflowError, match="animation.invalid"):
        renderer.request(-1, [0])


def test_2d_stages_change_scenery_and_scene_cache(project, tmp_path):
    variants = [
        ActorAnimationRenderer(tmp_path, replace(project, mode="animation2d", template=t.id))
        for t in ANIMATION_TEMPLATES
        if t.mode == "animation2d"
    ]
    assert len({json.dumps(r.cache_key, sort_keys=True) for r in variants}) == 3
    assert len({r.scene_html(0, 1, 480, 854) for r in variants}) == 3
    assert all("__SCENERY__" not in r.scene_html(0, 1, 480, 854) for r in variants)


@pytest.mark.parametrize("template", ANIMATION_TEMPLATES, ids=lambda t: t.id)
def test_ai_uses_selected_setting_and_mode(project, template, tmp_path):
    class AI:
        def prepare(self, cancel):
            pass

        def ask(self, instruction, data, schema, cancel):
            assert data["template_setting"] == template.stage
            assert (
                "3D ACTOR ANIMATION" if template.mode == "animation3d" else "2D ACTOR ANIMATION"
            ) in instruction
            return {
                "title": "Story",
                "caption": "Story",
                "hashtags": [],
                "scenes": [
                    {
                        "title": "Scene",
                        "narration": "Hello",
                        "visual": "Duck points",
                        "duration": 10,
                        "actors": {"duck": "point", "pig": None, "dog": None},
                    }
                    for _ in range(2)
                ],
            }

    service = CreationService(tmp_path, Speech(), lambda: None, ai=AI())
    result = service.generate(
        replace(
            project, mode=template.mode, template=template.id, brief="A funny story", scenes=()
        ),
        lambda _: None,
        Event(),
    )
    assert result.mode == template.mode and all(s.actions for s in result.scenes)


@pytest.mark.parametrize(
    "name",
    [
        "../outside",
        "/absolute",
        "blender-4.5.3-windows-x64/../../outside",
        "blender-4.5.3-windows-x64/C:/bad",
        "blender-4.5.3-windows-x64/a\\b",
        "blender-4.5.3-windows-x64/trailing./file",
        "wrong-root/a",
    ],
)
def test_3d_archive_rejects_unsafe_paths(tmp_path, name):
    archive = tmp_path / "bad.zip"
    with ZipFile(archive, "w") as z:
        entry = ZipInfo("placeholder")
        entry.filename = entry.orig_filename = name
        z.writestr(entry, "bad")
    with pytest.raises(WorkflowError, match="blender.integrity"):
        blender.extract(archive, tmp_path / "safe", Event())
    assert not (tmp_path / "outside").exists()


def test_3d_archive_safe_unicode_cancel_and_symlinks(tmp_path):
    archive = tmp_path / "safe.zip"
    with ZipFile(archive, "w") as z:
        z.writestr(blender.ARCHIVE_ROOT + "/Thư mục/tệp.txt", "okay")
    blender.extract(archive, tmp_path / "safe", Event())
    assert (tmp_path / "safe/Thư mục/tệp.txt").read_text() == "okay"
    stop = Event()
    stop.set()
    with pytest.raises(Cancelled):
        blender.extract(archive, tmp_path / "cancel", stop)
    with ZipFile(archive, "w") as z:
        entry = ZipInfo(blender.ARCHIVE_ROOT + "/link")
        entry.create_system = 3
        entry.external_attr = 0o120777 << 16
        z.writestr(entry, "outside")
    with pytest.raises(WorkflowError, match="blender.integrity"):
        blender.extract(archive, tmp_path / "links", Event())


def test_3d_install_offline_and_private_env(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "untrusted")
    monkeypatch.setenv("BLENDER_USER_SCRIPTS", "untrusted")
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    env = blender.private_env(tmp_path)
    assert not {"PYTHONPATH", "OPENAI_API_KEY"} & env.keys()
    assert env["BLENDER_USER_SCRIPTS"].startswith(str(tmp_path))
    monkeypatch.setattr(blender, "download_asset", lambda *_: pytest.fail("No offline download"))
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        blender.BlenderRuntime(tmp_path).install(lambda _: None, Event())


def test_3d_install_smoke_failure_keeps_previous_runtime(tmp_path, monkeypatch):
    runtime = blender.BlenderRuntime(tmp_path)
    runtime.directory.mkdir(parents=True)
    old = runtime.directory / "customer-sentinel.txt"
    old.write_text("preserve")
    archive = tmp_path / "test.zip"
    with ZipFile(archive, "w") as z:
        z.writestr(blender.ARCHIVE_ROOT + "/blender.exe", "verified")
    monkeypatch.setattr(blender, "download_asset", lambda *_: archive)
    monkeypatch.setattr(
        blender, "render_frames", lambda *_: (_ for _ in ()).throw(WorkflowError("blender.output"))
    )
    with pytest.raises(WorkflowError, match="blender.output"):
        runtime.install(lambda _: None, Event())
    assert old.read_text() == "preserve" and not runtime.installed()
    monkeypatch.setattr(blender, "render_frames", lambda *_: [])
    assert runtime.install(lambda _: None, Event())
    runtime.prepare(Event())
    (runtime.directory / "blender.exe").write_text("changed")
    with pytest.raises(WorkflowError, match="blender.integrity"):
        runtime.prepare(Event())


def test_3d_service_routes_rendering_and_reuses_approved_preview(project, tmp_path, monkeypatch):
    calls = []

    class Renderer:
        def __init__(self, root, project):
            self.cache_key = {"fixture": "3d-routing"}

        def render(self, image, audio, frames, output, cancel, report=None, *, scene_index=0):
            calls.append(scene_index)
            render_still(image, audio, frames, output, cancel, report)

    monkeypatch.setattr(creation, "BlenderSceneRenderer", Renderer)
    monkeypatch.setattr(creation.BlenderRuntime, "prepare", lambda *_: None)
    monkeypatch.setattr(
        creation.LumReelsRuntime, "prepare", lambda *_: pytest.fail("3D uses Blender")
    )
    service = CreationService(tmp_path, Speech(), lambda: None)
    result = service.render(project, lambda _: None, Event(), preview_only=True)
    assert calls == [0, 1] and abs(result.info.duration - 2) < 0.1
    assert service.load_preview(project.approve()).export_path == result.export_path
    service.render(project.approve(), lambda _: None, Event())
    assert calls == [0, 1]


def test_join_aac_scenes_keeps_zero_video_origin_and_exact_caption_frames(tmp_path):
    image, audio = tmp_path / "frame.png", tmp_path / "speech.wav"
    Image.new("RGB", (160, 284), "orange").save(image)
    with wave.open(str(audio), "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(24000)
        sound.writeframes(bytes(24000 * 2))
    for name in ("one.mp4", "two.mp4"):
        render_still(image, audio, 30, tmp_path / name, Event())
    joined = tmp_path / "joined.mp4"
    join_stills(tmp_path, [("one.mp4", 30), ("two.mp4", 30)], joined, Event())
    with av.open(str(joined)) as media:
        assert media.streams.video[0].start_time == 0
        assert sum(1 for _ in media.decode(video=0)) == 60
    from video_ai_studio.domain.workflow import Segment
    from video_ai_studio.media.subtitles import burn_subtitles

    captioned = tmp_path / "captioned.mp4"
    burn_subtitles(joined, [Segment(1, 0, 2, "Test", "Test")], captioned, Event(), fps=30)
    with av.open(str(captioned)) as media:
        assert sum(1 for _ in media.decode(video=0)) == 60


@pytest.mark.parametrize("identifier", ["cartoon2d_classroom", "cartoon3d_moon", "product_offer"])
def test_selecting_gallery_changes_mode_and_preserves_dialogue(
    project, identifier, tmp_path, qt_application, monkeypatch
):
    CreationStore(tmp_path).save(project)
    language = ["vi"]

    def localized(key, **kw):
        return translate(language[0], key).format(**kw)

    def select(gallery):
        wait(gallery)
        assert gallery._task_error is None
        index = next(i for i, t in enumerate(ALL_TEMPLATES) if t.id == identifier)
        gallery.list.setCurrentRow(index)
        gallery._use()

    monkeypatch.setattr(TemplateGalleryDialog, "exec", select)
    dialog = CreationDialog(tmp_path, Speech(), localized)
    try:
        wait(dialog)
        dialog._templates()
        assert not dialog._task_error and dialog.project.template == identifier
        expected = next(t.mode for t in ALL_TEMPLATES if t.id == identifier)
        assert dialog.mode.currentData() == expected
        assert dialog.template_button.isHidden() is False
        assert dialog.table.isColumnHidden(3) == (expected != "images")
        assert dialog.project.scenes[0].narration == project.scenes[0].narration
        language[0] = "en"
        dialog.retranslate()
        assert dialog.mode.currentData() == expected
        if expected == "animation3d":
            assert "3D" in dialog.animation_install.text() and dialog.project.size == 480
        dialog._new()
        assert dialog.project.mode == expected and dialog.project.size == 480
    finally:
        dialog.reject()
        wait(dialog)


def test_animation_category_and_movie_playback_localization(project, tmp_path, qt_application):
    gallery = TemplateGalleryDialog(tmp_path, project, text)
    try:
        wait(gallery)
        gallery.category.setCurrentIndex(gallery.category.findData("animation3d"))
        visible = [
            gallery.list.item(i)
            for i in range(gallery.list.count())
            if not gallery.list.item(i).isHidden()
        ]
        assert len(visible) == 3 and gallery.motion_demo.isEnabled()
        assert all("3d" in i.data(Qt.ItemDataRole.UserRole) for i in visible)
        demo = MotionDemoDialog(ANIMATION_TEMPLATES[3], text, gallery)
        demo.show()
        QApplication.instance().processEvents()
        assert demo.movie.isValid() and demo.movie.state() == demo.movie.MovieState.Running
        demo.text = lambda key: translate("en", key)
        demo.retranslate()
        assert demo.windowTitle() == "Preview motion"
        demo.reject()
        assert demo.movie.state() == demo.movie.MovieState.NotRunning
    finally:
        gallery.reject()
        wait(gallery)
