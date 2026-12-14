"""Render the reported AI screen under different host palettes in isolated Qt processes."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


def probe(directory, host):
    def phase(name):
        (directory / "phase.txt").write_text(name, encoding="utf8")

    phase("starting")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import QEvent, QSettings, Qt
    from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
    from PySide6.QtWidgets import QApplication, QScrollArea, QStyleFactory, QTabWidget
    from test_workflow_ui import wait_for

    import video_ai_studio.ui.ai_settings as panel
    from video_ai_studio.branding import BACKGROUND_PATH
    from video_ai_studio.services.connectivity import network_policy
    from video_ai_studio.storage.config import Settings
    from video_ai_studio.ui.dialogs import SettingsDialog
    from video_ai_studio.ui.i18n import translate
    from video_ai_studio.ui.theme import dark_palette

    app = QApplication([])
    phase("application")
    if os.name == "nt":
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/segoeui.ttf"))
    app.setFont(QFont("Segoe UI", 10))
    styles = QStyleFactory.keys()
    app.setStyle("Windows" if host == "light" and "Windows" in styles else "Fusion")
    host_palette = QPalette()
    background, foreground = {
        "light": ("white", "black"),
        "dark": ("#121212", "white"),
        "contrast": ("yellow", "blue"),
    }[host]
    for role in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
        host_palette.setColor(role, QColor(background))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        host_palette.setColor(role, QColor(foreground))
    app.setPalette(host_palette)
    network_policy().set_mode("offline")
    # Keep measured RAM stable across isolated host-palette processes. Hardware itself
    # is verified separately; this probe compares rendering, including automatic advice.
    panel.hardware_info = lambda cancel: {
        "cpu_name": "Controlled CPU",
        "cpu_threads": 8,
        "ram_total": 32 * 1024**3,
        "ram_available": 16 * 1024**3,
        "adapters": ["Controlled GPU"],
        "nvidia_devices": [],
        "cuda_count": 0,
        "cuda_types": [],
        "cpu_types": ["int8", "float32"],
        "cuda_error": "",
    }
    settings = Settings(output_dir=directory / "output")
    dialog = SettingsDialog(directory, settings, lambda key, **p: translate("vi", key).format(**p))
    dialog.resize(820, 740)
    dialog.show()
    phase("dialog shown")
    wait_for(app, lambda: dialog.ai._hardware is not None and not dialog.ai.busy)
    phase("hardware idle")
    dialog.ai.progress.setRange(0, 100)
    dialog.ai.progress.setValue(65)
    dialog.ai.progress.show()
    dialog.ai.stop.show()
    dialog.ai.progress.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    dialog.ai.progress.setFocus()
    for _ in range(4):
        app.processEvents()
    assert not dialog._background.source.isNull() and BACKGROUND_PATH.is_file()
    # Qt wraps Fusion in a stylesheet style; compare actual rendering below.
    assert app.styleSheet()
    assert app.testAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    assert not dialog.ai.busy
    image = dialog.grab().toImage()
    assert image.pixelColor(3, 3).name() != "#0b111b"  # Original artwork is painted.
    before = directory / "ai-before.png"
    assert image.save(str(before))
    top_hash = hashlib.sha256(before.read_bytes()).hexdigest()
    # Reproduce the screenshot's lower section: Whisper, narration and progress.
    scroll = dialog.findChild(QScrollArea)
    scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
    app.processEvents()
    assert dialog.grab().save(str(before))
    # Emulate a later host notification after the application is already open.
    changed = QPalette()
    for role in QPalette.ColorRole:
        if role not in (QPalette.ColorRole.NoRole, QPalette.ColorRole.NColorRoles):
            changed.setColor(role, QColor("magenta"))
    app.setPalette(changed)
    for _ in range(6):
        app.processEvents()
    expected = dark_palette()
    for group in (
        QPalette.ColorGroup.Active,
        QPalette.ColorGroup.Inactive,
        QPalette.ColorGroup.Disabled,
    ):
        for role in (
            QPalette.ColorRole.Window,
            QPalette.ColorRole.Text,
            QPalette.ColorRole.Base,
            QPalette.ColorRole.Highlight,
        ):
            assert app.palette().color(group, role) == expected.color(group, role)
    assert not app._videoot_theme_guard.timer.isActive()
    after = directory / "ai-after.png"
    assert dialog.grab().save(str(after))
    assert before.read_bytes() == after.read_bytes()
    phase("palette checked")
    # Tabs and combo popup must also avoid the host's white/yellow surfaces.
    tabs = dialog.findChild(QTabWidget)
    assert tabs.tabBar().palette().color(QPalette.ColorRole.WindowText).lightness() > 170
    dialog.ai.whisper.showPopup()
    app.processEvents()
    view = dialog.ai.whisper.view()
    assert view.isVisible()
    assert view.palette().color(QPalette.ColorRole.Base).lightness() < 65
    assert view.palette().color(QPalette.ColorRole.Text).lightness() > 170
    assert view.grab().save(str(directory / "combo-popup.png"))
    dialog.ai.whisper.hidePopup()
    dialog.reject()
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    phase("dialog closed")
    from test_pipeline import StubDownloader, StubTranscriber, StubTranslator

    from video_ai_studio.services.pipeline import Pipeline
    from video_ai_studio.ui.main_window import MainWindow

    network_policy().set_mode("online")
    main = MainWindow(
        settings=QSettings(str(directory / "ui.ini"), QSettings.Format.IniFormat),
        pipeline=Pipeline(directory, StubDownloader(), StubTranscriber(), StubTranslator()),
    )
    main.resize(1240, 820)
    phase("main created")
    main.show()
    main.support_button.setFocus()
    app.processEvents()
    main_before = directory / "main-before.png"
    main_after = directory / "main-after.png"
    assert main.grab().save(str(main_before))
    assert main.grab().toImage().pixelColor(1225, 740).name() != "#0b111b"
    app.setPalette(host_palette)
    for _ in range(6):
        app.processEvents()
    assert main.grab().save(str(main_after))
    assert main_before.read_bytes() == main_after.read_bytes()
    main.close()
    wait_for(app, lambda: not main._tasks)
    main.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    phase("windows cleaned")
    (directory / "result.json").write_text(
        json.dumps(
            {
                "host": host,
                "image_sha256": hashlib.sha256(before.read_bytes()).hexdigest(),
                "top_sha256": top_hash,
                "main_sha256": hashlib.sha256(main_before.read_bytes()).hexdigest(),
            }
        ),
        encoding="utf8",
    )
    phase("completed")


def test_main_and_ai_screen_artwork_colors_and_runtime_palette_stay_fixed(tmp_path):
    hashes = []
    for host in ("light", "dark", "contrast"):
        directory = tmp_path / host
        directory.mkdir()
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-X",
                "faulthandler",
                str(Path(__file__).resolve()),
                "--probe",
                str(directory),
                host,
            ],
            capture_output=True,
            text=True,
            encoding="utf8",
            timeout=45,
        )
        phase = (
            (directory / "phase.txt").read_text(encoding="utf8")
            if (directory / "phase.txt").exists()
            else "before probe"
        )
        assert result.returncode == 0, phase + "\n" + result.stdout + result.stderr
        report = json.loads((directory / "result.json").read_text(encoding="utf8"))
        hashes.append(tuple(report[key] for key in ("image_sha256", "top_sha256", "main_sha256")))
    assert len(set(hashes)) == 1, "The same product screen must not change with the host theme"


@pytest.mark.parametrize("filename", ["bg.png", "support-qr.png", "logo.png"])
def test_original_artwork_is_bundled_and_copied_without_repainting(filename):
    project = Path(__file__).resolve().parents[2]
    original = project / ("qr.png" if filename == "support-qr.png" else filename)
    asset = project / "code/src/video_ai_studio/assets" / filename
    assert original.is_file() and asset.read_bytes() == original.read_bytes()
    spec = (project / "code/VideoAIStudio.spec").read_text(encoding="utf8")
    assert filename in spec


if __name__ == "__main__":
    assert sys.argv[1] == "--probe"
    probe(Path(sys.argv[2]), sys.argv[3])
