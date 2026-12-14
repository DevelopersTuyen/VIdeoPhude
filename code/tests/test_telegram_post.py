"""Posting text is durable, copyable, and independent from delivered video and polling."""

import hashlib
import json
import time
from dataclasses import asdict, replace
from threading import Event, Thread

import pytest
from test_content_research import FakeAI
from test_telegram import OWNER, URL, click, make_engine, message

from video_ai_studio.domain.workflow import (
    Cancelled,
    JobResult,
    Options,
    Segment,
    VideoInfo,
    WorkflowError,
    check_cancel,
)
from video_ai_studio.services.content import ContentAssistant
from video_ai_studio.services.publishing import PostDraft, save_draft
from video_ai_studio.services.telegram_post import TelegramPostPreparer
from video_ai_studio.storage.config import Settings
from video_ai_studio.storage.jobs import write_json, write_manifest
from video_ai_studio.storage.telegram import TelegramStore


def completed(tmp_path, *, mode="translate"):
    engine, store, _, _, secrets = make_engine(tmp_path)
    engine.process_update(message(1, URL))
    request = next(iter(store.requests.values()))
    directory = tmp_path / "output" / request.job_id
    directory.mkdir(parents=True)
    video = directory / "video.mp4"
    video.write_bytes(b"fixture video; real MP4 is covered by Telegram integration tests")
    revision = directory / "revisions" / "first" / "subtitles.json"
    revision.parent.mkdir(parents=True)
    segments = [Segment(1, 0, 3, "原文", "Nội dung đúng của video đã gửi.")]
    write_json(revision, [asdict(s) for s in segments])
    options = Options(mode=mode, ollama_model="fixture-model")
    result = JobResult(
        VideoInfo(URL, "Tiêu đề nguồn #goc", 3, "YouTube"),
        options,
        directory,
        video,
        segments=segments if mode != "download" else [],
        json_path=revision if mode != "download" else None,
        export_path=video,
    )
    write_manifest(result, "completed")
    store.update(
        request.id,
        options=options,
        directory=str(directory),
        artifact=str(video),
        phase="completed",
        notified_phase="completed",
        delivery="sent",
        delivery_message_id=55,
        post_segments=str(revision) if mode != "download" else "",
    )
    return engine, store, request, result, secrets


class API:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def call(self, method, params=None, **kwargs):
        self.calls.append((method, dict(params or {})))
        if self.fail:
            raise self.fail
        return {"message_id": 900 + len(self.calls)}


def test_send_copyable_post_as_reply_and_retry_text_without_video_or_ai_rerun(tmp_path):
    engine, store, request, _, secrets = completed(tmp_path)
    preparation = []

    def prepare(request, report, cancel):
        preparation.append(request.id)
        return "Phỏng vấn thành công", "#hoctiengtrung #phongvan", "ai"

    engine.prepare_post = prepare
    engine.api = API()
    engine._deliver_post(request.id, Event())
    assert request.delivery == "sent" and request.delivery_message_id == 55
    assert request.post_state == "sent" and request.post_message_id
    method, params = engine.api.calls[0]
    assert method == "sendMessage"
    assert params["text"] == "Phỏng vấn thành công\n\n#hoctiengtrung #phongvan"
    assert params["reply_parameters"]["message_id"] == 55
    assert params["reply_parameters"]["allow_sending_without_reply"] is True
    assert [b["copy_text"]["text"] for b in params["reply_markup"]["inline_keyboard"][0]] == [
        request.post_title,
        request.post_hashtags,
    ]
    restored = TelegramStore(tmp_path, secrets)
    saved = restored.requests[request.id]
    assert saved.post_state == "sent" and saved.post_title == request.post_title
    engine.process_update(click(2, request, "retry_post"))
    assert request.post_state == "ready" and request.delivery == "sent"
    engine._deliver_post(request.id, Event())
    assert preparation == [request.id]
    assert [method for method, _ in engine.api.calls] == ["sendMessage", "sendMessage"]


def test_text_failure_and_interrupted_send_do_not_change_video_and_need_explicit_retry(tmp_path):
    engine, store, request, _, secrets = completed(tmp_path)
    engine.prepare_post = lambda *args: ("Tiêu đề", "#video", "original")
    engine.api = API(WorkflowError("telegram.network_error"))
    engine._deliver_post(request.id, Event())
    assert request.post_state == "uncertain" and request.delivery == "sent"
    assert request.post_title == "Tiêu đề" and request.post_error
    assert TelegramStore(tmp_path, secrets).requests[request.id].post_state == "uncertain"
    store.update(request.id, post_state="sending")
    assert TelegramStore(tmp_path, secrets).requests[request.id].post_state == "uncertain"
    store.update(request.id, post_state="preparing")
    assert TelegramStore(tmp_path, secrets).requests[request.id].post_state == "ready"
    engine.api = API()

    def unexpected(*args):
        raise AssertionError("The cached title should be reused")

    engine.prepare_post = unexpected
    store.update(request.id, post_state="failed")
    engine.process_update(click(2, request, "retry_post"))
    engine._deliver_post(request.id, Event())
    assert request.post_state == "sent" and request.delivery == "sent"


def test_explicit_bad_request_falls_back_to_plain_text_without_duplicate_video(tmp_path):
    engine, _, request, _, _ = completed(tmp_path)

    class OlderAPI(API):
        def call(self, method, params=None, **kwargs):
            self.calls.append((method, dict(params)))
            if "reply_markup" in params:
                raise WorkflowError("telegram.api_error", code=400)
            return {"message_id": 902}

    engine.api = OlderAPI()
    engine.prepare_post = lambda *args: ("Tiêu đề", "#video", "original")
    engine._deliver_post(request.id, Event())
    assert request.post_state == "sent" and request.delivery == "sent"
    assert len(engine.api.calls) == 2
    assert engine.api.calls[0][1]["text"] == engine.api.calls[1][1]["text"]
    assert "reply_markup" not in engine.api.calls[1][1]


def test_cancellation_and_foreign_owner_do_not_send_or_change_delivered_video(tmp_path):
    engine, store, request, _, _ = completed(tmp_path)

    def cancelled(*args):
        raise Cancelled()

    engine.prepare_post, engine.api = cancelled, API()
    engine._deliver_post(request.id, Event())
    assert request.post_state == "ready" and request.delivery == "sent" and not engine.api.calls
    store.save_settings(replace(store.settings, owner_id=88))
    engine._deliver_post(request.id, Event())
    assert not engine.api.calls
    before = request.post_state
    engine.process_update(click(2, request, "retry_post", owner=OWNER))
    assert request.post_state == before


def test_old_delivered_records_are_not_auto_sent_but_unfinished_records_get_posts(tmp_path):
    _, store, request, _, secrets = completed(tmp_path)
    data = json.loads(store.path.read_text(encoding="utf8"))
    for key in list(data["requests"][0]):
        if key.startswith("post_"):
            data["requests"][0].pop(key)
    write_json(store.path, data)
    assert TelegramStore(tmp_path, secrets).requests[request.id].post_state == ""
    data["requests"][0]["delivery"] = ""
    data["requests"][0]["phase"] = "running"
    write_json(store.path, data)
    assert TelegramStore(tmp_path, secrets).requests[request.id].post_state == "ready"


def test_ai_reads_frozen_revision_and_does_not_use_later_desktop_export(tmp_path):
    _, _, request, result, _ = completed(tmp_path)
    original = hashlib.sha256(result.video_path.read_bytes()).hexdigest()
    later = result.output_dir / "revisions/second/subtitles.json"
    later.parent.mkdir(parents=True)
    modified = [Segment(1, 0, 3, "", "Một nội dung khác chưa gửi Telegram.")]
    write_json(later, [asdict(s) for s in modified])
    later_export = result.output_dir / "newer-export.mp4"
    later_export.write_bytes(b"A later export that was never delivered to this request")
    write_manifest(
        replace(result, segments=modified, json_path=later, export_path=later_export), "completed"
    )
    ai = FakeAI()
    settings_seen = []

    def factory(settings):
        settings_seen.append(settings)
        return ContentAssistant(settings, ai)

    preparer = TelegramPostPreparer(tmp_path, assistant_factory=factory)
    title, tags, source = preparer(request, lambda _: None, Event())
    assert source == "ai" and title == "Phỏng vấn thành công"
    assert tags == "#hoctiengtrung #phongvan"
    assert ai.calls[-1]["subtitles_or_summaries"] == ["Nội dung đúng của video đã gửi.\n"]
    assert settings_seen[0].ollama_model == "fixture-model"
    count = len(ai.calls)
    assert preparer(request, lambda _: None, Event()) == (title, tags, source)
    assert len(ai.calls) == count
    assert hashlib.sha256(result.video_path.read_bytes()).hexdigest() == original
    saved = result.output_dir / "publish" / ("telegram-" + request.id + ".txt")
    assert saved.read_text(encoding="utf8") == title + "\n\n" + tags + "\n"
    # A legacy request without a revision must not summarize a different export.
    request.post_segments = ""
    assert preparer(request, lambda _: None, Event()) == ("Tiêu đề nguồn", "#goc", "original")
    assert len(ai.calls) == count


def test_ai_failure_and_download_only_use_source_metadata_without_invented_trends(tmp_path):
    _, _, request, _, _ = completed(tmp_path)

    def unavailable(settings):
        raise WorkflowError("content.ai_failed")

    preparer = TelegramPostPreparer(tmp_path, assistant_factory=unavailable)
    assert preparer(request, lambda _: None, Event()) == ("Tiêu đề nguồn", "#goc", "original")
    request.options = replace(request.options, mode="download")
    request.post_segments = ""

    def forbidden(settings):
        raise AssertionError("Download-only must not start a language model")

    assert TelegramPostPreparer(tmp_path, assistant_factory=forbidden)(
        request, lambda _: None, Event()
    ) == ("Tiêu đề nguồn", "#goc", "original")


def test_saved_user_post_is_preferred_and_cannot_be_overwritten_by_ai(tmp_path):
    _, _, request, result, _ = completed(tmp_path)
    path = save_draft(
        result.output_dir, PostDraft("tiktok", "Tiêu đề tôi đã sửa\nNội dung bài", ("#cuatoi",))
    )
    before = path.read_bytes()

    def forbidden(settings):
        raise AssertionError("Must preserve the user's posting draft")

    assert TelegramPostPreparer(tmp_path, assistant_factory=forbidden)(
        request, lambda _: None, Event()
    ) == ("Tiêu đề tôi đã sửa", "#cuatoi", "saved")
    assert path.read_bytes() == before


def test_utf16_clipboard_limits_and_plain_text_avoid_markup_injection(tmp_path):
    engine, _, request, _, _ = completed(tmp_path)
    engine.prepare_post = lambda *args: (
        "😀" * 500 + "<b>text</b>",
        " ".join("#" + "a" * 50 + str(i) for i in range(12)),
        "ai",
    )
    engine.api = API()
    engine._deliver_post(request.id, Event())
    params = engine.api.calls[0][1]
    assert "parse_mode" not in params
    for row in params["reply_markup"]["inline_keyboard"]:
        for button in row:
            assert 1 <= len(button["copy_text"]["text"].encode("utf-16-le")) // 2 <= 256
    assert len(params["text"].encode("utf-16-le")) // 2 < 4096


def test_ai_budget_falls_back_but_user_cancellation_is_not_swallowed(tmp_path, monkeypatch):
    from video_ai_studio.services import telegram_post

    _, _, request, _, _ = completed(tmp_path)
    clock = [0]
    monkeypatch.setattr(telegram_post, "monotonic", lambda: clock[0])
    bounded = telegram_post.PreparationCancel(Event())
    assert not bounded.wait(0)

    class SlowAssistant:
        def __init__(self, settings):
            pass

        def propose(self, result, platform, language, audience, report, cancel):
            clock[0] += 91
            check_cancel(cancel)

    preparer = TelegramPostPreparer(tmp_path, assistant_factory=SlowAssistant)
    assert preparer(request, lambda _: None, Event()) == ("Tiêu đề nguồn", "#goc", "original")
    assert bounded.wait(0)
    stop = Event()
    stop.set()
    with pytest.raises(Cancelled):
        preparer(request, lambda _: None, stop)


def test_bot_api_json_transmits_copy_buttons_as_plain_text(tmp_path):
    import httpx
    from test_telegram import TOKEN

    from video_ai_studio.providers.telegram import TelegramAPI

    engine, _, request, _, _ = completed(tmp_path)
    captured = []

    def handler(call):
        assert call.url.path.endswith("/sendMessage")
        captured.append(json.loads(call.content))
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 99}})

    engine.api = TelegramAPI(TOKEN, transport=httpx.MockTransport(handler))
    engine.prepare_post = lambda *args: ('Tiêu đề <b>"thử"</b>', "#thunghiem", "original")
    engine._deliver_post(request.id, Event())
    assert request.post_state == "sent" and request.delivery == "sent"
    assert len(captured) == 1
    assert captured[0]["text"] == 'Tiêu đề <b>"thử"</b>\n\n#thunghiem'
    assert "parse_mode" not in captured[0]
    assert (
        captured[0]["reply_markup"]["inline_keyboard"][0][0]["copy_text"]["text"]
        == request.post_title
    )


def test_long_post_preparation_does_not_block_video_upload_or_command_polling(tmp_path):
    engine, store, first, result, _ = completed(tmp_path)
    started, stop, release = Event(), Event(), Event()
    engine.process_update(message(2, URL))
    second = list(store.requests.values())[-1]
    store.update(
        second.id,
        phase="completed",
        directory=str(result.output_dir),
        artifact=str(result.video_path),
        delivery="ready",
        notified_phase="completed",
        post_state="",
    )

    class LoopAPI(API):
        updates = uploads = 0

        def call(self, method, params=None, **kwargs):
            if method == "getMe":
                return {"id": 42, "is_bot": True, "username": "fixture_bot"}
            if method == "getWebhookInfo":
                return {"url": ""}
            if method == "getUpdates":
                self.updates += 1
                stop.wait(0.02)
                return []
            if method in {"sendVideo", "sendDocument"}:
                self.uploads += 1
            return super().call(method, params, **kwargs)

    api = LoopAPI()

    def prepare(request, report, cancel):
        started.set()
        while not release.wait(0.01):
            check_cancel(cancel)
        return "Caption", "#video", "ai"

    engine.api, engine.prepare_post = api, prepare
    engine.prepare_video = lambda source, *args, **kwargs: source
    thread = Thread(target=engine.run, args=(lambda _: None, stop))
    thread.start()
    try:
        assert started.wait(3)
        deadline = time.monotonic() + 3
        while (not api.uploads or api.updates < 3) and time.monotonic() < deadline:
            time.sleep(0.01)
        assert api.uploads == 1 and api.updates >= 3
        assert first.post_state == "preparing" and second.delivery == "sent"
    finally:
        stop.set()
        release.set()
        thread.join(5)
    assert not thread.is_alive()


@pytest.mark.parametrize("language", ["vi", "en", "zh", "ja", "ko"])
def test_proposals_support_all_remote_target_languages(tmp_path, language):
    _, _, _, result, _ = completed(tmp_path)
    proposal = ContentAssistant(Settings(tmp_path), FakeAI()).propose(
        result, "tiktok", language, "", lambda _: None, Event()
    )
    assert proposal["language"] == language and proposal["variants"][0]["hashtags"]
