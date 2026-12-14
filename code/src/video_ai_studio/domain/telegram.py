"""Private-chat remote job settings, independent of Qt and Telegram SDKs."""

import re
from dataclasses import asdict, dataclass, field, replace
from urllib.parse import urlsplit

from video_ai_studio.domain.workflow import AudioOptions, Options, WorkflowError

TELEGRAM_UPLOAD_LIMIT = 48_000_000
VIDEO_HOSTS = (
    "youtube.com",
    "youtu.be",
    "tiktok.com",
    "douyin.com",
    "iesdouyin.com",
    "xiaohongshu.com",
    "rednote.com",
    "xhslink.com",
)


def bot_token(value):
    value = str(value).strip()
    if not re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,120}", value):
        raise WorkflowError("telegram.token_invalid")
    return value


def remote_url(text):
    links = list(dict.fromkeys(re.findall(r'https?://[^\s<>"\']+', text)))
    if len(links) != 1:
        raise WorkflowError("telegram.one_link")
    url = links[0].rstrip(".,;!，。)）")
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower()
        if (
            len(url) > 4096
            or parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.port not in {None, 443}
            or not any(host == base or host.endswith("." + base) for base in VIDEO_HOSTS)
        ):
            raise ValueError()
    except ValueError:
        raise WorkflowError("telegram.unsupported_link") from None
    return url


@dataclass(frozen=True)
class TelegramSettings:
    token: str = field(default="", repr=False)
    enabled: bool = False
    autostart: bool = True
    owner_id: int = 0
    bot_id: int = 0
    username: str = ""
    language: str = "vi"
    compress: bool = True

    def validate(self):
        if not isinstance(self.token, str):
            raise WorkflowError("telegram.config_error")
        if self.token:
            bot_token(self.token)
        if (
            type(self.enabled) is not bool
            or type(self.autostart) is not bool
            or type(self.compress) is not bool
            or self.language not in {"vi", "en"}
            or any(type(v) is not int or not 0 <= v < 2**63 for v in (self.owner_id, self.bot_id))
            or not isinstance(self.username, str)
            or (self.username and not re.fullmatch(r"[A-Za-z0-9_]{5,64}", self.username))
        ):
            raise WorkflowError("telegram.config_error")
        if self.enabled and not self.token:
            raise WorkflowError("telegram.token_invalid")


@dataclass
class TelegramRequest:
    id: str
    bot_id: int
    owner_id: int
    url: str
    options: Options
    created_at: float
    job_id: str
    phase: str = "configure"
    title: str = ""
    notified_phase: str = ""
    directory: str = ""
    message_id: int = 0
    stage: str = "options"
    percent: int | None = None
    error: str = ""
    artifact: str = ""
    delivery: str = ""
    delivery_message_id: int = 0
    dirty: bool = True
    post_state: str = "ready"
    post_title: str = ""
    post_hashtags: str = ""
    post_source: str = ""
    post_error: str = ""
    post_message_id: int = 0
    post_segments: str = ""

    def to_dict(self):
        return asdict(self)


def cycle_request(request, action):
    """Callback values select fixed settings only; no paths, commands or model text."""
    if request.phase != "configure":
        raise WorkflowError("telegram.already_started")
    options = request.options
    values = {
        "mode": ("translate", "transcribe", "download"),
        "target_language": ("vi", "en", "zh", "ja", "ko"),
        "whisper_model": ("tiny", "base", "small", "medium", "large-v3"),
        "quality": ("720", "1080", "480", "best"),
        "subtitle_style": ("overlay", "burn"),
    }
    if action in values:
        choices = values[action]
        value = getattr(options, action)
        options = replace(options, **{action: choices[(choices.index(value) + 1) % len(choices)]})
    elif action == "mute":
        options = replace(
            options, audio=replace(options.audio, mute_original=not options.audio.mute_original)
        )
    elif action == "voice":
        # The message explicitly explains the online text transfer before this button.
        voices = ("none", "edge_female", "edge_male", "windows_female", "windows_male")
        current = (
            options.audio.engine + "_" + options.audio.gender
            if options.audio.generate_voice
            else "none"
        )
        selected = voices[(voices.index(current) + 1) % len(voices)]
        engine, _, gender = selected.partition("_")
        options = replace(
            options,
            audio=AudioOptions(
                mute_original=options.audio.mute_original,
                generate_voice=selected != "none",
                engine=engine if engine != "none" else "edge",
                gender=gender or "female",
                allow_online=engine == "edge" and selected != "none",
            ),
        )
    else:
        raise WorkflowError("telegram.invalid_callback")
    options.validate()
    request.options, request.dirty = options, True


def callback(value):
    match = re.fullmatch(r"vot:([A-Za-z0-9_-]{12,24}):([a-z_]{2,24})", str(value))
    if match is None:
        raise WorkflowError("telegram.invalid_callback")
    return match[1], match[2]
