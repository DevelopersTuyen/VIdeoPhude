"""Regression for cosmetics→music, explicit translated search languages and stale queries."""

import json
import os
import time
from threading import Event
from urllib.parse import parse_qs

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.content import ResearchQuery, ResearchResults, VideoReference
from video_ai_studio.domain.research_match import matches_keywords
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.providers.discovery import IndexedVideoSearch
from video_ai_studio.services import connectivity
from video_ai_studio.services.content import ContentAssistant
from video_ai_studio.storage.config import Settings
from video_ai_studio.storage.content import ContentStore
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.research_dialog import ResearchDialog

YT = "https://www.youtube.com/watch?v=abcdefghijk"
COSMETICS = "Mỹ phẩm phấn nền"
MUSIC = "MỸ MỸ - MỸ MIỀU | DANCE PERFORMANCE VIDEO - YouTube"
MUSIC_SNIPPET = "MỸ MỸ - MỸ MIỀU Stream Audio #MyMieu #MyMy #BNEntertainment"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def policy(monkeypatch):
    policy = connectivity.NetworkPolicy("online")
    monkeypatch.setattr(connectivity, "_policy", policy)
    return policy


def text(key, **params):
    return translate("vi", key).format(**params)


def wait(app, dialog):
    deadline = time.monotonic() + 4
    while dialog.busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert not dialog.busy


@pytest.mark.parametrize(
    "phrase,title,expected",
    [
        (COSMETICS, MUSIC + " " + MUSIC_SNIPPET, False),
        (COSMETICS, "Review mỹ phẩm và phấn nền cho da dầu", True),
        (COSMETICS, "Cách chọn phấn nền", True),
        (COSMETICS, "Mỹ Mỹ #mypham", False),
        ("cosmetics foundation", "MY MY music foundation concert", False),
        ("cosmetics foundation", "Cosmetics foundation review for oily skin", True),
        ("化妆品粉底液", "粉底液测评与化妆教程", True),
        ("化妆品粉底液", "我的音乐舞蹈表演", False),
        ("phỏng vấn xin việc", "Chia sẻ cách phỏng vấn khi xin việc", True),
        ("phỏng vấn xin việc", "Video làm việc tại nhà", False),
        ("#foundation", "Review #foundation for skin", True),
    ],
)
def test_keyword_relevance_is_more_than_one_shared_word(phrase, title, expected):
    assert matches_keywords(phrase, title) is expected


def test_original_query_is_quoted_and_wrong_music_result_is_discarded():
    calls = []

    def request(url, params, headers, cancel):
        calls.append(params)
        return json.dumps(
            {"web": {"results": [{"url": YT, "title": MUSIC, "description": MUSIC_SNIPPET}]}}
        )

    results = IndexedVideoSearch("test-key", request).search(
        ResearchQuery(COSMETICS, ("youtube",)), lambda _: None, Event()
    )
    assert calls[0]["q"].endswith('"' + COSMETICS + '"')
    assert not results.items and results.filtered_count == 1
    assert results.issues == {"youtube": "content.search_irrelevant"}


def test_selected_search_language_uses_translation_not_display_language():
    calls = []

    def request(url, params, headers, cancel):
        calls.append(params)
        return json.dumps(
            {"web": {"results": [{"url": YT, "title": "Cosmetics foundation review"}]}}
        )

    query = ResearchQuery(
        COSMETICS,
        ("youtube",),
        language="vi",
        search_languages=("en",),
        translations=(("en", "cosmetics foundation"),),
    )
    results = IndexedVideoSearch("test-key", request).search(query, lambda _: None, Event())
    assert '"cosmetics foundation"' in calls[0]["q"]
    assert COSMETICS not in calls[0]["q"] and calls[0]["search_lang"] == "en"
    assert results.items[0].url == YT


def test_missing_translation_never_silently_searches_original():
    calls = []
    with pytest.raises(WorkflowError, match="content.translate_required"):
        IndexedVideoSearch("test-key", lambda *a: calls.append(a)).search(
            ResearchQuery(COSMETICS, search_languages=("zh",)), lambda _: None, Event()
        )
    assert calls == []


def test_legacy_broad_variants_cannot_override_the_users_keywords():
    query = ResearchQuery(COSMETICS, variants=("music", "Mỹ Mỹ"))
    assert query.search_phrases() == (("vi", COSMETICS),)
    assert not query.matches(MUSIC)


def test_saved_search_filters_old_off_topic_hits_without_erasing_ideas(tmp_path):
    store = ContentStore(tmp_path)
    item = VideoReference("youtube", YT, MUSIC, MUSIC_SNIPPET)
    store.save_search(ResearchResults(ResearchQuery(COSMETICS, ("youtube",)), [item]))
    store.save_idea(item, "Đã lưu thủ công")
    cache_file = next(store.directory.glob("*.json"))
    original = cache_file.read_bytes()
    loaded = store.history()[0]
    assert not loaded.items and loaded.filtered_count == 1
    assert cache_file.read_bytes() == original and len(store.library()) == 1


class Translator:
    calls = []

    def __init__(self, settings):
        pass

    def translate_query(self, query, languages, report, cancel):
        self.calls.append((query, languages))
        return {
            code: {"vi": COSMETICS, "en": "cosmetics foundation", "zh": "化妆品粉底液"}[code]
            for code in languages
        }


def test_search_click_translates_selected_language_before_request(app, tmp_path):
    calls = []
    Translator.calls = []

    class Search:
        def __init__(self, key):
            pass

        def search(self, query, report, cancel):
            calls.append(query)
            return ResearchResults(query)

    dialog = ResearchDialog(
        tmp_path, text, query=COSMETICS, search_factory=Search, assistant_factory=Translator
    )
    try:
        dialog.search_language.setCurrentIndex(dialog.search_language.findData("zh"))
        dialog.consent.setChecked(True)
        dialog.search_button.click()
        wait(app, dialog)
        assert Translator.calls == [(COSMETICS, ("zh",))]
        assert calls[0].search_phrases() == (("zh", "化妆品粉底液"),)
        assert calls[0].language == "vi"
        assert dialog.translation_inputs["zh"].text() == "化妆品粉底液"
        assert dialog.query_input.text() == COSMETICS
    finally:
        dialog.close()
        dialog.deleteLater()


def test_editing_input_or_search_language_invalidates_old_translations(app, tmp_path):
    dialog = ResearchDialog(tmp_path, text, query=COSMETICS)
    try:
        dialog.search_language.setCurrentIndex(dialog.search_language.findData("en"))
        dialog._set_translations((("en", "cosmetics foundation"),))
        assert dialog._query().translations
        dialog.query_input.setText("Phụ kiện điện thoại")
        assert not dialog._query().translations and not dialog.translation_inputs["en"].text()
        dialog._set_translations((("en", "phone accessories"),))
        dialog.search_language.setCurrentIndex(dialog.search_language.findData("zh"))
        assert not dialog._query().translations
    finally:
        dialog.deleteLater()


def test_search_all_languages_queries_each_and_balances_output():
    calls = []

    def request(url, params, headers, cancel):
        calls.append(params)
        code = params["search_lang"]
        suffix = {"vi": "a", "en": "b", "zh-hans": "c"}[code]
        title = {"vi": COSMETICS, "en": "cosmetics foundation", "zh-hans": "化妆品粉底液"}[code]
        return json.dumps(
            {
                "web": {
                    "results": [
                        {
                            "url": "https://www.youtube.com/watch?v=" + suffix * 10 + str(i),
                            "title": title,
                        }
                        for i in range(4)
                    ]
                }
            }
        )

    query = ResearchQuery(
        COSMETICS,
        ("youtube",),
        limit=3,
        search_languages=("vi", "en", "zh"),
        translations=(("vi", COSMETICS), ("en", "cosmetics foundation"), ("zh", "化妆品粉底液")),
    )
    results = IndexedVideoSearch("test-key", request).search(query, lambda _: None, Event())
    assert len(calls) == 3 and [p["search_lang"] for p in calls] == ["vi", "en", "zh-hans"]
    assert len(results.items) == 3
    assert {parse_qs(item.url.split("?", 1)[1])["v"][0][0] for item in results.items} == {
        "a",
        "b",
        "c",
    }


def test_native_platform_search_uses_the_same_selected_translated_query(app, tmp_path):
    opened = []
    queries = []

    class Search:
        def search(self, query, report, cancel):
            queries.append(query)
            return ResearchResults(query, method="platform_browser")

    dialog = ResearchDialog(
        tmp_path, text, query=COSMETICS, open_url=opened.append, browser_search_factory=Search
    )
    try:
        dialog.search_language.setCurrentIndex(dialog.search_language.findData("en"))
        dialog._set_translations((("en", "cosmetics foundation"),))
        dialog.consent.setChecked(True)
        dialog.native_button.click()
        wait(app, dialog)
        assert not opened
        assert queries[0].search_phrases() == (("en", "cosmetics foundation"),)
    finally:
        dialog.close()
        dialog.deleteLater()


def test_ai_translation_supports_vietnamese_as_target(tmp_path):
    class AI:
        def prepare(self, cancel):
            pass

        def ask(self, instruction, data, schema, cancel):
            assert data["exact_user_keywords"] == "cosmetics foundation"
            assert set(schema["properties"]) == {"vi"}
            return {"vi": COSMETICS}

    values = ContentAssistant(Settings(tmp_path), AI()).translate_query(
        "cosmetics foundation", ("vi",), lambda _: None, Event()
    )
    assert values == {"vi": COSMETICS}


def test_translation_is_kept_when_online_search_fails(app, tmp_path):
    Translator.calls = []

    class Search:
        def __init__(self, key):
            pass

        def search(self, query, report, cancel):
            raise WorkflowError("content.search_failed")

    dialog = ResearchDialog(
        tmp_path, text, query=COSMETICS, search_factory=Search, assistant_factory=Translator
    )
    try:
        dialog.search_language.setCurrentIndex(dialog.search_language.findData("en"))
        dialog.consent.setChecked(True)
        dialog.search_button.click()
        wait(app, dialog)
        assert dialog.translation_inputs["en"].text() == "cosmetics foundation"
        dialog.search_button.click()
        wait(app, dialog)
        assert Translator.calls == [(COSMETICS, ("en",))]
    finally:
        dialog.close()
        dialog.deleteLater()
