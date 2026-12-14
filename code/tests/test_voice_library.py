"""Named voice persistence, download integrity/cancellation and offline UI boundaries."""

import asyncio
import hashlib
import json
import stat
from dataclasses import asdict, replace
from threading import Event, get_ident
from zipfile import ZipFile, ZipInfo

import httpx
import pytest
from PySide6.QtWidgets import QApplication
from test_narration import FakeSpeech, tone
from test_workflow_ui import wait_for

from video_ai_studio.domain.image_video import ImageVideoProject, image_project
from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    SpeakerVoice,
    WorkflowError,
    audio_options,
)
from video_ai_studio.providers import piper_speech
from video_ai_studio.providers.piper_speech import PiperSpeech, download_asset, extract_runtime
from video_ai_studio.providers.speech import SpeechSynthesizer, write_pcm
from video_ai_studio.providers.voice_library import PIPER_MODELS, VoiceAsset, VoiceLibrary
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.ui.audio_dialog import AudioOptionsDialog
from video_ai_studio.ui.i18n import TRANSLATIONS, VOICE_LIBRARY_TEXT, translate
from video_ai_studio.ui.voice_library_dialog import VoiceLibraryDialog


def text(key, **params):
    return translate("vi", key).format(**params)


def test_pinned_model_and_named_choice_roundtrip():
    options = AudioOptions(
        engine="piper",
        generate_voice=True,
        voice_id="en_US-joe-medium",
        gender="male",
        speakers=(SpeakerVoice("a", "A", "male"), SpeakerVoice("b", "B", "female")),
    )
    options.validate()
    assert audio_options(json.loads(json.dumps(asdict(options)))) == options
    assert audio_options({"engine": "windows"}).voice_id == ""
    assert options.for_speaker("a").voice_id == options.voice_id
    assert options.for_speaker("b").voice_id == ""
    project = ImageVideoProject(audio=options)
    assert (
        image_project({"version": 1, "project": asdict(project)}).audio.voice_id == options.voice_id
    )
    for entry, assets in PIPER_MODELS.values():
        assert entry.id and len(assets) == 2
        assert entry.size == sum(asset.size for asset in assets)
        assert all(
            len(asset.sha256) == 64 and "/375a0fe641dea077c2a47b4e9a056d6da521eed3/" in asset.url
            for asset in assets
        )
    assert VOICE_LIBRARY_TEXT["vi"].keys() == VOICE_LIBRARY_TEXT["en"].keys()
    assert all(key in TRANSLATIONS["vi"] for key in VOICE_LIBRARY_TEXT["en"])


def test_named_selection_validates_language_and_missing_model_without_network(
    tmp_path, monkeypatch
):
    network_policy().set_mode("offline")
    speech = SpeechSynthesizer(tmp_path)
    options = AudioOptions(engine="edge", gender="female", voice_id="en-GB-SoniaNeural")
    assert speech.voice("en", options, Event()) == "en-GB-SoniaNeural"
    with pytest.raises(WorkflowError, match="voices.language_mismatch"):
        speech.voice("vi", options, Event())
    with pytest.raises(WorkflowError, match="voices.unknown"):
        speech.voice("en", replace(options, voice_id="../../bad"), Event())
    with pytest.raises(WorkflowError, match="voices.not_installed"):
        speech.voice("vi", AudioOptions(engine="piper", voice_id="vi_VN-vais1000-medium"), Event())
    speech._installed = [
        {"name": "Custom Voice", "language": "en", "gender": "male", "locale": "en-US"}
    ]
    assert (
        speech.voice(
            "en", AudioOptions(engine="windows", gender="male", voice_id="Custom Voice"), Event()
        )
        == "Custom Voice"
    )
    with pytest.raises(WorkflowError, match="voice.not_installed"):
        speech.voice(
            "en", AudioOptions(engine="windows", gender="male", voice_id="Unknown"), Event()
        )


def test_catalog_refresh_is_explicit_and_cached_entries_are_validated(tmp_path, monkeypatch):
    import edge_tts

    library = VoiceLibrary(tmp_path)
    calls = []

    async def voices():
        calls.append(True)
        return [
            {"ShortName": "en-GB-LibbyNeural", "Gender": "Female"},
            {"ShortName": "../../invalid", "Gender": "Female"},
            {"ShortName": "fr-FR-DeniseNeural", "Gender": "Female"},
        ]

    monkeypatch.setattr(edge_tts, "list_voices", voices)
    assert len(library.entries()) >= 28 and not calls
    assert library.refresh_edge(Event()) == 1 and calls == [True]
    network_policy().set_mode("offline")
    assert any(v.id == "en-GB-LibbyNeural" for v in VoiceLibrary(tmp_path).entries())
    with pytest.raises(WorkflowError, match="network.offline"):
        library.refresh_edge(Event())
    library.cache.write_text(
        json.dumps([None, [], {"id": "bad", "gender": "male"}]), encoding="utf8"
    )
    assert len(library.entries()) >= 28


def test_catalog_cancel_interrupts_outstanding_request(tmp_path, monkeypatch):
    import edge_tts

    cancel = Event()
    stopped = []

    async def pending():
        try:
            cancel.set()
            await asyncio.sleep(20)
        finally:
            stopped.append(True)

    monkeypatch.setattr(edge_tts, "list_voices", pending)
    with pytest.raises(Cancelled):
        VoiceLibrary(tmp_path).refresh_edge(cancel)
    assert stopped and not (tmp_path / "cache/voices/edge-catalog.json").exists()


def mock_download(monkeypatch, payload, status=200):
    client = httpx.Client
    calls = []

    def response(request):
        calls.append(str(request.url))
        return httpx.Response(status, content=payload)

    monkeypatch.setattr(
        piper_speech.httpx,
        "Client",
        lambda **kwargs: client(transport=httpx.MockTransport(response), **kwargs),
    )
    return calls


def test_download_checks_hash_and_size_then_reuses_completed_cache(tmp_path, monkeypatch):
    payload = b"checked model weights"
    calls = mock_download(monkeypatch, payload)
    asset = VoiceAsset(
        "model.onnx",
        "https://huggingface.co/fixture",
        hashlib.sha256(payload).hexdigest(),
        len(payload),
    )
    progress = []
    target = download_asset(asset, tmp_path, progress.append, Event())
    assert target.read_bytes() == payload and progress[-1] == len(payload)
    assert download_asset(asset, tmp_path, progress.append, Event()) == target and len(calls) == 1
    with pytest.raises(WorkflowError, match="voices.integrity"):
        download_asset(replace(asset, sha256="a" * 64), tmp_path, progress.append, Event())
    assert target.read_bytes() == payload and not list(tmp_path.glob("*.part"))
    with pytest.raises(WorkflowError, match="voices.integrity"):
        download_asset(replace(asset, sha256="b" * 64, size=1), tmp_path, progress.append, Event())


def test_download_cancel_and_offline_do_not_install_partial_voice(tmp_path, monkeypatch):
    payload = b"a" * 600_000
    calls = mock_download(monkeypatch, payload)
    asset = VoiceAsset(
        "model", "https://huggingface.co/fixture", hashlib.sha256(payload).hexdigest(), len(payload)
    )
    cancel = Event()
    with pytest.raises(Cancelled):
        download_asset(asset, tmp_path, lambda _: cancel.set(), cancel)
    assert not list(tmp_path.iterdir())
    network_policy().set_mode("offline")
    with pytest.raises(WorkflowError, match="network.offline"):
        download_asset(asset, tmp_path, lambda _: None, Event())
    assert len(calls) == 1
    with pytest.raises(WorkflowError, match="voices.download_consent"):
        PiperSpeech(tmp_path).install("vi_VN-vais1000-medium", lambda _: None, Event())


@pytest.mark.parametrize("name", ["../outside", "piper/../../outside", "/outside", "piper/C:bad"])
def test_runtime_rejects_unsafe_paths_before_extracting(tmp_path, name):
    archive = tmp_path / "bad.zip"
    with ZipFile(archive, "w") as bundle:
        bundle.writestr("piper/safe", b"first safe file")
        bundle.writestr(name, b"bad")
    destination = tmp_path / "unpacked"
    with pytest.raises(WorkflowError, match="voices.integrity"):
        extract_runtime(archive, destination, Event())
    assert not destination.exists()


def test_runtime_rejects_symlink_and_case_collisions(tmp_path):
    for variant in ("link", "duplicate"):
        archive = tmp_path / (variant + ".zip")
        with ZipFile(archive, "w") as bundle:
            bundle.writestr("piper/safe", b"a")
            if variant == "link":
                entry = ZipInfo("piper/link")
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                bundle.writestr(entry, "../escape")
            else:
                bundle.writestr("piper/SAFE", b"b")
        with pytest.raises(WorkflowError, match="voices.integrity"):
            extract_runtime(archive, tmp_path / variant, Event())


class LibrarySpeech(FakeSpeech):
    def __init__(self, root):
        super().__init__()
        self.piper = PiperSpeech(root)
        self._installed = None
        self.thread_ids = []
        self.requested_options = []

    def windows_voices(self, cancel):
        self.thread_ids.append(get_ident())
        return [{"name": "Test local", "language": "en", "gender": "male", "locale": "en-US"}]

    def synthesize(self, sample, language, options, output, cancel, report=None):
        self.thread_ids.append(get_ident())
        self.requested_options.append(options)
        options.validate()
        write_pcm(output, tone(0.3))


def library_dialog(tmp_path):
    app = QApplication.instance()
    speech = LibrarySpeech(tmp_path)
    dialog = VoiceLibraryDialog(tmp_path, text, speech, authorize=lambda: None)
    dialog.show()
    app.processEvents()
    return app, dialog, speech


def test_library_filters_offline_actions_retranslation_and_choice(tmp_path):
    app, dialog, speech = library_dialog(tmp_path)
    assert dialog.table.rowCount() == 28  # Edge pair + 25 VieNeu presets + Piper.
    assert not dialog.listen.isEnabled()  # Online preview needs explicit permission.
    assert not dialog.download.isEnabled()  # Edge is not downloadable.
    dialog.choice_language = "vi"
    dialog.language.setCurrentIndex(dialog.language.findData("en"))
    assert (
        not dialog.choose.isEnabled()
    )  # Can audition/download English, but not use it for a Vietnamese task.
    dialog._choose()
    assert dialog.chosen is None
    dialog.choice_language = None
    dialog.language.setCurrentIndex(dialog.language.findData("vi"))
    dialog.engine.setCurrentIndex(dialog.engine.findData("piper"))
    assert dialog.table.rowCount() == 1 and not dialog.choose.isEnabled()
    assert dialog.download.isEnabled() == piper_speech.supported_platform()
    network_policy().set_mode("offline")
    dialog._refresh()
    assert not dialog.download.isEnabled() and not dialog.refresh_online.isEnabled()
    assert dialog.refresh_windows.isEnabled()
    dialog.engine.setCurrentIndex(dialog.engine.findData("edge"))
    assert not dialog.choose.isEnabled() and not dialog.listen.isEnabled()
    dialog.text = lambda key, **params: translate("en", key).format(**params)
    selected = dialog._selected()
    dialog.retranslate()
    assert dialog.windowTitle() == "Voice library" and dialog._selected() == selected
    dialog.reject()


def test_windows_scan_and_preview_use_worker_and_preserve_named_choice(tmp_path):
    app, dialog, speech = library_dialog(tmp_path)
    main_thread = get_ident()
    dialog._scan_windows()
    wait_for(app, lambda: dialog._thread is None)
    assert speech.thread_ids and all(identifier != main_thread for identifier in speech.thread_ids)
    dialog.language.setCurrentIndex(dialog.language.findData("en"))
    dialog.engine.setCurrentIndex(dialog.engine.findData("windows"))
    assert dialog.table.rowCount() == 1
    network_policy().set_mode("offline")
    dialog._refresh()
    assert dialog.listen.isEnabled() and dialog.choose.isEnabled()
    dialog._listen()
    wait_for(app, lambda: dialog._thread is None)
    assert speech.requested_options[-1].voice_id == "Test local"
    assert speech.requested_options[-1].engine == "windows"
    assert all(identifier != main_thread for identifier in speech.thread_ids)
    dialog._choose()
    assert dialog.chosen.id == "Test local"
    assert dialog.result() == dialog.DialogCode.Accepted


def test_online_preview_does_not_send_text_without_consent(tmp_path):
    app, dialog, speech = library_dialog(tmp_path)
    dialog._listen()
    wait_for(app, lambda: dialog._thread is None)
    assert not speech.requested_options
    assert dialog.status.text() == text("voice.consent_required")
    assert not list((tmp_path / "cache/voice-preview").glob("*.wav"))
    dialog.reject()


def test_audio_dialog_retains_voice_and_resets_when_language_or_gender_changes(tmp_path):
    dialog = AudioOptionsDialog(
        tmp_path,
        AudioOptions(generate_voice=True, engine="piper", voice_id="vi_VN-vais1000-medium"),
        "vi",
        "Xin chào",
        text,
        SpeechSynthesizer(tmp_path),
    )
    dialog.authorize = lambda: None
    assert dialog._options().voice_id == "vi_VN-vais1000-medium"
    assert dialog.engine.currentData() == "piper"
    dialog._save()
    assert dialog.saved.voice_id == "vi_VN-vais1000-medium"
    dialog.gender.setCurrentIndex(dialog.gender.findData("male"))
    assert dialog._options().voice_id == ""
    dialog.reject()


def test_library_close_cancels_worker_before_releasing_dialog(tmp_path):
    app, dialog, speech = library_dialog(tmp_path)
    entered = Event()

    def pending(report, cancel):
        entered.set()
        cancel.wait(10)
        raise Cancelled()

    dialog._start("download", pending)
    wait_for(app, entered.is_set)
    dialog.reject()
    assert dialog._pending_close
    wait_for(app, lambda: dialog._thread is None)
    assert not dialog.isVisible()


def test_install_and_repair_preserve_existing_voices_and_reject_model_corruption(
    tmp_path, monkeypatch
):
    """Exercise atomic installation with tiny binary fixtures, not a real voice quality test."""
    import io

    archive = io.BytesIO()
    runtime_files = {
        "piper/piper.exe": b"runtime executable",
        "piper/espeak-ng.dll": b"espeak",
        "piper/piper_phonemize.dll": b"phonemizer",
        "piper/onnxruntime.dll": b"onnx",
        "piper/espeak-ng-data/en_dict": b"phonemes",
    }
    with ZipFile(archive, "w") as bundle:
        for name, data in runtime_files.items():
            bundle.writestr(name, data)
    runtime_data = archive.getvalue()
    model_data, config_data = b"pinned model", b'{"sample_rate":22050}'

    def asset(name, data):
        return VoiceAsset(
            name,
            "https://huggingface.co/fixture/" + name,
            hashlib.sha256(data).hexdigest(),
            len(data),
        )

    runtime = asset("runtime", runtime_data)
    models = dict(PIPER_MODELS)
    identifier = "en_US-joe-medium"
    models[identifier] = (
        models[identifier][0],
        (asset("voice.onnx", model_data), asset("voice.onnx.json", config_data)),
    )
    monkeypatch.setattr(piper_speech, "RUNTIME", runtime)
    monkeypatch.setattr(piper_speech, "PIPER_MODELS", models)
    monkeypatch.setattr(piper_speech, "supported_platform", lambda: True)
    client = httpx.Client
    contents = {"runtime": runtime_data, "voice.onnx": model_data, "voice.onnx.json": config_data}
    requests = []

    def response(request):
        requests.append(str(request.url))
        return httpx.Response(200, content=contents[request.url.path.rsplit("/", 1)[-1]])

    monkeypatch.setattr(
        piper_speech.httpx,
        "Client",
        lambda **kwargs: client(transport=httpx.MockTransport(response), **kwargs),
    )
    speech = PiperSpeech(tmp_path)
    events = []
    speech.install(identifier, events.append, Event(), accepted=True)
    assert speech.ready(identifier) and events[-1].percent == 100
    assert speech.verify(identifier, Event()) == speech.model_folder(identifier)
    speech.install(identifier, events.append, Event(), accepted=True)
    assert len(requests) == 3  # Already checked: no redundant download or replacement.
    model = speech.model_folder(identifier) / "voice.onnx"
    model.write_bytes(
        b"corrupt" + model_data[7:]
    )  # Same size: existence checks alone are insufficient.
    with pytest.raises(WorkflowError, match="voices.integrity"):
        speech.verify(identifier, Event())
    (speech.runtime / "piper/piper.exe").write_bytes(b"corrupt executable")
    speech.install(identifier, events.append, Event(), accepted=True)
    assert model.read_bytes() == model_data
    assert (speech.runtime / "piper/piper.exe").read_bytes() == runtime_files["piper/piper.exe"]
    speech.verify(identifier, Event())
    assert not list(speech.base.glob(".previous-*"))
