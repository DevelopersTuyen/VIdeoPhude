"""Platforms and AI Settings dialogs: one tab per job, each setting in one place."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QGroupBox
from test_network_status import finished_result

from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.dialogs import SettingsDialog
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.publish_dialog import PublishDialog


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def texts(language):
    holder = [language]

    def text(key, **params):
        return translate(holder[0], key).format(**params)

    return holder, text


def test_platforms_dialog_has_one_tab_per_job(app, tmp_path):
    language, text = texts("vi")
    dialog = PublishDialog(finished_result(tmp_path), text, open_url=lambda url: None)
    try:
        tabs = dialog.tabs
        keys = ("publish.tab.manual", "publish.tab.ai", "publish.tab.auto")
        assert [tabs.tabText(i) for i in range(3)] == [translate("vi", k) for k in keys]
        manual, ideas, automatic = (tabs.widget(i) for i in range(3))
        for widget in (
            dialog.platform_selector,
            dialog.caption_input,
            dialog.hashtag_input,
            dialog.open_button,
            dialog.copy_button,
            dialog.folder_button,
            dialog.save_button,
        ):
            assert manual.isAncestorOf(widget)
        for widget in (
            dialog.output_language,
            dialog.audience_input,
            dialog.generate_button,
            dialog.stop_button,
            dialog.variants,
            dialog.ai_preview,
            dialog.apply_button,
            dialog.transcript_button,
            dialog.research_button,
        ):
            assert ideas.isAncestorOf(widget)
        assert automatic.isAncestorOf(dialog.automatic_button)
        assert not tabs.isAncestorOf(dialog.status_label)  # shared below the tabs
        assert dialog.open_button.property("variant") == "primary"
        assert dialog.generate_button.property("variant") == "primary"
        # Applying an AI idea shows the post it changed.
        dialog._proposal = {
            "summary": "S",
            "variants": [
                {"title": "T", "caption": "C", "hook": "H", "cta": "X", "hashtags": ["#a"]}
            ],
        }
        dialog.variants.addItem("1")
        dialog.tabs.setCurrentIndex(1)
        dialog._apply_variant()
        assert dialog.tabs.currentIndex() == 0 and dialog.hashtag_input.text() == "#a"
        same = dialog.tabs
        language[0] = "en"
        dialog.retranslate()
        assert dialog.tabs is same
        assert [tabs.tabText(i) for i in range(3)] == [translate("en", k) for k in keys]
    finally:
        dialog.deleteLater()


def test_ai_settings_puts_each_setting_in_one_tab(app, tmp_path):
    language, text = texts("vi")
    dialog = SettingsDialog(tmp_path, Settings(tmp_path / "output"), text)
    try:
        pages = dialog._tab_pages
        assert list(pages) == ["translation", "speech", "hardware", "general"]
        assert [dialog.tabs.tabText(i) for i in range(4)] == [
            translate("vi", f"settings.tab.{name}") for name in pages
        ]
        placement = {
            "translation": (dialog.endpoint, dialog.ai.model, dialog.ai.catalog),
            "speech": (
                dialog.ai.whisper,
                dialog.device,
                dialog.compute,
                dialog.source_language,
            ),
            "hardware": (
                dialog.hardware_box,
                dialog.ai.hardware_button,
                dialog.ai.runtime_components,
            ),
            "general": (dialog.output, dialog.ai.openclaw_button),
        }
        for name, widgets in placement.items():
            for widget in widgets:
                assert pages[name].isAncestorOf(widget), (name, widget)
                others = [page for key, page in pages.items() if key != name]
                assert not any(page.isAncestorOf(widget) for page in others)
        # Hardware info and GPU components appear once, only on the hardware tab.
        hardware_groups = [
            box for box in pages["hardware"].findChildren(QGroupBox) if box.parent() is not None
        ]
        assert dialog.hardware_box in hardware_groups
        for name in ("translation", "speech", "general"):
            assert dialog.hardware_box not in pages[name].findChildren(QGroupBox)
        # Status, progress and Stop are shared below the tabs.
        for widget in (dialog.ai.status, dialog.ai.progress, dialog.ai.stop):
            assert not dialog.tabs.isAncestorOf(widget)
        assert dialog.save_button.property("variant") == "primary"
        assert dialog.ai.translation_apply.property("variant") == "secondary"
        dialog.show_tab("hardware")
        assert dialog.tabs.currentWidget() is pages["hardware"]
        # "&" in group titles is displayed literally instead of as a "_" mnemonic.
        assert dialog.hardware_box.title() == translate("vi", "advice.title").replace("&", "&&")
        language[0] = "en"
        dialog.retranslate()
        assert dialog.tabs.tabText(2) == translate("en", "settings.tab.hardware")
        assert dialog.hardware_box.title() == translate("en", "advice.title").replace("&", "&&")
    finally:
        dialog.deleteLater()
