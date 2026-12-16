"""The expanded library must preview, filter and export real usable layouts."""

import hashlib
import time
from dataclasses import replace
from threading import Event, get_ident

import av
import pytest
from PIL import Image, ImageDraw
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from test_image_video import Speech

from video_ai_studio.domain.creation import ChannelProfile, CreativeProject, CreativeScene
from video_ai_studio.domain.creative_templates import ALL_TEMPLATES, TEMPLATE_CATEGORIES, TEMPLATES
from video_ai_studio.domain.workflow import Segment
from video_ai_studio.media.creative_templates import TemplateSceneRenderer
from video_ai_studio.media.story_cards import render_card
from video_ai_studio.media.subtitles import caption_geometry
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.creation import CreationService
from video_ai_studio.ui import template_gallery
from video_ai_studio.ui.i18n import TEMPLATE_LIBRARY_TEXT, translate


def text(key, **params):
    return translate("vi", key).format(**params)


def wait(dialog):
    app, deadline = QApplication.instance(), time.monotonic() + 12
    while dialog.busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert not dialog.busy


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "Ảnh sản phẩm.png"
    image = Image.new("RGB", (400, 500), "#729db5")
    draw = ImageDraw.Draw(image)
    draw.rectangle((90, 90, 310, 450), fill="#e5aa44")
    draw.ellipse((110, 30, 290, 210), fill="#e6ebe9")
    draw.rectangle((10, 10, 55, 55), fill="red")
    image.save(path)
    return path


@pytest.mark.parametrize("aspect", ("9:16", "16:9", "1:1"))
def test_every_template_has_a_distinct_real_layout_in_each_aspect(photo, tmp_path, aspect):
    assert len(TEMPLATES) == 24 and len({t.id for t in TEMPLATES}) == 24
    assert {t.category for t in TEMPLATES} == set(TEMPLATE_CATEGORIES)
    scene = CreativeScene(
        title="Một ý tưởng rõ ràng cho video của bạn",
        visual="Nội dung minh họa đã được kiểm tra trước khi chia sẻ",
        image=str(photo),
    )
    profile = ChannelProfile(name="Kênh của bạn", logo=str(photo), motion="template")
    hashes = set()
    for template in TEMPLATES:
        project = CreativeProject(
            title=scene.title,
            scenes=(scene,),
            template=template.id,
            aspect=aspect,
            size=480,
            profile=replace(profile, color=template.color, style=template.style),
        )
        project.validate()
        output = tmp_path / (template.id + ".png")
        render_card(project, scene, output, photo)
        with Image.open(output) as image:
            expected = {"9:16": (480, 854), "16:9": (854, 480), "1:1": (480, 480)}[aspect]
            assert image.size == expected
            assert image.getextrema() != ((0, 0), (0, 0), (0, 0))
        hashes.add(hashlib.sha256(output.read_bytes()).hexdigest())
        assert translate("vi", "template.description." + template.id)
        assert translate("en", "template." + template.id)
    assert len(hashes) == len(TEMPLATES)
    assert TEMPLATE_LIBRARY_TEXT["vi"].keys() == TEMPLATE_LIBRARY_TEXT["en"].keys()


@pytest.mark.parametrize("camera", ("zoom", "pan", "rise", "pulse", "still"))
def test_every_camera_produces_real_frames_and_audio(photo, tmp_path, camera):
    template = next(t for t in TEMPLATES if t.camera == camera)
    output = tmp_path / (camera + ".mp4")
    TemplateSceneRenderer(template.id).render(photo, None, 15, output, Event(), scene_index=0)
    with av.open(str(output)) as media:
        assert media.streams.audio and media.streams.video
        frames = list(media.decode(video=0))
        assert len(frames) == 15 and (frames[0].width, frames[0].height) == (400, 500)
        assert abs(media.duration / av.time_base - 0.5) < 0.08


@pytest.mark.parametrize("aspect", ("9:16", "16:9", "1:1"))
def test_scene_description_stays_above_actual_caption_band(photo, tmp_path, aspect, monkeypatch):
    from video_ai_studio.media import catalog_layouts, creative_templates, story_cards

    scene = CreativeScene(
        title="Your title", visual="Description above the spoken captions", image=str(photo)
    )
    boxes = []
    original = story_cards.draw_text

    def capture(draw, value, box, **kw):
        if value == scene.visual:
            boxes.append(box)
        return original(draw, value, box, **kw)

    monkeypatch.setattr(catalog_layouts, "draw_text", capture)
    monkeypatch.setattr(creative_templates, "draw_text", capture)
    width, height = {"9:16": (480, 854), "16:9": (854, 480), "1:1": (480, 480)}[aspect]
    geometry = caption_geometry(
        [Segment(1, 0, 1, "", "Narration that appears at the bottom of this video.")],
        width,
        height,
        "overlay",
    )
    for template in TEMPLATES:
        boxes.clear()
        project = CreativeProject(template=template.id, size=480, aspect=aspect, scenes=(scene,))
        render_card(project, scene, tmp_path / (template.id + ".png"), photo)
        assert len(boxes) == 1 and boxes[0][1] + boxes[0][3] <= geometry.top + 1, template.id


def test_gallery_search_categories_live_language_and_cache(
    photo, tmp_path, qt_application, monkeypatch
):
    language = ["vi"]

    def localized(key, **params):
        return translate(language[0], key).format(**params)

    main_thread = get_ident()
    original = template_gallery.render_card
    calls = []

    def worker_render(*args, **kwargs):
        assert get_ident() != main_thread
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(template_gallery, "render_card", worker_render)
    project = CreativeProject(template="beauty_soft")
    gallery = template_gallery.TemplateGalleryDialog(tmp_path, project, localized)
    try:
        wait(gallery)
        assert gallery._task_error is None
        assert len(calls) == 24 and all(
            not gallery.list.item(i).icon().isNull() for i in range(len(ALL_TEMPLATES))
        )
        gallery.search.setText("my pham")
        visible = [
            gallery.list.item(i)
            for i in range(len(ALL_TEMPLATES))
            if not gallery.list.item(i).isHidden()
        ]
        assert len(visible) == 1 and visible[0].data(Qt.ItemDataRole.UserRole) == "beauty_soft"
        gallery.category.setCurrentIndex(gallery.category.findData("education"))
        assert not gallery.use.isEnabled() and "0/30" in gallery.counter.text()
        gallery.search.clear()
        assert "4/30" in gallery.counter.text()
        selected = gallery.list.currentItem()
        language[0] = "en"
        gallery.retranslate()
        wait(gallery)
        assert gallery._task_error is None and gallery.list.currentItem() is selected
        assert (
            gallery.category.currentData() == "education"
            and "Showing 4/30" in gallery.counter.text()
        )
        gallery._use()
        assert gallery.selected_template in {t.id for t in TEMPLATES if t.category == "education"}
    finally:
        gallery.reject()
        wait(gallery)
    calls.clear()
    cached = template_gallery.TemplateGalleryDialog(tmp_path, project, localized)
    try:
        wait(cached)
        assert not calls and cached._task_error is None
    finally:
        cached.reject()
        wait(cached)


def test_gallery_language_change_during_previews_and_close_waits(
    tmp_path, qt_application, monkeypatch
):
    language = ["vi"]

    def localized(key, **params):
        return translate(language[0], key).format(**params)

    original = template_gallery.render_card

    def slow(*args, **kwargs):
        time.sleep(0.02)
        return original(*args, **kwargs)

    monkeypatch.setattr(template_gallery, "render_card", slow)
    gallery = template_gallery.TemplateGalleryDialog(tmp_path, CreativeProject(), localized)
    language[0] = "en"
    selected = gallery.list.currentItem()
    gallery.retranslate()
    language[0] = "vi"
    gallery.retranslate()
    try:
        wait(gallery)
        assert all(not gallery.list.item(i).icon().isNull() for i in range(len(ALL_TEMPLATES)))
        language[0] = "en"
        gallery.retranslate()
        wait(gallery)
        assert gallery._task_error is None and gallery.list.currentItem() is selected
        assert "Cinematic" in selected.text()
    finally:
        gallery.reject()
        wait(gallery)
    closing = template_gallery.TemplateGalleryDialog(
        tmp_path / "closing", CreativeProject(), localized
    )
    closing.reject()
    wait(closing)
    assert closing._pending_close


def test_new_template_pipeline_preserves_previous_revision_and_export(photo, tmp_path):
    scene = CreativeScene(
        title="A useful tip",
        narration="A useful tip",
        visual="Keep the original photo",
        image=str(photo),
        duration=1,
    )
    project = CreativeProject(
        title="Template export",
        template="product_spotlight",
        size=480,
        scenes=(scene,),
        profile=ChannelProfile(motion="template"),
    ).approve()
    service = CreationService(tmp_path, Speech(), lambda: None)
    first = service.render(project, lambda _: None, Event())
    service.finalize(project, lambda _: None, Event())
    before = file_digest(first.export_path)
    changed = replace(project, template="lecture_board").approve()
    second = service.render(changed, lambda _: None, Event())
    assert first.export_path != second.export_path and file_digest(first.export_path) == before
    assert file_digest(first.export_path.parent / "cover.png") != file_digest(
        second.export_path.parent / "cover.png"
    )
    assert service.load_preview(changed).export_path == second.export_path
