"""Main window layout: grouped header, start page, option sections, result tabs."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication, QGroupBox, QScrollArea
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.i18n import TRANSLATIONS, translate
from video_ai_studio.ui.main_window import MainWindow


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    widget = MainWindow(settings, pipeline=pipeline)
    widget.resize(1440, 860)
    widget.show()
    app.processEvents()
    yield widget
    widget.close()
    wait_for(app, lambda: not widget._tasks)
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def caption_of(button):
    """The small group caption shown above a header button."""
    group = button.parentWidget()
    labels = [child for child in group.children() if child.objectName() == "groupCaption"]
    return labels[0].text() if labels else None


def test_header_groups_actions_by_purpose(window):
    def text(key):
        return translate("vi", key)

    expected = {
        "layout.group.create": (window.new_task_button, window.research_button),
        "layout.group.track": (window.tasks_button, window.history_button),
        "layout.group.publish": (window.platform_button, window.telegram_button),
        "layout.group.system": (window.settings_button, window.license_button),
    }
    for key, buttons in expected.items():
        for button in buttons:
            assert caption_of(button) == text(key)
            top = button.mapTo(window, button.rect().topLeft()).y()
            assert top < window.navigation.mapTo(window, window.navigation.rect().topLeft()).y()
    assert window.new_task_button.property("variant") == "primary"
    assert window.settings_button.property("variant") == "ghost"
    # Language and help are footer preferences, below the step list.
    nav_bottom = window.navigation.mapTo(window, window.navigation.rect().bottomLeft()).y()
    for widget in (window.language_selector, window.support_button):
        assert widget.mapTo(window, widget.rect().topLeft()).y() > nav_bottom


def test_start_page_offers_other_ways_and_hides_them_later(window):
    page = window.input_page
    assert page.isAncestorOf(window.image_video_button)
    assert page.isAncestorOf(window.batch_button)
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(QApplication.instance(), lambda: window.start_button.isEnabled())
    assert window.pages.currentWidget() is window.options_page
    assert not window.image_video_button.isVisible()


def test_options_sections_and_start_always_visible(window):
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(QApplication.instance(), lambda: window.start_button.isEnabled())
    scroll = window.options_page.findChild(QScrollArea)
    assert scroll is not None and scroll.isAncestorOf(window.options_group)
    assert not scroll.isAncestorOf(window.start_button)  # pinned below the scroll area
    assert window.start_button.isVisible()
    boxes = [child.title() for child in window.options_group.findChildren(QGroupBox)]
    for key in (
        "options.section.goal",
        "options.section.ai",
        "options.section.output",
        "options.section.extras",
    ):
        assert translate("vi", key) in boxes
    window.options_group.setEnabled(False)  # _refresh_controls still disables every section
    assert not window.mode_selector.isEnabled() and not window.audio_options_button.isEnabled()


def test_result_tabs_and_language_switch_in_place(window):
    app = QApplication.instance()
    window.source_input.setText("https://example.com/video.mp4")
    wait_for(app, lambda: window.start_button.isEnabled())
    window.embed_checkbox.setChecked(False)
    window.start_button.click()
    wait_for(app, lambda: not window._busy and window._result is not None)
    tabs = window.result_tools
    keys = ("result.group.subtitles", "result.group.audio", "result.group.picture")
    assert [tabs.tabText(i) for i in range(3)] == [translate("vi", k) for k in keys]
    assert tabs.widget(0).isAncestorOf(window.export_style_selector)
    assert tabs.widget(1).isAncestorOf(window.audio_result_button)
    assert tabs.widget(1).isAncestorOf(window.speakers_button)
    assert tabs.widget(2).isAncestorOf(window.clip_result_button)
    assert tabs.widget(2).isAncestorOf(window.video_edit_button)
    assert window.save_button.property("variant") == "primary"
    same = tabs
    window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
    assert window.result_tools is same
    assert [tabs.tabText(i) for i in range(3)] == [translate("en", k) for k in keys]
    assert caption_of(window.platform_button) == translate("en", "layout.group.publish")


def test_ampersand_labels_display_literally(window):
    label = translate("vi", "voice.title")
    assert "&" in label
    # Qt treats a single "&" as a mnemonic (shown as "_"); the window doubles it.
    assert window.audio_options_button.text() == label.replace("&", "&&")
    assert window.clip_result_button.text().replace("&&", "&") == translate("vi", "clip.title")


def test_layout_text_exists_in_both_languages():
    prefixes = ("layout.", "options.section.", "result.group.", "options.extras_hint")
    vi = {key for key in TRANSLATIONS["vi"] if key.startswith(prefixes)}
    en = {key for key in TRANSLATIONS["en"] if key.startswith(prefixes)}
    assert vi == en and len(vi) >= 20
