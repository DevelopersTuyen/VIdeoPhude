"""Prepare a semi-automatic social post: caption, hashtags, video file and upload page.

These helpers only prepare text and manual upload links. Connected-account uploads
are handled separately by services.social after explicit consent.
"""

import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from video_ai_studio.domain.workflow import JobResult

# Upload pages opened in the user's default browser. Platforms change these paths from
# time to time; keep them in one place so a broken link is a one-line fix.
PLATFORM_URLS: dict[str, str] = {
    "tiktok": "https://www.tiktok.com/upload",
    "facebook_page": "https://business.facebook.com/latest/composer",
    "facebook_profile": "https://www.facebook.com/",
    "youtube": "https://studio.youtube.com/",
}
PLATFORMS = tuple(PLATFORM_URLS)
PLATFORM_HOME_URLS: dict[str, str] = {
    "tiktok": "https://www.tiktok.com/",
    "facebook_page": "https://business.facebook.com/latest/home",
    "facebook_profile": "https://www.facebook.com/",
    "youtube": "https://www.youtube.com/",
}
PUBLISH_FOLDER = "publish"

_HASHTAG = re.compile(r"#[^\s#.,;:!?()\[\]{}\"']+")


@dataclass(frozen=True)
class PostDraft:
    platform: str
    caption: str = ""
    hashtags: tuple[str, ...] = ()

    def text(self) -> str:
        """Caption followed by hashtags, ready to paste into the platform's description box."""
        parts = [self.caption.strip(), " ".join(self.hashtags)]
        return "\n\n".join(part for part in parts if part)


def normalize_hashtags(value: str) -> tuple[str, ...]:
    """Accept '#a b, #c' style input and return unique '#tags' in the order typed."""
    tags: list[str] = []
    seen: set[str] = set()
    for word in re.split(r"[\s,;]+", value):
        word = word.strip().lstrip("#").strip(".,;:!?()[]{}\"'")
        if not word:
            continue
        tag = f"#{word}"
        if tag.casefold() not in seen:
            seen.add(tag.casefold())
            tags.append(tag)
    return tuple(tags)


def split_hashtags(text: str) -> tuple[str, tuple[str, ...]]:
    """Separate hashtags from a title such as '#learn #fun Study Chinese ...'."""
    tags = normalize_hashtags(" ".join(_HASHTAG.findall(text)))
    caption = re.sub(r"\s{2,}", " ", _HASHTAG.sub(" ", text)).strip()
    return caption, tags


def suggest_draft(result: JobResult, platform: str) -> PostDraft:
    if platform not in PLATFORM_URLS:
        raise ValueError(f"Unknown platform: {platform}")
    saved = load_draft(result.output_dir, platform)
    if saved is not None:
        return saved
    caption, tags = split_hashtags(result.info.title or "")
    return PostDraft(platform, caption, tags)


def post_video(result: JobResult | None) -> Path | None:
    """The exported MP4 (with subtitles/voice) if present, otherwise the source video."""
    if result is None:
        return None
    for path in (result.export_path, result.video_path):
        if path is not None and Path(path).is_file():
            return Path(path)
    return None


@dataclass(frozen=True)
class PostItem:
    """One video of a multi-video posting run, with its own text."""

    video: Path
    title: str = ""
    description: str = ""


def post_item(video: Path, title: str = "") -> PostItem:
    """Reuse the post text prepared with the job that made this video, if there is one."""
    video = Path(video)
    for folder in list(video.parents)[:4]:
        if not (folder / "job.json").is_file():
            continue
        for platform in ("facebook_page", "tiktok", "youtube"):
            draft = load_draft(folder, platform)
            if draft is not None and draft.text():
                return PostItem(video, post_title(title or draft.caption), draft.text())
        break
    caption, tags = split_hashtags(title or video.stem)
    return PostItem(video, post_title(caption), PostDraft("", caption, tags).text())


def post_title(text: str) -> str:
    """First line within the platforms' 100 characters; angle brackets are not accepted."""
    line = next((x.strip() for x in text.splitlines() if x.strip()), "")
    return re.sub(r"[<>]", "", line)[:100].strip()


def draft_path(output_dir: Path, platform: str) -> Path:
    return Path(output_dir) / PUBLISH_FOLDER / f"{platform}.txt"


def save_draft(output_dir: Path, draft: PostDraft) -> Path:
    """Write the paste-ready text atomically so a crash never leaves a half file."""
    target = draft_path(output_dir, draft.platform)
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=".caption-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(draft.text() + "\n")
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return target


def load_draft(output_dir: Path, platform: str) -> PostDraft | None:
    path = draft_path(output_dir, platform)
    try:
        text = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    if not text:
        return None
    body, _, last = text.rpartition("\n\n")
    tags = normalize_hashtags(last) if last.lstrip().startswith("#") else ()
    if tags and all(word.startswith("#") for word in last.split()):
        return PostDraft(platform, body.strip(), tags)
    return PostDraft(platform, text, ())
