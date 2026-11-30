"""Validated pipeline settings; edits retain unrelated user configuration."""

import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.storage.jobs import write_json


@dataclass(frozen=True)
class Settings:
    output_dir: Path
    whisper_model: str = "base"
    target_language: str = "vi"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3.5:4b"
    device: str = "cpu"
    compute_type: str = "int8"
    source_language: str = "auto"


def parse_settings(root: Path, data: dict) -> Settings:
    if not isinstance(data, dict):
        raise ValueError("config.json must contain a JSON object")
    values = {}
    for key, default in {
        "output_dir": "output",
        "whisper_model": "base",
        "target_language": "vi",
        "ollama_url": "http://127.0.0.1:11434",
        "ollama_model": "qwen3.5:4b",
        "device": "cpu",
        "compute_type": "int8",
        "source_language": "auto",
    }.items():
        value = data.get(key, default)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{key}: expected a non-empty string")
        values[key] = value.strip()
    endpoint = urlsplit(values["ollama_url"])
    if (
        endpoint.scheme not in {"http", "https"}
        or endpoint.hostname not in {"localhost", "127.0.0.1", "::1"}
        or endpoint.port == 0
        or endpoint.username
        or endpoint.password
        or endpoint.query
        or endpoint.fragment
        or endpoint.path not in {"", "/"}
    ):
        raise ValueError("ollama_url: expected a local Ollama HTTP(S) endpoint")
    if values["device"] not in {"cpu", "cuda", "auto"}:
        raise ValueError("device: expected cpu, cuda or auto")
    if values["whisper_model"] not in {"tiny", "base", "small", "medium", "large-v3"}:
        raise ValueError("whisper_model: unsupported model")
    if values["target_language"] not in {"vi", "en", "ja", "ko", "zh"}:
        raise ValueError("target_language: unsupported language")
    if values["compute_type"] not in {"int8", "int8_float16", "float16", "float32", "auto"}:
        raise ValueError("compute_type: unsupported value")
    if values["source_language"] != "auto" and (
        not values["source_language"].isalpha() or len(values["source_language"]) not in {2, 3}
    ):
        raise ValueError("source_language: expected auto or a language code")
    output = Path(values.pop("output_dir")).expanduser()
    values["ollama_url"] = values["ollama_url"].rstrip("/")
    return Settings(output_dir=(root / output).resolve(), **values)


def load_settings(root: Path) -> Settings:
    try:
        path = root / "config.json"
        data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
        return parse_settings(root, data)
    except (OSError, ValueError) as exc:
        raise WorkflowError("error.config", detail=str(exc)) from exc


def save_settings(root: Path, changes: dict) -> Settings:
    try:
        path = root / "config.json"
        current = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
        if not isinstance(current, dict):
            raise ValueError("config.json must contain a JSON object")
        merged = current | changes
        settings = parse_settings(root, merged)
        write_json(path, merged)
        return settings
    except (OSError, ValueError) as exc:
        raise WorkflowError("error.config", detail=str(exc)) from exc
