"""Content generation, grounded links, cache, cancellation and offline UI regressions."""

import copy
import csv
import io
import json
import os
import time
from dataclasses import replace
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.content import (
    ResearchQuery,
    ResearchResults,
    VideoReference,
    video_url,
)
from video_ai_studio.domain.workflow import (
    Cancelled,
    ClipOptions,
    JobResult,
    Options,
    Segment,
    VideoInfo,
    WorkflowError,
)
from video_ai_studio.providers.discovery import IndexedVideoSearch, references, rss_rows
from video_ai_studio.services import connectivity
from video_ai_studio.services.content import (
    ContentAssistant,
    posting_segments,
    proposal_identity,
    read_proposal,
    split_text,
    transcript_text,
)
from video_ai_studio.storage.config import Settings
from video_ai_studio.storage.content import ContentStore
from video_ai_studio.ui.i18n import TRANSLATIONS, translate
from video_ai_studio.ui.publish_dialog import PublishDialog
from video_ai_studio.ui.research_dialog import ResearchDialog, csv_text

YOUTUBE = "https://www.youtube.com/watch?v=abcdefghijk"
TIKTOK = "https://www.tiktok.com/@demo/video/1234567890123456789"
PROPOSAL = {
    "summary": "Một cuộc phỏng vấn xin việc.",
    "audience": "Người học tiếng Trung",
    "topics": ["Phỏng vấn", "Học tiếng Trung"],
    "variants": [
        {
            "title": "Phỏng vấn thành công",
            "caption": "Một tình huống phỏng vấn.",
            "hook": "Bạn sẽ trả lời thế nào?",
            "cta": "Chia sẻ câu trả lời của bạn.",
            "hashtags": ["#hoctiengtrung", "#phongvan"],
        }
        for _ in range(3)
    ],
}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def policy(monkeypatch):
    p = connectivity.NetworkPolicy("online")
    monkeypatch.setattr(connectivity, "_policy", p)
    return p


def text(language="vi"):
    return lambda key, **params: translate(language, key).format(**params)


def result(tmp_path, segments=None):
    source = tmp_path / "video.mp4"
    source.write_bytes(b"source")
    return JobResult(
        VideoInfo(YOUTUBE, "Tiêu đề cũ", 30),
        Options(),
        tmp_path,
        source,
        segments=segments or [Segment(1, 1, 5, "原文", "Nội dung đã chỉnh sửa.")],
    )


class FakeAI:
    def __init__(self, answer=None):
        self.calls = []
        self.answer = answer

    def prepare(self, cancel):
        if cancel.is_set():
            raise Cancelled()

    def ask(self, instruction, data, schema, cancel):
        if cancel.is_set():
            raise Cancelled()
        self.calls.append(data)
        return copy.deepcopy(
            self.answer
            if self.answer is not None
            else PROPOSAL
            if "variants" in schema["properties"]
            else {"summary": "Tóm tắt đầy đủ."}
        )


@pytest.mark.parametrize(
    "platform,url,expected",
    [
        ("youtube", "https://youtu.be/abcdefghijk?si=x", YOUTUBE),
        ("youtube", "https://www.youtube.com/shorts/abcdefghijk", YOUTUBE),
        (
            "douyin",
            "https://www.douyin.com/jingxuan?modal_id=123456",
            "https://www.douyin.com/video/123456",
        ),
        ("tiktok", TIKTOK + "?tracking=x", TIKTOK),
        (
            "rednote",
            "https://www.rednote.com/discovery/item/6b065cbc000000002a024fb4?xsec_token=abc&type=video&tracking=x",
            "https://www.rednote.com/discovery/item/6b065cbc000000002a024fb4?xsec_token=abc&type=video",
        ),
    ],
)
def test_normalize_actual_video_links(platform, url, expected):
    assert video_url(url, platform) == expected


@pytest.mark.parametrize(
    "url",
    [
        "https://youtube.com.evil.test/watch?v=abcdefghijk",
        "http://www.youtube.com/watch?v=abcdefghijk",
        "https://user:secret@www.youtube.com/watch?v=abcdefghijk",
        "https://www.youtube.com:444/watch?v=abcdefghijk",
        "https://www.youtube.com/results?q=abc",
        "javascript:alert(1)",
        "file:///C:/secret",
    ],
)
def test_reject_invalid_search_links(url):
    assert video_url(url, "youtube") is None


def test_full_text_chunking_no_middle_loss():
    value = "A" * 6000 + "MIDDLE" + "Z" * 8000
    assert "".join(split_text(value)) == value


def test_proposal_latest_text_cache_and_revision(tmp_path):
    r = result(tmp_path)
    ai = FakeAI()
    assistant = ContentAssistant(Settings(tmp_path), ai)
    data = assistant.propose(r, "tiktok", "vi", "Học tiếng", lambda _: None, Event())
    assert ai.calls[-1]["subtitles_or_summaries"] == ["Nội dung đã chỉnh sửa.\n"]
    assert data["hashtags_status"] == "suggested_not_verified_trending"
    assert read_proposal(r, "tiktok", "vi", "Học tiếng")["summary"] == data["summary"]
    r.segments = [replace(r.segments[0], text="Một bản sửa mới.")]
    assert read_proposal(r, "tiktok", "vi", "Học tiếng") is None
    files = list((tmp_path / "publish" / "ai").glob("*-transcript.txt"))
    assert files[0].read_text(encoding="utf8") == "Nội dung đã chỉnh sửa.\n"


def test_all_long_transcript_parts_represented(tmp_path):
    r = result(tmp_path, [Segment(1, 0, 25, "", "A" * 6000 + "MIDDLE" + "Z" * 7000)])
    ai = FakeAI()
    ContentAssistant(Settings(tmp_path), ai).propose(r, "tiktok", "vi", "", lambda _: None, Event())
    assert "".join(c["subtitles"] for c in ai.calls[:-1]) == transcript_text(r.segments)
    assert len(ai.calls) == 4


def test_posting_text_matches_trimmed_video(tmp_path):
    r = result(
        tmp_path,
        [
            Segment(1, 0, 3, "", "Bỏ đầu"),
            Segment(2, 4, 8, "", "Giữ"),
            Segment(3, 10, 12, "", "Bỏ cuối"),
        ],
    )
    r.options = replace(r.options, clip=ClipOptions(4, 9))
    assert transcript_text(posting_segments(r)) == "Giữ\n"
    assert posting_segments(r)[0].start == 0


def test_cancel_does_not_commit_proposal(tmp_path):
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        ContentAssistant(Settings(tmp_path), FakeAI()).propose(
            result(tmp_path), "tiktok", "vi", "", lambda _: None, cancel
        )
    assert not (tmp_path / "publish" / "ai").exists()


@pytest.mark.parametrize("answer", [{}, {"summary": ""}, PROPOSAL | {"variants": []}])
def test_invalid_ai_never_saves_partial_post(tmp_path, answer):
    with pytest.raises(WorkflowError):
        ContentAssistant(Settings(tmp_path), FakeAI(answer)).propose(
            result(tmp_path), "tiktok", "vi", "", lambda _: None, Event()
        )
    assert not list(tmp_path.rglob("*-transcript.txt"))


def test_search_partial_failures_grounded_urls_and_no_fake_counts():
    calls = []

    def request(url, params, headers, cancel):
        calls.append((url, params, headers))
        if "douyin" in params["q"]:
            raise WorkflowError("content.search_blocked")
        return json.dumps(
            {
                "web": {
                    "results": [
                        {"title": "Phỏng vấn #learn", "url": YOUTUBE, "description": "#chinese"},
                        {"title": "Duplicate", "url": YOUTUBE},
                        {
                            "title": "Fake",
                            "url": "https://youtube.com.evil.test/watch?v=abcdefghijk",
                        },
                    ]
                }
            }
        )

    search = IndexedVideoSearch("test-secret", request)
    r = search.search(
        ResearchQuery("phỏng vấn", ("youtube", "douyin"), days=7), lambda _: None, Event()
    )
    assert len(r.items) == 1 and r.items[0].url == YOUTUBE
    assert r.items[0].views is None and r.items[0].published_at == ""
    assert r.items[0].hashtags == ("#learn", "#chinese")
    assert r.issues == {"douyin": "content.search_blocked"}
    assert calls[0][1]["freshness"] == "pw" and "test-secret" not in r.items[0].source_url


def test_search_offline_never_calls_provider(policy):
    policy.set_mode("offline")

    def fail(*_):
        pytest.fail("Network request must not run offline")

    with pytest.raises(WorkflowError, match="network.offline"):
        IndexedVideoSearch(requester=fail).search(ResearchQuery("abc"), lambda _: None, Event())


def test_rss_missing_fields_and_html_sanitization():
    rows = rss_rows("<rss><channel><item><title>Title</title></item></channel></rss>")
    assert references(rows, "youtube", "https://www.bing.com") == []
    assert (
        references(
            [{"url": YOUTUBE, "title": "<b>Title</b>", "description": "<i>#abc</i>"}],
            "youtube",
            "search",
        )[0].title
        == "Title"
    )


def test_history_library_roundtrip_and_credentials_not_plaintext(tmp_path):
    store = ContentStore(tmp_path)
    item = VideoReference("youtube", YOUTUBE, "Tiếng Trung #learn")
    r = ResearchResults(ResearchQuery("Tiếng Trung", ("youtube",)), [item])
    store.save_search(r)
    loaded = store.history()[0]
    assert loaded.cached and loaded.items[0] == item
    store.save_idea(item, "Ghi chú", "doing")
    store.save_idea(replace(item, title="Sửa"), "Mới", "done")
    assert len(store.library()) == 1 and store.library()[item.identity]["state"] == "done"
    if os.name == "nt":
        store.save_key("a-test-secret-never-real")
        assert store.key() == "a-test-secret-never-real"
        assert b"a-test-secret-never-real" not in store.credentials.path.read_bytes()
        store.save_key("")
        assert store.key() == ""
    store.remove_idea(item.identity)
    assert store.library() == {}


def test_csv_unicode_and_formula_escape():
    value = csv_text([VideoReference("youtube", YOUTUBE, '=HYPERLINK("evil")')])
    rows = list(csv.reader(io.StringIO(value)))
    assert rows[1][1].startswith("'=")


def test_content_translations_complete_and_vietnamese_not_damaged():
    keys = {k for k in TRANSLATIONS["vi"] if k.startswith("content.")}
    assert keys == {k for k in TRANSLATIONS["en"] if k.startswith("content.")}
    assert translate("vi", "content.explore") == "Khám phá"
    assert all("?" not in TRANSLATIONS["vi"][k] for k in keys)


def test_publish_apply_is_explicit_preserves_typed_draft(app, tmp_path):
    dialog = PublishDialog(result(tmp_path), text(), root=tmp_path)
    try:
        dialog.caption_input.setPlainText("Khách đang soạn")
        dialog._proposal = copy.deepcopy(PROPOSAL)
        dialog._show_proposal()
        assert dialog.caption_input.toPlainText() == "Khách đang soạn"
        dialog.apply_button.click()
        assert "Phỏng vấn thành công" in dialog.caption_input.toPlainText()
        dialog.save_button.click()
        assert (tmp_path / "publish" / "tiktok.txt").is_file()
        before = dialog.caption_input.toPlainText()
        dialog._text = text("en")
        dialog.retranslate()
        assert dialog.generate_button.text() == "Generate post ideas"
        assert dialog.caption_input.toPlainText() == before
    finally:
        dialog.deleteLater()


def test_research_ui_offline_library_and_in_place_language(app, tmp_path, policy):
    item = VideoReference("youtube", YOUTUBE, "Bài học #learn", hashtags=("#learn",))
    ContentStore(tmp_path).save_idea(item, "Ghi chú")
    policy.set_mode("offline")
    dialog = ResearchDialog(tmp_path, text())
    try:
        dialog._show_library()
        assert dialog.table.rowCount() == 1
        assert not dialog.search_button.isEnabled() and not dialog.open_button.isEnabled()
        assert dialog.copy_button.isEnabled() and dialog.export_button.isEnabled()
        table = dialog.table
        dialog.text = text("en")
        dialog.retranslate()
        assert dialog.table is table and dialog.windowTitle() == "Discover"
        assert "Saved" not in dialog.table.item(0, 1).text()
    finally:
        dialog.deleteLater()


def test_background_cancel_close_waits_for_worker(app, tmp_path):
    dialog = ResearchDialog(tmp_path, text())
    delivered = []

    def task(report, cancel):
        while not cancel.wait(0.005):
            pass
        raise Cancelled()

    dialog.show()
    dialog.run_task(task, delivered.append)
    assert dialog.busy
    dialog.reject()
    assert dialog._pending_close and dialog.busy
    end = time.monotonic() + 3
    while dialog.busy and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert not dialog.busy and not delivered and not dialog.isVisible()
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_ai_explanation_cannot_inject_new_result(tmp_path):
    r = ResearchResults(
        ResearchQuery("abc", ("youtube",)), [VideoReference("youtube", YOUTUBE, "Title")]
    )
    ai = FakeAI({"results": [{"id": 999, "reason": "Invented"}]})
    with pytest.raises(WorkflowError):
        ContentAssistant(Settings(tmp_path), ai).explain(r, lambda _: None, Event())
    assert not r.explanations


def test_query_fingerprint_changes_platform_language_and_audience(tmp_path):
    r = result(tmp_path)
    values = {
        proposal_identity(r, *args)
        for args in [
            ("tiktok", "vi", ""),
            ("facebook_page", "vi", ""),
            ("tiktok", "en", ""),
            ("tiktok", "vi", "New audience"),
        ]
    }
    assert len(values) == 4


def test_finished_pipeline_commits_transcript_and_updated_edits(tmp_path):
    from test_pipeline import StubDownloader, StubTranscriber, StubTranslator

    from video_ai_studio.services.pipeline import Pipeline

    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    r = pipeline.run(
        VideoInfo(YOUTUBE, "Title", 3), Options(embed_subtitles=False), lambda _: None, Event()
    )
    path = r.json_path.parent / "transcript.txt"
    assert path.read_text(encoding="utf8") == "Xin chào\nTạm biệt\n"
    updated = pipeline.save_edits(
        r, [replace(r.segments[0], text="Đã chỉnh lại")], lambda _: None, Event()
    )
    assert (updated.json_path.parent / "transcript.txt").read_text(
        encoding="utf8"
    ) == "Đã chỉnh lại\n"
    assert path.read_text(encoding="utf8") == "Xin chào\nTạm biệt\n"


def test_invented_ai_url_retries_then_never_saves(tmp_path):
    bad = copy.deepcopy(PROPOSAL)
    bad["variants"][0]["cta"] = "Visit https://invented.test/video"
    ai = FakeAI(bad)
    with pytest.raises(WorkflowError, match="content.invalid_ai"):
        ContentAssistant(Settings(tmp_path), ai).propose(
            result(tmp_path), "tiktok", "vi", "", lambda _: None, Event()
        )
    assert len(ai.calls) == 2
    assert not list(tmp_path.rglob("*-posts.txt"))


def test_public_search_browser_fallback_keeps_source_and_filters():
    calls = []

    def request(url, params, headers, cancel):
        return "<rss><channel></channel></rss>" if "format" in params else "<html></html>"

    def browser(term, language, cancel, **kwargs):
        calls.append((term, language, kwargs))
        return [
            {"url": YOUTUBE, "title": "Learn #chinese"}
        ], "https://www.google.com/search?q=learn"

    r = IndexedVideoSearch(requester=request, browser_fallback=browser).search(
        ResearchQuery("learn", ("youtube",), country="VN", days=30), lambda _: None, Event()
    )
    assert len(r.items) == 1 and r.items[0].source_url.startswith("https://www.google.com/")
    assert calls[0][2] == {"days": 30, "country": "VN"}


def test_no_cross_platform_link_or_ai_generated_row_can_enter_results():
    assert references([{"url": YOUTUBE, "title": "YouTube result"}], "tiktok", "search") == []


def test_shared_item_identity_deduplicates_rednote_domains(tmp_path):
    store = ContentStore(tmp_path)
    first = VideoReference(
        "rednote", "https://www.rednote.com/discovery/item/6b065cbc000000002a024fb4", "Title"
    )
    second = replace(first, url="https://www.xiaohongshu.com/explore/6b065cbc000000002a024fb4")
    assert first.identity == second.identity
    store.save_idea(first)
    store.save_idea(second)
    assert len(store.library()) == 1


def test_ai_explanation_batches_all_results_and_keeps_grounded_links(tmp_path):
    items = [
        VideoReference("douyin", f"https://www.douyin.com/video/{i + 10000}", f"Title {i}")
        for i in range(17)
    ]
    results = ResearchResults(ResearchQuery("abc", ("douyin",)), items)

    class BatchAI(FakeAI):
        def ask(self, instruction, data, schema, cancel):
            self.calls.append(data)
            return {
                "results": [
                    {
                        "id": row["id"],
                        "reason": "Liên quan chủ đề",
                        "translated_title": "Tiêu đề dịch",
                    }
                    for row in data["results"]
                ]
            }

    ai = BatchAI()
    explained = ContentAssistant(Settings(tmp_path), ai).explain(results, lambda _: None, Event())
    assert len(ai.calls) == 5
    assert len(explained.explanations) == len(explained.translated_titles) == 17
    assert explained.items == items and not results.explanations


def test_search_dialog_consent_and_partial_results_with_fake_provider(app, tmp_path):
    calls = []

    class Search:
        def __init__(self, key):
            pass

        def search(self, query, report, cancel):
            calls.append(query)
            return ResearchResults(
                query,
                [VideoReference("youtube", YOUTUBE, "Title #learn", hashtags=("#learn",))],
                {"douyin": "content.search_blocked"},
            )

    dialog = ResearchDialog(tmp_path, text(), query="learn", search_factory=Search)
    try:
        dialog._search()
        assert not calls and "Tích cho phép" in dialog.status.text()
        dialog.platforms["youtube"].setChecked(True)
        dialog.platforms["douyin"].setChecked(True)
        dialog.consent.setChecked(True)
        dialog.search_button.click()
        end = time.monotonic() + 3
        while dialog.busy and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        assert not dialog.busy and len(calls) == 1
        assert dialog.table.rowCount() == 1 and "Douyin" in dialog.status.text()
        copied = []
        dialog.selected_hashtags.connect(copied.append)
        dialog.tags_button.click()
        assert copied == [("#learn",)]
        assert "https://" not in QApplication.clipboard().text()
    finally:
        dialog.close()
        dialog.deleteLater()


def test_main_window_research_link_starts_new_source_and_keeps_editor_draft(app, tmp_path):
    from PySide6.QtCore import QSettings, QTimer
    from test_pipeline import StubDownloader, StubTranscriber, StubTranslator

    from video_ai_studio.services.pipeline import Pipeline
    from video_ai_studio.ui.main_window import MainWindow

    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    window = MainWindow(
        settings, pipeline=Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    )
    seen = []

    def choose():
        dialog = window._research_dialog
        seen.append(dialog)
        dialog._searched(
            ResearchResults(
                ResearchQuery("learn", ("youtube",)), [VideoReference("youtube", YOUTUBE, "Title")]
            )
        )
        dialog.task_button.click()

    QTimer.singleShot(0, choose)
    try:
        window.research_button.click()
        assert isinstance(seen[0], ResearchDialog)
        assert window.source_input.text() == YOUTUBE
        assert window._result is None
    finally:
        window.close()
        end = time.monotonic() + 4
        while window._tasks and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_publish_uses_unsaved_editor_text_without_reexport(app, tmp_path):
    from PySide6.QtCore import QSettings, QTimer
    from test_pipeline import StubDownloader, StubTranscriber, StubTranslator

    from video_ai_studio.services.pipeline import Pipeline
    from video_ai_studio.ui.main_window import MainWindow

    window = MainWindow(
        QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat),
        pipeline=Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator()),
    )
    window._result = result(tmp_path)
    window._populate_editor()
    window.pages.setCurrentWidget(window.result_page)
    window.editor.item(0, 3).setText("Phụ đề đang sửa chưa xuất lại")
    seen = []

    def close():
        dialog = window._publish_dialog
        seen.append(dialog._result.segments[0].text)
        dialog.reject()

    QTimer.singleShot(0, close)
    try:
        window._open_publish()
        assert seen == ["Phụ đề đang sửa chưa xuất lại"]
        assert window._result.segments[0].text != seen[0]
    finally:
        window.close()
        end = time.monotonic() + 4
        while window._tasks and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_brave_actual_invalid_token_http_422_is_actionable(monkeypatch):
    import httpx

    from video_ai_studio.providers.discovery import fetch

    original = httpx.AsyncClient
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            422, json={"type": "ErrorResponse", "error": {"code": "SUBSCRIPTION_TOKEN_INVALID"}}
        )
    )
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: original(transport=transport, **kwargs)
    )
    with pytest.raises(WorkflowError, match="content.search_auth"):
        fetch(
            "https://api.search.brave.com/res/v1/web/search",
            {"q": "test"},
            {"X-Subscription-Token": "not-a-real-key"},
            Event(),
        )


def test_keyword_expansion_rejects_vietnamese_in_chinese_field(tmp_path):
    ai = FakeAI({"zh": "Học tiếng Trung", "en": "Learn Chinese"})
    with pytest.raises(WorkflowError, match="content.invalid_ai"):
        ContentAssistant(Settings(tmp_path), ai).expand_query(
            "Học tiếng Trung", lambda _: None, Event()
        )
    assert len(ai.calls) == 2


@pytest.mark.parametrize(
    "endpoint,model", [("https://remote.example", "qwen"), ("http://127.0.0.1:11434", "qwen-cloud")]
)
def test_content_ai_never_sends_subtitles_to_remote_models(tmp_path, endpoint, model):
    from video_ai_studio.providers.content_ai import LocalContentAI

    ai = LocalContentAI(Settings(tmp_path, ollama_url=endpoint, ollama_model=model))
    with pytest.raises(WorkflowError, match="error.ollama"):
        ai.ask("instruction", {"subtitles": "private dialogue"}, {}, Event())
