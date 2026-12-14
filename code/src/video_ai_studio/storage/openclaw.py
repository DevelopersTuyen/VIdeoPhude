"""Public local OpenClaw settings; model credentials remain in OpenClaw."""

import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit
from uuid import uuid4

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.storage.jobs import write_json


@dataclass
class OpenClawSettings:
    executable: str = ""
    config: str = ""
    timeout: int = 900

    def validate(self):
        if (
            any(not isinstance(p, str) or len(p) > 4096 for p in (self.executable, self.config))
            or type(self.timeout) is not int
            or not 120 <= self.timeout <= 1800
        ):
            raise WorkflowError("openclaw.config_error")
        for value in (self.executable, self.config):
            if value and (not Path(value).is_absolute() or not Path(value).is_file()):
                raise WorkflowError("openclaw.config_error")


def load_openclaw_settings(root):
    path = Path(root) / "config/openclaw.json"
    try:
        if not path.exists():
            return OpenClawSettings()
        if path.stat().st_size > 16000:
            raise ValueError()
        value = OpenClawSettings(**json.loads(path.read_text(encoding="utf8")))
        value.validate()
        return value
    except (OSError, ValueError, TypeError):
        raise WorkflowError("openclaw.config_error") from None


def save_openclaw_settings(root, value):
    value.validate()
    path = Path(root) / "config/openclaw.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, asdict(value))


def openclaw_config_path(settings):
    return (
        Path(
            settings.config
            or os.environ.get("OPENCLAW_CONFIG_PATH", "")
            or Path.home() / ".openclaw/openclaw.json"
        )
        .expanduser()
        .resolve()
    )


@dataclass(frozen=True)
class OpenClawModel:
    provider: str = "ollama"
    endpoint: str = "http://127.0.0.1:11434"
    model: str = ""
    context: int = 32768

    def validate(self):
        try:
            url = urlsplit(self.endpoint)
            local = url.hostname in {"localhost", "127.0.0.1", "::1"}
            if (
                self.provider not in {"ollama", "compatible"}
                or len(self.endpoint) > 4096
                or any(c in self.endpoint for c in "\r\n\x00")
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,199}", self.model)
                or type(self.context) is not int
                or not 16384 <= self.context <= 262144
                or url.username
                or url.password
                or url.query
                or url.fragment
                or not url.hostname
                or url.port == 0
                or (url.scheme != "https" and not (local and url.scheme == "http"))
                or (self.provider == "ollama" and (not local or url.path not in {"", "/"}))
            ):
                raise ValueError()
        except (ValueError, TypeError):
            raise WorkflowError("ocsetup.invalid") from None

    def config(self):
        self.validate()
        provider = "ollama" if self.provider == "ollama" else "video-ot-ai"
        return {
            "models": {
                "providers": {
                    provider: {
                        "baseUrl": self.endpoint.rstrip("/"),
                        "api": "ollama" if self.provider == "ollama" else "openai-completions",
                        "apiKey": "ollama-local"
                        if self.provider == "ollama"
                        else "${VOT_OPENCLAW_API_KEY}",
                        "models": [
                            {
                                "id": self.model,
                                "name": self.model,
                                "input": ["text"],
                                "reasoning": False,
                                "contextWindow": self.context,
                                "maxTokens": 4096,
                                **(
                                    {"params": {"num_ctx": self.context, "num_predict": 4096}}
                                    if self.provider == "ollama"
                                    else {}
                                ),
                            }
                        ],
                    }
                }
            },
            "agents": {"defaults": {"model": provider + "/" + self.model}},
        }


def managed_model_path(root, config=None):
    path = (
        Path(config).resolve()
        if config is not None
        else openclaw_config_path(load_openclaw_settings(root))
    )
    parent = (Path(root) / ".private/openclaw-ai").resolve()
    return path if path.is_relative_to(parent) and path.name == "openclaw.json" else None


def load_openclaw_model(root, config=None):
    path = managed_model_path(root, config)
    if path is None:
        return None
    try:
        metadata = path.with_name("profile.json")
        if metadata.stat().st_size > 16000:
            raise ValueError()
        model = OpenClawModel(**json.loads(metadata.read_text(encoding="utf8")))
        model.validate()
        return model
    except (OSError, ValueError, TypeError):
        raise WorkflowError("ocsetup.invalid") from None


def model_secret(root, config=None):
    path = managed_model_path(root, config)
    if path is None:
        return ""
    value = LicenseStore("openclaw-ai", path.with_name("credentials.bin")).read().get("key", "")
    if not isinstance(value, str) or len(value) > 4096 or any(c in value for c in "\r\n\x00"):
        raise WorkflowError("ocsetup.invalid")
    return value


def model_environment(root, config=None):
    path = managed_model_path(root, config)
    if path is None:
        return None
    return dict(os.environ, VOT_OPENCLAW_API_KEY=model_secret(root, path) or "not-required")


def save_openclaw_model(root, model, api_key="", *, clear_key=False):
    model.validate()
    if not isinstance(api_key, str) or len(api_key) > 4096 or any(c in api_key for c in "\r\n\x00"):
        raise WorkflowError("ocsetup.invalid")
    settings = load_openclaw_settings(root)
    previous = load_openclaw_model(root)
    if (
        not api_key
        and not clear_key
        and previous
        and previous.provider == model.provider
        and previous.endpoint == model.endpoint
    ):
        api_key = model_secret(root)
    directory = Path(root) / ".private/openclaw-ai" / uuid4().hex
    directory.mkdir(parents=True)
    path = directory / "openclaw.json"
    write_json(path, model.config())
    write_json(directory / "profile.json", asdict(model))
    LicenseStore("openclaw-ai", directory / "credentials.bin").write(
        {"key": api_key if model.provider == "compatible" else ""}
    )
    # Switch only after all new files are written; leave the previous config intact.
    save_openclaw_settings(
        root, OpenClawSettings(settings.executable, str(path.resolve()), settings.timeout)
    )


def destination_url(platform, value):
    try:
        parsed = urlsplit(value.strip())
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.port not in (443, None)
            or parsed.fragment
        ):
            raise ValueError()
        host = (parsed.hostname or "").lower()
        parts = [p for p in parsed.path.split("/") if p]
        if platform == "facebook_page":
            if host not in {"facebook.com", "www.facebook.com"} or not parts:
                raise ValueError()
            if parsed.path == "/profile.php":
                identifier = parse_qs(parsed.query).get("id", [])
                if len(identifier) != 1 or not identifier[0].isdigit():
                    raise ValueError()
                return "https://www.facebook.com/profile.php?id=" + identifier[0]
            if parsed.query or parts[0].lower() in {
                "login",
                "login.php",
                "watch",
                "reel",
                "reels",
                "groups",
                "share",
                "sharer",
                "settings",
                "recover",
            }:
                raise ValueError()
            if not (
                len(parts) == 1 or (parts[0] == "pages" and len(parts) == 3 and parts[-1].isdigit())
            ):
                raise ValueError()
            return urlunsplit(("https", "www.facebook.com", "/" + "/".join(parts), "", ""))
        if platform == "youtube":
            if host not in {"youtube.com", "www.youtube.com"} or parsed.query:
                raise ValueError()
            if not (
                (len(parts) == 1 and parts[0].startswith("@") and len(parts[0]) > 1)
                or (len(parts) == 2 and parts[0] in {"channel", "c", "user"})
            ):
                raise ValueError()
            return urlunsplit(("https", "www.youtube.com", "/" + "/".join(parts), "", ""))
        if platform == "tiktok":
            if host not in {"tiktok.com", "www.tiktok.com"} or parsed.query:
                raise ValueError()
            if len(parts) != 1 or not re.fullmatch(r"@[A-Za-z0-9_.]{2,24}", parts[0]):
                raise ValueError()
            return "https://www.tiktok.com/" + parts[0].lower()
    except (TypeError, ValueError):
        pass
    raise WorkflowError("openclaw.destination_invalid")
