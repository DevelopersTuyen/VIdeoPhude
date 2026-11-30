"""Planned translation models: check the local cache or download pinned files on request.

Files go to the shared Hugging Face cache, like Whisper. Nothing here loads a model or
translates text; using these models in the translation pipeline is roadmap item F19.
Each entry is pinned to a commit and lists exact files and sizes, so a moved branch or a
partial file is reported as "not downloaded" instead of being trusted.
"""

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy

# Headroom kept free on the cache drive after a download.
DISK_MARGIN = 200_000_000


@dataclass(frozen=True)
class CatalogModel:
    key: str
    name: str
    repo: str
    revision: str
    files: tuple[tuple[str, int], ...]
    license: str
    commercial: bool
    upstream: str
    runtime: str

    @property
    def size(self) -> int:
        return sum(size for _, size in self.files)


# Sizes and commits read from the Hugging Face API on 2026-11-30.
CATALOG = (
    CatalogModel(
        "hy_mt3_1_8b",
        "Hy-MT3 1.8B",
        "tencent/Hy-MT3-1.8B-GGUF",
        "02969629feae5b30a9c084179517a5de188f8862",
        (("Hy-MT3-1.8B-Q4_K_M.gguf", 1_348_432_160), ("LICENSE.txt", 9_673)),
        "Apache-2.0",
        True,
        "tencent/Hy-MT3-1.8B",
        "GGUF Q4_K_M (llama.cpp)",
    ),
    CatalogModel(
        "nllb_600m",
        "NLLB 600M",
        "JustFrederik/nllb-200-distilled-600M-ct2-int8",
        "302d78f00e6fdb50a1064059df7c392b735e9d05",
        (
            ("config.json", 159),
            ("model.bin", 622_595_991),
            ("sentencepiece.bpe.model", 4_852_054),
            ("shared_vocabulary.txt", 2_568_098),
            ("special_tokens_map.json", 3_548),
            ("tokenizer.json", 17_331_176),
            ("tokenizer_config.json", 564),
        ),
        "CC-BY-NC-4.0",
        False,
        "facebook/nllb-200-distilled-600M",
        "CTranslate2 int8",
    ),
    CatalogModel(
        "m2m100_418m",
        "M2M100 418M",
        "gn64/M2M100_418M_CTranslate2",
        "18e406c615ef2991fa74d53734bf66b0a6b10cb4",
        (
            ("config.json", 223),
            ("model.bin", 490_667_752),
            ("sentencepiece.bpe.model", 2_423_393),
            ("shared_vocabulary.json", 2_796_509),
        ),
        "MIT",
        True,
        "facebook/m2m100_418M",
        "CTranslate2 int8",
    ),
)
MODELS = {item.key: item for item in CATALOG}


def catalog_model(key: str) -> CatalogModel:
    try:
        return MODELS[key]
    except KeyError:
        raise WorkflowError("ai.invalid_model") from None


def cache_folder(cache_dir: str | Path | None = None) -> Path:
    if cache_dir is not None:
        return Path(cache_dir)
    from huggingface_hub import constants

    return Path(constants.HF_HUB_CACHE)


def gigabytes(size: int) -> str:
    return f"{size / 1_000_000_000:.2f}"


def _missing(item: CatalogModel, cache_dir: str | Path | None) -> list[str]:
    from huggingface_hub import try_to_load_from_cache

    missing = []
    for name, size in item.files:
        found = try_to_load_from_cache(item.repo, name, cache_dir=cache_dir, revision=item.revision)
        if not isinstance(found, str) or not os.path.isfile(found):
            missing.append(name)
        elif os.path.getsize(found) != size:
            missing.append(name)
    return missing


def _free_bytes(folder: Path) -> int | None:
    for path in (folder, *folder.parents):
        if path.exists():
            return shutil.disk_usage(path).free
    return None


def check_catalog_model(key: str, cache_dir: str | Path | None = None) -> dict:
    """Read only the local cache; never touches the network."""
    item = catalog_model(key)
    missing = _missing(item, cache_dir)
    return {"key": key, "model": item.name, "ready": not missing, "missing": missing}


def download_catalog_model(
    key: str, report, cancel: Event, cache_dir: str | Path | None = None
) -> dict:
    item = catalog_model(key)
    network_policy().require_internet()
    check_cancel(cancel)
    from huggingface_hub import hf_hub_download
    from tqdm.auto import tqdm

    missing = set(_missing(item, cache_dir))
    pending = [(name, size) for name, size in item.files if name in missing]
    need = sum(size for _, size in pending)
    free = _free_bytes(cache_folder(cache_dir))
    if free is not None and pending and free < need + DISK_MARGIN:
        raise WorkflowError(
            "ai.catalog_disk", model=item.name, need=gigabytes(need), free=gigabytes(free)
        )
    total = item.size
    done = total - need

    def emit(current: int) -> None:
        percent = min(99, int((done + current) * 100 / total)) if total else None
        report(
            {"key": "ai.catalog_downloading", "params": {"model": item.name}, "percent": percent}
        )

    class DownloadProgress(tqdm):
        def __init__(self, *args, **kwargs):
            self._seen = int(kwargs.get("initial") or 0)
            kwargs["disable"] = True
            super().__init__(*args, **kwargs)

        def update(self, n=1):
            # A disabled tqdm does not count, so track bytes here for the percentage.
            check_cancel(cancel)
            self._seen += int(n or 0)
            emit(self._seen)
            return super().update(n)

    try:
        with network_policy().operation(cancel):
            for name, size in pending:
                check_cancel(cancel)
                emit(0)
                hf_hub_download(
                    item.repo,
                    name,
                    revision=item.revision,
                    cache_dir=cache_dir,
                    tqdm_class=DownloadProgress,
                )
                done += size
        check_cancel(cancel)
        result = check_catalog_model(key, cache_dir)
        if not result["ready"]:
            raise WorkflowError("ai.not_installed", model=item.name)
        return result
    except WorkflowError:
        raise
    except Exception as exc:
        check_cancel(cancel)
        raise WorkflowError("ai.error", detail=str(exc)[:1200]) from exc
