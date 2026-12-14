"""Contact entry points stay local and use the same original image before activation."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from test_pipeline import StubDownloader, StubTranscriber, StubTranslator
from test_workflow_ui import wait_for

from video_ai_studio import branding
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.pipeline import Pipeline
from video_ai_studio.ui import support_dialog
from video_ai_studio.ui.i18n import translate
from video_ai_studio.ui.main_window import MainWindow


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def artwork(tmp_path, monkeypatch):
    # Synthetic raster tests rendering only; it is deliberately not a contact QR.
    path = tmp_path / "contact.png"
    image = QImage(240, 320, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    for point, color in (((0, 0), "red"), ((239, 319), "blue")):
        image.setPixelColor(*point, QColor(color))
    assert image.save(str(path))
    monkeypatch.setattr(support_dialog, "support_qr_path", lambda: path)
    return path


def test_footer_support_offline_and_language_change_keep_image_and_status(app, artwork, tmp_path):
    pipeline = Pipeline(tmp_path, StubDownloader(), StubTranscriber(), StubTranslator())
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings=settings, pipeline=pipeline)
    network_policy().set_mode("offline")
    window._network_changed()
    window.show()
    app.processEvents()
    try:
        window.statusBar().showMessage("Existing task status")
        assert window.support_button.isEnabled() and window.support_button.isVisible()
        assert window.version_label.text() == "Phiên bản " + branding.application_version()
        assert window.support_button.geometry().bottom() > window.navigation.geometry().bottom()
        assert window.support_button.geometry().right() > window.width() // 2
        window.support_button.click()
        dialog = window._support_dialog
        app.processEvents()
        assert dialog.isVisible() and dialog.has_qr
        assert window.statusBar().currentMessage() == "Existing task status"
        pixmap = dialog.qr.pixmap().toImage()
        assert pixmap.width() * 320 == pixmap.height() * 240
        assert pixmap.pixelColor(0, 0) == QColor("red")
        assert pixmap.pixelColor(pixmap.width() - 1, pixmap.height() - 1) == QColor("blue")
        heading, qr, version = dialog.heading, dialog.qr, window.version_label
        window.language_selector.setCurrentIndex(window.language_selector.findData("en"))
        assert window._support_dialog is dialog and dialog.heading is heading and dialog.qr is qr
        assert window.version_label is version and version.text().startswith("Version ")
        assert dialog.heading.text() == window.support_button.text() == "Support"
        assert "Scan the QR code" in dialog.hint.text()
        assert not dialog.registration and not dialog.close_button.text().startswith("settings.")
        dialog.reject()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert window._support_dialog is None
        window.support_button.click()
        assert window._support_dialog is not None
        window._support_dialog.reject()
    finally:
        window.close()
        wait_for(app, lambda: not window._tasks)
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


@pytest.mark.parametrize("language", ["vi", "en"])
def test_missing_or_invalid_image_has_contact_and_close_without_fake_qr(
    app, tmp_path, monkeypatch, language
):
    path = tmp_path / "missing.png"
    monkeypatch.setattr(support_dialog, "support_qr_path", lambda: path)
    path.write_bytes(b"invalid image")
    dialog = support_dialog.SupportDialog(lambda key: translate(language, key), registration=True)
    dialog.show()
    app.processEvents()
    assert not dialog.has_qr and not dialog.qr.isVisible()
    assert dialog.missing.isVisible() and "035.303.1101" in dialog.contact.text()
    assert dialog.heading.text() == translate(language, "support.register")
    assert dialog.hint.text() == translate(language, "support.register_hint")
    dialog.close_button.click()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_local_artwork_override_is_never_used_by_frozen_product(tmp_path, monkeypatch):
    source = tmp_path / "code/src/video_ai_studio/branding.py"
    original = tmp_path / "qr.png"
    original.write_bytes(b"original contact artwork")
    monkeypatch.setattr(branding, "__file__", str(source))
    monkeypatch.setattr(branding.sys, "frozen", False, raising=False)
    assert branding.support_qr_path() == original
    monkeypatch.setattr(branding.sys, "frozen", True)
    assert branding.support_qr_path() == branding.SUPPORT_QR_PATH


def test_version_reads_current_source_and_bundled_distribution(tmp_path, monkeypatch):
    source = tmp_path / "code/src/video_ai_studio/branding.py"
    source.parent.mkdir(parents=True)
    project = tmp_path / "code/pyproject.toml"
    project.write_text('[project]\nversion = "0.4.4"\n', encoding="utf8")
    monkeypatch.setattr(branding, "__file__", str(source))
    monkeypatch.setattr(branding.sys, "frozen", False, raising=False)
    monkeypatch.setattr(branding, "version", lambda name: "0.1.0")
    assert branding.application_version() == "0.4.4"
    project.write_text('[project]\nversion = "0.5.0"\n', encoding="utf8")
    assert branding.application_version() == "0.5.0"
    monkeypatch.setattr(branding.sys, "frozen", True)
    assert branding.application_version() == "0.1.0"
    assert Path(branding.SUPPORT_QR_PATH).name == "support-qr.png"
