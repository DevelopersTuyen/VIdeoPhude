"""Actor direction, untrusted input, preview review and scene resume contracts."""

import json
import time
from dataclasses import asdict, replace
from threading import Event, get_ident
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication
from test_image_video import Speech

from video_ai_studio.domain.animation import ActorAction, ground_actions
from video_ai_studio.domain.creation import CreativeProject, CreativeScene, creative_project
from video_ai_studio.domain.timed_script import parse_timed_script
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.media.image_video import render_still
from video_ai_studio.providers.actor_animation import ActorAnimationRenderer
from video_ai_studio.services.checkpoints import file_digest
from video_ai_studio.services.creation import (
    CreationService,
    actor_actions_schema,
    read_actor_actions,
)
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.jobs import list_jobs
from video_ai_studio.ui.actor_actions import ActorActionsDialog
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import ANIMATION_TEXT, translate


@pytest.fixture
def project():
    return CreativeProject(
        title="Vụ trộm xúc xích",
        brief="6 cảnh hoạt hình",
        mode="animation2d",
        size=480,
        scenes=(
            CreativeScene(
                title="Kế hoạch",
                narration="Kế hoạch hoàn hảo",
                visual="Vịt chỉ tay, chó ngủ",
                duration=1,
            ),
            CreativeScene(title="Ăn", narration="Đang ăn", visual="Heo ăn xúc xích", duration=1),
        ),
    )


class AI:
    calls = None

    def __init__(self):
        self.calls = []

    def prepare(self, cancel):
        pass

    def ask(self, instruction, data, schema, cancel):
        self.calls.append(data["scene_index"])
        return {
            "actions": [{"actor": "duck", "action": "point"}]
            if data["scene_index"] == 1
            else [{"actor": "pig", "action": "eat"}]
        }


def test_direction_roundtrip_cancellation_and_resume_without_image_engine(project, tmp_path):
    ai, stop = AI(), Event()
    service = CreationService(tmp_path, Speech(), lambda: None, ai=ai)
    original_save = service.store.save

    def save(project):
        original_save(project)
        stop.set()

    service.store.save = save
    with pytest.raises(Cancelled):
        service.generate_images(project, lambda _: None, stop)
    partial = CreationStore(tmp_path).load(project.id)
    assert partial.scenes[0].actions and not partial.scenes[1].actions
    service.store.save = original_save
    complete = service.direct_animation(partial, lambda _: None, Event())
    assert ai.calls == [1, 2]
    assert creative_project({"kind": "creative-v1", "project": asdict(complete)}) == complete
    service.direct_animation(complete, lambda _: None, Event(), indices=[1], force=True)
    assert ai.calls == [1, 2, 2]
    assert not complete.approved and all(not s.image for s in complete.scenes)


def test_storyboard_selects_actions_in_one_ai_request_without_image_prompts(
    project, tmp_path, monkeypatch
):
    from video_ai_studio.services import creation

    calls = []

    class ScriptAI:
        def prepare(self, cancel):
            pass

        def ask(self, instruction, data, schema, cancel):
            calls.append(1)
            fields = schema["properties"]["scenes"]["items"]["properties"]
            assert "actors" in fields and "image_prompt" not in fields
            assert "2D ACTOR ANIMATION" in instruction
            return {
                "title": project.title,
                "caption": "Caption",
                "hashtags": ["hoathinh"],
                "scenes": [
                    {
                        "title": s.title,
                        "narration": s.narration,
                        "visual": s.visual,
                        "duration": s.duration,
                        "actors": {"duck": "point", "pig": None, "dog": None},
                    }
                    for s in project.scenes
                ],
            }

    monkeypatch.setattr(creation.LumReelsRuntime, "prepare", lambda *_: None)
    service = CreationService(tmp_path, Speech(), lambda: None, ai=ScriptAI())
    result = service.storyboard(replace(project, scenes=()), lambda _: None, Event())
    assert calls == [1] and len(result.scenes) == 2
    assert result.scenes[0].actions and not result.scenes[0].image_prompt
    assert not result.approved


def test_supplied_timed_script_keeps_dialogue_without_loading_an_ai_model(
    project, tmp_path, monkeypatch
):
    from video_ai_studio.services import creation

    class NoModel:
        def prepare(self, cancel):
            pytest.fail("A fully specified script does not need the model")

    monkeypatch.setattr(creation.LumReelsRuntime, "prepare", lambda *_: None)
    script = "0–10s\nHành động: Vịt chỉ tay. Chó Vàng ngủ.\nLời thoại: Vịt: Tao có kế hoạch!\n10–20s\nHành động: Heo Đen phun lửa. Chó nướng xiên thịt.\nLời thoại: Chó: BBQ đỡ tiền gas!"
    parsed = parse_timed_script(script)
    assert [s.narration for s in parsed] == ["Tao có kế hoạch!", "BBQ đỡ tiền gas!"]
    service = CreationService(tmp_path, Speech(), lambda: None, ai=NoModel())
    ready = service.storyboard(replace(project, brief=script, scenes=()), lambda _: None, Event())
    assert ready.seconds == 20 and ready.generated_model == "timed-script + action-library"
    assert ready.scenes[1].actions == (
        ActorAction("pig", "breathe_fire"),
        ActorAction("dog", "bbq"),
    )
    assert not ready.approved
    raw = script.replace("Hành động: ", "").replace("Lời thoại: ", "")
    assert parse_timed_script(raw) == parsed
    assert not parse_timed_script(script.replace("10–20s", "9–20s"))
    assert not parse_timed_script("An idea without scene timings")


@pytest.mark.parametrize(
    "actions",
    [
        (ActorAction("duck", "breathe_fire"),),
        (ActorAction("dog", "run_loop"),),
        (ActorAction("duck", "point"), ActorAction("duck", "faint")),
        (ActorAction("<script>", "idle"),),
        [{"actor": "duck", "action": "point"}],
    ],
)
def test_invalid_actor_actions_rejected(project, actions):
    with pytest.raises(WorkflowError, match="animation.invalid"):
        replace(project, scenes=(replace(project.scenes[0], actions=actions),)).validate()


def directed(project):
    return replace(
        project,
        scenes=tuple(replace(s, actions=(ActorAction("pig", "eat"),)) for s in project.scenes),
    )


@pytest.mark.parametrize(
    "visual, expected",
    [
        (
            "Vịt đeo kính râm chỉ vào đĩa xúc xích trước mặt Chó Vàng đang ngủ.",
            {"duck": "point", "dog": "sleep"},
        ),
        (
            "Heo Đen rón rén tới gần bàn, ôm bụng đói. Chó Vàng giật mình mở mắt.",
            {"pig": "sneak", "dog": "wake"},
        ),
        (
            "Vịt giả ngất nằm trên đất, Chó Vàng tới kiểm tra; Heo Đen đang ăn xúc xích trên bàn.",
            {"duck": "faint", "dog": "approach", "pig": "eat"},
        ),
        (
            "Vịt bật dậy ngơ ngác nhìn đĩa trống. Heo Đen xoa bụng đã ăn no.",
            {"duck": "complain", "pig": "gloat"},
        ),
        (
            "Chó Vàng nghiêm túc giơ chai tương ớt đỏ, Heo Đen và Vịt ngạc nhiên.",
            {"dog": "reveal_sauce", "duck": "idle"},
        ),
        (
            "Heo Đen phun lửa hoạt hình từ miệng vì cay, Vịt hoảng hốt chạy, Chó Vàng cầm xiên thịt nướng trên ngọn lửa.",
            {"pig": "breathe_fire", "duck": "run_loop", "dog": "bbq"},
        ),
        (
            "Duck points; dog sleeps; pig sneaks toward the plate of sausages.",
            {"duck": "point", "dog": "sleep", "pig": "sneak"},
        ),
    ],
)
def test_explicit_scene_movements_override_wrong_ai_idle_guesses(visual, expected):
    actions = ground_actions(visual, tuple(ActorAction(a, "idle") for a in ("duck", "pig", "dog")))
    actual = {a.actor: a.action for a in actions}
    assert all(actual[actor] == action for actor, action in expected.items())


def test_trusted_scene_json_escaping_state_across_cuts_and_changes(project, tmp_path):
    project = replace(
        directed(project),
        title="</text><script>alert(1)</script>__PLAN__",
        scenes=tuple(
            replace(s, title="</script><script>evil()</script>") for s in directed(project).scenes
        ),
    )
    renderer = ActorAnimationRenderer(tmp_path, project)
    html = renderer.scene_html(1, 5, 480, 854)
    assert "<script>evil" not in html and "<script>alert" not in html
    assert "&lt;/text&gt;" in html and ">__TITLE__</text>" not in html
    plan = json.loads(html.split("const plan=")[1].split(";\n")[0])
    assert plan["initial_food"] == 0 and plan["scenes"][0]["end"] == 5
    assert "width:480px;height:854px" in html and "duration:5,fps:30,width:480,height:854" in html
    with pytest.raises(WorkflowError):
        renderer.scene_html(-1, 5, 480, 854)
    service = CreationService(tmp_path, Speech(), lambda: None)
    assert service.identity(project) == service.identity(project.approve())
    changed = replace(
        project,
        scenes=(
            replace(project.scenes[0], actions=(ActorAction("pig", "idle"),)),
            *project.scenes[1:],
        ),
    )
    assert service.identity(project) != service.identity(changed)


def test_no_silent_image_or_missing_direction_fallback(project, tmp_path):
    service = CreationService(tmp_path, Speech(), lambda: None)
    with pytest.raises(WorkflowError, match="animation.actions_required"):
        service.render(project.approve(), lambda _: None, Event())
    with pytest.raises(WorkflowError, match="animation.portrait"):
        replace(project, aspect="16:9").validate()
    old = asdict(project)
    old.pop("mode")
    for s in old["scenes"]:
        s.pop("actions")
    assert creative_project({"kind": "creative-v1", "project": old}).mode == "images"


def test_ai_pose_object_has_one_field_per_actor_and_validates_before_grounding():
    assert ground_actions("duck idle; pig eat/gloat; dog sleep", ()) == (
        ActorAction("duck", "idle"),
        ActorAction("pig", "eat"),
        ActorAction("dog", "sleep"),
    )
    schema = actor_actions_schema()
    assert set(schema["properties"]) == {"duck", "pig", "dog"}
    assert set(schema["required"]) == {"duck", "pig", "dog"}
    assert read_actor_actions({"actors": {"duck": "point", "pig": None, "dog": "sleep"}}) == (
        ActorAction("duck", "point"),
        ActorAction("dog", "sleep"),
    )
    for data in (
        {"actors": {"duck": "point"}},
        {"actors": {"duck": "eat", "pig": None, "dog": None}},
        {"actors": {"duck": ["point", "faint"], "pig": None, "dog": None}},
    ):
        with pytest.raises(WorkflowError):
            read_actor_actions(data)


def test_preview_approval_same_audio_scenes_and_cache(project, tmp_path, monkeypatch):
    from video_ai_studio.services import creation

    calls = []

    class Renderer:
        def __init__(self, root, project):
            self.cache_key = {"fixture_renderer": "different-scene-indices"}

        def render(self, image, audio, frames, output, cancel, report=None, *, scene_index=0):
            calls.append(scene_index)
            render_still(image, audio, frames, output, cancel, report)

    monkeypatch.setattr(creation, "ActorAnimationRenderer", Renderer)
    monkeypatch.setattr(creation.LumReelsRuntime, "prepare", lambda *_: None)
    project = replace(
        directed(project),
        scenes=tuple(replace(s, narration="Same speech") for s in directed(project).scenes),
    )
    service = CreationService(tmp_path, Speech(), lambda: None)
    with pytest.raises(WorkflowError, match="creation.approval_required"):
        service.render(project, lambda _: None, Event())
    preview = service.render(project, lambda _: None, Event(), preview_only=True)
    assert calls == [
        0,
        1,
    ]  # Same PNG/audio does not cause the second actor scene to reuse the first.
    assert abs(preview.info.duration - 2) < 0.1 and not list_jobs(tmp_path / "output")
    with pytest.raises(WorkflowError, match="creation.approval_required"):
        service.finalize(project, lambda _: None, Event())
    approved = project.approve()
    assert service.load_preview(approved).export_path == preview.export_path
    final = service.finalize(approved, lambda _: None, Event())
    assert list_jobs(tmp_path / "output")
    old_hash = file_digest(final.export_path)
    service.render(approved, lambda _: None, Event())
    assert calls == [0, 1] and file_digest(final.export_path) == old_hash


def test_actor_editor_and_mode_keep_values_on_live_language_switch(
    project, tmp_path, qt_application
):
    language = ["vi"]

    def text(key, **kw):
        return translate(language[0], key).format(**kw)

    CreationStore(tmp_path).save(directed(project))
    dialog = CreationDialog(tmp_path, Speech(), text)
    app = QApplication.instance()
    until = time.monotonic() + 5
    while dialog.busy and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    assert not dialog.busy
    assert dialog.mode.currentData() == "animation2d"
    assert dialog.table.isColumnHidden(3) and not dialog.aspect.isEnabled()
    dialog.table.setCurrentCell(0, 1)
    dialog.manual_box.setChecked(True)
    assert dialog.actions_button.isEnabled() and dialog.image_regenerate.isEnabled()
    dialog.table.item(0, 1).setText("Giữ lời thoại mới")
    old_item = dialog.table.item(0, 1)
    actions = dialog.project.scenes[0].actions
    language[0] = "en"
    dialog.retranslate()
    assert dialog.table.item(0, 1) is old_item
    assert dialog.project.scenes[0].narration == "Giữ lời thoại mới"
    assert dialog.project.scenes[0].actions == actions
    assert "Eat sausages" in dialog.table.item(0, 4).text()
    editor = ActorActionsDialog(actions, text, dialog)
    editor.rows["pig"][1].setCurrentIndex(editor.rows["pig"][1].findData("gloat"))
    language[0] = "vi"
    editor.retranslate()
    editor._save()
    assert editor.saved == (ActorAction("pig", "gloat"),)
    editor.deleteLater()
    dialog.profile_box.setChecked(True)
    dialog.mode.setCurrentIndex(dialog.mode.findData("images"))
    assert not dialog.table.isColumnHidden(3) and dialog.aspect.isEnabled()
    dialog.mode.setCurrentIndex(dialog.mode.findData("animation2d"))
    assert dialog.project.scenes[0].actions == actions
    dialog.reject()
    assert ANIMATION_TEXT["vi"].keys() == ANIMATION_TEXT["en"].keys()


def test_auto_button_renders_on_worker_without_forging_approval(project, tmp_path, qt_application):
    prepared = directed(project)
    CreationStore(tmp_path).save(prepared)
    main_thread = get_ident()
    calls = []

    class Service:
        def restore_preview(self, project):
            return None

        def generate_images(self, project, report, cancel):
            # The saved project already has its script: the button continues, never rewrites it.
            assert get_ident() != main_thread and project.scenes == prepared.scenes
            return prepared

        def render(self, project, report, cancel, *, preview_only=False):
            assert get_ident() != main_thread and preview_only and not project.approved
            calls.append("render")
            return SimpleNamespace(info=SimpleNamespace(duration=2))

    def text(key, **kw):
        return translate("vi", key).format(**kw)

    dialog = CreationDialog(tmp_path, Speech(), text, service=Service())
    app = QApplication.instance()

    def wait():
        deadline = time.monotonic() + 5
        while dialog.busy and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert not dialog.busy

    wait()
    dialog._auto_storyboard()
    wait()
    assert calls == ["render"] and dialog.preview_button.isEnabled()
    assert not dialog.project.approved and not dialog.use_button.isEnabled()
    dialog.manual_box.setChecked(True)
    dialog.approved.setChecked(True)
    assert dialog.project.approved and dialog.use_button.isEnabled()
    dialog.reject()
