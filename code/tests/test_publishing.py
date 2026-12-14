"""Semi-automatic posting: caption preparation, saved drafts and the platform dialog."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from video_ai_studio.domain.workflow import JobResult, Options, VideoInfo
from video_ai_studio.services.publishing import (
    PLATFORM_HOME_URLS,
    PLATFORM_URLS,
    PostDraft,
    draft_path,
    load_draft,
    normalize_hashtags,
    post_video,
    save_draft,
    split_hashtags,
    suggest_draft,
)
from video_ai_studio.ui.i18n import TRANSLATIONS, translate
from video_ai_studio.ui.publish_dialog import PublishDialog

TITLE = "#hoctiengtrung #cartoonviral Học tiếng Trung mỗi ngày #vuinhonhaihuoc"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make_result(tmp_path, title=TITLE, exported=True):
    source = tmp_path / "source video.mp4"
    source.write_bytes(b"source")
    export = tmp_path / "Phụ đề" / "video có phụ đề.mp4"
    if exported:
        export.parent.mkdir()
        export.write_bytes(b"export")
    return JobResult(
        VideoInfo("https://example.com/v", title, site="TikTok"),
        Options(),
        tmp_path,
        source,
        export_path=export,
    )


def test_split_and_normalize_hashtags():
    caption, tags = split_hashtags(TITLE)
    assert caption == "Học tiếng Trung mỗi ngày"
    assert tags == ("#hoctiengtrung", "#cartoonviral", "#vuinhonhaihuoc")
    assert normalize_hashtags("phude, #Video #video  tiếng_việt") == (
        "#phude",
        "#Video",
        "#tiếng_việt",
    )
    assert split_hashtags("") == ("", ())


def test_draft_text_and_round_trip(tmp_path):
    draft = PostDraft("tiktok", "Dòng 1\nDòng 2", ("#a", "#b"))
    assert draft.text() == "Dòng 1\nDòng 2\n\n#a #b"
    assert PostDraft("tiktok").text() == ""
    path = save_draft(tmp_path, draft)
    assert path == draft_path(tmp_path, "tiktok")
    assert path.read_text(encoding="utf-8") == "Dòng 1\nDòng 2\n\n#a #b\n"
    assert load_draft(tmp_path, "tiktok") == draft
    assert load_draft(tmp_path, "facebook_page") is None
    assert not list(path.parent.glob(".caption-*"))


def test_saved_draft_without_tags_or_with_leading_hashtag_text(tmp_path):
    save_draft(tmp_path, PostDraft("facebook_page", "Chỉ có nội dung"))
    assert load_draft(tmp_path, "facebook_page") == PostDraft("facebook_page", "Chỉ có nội dung")
    path = draft_path(tmp_path, "facebook_profile")
    path.parent.mkdir(exist_ok=True)
    path.write_text("#1 bài hay nhất\n", encoding="utf-8")
    assert load_draft(tmp_path, "facebook_profile").caption == "#1 bài hay nhất"


def test_suggest_prefers_saved_draft_and_rejects_unknown_platform(tmp_path):
    result = make_result(tmp_path)
    assert suggest_draft(result, "tiktok").caption == "Học tiếng Trung mỗi ngày"
    save_draft(tmp_path, PostDraft("tiktok", "Đã sửa", ("#x",)))
    assert suggest_draft(result, "tiktok") == PostDraft("tiktok", "Đã sửa", ("#x",))
    assert suggest_draft(result, "facebook_page").caption == "Học tiếng Trung mỗi ngày"
    with pytest.raises(ValueError):
        suggest_draft(result, "instagram")


def test_post_video_prefers_export_and_falls_back_to_source(tmp_path):
    assert post_video(None) is None
    result = make_result(tmp_path)
    assert post_video(result) == result.export_path
    result.export_path.unlink()
    assert post_video(result) == result.video_path
    result.video_path.unlink()
    assert post_video(result) is None


def test_publish_text_exists_in_both_languages():
    keys = {key for key in TRANSLATIONS["vi"] if key.startswith("publish.")}
    assert keys and keys == {key for key in TRANSLATIONS["en"] if key.startswith("publish.")}
    assert {f"publish.platform.{name}" for name in PLATFORM_URLS} <= keys
    assert {f"publish.note.{name}" for name in PLATFORM_URLS} <= keys


@pytest.mark.parametrize("language", ["vi", "en"])
def test_dialog_copies_saves_and_opens_without_posting(app, tmp_path, language):
    def text(key, **params):
        return translate(language, key).format(**params)

    opened = []
    result = make_result(tmp_path)
    dialog = PublishDialog(result, text, open_url=opened.append)
    try:
        assert dialog.windowTitle().endswith(text("publish.dialog_title"))
        assert dialog.caption_input.toPlainText() == "Học tiếng Trung mỗi ngày"
        assert dialog.hashtag_input.text() == "#hoctiengtrung #cartoonviral #vuinhonhaihuoc"
        assert dialog.video_label.text() == str(result.export_path)
        assert dialog.open_button.isEnabled()

        dialog.caption_input.setPlainText("Bản đã sửa")
        dialog.hashtag_input.setText("phude #Video")
        dialog.copy_button.click()
        assert QGuiApplication.clipboard().text() == "Bản đã sửa\n\n#phude #Video"
        assert dialog.status_label.text() == text("publish.copied")

        dialog.platform_selector.setCurrentIndex(dialog.platform_selector.findData("tiktok"))
        dialog.caption_input.setPlainText("Đăng TikTok")
        dialog.open_button.click()
        assert [url.toString() for url in opened[1:]] == [PLATFORM_URLS["tiktok"]]
        assert opened[0].toLocalFile() == str(result.export_path.parent).replace("\\", "/")
        assert load_draft(tmp_path, "tiktok").caption == "Đăng TikTok"
        assert str(draft_path(tmp_path, "tiktok")) in dialog.status_label.text()

        dialog.platform_selector.setCurrentIndex(dialog.platform_selector.findData("facebook_page"))
        assert dialog.platform_note.text() == text("publish.note.facebook_page")
        assert dialog.caption_input.toPlainText() == "Học tiếng Trung mỗi ngày"
        dialog.platform_selector.setCurrentIndex(dialog.platform_selector.findData("tiktok"))
        assert dialog.caption_input.toPlainText() == "Đăng TikTok"
    finally:
        dialog.deleteLater()


def test_main_window_platform_button_opens_dialog(app, tmp_path):
    import time

    from PySide6.QtCore import QEvent, QSettings, QTimer
    from test_pipeline import StubDownloader, StubTranscriber, StubTranslator

    from video_ai_studio.services.pipeline import Pipeline
    from video_ai_studio.ui.main_window import MainWindow

    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    window = MainWindow(settings, pipeline=pipeline)
    seen = []

    def close_modal():
        dialog = QApplication.activeModalWidget()
        seen.append(dialog)
        if dialog is not None:
            dialog.reject()

    try:
        assert window.platform_button.text() == "Nền tảng"
        window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
        assert window.platform_button.text() == "Platforms"
        QTimer.singleShot(0, close_modal)
        window.platform_button.click()
        assert isinstance(seen[0], PublishDialog)
        assert not seen[0].open_button.isEnabled()
    finally:
        window.close()
        end = time.monotonic() + 5
        while window._tasks and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.005)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_dialog_without_video_disables_actions(app):
    def text(key, **params):
        return translate("vi", key).format(**params)

    opened = []
    dialog = PublishDialog(None, text, open_url=opened.append)
    try:
        assert dialog.video_label.text() == text("publish.no_video")
        assert not dialog.open_button.isEnabled()
        assert not dialog.copy_button.isEnabled()
        dialog._open_page()
        assert opened == []
        assert dialog.open_platform_button.isEnabled()
        for platform, url in PLATFORM_HOME_URLS.items():
            dialog.platform_selector.setCurrentIndex(dialog.platform_selector.findData(platform))
            dialog.open_platform_button.click()
            assert opened[-1].toString() == url
        from video_ai_studio.services.connectivity import network_policy

        network_policy().set_mode("offline")
        dialog._refresh_network()
        assert not dialog.open_platform_button.isEnabled()
        previous = len(opened)
        dialog._open_platform()
        assert len(opened) == previous
        button = dialog.open_platform_button
        dialog._text = lambda key, **params: translate("en", key).format(**params)
        dialog.retranslate()
        assert dialog.open_platform_button is button and button.text() == "Open platform"
    finally:
        dialog.deleteLater()
