"""Non-destructive cuts on one source, with subtitles on the assembled timeline."""

import math
from dataclasses import dataclass, replace

from video_ai_studio.domain.workflow import Segment, WorkflowError


def validate_parts(parts, duration=None):
    if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) <= 100:
        raise WorkflowError("edit_video.invalid_parts")
    result = []
    for part in parts:
        if not isinstance(part, (list, tuple)) or len(part) != 2:
            raise WorkflowError("edit_video.invalid_parts")
        start, end = part
        if (
            any(type(v) not in {int, float} or not math.isfinite(v) for v in part)
            or start < 0
            or end - start < 0.06
            or (duration is not None and end > duration + 0.001)
        ):
            raise WorkflowError("edit_video.invalid_parts")
        result.append((float(start), float(end)))
    return tuple(result)


def remap_cues(cues, ranges):
    """Keep source intervals in this order; split crossing cues and keep unique IDs."""
    output, used, offset = [], set(), 0.0
    next_id = max((cue.id for cue in cues), default=0) + 1
    for start, end in ranges:
        for cue in cues:
            left, right = max(start, cue.start), min(end, cue.end)
            if round(right * 1000) <= round(left * 1000):
                continue
            identifier = cue.id
            if identifier in used:
                identifier, next_id = next_id, next_id + 1
            used.add(identifier)
            output.append(
                replace(cue, id=identifier, start=left - start + offset, end=right - start + offset)
            )
        offset += end - start
    return tuple(sorted(output, key=lambda cue: (cue.start, cue.end)))


@dataclass(frozen=True)
class Timeline:
    parts: tuple[tuple[float, float], ...]
    cues: tuple[Segment, ...] = ()

    @property
    def duration(self):
        return sum(end - start for start, end in self.parts)

    def intervals(self):
        offset, result = 0.0, []
        for start, end in self.parts:
            result.append((offset, offset + end - start))
            offset += end - start
        return result

    def locate(self, seconds):
        seconds = min(max(0, seconds), max(0, self.duration - 0.001))
        for index, (start, end) in enumerate(self.intervals()):
            if start <= seconds < end:
                return index, self.parts[index][0] + seconds - start
        return len(self.parts) - 1, self.parts[-1][1]

    def split(self, seconds):
        index, source = self.locate(seconds)
        start, end = self.parts[index]
        if min(source - start, end - source) < 0.06 or len(self.parts) >= 100:
            raise WorkflowError("edit_video.split_boundary")
        return replace(
            self,
            parts=self.parts[:index] + ((start, source), (source, end)) + self.parts[index + 1 :],
        )

    def rearrange(self, indices):
        if (
            not indices
            or len(indices) != len(set(indices))
            or any(i < 0 or i >= len(self.parts) for i in indices)
        ):
            raise WorkflowError("edit_video.invalid_parts")
        spans = self.intervals()
        return Timeline(
            tuple(self.parts[i] for i in indices),
            remap_cues(self.cues, [spans[i] for i in indices]),
        )

    def trim(self, index, start, end):
        old_start, old_end = self.parts[index]
        validate_parts([(start, end)])
        if start < old_start or end > old_end:
            raise WorkflowError("edit_video.trim_bounds")
        spans = self.intervals()
        left, right = spans[index]
        spans[index] = (left + start - old_start, right - old_end + end)
        return Timeline(
            self.parts[:index] + ((start, end),) + self.parts[index + 1 :],
            remap_cues(self.cues, spans),
        )
