"""Automatic images, distinct templates, durable progress and real timed video output."""

import time
from dataclasses import asdict, replace
from threading import Event

import av
import pytest
from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication
from test_image_video import Speech

from video_ai_studio.domain.creation import (
    ChannelProfile,
    CreativeProject,
    CreativeScene,
    creative_project,
)
from video_ai_studio.domain.creative_templates import ALL_TEMPLATES, TEMPLATES
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.media.story_cards import render_card
from video_ai_studio.providers import local_images
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.creation import CreationService
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.jobs import list_jobs, load_job
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import ART_TEXT, translate
from video_ai_studio.ui.template_gallery import TemplateGalleryDialog


class Images:
    fingerprint = {"model": "fixture", "version": 1}

    def __init__(self):
        self.calls = []

    def prepare(self, cancel):
        pass

    def generate(self, prompt, output, width, height, seed, report, cancel):
        self.calls.append((prompt, seed))
        image = Image.new("RGB", (width, height), "#16a085")
        ImageDraw.Draw(image).rectangle(
            (width // 4, height // 5, width * 3 // 4, height * 4 // 5), fill="orange"
        )
        image.save(output)
        image.close()


@pytest.fixture
def project():
    return CreativeProject(
        title="Mẫu video",
        template="cinematic",
        size=480,
        profile=ChannelProfile(motion="template"),
        scenes=(
            CreativeScene(
                title="Cảnh đầu",
                narration="First line.",
                visual="Một góc nhỏ",
                image_prompt="a cozy room with a desk",
                duration=1,
            ),
            CreativeScene(
                title="Cảnh sau",
                narration="Second line.",
                visual="Nhiều ánh sáng",
                image_prompt="a comfortable chair near a window",
                duration=1,
            ),
        ),
    )


def test_auto_images_no_supplied_photos_cache_regenerate_one_and_real_video(project, tmp_path):
    images = Images()
    service = CreationService(tmp_path, Speech(), lambda: None, image_generator=images)
    generated = service.generate_images(project, lambda _: None, Event())
    assert len(images.calls) == 2 and all(s.image_origin == "generated" for s in generated.scenes)
    assert all(s.image_fingerprint for s in generated.scenes)
    again = service.generate_images(generated, lambda _: None, Event())
    assert len(images.calls) == 2
    regenerated = service.generate_images(again, lambda _: None, Event(), indices=[1], force=True)
    assert len(images.calls) == 3 and regenerated.scenes[0].image == again.scenes[0].image
    assert regenerated.scenes[1].image != again.scenes[1].image
    assert all(__import__("pathlib").Path(s.image).is_file() for s in again.scenes)
    approved = regenerated.approve()
    preview = service.render(approved, lambda _: None, Event())
    assert not list_jobs(tmp_path / "output")
    final = service.finalize(approved, lambda _: None, Event())
    assert abs(final.info.duration - 2) < 0.08
    assert load_job(final.output_dir).segments
    with av.open(str(preview.export_path)) as media:
        assert media.streams.audio
        frames = list(media.decode(video=0))
        assert len(frames) == 60 and frames[0].width == 480
    assert creative_project({"kind": "creative-v1", "project": asdict(regenerated)}) == regenerated


def test_cancel_retains_completed_image_resume_and_supplied_product_photo(project, tmp_path):
    images = Images()
    service = CreationService(tmp_path, Speech(), lambda: None, image_generator=images)
    stop = Event()

    def report(event):
        if event.message == "art.scene_ready":
            stop.set()

    with pytest.raises(Cancelled):
        service.generate_images(project, report, stop)
    partial = CreationStore(tmp_path).load(project.id)
    assert partial.scenes[0].image and not partial.scenes[1].image
    complete = service.generate_images(partial, lambda _: None, Event())
    assert len(images.calls) == 2
    product = tmp_path / "actual-product.png"
    Image.new("RGB", (150, 150), "red").save(product)
    original = product.read_bytes()
    supplied = replace(
        complete,
        scenes=(
            replace(complete.scenes[0], image=str(product), image_origin="user"),
            complete.scenes[1],
        ),
    )
    done = service.generate_images(supplied, lambda _: None, Event())
    assert (
        done.scenes[0].image == str(product)
        and product.read_bytes() == original
        and len(images.calls) == 2
    )


def test_storyboard_runs_script_and_images_without_paths_from_ai(project, tmp_path):
    class AI:
        def prepare(self, cancel):
            pass

        def ask(self, instruction, data, schema, cancel):
            assert (
                "VERBATIM" in instruction
                and "image_prompt" in schema["properties"]["scenes"]["items"]["properties"]
            )
            return {
                "title": "Kịch bản",
                "caption": "Bài đăng",
                "hashtags": ["#test"],
                "scenes": [
                    {
                        "title": "Đầu",
                        "narration": "Lời thoại giữ nguyên",
                        "visual": "Góc nhỏ",
                        "image_prompt": "a sunny home office",
                        "duration": 5,
                    },
                    {
                        "title": "Sau",
                        "narration": "Lời tiếp theo",
                        "visual": "Sắp xếp",
                        "image_prompt": "a reading corner",
                        "duration": 5,
                    },
                ],
            }

    images = Images()
    service = CreationService(tmp_path, Speech(), lambda: None, ai=AI(), image_generator=images)
    result = service.storyboard(
        replace(project, brief="Kịch bản đã cung cấp"), lambda _: None, Event()
    )
    assert len(images.calls) == 2 and result.scenes[0].duration == 5 and not result.approved


def test_image_prompt_planning_receives_cast_and_rejects_wrong_ids(project, tmp_path):
    class AI:
        wrong = False

        def prepare(self, cancel):
            pass

        def ask(self, instruction, data, schema, cancel):
            assert data["characters_and_facts"] == "duck, pig, dog"
            return {
                "scenes": [
                    {
                        "id": ("invalid" if self.wrong else c["id"]),
                        "image_prompt": "consistent cartoon animals",
                    }
                    for c in data["scenes"]
                ]
            }

    ai = AI()
    service = CreationService(tmp_path, Speech(), lambda: None, ai=ai, image_generator=Images())
    blank = replace(
        project,
        facts="duck, pig, dog",
        scenes=tuple(replace(s, image_prompt="") for s in project.scenes),
    )
    assert service.generate_images(blank, lambda _: None, Event()).scenes[0].image
    ai.wrong = True
    with pytest.raises(WorkflowError, match="content.invalid_ai"):
        service.generate_images(blank, lambda _: None, Event())


def test_each_template_has_distinct_actual_layout(project, tmp_path):
    photo = tmp_path / "photo.png"
    Image.new("RGB", (200, 300), "#16a085").save(photo)
    digests = []
    for template in TEMPLATES:
        path = tmp_path / (template.id + ".png")
        render_card(replace(project, template=template.id), project.scenes[0], path, photo)
        digests.append(path.read_bytes())
        with Image.open(path) as image:
            assert image.size == (480, 854)
    assert len(set(digests)) == len(TEMPLATES)


def test_invalid_duration_and_missing_images_never_silently_render_cards(project, tmp_path):
    with pytest.raises(WorkflowError, match="art.images_required"):
        CreationService(tmp_path, Speech(), lambda: None).render(
            project.approve(), lambda _: None, Event()
        )
    for duration in (0, float("nan"), 61, True):
        with pytest.raises(WorkflowError):
            replace(project, scenes=(replace(project.scenes[0], duration=duration),)).validate()
    with pytest.raises(WorkflowError):
        replace(project, template="arbitrary-code").validate()


def test_offline_installer_no_network_or_subprocess_and_settings_no_secret(tmp_path, monkeypatch):
    network_policy().set_mode("offline")
    monkeypatch.setattr(
        local_images, "download_asset", lambda *_: pytest.fail("must not download offline")
    )
    with pytest.raises(WorkflowError, match="network.offline"):
        local_images.LocalImageEngine(tmp_path).install(lambda _: None, Event())
    local_images.save_settings(tmp_path, "cpu", 4)
    assert local_images.settings(tmp_path) == {"device": "cpu", "steps": 4}
    assert ART_TEXT["vi"].keys() == ART_TEXT["en"].keys()


def test_gallery_and_image_metadata_survive_language_switch(project, tmp_path, qt_application):
    app = QApplication.instance()
    language = ["vi"]

    def text(key, **params):
        return translate(language[0], key).format(**params)

    gallery = TemplateGalleryDialog(tmp_path, project, text)

    def wait_gallery():
        until = time.monotonic() + 10
        while gallery.busy and time.monotonic() < until:
            app.processEvents()
            time.sleep(0.01)
        assert not gallery.busy and gallery._task_error is None

    wait_gallery()
    assert gallery.list.count() == len(ALL_TEMPLATES) and not gallery.list.item(0).icon().isNull()
    selected = gallery.list.currentItem()
    language[0] = "en"
    gallery.retranslate()
    wait_gallery()
    assert selected is gallery.list.currentItem()
    gallery._use()
    assert gallery.selected_template == "cinematic"
    CreationStore(tmp_path).save(project)
    dialog = CreationDialog(tmp_path, Speech(), text)
    until = time.monotonic() + 3
    while dialog.busy and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    dialog.table.setCurrentCell(0, 1)
    dialog.table.cellWidget(0, 5).setValue(5)
    dialog.table.item(0, 4).setText("new English image prompt")
    assert dialog.project.scenes[0].duration == 5
    assert dialog.project.scenes[0].image_prompt == "new English image prompt"
    dialog._new()
    assert dialog.project.template == "cinematic" and not dialog._task_error
    dialog.reject()
