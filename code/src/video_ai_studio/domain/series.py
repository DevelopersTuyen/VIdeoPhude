"""Reusable series bibles and immutable character snapshots for episodes."""

import re
from dataclasses import dataclass, field
from uuid import uuid4

from video_ai_studio.domain.workflow import WorkflowError


def bounded(value, maximum, *, required=False):
    if (
        not isinstance(value, str)
        or len(value) > maximum
        or "\x00" in value
        or (required and not value.strip())
    ):
        raise WorkflowError("series.invalid")


@dataclass(frozen=True)
class SeriesCharacter:
    actor: str
    name: str
    appearance: str = ""
    personality: str = ""
    voice_style: str = ""
    laugh: str = ""
    catchphrase: str = ""

    def validate(self):
        if not isinstance(self.actor, str) or self.actor not in {"duck", "pig", "dog"}:
            raise WorkflowError("series.invalid")
        for key, maximum in (
            ("name", 80),
            ("appearance", 400),
            ("personality", 400),
            ("voice_style", 240),
            ("laugh", 80),
            ("catchphrase", 200),
        ):
            bounded(getattr(self, key), maximum, required=key == "name")


def default_characters():
    return (
        SeriesCharacter(
            "duck",
            "Vịt Báo",
            "Vịt đỏ đen",
            "Sĩ diện, thích làm đại ca",
            "Tự tin, hùng hồn",
            "Há há há há!",
            "Anh em cứ tin tao!",
        ),
        SeriesCharacter(
            "pig",
            "Heo Lươn",
            "Heo đen",
            "Ham ăn, cơ hội, nhiều mưu",
            "Ngây ngô, lươn lẹo",
            "Hề hề hề, ụt ịt!",
            "Thế có được ăn không?",
        ),
        SeriesCharacter(
            "dog",
            "Chó Khịa",
            "Chó vàng",
            "Thông minh, mỏ hỗn",
            "Tỉnh bơ, châm biếm",
            "Hơ hơ hơ!",
            "Tao lạy hai thằng chúng mày!",
        ),
    )


@dataclass(frozen=True)
class SeriesProfile:
    id: str = field(default_factory=lambda: uuid4().hex)
    name: str = "Bộ ba vô tri"
    style: str = "Hoạt hình 3D cartoon, đối thoại nhanh, biểu cảm phóng đại, hài tình huống kết hợp triết lý vô tri."
    rules: str = "Giữ tên, ngoại hình, tính cách và cách xưng hô của từng nhân vật qua các tập."
    characters: tuple[SeriesCharacter, ...] = field(default_factory=default_characters)
    mode: str = "animation3d"
    template: str = "cartoon3d_garden"
    language: str = "vi"
    seconds: int = 60

    def validate(self):
        from video_ai_studio.domain.creative_templates import template_by_id

        if not isinstance(self.id, str) or not re.fullmatch(r"[a-f0-9]{32}", self.id):
            raise WorkflowError("series.invalid")
        bounded(self.name, 100, required=True)
        bounded(self.style, 1000)
        bounded(self.rules, 2000)
        if (
            not isinstance(self.mode, str)
            or self.mode not in {"animation2d", "animation3d"}
            or not isinstance(self.language, str)
            or self.language not in {"vi", "en", "zh"}
            or not isinstance(self.template, str)
            or type(self.seconds) is not int
            or not 15 <= self.seconds <= 180
            or not isinstance(self.characters, tuple)
            or len(self.characters) != 3
        ):
            raise WorkflowError("series.invalid")
        template = template_by_id(self.template)
        if template is None or template.mode != self.mode:
            raise WorkflowError("series.invalid")
        for character in self.characters:
            if not isinstance(character, SeriesCharacter):
                raise WorkflowError("series.invalid")
            character.validate()
        if {c.actor for c in self.characters} != {"duck", "pig", "dog"}:
            raise WorkflowError("series.invalid")
        names = {" ".join(c.name.casefold().split()) for c in self.characters}
        if len(names) != 3:
            raise WorkflowError("series.duplicate_character")

    @property
    def names(self):
        return {c.actor: c.name for c in self.characters}


def series_profile(data):
    try:
        if not isinstance(data, dict):
            raise ValueError("Not a series profile")
        values = dict(data)
        values["characters"] = tuple(SeriesCharacter(**c) for c in values.get("characters", ()))
        result = SeriesProfile(**values)
        result.validate()
        return result
    except (TypeError, KeyError, ValueError, AttributeError) as error:
        raise WorkflowError("series.invalid") from error
