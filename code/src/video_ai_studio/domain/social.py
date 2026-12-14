"""Publishing records; no Qt, HTTP client or platform credentials."""

import math
import re
from dataclasses import asdict, dataclass, field

from video_ai_studio.domain.social_flow import FLOW_STATES, FLOW_STEPS
from video_ai_studio.domain.workflow import WorkflowError

SOCIAL_PLATFORMS = ("youtube", "facebook_page", "tiktok")
POST_STATES = {
    "queued",
    "uploading",
    "committing",
    "processing",
    "completed",
    "paused",
    "failed",
    "uncertain",
    "cancelled",
}


@dataclass(frozen=True)
class SocialAccount:
    id: str
    platform: str
    target: str
    name: str

    def validate(self):
        if (
            self.platform not in SOCIAL_PLATFORMS
            or not re.fullmatch(r"[a-f0-9]{32}", self.id)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.target)
            or not isinstance(self.name, str)
            or not 1 <= len(self.name) <= 200
        ):
            raise WorkflowError("social.storage_error")


@dataclass
class SocialPost:
    id: str
    account: str
    platform: str
    target: str
    account_name: str
    title: str
    description: str
    privacy: str
    made_for_kids: bool
    synthetic: bool
    due: float
    created: float
    sha256: str
    size: int
    state: str = "queued"
    percent: int = 0
    remote_id: str = ""
    url: str = ""
    error: str = ""
    next_check: float = 0
    request_id: str = ""
    error_params: dict = field(default_factory=dict)
    original_due: float | None = None
    batch_id: str = ""
    batch_index: int = 0
    flow_steps: dict = field(default_factory=dict)
    flow_updated: float = 0

    def validate(self):
        if (
            not isinstance(self.batch_id, str)
            or self.batch_id
            and not re.fullmatch(r"[a-f0-9]{32}", self.batch_id)
            or type(self.batch_index) is not int
            or not 0 <= self.batch_index <= 25
            or (bool(self.batch_id) != bool(self.batch_index))
            or type(self.flow_updated) not in (int, float)
            or not math.isfinite(self.flow_updated)
            or self.flow_updated < 0
            or not isinstance(self.flow_steps, dict)
            or self.flow_steps.keys() - set(FLOW_STEPS)
        ):
            raise WorkflowError("social.invalid")
        for row in self.flow_steps.values():
            if (
                not isinstance(row, dict)
                or set(row) != {"state", "started", "elapsed", "warnings"}
                or not isinstance(row["state"], str)
                or row["state"] not in FLOW_STATES
                or type(row["warnings"]) is not int
                or not 0 <= row["warnings"] <= 1000
                or any(
                    type(row[k]) not in (int, float) or not math.isfinite(row[k]) or row[k] < 0
                    for k in ("started", "elapsed")
                )
            ):
                raise WorkflowError("social.invalid")
        if (
            not re.fullmatch(r"[a-f0-9]{32}", self.id)
            or not re.fullmatch(r"[a-f0-9]{32}", self.account)
            or self.platform not in SOCIAL_PLATFORMS
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.target)
            or not re.fullmatch(r"[a-f0-9]{64}", self.sha256)
            or type(self.size) is not int
            or self.size <= 0
            or self.state not in POST_STATES
            or type(self.percent) is not int
            or not 0 <= self.percent <= 100
            or any(
                type(v) not in (float, int) or not math.isfinite(v) or v < 0
                for v in (self.due, self.created, self.next_check)
            )
            or (
                self.original_due is not None
                and (
                    type(self.original_due) not in (int, float)
                    or not math.isfinite(self.original_due)
                    or self.original_due < 0
                )
            )
            or not 1 <= len(self.title.strip()) <= 100
            or len(self.description) > 5000
            or "<" in self.title
            or ">" in self.title
            or type(self.made_for_kids) is not bool
            or type(self.synthetic) is not bool
            or self.privacy not in {"public", "unlisted", "private"}
            or (self.platform == "facebook_page" and self.privacy != "public")
            or (self.platform == "tiktok" and self.privacy == "unlisted")
            or not isinstance(self.request_id, str)
            or (self.request_id and not re.fullmatch(r"[a-f0-9]{32}", self.request_id))
            or not isinstance(self.error_params, dict)
            or len(self.error_params) > 16
            or any(
                not isinstance(k, str)
                or len(k) > 64
                or not isinstance(v, (str, int, float, bool, type(None)))
                or len(str(v)) > 512
                for k, v in self.error_params.items()
            )
            or not isinstance(self.account_name, str)
            or len(self.account_name) > 200
            or not re.fullmatch(r"[A-Za-z0-9_-]{0,128}", self.remote_id)
            or (self.error and not re.fullmatch(r"[a-z0-9_.]+", self.error))
            or (
                self.url
                and not self.url.startswith(
                    (
                        "https://www.youtube.com/",
                        "https://www.facebook.com/",
                        "https://www.tiktok.com/",
                    )
                )
            )
        ):
            raise WorkflowError("social.invalid")

    def to_dict(self):
        return asdict(self)
