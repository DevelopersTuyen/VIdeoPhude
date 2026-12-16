"""Reviewable highlights from a source video, independent of Qt and model SDKs."""

import math
import re
from dataclasses import dataclass, field, replace
from uuid import uuid4

from video_ai_studio.domain.creation import bounded
from video_ai_studio.domain.workflow import ClipOptions, Segment, WorkflowError


@dataclass(frozen=True)
class ShortCandidate:
    id: str = field(default_factory=lambda: uuid4().hex)
    start: float = 0
    end: float = 15
    title: str = ""
    caption: str = ""
    hashtags: str = ""
    score: int | None = None
    reason: str = ""
    selected: bool = True
    # Added or edited by the user: new AI suggestions must never replace it.
    kept: bool = False

    def validate(self, duration):
        if (
            not isinstance(self.id, str)
            or not re.fullmatch(r"[a-f0-9]{32}", self.id)
            or any(
                type(t) not in {int, float} or not math.isfinite(t) for t in (self.start, self.end)
            )
            or self.start < 0
            or self.end - self.start < 0.1
            or self.end - self.start > 180
            or self.end > duration + 0.01
            or (
                self.score is not None
                and (type(self.score) is not int or not 0 <= self.score <= 100)
            )
            or type(self.selected) is not bool
            or type(self.kept) is not bool
        ):
            raise WorkflowError("shorts.invalid")
        for text, length in (
            (self.title, 200),
            (self.caption, 2500),
            (self.hashtags, 500),
            (self.reason, 500),
        ):
            bounded(text, length)


@dataclass(frozen=True)
class ShortsProject:
    id: str = field(default_factory=lambda: uuid4().hex)
    source: str = ""
    title: str = ""
    duration: float = 0
    source_identity: dict = field(default_factory=dict)
    language: str = "auto"
    cues: tuple[Segment, ...] = ()
    clips: tuple[ShortCandidate, ...] = ()
    minimum: int = 15
    maximum: int = 60
    count: int = 5
    captions: bool = False
    frame: ClipOptions = field(default_factory=lambda: ClipOptions(aspect="9:16", framing="fit"))
    # The AI decides how many clips there are and how long each one needs to be.
    auto: bool = True

    @property
    def limits(self):
        """Shortest clip, longest clip and number of clips the AI may suggest."""
        if not self.auto:
            return self.minimum, self.maximum, self.count
        return max(1, min(8, int(self.duration / 4))), 180, 20

    def validate(self, *, ready=False):
        if (
            not isinstance(self.id, str)
            or not re.fullmatch(r"[a-f0-9]{32}", self.id)
            or type(self.duration) not in {int, float}
            or not math.isfinite(self.duration)
            or not 0 <= self.duration <= 14400
            or not isinstance(self.source_identity, dict)
            or not isinstance(self.language, str)
            or len(self.language) > 20
            or type(self.minimum) is not int
            or type(self.maximum) is not int
            or not 1 <= self.minimum <= self.maximum <= 180
            or type(self.count) is not int
            or not 1 <= self.count <= 20
            or type(self.captions) is not bool
            or type(self.auto) is not bool
            or not isinstance(self.frame, ClipOptions)
            or not isinstance(self.cues, tuple)
            or len(self.cues) > 20000
            or not isinstance(self.clips, tuple)
            or len(self.clips) > 100
        ):
            raise WorkflowError("shorts.invalid")
        bounded(self.source, 4096)
        bounded(self.title, 200)
        self.frame.validate()
        if self.frame.start != 0 or self.frame.end is not None:
            raise WorkflowError("shorts.invalid")
        for index, cue in enumerate(self.cues):
            if not isinstance(cue, Segment):
                raise WorkflowError("shorts.invalid")
            if (
                type(cue.id) is not int
                or cue.id < 1
                or not isinstance(cue.text, str)
                or not isinstance(cue.source_text, str)
                or type(cue.start) not in {int, float}
                or type(cue.end) not in {int, float}
            ):
                raise WorkflowError("shorts.invalid")
            cue.validate(index + 1)
            if cue.end > self.duration + 0.1:
                raise WorkflowError("shorts.invalid")
        for clip in self.clips:
            if not isinstance(clip, ShortCandidate):
                raise WorkflowError("shorts.invalid")
            clip.validate(self.duration)
        if len({c.id for c in self.clips}) != len(self.clips) or len(
            {c.id for c in self.cues}
        ) != len(self.cues):
            raise WorkflowError("shorts.invalid")
        if ready and (
            not self.source or not self.duration or not any(c.selected for c in self.clips)
        ):
            raise WorkflowError("shorts.select_clips")


def shorts_project(data):
    try:
        if not isinstance(data, dict) or data.get("kind") != "shorts-v1":
            raise ValueError("Invalid project")
        values = dict(data["project"])
        values["cues"] = tuple(Segment(**cue) for cue in values.get("cues", ()))
        values["clips"] = tuple(ShortCandidate(**clip) for clip in values.get("clips", ()))
        values["frame"] = ClipOptions(**values.get("frame", {"aspect": "9:16"}))
        # Drafts saved before automatic mode keep the numbers their owner typed.
        values.setdefault("auto", False)
        project = ShortsProject(**values)
        project.validate()
        return project
    except (TypeError, ValueError, KeyError, AttributeError) as error:
        raise WorkflowError("shorts.invalid") from error


GOOD_SCORE = 60


def choose_automatically(clips):
    """Tick the clips worth exporting; weaker ones stay listed for the user to add."""
    good = {c.id for c in clips if c.score is not None and c.score >= GOOD_SCORE}
    if not good:
        ranked = sorted(clips, key=lambda c: c.score or 0, reverse=True)
        good = {c.id for c in ranked[:3]}
    return tuple(replace(c, selected=c.kept or c.id in good) for c in clips)


def clock_text(seconds):
    """75.5 -> 1:15.50, the way players show time."""
    hundredths = round(seconds * 100)
    hours, rest = divmod(hundredths, 360000)
    minutes, rest = divmod(rest, 6000)
    tail = f"{rest // 100:02d}.{rest % 100:02d}"
    return f"{hours}:{minutes:02d}:{tail}" if hours else f"{minutes}:{tail}"


def clock_seconds(text):
    """Read 1:15.5, 1:02:03 or plain seconds."""
    parts = text.strip().replace(",", ".").split(":")
    values = [float(part) for part in parts]
    if not 1 <= len(values) <= 3 or any(
        not math.isfinite(v) or v < 0 or (i and v >= 60) for i, v in enumerate(values)
    ):
        raise ValueError("Invalid time")
    total = 0
    for value in values:
        total = total * 60 + value
    return total


def deduplicate(clips, count, keep=()):
    kept = list(keep)
    count += len(kept)
    for clip in sorted(clips, key=lambda c: c.score if c.score is not None else -1, reverse=True):
        if len(kept) >= count:
            break
        if not any(
            (min(clip.end, other.end) - max(clip.start, other.start))
            / (max(clip.end, other.end) - min(clip.start, other.start))
            > 0.5
            for other in kept
        ):
            kept.append(clip)
    return tuple(kept)
