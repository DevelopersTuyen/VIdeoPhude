"""Real FFmpeg and Qt/queue integration; Telegram and model responses are fixtures."""

import hashlib
import os
import shutil
import subprocess
import time
from dataclasses import replace
from queue import Empty, Queue
from threading import Event
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import av
import pytest
from PySide6.QtCore import QSettings, QThread
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.telegram import TelegramSettings
from video_ai_studio.domain.workflow import Cancelled, Segment, VideoInfo, check_cancel
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.media.telegram import prepare_telegram_video
from video_ai_studio.services import connectivity
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.services.telegram_post import TelegramPostPreparer
from video_ai_studio.storage.telegram import TelegramStore
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.job_manager import JobManager
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.telegram_controller import TelegramController
from video_ai_studio.ui.telegram_dialog import TelegramDialog

TOKEN = "123456789:fake_test_secret_not_a_real_bot_token"
OWNER = 123456789012
URL = "https://www.youtube.com/watch?v=abcdefghijk"


class SecretStore:
    def __init__(self):
        self.data = {}

    def read(self):
        return dict(self.data)

    def write(self, data):
        self.data = dict(data)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def policy(monkeypatch):
    value = connectivity.NetworkPolicy("online")
    monkeypatch.setattr(connectivity, "_policy", value)
    monkeypatch.setattr(
        TelegramPostPreparer,
        "__call__",
        lambda self, request, report, cancel: ("Fixture Telegram title", "#fixture #video", "ai"),
    )
    return value


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    path = tmp_path_factory.mktemp("telegram-unicode") / "nguồn thử.mp4"
    result = subprocess.run(
        [
            ffmpeg_executable(),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=24000",
            "-t",
            "6",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        capture_output=True,
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return path


def wait(app, predicate, timeout=20):
    deadline = time.monotonic() + timeout
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert predicate()


def test_actual_ffmpeg_delivery_is_bounded_playable_cached_and_preserves_original(tmp_path, video):
    original = hashlib.sha256(video.read_bytes()).hexdigest()
    limit = 210_000
    assert video.stat().st_size > limit
    progress = []
    output = prepare_telegram_video(
        video, tmp_path / "bản gửi", Event(), limit=limit, progress=progress.append
    )
    assert output != video and 0 < output.stat().st_size <= limit
    assert hashlib.sha256(video.read_bytes()).hexdigest() == original
    assert abs(media_duration(output) - media_duration(video)) < 0.5
    with av.open(str(output)) as container:
        assert container.streams.video[0].codec_context.name == "h264"
        assert container.streams.audio[0].codec_context.name == "aac"
        assert next(container.decode(video=0)).width <= 720
    stamp = output.stat().st_mtime_ns
    assert prepare_telegram_video(video, output.parent, Event(), limit=limit) == output
    assert output.stat().st_mtime_ns == stamp
    cancelled = Event()
    cancelled.set()
    with pytest.raises(Cancelled):
        prepare_telegram_video(video, tmp_path / "cancelled", cancelled, limit=limit)


class FakeAPI:
    def __init__(self, main_thread):
        self.main_thread = main_thread
        self.updates = Queue()
        self.messages = []
        self.files = []
        self.message_id = 100

    def call(self, method, params=None, *, cancel, video=None):
        assert QThread.currentThread() is not self.main_thread, "Telegram I/O ran on Qt UI thread"
        check_cancel(cancel)
        if method == "getMe":
            return {"id": 42, "is_bot": True, "username": "fixture_videoot_bot"}
        if method == "getWebhookInfo":
            return {"url": ""}
        if method == "getUpdates":
            try:
                return [self.updates.get_nowait()]
            except Empty:
                cancel.wait(0.03)
                return []
        if method in {"sendMessage", "editMessageText"}:
            self.messages.append((method, dict(params)))
            self.message_id += 1
            return {"message_id": self.message_id}
        if method in {"sendVideo", "sendDocument"}:
            assert b"ftyp" in video.read_bytes()[:32]
            self.files.append((method, dict(params), video))
            self.message_id += 1
            return {"message_id": self.message_id}
        return True


class FixtureDownloader:
    def __init__(self, source, main_thread):
        self.source, self.main_thread = source, main_thread
        self.probes = self.downloads = 0

    def probe(self, url, cancel):
        assert QThread.currentThread() is not self.main_thread
        self.probes += 1
        return VideoInfo(url, "Fixture Telegram video", 6, "YouTube")

    def download(self, info, directory, report, cancel, quality="720"):
        self.downloads += 1
        target = directory / "source.mp4"
        shutil.copyfile(self.source, target)
        return target


class FixtureASR:
    calls = 0

    def prepare(self):
        return None

    def transcribe(self, video, options, settings, report, cancel):
        self.calls += 1
        return [Segment(1, 0, 3, "Hello", "Hello"), Segment(2, 3, 5.9, "Goodbye", "Goodbye")], "en"


class FixtureTranslator:
    def prepare(self, settings, cancel):
        check_cancel(cancel)

    def translate(self, segments, target, settings, report, cancel):
        return [
            replace(s, text="Xin chào" if i == 0 else "Tạm biệt") for i, s in enumerate(segments)
        ]


def test_private_telegram_settings_enqueue_real_pipeline_and_send_actual_video_on_workers(
    app, tmp_path, video
):
    secret = SecretStore()
    store = TelegramStore(tmp_path, secret)
    store.save_settings(TelegramSettings(token=TOKEN, bot_id=42, owner_id=OWNER))
    api = FakeAPI(app.thread())
    downloader, asr = FixtureDownloader(video, app.thread()), FixtureASR()
    pipeline = Pipeline(tmp_path, downloader, asr, FixtureTranslator(), authorize=lambda: None)
    manager = JobManager(pipeline, tmp_path)
    original_enqueue = manager.enqueue

    def enqueue(*args, **kwargs):
        assert QThread.currentThread() is app.thread(), "Queue mutation ran outside Qt UI thread"
        return original_enqueue(*args, **kwargs)

    manager.enqueue = enqueue
    controller = TelegramController(
        manager,
        SimpleNamespace(require_access=lambda: None),
        tmp_path,
        store=store,
        api_factory=lambda token: api,
    )
    try:
        controller.start()
        api.updates.put(
            {
                "update_id": 1,
                "message": {
                    "message_id": 1,
                    "from": {"id": OWNER},
                    "chat": {"id": OWNER, "type": "private"},
                    "text": URL,
                },
            }
        )
        wait(app, lambda: bool(store.requests))
        request = next(iter(store.requests.values()))
        wait(app, lambda: bool(request.message_id))
        update = {
            "update_id": 2,
            "callback_query": {
                "id": "cb",
                "from": {"id": OWNER},
                "message": {
                    "message_id": request.message_id,
                    "chat": {"id": OWNER, "type": "private"},
                },
                "data": f"vot:{request.id}:start",
            },
        }
        api.updates.put(update)
        api.updates.put(update)
        wait(app, lambda: request.delivery == "sent", timeout=35)
        assert len(manager.entries) == 1 and len(api.files) == 1
        assert downloader.downloads == 1 and asr.calls == 1
        assert api.files[0][1]["chat_id"] == str(OWNER)
        assert request.phase == "completed" and request.delivery_message_id
        wait(app, lambda: request.post_state == "sent")
        posts = [params for _, params in api.messages if "reply_parameters" in params]
        assert len(posts) == 1 and posts[0]["text"] == "Fixture Telegram title\n\n#fixture #video"
        assert posts[0]["reply_parameters"]["message_id"] == request.delivery_message_id
        assert [
            button["copy_text"]["text"] for button in posts[0]["reply_markup"]["inline_keyboard"][0]
        ] == ["Fixture Telegram title", "#fixture #video"]
        notice = translate("vi", "telegram.notice_completed").format(id=request.id[:6])
        assert sum(params["text"] == notice for _, params in api.messages) == 1
        assert TOKEN not in store.path.read_text(encoding="utf8")
        # Retry is delivery-only; keep all ASR/download checkpoints untouched.
        update = dict(update, update_id=3)
        update["callback_query"] = dict(
            update["callback_query"], id="retry", data=f"vot:{request.id}:retry_send"
        )
        api.updates.put(update)
        wait(app, lambda: len(api.files) == 2, timeout=15)
        assert len([params for _, params in api.messages if "reply_parameters" in params]) == 1
        assert downloader.downloads == 1 and asr.calls == 1
        assert sum(params["text"] == notice for _, params in api.messages) == 1
        # Reopen after an interrupted desktop callback: the manifest committed,
        # but the Telegram record still says running. Recover and send the
        # committed result rather than downloading/transcribing again.
        controller.shutdown()
        wait(app, lambda: not controller.busy and not manager.any_threads())
        manager.shutdown()
        store.update(request.id, phase="running", delivery="", artifact="", notified_phase="")
        restored_store = TelegramStore(tmp_path, secret)
        second_api = FakeAPI(app.thread())
        second_downloader, second_asr = FixtureDownloader(video, app.thread()), FixtureASR()
        second_pipeline = Pipeline(
            tmp_path, second_downloader, second_asr, FixtureTranslator(), authorize=lambda: None
        )
        second_manager = JobManager(second_pipeline, tmp_path)
        assert second_manager.restore() == 0  # completed jobs are not in the desktop queue
        second = TelegramController(
            second_manager,
            SimpleNamespace(require_access=lambda: None),
            tmp_path,
            store=restored_store,
            api_factory=lambda token: second_api,
        )
        try:
            second.start()
            wait(app, lambda: len(second_api.files) == 1, timeout=20)
            assert second_downloader.probes == second_downloader.downloads == second_asr.calls == 0
            assert not second_manager.entries
        finally:
            second.shutdown()
            second_manager.shutdown()
            wait(app, lambda: not second.busy and not second_manager.any_threads())
            second.deleteLater()
            second_manager.deleteLater()
    finally:
        controller.shutdown()
        manager.shutdown()
        wait(app, lambda: not controller.busy and not manager.any_threads())
        controller.deleteLater()
        manager.deleteLater()
        app.processEvents()


def test_configuration_dialog_keeps_token_private_and_retranslates_in_place(app, tmp_path):
    store = TelegramStore(tmp_path, SecretStore())
    controller = TelegramController(
        JobManager(SimpleNamespace(), tmp_path),
        SimpleNamespace(require_access=lambda: None),
        tmp_path,
        store=store,
    )
    language = ["vi"]
    dialog = TelegramDialog(controller, lambda key, **p: translate(language[0], key).format(**p))
    try:
        token_field = dialog.token
        dialog.token.setText(TOKEN)
        assert dialog.token.echoMode() == dialog.token.EchoMode.Password
        dialog.compress.setChecked(True)
        assert dialog._save()
        assert store.settings.token == TOKEN and store.settings.compress
        language[0] = "en"
        dialog.retranslate()
        assert dialog.token is token_field and "Connect bot" == dialog.start_button.text()
        assert dialog.token.echoMode() == dialog.token.EchoMode.Password
    finally:
        dialog.close()
        controller.shutdown()
        app.processEvents()


def test_closing_main_window_with_only_bot_active_offers_tray_and_stops_safely(
    app, tmp_path, monkeypatch
):
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings=settings, project_root=tmp_path, ask_on_close=True)
    api = FakeAPI(app.thread())
    window._telegram.api_factory = lambda token: api
    window._telegram.configure(
        TelegramSettings(token=TOKEN, bot_id=42, owner_id=OWNER, autostart=False)
    )
    window.show()
    try:
        window._telegram.start()
        wait(app, lambda: window._telegram.status[0] == "telegram.connected")
        decisions = []

        def minimize(*args):
            decisions.append("minimize")
            return "minimize"

        monkeypatch.setattr("video_ai_studio.ui.main_window.ask_close_choice", minimize)
        monkeypatch.setattr(window, "_minimize_to_tray", window.hide)
        window.close()
        assert decisions == ["minimize"] and window._telegram.running and not window._closing
        window.show()
        monkeypatch.setattr("video_ai_studio.ui.main_window.ask_close_choice", lambda *args: "quit")
        window.close()
        wait(app, lambda: not window._telegram.busy and not window.isVisible())
    finally:
        window._ask_on_close = False
        window.close()
        wait(app, lambda: not window._telegram.busy)
        app.processEvents()
