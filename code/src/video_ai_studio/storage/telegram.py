"""Per-customer DPAPI credentials and atomic remote job/offset persistence."""

import json
import math
import re
from dataclasses import asdict
from pathlib import Path
from threading import RLock

from video_ai_studio.domain.telegram import TelegramRequest, TelegramSettings, remote_url
from video_ai_studio.domain.workflow import STEPS, WorkflowError
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.storage.jobs import read_options, write_json


class TelegramStore:
    def __init__(self, root: Path, secrets=None):
        self.root = Path(root)
        self.secrets = secrets or LicenseStore("telegram-bot", self.root / ".private/telegram.bin")
        self.lock = RLock()
        self.load_error = None
        try:
            self.settings = self.load_settings()
        except WorkflowError as error:
            self.load_error = error
            self.settings = TelegramSettings()
        self.offset = 0
        self.requests = {}
        try:
            self._load_state()
        except WorkflowError as error:
            self.load_error = error

    @property
    def path(self):
        return self.root / "cache/telegram" / str(self.settings.bot_id) / "state.json"

    def load_settings(self):
        try:
            settings = TelegramSettings(**self.secrets.read())
            settings.validate()
            return settings
        except (TypeError, ValueError, WorkflowError):
            raise WorkflowError("telegram.storage_error") from None

    def save_settings(self, settings):
        settings.validate()
        with self.lock:
            changed_bot = self.settings.bot_id != settings.bot_id
            try:
                self.secrets.write(asdict(settings))
            except (OSError, WorkflowError):
                raise WorkflowError("telegram.storage_error") from None
            self.settings = settings
            self.load_error = None
            if changed_bot:
                self.requests, self.offset = {}, 0
                self._load_state()

    def _load_state(self):
        if not self.path.is_file():
            return
        try:
            if self.path.stat().st_size > 4_000_000:
                raise ValueError()
            data = json.loads(self.path.read_text(encoding="utf8"))
            if data.get("version") != 1 or type(data.get("offset")) is not int:
                raise ValueError()
            self.offset = max(0, data["offset"])
            for row in data.get("requests", [])[:300]:
                row = dict(row)
                # Older installations must not send unsolicited text for every old video.
                row.setdefault("post_state", "" if row.get("delivery") == "sent" else "ready")
                row["options"] = read_options(row["options"])
                if (
                    not re.fullmatch(r"[A-Za-z0-9_-]{12,24}", row["id"])
                    or not re.fullmatch(r"[a-f0-9]{32}", row["job_id"])
                    or row["bot_id"] != self.settings.bot_id
                ):
                    raise ValueError()
                request = TelegramRequest(**row)
                if (
                    type(request.owner_id) is not int
                    or request.owner_id <= 0
                    or not isinstance(request.created_at, (int, float))
                    or not math.isfinite(request.created_at)
                    or request.phase
                    not in {
                        "configure",
                        "starting",
                        "queued",
                        "running",
                        "paused",
                        "failed",
                        "completed",
                        "cancelled",
                    }
                    or request.delivery
                    not in {
                        "",
                        "ready",
                        "preparing",
                        "sending",
                        "sent",
                        "failed",
                        "uncertain",
                        "paused",
                    }
                    or request.stage not in STEPS
                    or request.post_state
                    not in {
                        "",
                        "ready",
                        "preparing",
                        "sending",
                        "sent",
                        "failed",
                        "uncertain",
                        "paused",
                    }
                    or request.post_source not in {"", "ai", "saved", "original"}
                    or type(request.post_message_id) is not int
                    or request.post_message_id < 0
                    or any(
                        not isinstance(v, str) or len(v) > limit
                        for v, limit in (
                            (request.post_title, 256),
                            (request.post_hashtags, 256),
                            (request.post_error, 2000),
                            (request.post_segments, 4096),
                        )
                    )
                    or remote_url(request.url) != request.url
                    or (
                        request.directory
                        and (
                            not Path(request.directory).is_absolute()
                            or Path(request.directory).name != request.job_id
                        )
                    )
                ):
                    raise ValueError()
                # An interrupted upload may already have arrived: require an explicit retry.
                if request.delivery == "sending":
                    request.delivery = "uncertain"
                    request.dirty = True
                elif request.delivery == "preparing":
                    request.delivery = "ready"
                    request.dirty = True
                if request.post_state == "sending":
                    request.post_state = "uncertain"
                    request.dirty = True
                elif request.post_state == "preparing":
                    request.post_state = "ready"
                    request.dirty = True
                self.requests[request.id] = request
        except (OSError, ValueError, TypeError, KeyError, WorkflowError):
            raise WorkflowError("telegram.storage_error") from None

    def flush(self):
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            rows = list(self.requests.values())
            active = [
                r
                for r in rows
                if r.phase in {"configure", "starting", "queued", "running", "paused"}
                or r.delivery in {"ready", "preparing", "sending", "uncertain"}
                or (
                    r.phase == "completed"
                    and r.post_state in {"ready", "preparing", "sending", "uncertain"}
                )
            ]
            ended = [r for r in rows if r not in active][-200:]
            self.requests = {r.id: r for r in [*active, *ended]}
            write_json(
                self.path,
                {
                    "version": 1,
                    "offset": self.offset,
                    "requests": [r.to_dict() for r in [*active, *ended]],
                },
            )

    def add(self, request):
        with self.lock:
            self.requests[request.id] = request
            self.flush()

    def update(self, identifier, **changes):
        with self.lock:
            request = self.requests.get(identifier)
            if request is None:
                return None
            for key, value in changes.items():
                if key not in TelegramRequest.__dataclass_fields__ or key in {
                    "id",
                    "bot_id",
                    "owner_id",
                    "job_id",
                }:
                    raise ValueError(key)
                setattr(request, key, value)
            self.flush()
            return request
