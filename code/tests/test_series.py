"""Series continuity, episode snapshots, named dialogue and Qt editing."""

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from threading import Event

import pytest
from PySide6.QtWidgets import QApplication
from test_image_video import Speech

from video_ai_studio.domain.animation import ActorAction
from video_ai_studio.domain.creation import (
    CreativeProject,
    CreativeScene,
    creative_project,
    signature,
)
from video_ai_studio.domain.series import SeriesProfile, series_profile
from video_ai_studio.domain.timed_script import parse_timed_script
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.providers.actor_animation import ActorAnimationRenderer
from video_ai_studio.services.creation import CreationService, series_actions
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.series import SeriesStore
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import SERIES_TEXT, translate
from video_ai_studio.ui.series_dialog import SeriesDialog

SCRIPT = """0–30s
Hành động: Vịt Báo chỉ tay, Chó Khịa ngủ.
Lời thoại: Vịt Báo: Anh em cứ tin tao! Heo Lươn: Thế có được ăn không?
30–60s
Hành động: Heo Lươn phun lửa, Chó Khịa nướng thịt.
Lời thoại: Chó Khịa: Tao lạy hai thằng chúng mày! Hơ hơ hơ!
"""


def text(key, **kw):
    return translate("vi", key).format(**kw)


def wait(dialog):
    end = time.monotonic() + 8
    while dialog.busy and time.monotonic() < end:
        QApplication.instance().processEvents()
        time.sleep(0.01)
    assert not dialog.busy


def test_default_bible_exact_user_characters_and_invalid_input():
    profile = SeriesProfile()
    profile.validate()
    assert profile.seconds == 60 and profile.mode == "animation3d"
    assert profile.names == {"duck": "Vịt Báo", "pig": "Heo Lươn", "dog": "Chó Khịa"}
    assert profile.characters[0].catchphrase == "Anh em cứ tin tao!"
    assert profile.characters[1].laugh == "Hề hề hề, ụt ịt!"
    assert series_profile(asdict(profile)) == profile
    with pytest.raises(WorkflowError, match="series.duplicate_character"):
        replace(
            profile, characters=tuple(replace(c, name="same") for c in profile.characters)
        ).validate()
    for data in (None, [], {"characters": [{"actor": "untrusted-code"}]}, {"characters": "bad"}):
        with pytest.raises(WorkflowError, match="series.invalid"):
            series_profile(data)
    assert SERIES_TEXT["vi"].keys() == SERIES_TEXT["en"].keys()


@pytest.mark.parametrize(
    "change",
    [
        {"id": "../outside"},
        {"seconds": True},
        {"seconds": 5},
        {"template": "cinematic"},
        {"characters": ()},
        {"name": ""},
    ],
)
def test_bad_bibles_are_not_stored(tmp_path, change):
    with pytest.raises(WorkflowError):
        SeriesStore(tmp_path).save(replace(SeriesProfile(), **change))
    assert not list(tmp_path.rglob("*.json"))


def test_store_reuses_id_preserves_counter_and_rejects_duplicate_name(tmp_path):
    profile, store = SeriesProfile(), SeriesStore(tmp_path)
    store.save(profile)
    assert store.reserve_episode(profile) == 1
    changed = replace(profile, style="Updated style")
    store.save(changed)
    assert store.load(profile.id) == changed and store.reserve_episode(changed) == 2
    with pytest.raises(WorkflowError, match="series.duplicate_name"):
        store.save(SeriesProfile(name="  bộ ba vô tri  "))
    with ThreadPoolExecutor(max_workers=4) as pool:
        numbers = list(pool.map(lambda _: store.reserve_episode(changed), range(8)))
    assert sorted(numbers) == list(range(3, 11))
    store.directory.joinpath("corrupt.json").write_text("invalid")
    assert len(store.list()) == 1


def test_episode_snapshots_independent_approval_and_current_apply(tmp_path):
    profile = SeriesProfile()
    service = CreationService(tmp_path, Speech(), lambda: None)
    first = service.apply_series(CreativeProject(), profile, new=True)
    first = replace(
        first,
        brief=SCRIPT,
        scenes=(CreativeScene(narration="First", actions=(ActorAction("duck", "point"),)),),
    ).approve()
    service.store.save(first)
    second = service.apply_series(first, profile, new=True)
    assert (
        first.id != second.id
        and second.episode_number == 2
        and not second.scenes
        and not second.brief
    )
    assert second.series == first.series and second.seconds == 60 and second.aspect == "9:16"
    updated = replace(
        profile,
        characters=(
            replace(profile.characters[0], personality="Updated personality"),
            *profile.characters[1:],
        ),
    )
    SeriesStore(tmp_path).save(updated)
    restored = service.store.load(first.id)
    assert restored.series == profile and restored.approved
    applied = service.apply_series(restored, updated)
    assert applied.episode_number == 1 and applied.series == updated and not applied.approved
    assert applied.scenes == restored.scenes and applied.brief == restored.brief
    assert service.store.load(second.id).series == profile
    assert creative_project({"kind": "creative-v1", "project": asdict(applied)}) == applied
    assert first.script_hash() != applied.script_hash()


def test_imported_episode_reserves_later_number_without_library(tmp_path):
    profile = SeriesProfile()
    service = CreationService(tmp_path, Speech(), lambda: None)
    imported = CreativeProject(
        series=profile, episode_number=8, mode=profile.mode, template=profile.template
    )
    assert service.apply_series(imported, profile, new=True).episode_number == 9


def test_timed_script_names_removed_and_actions_mapped_without_model(tmp_path):
    class NoModel:
        def prepare(self, cancel):
            pytest.fail("A fully timed script must not invoke AI")

    profile = SeriesProfile()
    parsed = parse_timed_script(SCRIPT, tuple(profile.names.values()))
    assert len(parsed) == 2 and sum(s.duration for s in parsed) == 60
    assert parsed[0].narration == "Anh em cứ tin tao! Thế có được ăn không?"
    assert parsed[1].narration == "Tao lạy hai thằng chúng mày! Hơ hơ hơ!"
    service = CreationService(tmp_path, Speech(), lambda: None, ai=NoModel())
    project = service.apply_series(CreativeProject(), profile, new=True)
    result = service.generate(replace(project, brief=SCRIPT), lambda _: None, Event())
    assert result.scenes[0].actions == (ActorAction("duck", "point"), ActorAction("dog", "sleep"))
    assert result.scenes[1].actions == (
        ActorAction("pig", "breathe_fire"),
        ActorAction("dog", "bbq"),
    )
    assert result.series == profile and result.episode_number == 1
    arbitrary = replace(
        profile, characters=(replace(profile.characters[0], name="Đại Ca"), *profile.characters[1:])
    )
    assert series_actions(replace(project, series=arbitrary), "Đại Ca chạy vòng quanh", ()) == (
        ActorAction("duck", "run_loop"),
    )


def test_ai_receives_exact_bible_without_mutating_snapshot(tmp_path):
    profile = SeriesProfile()

    class AI:
        def prepare(self, cancel):
            pass

        def ask(self, instruction, data, schema, cancel):
            assert "series_bible" in instruction and data["series_bible"] == asdict(profile)
            assert data["episode_number"] == 1 and data["target_seconds"] == 60
            return {
                "title": "AI title",
                "caption": "Caption",
                "hashtags": [],
                "scenes": [
                    {
                        "title": "Scene",
                        "narration": "Anh em cứ tin tao!",
                        "visual": "Vịt Báo chỉ tay",
                        "duration": 30,
                        "actors": {"duck": "idle", "pig": None, "dog": None},
                    }
                    for _ in range(2)
                ],
            }

    service = CreationService(tmp_path, Speech(), lambda: None, ai=AI())
    project = service.apply_series(CreativeProject(), profile, new=True)
    result = service.generate(
        replace(project, brief="Tập 1: kế hoạch kiếm tiền"), lambda _: None, Event()
    )
    assert result.series == profile and result.title == project.title
    assert all(s.actions == (ActorAction("duck", "point"),) for s in result.scenes)


def test_legacy_approval_hash_and_roundtrip_do_not_change():
    project = CreativeProject(
        title="Old", scenes=(CreativeScene(narration="Old speech"),)
    ).approve()
    data = asdict(project)
    expected = signature(
        {
            k: data[k]
            for k in (
                "title",
                "brief",
                "facts",
                "language",
                "scenes",
                "source",
                "caption",
                "hashtags",
                "mode",
            )
        }
    )
    data.pop("series")
    data.pop("episode_number")
    restored = creative_project({"kind": "creative-v1", "project": data})
    assert restored.approved and restored.script_hash() == expected


def test_actor_labels_are_safe_and_profile_changes_invalidate_2d_cache(tmp_path):
    profile = SeriesProfile(mode="animation2d", template="cartoon2d_garden")
    project = CreativeProject(
        mode=profile.mode,
        template=profile.template,
        series=profile,
        episode_number=1,
        title="Episode",
        scenes=(CreativeScene(narration="Hello", actions=(ActorAction("duck", "point"),)),),
    )
    renderer = ActorAnimationRenderer(tmp_path, project)
    assert "Vịt Báo" in renderer.scene_html(0, 1, 480, 854)
    changed = replace(
        profile,
        characters=(
            replace(profile.characters[0], name="<script>evil</script>"),
            *profile.characters[1:],
        ),
    )
    other = ActorAnimationRenderer(tmp_path, replace(project, series=changed))
    assert (
        "<script>evil" not in other.scene_html(0, 1, 480, 854)
        and other.cache_key != renderer.cache_key
    )


def test_profile_editor_localization_save_and_error_keep_inputs(tmp_path, qt_application):
    language = ["vi"]

    def localized(key, **kw):
        return translate(language[0], key).format(**kw)

    store = SeriesStore(tmp_path)
    dialog = SeriesDialog(None, store, localized)
    original = dialog.fields["duck"]["name"]
    original.setText("Vịt Báo Mới")
    dialog.name.setText("Bộ phim thử")
    language[0] = "en"
    dialog.retranslate()
    assert dialog.fields["duck"]["name"] is original and original.text() == "Vịt Báo Mới"
    assert dialog.tabs.tabText(1) == "Vịt Báo Mới"
    dialog._save()
    assert dialog.saved and store.load(dialog.saved.id).names["duck"] == "Vịt Báo Mới"
    invalid = SeriesDialog(dialog.saved, store, localized)
    invalid.fields["pig"]["name"].setText("Vịt Báo Mới")
    invalid._save()
    assert not invalid.saved and invalid.status.text()
    language[0] = "vi"
    invalid.retranslate()
    assert "khác nhau" in invalid.status.text()
    invalid.reject()
    dialog.deleteLater()
    invalid.deleteLater()


def test_creation_ui_creates_two_episodes_and_restores_snapshot(tmp_path, qt_application):
    profile = SeriesProfile()
    SeriesStore(tmp_path).save(profile)
    dialog = CreationDialog(tmp_path, Speech(), text)
    try:
        wait(dialog)
        dialog.mode.setCurrentIndex(dialog.mode.findData("animation3d"))
        dialog.series_choice.setCurrentIndex(dialog.series_choice.findData(profile.id))
        assert dialog.episode_new.isEnabled()
        dialog._apply_series(new=True)
        one = dialog.project
        dialog.title.setText("Tập 1 · Chuyện buổi sáng")
        dialog.brief.setPlainText(SCRIPT)
        dialog._save()
        dialog._apply_series(new=True)
        assert dialog.project.episode_number == 2 and not dialog.brief.toPlainText()
        assert dialog.seconds.value() == 60 and dialog.mode.currentData() == "animation3d"
        first = CreationStore(tmp_path).load(one.id)
        assert first.brief == SCRIPT and first.title == "Tập 1 · Chuyện buổi sáng"
        assert first.series == profile and first.episode_number == 1
        dialog.text = lambda key, **kw: translate("en", key).format(**kw)
        dialog.retranslate()
        assert (
            dialog.series_choice.currentData() == profile.id
            and "Episode 2" in dialog.series_note.text()
        )
    finally:
        dialog.reject()
        wait(dialog)
