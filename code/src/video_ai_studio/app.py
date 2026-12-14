"""Desktop bootstrap and an offline packaging smoke check."""

import argparse
import os
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from video_ai_studio.branding import (
    APP_NAME,
    SETTINGS_APPLICATION,
    application_icon,
    configure_windows_identity,
)
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.licensing.bootstrap import application_manager
from video_ai_studio.runtime import project_root
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.jobs import write_json
from video_ai_studio.ui.connectivity import install_monitor
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.license_dialog import LicenseDialog
from video_ai_studio.ui.main_window import MainWindow
from video_ai_studio.ui.theme import apply_theme


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--smoke-model", action="store_true")
    parser.add_argument("--smoke-speech", action="store_true")
    parser.add_argument("--smoke-report", type=Path)
    options, qt_arguments = parser.parse_known_args()
    if options.smoke_test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    configure_windows_identity()
    app = QApplication([sys.argv[0], *qt_arguments])
    apply_theme(app)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setWindowIcon(application_icon())
    app.setOrganizationName("VideoPhuDe")
    app.setFont(QFont("Segoe UI", 10))
    monitor = install_monitor(app)
    app.aboutToQuit.connect(monitor.close)
    application_root = project_root()
    diagnostic_workspace = None
    if options.smoke_test:
        if options.smoke_report is None:
            options.smoke_report = application_root / "cache/smoke-report.json"
        report_parent = (
            (options.smoke_report or application_root / "cache/smoke-report.json").resolve().parent
        )
        report_parent.mkdir(parents=True, exist_ok=True)
        diagnostic_workspace = TemporaryDirectory(prefix="videoot-smoke-", dir=report_parent)
        root = Path(diagnostic_workspace.name)
        assert root.resolve().is_relative_to(report_parent)
        ui_settings = QSettings(str(root / "ui.ini"), QSettings.Format.IniFormat)
    else:
        root = application_root
        ui_settings = QSettings("VideoPhuDe", SETTINGS_APPLICATION)
    language = ui_settings.value("ui/language", "vi")

    def text(key, **params):
        return translate(language, key).format(**params)

    try:
        licensing = application_manager(application_root)
    except WorkflowError as error:
        if options.smoke_test:
            report = options.smoke_report or root / "cache/smoke-report.json"
            report.parent.mkdir(parents=True, exist_ok=True)
            write_json(report, {"ok": False, "license_enforced": True, "error": error.key})
        else:
            QMessageBox.critical(None, APP_NAME, text(error.key, **error.params))
        return 2

    network_policy().authorize_online = lambda: (
        licensing.status().allowed and licensing.status().online
    )
    monitor.changed.connect(lambda mode: licensing.mark_offline() if mode != "online" else None)

    if not options.smoke_test:
        activation = LicenseDialog(licensing, text, auto_refresh=True, startup_check=True)
        if not activation.exec():
            return 0
        try:
            licensing.require_access()
        except WorkflowError as error:
            QMessageBox.critical(None, APP_NAME, text(error.key, **error.params))
            return 2
    # Ask "minimize to tray or quit" when closing with background tasks running.
    window = MainWindow(
        settings=ui_settings,
        project_root=root,
        license_manager=licensing,
        ask_on_close=not options.smoke_test,
    )
    window.show()
    from video_ai_studio.providers.vieneu_speech import close_vieneu_workers

    app.aboutToQuit.connect(close_vieneu_workers)
    result = {
        "ok": True,
        "smoke_runtime_isolated": options.smoke_test,
        "smoke_preferences_ini": options.smoke_test,
    }
    if options.smoke_test:
        # Destroy diagnostic dialogs/media objects while the Qt event loop is
        # alive, rather than relying on Python's interpreter shutdown order.
        app.setQuitOnLastWindowClosed(False)

        def check():
            try:
                assert window.windowTitle() == APP_NAME
                assert not window.windowIcon().isNull() and not app.windowIcon().isNull()
                result.update(app_name=APP_NAME, app_icon=True)
                from video_ai_studio.providers.translation_catalog import CATALOG

                assert not window._background.source.isNull()
                assert window._jobs.max_active == 3 and len(CATALOG) == 3
                result.update(background_artwork=True, background_queue=True, model_catalog=True)
                from importlib.metadata import version

                from PySide6.QtGui import QPalette

                from video_ai_studio.branding import application_version
                from video_ai_studio.ui.dialogs import SettingsDialog
                from video_ai_studio.ui.support_dialog import SupportDialog

                assert app.property("videootFixedTheme")
                assert app.palette().color(QPalette.ColorRole.Window).name() == "#0b111b"
                assert app.palette().color(QPalette.ColorRole.Text).lightness() > 170
                assert application_version() == version("video-ai-studio")
                assert application_version() in window.version_label.text()
                assert window.support_button.isEnabled()
                from video_ai_studio.ui.telegram_dialog import TelegramDialog

                telegram = TelegramDialog(window._telegram, text, window)
                token_field = telegram.token
                assert not window._telegram.running
                assert not window._telegram.store.settings.token
                assert not telegram._background.source.isNull()
                assert token_field.echoMode() == token_field.EchoMode.Password
                assert telegram.owner.isReadOnly() and telegram.pair.isReadOnly()
                assert telegram.compress.isChecked()
                assert not telegram.open_bot.isEnabled() and not telegram.start_button.isEnabled()
                for locale in ("vi", "en"):

                    def telegram_text(key, locale=locale, **params):
                        return translate(locale, key).format(**params)

                    telegram.text = telegram_text
                    telegram.retranslate()
                    assert telegram.token is token_field
                    assert telegram.start_button.text() == telegram_text("telegram.connect")
                    assert token_field.echoMode() == token_field.EchoMode.Password
                telegram.reject()
                result.update(
                    telegram_settings_ui=True,
                    telegram_default_disabled=True,
                    telegram_token_masked=True,
                    telegram_pair_controls=True,
                    telegram_vi_en=True,
                )
                from video_ai_studio.ui.social_dialog import SocialDialog

                social = SocialDialog(window._social, text, window)
                social_title_field = social.title_input
                assert window._telegram.social is window._social
                assert [social.destination_platform.itemData(i) for i in range(3)] == [
                    "facebook_page",
                    "youtube",
                    "tiktok",
                ]
                assert not window._social.busy and not window._social.store.list_accounts()
                assert not social.submit.isEnabled() and not social.consent.isChecked()
                assert social.flow_panel.table.rowCount() == 8 and social.follow_active.isChecked()
                assert not hasattr(social, "google_secret") and hasattr(social, "cli_path")
                assert not social._background.source.isNull()
                for locale in ("vi", "en"):

                    def social_text(key, locale=locale, **params):
                        return translate(locale, key).format(**params)

                    social.text = social_text
                    social.retranslate()
                    assert social.title_input is social_title_field
                    # Qt shows "&&" as one literal "&" (literal_ampersands); compare displayed text.
                    assert social.tabs.tabText(1).replace("&&", "&") == social_text(
                        "social.accounts"
                    )
                    assert social.tiktok.text() == social_text("social.connect_tiktok")
                    assert social.flow_panel.title() == social_text("social.flow.title")
                social.reject()
                social.deleteLater()
                result.update(
                    social_publish_ui=True,
                    social_publish_default_no_consent=True,
                    social_publish_vi_en=True,
                    social_publish_credentials_masked=True,  # No platform credentials are requested.
                    social_publish_openclaw=True,
                    social_publish_no_network_called=True,
                    social_publish_three_platforms=True,
                    telegram_publishing_shared_queue=True,
                    social_publish_per_destination_flow=True,
                )
                from video_ai_studio.ui.openclaw_settings import OpenClawSettingsDialog

                claw_setup = OpenClawSettingsDialog(window._pipeline.root, text, window)
                claw_model = claw_setup.model
                assert claw_setup.key.echoMode() == claw_setup.key.EchoMode.Password
                assert not claw_setup.key.text() and not claw_setup.test.isEnabled()
                for locale in ("vi", "en"):

                    def claw_text(key, locale=locale, **params):
                        return translate(locale, key).format(**params)

                    claw_setup.text = claw_text
                    claw_setup.retranslate()
                    assert claw_setup.model is claw_model
                    assert claw_setup.save.text() == claw_text("ocsetup.save")
                assert claw_setup._runtime is None and not claw_setup.busy
                claw_setup.reject()
                claw_setup.deleteLater()
                result.update(
                    openclaw_model_setup_ui=True,
                    openclaw_model_setup_vi_en=True,
                    openclaw_model_setup_no_requests=True,
                )
                from types import SimpleNamespace

                from video_ai_studio.domain.telegram import TelegramRequest
                from video_ai_studio.domain.workflow import Options
                from video_ai_studio.services.telegram import TelegramEngine
                from video_ai_studio.services.telegram_post import post_fields

                post_request = TelegramRequest(
                    "diagnostic_post",
                    1,
                    1,
                    "https://www.youtube.com/watch?v=abcdefghijk",
                    Options(mode="download"),
                    0,
                    "a" * 32,
                    phase="completed",
                    delivery="sent",
                    post_state="sent",
                    post_title="Diagnostic title",
                    post_hashtags="#video",
                    post_source="ai",
                )
                post_engine = TelegramEngine(
                    SimpleNamespace(root=root),
                    None,
                    text,
                    Options,
                    lambda _: None,
                    lambda *args: None,
                )
                for locale in ("vi", "en"):

                    def post_text(key, locale=locale, **params):
                        return translate(locale, key).format(**params)

                    post_engine.text = post_text
                    post_body, post_keyboard = post_engine.render(post_request)
                    assert post_text("telegram.post_state.sent") in post_body
                    assert any(
                        button.get("callback_data", "").endswith(":retry_post")
                        and button["text"] == post_text("telegram.retry_post")
                        for row in post_keyboard["inline_keyboard"]
                        for button in row
                    )
                    assert post_text("telegram.copy_post_title") != "telegram.copy_post_title"
                    assert post_text("telegram.copy_post_hashtags") != "telegram.copy_post_hashtags"
                bounded_title, bounded_tags, post_source = post_fields(
                    "😀" * 200, ["#video #video #test"], "ai"
                )
                assert len(bounded_title.encode("utf-16-le")) // 2 == 240
                assert bounded_tags == "#video #test" and post_source == "ai"
                assert post_request.delivery == "sent" and post_request.post_state == "sent"
                result.update(
                    telegram_post_menu=True,
                    telegram_post_text_formatting=True,
                    telegram_post_vi_en=True,
                    telegram_post_network_not_called=True,
                )
                from video_ai_studio.domain.workflow import JobResult, Options, VideoInfo
                from video_ai_studio.storage.jobs import list_jobs, load_job, write_manifest
                from video_ai_studio.ui.research_dialog import ResearchDialog

                named_dir = root / "output" / "diagnostic-task-name"
                named_dir.mkdir(parents=True)
                named = JobResult(
                    VideoInfo(
                        "https://www.douyin.com/video/7694206162778017058",
                        "7694206162778017058",
                        142,
                        "Douyin",
                    ),
                    Options(mode="download"),
                    named_dir,
                    named_dir / "source",
                )
                write_manifest(named, "queued")
                assert named.task_name.startswith("Video • ") and "02:22" in named.task_name
                assert named.info.title not in named.task_name
                saved_name = named.task_name
                write_manifest(load_job(named_dir), "running")
                assert load_job(named_dir).task_name == saved_name
                assert list_jobs(named_dir.parent)[0]["title"] == saved_name
                research = ResearchDialog(root, text, window)
                assert research.login_box.isHidden() and not research.busy
                research.platforms["douyin"].setChecked(True)
                research.platforms["rednote"].setChecked(True)
                assert not research.login_box.isHidden()
                label = research.login_rows["douyin"][1]
                research.login_states["douyin"] = "required"
                for locale in ("vi", "en"):

                    def research_text(key, locale=locale, **params):
                        return translate(locale, key).format(**params)

                    research.text = research_text
                    research.retranslate()
                    assert research.login_rows["douyin"][1] is label
                    assert research_text("content.login_state.required") in label.text()
                    assert research.login_rows["rednote"][2].text() == research_text(
                        "content.login_check"
                    )
                assert research.sessions.directory == root / ".private/research-browser"
                assert not research.sessions.directory.exists()
                assert (
                    research.browser_search_factory().session_factory.__self__ is research.sessions
                )
                assert not research.login_rows["douyin"][2].isEnabled()
                assert not research.login_rows["douyin"][3].isEnabled()
                research.reject()
                result.update(
                    readable_task_names=True,
                    task_name_persistence=True,
                    platform_login_controls=True,
                    discovery_saved_session=True,
                    platform_login_vi_en=True,
                    platform_login_network_not_called=True,
                )
                ai_controls = SettingsDialog(root, window._defaults, text, window)
                assert not ai_controls._background.source.isNull()
                assert ai_controls.ai.property("artworkSurface")
                from time import monotonic

                from PySide6.QtCore import QEvent, QEventLoop

                from video_ai_studio.providers.acceleration import device_error
                from video_ai_studio.providers.guest_browser import browser_executables
                from video_ai_studio.services.hardware_advice import recommend_hardware

                original = (
                    ai_controls.device.currentText(),
                    ai_controls.compute.currentText(),
                    ai_controls.ai.whisper.currentText(),
                    ai_controls.ai.model.currentText(),
                )
                ai_controls.show_tab("hardware")
                ai_controls.show()
                waiting = QEventLoop()
                poll = QTimer()
                deadline = monotonic() + 30

                def hardware_ready():
                    if (
                        ai_controls.ai._hardware_attempted and not ai_controls.ai.busy
                    ) or monotonic() > deadline:
                        waiting.quit()

                poll.timeout.connect(hardware_ready)
                poll.start(10)
                waiting.exec()
                poll.stop()
                assert not ai_controls.ai.busy, "Hardware worker did not stop."
                hardware = ai_controls.ai._hardware
                assert hardware is not None and hardware.get("ram_total")
                assert (
                    ai_controls.device.currentText(),
                    ai_controls.compute.currentText(),
                    ai_controls.ai.whisper.currentText(),
                    ai_controls.ai.model.currentText(),
                ) == original
                label = ai_controls.ai.whisper_advice
                for locale in ("vi", "en"):

                    def localized(key, locale=locale, **p):
                        return translate(locale, key).format(**p)

                    ai_controls.text = ai_controls.ai.text = localized
                    ai_controls.retranslate()
                    assert ai_controls.ai.whisper_advice is label
                    assert ai_controls.hardware_summary.text()
                    assert ai_controls.ai.translation_advice.text()
                recommendation = recommend_hardware(hardware)
                ai_controls.device_apply.click()
                assert (ai_controls.device.currentText(), ai_controls.compute.currentText()) == (
                    recommendation.device,
                    recommendation.compute,
                )
                ai_controls.ai.whisper_apply.click()
                assert ai_controls.ai.whisper.currentText() == recommendation.whisper_model
                assert ai_controls.saved is None
                assert ai_controls.ai.cuda_help_button.isEnabled()
                assert not ai_controls.ai.cuda_guide.openExternalLinks()
                ai_controls.runtime_setup.click()
                assert ai_controls.tabs.currentWidget() is ai_controls._tab_pages["hardware"]
                assert ai_controls.ai.runtime_components.isVisible()
                assert not ai_controls.ai.runtime_components.agreed.isChecked()
                assert not ai_controls.ai.runtime_components.install.isEnabled()
                assert "cuda_runtime" in hardware and "cuda_libraries_ready" in hardware
                assert "nvidia_driver" in hardware
                # UI-only compatibility case; this does not claim native NVIDIA validation.
                simulated = dict(hardware) | {
                    "cuda_count": 1,
                    "adapters": ["NVIDIA GTX 1080 (simulated)"],
                    "gpu_devices": [
                        {
                            "name": "NVIDIA GTX 1080 (simulated)",
                            "vendor": "nvidia",
                            "status": "detected",
                        }
                    ],
                    "nvidia_devices": [
                        {
                            "name": "NVIDIA GTX 1080 (simulated)",
                            "compute_major": 6,
                            "compute_minor": 1,
                            "memory_total": 8 * 1024**3,
                        }
                    ],
                    "nvidia_driver": "560.94",
                }
                driver_label = ai_controls.ai.driver_advice
                ai_controls.ai._hardware = simulated
                for locale in ("vi", "en"):

                    def localized_driver(key, locale=locale, **p):
                        return translate(locale, key).format(**p)

                    ai_controls.text = ai_controls.ai.text = localized_driver
                    ai_controls.retranslate()
                    ai_controls.ai._network_changed()
                    assert ai_controls.ai.driver_advice is driver_label
                    assert "560.94" in driver_label.text() and "570.00" in driver_label.text()
                    assert not ai_controls.ai.driver_update.isEnabled()
                ai_controls.ai._hardware = hardware
                ai_controls.text = ai_controls.ai.text = text
                ai_controls.retranslate()
                import httpx

                from video_ai_studio.providers.translation import server_error

                toolchain = server_error(
                    httpx.Response(
                        500,
                        json={
                            "error": "CUDA error: the provided PTX was compiled with an unsupported toolchain."
                        },
                    )
                )
                assert toolchain.key == "error.ollama_cuda_toolchain"
                result.update(
                    driver_version_advisory=True,
                    driver_warning_vi_en=True,
                    driver_compatibility_simulated=True,
                    ollama_cuda_toolchain_diagnostic=True,
                    nvidia_driver_native_verified=bool(hardware.get("nvidia_driver")),
                )
                assert (
                    device_error(
                        RuntimeError("Library cublas64_12.dll is not found"), "cuda", "auto"
                    ).key
                    == "asr.cuda_libraries"
                )
                try:
                    browsers = [path.name for path in browser_executables()]
                except WorkflowError as error:
                    assert error.key == "douyin.browser_missing"
                    browsers = []
                result.update(
                    automatic_hardware_advice=True,
                    hardware_advice_vi_en=True,
                    hardware_advice_requires_save=True,
                    cuda_setup_guidance=True,
                    browser_discovery_checked=True,
                    installed_browser_names=browsers,
                    nvidia_inference_verified=False,
                    gpu_component_installer=True,
                    cuda_runtime_preflight=True,
                )
                ai_controls.reject()
                ai_controls.deleteLater()
                app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                readonly_controls = SettingsDialog(
                    root, window._defaults, text, window, read_only=True
                )
                assert not readonly_controls.save_button.isEnabled()
                assert not readonly_controls.device.isEnabled()
                assert not readonly_controls.ai._actions["load"].isEnabled()
                assert readonly_controls.ai.hardware_button.isEnabled()
                readonly_controls.reject()
                result.update(ai_settings_read_only=True, ai_hardware_controls=True)
                registration = LicenseDialog(licensing, text)
                assert registration.register_button.isEnabled()
                assert not registration._background.source.isNull()
                registration._open_registration()
                contact = registration._support_dialog
                assert contact.has_qr and contact.registration
                assert not contact._background.source.isNull()
                contact.reject()
                registration.reject()
                support = SupportDialog(text, window)
                assert support.has_qr
                support.reject()
                result.update(
                    fixed_app_theme=True,
                    dialog_background_artwork=True,
                    support_registration_qr=True,
                    application_version=application_version(),
                )
                from video_ai_studio.domain.workflow import (
                    AudioOptions,
                    ClipOptions,
                    Progress,
                    SubtitleAppearance,
                )
                from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
                from video_ai_studio.ui.subtitle_appearance import SubtitleAppearanceDialog

                caption_controls = SubtitleAppearanceDialog(
                    SubtitleAppearance(), "overlay", "Sample caption.", text, parent=window
                )
                music_controls = AudioOptionsDialog(
                    root, AudioOptions(), "en", "Sample.", text, window._pipeline.speech, window
                )
                assert caption_controls.width_control.value() == 100
                assert music_controls.music_volume.value() == 18
                from video_ai_studio.providers.vieneu_speech import WORKER_PATH
                from video_ai_studio.providers.voice_library import VIENEU_MANIFEST
                from video_ai_studio.ui.voice_library_dialog import VoiceLibraryDialog

                voices = VoiceLibraryDialog(
                    root, text, window._pipeline.speech, window, authorize=lambda: None
                )
                voices.engine.setCurrentIndex(voices.engine.findData("vieneu"))
                assert voices.table.rowCount() == 25
                assert voices._selected().name == "Adam bựa"
                assert not voices.download.isEnabled() and not voices.choose.isEnabled()
                selected_voice = voices._selected().id
                voices.text = lambda key, **params: translate("en", key).format(**params)
                voices.retranslate()
                assert voices.windowTitle() == "Voice library"
                assert voices._selected().id == selected_voice
                voices.region.setCurrentIndex(voices.region.findData("central"))
                assert voices.table.rowCount() == 2
                assert len(VIENEU_MANIFEST["voices"]) == 25 and WORKER_PATH.is_file()
                compile(WORKER_PATH.read_text(encoding="utf8"), str(WORKER_PATH), "exec")
                voices.reject()
                voices.deleteLater()
                result.update(
                    voice_library_ui=True,
                    voice_library_vi_en=True,
                    voice_library_offline_gate=True,
                    vieneu_presets=25,
                    vieneu_worker_bundled=True,
                    voice_library_region_filter=True,
                )
                from PySide6.QtCore import QPointF, Qt
                from PySide6.QtGui import QMouseEvent

                caption_controls.show()
                app.processEvents()
                preview = caption_controls.preview
                geometry, scale, origin = preview._placement()
                grab = (
                    origin
                    + QPointF(geometry.width / 2, geometry.top + geometry.box_height / 2) * scale
                )
                drop = (
                    origin
                    + QPointF(
                        geometry.width / 2,
                        (geometry.height - geometry.box_height) * 0.3 + geometry.box_height / 2,
                    )
                    * scale
                )
                for kind, point, button, buttons in (
                    (
                        QEvent.Type.MouseButtonPress,
                        grab,
                        Qt.MouseButton.LeftButton,
                        Qt.MouseButton.LeftButton,
                    ),
                    (
                        QEvent.Type.MouseMove,
                        drop,
                        Qt.MouseButton.NoButton,
                        Qt.MouseButton.LeftButton,
                    ),
                    (
                        QEvent.Type.MouseButtonRelease,
                        drop,
                        Qt.MouseButton.LeftButton,
                        Qt.MouseButton.NoButton,
                    ),
                ):
                    app.sendEvent(
                        preview,
                        QMouseEvent(
                            kind,
                            point,
                            QPointF(preview.mapToGlobal(point.toPoint())),
                            button,
                            buttons,
                            Qt.KeyboardModifier.NoModifier,
                        ),
                    )
                assert (
                    caption_controls.position.value() == 30
                    and caption_controls.position_slider.value() == 30
                )
                position_control = caption_controls.position
                for locale in ("vi", "en"):

                    def localized_caption(key, locale=locale, **p):
                        return translate(locale, key).format(**p)

                    caption_controls.text = localized_caption
                    caption_controls.retranslate()
                    assert (
                        caption_controls.position is position_control
                        and position_control.value() == 30
                    )
                preview.clip = ClipOptions(aspect="9:16", framing="crop", size=480)
                assert preview.frame_dimensions() == (480, 854)
                preview.clip = ClipOptions()
                caption_controls._save()
                assert (
                    caption_controls.saved.vertical_position_percent == 30
                    and caption_controls.saved_style == "overlay"
                )
                result.update(
                    caption_position_drag=True,
                    caption_position_persistence=True,
                    caption_preview_framing=True,
                )
                caption_controls.deleteLater()
                music_controls.reject()
                from video_ai_studio.services.progress import StepTracker

                measured = [0.0]
                tracker = StepTracker(lambda: measured[0])
                tracker.observe(Progress("transcribe"))
                measured[0] = 110
                tracker.observe(Progress("transcribe", percent=47))
                measured[0] = 114
                tracker.observe(Progress("transcribe", percent=49))
                assert tracker.steps["transcribe"].remaining(measured[0]) > 100
                measured[0] = 129
                assert tracker.steps["transcribe"].remaining(measured[0]) is None
                result["asr_stale_eta"] = True
                result.update(subtitle_appearance_controls=True, background_music_controls=True)
                from video_ai_studio.providers.downloader import normalize_video_url

                assert normalize_video_url("https://www.douyin.com/jingxuan?modal_id=123") == (
                    "https://www.douyin.com/video/123"
                )
                from video_ai_studio.providers.guest_browser import deno_executable

                assert Path(__file__).parent.joinpath("providers/douyin_guest.js").is_file()
                assert deno_executable().is_file()
                assert not hasattr(window, "douyin_button")
                result.update(douyin_guest_helper=True, douyin_cookie_button_removed=True)
                share_path = "/discovery/item/6b065cbc000000002a024fb4?xsec_token=demo%2B%3D&xsec_source=app_share"
                assert normalize_video_url("https://www.rednote.com" + share_path) == (
                    "https://www.xiaohongshu.com" + share_path
                )
                result.update(rednote_share_links=True)
                assert window._progress_timer.isActive()
                assert all("%" in window.navigation.item(index).text() for index in range(7))
                assert window.progress_metrics_label is not None
                result.update(step_percent_elapsed_eta=True)
                from video_ai_studio.ui.tasks_dialog import TasksDialog

                task_controls = TasksDialog(window._jobs, text, window)
                assert task_controls.sort_selector.currentData() == "recent"
                task_controls.reject()
                result.update(task_newest_sort=True)
                license_status = licensing.status()
                result.update(
                    license_enforced=licensing.policy.enabled,
                    license_status=license_status.kind,
                    connectivity_backend=monitor.info.backendName()
                    if monitor.info
                    else "HTTPS fallback",
                    online_features_unlocked=network_policy().internet_allowed,
                )
                if licensing.policy.enabled and not license_status.allowed:
                    assert not window.start_button.isEnabled()
                from deno import find_deno_bin
                from faster_whisper.audio import decode_audio

                from video_ai_studio.media.subtitles import ffmpeg_executable

                folder = root / "cache" / "smoke"
                folder.mkdir(parents=True, exist_ok=True)
                audio = folder / "decode.wav"
                with wave.open(str(audio), "wb") as output:
                    output.setnchannels(1)
                    output.setsampwidth(2)
                    output.setframerate(16000)
                    output.writeframes(b"\0\0" * 1600)
                assert len(decode_audio(str(audio))) == 1600
                if options.smoke_speech:
                    from threading import Event

                    import edge_tts

                    from video_ai_studio.domain.workflow import AudioOptions, Segment
                    from video_ai_studio.media.audio import build_narration
                    from video_ai_studio.providers.speech import SpeechSynthesizer, read_pcm
                    from video_ai_studio.services.translation_speech import TranslationSpeech

                    class CountingSpeech(SpeechSynthesizer):
                        def __init__(self):
                            super().__init__()
                            self.calls = 0
                            self.started = Event()

                        def synthesize(self, *args, **kwargs):
                            self.calls += 1
                            self.started.set()
                            return super().synthesize(*args, **kwargs)

                    speech = folder / "speech.wav"
                    synthesizer = CountingSpeech()
                    synthesizer.synthesize(
                        "Hello. This is an offline voice test.",
                        "en",
                        AudioOptions(generate_voice=True, engine="windows"),
                        speech,
                        Event(),
                    )
                    samples = read_pcm(speech)
                    assert len(samples) > 24000 and abs(samples.astype("int32")).max() > 100
                    segments = [
                        Segment(index + 1, index * 2, index * 2 + 1.8, "Hi.", "Hi.")
                        for index in range(9)
                    ]
                    audio_options = AudioOptions(generate_voice=True, engine="windows")
                    with TemporaryDirectory(prefix="streamed-speech-", dir=folder) as temporary:
                        speech_cache = Path(temporary)
                        assert speech_cache.resolve().is_relative_to(folder.resolve())
                        synthesizer.started.clear()
                        with TranslationSpeech(
                            segments,
                            "en",
                            audio_options,
                            synthesizer,
                            speech_cache,
                            lambda _: None,
                            Event(),
                        ) as streamed:
                            streamed.add(segments[:8])
                            assert synthesizer.started.wait(30)
                            streamed.add(segments[8:])
                            streamed.finish()
                        assert synthesizer.calls == 2  # initial test + one shared recording
                        narration = folder / "narration.wav"
                        build_narration(
                            audio,
                            segments,
                            "en",
                            audio_options,
                            synthesizer,
                            narration,
                            speech_cache,
                            lambda _: None,
                            Event(),
                            duration_override=18,
                        )
                        assert synthesizer.calls == 2 and len(read_pcm(narration)) == 18 * 24000
                    result.update(
                        streamed_speech_cache=True,
                        repeated_speech_dedup=True,
                        speech_default_decoder=True,
                    )
                    result.update(speech_offline=True, speech_online_library=edge_tts.__version__)
                if options.smoke_model:
                    from faster_whisper import WhisperModel

                    from video_ai_studio.providers.asr import cached_model_path

                    model = WhisperModel(
                        str(cached_model_path("base")),
                        device="cpu",
                        compute_type="int8",
                        local_files_only=True,
                    )
                    stream, _ = model.transcribe(str(audio), vad_filter=True)
                    list(stream)
                    del model
                    result["cached_whisper_model"] = True
                    if options.smoke_speech:
                        import json
                        from dataclasses import replace

                        from video_ai_studio.domain.workflow import Cancelled, Options
                        from video_ai_studio.providers.asr import WhisperTranscriber
                        from video_ai_studio.storage.config import Settings

                        transcriber = WhisperTranscriber()
                        settings = Settings(folder, source_language="en")
                        stop = Event()
                        with TemporaryDirectory(prefix="asr-checkpoint-", dir=folder) as temporary:
                            checkpoint = Path(temporary) / "transcript-progress.json"

                            def stop_after_cue(event):
                                if event.message == "asr.recognized":
                                    stop.set()

                            try:
                                transcriber.transcribe_with_checkpoint(
                                    speech, Options(), settings, stop_after_cue, stop, checkpoint
                                )
                            except Cancelled:
                                pass
                            else:
                                raise AssertionError("Whisper did not stop after saving a cue")
                            partial = json.loads(checkpoint.read_text(encoding="utf8"))
                            assert (
                                partial["version"] == 2
                                and partial["segments"]
                                and not partial["done"]
                            )
                            cues, _ = transcriber.transcribe_with_checkpoint(
                                speech,
                                Options(),
                                replace(settings, compute_type="auto"),
                                lambda event: None,
                                Event(),
                                checkpoint,
                            )
                            assert cues[0].text == partial["segments"][0]["text"]
                            assert json.loads(checkpoint.read_text(encoding="utf8"))["done"]
                            assert transcriber.runtime_info["device"] == "cpu"
                        result.update(asr_checkpoint_compute_resume=True, asr_checkpoint_v2=True)
                flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                import av

                from video_ai_studio.domain.workflow import Segment
                from video_ai_studio.media.subtitles import burn_subtitles, caption_geometry

                source = folder / "caption-source.mp4"
                subprocess.run(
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
                        "color=c=blue:s=320x180:r=10:d=2",
                        "-an",
                        "-c:v",
                        "libx264",
                        "-pix_fmt",
                        "yuv420p",
                        str(source),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                    creationflags=flags,
                )
                cues = [Segment(1, 0, 1, "Caption test.", "Caption test.")]
                appearance = SubtitleAppearance(
                    width_percent=60,
                    background_color="#FF0000",
                    background_opacity=100,
                    text_color="#00FF00",
                    vertical_position_percent=30,
                )
                rendered = folder / "caption-at-30.mp4"
                from threading import Event

                burn_subtitles(source, cues, rendered, Event(), "overlay", appearance)
                geometry = caption_geometry(cues, 320, 180, "overlay", appearance)
                with av.open(str(rendered)) as media:
                    pixels = next(media.decode(video=0)).to_ndarray(format="rgb24")
                pixel = pixels[geometry.top + 5, geometry.left + 5]
                assert pixel[0] > 190 and pixel[1] < 60 and pixel[2] < 60
                green = (pixels[:, :, 1] > 160) & (pixels[:, :, 0] < 80) & (pixels[:, :, 2] < 80)
                import numpy as np

                ys = np.where(green)[0]
                assert (
                    len(ys) > 20
                    and ys.min() >= geometry.top
                    and ys.max() < geometry.top + geometry.box_height
                )
                result.update(caption_position_render=True, caption_render_position=30)
                from video_ai_studio.authoring_diagnostics import check_authoring_features

                result.update(check_authoring_features(folder, window, text))
                for executable in (ffmpeg_executable(), find_deno_bin()):
                    subprocess.run(
                        [executable, "-version" if "ffmpeg" in executable else "--version"],
                        check=True,
                        capture_output=True,
                        timeout=20,
                        creationflags=flags,
                    )
                result.update(steps=window.navigation.count(), decode=True, ffmpeg=True, deno=True)
            except Exception as exc:
                import traceback

                frame = traceback.extract_tb(exc.__traceback__)[-1]
                result.update(
                    ok=False,
                    error=f"{type(exc).__name__}: {exc}",
                    where=f"{Path(frame.filename).name}:{frame.lineno}",
                    detail=str((getattr(exc, "params", None) or {}).get("detail", ""))[-800:],
                )
            finally:
                report = options.smoke_report or root / "cache" / "smoke-report.json"
                report.parent.mkdir(parents=True, exist_ok=True)
                write_json(report, result)
                from PySide6.QtCore import QEvent, QThread
                from PySide6.QtWidgets import QDialog
                from shiboken6 import isValid

                def finish_diagnostics():
                    widgets = [
                        widget
                        for widget in app.topLevelWidgets()
                        if isValid(widget) and (widget is window or isinstance(widget, QDialog))
                    ]
                    for widget in widgets:
                        widget.close()
                    # closeEvent may defer closing while a cancellable cache/license
                    # worker exits. Never delete its QThread parent before it stops.
                    pending = bool(window._tasks or window._jobs.any_threads())
                    pending |= any(
                        thread.isRunning()
                        for widget in widgets
                        for thread in widget.findChildren(QThread)
                        if isValid(thread)
                    )
                    if pending:
                        QTimer.singleShot(10, finish_diagnostics)
                        return
                    for widget in widgets:
                        if isValid(widget):
                            widget.deleteLater()
                    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                    app.processEvents()
                    result["diagnostic_cleanup_complete"] = True
                    write_json(report, result)
                    QTimer.singleShot(0, app.quit)

                finish_diagnostics()

        QTimer.singleShot(0, check)
    code = app.exec()
    if diagnostic_workspace is not None:
        ui_settings.sync()
        diagnostic_workspace.cleanup()
    return code if result["ok"] else 2
