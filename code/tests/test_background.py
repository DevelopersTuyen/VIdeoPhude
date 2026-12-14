"""Main window background artwork: packaged asset, cover painting and readable popups."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QWidget
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio.branding import BACKGROUND_PATH
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui.background import FALLBACK, CoverBackground
from video_ai_studio.ui.main_window import MainWindow

PROJECT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


class Canvas(QWidget):
    def __init__(self, background):
        super().__init__()
        self.background = background

    def paintEvent(self, event):
        self.background.paint(self)


def test_background_asset_is_packaged_and_matches_source():
    assert BACKGROUND_PATH.is_file() and not QImage(str(BACKGROUND_PATH)).isNull()
    source = PROJECT.parent / "bg.png"
    if source.is_file():
        assert source.read_bytes() == BACKGROUND_PATH.read_bytes()
    spec = (PROJECT / "VideoAIStudio.spec").read_text(encoding="utf-8")
    assert "src/video_ai_studio/assets/bg.png" in spec


@pytest.mark.parametrize("size", [(1500, 860), (960, 700), (400, 1200)])
def test_cover_fills_any_window_shape_and_caches_scale(app, size):
    background = CoverBackground(BACKGROUND_PATH)
    canvas = Canvas(background)
    canvas.resize(*size)
    image = canvas.grab().toImage()
    assert (image.width(), image.height()) == size
    corners = [(0, 0), (size[0] - 1, 0), (0, size[1] - 1), (size[0] - 1, size[1] - 1)]
    assert all(image.pixelColor(x, y).alpha() == 255 for x, y in corners)
    assert background._size.width() == size[0] and background._size.height() == size[1]
    scaled = background._scaled
    assert scaled.width() >= size[0] and scaled.height() >= size[1]
    canvas.grab()
    assert background._scaled.cacheKey() == scaled.cacheKey()  # same size, no rescale
    canvas.deleteLater()


def test_missing_image_falls_back_to_dark_fill(app, tmp_path):
    canvas = Canvas(CoverBackground(tmp_path / "missing.png"))
    canvas.resize(200, 100)
    color = canvas.grab().toImage().pixelColor(100, 50)
    assert color.name() == QColor(FALLBACK).name()
    canvas.deleteLater()


def test_main_window_shows_artwork_and_keeps_popups_solid(app, tmp_path):
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    window = MainWindow(settings, pipeline=pipeline)
    try:
        window.resize(1500, 860)
        image = window.grab().toImage()
        # Artwork, not the flat fallback colour, sits behind the status bar corner.
        corner = image.pixelColor(image.width() - 5, image.height() - 5)
        assert corner.name() != QColor(FALLBACK).name()
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        dialog = QDialog(window)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Readable popup", dialog))
        dialog.resize(300, 150)
        popup = dialog.grab().toImage()
        assert popup.pixelColor(3, 3).name() == "#0b111b"
        dialog.deleteLater()
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
