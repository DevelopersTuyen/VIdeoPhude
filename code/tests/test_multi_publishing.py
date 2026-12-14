"""Real local media/queue + owner-bound bot intents; no live platform publication."""

import copy
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event

import av
import pytest

from video_ai_studio.domain.social import SocialAccount
from video_ai_studio.domain.telegram import TelegramSettings
from video_ai_studio.domain.workflow import Options, WorkflowError
from video_ai_studio.providers.openclaw import post_url
from video_ai_studio.services.social import SocialEngine, check_social_media
from video_ai_studio.services.telegram import TelegramEngine
from video_ai_studio.services.telegram_publishing import TelegramPublishing
from video_ai_studio.storage.openclaw import destination_url
from video_ai_studio.storage.social import SocialStore
from video_ai_studio.storage.telegram import TelegramStore
from video_ai_studio.ui.i18n import MULTI_PUBLISH_TEXT, translate


class Vault:
    def __init__(self):
        self.data = {}

    def read(self):
        return copy.deepcopy(self.data)

    def write(self, data):
        self.data = copy.deepcopy(data)


class API:
    def __init__(self):
        self.calls = []

    def call(self, method, params=None, *, cancel=None, **_):
        self.calls.append((method, copy.deepcopy(params)))
        return {"message_id": len(self.calls)}


def text(key, **params):
    return translate("vi", key).format(**params)


def video(path, width=16, height=32, frames=4, rate=10):
    with av.open(str(path), "w") as output:
        stream = output.add_stream("mpeg4", rate=rate)
        stream.width, stream.height, stream.pix_fmt = width, height, "yuv420p"
        for _ in range(frames):
            frame = av.VideoFrame(width, height, "yuv420p")
            for plane in frame.planes:
                plane.update(bytes(plane.buffer_size))
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode():
            output.mux(packet)
    return path


@pytest.fixture
def setup(tmp_path):
    social_store = SocialStore(tmp_path, Vault(), Vault(), clock=lambda: 1000)
    accounts = []
    for i, platform in enumerate(("facebook_page", "facebook_page", "youtube", "tiktok"), 1):
        account = SocialAccount(str(i) * 32, platform, "target" + str(i), "Destination " + str(i))
        url = {
            "facebook_page": f"https://www.facebook.com/page{i}",
            "youtube": "https://www.youtube.com/@channel",
            "tiktok": "https://www.tiktok.com/@mychannel",
        }[platform]
        social_store.add_accounts([(account, {"backend": "openclaw", "target_url": url})])
        accounts.append(account)
    social = SocialEngine(social_store, object())
    store = TelegramStore(tmp_path, Vault())
    store.save_settings(
        TelegramSettings(
            token="123456789:" + "test_secret_not_a_real_token_value", bot_id=42, owner_id=1234
        )
    )
    source = video(tmp_path / "video nguồn.mp4")
    api = API()

    def catalog(_):
        return [{"title": "Video thử có phụ đề", "video": source}]

    pub = TelegramPublishing(store, api, social, text, clock=lambda: 1000, catalog=catalog)
    engine = TelegramEngine(
        store,
        api,
        text,
        lambda: Options(),
        lambda _: None,
        lambda *_: None,
        publishing=pub,
        clock=lambda: 1000,
    )
    return pub, engine, store, social, accounts, source, api


def update(text_value="", *, data=None, owner=1234, private=True, update_id=1):
    message = {
        "chat": {"id": owner if private else -4, "type": "private" if private else "group"},
        "from": {"id": owner},
        "text": text_value,
    }
    if data is None:
        return {"update_id": update_id, "message": message}
    return {
        "update_id": update_id,
        "callback_query": {"id": "q", "from": {"id": owner}, "message": message, "data": data},
    }


def action(pub, row, command):
    data = pub._button(row, command, "button")["callback_data"]
    assert len(data.encode()) <= 64
    pub.handle_update(update(data=data), Event())
    return data


def draft(pub, accounts, *, youtube=True):
    identifier = pub.begin(Event())
    row = pub.rows[identifier]
    action(pub, row, "v0")
    for account in accounts:
        action(pub, row, "t" + account.id)
    if youtube:
        action(pub, row, "kids")
    action(pub, row, "review")
    return row


def fields(**changes):
    return (
        dict(
            title="Video test",
            description="Caption\n#video",
            privacy="private",
            made_for_kids=False,
            synthetic=True,
            due=1000,
        )
        | changes
    )


def test_tiktok_destination_and_permalink_are_bound_to_profile():
    assert (
        destination_url("tiktok", "https://tiktok.com/@Some.name/")
        == "https://www.tiktok.com/@some.name"
    )
    assert (
        post_url("tiktok", "https://www.tiktok.com/@some.name/video/1234567890123456789/?lang=vi")
        == "https://www.tiktok.com/@some.name/video/1234567890123456789"
    )
    assert post_url("facebook_page", "https://facebook.com/reel/123456789/?share=1") == post_url(
        "facebook_page", "https://www.facebook.com/reel/123456789"
    )
    for invalid in (
        "https://www.tiktok.com/@user/video/123456789012",
        "https://tiktok.com.evil.test/@user",
        "https://www.tiktok.com/@user#settings",
    ):
        with pytest.raises(WorkflowError):
            destination_url("tiktok", invalid)
    with pytest.raises(WorkflowError):
        post_url("facebook_page", "https://www.facebook.com/reel/123456789?comment_id=123")


def test_multi_destination_idempotency_recovers_without_source_or_duplicate(setup):
    _, _, _, social, accounts, source, _ = setup
    ids = [a.id for a in accounts]
    key = "f" * 32
    result = social.enqueue(
        source, ids, fields(), lambda _: None, Event(), consent=True, request_id=key
    )
    assert len(result) == 4
    assert {p.sha256 for p in social.store.posts.values()}.__len__() == 1
    assert [social.store.posts[p].privacy for p in result] == [
        "public",
        "public",
        "private",
        "private",
    ]
    original = social.store.media(result[0]).read_bytes()
    source.unlink()
    assert (
        social.enqueue(source, ids, fields(), lambda _: None, Event(), consent=True, request_id=key)
        == result
    )
    assert all(social.store.media(p).read_bytes() == original for p in result)
    for changed_accounts, changed_fields in ((ids[:2], fields()), (ids, fields(title="Changed"))):
        with pytest.raises(WorkflowError, match="social.request_conflict"):
            social.enqueue(
                source,
                changed_accounts,
                changed_fields,
                lambda _: None,
                Event(),
                consent=True,
                request_id=key,
            )


def test_bot_confirmation_replay_preserves_time_changed_on_desktop(setup):
    _, _, _, social, accounts, source, _ = setup
    ids = [a.id for a in accounts]
    key = "e" * 32
    result = social.enqueue(
        source, ids, fields(), lambda _: None, Event(), consent=True, request_id=key
    )
    social.reschedule(result[0], 2000)
    replayed = social.enqueue(
        source, ids, fields(), lambda _: None, Event(), consent=True, request_id=key
    )
    assert replayed == result and len(social.store.posts) == 4
    assert social.store.posts[result[0]].due == 2000
    assert social.store.posts[result[1]].due == 1000


def test_concurrent_duplicate_bot_confirmation_creates_only_one_snapshot_per_target(setup):
    _, _, _, social, accounts, source, _ = setup

    def submit():
        return social.enqueue(
            source,
            [a.id for a in accounts],
            fields(),
            lambda _: None,
            Event(),
            consent=True,
            request_id="b" * 32,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = list(pool.map(lambda _: submit(), range(2)))
    assert a == b and len(social.store.posts) == 4
    assert len(list((social.store.root / "cache/social/media").glob("*.mp4"))) == 4


def test_multi_page_snapshot_falls_back_when_drive_does_not_support_links(setup, monkeypatch):
    import os

    _, _, _, social, accounts, source, _ = setup

    def no_links(*_):
        raise OSError("Filesystem does not support hard links")

    monkeypatch.setattr(os, "link", no_links)
    identifiers = social.enqueue(
        source, [a.id for a in accounts[:2]], fields(), lambda _: None, Event(), consent=True
    )
    assert len(identifiers) == 2
    assert (
        social.store.media(identifiers[0]).read_bytes()
        == social.store.media(identifiers[1]).read_bytes()
    )


def test_shorts_reject_landscape_and_video_longer_than_three_minutes(tmp_path):
    for source in (
        video(tmp_path / "landscape.mp4", width=32, height=16),
        video(tmp_path / "long.mp4", frames=181, rate=1),
    ):
        with pytest.raises(WorkflowError, match="social.shorts_format"):
            check_social_media(source, ["youtube"], Event())
    check_social_media(video(tmp_path / "square.mp4", height=16), ["youtube"], Event())


def test_tiktok_does_not_silently_change_unlisted_audience(setup):
    _, _, _, social, accounts, source, _ = setup
    with pytest.raises(WorkflowError, match="social.tiktok_privacy"):
        social.enqueue(
            source,
            [accounts[-1].id],
            fields(privacy="unlisted"),
            lambda _: None,
            Event(),
            consent=True,
        )
    assert not social.store.posts


def test_bot_requires_review_confirmation_and_ignores_replayed_updates(setup):
    pub, engine, store, social, accounts, _, _ = setup
    engine.process_update(update("/publish", update_id=1))
    row = next(iter(pub.rows.values()))
    assert not social.store.posts
    action(pub, row, "v0")
    for account in accounts:
        action(pub, row, "t" + account.id)
    with pytest.raises(WorkflowError, match="social.fields_required"):
        action(pub, row, "review")
    action(pub, row, "kids")
    action(pub, row, "review")
    assert row["phase"] == "review" and not social.store.posts
    data = pub._button(row, "confirm", "go")["callback_data"]
    engine.process_update(update(data=data, update_id=2))
    engine.process_update(update(data=data, update_id=2))
    assert row["phase"] == "submitting" and not social.store.posts
    pub.tick(Event())
    assert len(row["posts"]) == 4 and len(social.store.posts) == 4
    engine.process_update(update(data=data, update_id=3))
    pub.tick(Event())
    assert len(social.store.posts) == 4 and store.offset == 4


@pytest.mark.parametrize("owner,private", [(9999, True), (1234, False)])
def test_nonowner_and_groups_cannot_create_drafts_or_publish(setup, owner, private):
    pub, engine, _, social, _, _, _ = setup
    engine.process_update(update("/publish", owner=owner, private=private))
    assert not pub.rows and not social.store.posts


def test_old_review_button_cannot_confirm_edited_caption(setup):
    pub, _, _, social, accounts, _, _ = setup
    row = draft(pub, accounts)
    old = pub._button(row, "confirm", "go")["callback_data"]
    action(pub, row, "back")
    pub.handle_update(update(f"/publish_caption {row['id']} Correct new caption"), Event())
    action(pub, row, "review")
    with pytest.raises(WorkflowError, match="tgpub.stale"):
        pub.handle_update(update(data=old), Event())
    assert row["phase"] == "review" and not social.store.posts


def test_interrupted_confirmation_is_paused_then_reuses_committed_posts(setup):
    pub, _, store, social, accounts, source, api = setup
    row = draft(pub, accounts)
    action(pub, row, "confirm")
    saved = pub.path.read_bytes()
    pub.tick(Event())
    post_ids = row["posts"][:]
    pub.path.write_bytes(saved)  # Crash after queue commit but before draft acknowledgement.
    source.unlink()
    recovered = TelegramPublishing(
        store, api, social, text, clock=lambda: 1001, catalog=pub.catalog
    )
    recovered._load()
    row = recovered.rows[row["id"]]
    assert row["phase"] == "paused"
    recovered.tick(Event())
    assert row["posts"] == [] and len(social.store.posts) == 4
    action(recovered, row, "resume_intent")
    recovered.tick(Event())
    assert row["posts"] == post_ids and len(social.store.posts) == 4


def test_failed_durable_confirmation_does_not_enqueue_in_memory(setup, monkeypatch):
    pub, _, _, social, accounts, _, _ = setup
    row = draft(pub, accounts)
    original = pub._save

    def fail():
        raise WorkflowError("tgpub.storage_error")

    monkeypatch.setattr(pub, "_save", fail)
    with pytest.raises(WorkflowError, match="tgpub.storage_error"):
        action(pub, row, "confirm")
    assert row["phase"] == "review"
    monkeypatch.setattr(pub, "_save", original)
    pub.tick(Event())
    assert not social.store.posts


def test_owner_rotation_drops_old_pending_messages_and_draft_callbacks(setup):
    pub, _, store, social, accounts, _, api = setup
    row = draft(pub, accounts)
    old = pub._button(row, "confirm", "go")["callback_data"]
    store.save_settings(replace(store.settings, owner_id=5678))
    pub.tick(Event())
    assert not api.calls
    assert not pub.handle_update(update(data=old), Event())
    with pytest.raises(WorkflowError, match="telegram.request_missing"):
        pub.handle_update(update(data=old, owner=5678), Event())
    assert not social.store.posts


def test_per_destination_results_and_links_return_to_the_owner(setup):
    pub, _, _, social, accounts, _, api = setup
    row = draft(pub, accounts)
    action(pub, row, "confirm")
    pub.tick(Event())
    pub.outbox.clear()
    url = "https://www.tiktok.com/@mychannel/video/1234567890123456789"
    identifier = row["posts"][-1]
    social.store.update(identifier, state="completed", percent=100, url=url)
    for _ in range(5):
        pub.tick(Event())
    assert any(
        url in p["text"] and p["chat_id"] == 1234
        for method, p in api.calls
        if method == "sendMessage"
    )
    social.store.update(
        identifier,
        state="failed",
        error="openclaw.model_service_unavailable",
        error_params={"endpoint": "http://127.0.0.1:11499"},
    )
    for _ in range(4):
        pub.tick(Event())
    assert any("11499" in p["text"] for _, p in api.calls)


@pytest.mark.parametrize("delivered", [False, True])
def test_bot_history_retires_only_completed_menus_with_delivered_results(setup, delivered):
    pub, _, _, social, accounts, _, _ = setup
    row = draft(pub, accounts[:1], youtube=False)
    action(pub, row, "confirm")
    pub.tick(Event())
    identifier = row["posts"][0]
    social.store.update(identifier, state="completed", percent=100)
    post = social.store.posts[identifier]
    if delivered:
        row["notified"][identifier] = [
            getattr(post, key) for key in ("state", "percent", "url", "error")
        ]
    pub.rows = {
        f"{index:016d}": dict(copy.deepcopy(row), id=f"{index:016d}") for index in range(100)
    }
    pub._save()
    original_ids = set(pub.rows)
    if delivered:
        pub.begin(Event())
        assert len(pub.rows) == 100 and len(original_ids - set(pub.rows)) == 1
    else:
        with pytest.raises(WorkflowError, match="tgpub.too_many"):
            pub.begin(Event())
        assert set(pub.rows) == original_ids
    assert identifier in social.store.posts and social.store.media(identifier).is_file()


def test_long_unicode_review_is_complete_and_within_telegram_limits(setup):
    pub, _, _, _, accounts, _, _ = setup
    row = draft(pub, accounts)
    action(pub, row, "back")
    caption = "😀" * 4000
    pub.handle_update(update(f"/publish_caption {row['id']} {caption}"), Event())
    pub.outbox.clear()
    action(pub, row, "review")
    messages = [p for _, p in pub.outbox]
    assert caption in "".join(p["text"] for p in messages)
    assert all(len(p["text"].encode("utf-16-le")) // 2 <= 3800 for p in messages)
    assert messages[-1]["reply_markup"]["inline_keyboard"]


def test_cancel_video_selection_and_all_new_labels_are_translated(setup):
    pub, _, _, social, _, _, _ = setup
    identifier = pub.begin(Event())
    row = pub.rows[identifier]
    action(pub, row, "cancel")
    assert row["phase"] == "cancelled" and not social.store.posts
    assert MULTI_PUBLISH_TEXT["vi"].keys() == MULTI_PUBLISH_TEXT["en"].keys()
    for language, entries in MULTI_PUBLISH_TEXT.items():
        assert all(translate(language, key) == value for key, value in entries.items())


def test_completed_bot_job_opens_publish_menu_using_the_delivered_original(setup):
    from video_ai_studio.domain.telegram import TelegramRequest

    pub, engine, store, social, accounts, source, _ = setup
    directory = source.parent / ("d" * 32)
    directory.mkdir()
    delivered = directory / "subtitled.mp4"
    delivered.write_bytes(source.read_bytes())
    request = TelegramRequest(
        "R" * 16,
        42,
        1234,
        "https://www.youtube.com/watch?v=abcdefghijk",
        Options(),
        1000,
        "d" * 32,
        phase="completed",
        title="Finished video",
        artifact=str(delivered),
        directory=str(directory),
    )
    store.add(request)
    menu = engine.render(request)[1]
    assert any(
        b["callback_data"].endswith(":publish") for row in menu["inline_keyboard"] for b in row
    )
    engine.process_update(update(data=f"vot:{request.id}:publish", update_id=1))
    row = next(iter(pub.rows.values()))
    assert row["phase"] == "targets" and row["videos"][0]["video"] == str(delivered)
    assert not social.store.posts


def test_scheduled_publication_has_a_fixed_time_and_no_unconfirmed_queue_entry(setup):
    pub, _, _, social, accounts, _, _ = setup
    row = draft(pub, accounts)
    action(pub, row, "back")
    action(pub, row, "when")
    due = row["due"]
    assert due == 2800
    action(pub, row, "review")
    assert not social.store.posts
    action(pub, row, "confirm")
    pub.tick(Event())
    assert all(p.due == due for p in social.store.posts.values())


@pytest.mark.parametrize(
    "data", ["votp:wrong", "votp:" + "A" * 16 + ":0:page_zz", "votp:" + "A" * 16 + ":0:v99"]
)
def test_malformed_publication_callback_does_not_enqueue(setup, data):
    pub, engine, _, social, _, _, _ = setup
    engine.process_update(update(data=data))
    assert not social.store.posts


def test_corrupt_publication_cache_is_retained_and_blocks_new_intents(setup):
    pub, _, _, social, _, _, _ = setup
    pub.path.parent.mkdir(parents=True, exist_ok=True)
    pub.path.write_text("{bad json", encoding="utf8")
    with pytest.raises(WorkflowError, match="tgpub.storage_error"):
        pub.begin(Event())
    pub.tick(Event())
    assert not social.store.posts and pub.path.read_text(encoding="utf8") == "{bad json"


@pytest.mark.parametrize("platform", ["facebook_page", "youtube", "tiktok"])
@pytest.mark.parametrize("action", ["prepare", "publish", "verify"])
def test_platform_requests_keep_their_operation_and_exact_destination(
    setup, tmp_path, monkeypatch, platform, action
):
    from video_ai_studio.providers import openclaw
    from video_ai_studio.providers.openclaw import OpenClawRuntime
    from video_ai_studio.storage.openclaw import OpenClawSettings

    _, _, _, social, accounts, _, _ = setup
    account = next(a for a in accounts if a.platform == platform)
    target = social.store.account(account.id)[1]["target_url"]
    config = tmp_path / "model-fixture.json"
    config.write_text("{}", encoding="utf8")
    calls = []

    def runner(argv, cancel, **kwargs):
        from pathlib import Path

        prompt = Path(argv[argv.index("--message-file") + 1]).read_text(encoding="utf8")
        data = json.loads(prompt.split("REQUEST_DATA:\n")[1])
        assert data["platform"] == platform and data["target_url"] == target
        assert f"THIS OPERATION IS {action.upper()}" in prompt
        if platform == "facebook_page" and action == "prepare":
            assert (
                "Facebook's Switch / Chuyển" in prompt
                and "Never upload, compose, publish" in prompt
            )
        if action == "publish":
            assert "NO CONTENT PUBLICATION" not in prompt
            assert "NEVER upload, create a post or publish" not in prompt
        calls.append(data)
        return 0, json.dumps(
            {
                "ok": True,
                "final": json.dumps(
                    {
                        "version": 1,
                        "request_id": data["request_id"],
                        "action": action,
                        "status": {"prepare": "ready", "publish": "published", "verify": "found"}[
                            action
                        ],
                        "target_url": target,
                        "target_name": account.name,
                    }
                ),
            }
        )

    runtime = OpenClawRuntime(tmp_path, social.store, runner=runner)
    monkeypatch.setattr(
        runtime,
        "check",
        lambda *_: {
            "configured": True,
            "config": config,
            "command": ["fixture-node"],
            "settings": OpenClawSettings(),
        },
    )
    monkeypatch.setattr(runtime, "_ensure_browser", lambda _: 18888)
    monkeypatch.setattr(runtime, "prepare_work_tab", lambda *_: "working-tab")
    monkeypatch.setattr(openclaw, "verify_work_tab", lambda *_: None)
    monkeypatch.setattr(runtime, "navigate", lambda *_: None)
    monkeypatch.setattr(runtime, "expand_caption", lambda *_: None)
    monkeypatch.setattr(openclaw, "prepare_facebook_composer", lambda *_: True)
    attached = []
    monkeypatch.setattr(openclaw, "attach_facebook_video", lambda *_: attached.append(True))
    monkeypatch.setattr(
        openclaw,
        "finish_facebook_post",
        lambda *_a, **_k: ["https://www.facebook.com/reel/123456789"],
    )
    monkeypatch.setattr(
        runtime,
        "observe",
        lambda *_: {
            "url": "https://www.facebook.com/reel/123456789",
            "videos": 1,
            "text": account.name + " Native Facebook caption",
        },
    )
    monkeypatch.setattr(
        openclaw, "prepare_page_session", lambda *_: {"ready": True, "reason": "none"}
    )
    result = runtime.run(
        action,
        account,
        {"title": "Native Facebook caption", "post_url": "https://www.facebook.com/reel/123456789"}
        if platform == "facebook_page" and action != "prepare"
        else {},
        lambda _: None,
        Event(),
    )
    assert result["action"] == action
    assert len(attached) == (1 if platform == "facebook_page" and action == "publish" else 0)
    assert len(calls) == (0 if platform == "facebook_page" else 1)


def test_cancelled_browser_helper_never_queries_or_clicks_a_tab():
    from video_ai_studio.domain.workflow import Cancelled
    from video_ai_studio.providers.social_browser import prepare_facebook_composer

    class Runtime:
        async def _browser_request(self, *_):
            pytest.fail("Cancelled work must not query the browser")

    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        prepare_facebook_composer(Runtime(), "https://www.facebook.com/example", cancel)
