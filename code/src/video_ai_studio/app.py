"""Desktop bootstrap and an offline packaging smoke check."""

import argparse
import os
import subprocess
import sys
import wave
from pathlib import Path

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
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setWindowIcon(application_icon())
    app.setOrganizationName("VideoPhuDe")
    app.setFont(QFont("Segoe UI", 10))
    monitor = install_monitor(app)
    app.aboutToQuit.connect(monitor.close)
    root = project_root()
    language = QSettings("VideoPhuDe", SETTINGS_APPLICATION).value("ui/language", "vi")

    def text(key, **params):
        return translate(language, key).format(**params)

    try:
        licensing = application_manager(root)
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
        project_root=root, license_manager=licensing, ask_on_close=not options.smoke_test
    )
    window.show()
    result = {"ok": True}
    if options.smoke_test:

        def check():
            try:
                assert window.windowTitle() == APP_NAME
                assert not window.windowIcon().isNull() and not app.windowIcon().isNull()
                result.update(app_name=APP_NAME, app_icon=True)
                from video_ai_studio.providers.translation_catalog import CATALOG

                assert not window._background.source.isNull()
                assert window._jobs.max_active == 3 and len(CATALOG) == 3
                result.update(background_artwork=True, background_queue=True, model_catalog=True)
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

                    from video_ai_studio.domain.workflow import AudioOptions
                    from video_ai_studio.providers.speech import SpeechSynthesizer, read_pcm

                    speech = folder / "speech.wav"
                    SpeechSynthesizer().synthesize(
                        "Hello. This is an offline voice test.",
                        "en",
                        AudioOptions(generate_voice=True, engine="windows"),
                        speech,
                        Event(),
                    )
                    samples = read_pcm(speech)
                    assert len(samples) > 24000 and abs(samples.astype("int32")).max() > 100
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
                    result["cached_whisper_model"] = True
                flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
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
                result.update(ok=False, error=f"{type(exc).__name__}: {exc}")
            finally:
                report = options.smoke_report or root / "cache" / "smoke-report.json"
                report.parent.mkdir(parents=True, exist_ok=True)
                write_json(report, result)
                window.close()

        QTimer.singleShot(0, check)
    code = app.exec()
    return code if result["ok"] else 2
