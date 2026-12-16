"""Discovery navigation, explicit permission persistence and offline history."""

import json
import time
from threading import get_ident

import pytest

from video_ai_studio.domain.content import ResearchQuery, ResearchResults, VideoReference
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.content import ContentStore
from video_ai_studio.ui.i18n import DISCOVERY_SIMPLE_TEXT, translate
from video_ai_studio.ui.research_dialog import ResearchDialog


@pytest.fixture
def app(qt_application):
    from PySide6.QtWidgets import QApplication

    return QApplication.instance()


def text(language="vi"):
    return lambda key, **params: translate(language, key).format(**params)


def reference(identifier="abcdefghijk", title="Video hài"):
    return VideoReference("youtube", "https://www.youtube.com/watch?v=" + identifier, title)


def wait(app, dialog):
    end = time.monotonic() + 4
    while dialog.busy and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert not dialog.busy


def test_preferences_are_bounded_and_separate_from_search_history(tmp_path):
    store = ContentStore(tmp_path)
    store.save_search_preferences(
        {
            "platforms": ["youtube", "youtube"],
            "country": "CN",
            "language": "vi",
            "search_language": "zh",
            "days": 7,
            "limit": 15,
            "allowed_platforms": ["youtube"],
            "query": "private text",
            "brave_key": "secret",
        }
    )
    prefs = store.search_preferences()
    assert prefs["platforms"] == ["youtube"] and prefs["limit"] == 15
    assert "query" not in prefs and "brave_key" not in prefs
    assert not store.history()
    store.preferences_path.write_text("broken", encoding="utf8")
    assert store.search_preferences() == {}


@pytest.mark.parametrize(
    "data",
    [
        [],
        None,
        {"allowed_platforms": [["youtube"]]},
        {"platforms": [None]},
        {"limit": True, "days": True},
        {"country": [], "language": "ru", "limit": 999},
    ],
)
def test_bad_preferences_cannot_grant_permission(data, tmp_path):
    store = ContentStore(tmp_path)
    store.preferences_path.parent.mkdir(parents=True)
    store.preferences_path.write_text(json.dumps(data), encoding="utf8")
    assert store.search_preferences() == {}


def test_preferences_restore_without_network_or_implicit_permission(app, tmp_path):
    dialog = ResearchDialog(tmp_path, text())
    try:
        assert dialog.filters_panel.isHidden() and dialog.stop_button.isHidden()
        assert dialog.idea_details.isHidden() and not dialog.search_button.isEnabled()
        dialog.platforms["tiktok"].setChecked(False)
        dialog.search_language.setCurrentIndex(dialog.search_language.findData("zh"))
        dialog.period.setCurrentIndex(dialog.period.findData(7))
        dialog.limit.setValue(6)
        dialog.consent.setChecked(True)
    finally:
        dialog.close()
    reopened = ResearchDialog(tmp_path, text())
    try:
        assert reopened._query().platforms == ("youtube",)
        assert reopened._query().search_languages == ("zh",)
        assert reopened.period.currentData() == 7 and reopened.limit.value() == 6
        assert not reopened.consent.isChecked() and not reopened.busy
    finally:
        reopened.close()


def test_remember_permission_scoped_revocable_and_not_shared_with_new_platform(app, tmp_path):
    first = ResearchDialog(tmp_path, text())
    first.platforms["tiktok"].setChecked(False)
    first.consent.setChecked(True)
    first.remember_consent.setChecked(True)
    first.close()
    second = ResearchDialog(tmp_path, text())
    try:
        assert second.consent.isChecked() and second.remember_consent.isChecked()
        assert second.search_button.isEnabled()
        assert not second.busy
        second.platforms["douyin"].setChecked(True)
        assert not second.consent.isChecked() and not second.remember_consent.isChecked()
        assert not ContentStore(tmp_path).search_preferences()["allowed_platforms"]
        second.consent.setChecked(True)
        second.remember_consent.setChecked(True)
        second.consent.setChecked(False)
        assert not ContentStore(tmp_path).search_preferences()["allowed_platforms"]
    finally:
        second.close()
    third = ResearchDialog(tmp_path, text())
    assert not third.consent.isChecked() and not third.busy
    third.close()


def test_tabs_show_cached_items_without_changing_search_or_running_providers(app, tmp_path):
    store = ContentStore(tmp_path)
    old = ResearchResults(ResearchQuery("old", ("youtube",)), [reference(title="Old")])
    store.save_search(old)
    store.save_idea(reference("12345678901", "Saved"), "my note")
    dialog = ResearchDialog(tmp_path, text(), query="new keywords")
    current = ResearchResults(ResearchQuery("current", ("youtube",)), [reference(title="Current")])
    try:
        dialog._searched(current)
        table = dialog.table
        dialog.view_tabs.setCurrentIndex(1)
        assert dialog.table.item(0, 1).text() == "Saved"
        assert dialog.idea_details.isHidden() is False and dialog.notes.text() == "my note"
        dialog.view_tabs.setCurrentIndex(2)
        assert dialog.table.item(0, 1).text() == "Old"
        assert dialog.query_input.text() == "new keywords"
        dialog.view_tabs.setCurrentIndex(0)
        assert dialog.table is table and dialog.table.item(0, 1).text() == "Current"
        assert not dialog.busy and dialog.query_input.text() == "new keywords"
        dialog.text = text("en")
        dialog.retranslate()
        assert dialog.view_tabs.tabText(1) == "Saved"
        assert dialog.task_button.text() == "Process video"
        copy_action = next(
            a for a in dialog.more_button.menu().actions() if a.text() == "Copy link"
        )
        copy_action.trigger()
        from PySide6.QtWidgets import QApplication

        assert QApplication.clipboard().text() == reference().url
        assert dialog.table is table and dialog.table.rowCount() == 1
    finally:
        dialog.close()


def test_search_one_click_with_saved_permission_original_keywords_and_worker(app, tmp_path):
    calls = []
    main_thread = get_ident()

    class Search:
        def __init__(self, key):
            pass

        def search(self, query, report, cancel):
            calls.append((query, get_ident()))
            return ResearchResults(query, [reference()], {"douyin": "content.platform_login"})

    store = ContentStore(tmp_path)
    store.save_search_preferences(
        {"platforms": ["youtube", "douyin"], "allowed_platforms": ["youtube", "douyin"]}
    )
    dialog = ResearchDialog(tmp_path, text(), query="video hài", search_factory=Search)
    try:
        assert dialog.login_box.isHidden() and not calls
        dialog.search_button.click()
        assert dialog.stop_button.isHidden() is False and not dialog.view_tabs.isEnabled()
        wait(app, dialog)
        assert len(calls) == 1 and calls[0][1] != main_thread
        assert calls[0][0].text == "video hài" and not calls[0][0].search_languages
        assert dialog.login_box.isHidden() is False
        assert dialog.login_rows["douyin"][3].isEnabled()
        assert dialog.login_rows["douyin"][2].isHidden()
        assert "Chưa đăng nhập" in dialog.login_rows["douyin"][1].text()
        assert dialog.table.rowCount() == 1 and dialog.stop_button.isHidden()
        urls = []
        dialog.selected_video.connect(urls.append)
        dialog.task_button.click()
        assert urls == [reference().url]
        dialog.idea_button.click()
        assert reference().identity in store.library()
        network_policy().set_mode("offline")
        dialog.refresh()
        assert not dialog.search_button.isEnabled() and not dialog.task_button.isEnabled()
        dialog.view_tabs.setCurrentIndex(1)
        assert dialog.table.rowCount() == 1 and dialog.copy_button.isEnabled()
        assert len(calls) == 1
    finally:
        dialog.close()


def test_empty_history_does_not_leave_search_result_as_history(app, tmp_path):
    dialog = ResearchDialog(tmp_path, text(), query="keep this")
    try:
        dialog._searched(ResearchResults(ResearchQuery("one", ("youtube",)), [reference()]))
        dialog.view_tabs.setCurrentIndex(2)
        assert dialog.table.rowCount() == 0 and "Chưa có" in dialog.status.text()
        dialog.view_tabs.setCurrentIndex(0)
        assert dialog.table.rowCount() == 1 and dialog.query_input.text() == "keep this"
        assert set(DISCOVERY_SIMPLE_TEXT["vi"]) == set(DISCOVERY_SIMPLE_TEXT["en"])
    finally:
        dialog.close()
