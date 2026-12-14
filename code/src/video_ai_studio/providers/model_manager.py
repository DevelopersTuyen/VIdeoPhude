"""Explicit, cancellable local AI management; downloads require a UI action."""

import asyncio
import json
import re
from pathlib import Path
from threading import Event

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.providers.ollama import cuda_toolchain_error, local_models
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.config import Settings, parse_settings


def model_name(value: str) -> str:
    value = value.strip()
    if (
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,199}", value)
        or "cloud" in value.lower()
        or "embed" in value.lower()
        or "://" in value
        or ".." in value
    ):
        raise WorkflowError("ai.invalid_model")
    return value


def _error(response) -> None:
    if response.is_error:
        try:
            detail = response.json().get("error", response.text)
        except (ValueError, AttributeError):
            detail = response.text
        toolchain = cuda_toolchain_error(str(detail))
        if toolchain:
            raise toolchain
        raise WorkflowError("ai.error", detail=str(detail)[:1200])


async def _ollama_request(settings, action, name, report, cancel):
    import httpx

    network_policy().require_url(settings.ollama_url)

    async with httpx.AsyncClient(timeout=httpx.Timeout(1200, connect=5), trust_env=False) as client:

        async def request():
            if action == "check":
                tags = await client.get(f"{settings.ollama_url}/api/tags")
                _error(tags)
                running = await client.get(f"{settings.ollama_url}/api/ps")
                _error(running)
                installed = [
                    item["name"]
                    for item in tags.json()["models"]
                    if "embed" not in item["name"].lower()
                    and "cloud" not in item["name"].lower()
                    and not item.get("remote_host")
                ]
                result = {
                    "installed": installed,
                    "running": [item["name"] for item in running.json()["models"]],
                    "running_devices": [
                        {"name": item["name"], "size_vram": item.get("size_vram")}
                        for item in running.json()["models"]
                    ],
                }
                # Optional metadata: older/unreachable version endpoints must not
                # break model inventory. This GET neither starts nor loads a model.
                try:
                    version = await client.get(f"{settings.ollama_url}/api/version", timeout=2)
                    value = version.json().get("version") if version.is_success else None
                    if (
                        isinstance(value, str)
                        and len(value) <= 64
                        and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+[A-Za-z0-9.+_-]{0,48}", value)
                    ):
                        result["ollama_version"] = value
                except (httpx.HTTPError, ValueError, AttributeError):
                    pass
                return result
            if action == "load":
                response = await client.post(
                    f"{settings.ollama_url}/api/generate",
                    json={
                        "model": name,
                        "stream": False,
                        "keep_alive": "10m",
                        "options": {"num_ctx": 4096},
                    },
                )
                _error(response)
                if response.json().get("error"):
                    raise WorkflowError("ai.error", detail=str(response.json()["error"]))
                return {"model": name}
            async with client.stream(
                "POST", f"{settings.ollama_url}/api/pull", json={"model": name, "stream": True}
            ) as response:
                if response.is_error:
                    await response.aread()
                    _error(response)
                success = False
                async for line in response.aiter_lines():
                    check_cancel(cancel)
                    if not line:
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise WorkflowError("ai.error", detail=str(data["error"])[:1200])
                    total, completed = data.get("total", 0), data.get("completed", 0)
                    report(
                        {
                            "key": "ai.downloading",
                            "params": {"model": name},
                            "percent": min(100, int(completed * 100 / total)) if total else None,
                        }
                    )
                    success = data.get("status") == "success"
                if not success:
                    raise WorkflowError("ai.error", detail="Incomplete download response")
            return {"model": name}

        task = asyncio.create_task(request())
        try:
            while not task.done():
                check_cancel(cancel)
                await asyncio.sleep(0.1)
            check_cancel(cancel)
            return await task
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def manage_ollama(settings: Settings, action: str, name: str, report, cancel: Event) -> dict:
    network_policy().require_url(settings.ollama_url)
    if action == "pull":
        network_policy().require_internet()
    # Validate again at the provider boundary, including callers outside the UI.
    parse_settings(Path.cwd(), {"ollama_url": settings.ollama_url})
    if action not in {"check", "service", "load", "pull"}:
        raise ValueError(action)
    check_cancel(cancel)
    if action == "service":
        return {"installed": local_models(settings, cancel, start=True)}
    if action in {"load", "pull"}:
        name = model_name(name)
        installed = local_models(settings, cancel, start=True)
        aliases = {item.removesuffix(":latest") for item in installed}
        if (
            action == "load"
            and name not in installed
            and name.removesuffix(":latest") not in aliases
        ):
            raise WorkflowError("ai.not_installed", model=name)
    try:
        with network_policy().operation(cancel, None if action == "pull" else settings.ollama_url):
            return asyncio.run(_ollama_request(settings, action, name, report, cancel))
    except WorkflowError:
        raise
    except Exception as exc:
        check_cancel(cancel)
        raise WorkflowError("ai.error", detail=str(exc)[:1200]) from exc


def manage_whisper(name: str, download: bool, report, cancel: Event) -> dict:
    if download:
        network_policy().require_internet()
    from faster_whisper.utils import download_model
    from huggingface_hub import snapshot_download
    from tqdm.auto import tqdm

    if name not in {"tiny", "base", "small", "medium", "large-v3"}:
        raise WorkflowError("ai.invalid_model")
    check_cancel(cancel)
    if not download:
        try:
            folder = Path(download_model(name, local_files_only=True))
            ready = all(
                (folder / item).is_file() for item in ("model.bin", "config.json", "tokenizer.json")
            )
        except (OSError, ValueError):
            ready = False
        return {"model": name, "ready": ready}

    class DownloadProgress(tqdm):
        def __init__(self, *args, **kwargs):
            kwargs["disable"] = True
            super().__init__(*args, **kwargs)

        def update(self, n=1):
            check_cancel(cancel)
            result = super().update(n)
            report({"key": "ai.whisper_downloading", "params": {"model": name}, "percent": None})
            return result

    try:
        # Same Hub cache and allow-patterns as inference; no second copy in the app folder.
        with network_policy().operation(cancel):
            snapshot_download(
                f"Systran/faster-whisper-{name}",
                allow_patterns=[
                    "config.json",
                    "preprocessor_config.json",
                    "model.bin",
                    "tokenizer.json",
                    "vocabulary.*",
                ],
                tqdm_class=DownloadProgress,
            )
        check_cancel(cancel)
        result = manage_whisper(name, False, report, cancel)
        if not result["ready"]:
            raise WorkflowError("ai.not_installed", model=name)
        return result
    except WorkflowError:
        raise
    except Exception as exc:
        check_cancel(cancel)
        raise WorkflowError("ai.error", detail=str(exc)[:1200]) from exc
