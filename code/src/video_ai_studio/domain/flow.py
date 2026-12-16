"""Link functions by what they accept, so any result can continue in any compatible one.

A function only declares the materials it takes. Screens ask the registry what fits the
materials they hold; adding a function never requires changing the other screens.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from video_ai_studio.domain.workflow import WorkflowError, valid_video_url

VIDEO_SUFFIXES = frozenset(
    {
        ".mp4",
        ".mkv",
        ".mov",
        ".avi",
        ".webm",
        ".m4v",
        ".wmv",
        ".ts",
        ".mpeg",
        ".mpg",
        ".flv",
    }
)
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp"})
KINDS = ("video", "image", "link", "idea")
MAX_MATERIALS = 200


@dataclass(frozen=True)
class Material:
    kind: str
    value: str
    title: str = ""

    def __post_init__(self):
        if self.kind not in KINDS or not self.value.strip():
            raise ValueError("Invalid material")


def _file_kind(path: Path) -> str | None:
    suffix = path.suffix.lower()
    return "video" if suffix in VIDEO_SUFFIXES else "image" if suffix in IMAGE_SUFFIXES else None


def is_idea(text: str) -> bool:
    """Free text: at least two words, and neither a link nor something shaped like a path."""
    text = text.strip()
    return (
        len(text.split()) >= 2
        and "://" not in text
        and "\\" not in text
        and _file_kind(Path(text.splitlines()[0])) is None
    )


def classify(values: Iterable[str]) -> tuple[Material, ...]:
    """Recognise links, video/image files, folders of them and written ideas, without opening them."""
    found: dict[tuple[str, str], Material] = {}

    def add(material: Material) -> None:
        found.setdefault((material.kind, material.value), material)
        if len(found) > MAX_MATERIALS:
            raise WorkflowError("batch.limit", count=MAX_MATERIALS)

    for value in values:
        value = value.strip().strip('"')
        if not value:
            continue
        if valid_video_url(value):
            add(Material("link", value))
            continue
        if is_idea(value):
            # A real folder may contain spaces; an idea never exists on disk.
            try:
                exists = Path(value).exists()
            except (OSError, ValueError):
                exists = False
            if not exists:
                add(Material("idea", value))
                continue
        if "://" in value:
            continue
        path = Path(value).expanduser()
        try:
            files = sorted(path.iterdir()) if path.is_dir() else [path]
        except OSError:
            continue
        for file in files:
            kind = _file_kind(file)
            if kind:
                add(Material(kind, str(file.resolve()), file.stem))
    return tuple(found.values())


def typed(text: str) -> tuple[Material, ...]:
    """Same idea for text being typed: never touches the disk, so it can run on every key."""
    text = text.strip().strip('"')
    words = text.split()
    if words and all(valid_video_url(word) for word in words):
        return tuple(Material("link", word) for word in dict.fromkeys(words[:MAX_MATERIALS]))
    if text and "://" not in text and (kind := _file_kind(Path(text))):
        return (Material(kind, text, Path(text).stem),)
    return (Material("idea", text),) if is_idea(text) else ()


@dataclass(frozen=True)
class Capability:
    """`label` is a translation key; `accepts` the kinds one run can mix."""

    id: str
    label: str
    accepts: frozenset[str]
    minimum: int = 1
    maximum: int = 1

    def matches(self, materials: tuple[Material, ...]) -> bool:
        return self.minimum <= len(materials) <= self.maximum and all(
            m.kind in self.accepts for m in materials
        )


class Flow:
    def __init__(self):
        self._functions: dict[str, tuple[Capability, Callable, Callable[[], bool]]] = {}

    def register(
        self,
        capability: Capability,
        run: Callable[[tuple[Material, ...]], None],
        available: Callable[[], bool] = lambda: True,
    ) -> None:
        if capability.id in self._functions:
            raise ValueError(f"Already registered: {capability.id}")
        self._functions[capability.id] = (capability, run, available)

    def options(self, materials, *, exclude=()) -> list[Capability]:
        materials = tuple(materials)
        return [
            capability
            for capability, _, available in self._functions.values()
            if capability.id not in exclude and capability.matches(materials) and available()
        ]

    def run(self, identifier: str, materials) -> None:
        materials = tuple(materials)
        capability, run, available = self._functions[identifier]
        if not capability.matches(materials) or not available():
            raise WorkflowError("flow.unavailable")
        run(materials)
