"""Pinned installer boundaries, explicit opt-in and owned subprocess cancellation."""

import json
import os
import sys
from dataclasses import replace
from pathlib import Path
from threading import Event, Timer
from zipfile import ZipFile, ZipInfo

import pytest
from PySide6.QtWidgets import QApplication
from test_image_video import Speech

from video_ai_studio.domain.creation import ChannelProfile, CreativeProject, CreativeScene
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import lumreels
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.creation import CreationService
from video_ai_studio.ui.creation_dialog import CreationDialog
from video_ai_studio.ui.i18n import MOTION_TEXT, translate


def test_runtime_activation_retries_transient_windows_lock_and_rejects_outside(
    tmp_path, monkeypatch
):
    source, target = tmp_path / "lum-stage", tmp_path / "lumreels-installed"
    source.mkdir()
    (source / "sentinel").write_text("valid")
    rename = Path.rename
    attempts = []

    def locked(path, destination):
        attempts.append(1)
        if len(attempts) < 3:
            raise PermissionError("transient scanner lock")
        return rename(path, destination)

    monkeypatch.setattr(Path, "rename", locked)
    lumreels._rename_runtime(source, target, Event())
    assert len(attempts) == 3 and (target / "sentinel").read_text() == "valid"
    with pytest.raises(WorkflowError, match="motion.integrity"):
        lumreels._rename_runtime(target, tmp_path.parent / "outside", Event())
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        lumreels._rename_runtime(target, source, cancel)


@pytest.mark.parametrize(
    "name",
    [
        "root/../../outside.txt",
        "/root/a.txt",
        "root/C:/bad",
        "root/a\\b.txt",
        "root/trailing./file",
    ],
)
def test_archives_reject_unsafe_windows_paths(tmp_path, name):
    archive = tmp_path / "bad.zip"
    with ZipFile(archive, "w") as zipfile:
        entry = ZipInfo("placeholder")
        entry.filename = entry.orig_filename = name
        zipfile.writestr(entry, "bad")
    with pytest.raises(WorkflowError, match="motion.integrity"):
        lumreels.unpack(archive, tmp_path / "safe", Event())
    assert not (tmp_path / "outside.txt").exists()


def test_safe_extract_links_and_cancel(tmp_path):
    archive = tmp_path / "safe.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("pinned/Thư mục/tệp.txt", "data")
    lumreels.unpack(archive, tmp_path / "safe", Event())
    assert (tmp_path / "safe/Thư mục/tệp.txt").read_text() == "data"
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        lumreels.unpack(archive, tmp_path / "canceled", cancel)
    with ZipFile(archive, "w") as z:
        info = ZipInfo("pinned/link")
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        z.writestr(info, "target")
    with pytest.raises(WorkflowError, match="motion.integrity"):
        lumreels.unpack(archive, tmp_path / "link", Event())


def test_environment_never_forwards_credentials_and_template_only_fixed_modes(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("OPENAI_API_KEY", "do-not-forward")
    monkeypatch.setenv("NODE_OPTIONS", "--require untrusted.js")
    monkeypatch.setenv("NPM_TOKEN", "no-token")
    env = lumreels.private_env(tmp_path)
    assert not {"OPENAI_API_KEY", "NODE_OPTIONS", "NPM_TOKEN"} & env.keys()
    assert env["NPM_CONFIG_USERCONFIG"].startswith(str(tmp_path))
    assert env["HYPERFRAMES_FFPROBE_PATH"].endswith("media\\bin\\ffprobe.exe")
    html = lumreels.scene_html(480, 854, 2, "slide")
    assert 'src="./frame.png"' in html and "https:" not in html
    with pytest.raises(WorkflowError):
        lumreels.scene_html(480, 854, 2, "<script>")
    assert MOTION_TEXT["vi"].keys() == MOTION_TEXT["en"].keys()


def test_installer_offline_does_not_start_download_or_subprocess(tmp_path, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Offline install must stop before downloading or running commands")

    monkeypatch.setattr(lumreels, "download_asset", unexpected)
    monkeypatch.setattr(lumreels, "run_owned", unexpected)
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        lumreels.LumReelsRuntime(tmp_path).install(lambda _: None, Event())


def test_runtime_requires_complete_marker_and_detects_modified_binary(tmp_path, monkeypatch):
    runtime = lumreels.LumReelsRuntime(tmp_path)
    runtime.directory.mkdir(parents=True)
    marker = runtime.directory / "installed.json"
    marker.write_text(json.dumps({"commit": lumreels.COMMIT, "files": {}}))
    assert not runtime.installed()
    files = {}
    for name in lumreels.CRITICAL_FILES:
        path = runtime.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("verified")
        files[name] = lumreels.file_digest(path)
    marker.write_text(json.dumps({"commit": lumreels.COMMIT, "files": files}))
    monkeypatch.setattr(lumreels, "browser_executable", lambda: "browser.exe")
    runtime.prepare(Event())
    (runtime.directory / "node/node.exe").write_text("changed")
    with pytest.raises(WorkflowError, match="motion.integrity"):
        runtime.prepare(Event())


def test_owned_process_cancel_and_timeout(tmp_path):
    cancel = Event()
    timer = Timer(0.4, cancel.set)
    timer.start()
    try:
        with pytest.raises(Cancelled):
            lumreels.run_owned(
                [sys.executable, "-c", "import time; time.sleep(20)"],
                tmp_path,
                os.environ.copy(),
                cancel,
            )
    finally:
        timer.cancel()
    with pytest.raises(WorkflowError, match="motion.timeout"):
        lumreels.run_owned(
            [sys.executable, "-c", "import time; time.sleep(20)"],
            tmp_path,
            os.environ.copy(),
            Event(),
            timeout=0.2,
        )


def test_motion_is_opt_in_and_missing_runtime_fails_before_speech(tmp_path, monkeypatch):
    project = CreativeProject(
        title="Example",
        scenes=(CreativeScene(title="Scene", narration="Hello"),),
        size=480,
        aspect="1:1",
    ).approve()

    def prepare(*_):
        raise WorkflowError("motion.not_installed")

    monkeypatch.setattr(lumreels.LumReelsRuntime, "prepare", prepare)
    service = CreationService(tmp_path, Speech(), lambda: None)
    static = service.render(project, lambda _: None, Event())
    assert static.export_path.is_file()
    motion = replace(project, profile=ChannelProfile(motion="slide"))
    assert motion.approved
    with pytest.raises(WorkflowError, match="motion.not_installed"):
        service.render(motion, lambda _: None, Event())


def test_ui_motion_language_switch_preserves_selection(tmp_path, qt_application):
    app = QApplication.instance()
    language = ["vi"]
    dialog = CreationDialog(
        tmp_path, Speech(), lambda k, **p: translate(language[0], k).format(**p)
    )
    while dialog.busy:
        app.processEvents()
    dialog.profile_box.setChecked(True)
    dialog.motion.setCurrentIndex(dialog.motion.findData("slide"))
    assert dialog.project.profile.motion == "slide"
    assert dialog.motion_install.isEnabled()
    widget = dialog.motion
    language[0] = "en"
    dialog.retranslate()
    assert dialog.motion is widget and dialog.motion.currentData() == "slide"
    network_policy().set_mode("offline")
    dialog.refresh()
    assert not dialog.motion_install.isEnabled()
    assert dialog.motion_check.isEnabled()
    dialog.reject()
