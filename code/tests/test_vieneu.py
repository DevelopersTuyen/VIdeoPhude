"""VieNeu shared bundle, named presets, isolated offline worker and UI integration."""

import json
from dataclasses import asdict
from queue import Queue
from threading import Event, get_ident
from zipfile import ZipFile

import pytest
from test_voice_library import LibrarySpeech, text
from test_workflow_ui import wait_for

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    Progress,
    WorkflowError,
    audio_options,
)
from video_ai_studio.providers import vieneu_speech as provider
from video_ai_studio.providers.speech import SpeechSynthesizer
from video_ai_studio.providers.vieneu_speech import VieNeuSpeech, _Session, unpack
from video_ai_studio.providers.voice_library import (
    VIENEU_MANIFEST,
    VIENEU_SIZE,
    VIENEU_VOICES,
    VoiceLibrary,
)
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.i18n import VIENEU_TEXT, translate
from video_ai_studio.ui.voice_library_dialog import VoiceLibraryDialog


def test_vieneu_roster_and_pinned_cpu_bundle():
    assert len(VIENEU_VOICES) == 25
    assert len({v.id for v in VIENEU_VOICES}) == 25
    assert {v.region for v in VIENEU_VOICES} == {"north", "central", "south"}
    assert {v.gender for v in VIENEU_VOICES} == {"female", "male"}
    assert any(v.name == "Adam bựa" and v.gender == "male" for v in VIENEU_VOICES)
    assert {v.character for v in VIENEU_VOICES} == {"natural", "news", "story"}
    assert {v.size for v in VIENEU_VOICES} == {VIENEU_SIZE}
    assert "torch" not in {w["package"] for w in VIENEU_MANIFEST["wheels"]}
    assert "gradio" not in {w["package"] for w in VIENEU_MANIFEST["wheels"]}
    for item in [VIENEU_MANIFEST["python"], *VIENEU_MANIFEST["wheels"], *VIENEU_MANIFEST["assets"]]:
        assert item["size"] > 0 and len(item["sha256"]) == 64
        assert item["url"].startswith("https://")
    assert VIENEU_TEXT["vi"].keys() == VIENEU_TEXT["en"].keys()


def test_named_preset_default_gender_roundtrip_and_language_guard(tmp_path, monkeypatch):
    speech = SpeechSynthesizer(tmp_path)
    checked = []
    monkeypatch.setattr(speech.vieneu, "verify", lambda cancel: checked.append(True))
    adam = next(v for v in VIENEU_VOICES if v.name == "Adam bựa")
    options = AudioOptions(generate_voice=True, engine="vieneu", voice_id=adam.id, gender="male")
    options.validate()
    assert audio_options(json.loads(json.dumps(asdict(options)))) == options
    assert speech.voice("vi", options, Event()) == adam.id
    for gender, name in (("male", "Hải Đăng"), ("female", "Trúc Ly")):
        identifier = speech.voice("vi", AudioOptions(engine="vieneu", gender=gender), Event())
        assert next(v.name for v in VIENEU_VOICES if v.id == identifier) == name
    with pytest.raises(WorkflowError, match="voices.language_mismatch"):
        speech.voice("en", options, Event())
    with pytest.raises(WorkflowError, match="voices.unknown"):
        speech.voice("vi", AudioOptions(engine="vieneu", voice_id="bad"), Event())
    assert len(checked) == 3


def test_no_automatic_model_download_and_online_gate(tmp_path, monkeypatch):
    model = VieNeuSpeech(tmp_path)
    calls = []
    monkeypatch.setattr(provider, "download_asset", lambda *a, **kw: calls.append(True))
    assert not model.ready()
    assert len([v for v in VoiceLibrary(tmp_path).entries() if v.engine == "vieneu"]) == 25
    with pytest.raises(WorkflowError, match="vieneu.not_installed"):
        model.verify(Event())
    identifier = VIENEU_VOICES[0].id
    with pytest.raises(WorkflowError, match="voices.download_consent"):
        model.install(identifier, lambda _: None, Event())
    monkeypatch.setattr(provider, "supported_platform", lambda: True)
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        model.install(identifier, lambda _: None, Event(), accepted=True)
    assert not calls


def test_reusable_worker_and_cancelled_request_is_discarded(tmp_path, monkeypatch):
    instances = []

    class Process:
        def poll(self):
            return None

    class Session:
        def __init__(self, root, log, cancel):
            self.process = Process()
            self.calls = []
            self.closed = False
            instances.append(self)

        def speak(self, name, text, output, cancel):
            self.calls.append(name)
            if cancel.is_set():
                output.write_bytes(b"partial")
                raise Cancelled()
            output.write_bytes(b"test PCM fixture")

        def close(self):
            self.closed = True

    model = VieNeuSpeech(tmp_path)
    monkeypatch.setattr(model, "verify", lambda cancel: None)
    monkeypatch.setattr(provider, "_Session", Session)
    for entry in VIENEU_VOICES[:2]:
        model.synthesize(entry.id, "Sample.", tmp_path / "sample.wav", Event())
    assert len(instances) == 1 and len(instances[0].calls) == 2
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        model.synthesize(VIENEU_VOICES[0].id, "Sample", tmp_path / "partial.wav", cancel)
    assert instances[0].closed and model._session is None
    assert not (tmp_path / "partial.wav").exists()
    model.synthesize(VIENEU_VOICES[0].id, "Sample", tmp_path / "sample.wav", Event())
    assert len(instances) == 2
    model.close()
    assert instances[1].closed


def test_protocol_errors_timeout_and_cancel_are_distinct():
    session = object.__new__(_Session)
    session.events = Queue()
    session.events.put({"type": "error", "detail": "Missing native library"})
    with pytest.raises(WorkflowError, match="vieneu.runtime_failed"):
        session.wait(Event(), 1)
    with pytest.raises(WorkflowError, match="vieneu.timeout"):
        session.wait(Event(), -1)
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        session.wait(cancel, 1)


@pytest.mark.parametrize(
    "name", ["../outside", "/outside", "runtime/C:bad", "runtime/../../escape"]
)
def test_runtime_zip_is_validated_before_writing(tmp_path, name):
    archive = tmp_path / "runtime.zip"
    with ZipFile(archive, "w") as bundle:
        bundle.writestr("good.txt", b"good")
        bundle.writestr(name, b"bad")
    with pytest.raises(WorkflowError, match="voices.integrity"):
        unpack(archive, tmp_path / "staging", Event())
    assert not (tmp_path / "staging").exists()


def test_manifest_verification_blocks_empty_or_changed_runtime(tmp_path):
    model = VieNeuSpeech(tmp_path)
    model.directory.mkdir(parents=True)
    (model.directory / "python").mkdir()
    (model.directory / "python/python.exe").write_bytes(b"fixture")
    model.marker.write_text(json.dumps({"manifest": "bad", "files": {}}), encoding="utf8")
    # Not enough model assets even if a marker exists.
    assert not model.ready()
    with pytest.raises(WorkflowError):
        model.verify(Event())


def test_library_shared_download_unlocks_every_preset_on_worker(qt_application, tmp_path):
    speech = LibrarySpeech(tmp_path)
    main_thread = get_ident()

    class Backend:
        installed = False

        def ready(self):
            return self.installed

        def install(self, identifier, report, cancel, *, accepted=False):
            assert accepted and get_ident() != main_thread
            self.identifier = identifier
            self.installed = True
            report(Progress("library", percent=100, message="vieneu.installed"))

    speech.vieneu = Backend()
    dialog = VoiceLibraryDialog(tmp_path, text, speech, authorize=lambda: None)
    dialog.engine.setCurrentIndex(dialog.engine.findData("vieneu"))
    assert dialog.table.rowCount() == 25 and not dialog.choose.isEnabled()
    assert dialog._selected().name == "Adam bựa"
    dialog._download()
    wait_for(qt_application, lambda: dialog._thread is None)
    assert speech.vieneu.identifier == VIENEU_VOICES[0].id
    assert dialog.choose.isEnabled()
    dialog.downloaded.setChecked(True)
    assert dialog.table.rowCount() == 25
    dialog.region.setCurrentIndex(dialog.region.findData("central"))
    assert {dialog.table.item(row, 0).data(256).name for row in range(dialog.table.rowCount())} == {
        "Ngọc Trân",
        "Quang Sơn",
    }
    dialog.gender.setCurrentIndex(dialog.gender.findData("female"))
    assert dialog.table.rowCount() == 1 and dialog._selected().name == "Ngọc Trân"
    identifier = dialog._selected().id
    dialog.text = lambda key, **params: translate("en", key).format(**params)
    dialog.retranslate()
    assert dialog._selected().id == identifier
    network_policy().set_mode("offline")
    dialog._refresh()
    assert dialog.choose.isEnabled() and dialog.listen.isEnabled()
    assert not dialog.download.isEnabled()
    dialog._choose()
    assert dialog.chosen.id == identifier
