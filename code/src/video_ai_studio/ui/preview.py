"""Video preview with editable subtitle cues, independent of embedded track rendering."""

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from video_ai_studio.domain.workflow import Segment
from video_ai_studio.ui.i18n import translate


class VideoPreview(QWidget):
    position_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.language = "vi"
        self._source: Path | None = None
        self._loaded = False
        self._segments: list[Segment] = []
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.7)
        self.player.setAudioOutput(self.audio)
        self.video = QVideoWidget()
        self.video.setMinimumSize(240, 140)
        self.video.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.player.setVideoOutput(self.video)
        self.caption = QLabel()
        self.caption.setTextFormat(Qt.TextFormat.PlainText)
        self.caption.setWordWrap(True)
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caption.setMinimumHeight(48)
        self.caption.setStyleSheet(
            "background: #050b13; color: white; font-size: 16px; padding: 8px;"
        )
        self.audio_hint = QLabel()
        self.audio_hint.setWordWrap(True)
        self.audio_hint.hide()
        self.play_button = QPushButton()
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.clock = QLabel("00:00 / 00:00")
        self.subtitles = QCheckBox()
        self.subtitles.setChecked(True)
        self.error = QLabel()
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #fca5a5;")
        self.error.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.video, 1)
        layout.addWidget(self.caption)
        layout.addWidget(self.audio_hint)
        controls = QHBoxLayout()
        controls.addWidget(self.play_button)
        controls.addWidget(self.seek, 1)
        controls.addWidget(self.clock)
        controls.addWidget(self.subtitles)
        layout.addLayout(controls)
        layout.addWidget(self.error)
        self.play_button.clicked.connect(self.toggle_play)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.player.durationChanged.connect(lambda duration: self.seek.setRange(0, duration))
        self.player.positionChanged.connect(self._position)
        self.player.playbackStateChanged.connect(self._playback_state)
        self.player.errorOccurred.connect(self._error)
        self.subtitles.toggled.connect(lambda _: self._position(self.player.position()))
        self.retranslate("vi")

    def set_source(
        self,
        path: Path,
        segments: list[Segment],
        exported_audio: bool = False,
        burned_subtitles: bool = False,
        exported_video: bool = False,
    ) -> None:
        self.audio_hint.setText(translate(self.language, "preview.export_hint"))
        self.audio_hint.setVisible(exported_audio or exported_video)
        self.caption.setVisible(not burned_subtitles)
        self.subtitles.setVisible(not burned_subtitles)
        self._segments = sorted(segments, key=lambda cue: cue.start)
        if path != self._source:
            self.player.stop()
            self.player.setSource(QUrl())
            self.error.hide()
            self._source = path
            self._loaded = False
        self._position(self.player.position())

    def set_segments(self, segments: list[Segment]) -> None:
        self._segments = sorted(segments, key=lambda cue: cue.start)
        self._position(self.player.position())

    def seek_to(self, seconds: float) -> None:
        self._load()
        self.player.setPosition(max(0, round(seconds * 1000)))

    def _load(self) -> None:
        if self._source and not self._loaded:
            self.player.setSource(QUrl.fromLocalFile(str(self._source)))
            self._loaded = True

    def toggle_play(self) -> None:
        self._load()
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _playback_state(self, *args) -> None:
        key = (
            "preview.pause"
            if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
            else "preview.play"
        )
        self.play_button.setText(translate(self.language, key))

    def _position(self, position: int) -> None:
        if not self.seek.isSliderDown():
            self.seek.setValue(position)

        def clock(value):
            seconds = max(0, value // 1000)
            return f"{seconds // 60:02d}:{seconds % 60:02d}"

        self.clock.setText(f"{clock(position)} / {clock(self.player.duration())}")
        current = position / 1000
        text = "\n".join(cue.text for cue in self._segments if cue.start <= current < cue.end)
        self.caption.setText(text if self.subtitles.isChecked() else "")
        self.position_changed.emit(position)

    def _error(self, *args) -> None:
        self.error.setText(
            translate(self.language, "preview.error").format(detail=self.player.errorString())
        )
        self.error.show()

    def retranslate(self, language: str) -> None:
        self.language = language
        self._playback_state()
        self.subtitles.setText(translate(language, "preview.subtitles"))
        self.audio_hint.setText(translate(language, "preview.export_hint"))
        if self.error.isVisible():
            self._error()

    def shutdown(self) -> None:
        self.player.stop()
        self.player.setSource(QUrl())
        self._source = None
        self._loaded = False
