"""Network dot in the header/dialogs and the finished platform-posting hookups."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from test_connectivity import granted
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import JobResult, Options, VideoInfo
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.i18n import TRANSLATIONS, translate
from video_ai_studio.ui.license_dialog import LicenseDialog
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.network_status import COLORS, NetworkStatus
from video_ai_studio.ui.publish_dialog import PublishDialog


def text(key, **params):
    return translate("vi", key).format(**params)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def policy():
    current = network_policy()
    saved = (current.mode, current.authorize_online)
    current.authorize_online = lambda: True
    yield current
    current.authorize_online = saved[1]
    current.set_mode(saved[0])


def make_window(tmp_path):
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    return MainWindow(settings, pipeline=pipeline)


def close_window(app, window):
    window.close()
    wait_for(app, lambda: not window._tasks)
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def finished_result(tmp_path):
    video = tmp_path / "xuat.mp4"
    video.write_bytes(b"mp4")
    return JobResult(
        VideoInfo("https://example.com/v", "#tag Video"),
        Options(),
        tmp_path,
        video,
        export_path=video,
    )


def test_dot_states_messages_and_recheck(app, policy):
    widget = NetworkStatus(text)
    seen = []
    widget.recheck.connect(lambda: seen.append(True))
    try:
        policy.set_mode("online")
        assert widget.refresh() == "online"
        assert widget.message.isHidden() and widget.message.text() == ""
        assert COLORS["online"] in widget.dot.styleSheet()
        assert widget.toolTip() == text("network.online")

        policy.set_mode("offline")
        assert widget.refresh() == "offline"
        assert not widget.message.isHidden()
        assert widget.message.text() == text("network.short_offline")
        assert COLORS["offline"] in widget.dot.styleSheet()
        assert text("network.click_recheck") in widget.toolTip()

        policy.set_mode("online")
        policy.authorize_online = lambda: False
        assert widget.refresh() == "license"
        assert widget.message.text() == text("network.short_license")
        assert NetworkStatus(text, require_license=False).refresh() == "online"

        policy.set_mode("unknown")
        assert widget.refresh() == "checking" and widget.message.isHidden()

        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        assert seen == [True]
    finally:
        widget.deleteLater()


def test_hide_when_online_only_for_settings_style_use(app, policy):
    from PySide6.QtWidgets import QWidget

    parent = QWidget()
    widget = NetworkStatus(text, parent, hide_when_online=True)
    policy.set_mode("online")
    widget.refresh()
    assert widget.isHidden()
    policy.set_mode("offline")
    widget.refresh()
    assert not widget.isHidden()
    parent.deleteLater()


def test_network_text_in_both_languages_and_retry_removed():
    for language in ("vi", "en"):
        catalog = TRANSLATIONS[language]
        assert "network.retry" not in catalog
        for key in ("network.short_offline", "network.short_license", "network.click_recheck"):
            assert catalog[key]
        assert catalog["publish.post"]


def test_main_window_header_dot_without_retry_button(app, tmp_path, policy):
    policy.set_mode("online")
    window = make_window(tmp_path)
    try:
        labels = {button.text() for button in window.findChildren(QPushButton)}
        assert not labels & {"Kiểm tra kết nối", "Check connection"}
        assert not hasattr(window, "network_retry") and not hasattr(window, "network_notice")
        window._refresh_controls()
        assert window.network_status.state == "online" and window.network_status.message.isHidden()

        policy.set_mode("offline")
        window._network_changed()
        assert window.network_status.state == "offline"
        assert window.network_status.message.text() == text("network.short_offline")

        window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
        assert window.network_status.message.text() == translate("en", "network.short_offline")
    finally:
        close_window(app, window)


def test_step7_publish_button_follows_result_and_busy_state(app, tmp_path, policy):
    policy.set_mode("online")
    window = make_window(tmp_path)
    try:
        assert window.publish_button.text() == text("publish.post")
        assert not window.publish_button.isEnabled()  # no finished video yet
        assert window.platform_button.isEnabled()
        window._result = finished_result(tmp_path)
        window._refresh_controls()
        assert window.publish_button.isEnabled()
        window._busy = True
        window._refresh_controls()
        assert not window.publish_button.isEnabled() and not window.platform_button.isEnabled()
        window._open_publish()  # ignored while a job is running; must not block on a dialog
        window._busy = False
        window._refresh_controls()
        assert window.publish_button.isEnabled()
    finally:
        close_window(app, window)


def test_publish_dialog_offline_keeps_copy_and_blocks_upload_page(app, tmp_path, policy):
    policy.set_mode("offline")
    opened = []
    dialog = PublishDialog(finished_result(tmp_path), text, open_url=opened.append)
    try:
        assert not dialog.network_status.isHidden()
        assert dialog.network_status.message.text() == text("network.short_offline")
        assert not dialog.open_button.isEnabled() and dialog.copy_button.isEnabled()
        dialog.copy_button.click()
        assert QGuiApplication.clipboard().text().endswith("#tag")
        dialog._open_page()
        assert opened == [] and dialog.status_label.text() == text("network.short_offline")

        policy.set_mode("online")
        dialog._refresh_network()
        assert dialog.network_status.isHidden() and dialog.open_button.isEnabled()
        dialog.open_button.click()
        assert [url.toString() for url in opened if url.scheme() == "https"]
        assert all(isinstance(url, QUrl) for url in opened)
    finally:
        dialog.deleteLater()


def test_publish_dialog_keeps_unsaved_edits_per_platform(app, tmp_path, policy):
    policy.set_mode("online")
    dialog = PublishDialog(finished_result(tmp_path), text, open_url=lambda url: None)
    try:
        dialog.caption_input.setPlainText("Bản TikTok đang sửa")
        dialog.hashtag_input.setText("#tiktok")
        dialog.platform_selector.setCurrentIndex(dialog.platform_selector.findData("facebook_page"))
        assert dialog.caption_input.toPlainText() == "Video"
        dialog.caption_input.setPlainText("Bản Fanpage")
        dialog.platform_selector.setCurrentIndex(dialog.platform_selector.findData("tiktok"))
        assert dialog.caption_input.toPlainText() == "Bản TikTok đang sửa"
        assert dialog.hashtag_input.text() == "#tiktok"
        dialog.platform_selector.setCurrentIndex(dialog.platform_selector.findData("facebook_page"))
        assert dialog.caption_input.toPlainText() == "Bản Fanpage"
    finally:
        dialog.deleteLater()


def test_license_dialog_uses_dot_instead_of_retry_button(app, tmp_path, policy):
    manager, _server = granted(tmp_path)
    policy.set_mode("offline")
    dialog = LicenseDialog(manager, text)
    try:
        assert not hasattr(dialog, "network_retry") and not hasattr(dialog, "network_notice")
        assert dialog.network_status.state == "offline"
        assert dialog.network_status.message.text() == text("network.short_offline")
        QTest.mouseClick(dialog.network_status, Qt.MouseButton.LeftButton)
        assert dialog._thread is None  # offline: clicking rechecks but sends no license request
        policy.set_mode("online")
        dialog._network_changed()
        assert dialog.network_status.state == "online"
        assert dialog.network_status.message.isHidden()
    finally:
        dialog.deleteLater()
        app.processEvents()
