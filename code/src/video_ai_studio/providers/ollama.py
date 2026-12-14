"""Local Ollama discovery and optional startup, without downloading models."""

import os
import shutil
import subprocess
from pathlib import Path
from threading import Event
from urllib.parse import urlsplit

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.config import Settings


def cuda_toolchain_error(detail: str) -> WorkflowError | None:
    """Identify Ollama's CUDA/PTX mismatch, independently of Whisper settings."""
    lower = detail.lower()
    if "cuda_error_unsupported_ptx_version" in lower or (
        "ptx" in lower and ("unsupported toolchain" in lower or "unsupported ptx version" in lower)
    ):
        return WorkflowError("error.ollama_cuda_toolchain", detail=detail[:1200])
    return None


def local_models(settings: Settings, cancel: Event, start: bool = False) -> list[str]:
    import httpx

    network_policy().require_url(settings.ollama_url)

    endpoint = urlsplit(settings.ollama_url)
    if endpoint.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise WorkflowError("error.ollama")
    started = False
    for attempt in range(31):
        check_cancel(cancel)
        try:
            response = httpx.get(f"{settings.ollama_url}/api/tags", timeout=2, trust_env=False)
            response.raise_for_status()
            models = response.json()["models"]
            return [
                item["name"]
                for item in models
                if isinstance(item.get("name"), str)
                and "embed" not in item["name"].lower()
                and "cloud" not in item["name"].lower()
                and not item.get("remote_host")
            ]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            if not start or (not started and attempt):
                break
            if not started:
                if endpoint.port not in {None, 11434} or endpoint.scheme != "http":
                    break
                executable = shutil.which("ollama")
                if not executable:
                    candidate = (
                        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe"
                    )
                    executable = str(candidate) if candidate.is_file() else None
                if not executable:
                    break
                environment = os.environ.copy()
                environment["OLLAMA_HOST"] = "127.0.0.1:11434"
                try:
                    subprocess.Popen(
                        [executable, "serve"],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        env=environment,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    )
                except OSError:
                    break
                started = True
            cancel.wait(0.2)
    check_cancel(cancel)
    raise WorkflowError("error.ollama")
