"""Result page says when the video on screen lacks the narration that is selected."""

import os
from dataclasses import replace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import AudioOptions, JobResult, Options, VideoInfo
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.main_window import MainWindow


def test_summary_warns_until_exported_video_has_narration(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    window = MainWindow(settings, pipeline=pipeline)
    try:
        video = tmp_path / "video.mp4"
        video.write_bytes(b"mp4")
        # Old revision without narration is kept after a narrated export stopped.
        window._result = JobResult(VideoInfo("u", "Video"), Options(), tmp_path, video)
        window._audio_options = AudioOptions(generate_voice=True, allow_online=True)
        window._refresh_audio_summary()
        note = translate("vi", "voice.not_in_video")
        assert note in window.audio_summary_result.text()
        assert note not in window.audio_summary_options.text()

        narration = tmp_path / "narration.wav"
        narration.write_bytes(b"RIFF")
        window._result = replace(window._result, narration_path=narration)
        window._refresh_audio_summary()
        assert note not in window.audio_summary_result.text()

        window._result = replace(window._result, narration_path=None)
        window._audio_options = AudioOptions()
        window._refresh_audio_summary()
        assert note not in window.audio_summary_result.text()

        window._audio_options = AudioOptions(generate_voice=True, allow_online=True)
        window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
        assert translate("en", "voice.not_in_video") in window.audio_summary_result.text()
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
