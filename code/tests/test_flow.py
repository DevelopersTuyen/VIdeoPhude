"""Functions linked by what they accept, and runs that finish without manual steps."""

import copy
import time
from dataclasses import replace
from threading import Event, Lock
from types import SimpleNamespace

import av
import pytest
from PySide6.QtCore import QEvent, QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from test_automatic_creation import Images
from test_image_video import Speech
from test_shorts import app as app
from test_shorts import project as project
from test_shorts import video as video
from test_social_publishing import store_at
from test_workflow_ui import wait_for
from test_workflow_ui import window as window

from video_ai_studio.domain.creation import CreativeProject, CreativeScene
from video_ai_studio.domain.flow import Capability, Flow, Material, classify, typed
from video_ai_studio.domain.shorts import ShortsProject, clock_seconds, clock_text
from video_ai_studio.domain.workflow import Cancelled, ClipOptions, VideoInfo, WorkflowError
from video_ai_studio.media.clips import render_clip
from video_ai_studio.services.batch import prepare_batch
from video_ai_studio.services.creation import CreationService
from video_ai_studio.services.publishing import PostDraft, post_item, save_draft
from video_ai_studio.services.shorts import ShortsService, automatic_frame
from video_ai_studio.storage.creation import CreationStore
from video_ai_studio.storage.jobs import write_json
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import FLOW_TEXT, translate
from video_ai_studio.ui.image_video_dialog import ImageVideoDialog
from video_ai_studio.ui.shorts_dialog import ShortsDialog


def text(key, **params):
    return translate("vi", key).format(**params)


def clip(first, last, score=80, title="Đoạn"):
    return {
        "first": first,
        "last": last,
        "title": title,
        "caption": "Nội dung",
        "hashtags": "#tag",
        "score": score,
        "reason": "Đủ ý",
    }


class AI:
    """Scripted answers: an exception is raised, a dict returned; the last one repeats."""

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def prepare(self, cancel):
        pass

    def ask(self, prompt, data, schema, cancel, **kwargs):
        self.asked.append((prompt, data))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return copy.deepcopy(answer)


# ----- recognising and linking ------------------------------------------------------------


def test_materials_are_recognised_from_links_files_folders_and_ideas(tmp_path):
    folder = tmp_path / "thư mục có dấu"
    folder.mkdir()
    for name in ("a.mp4", "b.JPG", "c.txt"):
        (folder / name).write_bytes(b"x")
    found = classify([str(folder), "https://example.com/v", "Vịt bán xúc xích", "https://"])
    assert [(m.kind, m.title) for m in found] == [
        ("video", "a"),
        ("image", "b"),
        ("link", ""),
        ("idea", ""),
    ]
    assert len(classify([str(folder / "a.mp4")] * 3)) == 1
    assert [m.kind for m in typed("https://a.com/1 https://a.com/2")] == ["link", "link"]
    assert typed("C:/video có dấu.mp4")[0].kind == "video"
    assert typed("Một ý tưởng hay")[0].kind == "idea"
    assert typed("word") == () == typed("") == typed("C:\\thư mục\\không rõ")


def test_a_new_function_links_itself_without_touching_other_screens():
    flow, ran = Flow(), []
    flow.register(Capability("one", "flow.one", frozenset({"video"})), ran.append)
    ready = [False]
    flow.register(
        Capability("many", "flow.many", frozenset({"video", "image"}), 2, 3),
        ran.append,
        lambda: ready[0],
    )
    videos = [Material("video", f"{n}.mp4") for n in range(4)]
    image = Material("image", "a.png")
    assert [c.id for c in flow.options(videos[:1])] == ["one"]
    assert flow.options(videos[:2]) == []
    ready[0] = True
    assert [c.id for c in flow.options([videos[0], image])] == ["many"]
    assert flow.options(videos) == [] == flow.options([]) == flow.options([image])
    assert flow.options(videos[:1], exclude=("one",)) == []
    flow.run("many", videos[:2])
    assert ran == [tuple(videos[:2])]
    with pytest.raises(WorkflowError, match="flow.unavailable"):
        flow.run("one", videos[:2])


def test_main_window_offers_functions_by_material_and_language(app, window):
    def ids(*materials):
        return {c.id for c in window._flow.options(materials)}

    film, link = Material("video", "a.mp4"), Material("link", "https://example.com/v")
    photo, idea = Material("image", "a.png"), Material("idea", "Vịt bán hàng")
    assert ids(link) == {"process", "shorts"}
    assert ids(film) - {"publish"} == {"process", "shorts"}
    assert ids(film, link) == {"batch"}
    assert ids(photo) == {"creation", "image_video"}
    assert ids(photo, idea) == ids(idea) == {"creation"}
    assert ids(photo, film) == set()
    for capability in window._flow.options([photo]):
        assert translate("vi", capability.label) != translate("en", capability.label)
    assert FLOW_TEXT["vi"].keys() == FLOW_TEXT["en"].keys()


def test_typed_idea_opens_creation_and_mixed_drop_explains(app, window, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(window, "_open_creation", lambda **values: opened.append(values))
    assert not window.input_flow_button.isEnabled()
    window.source_input.setText("Vịt bán xúc xích")
    assert window._error is None and not window.start_button.isEnabled()
    assert window.input_flow_button.isEnabled()
    window.source_input.returnPressed.emit()
    assert opened == [{"idea": "Vịt bán xúc xích", "images": []}]

    files = [tmp_path / "a.mp4", tmp_path / "b.png"]
    for path in files:
        path.write_bytes(b"x")

    def drop(paths):
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        window.dropEvent(
            QDropEvent(
                QPointF(5, 5),
                Qt.DropAction.CopyAction,
                data,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
        )
        wait_for(app, lambda: True)
        end = time.monotonic() + 0.1
        while time.monotonic() < end:
            app.processEvents()

    drop(files)
    assert window._error.key == "flow.unavailable"
    batches = []
    monkeypatch.setattr(window, "_social", None)  # Posting also takes several videos.
    monkeypatch.setattr(window, "_open_batch", lambda **values: batches.append(values))
    other = tmp_path / "c.mkv"
    other.write_bytes(b"x")
    drop([files[0], other])
    assert window._error is None and len(batches[0]["sources"]) == 2


# ----- Shorts without manual steps --------------------------------------------------------


def test_clock_accepts_player_times_and_rejects_nonsense():
    assert clock_text(75.5) == "1:15.50" and clock_text(3723) == "1:02:03.00"
    assert clock_text(59.999) == "1:00.00"
    assert clock_seconds("1:15.5") == 75.5 and clock_seconds("1:02:03") == 3723
    assert clock_seconds("83,5") == 83.5
    for bad in ("1:75", "a", "", "1:2:3:4", "-5", "nan"):
        with pytest.raises(ValueError):
            clock_seconds(bad)


def test_automatic_run_goes_from_file_to_exported_clips(app, video, tmp_path):
    class Asr:
        def transcribe_with_checkpoint(self, *args):
            from video_ai_studio.domain.workflow import Segment

            return [
                Segment(1, 0.5, 2, "", "Mở đầu"),
                Segment(2, 2, 3.7, "", "Nội dung"),
                Segment(3, 4, 7, "", "Kết thúc"),
            ], "vi"

    ai = AI({"clips": [clip(1, 2, 90, "Hay"), clip(3, 3, 20, "Yếu")]})
    service = ShortsService(tmp_path, ai=ai, transcriber=Asr())
    dialog = ShortsDialog(tmp_path, text, service=service)
    try:
        dialog.use_source(video)
        wait_for(app, lambda: not dialog.busy)
        assert dialog.project.auto and dialog.project.captions
        assert dialog.project.frame.framing == "blur" and dialog.project.frame.aspect == "9:16"
        dialog.size.setCurrentIndex(dialog.size.findData(480))
        dialog.automatic.click()
        wait_for(app, lambda: not dialog.busy, 60)
        assert dialog._task_error is None
        # Only the strong clip is exported; the weak one stays available, not lost.
        assert [(c.title, c.selected) for c in dialog.project.clips] == [
            ("Hay", True),
            ("Yếu", False),
        ]
        assert len(dialog._results) == 1 and dialog._status_key == "shorts.done"
        with av.open(str(dialog._results[0].export_path)) as media:
            stream = media.streams.video[0]
            assert (stream.width, stream.height) == (480, 854)
        prompt, data = ai.asked[0]
        assert "You decide how many clips" in prompt and data["maximum_seconds"] == 180
    finally:
        dialog.reject()
        dialog.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_bad_ai_part_is_retried_then_skipped_and_usable_clips_survive(project, tmp_path):
    bad = WorkflowError("content.invalid_ai")
    project = replace(project, clips=())
    service = ShortsService(tmp_path, ai=AI(bad, {"clips": [clip(1, 2)]}))
    assert len(service.suggest(project, lambda _: None, Event()).clips) == 1
    assert service.skipped_parts == 0
    # One unusable clip in an answer must not discard the good one next to it.
    service = ShortsService(tmp_path / "b", ai=AI({"clips": [clip(1, 2), clip(1, 500)]}))
    assert len(service.suggest(project, lambda _: None, Event()).clips) == 1
    # A long video: the first part fails twice, the second still gives its clip.
    cues = tuple(
        replace(project.cues[0], id=n + 1, start=n * 0.1, end=n * 0.1 + 0.1) for n in range(60)
    )
    long = replace(project, cues=cues, minimum=1, maximum=1, auto=False)
    service = ShortsService(tmp_path / "c", ai=AI(bad, bad, {"clips": [clip(46, 55)]}))
    assert len(service.suggest(long, lambda _: None, Event()).clips) == 1
    assert service.skipped_parts == 1
    service = ShortsService(tmp_path / "d", ai=AI(bad))
    with pytest.raises(WorkflowError, match="content.invalid_ai"):
        service.suggest(project, lambda _: None, Event())
    # A stopped or unreachable model is not a bad answer: it must be reported, not skipped.
    service = ShortsService(tmp_path / "e", ai=AI(WorkflowError("content.ai_failed")))
    with pytest.raises(WorkflowError, match="content.ai_failed"):
        service.suggest(project, lambda _: None, Event())


def test_merged_topics_are_split_but_one_long_story_stays_whole(project, tmp_path):
    cues = tuple(
        replace(project.cues[0], id=n + 1, start=n * 10.0, end=n * 10.0 + 10) for n in range(12)
    )
    project = replace(project, duration=120, cues=cues, clips=())
    merged = {"clips": [clip(1, 12)]}
    ai = AI(merged, {"clips": [clip(1, 4, title="Một"), clip(6, 9, title="Hai")]})
    found = ShortsService(tmp_path, ai=ai).suggest(project, lambda _: None, Event())
    assert {c.title for c in found.clips} == {"Một", "Hai"}
    assert ai.asked[1][1]["maximum_seconds"] == 60
    for name, answer in (("b", merged), ("c", {"clips": []}), ("d", {"clips": [clip(1, 4)]})):
        ai = AI(merged, answer)
        found = ShortsService(tmp_path / name, ai=ai).suggest(project, lambda _: None, Event())
        assert [(c.start, c.end) for c in found.clips] == [(0, 120)]
    # Lengths typed by the user are never second-guessed.
    ai = AI(merged)
    manual = replace(project, auto=False, minimum=10, maximum=180)
    ShortsService(tmp_path / "e", ai=ai).suggest(manual, lambda _: None, Event())
    assert len(ai.asked) == 1


def test_old_drafts_keep_their_typed_limits(project):
    from dataclasses import asdict

    from video_ai_studio.domain.shorts import shorts_project

    data = asdict(project)
    del data["auto"]
    for item in data["clips"]:
        del item["kept"]
    loaded = shorts_project({"kind": "shorts-v1", "project": data})
    assert not loaded.auto and loaded.limits == (1, 4, 5)
    assert ShortsProject(duration=600).limits == (8, 180, 20)


def test_edited_clip_is_kept_and_untouched_times_stay_exact(app, project, tmp_path):
    service = ShortsService(tmp_path)
    exact = replace(project.clips[0], start=0.123456, end=3.654321, score=50)
    service.store.save(replace(project, clips=(exact, replace(project.clips[1], score=50))))
    dialog = ShortsDialog(tmp_path, text, service=service)
    try:
        dialog.table.item(1, 3).setText("Tên mới")
        first, second = dialog.project.clips
        assert (first.start, first.end, first.kept) == (0.123456, 3.654321, False)
        assert second.title == "Tên mới" and second.kept
        dialog.table.item(0, 2).setText("0:02.5")
        assert dialog.project.clips[0].end == 2.5 and dialog.project.clips[0].kept
    finally:
        dialog.reject()
        dialog.deleteLater()


def test_link_is_downloaded_once(video, tmp_path):
    class Downloader:
        calls = 0

        def probe(self, url, cancel):
            return VideoInfo(url, "Tên từ link")

        def download(self, info, folder, report, cancel, quality):
            self.calls += 1
            target = folder / "source.mp4"
            target.write_bytes(video.read_bytes())
            return target

    downloader = Downloader()
    service = ShortsService(tmp_path, downloader=downloader)
    first = service.source("https://example.com/v", lambda _: None, Event())
    again = service.source("https://example.com/v", lambda _: None, Event())
    assert downloader.calls == 1 and first.title == again.title == "Tên từ link"
    assert first.source == again.source


def test_blur_fills_the_frame_instead_of_black_bars(video, tmp_path):
    def corner(framing):
        output = tmp_path / f"{framing}.mp4"
        options = ClipOptions(end=1, aspect="9:16", framing=framing, size=480)
        render_clip(video, options, output, Event())
        with av.open(str(output)) as media:
            frame = next(media.decode(video=0)).to_ndarray(format="rgb24")
        assert frame.shape == (854, 480, 3)
        return frame[:150].mean()

    assert corner("fit") < 5 < 20 < corner("blur")
    assert automatic_frame(video).framing == "blur"


# ----- batch, posting, creation, images ---------------------------------------------------


def test_links_are_checked_together_in_order_and_cancel_stops():
    class Downloader:
        now = peak = 0
        lock = Lock()

        def probe(self, url, cancel):
            with self.lock:
                self.now += 1
                self.peak = max(self.peak, self.now)
            time.sleep(0.03)
            with self.lock:
                self.now -= 1
            return VideoInfo(url, url[-2:])

    downloader = Downloader()
    links = [f"https://example.com/{n:02d}" for n in range(12)]
    events = []
    items = prepare_batch("\n".join(links), downloader, events.append, Event())
    assert [i.source for i in items] == links and 2 <= downloader.peak <= 4
    assert events[-1].percent == 100
    # The shared guest browser is never used by two links at once.
    downloader.peak = 0
    prepare_batch(
        "\n".join(f"https://www.douyin.com/video/{n}" for n in range(4)),
        downloader,
        events.append,
        Event(),
    )
    assert downloader.peak == 1
    cancel = Event()

    class Stop(Downloader):
        def probe(self, url, cancel_event):
            cancel.set()
            raise Cancelled()

    with pytest.raises(Cancelled):
        prepare_batch("\n".join(links), Stop(), events.append, cancel)


def test_post_item_reuses_prepared_text_or_the_title(tmp_path):
    folder = tmp_path / "job" / "revisions"
    folder.mkdir(parents=True)
    movie = folder / "video.mp4"
    movie.write_bytes(b"x")
    assert post_item(movie, "Tên <b> #tag").title == "Tên b"
    write_json(tmp_path / "job" / "job.json", {})
    save_draft(tmp_path / "job", PostDraft("tiktok", "Câu đầu\nCâu sau", ("#hay",)))
    item = post_item(movie)
    assert item.title == "Câu đầu" and item.description.endswith("#hay")


def test_many_videos_become_spaced_posts_and_refused_one_stays(app, tmp_path, monkeypatch):
    from video_ai_studio.services import social
    from video_ai_studio.ui.social_controller import SocialController
    from video_ai_studio.ui.social_dialog import SocialDialog

    def check(source, platforms, cancel):
        if source.stem == "1":
            raise WorkflowError("social.invalid_video")

    monkeypatch.setattr(social, "check_social_media", check)
    store, _ = store_at(tmp_path, "facebook_page")
    controller = SocialController(tmp_path, lambda: None, store=store)
    controller.timer.stop()
    items = []
    for n in range(3):
        path = tmp_path / f"{n}.mp4"
        path.write_bytes(b"video %d" % n)
        items.append(post_item(path, f"Video số {n}"))
    dialog = SocialDialog(controller, text, items=items)
    try:
        assert not dialog.item_list.isHidden() and not dialog.spacing.isHidden()
        dialog.item_list.setCurrentRow(2)
        dialog.title_input.setText("Tên sửa")
        dialog.item_list.setCurrentRow(0)
        assert dialog.title_input.text() == "Video số 0"
        dialog.spacing.setValue(2)
        dialog.targets.item(0).setCheckState(Qt.CheckState.Checked)
        dialog._enqueue()
        wait_for(app, lambda: not dialog.busy)
        assert dialog._task_error.key == "social.consent_required" and not store.posts
        dialog.consent.setChecked(True)
        dialog._enqueue()
        wait_for(app, lambda: not dialog.busy)
        posts = sorted(store.posts.values(), key=lambda p: p.due)
        assert [p.title for p in posts] == ["Video số 0", "Tên sửa"]
        assert posts[1].due - posts[0].due == 7200
        assert dialog._task_error.key == "social.invalid_video"
        assert [i.video.stem for i in dialog._items] == ["1"]
        assert not dialog.consent.isChecked()
    finally:
        controller.shutdown()
        dialog.deleteLater()
        controller.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_product_photos_do_not_need_the_image_model(tmp_path):
    from PIL import Image

    class Missing(Images):
        def prepare(self, cancel):
            raise WorkflowError("art.not_installed")

    photo = tmp_path / "sản phẩm.png"
    Image.new("RGB", (60, 60), "red").save(photo)
    scene = {"title": "Cảnh", "narration": "Lời", "visual": "Ảnh", "image_prompt": "p"}
    answer = {
        "title": "Bán hàng",
        "caption": "Mua ngay",
        "hashtags": ["#sale"],
        "scenes": [scene | {"duration": None}] * 2,
    }
    service = CreationService(
        tmp_path, Speech(), lambda: None, ai=AI(answer), image_generator=Missing()
    )
    project = CreativeProject(
        brief="Bán xúc xích",
        template="cinematic",
        scenes=(CreativeScene(image=str(photo), image_origin="user"),),
    )
    result = service.storyboard(project, lambda _: None, Event())
    assert [s.image for s in result.scenes] == [str(photo)] * 2
    with pytest.raises(WorkflowError, match="art.not_installed"):
        service.storyboard(replace(project, scenes=()), lambda _: None, Event())


def test_creation_keeps_edited_script_until_the_request_changes(app, tmp_path):
    calls = []

    class Service:
        def restore_preview(self, p):
            return None

        def storyboard(self, p, report, cancel):
            calls.append("write")
            number = calls.count("write")
            p = replace(p, title="Video", scenes=(CreativeScene(narration=f"Lời {number}"),))
            CreationStore(tmp_path).save(p)
            return p

        def generate_images(self, p, report, cancel):
            calls.append("continue")
            return p

        def render(self, p, report, cancel, *, preview_only=False):
            return SimpleNamespace(info=SimpleNamespace(duration=1))

    dialog = CreationDialog(tmp_path, Speech(), text, service=Service(), idea="Ý tưởng một")
    try:
        wait_for(app, lambda: not dialog.busy)
        assert dialog.tabs.currentIndex() == 1 and dialog.project.brief == "Ý tưởng một"
        dialog.primary_button.click()
        wait_for(app, lambda: not dialog.busy)
        assert dialog._task_error is None
        scenes = (replace(dialog.project.scenes[0], narration="Tôi đã sửa"),)
        dialog.project = replace(dialog.project, scenes=scenes)
        dialog._populate()
        dialog.tabs.setCurrentIndex(1)
        dialog.primary_button.click()
        wait_for(app, lambda: not dialog.busy)
        assert calls == ["write", "continue"]
        assert dialog.project.scenes[0].narration == "Tôi đã sửa"
        # A different request writes again, and the edited script is still in the recent list.
        dialog.tabs.setCurrentIndex(1)
        dialog.brief.setPlainText("Ý tưởng hai")
        dialog.primary_button.click()
        wait_for(app, lambda: not dialog.busy)
        assert calls[-1] == "write" and dialog.project.scenes[0].narration == "Lời 2"
        store = CreationStore(tmp_path)
        saved = [store.load(identifier) for identifier, _ in store.recent()]
        assert any(p.scenes and p.scenes[0].narration == "Tôi đã sửa" for p in saved)
        # Photos from another function start a new photo project and keep the chosen quality.
        dialog.project = replace(dialog.project, size=1080)
        dialog.start_from_source(images=["a.png", "b.png"])
        assert dialog.project.size == 1080 and len(dialog.project.scenes) == 2
    finally:
        dialog.reject()
        wait_for(app, lambda: not dialog.busy)
        dialog.deleteLater()


def test_image_projects_set_aside_can_be_opened_again(app, tmp_path):
    from PIL import Image

    photos = []
    for n in range(3):
        photos.append(tmp_path / f"{n}.png")
        Image.new("RGB", (40, 40), "blue").save(photos[-1])
    dialog = ImageVideoDialog(tmp_path, Speech(), text)
    try:
        wait_for(app, lambda: not dialog.busy)
        dialog.start_from_images(photos[:2])
        dialog.title.setText("Dự án đầu")
        wait_for(app, lambda: not dialog.busy and not dialog._preview_pending)
        dialog.start_from_images(photos[2:])
        wait_for(app, lambda: not dialog.busy and not dialog._preview_pending)
        assert len(dialog._project.scenes) == 1
        dialog._list_recent()
        action = dialog.recent_menu.actions()[0]
        assert "Dự án đầu" in action.text() and "2" in action.text()
        action.trigger()
        assert dialog._project.title == "Dự án đầu" and len(dialog._project.scenes) == 2
        dialog._list_recent()
        assert len(dialog.recent_menu.actions()) == 1
    finally:
        wait_for(app, lambda: not dialog.busy)
        dialog.reject()
        wait_for(app, lambda: not dialog.busy)
        dialog.deleteLater()
