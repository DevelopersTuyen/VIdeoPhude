"""Reference-style full-frame hero, adaptive cards, individual placement and OCR bodies."""

import json
from dataclasses import asdict, replace
from threading import Event

import numpy as np
import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication
from test_caption_music import frame_at
from test_image_video import Speech
from test_image_video import project as project
from test_workflow_ui import wait_for

from video_ai_studio.domain.image_video import (
    ImageRect,
    comment_layout,
    image_project,
    render_project_data,
)
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.media.image_video import canvas_size, compose_frame
from video_ai_studio.media.probe import media_duration
from video_ai_studio.providers.image_reader import OllamaImageReader
from video_ai_studio.services.checkpoints import digest
from video_ai_studio.services.image_video import ImageVideoService
from video_ai_studio.storage.config import load_settings
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.image_video_dialog import ImageVideoDialog


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_old_project_and_checkpoint_signature_stay_unchanged(project):
    old = asdict(project)
    for field in ("intro", "base_fit", "text_scope"):
        old.pop(field)
    for scene in old["scenes"]:
        scene.pop("rect")
        scene.pop("duration", None)
    assert digest(render_project_data(project)) == digest(old)
    assert image_project({"version": 1, "project": old}) == project
    assert digest(render_project_data(comment_layout(project))) != digest(old)


@pytest.mark.parametrize(
    "changes",
    [
        {"intro": -1},
        {"intro": 11},
        {"intro": float("nan")},
        {"intro": True},
        {"base_fit": "stretch"},
        {"text_scope": "random"},
    ],
)
def test_invalid_reference_options(project, changes):
    with pytest.raises(WorkflowError):
        replace(project, **changes).validate()


def test_full_hero_and_adaptive_cards_keep_proportions_and_can_be_positioned_individually(project):
    project = comment_layout(project)
    images = {
        project.base: Image.new("RGBA", (100, 100), "lime"),
        project.background: Image.new("RGBA", (100, 100), "blue"),
        "short": Image.new("RGBA", (900, 180), "red"),
        "tall": Image.new("RGBA", (900, 1200), "yellow"),
    }
    width, height = canvas_size(project)
    first = np.asarray(compose_frame(project, images, "short"))
    second = np.asarray(compose_frame(project, images, "tall"))
    red = (first[:, :, 0] > 230) & (first[:, :, 1] < 20)
    yellow = (second[:, :, 0] > 230) & (second[:, :, 1] > 230)
    red_y, red_x = np.where(red)
    yellow_y = np.where(yellow)[0]
    assert red_y.max() - red_y.min() < (yellow_y.max() - yellow_y.min()) / 3
    assert (red_y.max() + red_y.min()) / 2 == pytest.approx(height / 2, abs=2)
    assert (red_x.max() + red_x.min()) / 2 == pytest.approx(width / 2, abs=2)
    assert tuple(first[10, 10]) == (0, 255, 0)
    moved = np.asarray(
        compose_frame(project, images, "short", scene_rect=ImageRect(10, 60, 80, 30))
    )
    assert moved[round(height * 0.75), width // 2, 0] > 230
    assert tuple(moved[height // 2, width // 2]) == (0, 255, 0)


def test_intro_real_export_and_scene_overrides_follow_voice_timing(project, tmp_path):
    project = comment_layout(project)
    scenes = (replace(project.scenes[0], rect=ImageRect(10, 10, 30, 30)), project.scenes[1])
    project = replace(project, scenes=scenes)
    result = ImageVideoService(tmp_path, Speech(), lambda: None).export(
        project, tmp_path / "job", lambda _: None, Event()
    )
    assert media_duration(result.video_path) == pytest.approx(73 / 30, abs=0.08)
    schedule = json.loads((result.video_path.parent / "schedule.json").read_text(encoding="utf8"))
    assert schedule[0]["start"] == 0.5
    assert schedule[1]["start"] == pytest.approx(40 / 30)
    intro, first, gap, second = [frame_at(result.video_path, index) for index in (5, 20, 36, 45)]
    y, x = round(intro.shape[0] * 0.25), round(intro.shape[1] * 0.25)
    assert intro[y, x, 1] > 200 and intro[y, x, 0] < 40
    assert first[y, x, 0] > 200 and first[y, x, 1] < 40
    assert gap[y, x, 1] > 200 and gap[y, x, 0] < 40
    assert second[second.shape[0] // 2, second.shape[1] // 2, 0] > 200
    assert second[y, x, 1] > 200 and second[y, x, 0] < 40
    restored = image_project(
        json.loads((result.video_path.parent / "project.json").read_text(encoding="utf8"))
    )
    assert restored.scenes[0].rect == ImageRect(10, 10, 30, 30) and restored.intro == 0.5


def test_body_ocr_does_not_reuse_all_text_cache(project, tmp_path):
    class Reader:
        def __init__(self):
            self.scopes = []

        def prepare(self, cancel):
            pass

        def read(self, image, cancel, *, scope="all"):
            self.scopes.append(scope)
            return "account 2h Body 1K likes" if scope == "all" else "Body"

    reader = Reader()
    service = ImageVideoService(tmp_path, Speech(), lambda: None, reader=reader)
    all_text = service.prepare_text(project, (0,), lambda _: None, Event())
    body = service.prepare_text(replace(project, text_scope="body"), (0,), lambda _: None, Event())
    again = service.prepare_text(replace(project, text_scope="body"), (0,), lambda _: None, Event())
    assert all_text.scenes[0].text == "account 2h Body 1K likes"
    assert body.scenes[0].text == again.scenes[0].text == "Body"
    assert reader.scopes == ["all", "body"]


def test_body_selection_preserves_original_lines_numbers_and_reading_order(
    project, tmp_path, monkeypatch
):
    reader = OllamaImageReader(load_settings(tmp_path))
    requests = []
    raw = "account_name - 2 hours\nIt arrived after 2 days.\nThe product works fine.\n1.3K likes Reply"

    def ask(instruction, data, schema, cancel, **kwargs):
        requests.append(data)
        return {"ids": [2, 1]} if "lines" in data else {"text": raw}

    monkeypatch.setattr(reader.ai, "ask", ask)
    assert (
        reader.read(project.scenes[0].image, Event(), scope="body")
        == "It arrived after 2 days.\nThe product works fine."
    )
    assert len(requests) == 2
    requests.clear()
    assert reader.read(project.scenes[0].image, Event()) == raw
    assert len(requests) == 1


@pytest.mark.parametrize("ids", [None, ["1"], [True], [99], [1, 1], "1"])
def test_body_selection_rejects_invalid_or_invented_line_ids(project, tmp_path, monkeypatch, ids):
    reader = OllamaImageReader(load_settings(tmp_path))

    def ask(instruction, data, schema, cancel, **kwargs):
        return {"ids": ids} if "lines" in data else {"text": "account\nReal body\nLike"}

    monkeypatch.setattr(reader.ai, "ask", ask)
    with pytest.raises(WorkflowError, match="image_video.reader_failed"):
        reader.read(project.scenes[0].image, Event(), scope="body")


def test_ui_individual_placement_reorders_with_image_and_preset_resets_layout(
    app, project, tmp_path
):
    dialog = ImageVideoDialog(
        tmp_path,
        Speech(),
        lambda key, **p: translate("vi", key).format(**p),
        authorize=lambda: None,
    )
    dialog._project = project
    dialog._populate()
    dialog.show()
    try:
        wait_for(app, lambda: not dialog.busy)
        dialog.layer.setCurrentIndex(dialog.layer.findData("scene"))
        dialog.per_image.setChecked(True)
        rect = ImageRect(10, 60, 30, 30)
        dialog._move_rect(rect)
        assert dialog._project.scenes[0].rect == rect and dialog.canvas.scene_rect == rect
        assert dialog._project.scene_rect == project.scene_rect
        dialog.scenes.setCurrentRow(1)
        wait_for(app, lambda: not dialog.busy)
        assert not dialog.per_image.isChecked() and dialog.canvas.scene_rect is None
        dialog._reorder(-1)
        wait_for(app, lambda: not dialog.busy)
        assert dialog._project.scenes[1].rect == rect
        dialog.comment_preset.click()
        wait_for(app, lambda: not dialog.busy)
        assert all(scene.rect is None for scene in dialog._project.scenes)
        assert dialog._project.base_rect == ImageRect(0, 0, 100, 100)
        assert (
            dialog.base_fit.currentData() == "cover" and dialog.text_scope.currentData() == "body"
        )
        assert dialog.intro.value() == 0.5
        dialog._save_draft()
        assert (
            image_project(json.loads(dialog._draft.read_text(encoding="utf8"))) == dialog._project
        )
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.busy)
        dialog.deleteLater()
        app.processEvents()
