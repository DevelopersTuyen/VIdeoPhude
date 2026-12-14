"""Persist each completed translation group, bound to the exact transcript and model."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from threading import Event

from video_ai_studio.domain.workflow import Progress, Segment, WorkflowError, check_cancel
from video_ai_studio.providers.contracts import Report, Translator
from video_ai_studio.storage.config import Settings
from video_ai_studio.storage.jobs import write_json


def fingerprint(segments: list[Segment], target: str, settings: Settings) -> str:
    payload = {
        "revision": 1,
        "target": target,
        "model": settings.ollama_model,
        "segments": [[item.id, item.start, item.end, item.source_text] for item in segments],
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def cached_translations(path: Path, key: str, segments: list[Segment]) -> dict[int, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("version") != 1 or data.get("fingerprint") != key:
            return {}
        values = data["translations"]
        if not isinstance(values, dict):
            return {}
        result = {int(identifier): text for identifier, text in values.items()}
        if not set(result).issubset({item.id for item in segments}) or any(
            not isinstance(text, str) or not text.strip() for text in result.values()
        ):
            return {}
        return result
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}


def translate_with_checkpoint(
    segments: list[Segment],
    target: str,
    settings: Settings,
    translator: Translator,
    path: Path,
    report: Report,
    cancel: Event,
    on_batch=None,
) -> list[Segment]:
    key = fingerprint(segments, target, settings)
    completed = cached_translations(path, key, segments)
    total = len(segments)
    if completed:
        report(
            Progress(
                "translate",
                percent=len(completed) * 100 // total,
                message="progress.translation_resume",
                params={"count": len(completed), "total": total},
            )
        )
    pending = [item for item in segments if item.id not in completed]
    if on_batch and completed:
        on_batch(
            [replace(item, text=completed[item.id]) for item in segments if item.id in completed]
        )
    for offset in range(0, len(pending), 8):
        check_cancel(cancel)
        batch = pending[offset : offset + 8]
        before = len(completed)

        def relay(event):
            progress = (
                None
                if event.percent is None
                else min(99, (before * 100 + len(batch) * event.percent) // total)
            )
            report(replace(event, percent=progress))

        translated = translator.translate(batch, target, settings, relay, cancel)
        if len(translated) != len(batch) or {item.id for item in translated} != {
            item.id for item in batch
        }:
            raise WorkflowError("error.translation_format")
        for item in translated:
            item.validate(item.id)
            completed[item.id] = item.text
        # Commit successful work even if Stop arrived just after this request completed.
        write_json(path, {"version": 1, "fingerprint": key, "translations": completed})
        if on_batch:
            on_batch([replace(item, text=completed[item.id]) for item in batch])
        report(
            Progress(
                "translate",
                percent=len(completed) * 100 // total,
                message="progress.translation_saved",
                params={"count": len(completed), "total": total},
            )
        )
        check_cancel(cancel)
    return [replace(item, text=completed[item.id]) for item in segments]
