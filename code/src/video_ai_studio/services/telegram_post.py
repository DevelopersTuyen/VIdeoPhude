"""Prepare copyable posting text locally from the exact delivered subtitle revision."""

import re
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from time import monotonic

from video_ai_studio.domain.workflow import Cancelled, WorkflowError, check_cancel
from video_ai_studio.services.content import ContentAssistant, read_proposal
from video_ai_studio.services.publishing import (
    load_draft,
    normalize_hashtags,
    post_video,
    split_hashtags,
)
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import load_job, read_segments, write_json


def short_text(value, limit=240):
    value = " ".join(str(value).split())
    # Telegram uses a character limit for clipboard buttons; count UTF-16 units
    # conservatively so supplementary characters cannot overflow that limit.
    return value.encode("utf-16-le", errors="ignore")[: limit * 2].decode(
        "utf-16-le", errors="ignore"
    )


class PreparationCancel:
    def __init__(self, cancel, seconds=90):
        self.cancel, self.deadline = cancel, monotonic() + seconds

    def is_set(self):
        return self.cancel.is_set() or monotonic() >= self.deadline

    def wait(self, timeout=None):
        remaining = max(0, self.deadline - monotonic())
        self.cancel.wait(remaining if timeout is None else min(remaining, timeout))
        return self.is_set()


def post_fields(title, tags, source):
    title = short_text(re.sub(r"https?://\S+|www\.\S+", "", title, flags=re.I))
    selected = []
    for tag in normalize_hashtags(" ".join(tags)):
        if re.fullmatch(r"#[\w]+", tag) and len(tag) <= 60:
            trial = " ".join([*selected, tag])
            if len(trial.encode("utf-16-le")) // 2 > 240 or len(selected) >= 8:
                break
            selected.append(tag)
    return title, " ".join(selected), source


class TelegramPostPreparer:
    def __init__(self, root, gate=None, *, assistant_factory=ContentAssistant):
        self.root, self.gate, self.assistant_factory = root, gate, assistant_factory

    def __call__(self, request, report, cancel):
        check_cancel(cancel)
        result = load_job(Path(request.directory))
        if result.info.url != request.url:
            raise WorkflowError("telegram.result_missing")
        if request.post_segments:
            revision = Path(request.post_segments).resolve()
            if not revision.is_relative_to(result.output_dir):
                raise WorkflowError("telegram.result_missing")
            result = replace(
                result,
                options=request.options,
                segments=read_segments(revision),
                json_path=revision,
            )
        elif (
            result.options != request.options
            or post_video(result) != Path(request.artifact).resolve()
        ):
            # No frozen revision: do not generate text from a later desktop edit.
            result = replace(result, options=request.options, segments=[])
        language, platform = request.options.target_language, "tiktok"
        draft = load_draft(result.output_dir, platform)
        if draft and (draft.caption.strip() or draft.hashtags):
            fields = post_fields(
                draft.caption.splitlines()[0] if draft.caption.strip() else result.info.title,
                draft.hashtags,
                "saved",
            )
        else:
            caption, tags = split_hashtags(result.info.title)
            fields = post_fields(caption, tags, "original")
            if result.segments:
                bounded = PreparationCancel(cancel)
                try:
                    proposal = read_proposal(result, platform, language, "")
                    if proposal is None:
                        settings = load_settings(self.root)
                        if request.options.ollama_model:
                            settings = replace(settings, ollama_model=request.options.ollama_model)
                        with (
                            self.gate.slot("translate", "telegram-post-" + request.id, bounded)
                            if self.gate
                            else nullcontext()
                        ):
                            proposal = self.assistant_factory(settings).propose(
                                result, platform, language, "", report, bounded
                            )
                    variant = proposal["variants"][0]
                    fields = post_fields(variant["title"], variant["hashtags"], "ai")
                except Cancelled:
                    check_cancel(cancel)
                except (WorkflowError, OSError, ValueError, KeyError, TypeError):
                    # Caption generation must never turn successful video delivery into failure.
                    check_cancel(cancel)
        title, tags, source = fields
        if not title or re.fullmatch(r"[\d\W_]+|[a-fA-F\d]{20,}", title):
            title = "Video mới" if language == "vi" else "New video"
        tags = tags or "#video"
        check_cancel(cancel)
        folder = result.output_dir / "publish"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ("telegram-" + request.id + ".json")
        write_json(path, {"title": title, "hashtags": tags, "source": source})
        path.with_suffix(".txt").write_text(title + "\n\n" + tags + "\n", encoding="utf8")
        return title, tags, source
