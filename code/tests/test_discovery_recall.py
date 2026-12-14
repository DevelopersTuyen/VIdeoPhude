"""Recall regressions from real customer queries; keep unrelated videos excluded."""

import json
import os
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.content import (
    ResearchQuery,
    ResearchResults,
    VideoReference,
    ranked_references,
)
from video_ai_studio.domain.research_match import matches_keywords
from video_ai_studio.domain.workflow import Cancelled, Progress, WorkflowError
from video_ai_studio.providers.discovery import IndexedVideoSearch
from video_ai_studio.providers.research_search import CombinedVideoSearch
from video_ai_studio.services import connectivity
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.research_dialog import ResearchDialog

YT = "https://www.youtube.com/watch?v=abcdefghij"


@pytest.fixture(autouse=True)
def policy(monkeypatch):
    policy = connectivity.NetworkPolicy("online")
    monkeypatch.setattr(connectivity, "_policy", policy)
    return policy


@pytest.mark.parametrize(
    "query,title,expected",
    [
        ("video hài", "Chuyện hài hước cuối tuần", True),
        ("video hài", "Tình huống cười ra nước mắt #funny", True),
        ("video hài", "#hai_huoc #funnyvideo", True),
        ("video hài", "Hai người đi làm video về Hà Nội", False),
        ("phấn phủ", "#phanphumenow #makeup", True),
        ("phấn phủ", "Loose powder review for oily skin", True),
        ("phấn phủ", "散粉测评", True),
        ("phấn phủ", "Review phấn nền và kem chống nắng", False),
        ("phấn phủ", "Phan Phương hát nhạc trẻ", False),
        ("video ai", "When I used AI to create a cat video", True),
        ("video ai", "Mèo đi làm #aivideo", True),
        ("video ai", "AI animation funny cat", True),
        ("video ai", "Veo 3 tạo cảnh hoàng hôn", True),
        ("video ai", "Ai là người làm video này?", False),
        ("video ai", "Video ai cũng xem mỗi ngày", False),
        ("video phỏng vấn", "Kinh nghiệm phỏng vấn xin việc", True),
        ("AI视频", "搞笑视频合集", False),
        ("AI视频", "AI猫咪开车", True),
        ("人工智能视频", "人工智能猫咪短片", True),
        ("搞笑视频", "视频剪辑教程", False),
        ("搞笑视频", "猫咪搞笑合集", True),
        ("手工视频", "手工折纸教程", True),
        ("手工视频", "视频拍摄教程", False),
        ("定妆粉", "定妆喷雾测评", False),
        ("Mỹ phẩm phấn nền", "MỸ MỸ - MỸ MIỀU dance performance video", False),
    ],
)
def test_customer_keyword_intents_and_near_misses(query, title, expected):
    assert matches_keywords(query, title) is expected


def test_translation_cannot_rescue_a_video_matching_only_the_generic_word():
    query = ResearchQuery(
        "video ai", ("youtube",), search_languages=("zh",), translations=(("zh", "AI视频"),)
    )
    assert query.score("搞笑视频合集") == 0
    assert not query.matches("搞笑视频合集")


def test_rank_titles_ahead_of_snippets_and_ai_content_ahead_of_tutorials():
    query = ResearchQuery("video ai", ("youtube",))
    snippet_only = VideoReference("youtube", YT + "0", "Mèo đi làm", "AI animation #aivideo")
    tutorial = VideoReference("youtube", YT + "1", "Làm Chủ Video AI Cho Người Mới")
    content = VideoReference("youtube", YT + "2", "Khi tôi cố gắng dùng AI làm video")
    wrong = VideoReference("youtube", YT + "3", "Video ai cũng xem")
    ranked = ranked_references(query, [snippet_only, tutorial, content, wrong, content])
    assert ranked == [content, tutorial, snippet_only]


def test_short_rss_result_does_not_stop_relaxed_search_or_count_duplicates():
    calls = []

    def request(url, params, headers, cancel):
        calls.append(params["q"])
        rows = [(YT + "0", "Phấn phủ Menow")]
        if '"' not in params["q"]:
            rows += [(YT + "1", "Review phấn phủ")]
        return (
            "<rss><channel>"
            + "".join(
                f"<item><link>{url}</link><title>{title}</title></item>" for url, title in rows
            )
            + "</channel></rss>"
        )

    result = IndexedVideoSearch(requester=request, browser_fallback=None).search(
        ResearchQuery("phấn phủ", ("youtube",), limit=2), lambda _: None, Event()
    )
    assert len(result.items) == 2 and len(calls) == 2
    assert '"phấn phủ"' in calls[0] and '"' not in calls[1]
    assert all("youtube.com/watch" in call for call in calls)


def test_rss_error_still_uses_browser_and_keeps_actual_source():
    calls = []

    def blocked(*_):
        raise WorkflowError("content.search_blocked")

    def browser(term, language, cancel, **filters):
        calls.append(term)
        return [
            {"url": YT + "0", "title": "Chuyện hài hước"}
        ], "https://www.bing.com/search?q=comedy"

    result = IndexedVideoSearch(requester=blocked, browser_fallback=browser).search(
        ResearchQuery("video hài", ("youtube",)), lambda _: None, Event()
    )
    assert len(result.items) == 1 and len(calls) == 1 and not result.issues
    assert result.items[0].source_url.startswith("https://www.bing.com/")
    assert any(attempt["error"] for attempt in result.attempts)


def test_brave_paginates_only_when_more_results_and_keeps_secret_out_of_evidence():
    offsets = []

    def request(url, params, headers, cancel):
        offset = params["offset"]
        offsets.append(offset)
        return json.dumps(
            {
                "query": {"more_results_available": offset == 0},
                "web": {
                    "results": [
                        {
                            "url": YT + str(offset),
                            "title": "Phấn phủ",
                            "extra_snippets": ["#phanphu"],
                        }
                    ]
                },
            }
        )

    result = IndexedVideoSearch("test-secret", request).search(
        ResearchQuery("phấn phủ", ("youtube",), limit=2), lambda _: None, Event()
    )
    assert offsets == [0, 1] and len(result.items) == 2
    assert "test-secret" not in json.dumps(result.to_dict())
    assert result.items[0].hashtags == ("#phanphu",)


def test_combined_supplements_only_short_platforms_and_streams_before_completion():
    calls, events = [], []

    class Platform:
        def search(self, query, report, cancel):
            calls.append(("platform", query.platforms))
            result = ResearchResults(
                query,
                [VideoReference("youtube", YT + "0", "Chuyện hài hước")],
                {"tiktok": "content.platform_login"},
            )
            report(Progress("research", percent=40, params={"research_results": result.to_dict()}))
            report(Progress("research", "done", 100))
            return result

    class Index:
        def __init__(self, key):
            assert not key

        def search(self, query, report, cancel):
            calls.append(("index", query.platforms))
            return ResearchResults(
                query,
                [
                    VideoReference(
                        "tiktok",
                        "https://www.tiktok.com/@sample/video/1234567890123456789",
                        "#haihuoc #funny",
                    )
                ],
            )

    result = CombinedVideoSearch(platform_factory=Platform, index_factory=Index).search(
        ResearchQuery("video hài", ("youtube", "tiktok"), limit=1), events.append, Event()
    )
    assert calls == [("platform", ("youtube", "tiktok")), ("index", ("tiktok",))]
    assert len(result.items) == 2 and not result.issues and result.method == "combined"
    assert any(event.params.get("research_results", {}).get("items") for event in events[:-1])
    assert events[-1].percent == 100 and all(e.percent < 100 for e in events[:-1])
    assert [e.percent for e in events] == sorted(e.percent for e in events)


@pytest.mark.parametrize(
    "error",
    [
        WorkflowError("network.offline"),
        WorkflowError("content.browser_cleanup_failed"),
        Cancelled(),
    ],
)
def test_combined_never_recovers_after_cancel_offline_or_failed_cleanup(error):
    calls, events = [], []

    class Platform:
        def search(self, *args):
            raise error

    with pytest.raises(type(error)):
        CombinedVideoSearch(
            platform_factory=Platform, index_factory=lambda key: calls.append(key)
        ).search(ResearchQuery("phấn phủ"), events.append, Event())
    assert not calls and not any(e.percent == 100 for e in events)


def test_research_score_column_counts_and_language_change_are_in_place(tmp_path):
    app = QApplication.instance() or QApplication([])
    language = ["vi"]

    def text(key, **params):
        return translate(language[0], key).format(**params)

    dialog = ResearchDialog(tmp_path, text)
    try:
        result = ResearchResults(
            ResearchQuery("video hài", ("youtube",)),
            [VideoReference("youtube", YT + "0", "Chuyện hài hước")],
        )
        dialog._searched(result)
        table = dialog.table
        assert table.columnCount() == 5 and table.item(0, 4).text() == "85/100"
        assert "YouTube: 1/10 video" in dialog.status.text()
        language[0] = "en"
        dialog.retranslate()
        assert dialog.table is table and table.horizontalHeaderItem(4).text() == "Keyword match"
        assert "not a video-content accuracy" in table.item(0, 4).toolTip()
        cached = ResearchResults.from_dict(result.to_dict())
        assert cached.items == result.items
    finally:
        dialog.close()
        dialog.deleteLater()
        app.processEvents()
