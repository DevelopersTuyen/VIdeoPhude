"""Found in a real 3-video run: qwen3.5:4b left Chinese characters in Vietnamese subtitles
("狂", "Đọc là犬.") and the Vietnamese voice returned no audio for them, stopping the export."""

import json
from threading import Event

import pytest
from test_narration import FakeSpeech, video  # noqa: F401 - shared fixture
from test_translation_recovery import ApiServer

from video_ai_studio.domain.workflow import AudioOptions, Cancelled, Segment, WorkflowError
from video_ai_studio.media.audio import build_narration, speakable
from video_ai_studio.providers.translation import OllamaTranslator, untranslated
from video_ai_studio.ui.i18n import TRANSLATIONS


def chinese_rows():
    texts = ["狂", "啊?不能選嗎?哦", "讀作犬", "你好"]
    return [Segment(i, i, i + 0.8, text, text) for i, text in enumerate(texts, 1)]


def reply(rows):
    content = json.dumps({"translations": rows}, ensure_ascii=False)
    return 200, {"message": {"content": content}, "done_reason": "stop"}


def test_detects_hanzi_only_for_targets_written_without_it():
    assert untranslated("Đọc là犬.", "vi") and untranslated("狂", "en")
    assert not untranslated("Đọc là khuyển.", "vi")
    assert not untranslated("読み方は犬", "ja") and not untranslated("狂", "zh")


def test_leftover_hanzi_lines_are_retranslated_one_by_one(tmp_path):
    def respond(payload):
        ids = [row["id"] for row in json.loads(payload["messages"][1]["content"])]
        if len(ids) > 1:  # first pass: two lines keep Chinese characters
            return reply(
                [
                    {"id": 1, "text": "狂"},
                    {"id": 2, "text": "À? Không được chọn à? Ồ."},
                    {"id": 3, "text": "Đọc là犬."},
                    {"id": 4, "text": "Xin chào"},
                ]
            )
        assert "must not contain any Chinese characters" in payload["messages"][0]["content"]
        fixed = {1: "Cuồng", 3: "Đọc là khuyển."}
        return reply([{"id": ids[0], "text": fixed[ids[0]]}])

    events = []
    with ApiServer(respond) as server:
        result = OllamaTranslator().translate(
            chinese_rows(), "vi", server.settings(tmp_path), events.append, Event()
        )
        single = [len(json.loads(r["messages"][1]["content"])) for r in server.requests]
    assert [item.text for item in result] == [
        "Cuồng",
        "À? Không được chọn à? Ồ.",
        "Đọc là khuyển.",
        "Xin chào",
    ]
    assert single == [4, 1, 1]  # only the two leftover lines were asked again
    cleanup = [e for e in events if e.message == "progress.translation_cleanup"]
    assert cleanup and cleanup[0].params == {"count": 2}


def test_stubborn_line_keeps_first_answer_instead_of_failing(tmp_path):
    def respond(payload):
        ids = [row["id"] for row in json.loads(payload["messages"][1]["content"])]
        if len(ids) > 1:
            return reply([{"id": i, "text": "狂" if i == 1 else f"Dòng {i}"} for i in ids])
        return reply([{"id": ids[0], "text": "Vẫn 狂"}])

    with ApiServer(respond) as server:
        result = OllamaTranslator().translate(
            chinese_rows(), "vi", server.settings(tmp_path), lambda e: None, Event()
        )
        assert len(server.requests) == 3  # one batch + two cleanup attempts for line 1
    assert result[0].text == "狂" and result[1].text == "Dòng 2"


def test_cleanup_honours_stop(tmp_path):
    cancel = Event()

    def respond(payload):
        ids = [row["id"] for row in json.loads(payload["messages"][1]["content"])]
        if len(ids) > 1:
            cancel.set()  # user presses Stop while the first answer arrives
            return reply([{"id": i, "text": "狂"} for i in ids])
        return reply([{"id": ids[0], "text": "ok"}])

    with ApiServer(respond) as server:
        with pytest.raises(Cancelled):
            OllamaTranslator().translate(
                chinese_rows(), "vi", server.settings(tmp_path), lambda e: None, cancel
            )


def test_speakable_drops_what_a_vietnamese_voice_cannot_read():
    assert speakable("Đọc là犬.", "vi") == "Đọc là ."
    assert speakable("狂", "vi") == "" and speakable("…", "vi") == ""
    assert speakable("Nhiên犬", "vi") == "Nhiên"
    assert speakable("你好", "zh") == "你好"


def test_unreadable_groups_stay_silent_instead_of_stopping_export(video, tmp_path):  # noqa: F811
    speech = FakeSpeech()
    segments = [
        Segment(1, 0.0, 1.0, "a", "Xin chào"),
        Segment(2, 1.2, 2.0, "狂", "狂"),
        Segment(3, 2.2, 3.0, "b", "Đọc là犬."),
    ]
    events = []
    build_narration(
        video,
        segments,
        "vi",
        AudioOptions(generate_voice=True, allow_online=True),
        speech,
        tmp_path / "narration.wav",
        tmp_path / "cache",
        events.append,
        Event(),
    )
    assert speech.calls == ["Xin chào", "Đọc là ."]  # Hanzi never reaches the voice
    alignment = json.loads((tmp_path / "voice-alignment.json").read_text(encoding="utf-8"))
    assert [item.get("skipped", False) for item in alignment["groups"]] == [False, True, False]
    skipped = [e for e in events if e.message == "voice.skipped"]
    assert skipped and skipped[0].params == {"count": 1}
    with pytest.raises(WorkflowError, match="voice.empty"):
        build_narration(
            video,
            [Segment(1, 0.0, 1.0, "狂", "狂")],
            "vi",
            AudioOptions(generate_voice=True, allow_online=True),
            speech,
            tmp_path / "only.wav",
            tmp_path / "cache",
            lambda e: None,
            Event(),
        )


def test_new_messages_exist_in_both_languages():
    for key in ("progress.translation_cleanup", "voice.skipped"):
        assert TRANSLATIONS["vi"][key] and TRANSLATIONS["en"][key]
