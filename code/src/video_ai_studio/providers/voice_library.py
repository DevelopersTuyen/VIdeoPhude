"""Named online voices and a pinned, downloadable offline voice catalogue."""

import asyncio
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Event

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy

PIPER_REVISION = "375a0fe641dea077c2a47b4e9a056d6da521eed3"
PIPER_SOURCE = "https://huggingface.co/rhasspy/piper-voices"
EDGE_SOURCE = "https://github.com/rany2/edge-tts"
SUPPORTED_LANGUAGES = ("vi", "en", "zh", "ja", "ko")


@dataclass(frozen=True)
class VoiceEntry:
    id: str
    name: str
    engine: str
    language: str
    locale: str
    gender: str
    license: str
    source: str
    size: int = 0
    region: str = ""
    character: str = ""


@dataclass(frozen=True)
class VoiceAsset:
    filename: str
    url: str
    sha256: str
    size: int


VIENEU_MANIFEST_PATH = Path(__file__).parents[1] / "assets" / "vieneu-runtime.json"
VIENEU_MANIFEST = json.loads(VIENEU_MANIFEST_PATH.read_text(encoding="utf8"))
VIENEU_SIZE = sum(
    item["size"]
    for item in [VIENEU_MANIFEST["python"], *VIENEU_MANIFEST["wheels"], *VIENEU_MANIFEST["assets"]]
)
VIENEU_VOICES = tuple(
    VoiceEntry(
        v["id"],
        v["name"],
        "vieneu",
        "vi",
        "vi-VN",
        v["gender"],
        "Apache-2.0",
        "https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo",
        VIENEU_SIZE,
        v["region"],
        v["character"],
    )
    for v in VIENEU_MANIFEST["voices"]
)


def _piper(
    identifier, name, language, gender, license_name, model_hash, size, config_hash, config_size
):
    locale, speaker, quality = identifier.split("-")
    path = f"{language}/{locale}/{speaker}/{quality}"
    base = f"{PIPER_SOURCE}/resolve/{PIPER_REVISION}/{path}/{identifier}.onnx"
    entry = VoiceEntry(
        identifier,
        name,
        "piper",
        language,
        locale.replace("_", "-"),
        gender,
        license_name,
        f"{PIPER_SOURCE}/blob/{PIPER_REVISION}/{path}/MODEL_CARD",
        size + config_size,
    )
    return entry, (
        VoiceAsset("voice.onnx", base, model_hash, size),
        VoiceAsset("voice.onnx.json", base + ".json", config_hash, config_size),
    )


# Original v1.0.0 weights match the standalone 2023 runtime. Do not follow main:
# some current voices require Piper >=1.5 and are incompatible with that runtime.
PIPER_MODELS = dict(
    (entry.id, (entry, assets))
    for entry, assets in (
        _piper(
            "vi_VN-vais1000-medium",
            "VAIS1000",
            "vi",
            "",
            "CC BY 4.0 (dataset)",
            "ec7c89e2c85f4d1edc24b6120c18aaf1bda614f06b511567eb9c7c0de15e2dab",
            63201294,
            "fafb9da1354ed4b77c31af228ed41fb41cd825c14cffa105454b25e6ae751ee0",
            4860,
        ),
        _piper(
            "en_US-ljspeech-medium",
            "LJ Speech",
            "en",
            "female",
            "Public domain (dataset)",
            "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
            63531379,
            "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
            4972,
        ),
        _piper(
            "en_US-joe-medium",
            "Joe",
            "en",
            "male",
            "CC0 (dataset)",
            "58afce0321b8d9c46d7cdf9c16500cc55a793b4220212dba6b70fb788b3baf06",
            63201294,
            "3d6d5410b3795cb1950595247ef8f06190719e6fdbfa3a2356d8ec368e1aad33",
            4794,
        ),
        _piper(
            "en_US-john-medium",
            "John",
            "en",
            "male",
            "Public domain (dataset)",
            "789c6c875726e627ddee93d51d8727859abe9c091c3d141591f4b83c2072e988",
            63531379,
            "af60f177b6b550f3d7a302720c0fb89e7f94a82b5dca464775ef63b1c69ba09a",
            4965,
        ),
    )
)


def edge_entry(identifier, gender):
    if (
        not isinstance(identifier, str)
        or not re.fullmatch(r"[a-z]{2,3}-[A-Z]{2}-[A-Za-z0-9]+Neural", identifier)
        or gender not in {"female", "male"}
    ):
        raise ValueError("Invalid Edge voice")
    language, country, name = identifier.split("-")
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError("Unsupported voice language")
    return VoiceEntry(
        identifier,
        name.removesuffix("Neural"),
        "edge",
        language,
        f"{language}-{country}",
        gender,
        "Microsoft online service",
        EDGE_SOURCE,
    )


DEFAULT_EDGE = tuple(
    edge_entry(identifier, gender)
    for identifier, gender in (
        ("vi-VN-HoaiMyNeural", "female"),
        ("vi-VN-NamMinhNeural", "male"),
        ("en-US-JennyNeural", "female"),
        ("en-US-GuyNeural", "male"),
        ("en-US-AriaNeural", "female"),
        ("en-US-AnaNeural", "female"),
        ("en-US-AndrewNeural", "male"),
        ("en-US-EmmaNeural", "female"),
        ("en-GB-SoniaNeural", "female"),
        ("en-GB-RyanNeural", "male"),
        ("en-AU-NatashaNeural", "female"),
        ("en-AU-WilliamNeural", "male"),
        ("zh-CN-XiaoxiaoNeural", "female"),
        ("zh-CN-YunxiNeural", "male"),
        ("zh-CN-XiaoyiNeural", "female"),
        ("zh-CN-YunjianNeural", "male"),
        ("zh-HK-HiuMaanNeural", "female"),
        ("zh-HK-WanLungNeural", "male"),
        ("zh-TW-HsiaoChenNeural", "female"),
        ("zh-TW-YunJheNeural", "male"),
        ("ja-JP-NanamiNeural", "female"),
        ("ja-JP-KeitaNeural", "male"),
        ("ko-KR-SunHiNeural", "female"),
        ("ko-KR-InJoonNeural", "male"),
    )
)


def voice_display_name(identifier):
    entry = next((v for v in VIENEU_VOICES if v.id == identifier), None)
    if entry:
        return entry.name
    if identifier in PIPER_MODELS:
        return PIPER_MODELS[identifier][0].name
    return identifier


class VoiceLibrary:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.cache = self.root / "cache" / "voices" / "edge-catalog.json"

    def entries(self, windows=()):
        edge = {entry.id: entry for entry in DEFAULT_EDGE}
        try:
            if self.cache.stat().st_size <= 1_000_000:
                rows = json.loads(self.cache.read_text(encoding="utf8"))
                if isinstance(rows, list) and len(rows) <= 2000:
                    cached = {}
                    for row in rows:
                        try:
                            entry = edge_entry(row["id"], row["gender"])
                            cached[entry.id] = entry
                        except (KeyError, TypeError, ValueError):
                            continue
                    if cached:
                        edge = cached
        except (OSError, ValueError):
            pass
        installed = [
            VoiceEntry(
                row["name"],
                row["name"],
                "windows",
                row["language"],
                row["locale"],
                row["gender"],
                "Installed Windows voice",
                "https://support.microsoft.com/windows",
            )
            for row in windows
            if row.get("gender") in {"male", "female"}
        ]
        return (
            list(edge.values())
            + list(VIENEU_VOICES)
            + [model[0] for model in PIPER_MODELS.values()]
            + installed
        )

    def refresh_edge(self, cancel: Event):
        import edge_tts

        async def fetch():
            pending = asyncio.create_task(edge_tts.list_voices())
            try:
                for _ in range(300):
                    check_cancel(cancel)
                    network_policy().require_internet()
                    done, _ = await asyncio.wait({pending}, timeout=0.1)
                    if done:
                        return pending.result()
                raise WorkflowError("voices.catalog_failed")
            finally:
                if not pending.done():
                    pending.cancel()
                await asyncio.gather(pending, return_exceptions=True)

        with network_policy().operation(cancel):
            try:
                rows = asyncio.run(fetch())
                entries = []
                for row in rows[:2000]:
                    try:
                        entries.append(edge_entry(row["ShortName"], row["Gender"].lower()))
                    except (KeyError, ValueError, TypeError):
                        continue
                if not entries:
                    raise WorkflowError("voices.catalog_failed")
                check_cancel(cancel)
                self.cache.parent.mkdir(parents=True, exist_ok=True)
                temporary = self.cache.with_suffix(".tmp")
                temporary.write_text(json.dumps([asdict(v) for v in entries]), encoding="utf8")
                temporary.replace(self.cache)
                return len(entries)
            except WorkflowError:
                raise
            except Exception as error:
                check_cancel(cancel)
                raise WorkflowError("voices.catalog_failed") from error
