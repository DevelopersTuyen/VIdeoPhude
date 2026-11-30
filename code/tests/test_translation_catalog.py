"""Planned translation models: pinned catalog, cache check, download guard and UI rows."""

import os
import re
from collections import namedtuple
from pathlib import Path
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import huggingface_hub
import pytest
from PySide6.QtWidgets import QApplication, QLineEdit
from test_workflow_ui import wait_for

import video_ai_studio.providers.translation_catalog as catalog
import video_ai_studio.ui.catalog_models as rows
from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers.translation_catalog import (
    CATALOG,
    MODELS,
    CatalogModel,
    check_catalog_model,
    download_catalog_model,
)
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.config import Settings
from video_ai_studio.ui.ai_settings import AISettingsPanel
from video_ai_studio.ui.i18n import TRANSLATIONS, translate

TINY = CatalogModel(
    "tiny_test",
    "Tiny Test",
    "example-org/tiny-ct2",
    "0123456789abcdef0123456789abcdef01234567",
    (("config.json", 10), ("model.bin", 3000)),
    "MIT",
    True,
    "example-org/tiny",
    "CTranslate2 int8",
)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def network():
    policy = network_policy()
    previous = (policy.mode, policy.authorize_online)
    policy.authorize_online = lambda: True
    policy.set_mode("online")
    yield policy
    policy.authorize_online = previous[1]
    policy.set_mode(previous[0])


@pytest.fixture
def tiny(monkeypatch):
    monkeypatch.setitem(MODELS, TINY.key, TINY)
    return TINY


def snapshot(cache: Path, item: CatalogModel) -> Path:
    org, name = item.repo.split("/")
    return cache / f"models--{org}--{name}" / "snapshots" / item.revision


def fake_hub(monkeypatch, cache: Path, calls: list):
    """Write files into the real cache layout and drive the given tqdm class in chunks."""

    def download(repo, filename, *, revision, cache_dir, tqdm_class):
        item = next(entry for entry in MODELS.values() if entry.repo == repo)
        size = dict(item.files)[filename]
        calls.append((repo, filename, revision, Path(cache_dir)))
        bar = tqdm_class(total=size, initial=0, unit="B")
        for _ in range(4):
            bar.update(size // 4)
        target = snapshot(Path(cache_dir), item) / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"x" * size)
        return str(target)

    monkeypatch.setattr(huggingface_hub, "hf_hub_download", download)


def test_catalog_is_pinned_and_licensed():
    assert [item.name for item in CATALOG] == ["Hy-MT3 1.8B", "NLLB 600M", "M2M100 418M"]
    for item in CATALOG:
        assert re.fullmatch(r"[0-9a-f]{40}", item.revision)
        assert item.files and all(size > 0 for _, size in item.files)
        assert len({name for name, _ in item.files}) == len(item.files)
    assert MODELS["hy_mt3_1_8b"].repo == "tencent/Hy-MT3-1.8B-GGUF"
    assert (MODELS["nllb_600m"].license, MODELS["nllb_600m"].commercial) == (
        "CC-BY-NC-4.0",
        False,
    )
    assert MODELS["m2m100_418m"].commercial and MODELS["hy_mt3_1_8b"].commercial
    with pytest.raises(WorkflowError) as error:
        check_catalog_model("unknown")
    assert error.value.key == "ai.invalid_model"


def test_catalog_text_exists_in_both_languages():
    keys = {key for key in TRANSLATIONS["vi"] if key.startswith("ai.catalog")}
    assert keys == {key for key in TRANSLATIONS["en"] if key.startswith("ai.catalog")}
    assert {f"ai.catalog.{item.key}" for item in CATALOG} <= keys


def test_check_reads_only_complete_pinned_files(tmp_path, tiny):
    assert check_catalog_model(tiny.key, tmp_path)["ready"] is False
    folder = snapshot(tmp_path, tiny)
    folder.mkdir(parents=True)
    (folder / "config.json").write_bytes(b"x" * 10)
    (folder / "model.bin").write_bytes(b"x" * 2999)  # truncated file is not trusted
    result = check_catalog_model(tiny.key, tmp_path)
    assert result == {
        "key": tiny.key,
        "model": "Tiny Test",
        "ready": False,
        "missing": ["model.bin"],
    }
    (folder / "model.bin").write_bytes(b"x" * 3000)
    assert check_catalog_model(tiny.key, tmp_path)["ready"] is True
    other = tmp_path / "models--example-org--tiny-ct2" / "snapshots" / ("f" * 40)
    other.mkdir(parents=True)
    assert check_catalog_model(tiny.key, tmp_path)["ready"] is True


def test_download_pins_revision_reports_progress_and_skips_cached(
    tmp_path, tiny, network, monkeypatch
):
    calls, reports = [], []
    fake_hub(monkeypatch, tmp_path, calls)
    folder = snapshot(tmp_path, tiny)
    folder.mkdir(parents=True)
    (folder / "config.json").write_bytes(b"x" * 10)
    result = download_catalog_model(tiny.key, reports.append, Event(), tmp_path)
    assert result["ready"] is True
    assert calls == [(tiny.repo, "model.bin", tiny.revision, tmp_path)]
    percents = [item["percent"] for item in reports]
    assert percents == sorted(percents) and percents[-1] == 99
    assert {item["key"] for item in reports} == {"ai.catalog_downloading"}
    assert reports[0]["params"] == {"model": "Tiny Test"}
    calls.clear()
    assert download_catalog_model(tiny.key, reports.append, Event(), tmp_path)["ready"]
    assert calls == []


def test_download_requires_internet_and_space_and_can_cancel(tmp_path, tiny, network, monkeypatch):
    calls = []
    fake_hub(monkeypatch, tmp_path, calls)
    network.set_mode("offline")
    with pytest.raises(WorkflowError) as error:
        download_catalog_model(tiny.key, lambda event: None, Event(), tmp_path)
    assert error.value.key == "network.offline" and calls == []
    network.set_mode("online")

    Usage = namedtuple("Usage", "total used free")
    with monkeypatch.context() as patch:
        patch.setattr(catalog.shutil, "disk_usage", lambda path: Usage(10, 10, 1000))
        with pytest.raises(WorkflowError) as error:
            download_catalog_model(tiny.key, lambda event: None, Event(), tmp_path)
    assert error.value.key == "ai.catalog_disk" and calls == []
    assert set(error.value.params) == {"model", "need", "free"}

    cancel = Event()

    def report(event):
        if event["percent"]:
            cancel.set()

    with pytest.raises(Cancelled):
        download_catalog_model(tiny.key, report, cancel, tmp_path)
    # config.json is too small to reach 1%; the cancel lands inside model.bin's transfer.
    assert [call[1] for call in calls] == ["config.json", "model.bin"]
    assert check_catalog_model(tiny.key, tmp_path)["missing"] == ["model.bin"]


def test_download_wraps_hub_errors(tmp_path, tiny, network, monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("connection reset")

    monkeypatch.setattr(huggingface_hub, "hf_hub_download", broken)
    with pytest.raises(WorkflowError) as error:
        download_catalog_model(tiny.key, lambda event: None, Event(), tmp_path)
    assert error.value.key == "ai.error" and "connection reset" in error.value.params["detail"]


@pytest.mark.parametrize("language", ["vi", "en"])
def test_rows_info_check_and_confirmed_download(app, tmp_path, network, monkeypatch, language):
    def text(key, **params):
        return translate(language, key).format(**params)

    checks, downloads, confirms = [], [], []
    monkeypatch.setattr(
        rows,
        "check_catalog_model",
        lambda key: checks.append(key) or {"key": key, "model": MODELS[key].name, "ready": False},
    )

    def fake_download(key, report, cancel):
        report(
            {"key": "ai.catalog_downloading", "params": {"model": MODELS[key].name}, "percent": 40}
        )
        downloads.append(key)
        return {"key": key, "model": MODELS[key].name, "ready": True}

    monkeypatch.setattr(rows, "download_catalog_model", fake_download)
    answer = [False]
    monkeypatch.setattr(
        rows, "confirm_download", lambda parent, title, body: confirms.append(body) or answer[0]
    )
    panel = AISettingsPanel(
        Settings(output_dir=tmp_path), QLineEdit("http://127.0.0.1:11434"), text
    )
    try:
        box = panel.catalog
        assert box.objectName() == "upcomingTranslationModels"
        assert len(box.actions) == 6 and len(box.info_buttons) == 3
        assert all(panel._actions[action] is button for action, button in box.actions.items())
        assert box.status_labels["nllb_600m"].text() == text("ai.upcoming_status")
        assert not panel._thread  # opening settings never checks or downloads

        info = box.show_info("nllb_600m")
        assert info.windowTitle() == text("ai.catalog_info_title", model="NLLB 600M")
        body = info.text()
        assert "JustFrederik/nllb-200-distilled-600M-ct2-int8" in body
        assert "CC-BY-NC-4.0" in body and text("ai.catalog_commercial_no") in body
        assert text("ai.catalog.nllb_600m") in body
        assert box.info_buttons["hy_mt3_1_8b"].toolTip() == text("ai.catalog.hy_mt3_1_8b")
        info.close()

        box.actions["catalog_check:m2m100_418m"].click()
        wait_for(app, lambda: not panel.busy)
        assert checks == ["m2m100_418m"]
        assert panel.status.text() == text("ai.catalog_missing", model="M2M100 418M")
        assert box.status_labels["m2m100_418m"].text() == text("ai.catalog_state_missing")

        box.actions["catalog_pull:hy_mt3_1_8b"].click()
        assert len(confirms) == 1 and "tencent/Hy-MT3-1.8B-GGUF" in confirms[0]
        assert not panel.busy and downloads == []
        answer[0] = True
        box.actions["catalog_pull:hy_mt3_1_8b"].click()
        wait_for(app, lambda: not panel.busy)
        assert downloads == ["hy_mt3_1_8b"] and panel.progress.value() == 40
        assert panel.status.text() == text("ai.catalog_ready", model="Hy-MT3 1.8B")
        assert box.status_labels["hy_mt3_1_8b"].text() == text("ai.catalog_state_ready")
    finally:
        panel.deleteLater()
        app.processEvents()


def test_offline_disables_downloads_but_keeps_check_and_info(app, tmp_path, network):
    def text(key, **params):
        return translate("vi", key).format(**params)

    network.set_mode("offline")
    panel = AISettingsPanel(
        Settings(output_dir=tmp_path), QLineEdit("http://127.0.0.1:11434"), text
    )
    try:
        for item in CATALOG:
            assert not panel._actions[f"catalog_pull:{item.key}"].isEnabled()
            assert panel._actions[f"catalog_check:{item.key}"].isEnabled()
            assert panel.catalog.info_buttons[item.key].isEnabled()
        panel._start("catalog_pull:nllb_600m")
        assert panel._thread is None and panel.status.text() == text("network.offline")
    finally:
        panel.deleteLater()
        app.processEvents()
