"""Real cut artifacts, checkpoint recovery and reviewed highlight UI."""

import copy
import subprocess
import time
from dataclasses import asdict, replace
from threading import Event

import av
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from test_workflow_ui import window as window

from video_ai_studio.domain.shorts import ShortCandidate, ShortsProject, deduplicate, shorts_project
from video_ai_studio.domain.workflow import (
    Cancelled,
    ClipOptions,
    JobResult,
    Options,
    Segment,
    VideoInfo,
    WorkflowError,
)
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import ffmpeg_executable
from video_ai_studio.services.checkpoints import file_digest, file_identity
from video_ai_studio.services.shorts import ShortsService
from video_ai_studio.storage.jobs import list_jobs, load_job, write_json, write_manifest
from video_ai_studio.storage.shorts import ShortsStore
from video_ai_studio.ui.i18n import SHORTS_TEXT, translate
from video_ai_studio.ui.shorts_dialog import ShortsDialog


@pytest.fixture
def app(qt_application):
    return QApplication.instance()


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "Video gốc có dấu.mp4"
    subprocess.run(
        [
            ffmpeg_executable(),
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x180:rate=30:duration=8",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=400:duration=8",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return path


@pytest.fixture
def project(video):
    return ShortsProject(
        source=str(video),
        title="Video thử",
        duration=8,
        source_identity=file_identity(video),
        minimum=1,
        maximum=4,
        frame=ClipOptions(aspect="9:16", size=480),
        language="vi",
        cues=(
            Segment(1, 0.5, 2, "first", "Nội dung đầu"),
            Segment(2, 2, 3.7, "second", "Nội dung tiếp"),
            Segment(3, 4, 6, "third", "Phần cuối"),
        ),
        clips=(
            ShortCandidate(
                start=0.8, end=3.7, title="Đoạn đầu", caption="Nội dung đầu", hashtags="#test"
            ),
            ShortCandidate(start=4, end=7, title="Đoạn sau", caption="Nội dung sau"),
        ),
    )


def test_roundtrip_unique_ids_dates_and_validation(project, tmp_path):
    assert shorts_project({"kind": "shorts-v1", "project": asdict(project)}) == project
    store = ShortsStore(tmp_path)
    store.save(project)
    assert store.load() == project and store.recent()[0]["title"] == "Video thử"
    for bad in (
        replace(project, minimum=5),
        replace(project, duration=float("nan")),
        replace(project, clips=(project.clips[0], project.clips[0])),
        replace(project, id="../test"),
        replace(project, clips=(replace(project.clips[0], end=9),)),
        replace(project, frame=ClipOptions(start=1)),
    ):
        with pytest.raises(WorkflowError):
            bad.validate()
    selected = deduplicate(
        (
            replace(project.clips[0], score=20),
            replace(project.clips[0], id="a" * 32, start=1, score=90),
            project.clips[1],
        ),
        5,
    )
    assert len(selected) == 2 and selected[0].score == 90


def test_reuses_exact_export_timeline_without_asr(project, tmp_path):
    folder = tmp_path / "output" / "existing"
    folder.mkdir(parents=True)
    target = folder / "source.mp4"
    target.write_bytes(bytes(project.source.encode()))
    # Use the actual video as a declared artifact inside its job.
    import shutil

    shutil.copyfile(project.source, target)
    write_json(folder / "segments.json", [asdict(c) for c in project.cues])
    result = JobResult(
        VideoInfo(str(target), "Có phụ đề", 8),
        Options(),
        folder,
        target,
        segments=list(project.cues),
        json_path=folder / "segments.json",
        export_path=target,
    )
    write_manifest(result, "completed")
    service = ShortsService(tmp_path)
    source = service.source(target, lambda _: None, Event())
    assert source.title == "Có phụ đề" and source.cues == project.cues

    class NoAsr:
        def transcribe_with_checkpoint(self, *args):
            pytest.fail("Existing captions must be reused")

    service.transcriber = NoAsr()
    assert service.transcribe(source, "large-v3", lambda _: None, Event()) == source


def test_model_ids_are_validated_and_suggestions_cached(project, tmp_path):
    class AI:
        calls = 0
        data = {
            "clips": [
                {
                    "first": 1,
                    "last": 2,
                    "title": "Nổi bật",
                    "caption": "Caption",
                    "hashtags": "#test",
                    "score": 80,
                    "reason": "Đủ ý",
                }
            ]
        }

        def prepare(self, cancel):
            pass

        def ask(self, prompt, data, schema, cancel):
            self.calls += 1
            assert schema["properties"]["clips"]["items"]["properties"]["first"]["enum"] == [
                1,
                2,
                3,
            ]
            assert "NOT a viral probability" in prompt
            assert data["cues"][0]["text"] == "Nội dung đầu"
            return copy.deepcopy(self.data)

    ai = AI()
    service = ShortsService(tmp_path, ai=ai)
    own = project.clips
    project = replace(project, clips=())
    first = service.suggest(project, lambda _: None, Event())
    second = service.suggest(project, lambda _: None, Event())
    assert ai.calls == 1 and first.clips[0].start == 0.5 and second.clips[0].end == 3.7
    # Cuts made by the user stay, and an overlapping suggestion does not double them.
    merged = service.suggest(replace(project, clips=own), lambda _: None, Event())
    assert [c.id for c in merged.clips] == [c.id for c in own]
    data = copy.deepcopy(ai.data)
    data["clips"][0]["last"] = 500
    with pytest.raises(WorkflowError, match="content.invalid_ai"):
        service._candidates(data, project.cues, project)


def test_export_real_video_cues_audio_drafts_and_immutable_revisions(
    project, tmp_path, monkeypatch
):
    import video_ai_studio.services.shorts as module

    original, calls = module.render_clip, []

    def render(*args, **kwargs):
        calls.append(args[1])
        return original(*args, **kwargs)

    monkeypatch.setattr(module, "render_clip", render)
    project = replace(project, captions=True)
    service = ShortsService(tmp_path)
    result = service.export(project, lambda _: None, Event())
    assert len(result) == len(calls) == 2
    old_sha = file_digest(result[0].export_path)
    for item in result:
        restored = load_job(item.output_dir)
        assert restored.status == "completed" and restored.segments
        with av.open(str(item.export_path)) as media:
            assert media.streams.video[0].width == 480
            assert media.streams.video[0].height == 854
            assert media.streams.audio
        assert (item.output_dir / "post.txt").is_file()
        assert (item.output_dir / "publish/tiktok.txt").is_file()
        assert 0 <= item.segments[0].start < item.info.duration
        assert max(c.end for c in item.segments) <= item.info.duration + 0.1
    reused = service.export(project, lambda _: None, Event())
    assert len(calls) == 2 and reused[0].output_dir == result[0].output_dir
    changed = replace(project, clips=(replace(project.clips[0], end=3), project.clips[1]))
    revised = service.export(changed, lambda _: None, Event())
    assert len(calls) == 3 and revised[0].output_dir != result[0].output_dir
    assert file_digest(result[0].export_path) == old_sha
    assert len(list_jobs(tmp_path / "output")) == 3
    assert abs(media_duration(revised[0].export_path) - 2.2) < 0.15


def test_cancel_after_first_clip_resume_skips_it_and_source_change_blocks(
    project, tmp_path, monkeypatch
):
    import video_ai_studio.services.shorts as module

    cancel = Event()

    def report(event):
        if event.message == "shorts.exported":
            cancel.set()

    service = ShortsService(tmp_path)
    with pytest.raises(Cancelled):
        service.export(project, report, cancel)
    assert len(list_jobs(tmp_path / "output")) == 1
    calls, original = [], module.render_clip

    def render(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(module, "render_clip", render)
    service.export(project, lambda _: None, Event())
    assert len(calls) == 1
    from pathlib import Path

    with Path(project.source).open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(WorkflowError, match="shorts.source_changed"):
        service.export(project, lambda _: None, Event())


def test_manual_cuts_without_captions_and_preview_stay_out_of_history(project, tmp_path):
    service = ShortsService(tmp_path)
    project = replace(project, cues=(), clips=(project.clips[0],))
    preview = service.preview(project, project.clips[0], lambda _: None, Event())
    assert preview.is_file() and abs(media_duration(preview) - 2.9) < 0.15
    assert not list_jobs(tmp_path / "output")
    result = service.export(project, lambda _: None, Event())[0]
    restored = load_job(result.output_dir)
    assert restored.segments == [] and restored.json_path is None
    assert (
        (result.output_dir / "publish/tiktok.txt")
        .read_text(encoding="utf8")
        .strip()
        .endswith("#test")
    )


def test_ui_range_errors_language_switch_and_cancel_worker(project, tmp_path, qt_application):
    app = QApplication.instance()
    service = ShortsService(tmp_path)
    service.store.save(project)
    language = ["vi"]
    dialog = ShortsDialog(tmp_path, lambda k, **p: translate(language[0], k, **p), service=service)
    dialog.show()
    app.processEvents()
    dialog.resize(800, 600)
    dialog.table.item(0, 2).setText("999")
    assert not dialog.export_button.isEnabled()
    assert dialog._validation_error
    dialog.table.item(0, 2).setText("3.7")
    assert dialog.export_button.isEnabled()
    dialog.table.item(1, 0).setCheckState(Qt.CheckState.Unchecked)
    dialog._save()
    assert not service.store.load().clips[1].selected
    widget = dialog.table
    language[0] = "en"
    dialog.retranslate()
    assert dialog.table is widget and dialog.table.horizontalHeaderItem(1).text() == "From (m:ss)"
    assert SHORTS_TEXT["vi"].keys() == SHORTS_TEXT["en"].keys()
    entered = Event()

    def wait(report, cancel):
        entered.set()
        while not cancel.wait(0.01):
            pass
        raise Cancelled()

    dialog.run_task(wait, lambda _: None)
    end = time.monotonic() + 3
    while not entered.is_set() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    dialog.reject()
    assert dialog.busy
    while dialog.busy and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert not dialog.busy and not dialog.isVisible()


def test_main_opens_one_shorts_window_and_waits_for_worker_on_close(window):
    app = QApplication.instance()
    window._open_shorts()
    dialog = window._shorts_dialog
    assert dialog is not None and not dialog.isModal()
    assert dialog.service.transcriber is window._pipeline.transcriber
    window._open_shorts()
    assert window._shorts_dialog is dialog
    finished = Event()

    def task(report, cancel):
        cancel.wait(5)
        finished.set()
        from video_ai_studio.domain.workflow import check_cancel

        check_cancel(cancel)

    dialog.run_task(task, lambda _: None)
    window.close()
    until = time.monotonic() + 5
    while window._shorts_dialog is not None and time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    assert finished.is_set() and window._shorts_dialog is None
