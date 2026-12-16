"""Read explicit scene timing and dialogue without rewriting a supplied script."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class TimedScene:
    title: str
    visual: str
    narration: str
    duration: float


def parse_timed_script(text, names=()):
    aliases = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
    speakers = r"Vịt(?: Đỏ Đen)?|Heo(?: Đen)?|Chó(?: Vàng)?|Duck|Pig|Dog"
    if aliases:
        speakers = aliases + "|" + speakers
    speaker_pattern = rf"(?<!\w)(?:{speakers})\s*:"
    markers = list(
        re.finditer(
            r"(?m)^\s*(\d+(?:\.\d+)?)\s*[-–—]\s*(\d+(?:\.\d+)?)\s*(?:s\b|giây\b|seconds?\b)\s*[.:]?\s*",
            text,
            re.IGNORECASE,
        )
    )
    if not 2 <= len(markers) <= 8:
        return ()
    result, previous_end = [], 0
    for i, marker in enumerate(markers):
        start, end = float(marker[1]), float(marker[2])
        if abs(start - previous_end) > 0.01 or not 1 <= end - start <= 60 or end > 180:
            return ()
        block = text[
            marker.end() : markers[i + 1].start() if i + 1 < len(markers) else len(text)
        ].strip()
        split = re.search(r"(?:Lời thoại|Dialogue|Narration)\s*:", block, re.IGNORECASE)
        if split:
            visual, dialogue = block[: split.start()], block[split.end() :]
        else:
            split = re.search(
                speaker_pattern,
                block,
                re.IGNORECASE,
            )
            if not split:
                return ()
            visual, dialogue = block[: split.start()], block[split.start() :]
        visual = re.sub(r"^(?:Hành động|Action)\s*:\s*", "", visual.strip(), flags=re.IGNORECASE)
        dialogue = re.sub(
            speaker_pattern + r"\s*",
            "",
            dialogue,
            flags=re.IGNORECASE,
        )
        visual, dialogue = " ".join(visual.split()), " ".join(dialogue.split())
        if not visual or not dialogue or len(visual) > 300 or len(dialogue) > 700:
            return ()
        result.append(TimedScene(f"{start:g}–{end:g}s", visual, dialogue, end - start))
        previous_end = end
    return tuple(result) if previous_end >= 15 else ()
